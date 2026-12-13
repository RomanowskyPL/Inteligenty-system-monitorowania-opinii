import json
from dataclasses import asdict
from pathlib import Path

import requests

from steam_reviews import GAMES, Review, fetch_reviews

PERIODS = {
    "train": (1735689600, 1767225599, 500),  # 2025
    "test": (1767225600, 1782863999, 100),   # I półrocze 2026
}
CACHE = Path("data/steam_corpus")


def corpus() -> dict[str, list[Review]]:
    CACHE.mkdir(parents=True, exist_ok=True)
    splits = {}
    seen_ids, seen_texts = set(), set()
    with requests.Session() as session:
        for split, (start, end, size) in PERIODS.items():
            samples = []
            for app_id in GAMES:
                for vote in (True, False):
                    path = CACHE / f"{split}-{app_id}-{int(vote)}.json"
                    if not path.exists():
                        reviews = fetch_reviews(session, app_id, size, period=(start, end), vote=vote)
                        path.write_text(json.dumps([asdict(r) for r in reviews]), encoding="utf-8")
                    for item in json.loads(path.read_text(encoding="utf-8")):
                        r = Review(**item)
                        if r.id in seen_ids or r.text.casefold() in seen_texts:
                            continue
                        seen_ids.add(r.id)
                        seen_texts.add(r.text.casefold())
                        samples.append(r)
                    print(split, app_id, vote, len(samples), flush=True)
            splits[split] = samples
    return splits


if __name__ == "__main__":
    corpus()
