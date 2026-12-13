from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from data_fetcher import HackerNewsComment, HackerNewsPost
from sentiment_analyzer import SentimentResult

DEFAULT_DATABASE_PATH = Path("data/opinions.db")


@dataclass(frozen=True)
class Analysis:
    post: HackerNewsPost
    comments: list[HackerNewsComment]
    results: list[SentimentResult]


@dataclass(frozen=True)
class Run:
    id: int
    started_at: str
    source: str
    model_id: str
    size: int


@contextmanager
def connection(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.row_factory = sqlite3.Row
        yield db


def initialize_database(database_path: Path = DEFAULT_DATABASE_PATH) -> None:
    with connection(database_path) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, score INTEGER NOT NULL,
                url TEXT NOT NULL, comment_count INTEGER NOT NULL, fetched_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id),
                parent_id INTEGER NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL,
                created_at INTEGER NOT NULL, url TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sentiment_results (
                comment_id INTEGER PRIMARY KEY REFERENCES comments(id),
                label TEXT NOT NULL CHECK(label IN ('pozytywny', 'neutralny', 'negatywny')),
                confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
                model_id TEXT NOT NULL, analyzed_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, started_at TEXT NOT NULL,
                source TEXT NOT NULL, model_id TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS observations (
                run_id INTEGER NOT NULL REFERENCES runs(id),
                comment_id INTEGER NOT NULL REFERENCES comments(id),
                post_id INTEGER NOT NULL REFERENCES posts(id),
                title TEXT NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL,
                created_at INTEGER NOT NULL, url TEXT NOT NULL,
                label TEXT NOT NULL CHECK(label IN ('pozytywny', 'neutralny', 'negatywny')),
                confidence REAL NOT NULL CHECK(confidence BETWEEN 0 AND 1),
                PRIMARY KEY (run_id, comment_id)
            );
        """)
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            db.execute("""
                INSERT INTO runs(started_at, source, model_id)
                SELECT MAX(analyzed_at), 'Archiwum', model_id FROM sentiment_results GROUP BY model_id
            """)
            db.execute("""
                INSERT INTO observations
                SELECT r.id, c.id, p.id, p.title, c.author, c.text, c.created_at, c.url, s.label, s.confidence
                FROM sentiment_results s
                JOIN comments c ON c.id = s.comment_id JOIN posts p ON p.id = c.post_id
                JOIN runs r ON r.model_id = s.model_id
            """)
            db.execute("PRAGMA user_version = 1")


def save_run(analyses: list[Analysis], source: str, database_path: Path = DEFAULT_DATABASE_PATH) -> int:
    models = {r.model_id for batch in analyses for r in batch.results}
    if len(models) != 1:
        raise ValueError("Pomiar wymaga wyników dokładnie jednego modelu.")
    for batch in analyses:
        if not batch.comments or len(batch.comments) != len(batch.results):
            raise ValueError("Każdy komentarz musi mieć dokładnie jeden wynik.")
        if any(c.post_id != batch.post.id for c in batch.comments):
            raise ValueError("Komentarz nie należy do wybranej dyskusji.")

    initialize_database(database_path)
    now = datetime.now(UTC).isoformat()
    with connection(database_path) as db:
        run_id = db.execute(
            "INSERT INTO runs (started_at, source, model_id) VALUES (?, ?, ?)", (now, source, models.pop())
        ).lastrowid
        for batch in analyses:
            post = batch.post
            db.execute("""
                INSERT INTO posts (id, title, score, url, comment_count, fetched_at) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET title=excluded.title, score=excluded.score, url=excluded.url,
                    comment_count=excluded.comment_count, fetched_at=excluded.fetched_at
            """, (post.id, post.title, post.score, post.url, post.comment_count, now))
            for c, result in zip(batch.comments, batch.results, strict=True):
                db.execute("""
                    INSERT INTO comments (id, post_id, parent_id, author, text, created_at, url)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET post_id=excluded.post_id, parent_id=excluded.parent_id,
                        author=excluded.author, text=excluded.text, created_at=excluded.created_at, url=excluded.url
                """, (c.id, post.id, c.parent_id, c.author, c.text, c.created_at, c.url))
                db.execute("""
                    INSERT INTO sentiment_results (comment_id, label, confidence, model_id, analyzed_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(comment_id) DO UPDATE SET label=excluded.label, confidence=excluded.confidence,
                        model_id=excluded.model_id, analyzed_at=excluded.analyzed_at
                """, (c.id, result.label, result.confidence, result.model_id, now))
                db.execute("""
                    INSERT INTO observations (run_id, comment_id, post_id, title, author, text,
                        created_at, url, label, confidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (run_id, c.id, post.id, post.title, c.author, c.text, c.created_at, c.url,
                      result.label, result.confidence))
        return run_id


def save_analysis(post: HackerNewsPost, comments: list[HackerNewsComment], results: list[SentimentResult],
                  database_path: Path = DEFAULT_DATABASE_PATH) -> None:
    save_run([Analysis(post, comments, results)], "Hacker News", database_path)


def list_runs(database_path: Path = DEFAULT_DATABASE_PATH) -> list[Run]:
    initialize_database(database_path)
    with connection(database_path) as db:
        return [Run(*row) for row in db.execute("""
            SELECT r.id, r.started_at, r.source, r.model_id, COUNT(*)
            FROM runs r JOIN observations o ON r.id = o.run_id
            GROUP BY r.id ORDER BY r.id DESC
        """)]


def load_run(run_id: int, database_path: Path = DEFAULT_DATABASE_PATH) -> list[dict]:
    with connection(database_path) as db:
        return [dict(row) for row in db.execute("""
            SELECT post_id, title AS wpis, comment_id, author AS autor, text AS opinia,
                   datetime(created_at, 'unixepoch') AS czas_utc, url, label AS sentyment, confidence AS pewność
            FROM observations WHERE run_id = ? ORDER BY created_at DESC, comment_id DESC
        """, (run_id,))]
