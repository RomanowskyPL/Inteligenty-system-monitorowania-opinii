import json
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from corpus import read_split, test_rows, training_rows
from sentiment_analyzer import LINEAR_ID, MODEL_ID, REVISION, SentimentAnalyzer, normalize_label, select_result

REPORT = Path("results/metrics.json")


def metrics(actual: list[str], predicted: list[str]) -> dict:
    labels = sorted(set(actual))
    precision, recall, f1, support = precision_recall_fscore_support(
        actual, predicted, labels=labels, zero_division=0
    )
    return {
        "n": len(actual),
        "accuracy": float(accuracy_score(actual, predicted)),
        "macro_f1": float(f1.mean()),
        "classes": {
            label: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, label in enumerate(labels)
        },
        "matrix": confusion_matrix(actual, predicted, labels=labels).tolist(),
    }


def evaluate() -> dict:
    train = training_rows()
    test = test_rows()
    report = {
        "dataset": "Senti4SD",
        "revision": REVISION,
        "raw": {split: len(read_split(split)) for split in ("train", "test")},
        "train": dict(Counter(y for _, y in train)),
        "test": dict(Counter(y for _, y in test)),
        "binary": {},
        "three": {},
    }
    texts = [x for x, _ in test]
    truth = [normalize_label(y) for _, y in test]
    polar = [i for i, label in enumerate(truth) if label != "neutralny"]
    binary_truth = [truth[i] for i in polar]
    for key, actual in (("binary", binary_truth), ("three", truth)):
        counts = Counter(normalize_label(y) for _, y in train if key == "three" or y != "neutral")
        majority = counts.most_common(1)[0][0]
        report[key]["Klasa większościowa"] = metrics(actual, [majority] * len(actual))
    for model_id in (LINEAR_ID, MODEL_ID):
        analyzer = SentimentAnalyzer(model_id)
        scores = analyzer.scores(texts)
        predicted = [select_result(scores[i], model_id, True).label for i in polar]
        report["binary"][model_id] = metrics(binary_truth, predicted)
        print(model_id, report["binary"][model_id], flush=True)
        if model_id == MODEL_ID:
            predicted = [select_result(row, model_id, False).label for row in scores]
            report["three"][model_id] = metrics(truth, predicted)
    return report


if __name__ == "__main__":
    results = evaluate()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(REPORT)
