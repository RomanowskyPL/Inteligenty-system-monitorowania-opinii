from __future__ import annotations

from dataclasses import dataclass

from corpus import prepare_text, training_rows

MODEL_ID = "cardiffnlp/twitter-roberta-base-sentiment-latest"
REVISION = "3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7"
LINEAR_ID = "senti4sd-tfidf-lr-v1"
LABELS = {"negative": "negatywny", "neutral": "neutralny", "positive": "pozytywny"}


@dataclass(frozen=True)
class SentimentResult:
    label: str
    confidence: float
    model_id: str


def normalize_label(label: str) -> str:
    normalized = label.lower().strip()
    if normalized in LABELS:
        return LABELS[normalized]
    raise ValueError(f"Model zwrócił nieobsługiwaną etykietę: {label}")


def select_result(scores: dict[str, float], model_id: str, binary: bool) -> SentimentResult:
    if binary:
        scores = {key: scores[key] for key in ("positive", "negative")}
    best = max(scores, key=scores.get)
    return SentimentResult(normalize_label(best), scores[best] / sum(scores.values()), model_id)


def train_linear():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline, make_union

    texts, labels = zip(*[(x, y) for x, y in training_rows() if y != "neutral"])
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w+\b|[!?]|[:;]-?[)(D]"),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True),
    )
    model = make_pipeline(features, LogisticRegression(C=5, class_weight="balanced", max_iter=500))
    return model.fit(texts, labels)


class SentimentAnalyzer:
    def __init__(self, model_id: str = MODEL_ID) -> None:
        self.model_id = model_id
        if model_id == LINEAR_ID:
            self.linear = train_linear()
            return
        if model_id != MODEL_ID:
            raise ValueError("Nieznany model.")
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            torch.set_num_threads(min(6, torch.get_num_threads()))
            for local in (True, False):
                try:
                    self.tokenizer = AutoTokenizer.from_pretrained(
                        MODEL_ID, revision=REVISION, local_files_only=local
                    )
                    self.model = AutoModelForSequenceClassification.from_pretrained(
                        MODEL_ID, revision=REVISION, local_files_only=local
                    ).eval()
                    break
                except OSError:
                    if not local:
                        raise
        except (OSError, ImportError, ValueError, RuntimeError) as exc:
            raise RuntimeError(
                "Nie udało się wczytać RoBERTy. Sprawdź instalację i dostęp do Hugging Face "
                "lub wybierz model TF-IDF."
            ) from exc

    def scores(self, texts: list[str]) -> list[dict[str, float]]:
        prepared = [prepare_text(text) for text in texts]
        if not all(prepared):
            raise ValueError("Nie można analizować pustego tekstu.")
        if not prepared:
            return []
        if self.model_id == LINEAR_ID:
            return [
                dict(zip(self.linear.classes_, row.tolist(), strict=True))
                for row in self.linear.predict_proba(prepared)
            ]

        import torch

        order = sorted(range(len(prepared)), key=lambda i: len(prepared[i]))
        results: dict[int, dict[str, float]] = {}
        with torch.inference_mode():
            for start in range(0, len(order), 8):
                indices = order[start:start + 8]
                batch = self.tokenizer(
                    [prepared[i] for i in indices], padding=True, truncation=True, max_length=512, return_tensors="pt"
                )
                probabilities = self.model(**batch).logits.softmax(dim=1).tolist()
                for index, row in zip(indices, probabilities, strict=True):
                    results[index] = {
                        self.model.config.id2label[i].lower(): value for i, value in enumerate(row)
                    }
        return [results[i] for i in range(len(texts))]

    def analyze_many(self, texts: list[str]) -> list[SentimentResult]:
        return [select_result(row, self.model_id, False) for row in self.scores(texts)]

    def analyze(self, text: str) -> SentimentResult:
        return self.analyze_many([text])[0]
