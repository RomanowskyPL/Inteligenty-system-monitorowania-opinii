from __future__ import annotations

from collections.abc import Iterable, Mapping
from collections import Counter
import csv
import io
import re


SENTIMENT_ORDER = ("pozytywny", "neutralny", "negatywny")
SENTIMENT_COLORS = {
    "pozytywny": "#008477",
    "neutralny": "#7388A5",
    "negatywny": "#D34B46",
}


def sentiment_summary(rows: Iterable[Mapping[str, object]]) -> list[dict[str, object]]:
    labels = [str(row["sentyment"]) for row in rows]
    total = len(labels)
    return [
        {
            "sentyment": label,
            "liczba": labels.count(label),
            "udział": labels.count(label) / total if total else 0,
        }
        for label in SENTIMENT_ORDER
    ]


def shorten_text(value: str, maximum_length: int = 180) -> str:
    normalized = " ".join(value.split())
    if len(normalized) <= maximum_length:
        return normalized
    return f"{normalized[: maximum_length - 1].rstrip()}…"


def filter_rows(rows: list[dict], post_id: int | None, label: str | None,
                phrase: str, confidence: int) -> list[dict]:
    needle = phrase.strip().casefold()
    return [
        row for row in rows
        if (post_id is None or row["post_id"] == post_id)
        and (label is None or row["sentyment"] == label)
        and needle in row["opinia"].casefold()
        and row["pewność"] >= confidence / 100
    ]


def top_phrases(texts: Iterable[str], n: int, limit: int = 8) -> list[tuple[str, int]]:
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    counts = Counter()
    for text in texts:
        for sentence in re.split(r"[.!?;\n]+", re.sub(r"https?://\S+", " ", text)):
            words = re.findall(r"[a-z]+(?:'[a-z]+)?", sentence.lower())
            for i in range(len(words) - n + 1):
                group = words[i:i + n]
                if all(len(w) > 1 and w not in ENGLISH_STOP_WORDS for w in group):
                    counts[" ".join(group)] += 1
    return counts.most_common(limit)


def export_csv(rows: list[dict], model: str, timestamp: str) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow([*rows[0], "model", "pomiar_utc"])
    for row in rows:
        values = [*row.values(), model, timestamp]
        writer.writerow([
            "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) else value
            for value in values
        ])
    return output.getvalue().encode("utf-8-sig")
