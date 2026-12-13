from collections.abc import Callable
from pathlib import Path

from data_fetcher import HackerNewsClient
from database import Analysis, DEFAULT_DATABASE_PATH, save_run
from sentiment_analyzer import SentimentAnalyzer

POPULAR = "Popularne"
RECENT = "Najnowsze"
SPECIFIC = "Numer dyskusji"


def collect(client: HackerNewsClient, analyzer: SentimentAnalyzer, source: str, limit: int,
            per_post: int, post_id: int | None = None, database_path: Path = DEFAULT_DATABASE_PATH,
            progress: Callable[[float, str], None] | None = None) -> int:
    if source == SPECIFIC and post_id:
        posts = [client.fetch_post(post_id)]
        source = f"HN #{post_id}"
    elif source in (POPULAR, RECENT):
        posts = client.fetch_active_posts(limit=limit, recent=source == RECENT)
    else:
        raise ValueError("Wybierz źródło i podaj prawidłowy numer dyskusji.")

    batches = []
    for index, post in enumerate(posts):
        if progress:
            progress(index / len(posts), f"Dyskusja {index + 1} z {len(posts)} • pobieranie komentarzy")
        comments = client.fetch_comments(post.id, limit=per_post)
        if comments:
            if progress:
                progress((index + 0.7) / len(posts), f"Analiza wypowiedzi • {len(comments)}")
            results = analyzer.analyze_many([c.text for c in comments])
            batches.append(Analysis(post, comments, results))
    if not batches:
        raise ValueError("Nie znaleziono dostępnych komentarzy. Wybierz inną dyskusję lub popularne wpisy.")
    return save_run(batches, source, database_path)
