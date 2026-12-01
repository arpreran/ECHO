"""TF-IDF feature blocks shared by training (experiments/lid_v2) and runtime (nlp_lab.lid_v2).

Kept in the backend package because fitted Featurizer objects are pickled inside model artifacts.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer


def make_vectorizers(feature: str) -> list[tuple[str, TfidfVectorizer]]:
    vs = []
    for part in feature.split("+"):
        if part == "char25":
            vs.append((part, TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), lowercase=True, sublinear_tf=True,
                                              min_df=3, max_features=600_000, dtype=np.float32)))
        elif part == "char26":
            vs.append((part, TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 6), lowercase=True, sublinear_tf=True,
                                              min_df=3, max_features=900_000, dtype=np.float32)))
        elif part == "char15":   # the v1 word-model features
            vs.append((part, TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 5), lowercase=True, sublinear_tf=True,
                                              min_df=2, max_features=400_000, dtype=np.float32)))
        elif part == "word12":
            vs.append((part, TfidfVectorizer(analyzer="word", ngram_range=(1, 2), lowercase=True, sublinear_tf=True,
                                              token_pattern=r"[a-z]+(?:'[a-z]+)?", min_df=2, max_features=400_000,
                                              dtype=np.float32)))
        else:
            raise ValueError(part)
    return vs


class Featurizer:
    """Concatenation of TF-IDF blocks (feature fusion). Picklable; used unchanged at runtime."""

    def __init__(self, feature: str):
        self.feature = feature
        self.vectorizers = make_vectorizers(feature)

    def fit_transform(self, texts):
        return hstack([v.fit_transform(texts) for _, v in self.vectorizers]).tocsr()

    def transform(self, texts):
        return hstack([v.transform(texts) for _, v in self.vectorizers]).tocsr()

    def feature_names(self) -> list[str]:
        out = []
        for name, v in self.vectorizers:
            out += [f"{name}:{f}" for f in v.get_feature_names_out()]
        return out
