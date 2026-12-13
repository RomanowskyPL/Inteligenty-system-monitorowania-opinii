import json
from pathlib import Path

from evaluate import metrics
from sentiment_analyzer import LINEAR_ID, SentimentAnalyzer
from steam_corpus import PERIODS, corpus
from steam_model import SteamModel


def label(positive: bool) -> str:
    return "pozytywny" if positive else "negatywny"


def main() -> None:
    data = corpus()
    train, test = data["train"], data["test"]
    model = SteamModel.fit(train)
    texts = [r.text for r in test]
    truth = [label(r.recommended) for r in test]
    predicted = [label(x) for x in model.predict(texts)]
    previous = [r.label for r in SentimentAnalyzer(LINEAR_ID).analyze_many(texts)]
    report = {
        "periods_utc": PERIODS,
        "samples": {key: {"total": len(rows), "recommended": sum(r.recommended for r in rows)}
                    for key, rows in data.items()},
        "always_recommend": metrics(truth, ["pozytywny"] * len(test)),
        "previous": metrics(truth, previous),
        "model_id": model.model_id,
        "steam": metrics(truth, predicted),
    }
    model.save()
    path = Path("results/steam-metrics.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
