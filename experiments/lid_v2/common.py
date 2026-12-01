"""Shared definitions for the LID v2 data pipeline and evaluation (Stages 2-3).

Nothing here trains a model. It defines:
  * the v2 label space and how older label sets map onto it;
  * deterministic tokenisation with character offsets;
  * the normalised text key used for de-duplication and leakage checks;
  * evaluation metrics, including the corrected macro-F1.

Macro-F1 correction (bug in experiments/train_lid.py::evaluate up to fde4874):
the old code averaged F1 over ALL 13 classes even when an evaluation subset
contained only one to three of them. Classes absent from the subset get F1 = 0
and drag the mean down (Tatoeba: 99.3% accuracy but "macro-F1" 0.077).
Here macro-F1 is averaged over the classes PRESENT IN THE GOLD LABELS of the
subset being scored. Predictions into absent classes still count: they lower
the precision of nothing that is averaged, but they lower the recall of the
true class, which is averaged. Both conventions are reported where it matters.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from nlp_lab.script import TOKEN_RE, script_profile, token_script  # noqa: E402

SEED = 42
RAW = ROOT / "datasets" / "raw"
DAKSHINA = RAW / "dakshina_v1.0_full" / "dakshina_dataset_v1.0"
AKSHARANTAR = RAW / "aksharantar"
TATOEBA = RAW / "tatoeba" / "eng_sentences.tsv.bz2"
DCM_DIR = RAW / "dravidiancodemix" / "DravidianCodeMix"
PROCESSED = ROOT / "datasets" / "processed" / "lid_v2"
GOLD_DIR = ROOT / "datasets" / "gold" / "lid_v2"
RESULTS = ROOT / "experiments" / "results" / "lid_v2"
MODELS_V2 = ROOT / "models" / "lid_v2"

# ------------------------------------------------------------------ labels
PRIMARY = ["en", "kn", "ta", "ml", "te"]
OTHER_INDIC = "other_indic"
V2_LABELS = PRIMARY + [OTHER_INDIC]           # gold classes
UNCERTAIN = "uncertain"                        # a decision, never a gold class
DAKSHINA_LANGS = ["bn", "gu", "hi", "kn", "ml", "mr", "pa", "sd", "si", "ta", "te", "ur"]
NAMES = {"en": "English", "kn": "Kannada", "ta": "Tamil", "ml": "Malayalam", "te": "Telugu",
         OTHER_INDIC: "Other Indic", UNCERTAIN: "Uncertain"}


def to_v2(label: str | None) -> str | None:
    """Map any v1 label (en, kn_rom, kn, hi_rom, ur, ...) to the v2 label space.

    Script is not part of the v2 language label: kn_rom and kn are both 'kn'.
    'univ' (numbers, punctuation) and 'other' (unsupported script) are returned
    unchanged; callers decide how to score them.
    """
    if label is None:
        return None
    base = label[:-4] if label.endswith("_rom") else label
    if base in PRIMARY:
        return base
    if base in ("univ", "other", UNCERTAIN, OTHER_INDIC):
        return base
    if base in DAKSHINA_LANGS:
        return OTHER_INDIC
    raise ValueError(f"unknown label {label!r}")


def merge_probs(probs: dict[str, float]) -> dict[str, float]:
    """Sum v1 class probabilities into v2 classes (other_indic = sum of 8 languages)."""
    out = {k: 0.0 for k in V2_LABELS}
    for k, v in probs.items():
        out[to_v2(k)] += float(v)
    return out


# ------------------------------------------------------------ text helpers
def tokens_with_offsets(text: str) -> list[dict]:
    """Tokens of the ECHO tokenizer with [start, end) character offsets into `text`."""
    return [{"token": m.group(0), "start": m.start(), "end": m.end(), "script": token_script(m.group(0))}
            for m in TOKEN_RE.finditer(text)]


def norm_key(text: str) -> str:
    """De-duplication key: NFC, case-folded, letters/digits only, single spaces.

    Two texts with the same key differ only in case, punctuation, emoji or spacing,
    which is treated as the same sample for leakage purposes.
    """
    t = unicodedata.normalize("NFC", text).casefold()
    t = "".join(ch if (ch.isalnum() or ch in "‌‍" or unicodedata.category(ch).startswith("M")) else " "
                for ch in t)
    return " ".join(t.split())


def stable_bucket(key: str, n: int = 100) -> int:
    return int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16) % n


def text_type(text: str) -> str:
    return script_profile(text)["text_type"]


def n_word_tokens(text: str) -> int:
    """Number of tokens that contain a letter (punctuation, digits and emoji excluded)."""
    return sum(1 for t in TOKEN_RE.findall(text) if any(ch.isalpha() for ch in t))


def length_bucket(n: int) -> str:
    return "1" if n <= 1 else "2-3" if n <= 3 else "4-7" if n <= 7 else "8-15" if n <= 15 else "16+"


# --------------------------------------------------------------------- io
def write_jsonl_gz(path: Path, rows) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


def read_jsonl_gz(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ----------------------------------------------------------------- metrics
def classification_metrics(y_true, y_pred, labels: list[str] | None = None) -> dict:
    """Accuracy, per-class P/R/F1, macro-F1 (over gold-present classes), weighted F1, confusion matrix.

    `labels` fixes the row/column order of the confusion matrix and the per-class table;
    predictions outside `labels` (e.g. 'uncertain', 'other') are kept as extra columns.
    """
    y_true = np.asarray(y_true, dtype=object)
    y_pred = np.asarray(y_pred, dtype=object)
    n = len(y_true)
    present = sorted(set(y_true.tolist()), key=lambda c: (labels.index(c) if labels and c in labels else 99, c))
    rows = list(labels) if labels else present
    rows = [c for c in rows if c in present] or present
    extra_cols = sorted(set(y_pred.tolist()) - set(rows))
    cols = rows + extra_cols
    cm = np.zeros((len(rows), len(cols)), dtype=int)
    ri = {c: i for i, c in enumerate(rows)}
    ci = {c: i for i, c in enumerate(cols)}
    for t, p in zip(y_true, y_pred):
        if t in ri:
            cm[ri[t], ci[p]] += 1
    per = {}
    for c in rows:
        tp = int(((y_true == c) & (y_pred == c)).sum())
        fp = int(((y_true != c) & (y_pred == c)).sum())
        fn = int(((y_true == c) & (y_pred != c)).sum())
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        per[c] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "support": tp + fn}
    supports = np.array([per[c]["support"] for c in rows], dtype=float)
    f1s = np.array([per[c]["f1"] for c in rows])
    return {
        "n": int(n),
        "accuracy": round(float((y_true == y_pred).mean()), 4) if n else None,
        "macro_f1": round(float(f1s.mean()), 4) if len(rows) else None,
        "weighted_f1": round(float((f1s * supports).sum() / supports.sum()), 4) if supports.sum() else None,
        "per_class": per,
        "confusion_matrix": {"rows_gold": rows, "cols_pred": cols, "matrix": cm.tolist()},
    }


def calibration(conf, correct, n_bins: int = 10) -> dict:
    """Expected calibration error (equal-width bins), Brier-style gap, and a reliability table."""
    conf = np.asarray(conf, dtype=float)
    correct = np.asarray(correct, dtype=float)
    edges = np.linspace(0, 1, n_bins + 1)
    table, ece = [], 0.0
    for a, b in zip(edges[:-1], edges[1:]):
        m = (conf > a) & (conf <= b) if a > 0 else (conf >= a) & (conf <= b)
        if m.any():
            gap = abs(conf[m].mean() - correct[m].mean())
            ece += m.mean() * gap
            table.append({"bin": f"{a:.1f}-{b:.1f}", "n": int(m.sum()), "mean_conf": round(float(conf[m].mean()), 4),
                          "accuracy": round(float(correct[m].mean()), 4)})
    return {"ece": round(float(ece), 4), "mean_confidence": round(float(conf.mean()), 4),
            "accuracy": round(float(correct.mean()), 4), "reliability": table}


def bootstrap_ci(y_true, y_pred, stat="accuracy", n: int = 1000, seed: int = SEED) -> list[float]:
    """95% percentile bootstrap CI for accuracy or macro-F1 (over gold-present classes)."""
    y_true = np.asarray(y_true, dtype=object)
    y_pred = np.asarray(y_pred, dtype=object)
    rng = np.random.default_rng(seed)
    labels = sorted(set(y_true.tolist()))
    vals = np.empty(n)
    for k in range(n):
        s = rng.integers(0, len(y_true), len(y_true))
        t, p = y_true[s], y_pred[s]
        if stat == "accuracy":
            vals[k] = (t == p).mean()
        else:
            f = []
            for c in labels:
                tp = ((t == c) & (p == c)).sum(); fp = ((t != c) & (p == c)).sum(); fn = ((t == c) & (p != c)).sum()
                pr = tp / (tp + fp) if tp + fp else 0.0
                rc = tp / (tp + fn) if tp + fn else 0.0
                f.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
            vals[k] = np.mean(f)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return [round(float(lo), 4), round(float(hi), 4)]
