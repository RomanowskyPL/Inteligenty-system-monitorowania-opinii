import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer
from sklearn.linear_model import LogisticRegression

from corpus import prepare_text
from steam_reviews import Review

WEIGHTS = Path(__file__).parent / "models/steam-v1.npz"


def features(texts: list[str]):
    prepared = [prepare_text(t) for t in texts]
    params = dict(n_features=2**18, alternate_sign=False, norm=None)
    words = HashingVectorizer(**params, ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b|[!?]")
    chars = HashingVectorizer(**params, analyzer="char_wb", ngram_range=(3, 5))
    return hstack([words.transform(prepared), chars.transform(prepared)], format="csr")


@dataclass(frozen=True)
class SteamModel:
    idf: np.ndarray
    weights: np.ndarray
    intercept: float

    @property
    def model_id(self) -> str:
        digest = hashlib.sha256(self.idf.tobytes() + self.weights.tobytes() + np.float64(self.intercept).tobytes())
        return "steam-tfidf-v1-" + digest.hexdigest()[:12]

    @classmethod
    def fit(cls, reviews: list[Review]) -> "SteamModel":
        counts = features([r.text for r in reviews])
        tfidf = TfidfTransformer(sublinear_tf=True)
        train = tfidf.fit_transform(counts)
        model = LogisticRegression(C=5, class_weight="balanced", solver="liblinear", random_state=42)
        model.fit(train, [r.recommended for r in reviews])
        return cls(tfidf.idf_.astype("float32"), model.coef_[0].astype("float32"), float(model.intercept_[0]))

    def predict(self, texts: list[str]) -> list[bool]:
        tfidf = TfidfTransformer(sublinear_tf=True)
        tfidf.idf_ = self.idf
        matrix = tfidf.transform(features(texts))
        return (matrix @ self.weights + self.intercept > 0).tolist()

    def save(self, path: Path = WEIGHTS) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, idf=self.idf, weights=self.weights, intercept=self.intercept)

    @classmethod
    def load(cls, path: Path = WEIGHTS) -> "SteamModel":
        with np.load(path, allow_pickle=False) as arrays:
            return cls(arrays["idf"], arrays["weights"], float(arrays["intercept"]))
