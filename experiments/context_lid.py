"""Choose and test the thresholds of sentence-context word tagging (nlp_lab.lid.decode_latin).

No public resource has gold word-level tags for code-mixed Romanized text in these
languages, so this experiment builds code-mixed sentences with known tags from held-out
Dakshina test sentences. Two kinds are built, and about 30% of words in both are replaced
by held-out English words:
  one_indic - words of one sentence (e.g. Kannada + English);
  two_indic - half from each of two languages' sentences (e.g. Kannada + Tamil + English).
They are synthetic, so the numbers measure the decoder, not real social-media performance.

Dakshina test sentences were never used to train either LID model. Examples are split
in two: half A picks the thresholds, half B is evaluated once. The previous decoder (each
word chooses between English and the sentence's single Indic language) is measured on
the same sentences for comparison.

Run after train_lid.py:  .venv\\Scripts\\python experiments\\context_lid.py
Output: experiments/results/context_lid.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402

import train_lid as T  # noqa: E402  (also puts backend/ on sys.path)
from nlp_lab import lid as L  # noqa: E402
from nlp_lab.paths import RESULTS_DIR, SEED  # noqa: E402

ANCHORS = [0.8, 0.9, 0.95, 0.98]
ENGLISH = [0.005, 0.01, 0.02, 0.05, 0.1]
SENTENCE = [0.05, 0.1, 0.2, 0.3]
ONE_INDIC_WEIGHT = 0.75  # most real comments mix English with one Indic language
PER_LANG = 1500
MAX_TOKENS = 12
ENGLISH_SHARE = 0.3
TUNE_LIMIT = 3000


def words_of(line: str) -> list[str]:
    return [w for w in T.latin_only(line).split() if w.isalpha()]


def with_english(pairs: list[tuple[str, str]], eng_words: list[str], rng) -> tuple[list[str], list[str]]:
    toks, gold = [], []
    for w, tag in pairs:
        if rng.random() < ENGLISH_SHARE:
            toks.append(eng_words[rng.integers(len(eng_words))]); gold.append("en")
        else:
            toks.append(w); gold.append(tag)
    return toks, gold


def build_examples(eng_words: list[str], rng) -> dict[str, list]:
    lines = {}
    for lang, tag in T.INDIC.items():
        with open(T.DAK / lang / "romanized" / f"{lang}.romanized.rejoined.test.roman.txt", encoding="utf-8") as f:
            ok = [w for w in (words_of(ln) for ln in f if ln.strip()) if len(w) >= 3]
        lines[tag] = [ok[i] for i in rng.permutation(len(ok))[:PER_LANG * 2]]
    tags = sorted(lines)
    one, two = [], []
    for tag in tags:
        for words in lines[tag][:PER_LANG]:
            one.append(with_english([(w, tag) for w in words[:MAX_TOKENS]], eng_words, rng))
        rest = lines[tag][PER_LANG:]
        for words in rest:
            other = tags[(tags.index(tag) + 1 + int(rng.integers(len(tags) - 1))) % len(tags)]
            second = lines[other][int(rng.integers(len(lines[other])))]
            pairs = [(w, tag) for w in words[:MAX_TOKENS // 2]] + [(w, other) for w in second[:MAX_TOKENS // 2]]
            two.append(with_english(pairs, eng_words, rng))
    return {"one_indic": one, "two_indic": two}


def main() -> None:
    rng = np.random.default_rng(SEED)
    lid = L.LIDSystem.load()
    wd = T.word_data(T.load_tatoeba())
    eng_words = sorted(wd[(wd.lang == "en") & (wd.split == "test")].word)
    built = build_examples(eng_words, rng)
    tune, final = {}, {}
    for kind, ex in built.items():
        order = rng.permutation(len(ex))
        half = len(order) // 2
        tune[kind] = [ex[i] for i in order[:half]]
        final[kind] = [ex[i] for i in order[half:]]

    every = [e for ex in built.values() for e in ex]
    vocab = sorted({t.lower() for toks, _ in every for t in toks})
    probs = dict(zip(vocab, lid.word_model.predict_proba(vocab)))
    classes = lid.word_classes
    P = lid.sentence_model.predict_proba([" ".join(toks) for toks, _ in every])
    ctx_of = {id(e): lid.sentence_context(" ".join(e[0]), dict(zip(lid.sent_classes, map(float, row))))
              for e, row in zip(every, P)}
    full_of = {id(e): [{c: float(v) for c, v in zip(classes, probs[t.lower()])} for t in e[0]] for e in every}

    def new_decode(e):
        return [t.lang for t in lid.decode_latin(e[0], full_of[id(e)], ctx_of[id(e)])]

    def old_decode(e):
        ind = ctx_of[id(e)].fallback
        return ["en" if f["en"] >= f[ind] else ind for f in full_of[id(e)]]

    def score(subset, decode) -> dict:
        ok = total = ok_in = total_in = 0
        for e in subset:
            for pred, g in zip(decode(e), e[1]):
                ok += pred == g; total += 1
                if g != "en":
                    ok_in += pred == g; total_in += 1
        return {"token_accuracy": round(ok / total, 4), "indic_token_accuracy": round(ok_in / total_in, 4),
                "english_token_accuracy": round((ok - ok_in) / (total - total_in), 4), "tokens": total}

    grid = {}
    for a in ANCHORS:
        for en in ENGLISH:
            for sent in SENTENCE:
                L.ANCHOR_MIN, L.ENGLISH_MIN, L.ANCHOR_SENTENCE_MIN = a, en, sent
                one, two = (score(tune[k][:TUNE_LIMIT], new_decode)["token_accuracy"] for k in ("one_indic", "two_indic"))
                grid[f"{a}/{en}/{sent}"] = round(ONE_INDIC_WEIGHT * one + (1 - ONE_INDIC_WEIGHT) * two, 4)
        print("anchor", a, "best so far", max(grid.values()), flush=True)
    best = max(grid, key=grid.get)
    L.ANCHOR_MIN, L.ENGLISH_MIN, L.ANCHOR_SENTENCE_MIN = map(float, best.split("/"))
    out = {
        "note": "Synthetic code-mixed sentences; thresholds chosen on half A, reported on half B once.",
        "selected": {"ANCHOR_MIN": L.ANCHOR_MIN, "ENGLISH_MIN": L.ENGLISH_MIN, "ANCHOR_SENTENCE_MIN": L.ANCHOR_SENTENCE_MIN},
        "sentences": {k: {"tune": len(tune[k]), "final": len(final[k])} for k in tune},
        "tuning_grid": grid,
        "final": {k: {"context_decoder": score(final[k], new_decode), "previous_decoder": score(final[k], old_decode)}
                  for k in final},
    }
    (RESULTS_DIR / "context_lid.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("selected", "sentences", "final")}, indent=1))


if __name__ == "__main__":
    main()
