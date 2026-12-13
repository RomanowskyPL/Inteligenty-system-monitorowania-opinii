import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import requests

from database import connection
from steam_model import SteamModel
from steam_reviews import GAMES, SIZES, Review, fetch_reviews

DATABASE = Path("data/steam.db")


@dataclass(frozen=True)
class Measurement:
    app_id: int
    saved_at: str
    model_id: str
    reviews: list[Review]
    predictions: list[bool]

    @property
    def matches(self) -> int:
        return sum(r.recommended == p for r, p in zip(self.reviews, self.predictions, strict=True))


def initialize(db: sqlite3.Connection) -> None:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS steam_runs (
            id INTEGER PRIMARY KEY,
            app_id INTEGER NOT NULL,
            sample_size INTEGER NOT NULL CHECK(sample_size IN (50, 100)),
            model_id TEXT NOT NULL, saved_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS by_game ON steam_runs(app_id, sample_size, model_id, id);
        CREATE TABLE IF NOT EXISTS steam_reviews (
            run_id INTEGER NOT NULL REFERENCES steam_runs(id),
            review_id TEXT NOT NULL, position INTEGER NOT NULL,
            text TEXT NOT NULL, created_at INTEGER NOT NULL,
            recommended INTEGER NOT NULL CHECK(recommended IN (0, 1)),
            positive INTEGER NOT NULL CHECK(positive IN (0, 1)),
            PRIMARY KEY (run_id, review_id), UNIQUE (run_id, position)
        );
    """)


def save(measurement: Measurement, path: Path = DATABASE) -> None:
    size = len(measurement.reviews)
    if measurement.app_id not in GAMES or size not in SIZES or len(measurement.predictions) != size:
        raise ValueError("Niepełny pomiar Steam.")
    with connection(path) as db:
        initialize(db)
        run_id = db.execute(
            "INSERT INTO steam_runs(app_id, sample_size, model_id, saved_at) VALUES (?, ?, ?, ?)",
            (measurement.app_id, size, measurement.model_id, measurement.saved_at)
        ).lastrowid
        db.executemany("""
            INSERT INTO steam_reviews(run_id, review_id, position, text, created_at, recommended, positive)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, [(run_id, r.id, i, r.text, r.created_at, r.recommended, measurement.predictions[i])
              for i, r in enumerate(measurement.reviews)])


def latest(app_id: int, size: int, model_id: str, path: Path = DATABASE) -> Measurement | None:
    if not path.exists():
        return None
    with connection(path) as db:
        initialize(db)
        run = db.execute("""
            SELECT id, saved_at FROM steam_runs WHERE app_id=? AND sample_size=? AND model_id=?
            ORDER BY id DESC LIMIT 1
        """, (app_id, size, model_id)).fetchone()
        if not run:
            return None
        rows = db.execute("""
            SELECT review_id, text, created_at, recommended, positive
            FROM steam_reviews WHERE run_id=? ORDER BY position
        """, (run["id"],)).fetchall()
    if len(rows) != size:
        raise sqlite3.DatabaseError("Niepełny zapis pomiaru.")
    reviews = [Review(r["review_id"], r["text"], r["created_at"], bool(r["recommended"])) for r in rows]
    return Measurement(app_id, run["saved_at"], model_id, reviews, [bool(r["positive"]) for r in rows])


def analyze(app_id: int, size: int, model: SteamModel, path: Path = DATABASE) -> Measurement:
    with requests.Session() as session:
        reviews = fetch_reviews(session, app_id, size)
    if len(reviews) != size:
        raise ValueError("Nie udało się zebrać pełnej próby.")
    predictions = model.predict([r.text for r in reviews])
    result = Measurement(app_id, datetime.now(timezone.utc).isoformat(), model.model_id, reviews, predictions)
    save(result, path)
    return result
