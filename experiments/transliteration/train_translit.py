"""Train and evaluate the romanized -> native transliterators (kn, ta, ml, te).

    python experiments/transliteration/train_translit.py            # all four languages, in parallel
    python experiments/transliteration/train_translit.py --lang kn

Data: Dakshina v1.0 romanization lexicons (Roark et al., 2020; CC BY-SA 4.0), human-attested
romanizations of native Wikipedia words. Upstream splits are used as-is: train -> channel + LM +
attested lexicon; dev -> LM-weight selection; test -> reported metrics. Dakshina splits are disjoint
by native word, so test words are unseen by the attested lexicon.
Secondary test: Aksharantar test split (AI4Bharat; CC BY for manually collected data), restricted to
pairs whose native word is NOT in the Dakshina training lexicon.

Outputs: models/transliteration/v1/<lang>.joblib, experiments/results/transliteration/<lang>.json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import unicodedata
from functools import lru_cache
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab.transliterate import MAX_CHUNK, NgramLM, Transliterator, unit_kind  # noqa: E402

DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0"
AKS = ROOT / "datasets" / "raw" / "aksharantar"
AKS_CODE = {"kn": "kan", "ta": "tam", "ml": "mal", "te": "tel"}
OUT_MODELS = ROOT / "models" / "transliteration" / "v1"
OUT_RES = ROOT / "experiments" / "results" / "transliteration"
SEED = 42
LEN_PRIOR = {0: 0.1, 1: 0.5, 2: 0.3, 3: 0.1}


def read_lex(lang: str, split: str) -> list[tuple[str, str, int]]:
    rows = []
    with open(DAK / lang / "lexicons" / f"{lang}.translit.sampled.{split}.tsv", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1].isascii() and parts[1].isalpha():
                rows.append((parts[0], parts[1].lower(), int(parts[2]) if len(parts) > 2 else 1))
    return rows


# ------------------------------------------------------------------ EM alignment
VOWELS = set("aeiou")
CLUSTERS = {"ng", "nj", "ny", "zh", "tr", "ks"}


@lru_cache(maxsize=None)
def allowed(u: str, chunk: str) -> bool:
    """Phonological constraints on alignments (keeps EM from letting a consonant swallow its
    neighbours' vowels, e.g. KA -> 'ak'). Empty chunks are allowed for every unit."""
    if not chunk:
        return True
    k = unit_kind(u)
    if k == "consonant":   # consonant letters, optionally followed by the inherent vowel 'a'
        body = chunk[:-1] if len(chunk) > 1 and chunk[-1] == "a" else chunk
        return chunk[0] not in VOWELS and not (set(body) & VOWELS) and (
            len(body) == 1 or (len(body) == 2 and (body[1] == "h" or body[0] == body[1] or body in CLUSTERS)))
    if k == "vowel":
        return set(chunk) <= VOWELS | {"y"}
    if k == "vocalic":
        return chunk[0] in "rl" or set(chunk) <= VOWELS
    if k == "virama":
        return chunk in ("u", "a", "e", "i")
    if k == "nasal":
        return chunk in ("m", "n", "ng", "h", "mm", "nn")
    return False

def forward_backward(u: str, r: str, logp) -> dict:
    """Expected counts of (unit, chunk) for one pair under the current channel (log-space)."""
    m, n = len(u), len(r)
    NEG = -1e30
    F = np.full((m + 1, n + 1), NEG); F[0, 0] = 0.0
    for i in range(1, m + 1):
        for j in range(0, n + 1):
            best = []
            for L in range(0, min(MAX_CHUNK, j) + 1):
                if F[i - 1, j - L] > NEG:
                    best.append(F[i - 1, j - L] + logp(u[i - 1], r[j - L:j]))
            if best:
                mx = max(best); F[i, j] = mx + math.log(sum(math.exp(b - mx) for b in best))
    if F[m, n] < -1e8:      # no alignment satisfies the constraints (e.g. 'france' for a Tamil spelling)
        return {}
    B = np.full((m + 1, n + 1), NEG); B[m, n] = 0.0
    for i in range(m - 1, -1, -1):
        for j in range(n, -1, -1):
            best = []
            for L in range(0, min(MAX_CHUNK, n - j) + 1):
                if B[i + 1, j + L] > NEG:
                    best.append(B[i + 1, j + L] + logp(u[i], r[j:j + L]))
            if best:
                mx = max(best); B[i, j] = mx + math.log(sum(math.exp(b - mx) for b in best))
    Z = F[m, n]
    out = defaultdict(float)
    for i in range(1, m + 1):
        for j in range(0, n + 1):
            for L in range(0, min(MAX_CHUNK, j) + 1):
                a = F[i - 1, j - L]
                if a <= NEG or B[i, j] <= NEG:
                    continue
                post = math.exp(a + logp(u[i - 1], r[j - L:j]) + B[i, j] - Z)
                if post > 1e-6:
                    out[(u[i - 1], r[j - L:j])] += post
    return out


def train_channel(pairs: list[tuple[str, str]], iters: int = 4) -> dict:
    channel: dict[str, dict[str, float]] = {}

    def logp(unit, chunk):
        if not allowed(unit, chunk):
            return -1e9
        d = channel.get(unit)
        if d is None:   # initial iteration: length prior only
            return math.log(LEN_PRIOR[len(chunk)])
        return math.log(d.get(chunk, 1e-7))

    for it in range(iters):
        counts: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        for u, r in pairs:
            for (unit, chunk), c in forward_backward(u, r, logp).items():
                counts[unit][chunk] += c
        channel = {unit: {ch: c / sum(d.values()) for ch, c in d.items()} for unit, d in counts.items()}
        print(f"  EM iteration {it + 1}/{iters}: {len(channel)} units", flush=True)
    return channel


# ------------------------------------------------------------------- evaluation
def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def evaluate(t: Transliterator, gold: dict[str, set[str]], lm_weight: float, k: int = 5, use_lexicon=False) -> dict:
    top1 = topk = 0; cer = []; t0 = time.time()
    for roman, natives in gold.items():
        if use_lexicon:
            cands = [c["text"] for c in t.candidates(roman, k)]
        else:
            cands = [s for s, _ in t.decode(roman, k=k, lm_weight=lm_weight)]
        if cands and cands[0] in natives:
            top1 += 1
        if any(c in natives for c in cands):
            topk += 1
        best = cands[0] if cands else ""
        cer.append(min(edit_distance(best, g) / max(len(g), 1) for g in natives))
    n = len(gold)
    return {"n_inputs": n, "top1_accuracy": round(top1 / n, 4), f"top{k}_accuracy": round(topk / n, 4),
            "cer_top1": round(float(np.mean(cer)), 4), "ms_per_word": round(1000 * (time.time() - t0) / n, 2)}


def gold_map(rows) -> dict[str, set[str]]:
    g = defaultdict(set)
    for native, roman, _ in rows:
        g[roman].add(native)
    return dict(g)


def run(lang: str) -> dict:
    t0 = time.time()
    train, dev, test = (read_lex(lang, s) for s in ("train", "dev", "test"))
    print(lang, "pairs", len(train), len(dev), len(test), flush=True)
    channel = train_channel([(n, r) for n, r, _ in train])
    lm = NgramLM.train(sorted({n for n, _, _ in train}), order=5)
    lexicon = defaultdict(dict)
    for n, r, c in train:
        lexicon[r][n] = lexicon[r].get(n, 0) + c
    lexicon = {r: sorted(d.items(), key=lambda kv: -kv[1]) for r, d in lexicon.items()}
    meta = {"language": lang, "train_pairs": len(train), "units": len(channel), "lm_order": 5,
            "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "data": "Dakshina v1.0 lexicons (train split)"}
    t = Transliterator(lang, channel, lm, lexicon, meta)
    rng = np.random.default_rng(SEED)
    dev_g = gold_map(dev); keys = sorted(dev_g); keys = [keys[i] for i in rng.permutation(len(keys))[:800]]
    sweep = {}
    for w in (0.6, 1.0, 1.5):
        sweep[str(w)] = evaluate(t, {k_: dev_g[k_] for k_ in keys}, w)
        print(lang, "dev lm_weight", w, sweep[str(w)], flush=True)
    best_w = float(max(sweep, key=lambda k_: sweep[k_]["top1_accuracy"]))
    test_g = gold_map(test)
    res = {"language": lang, "lm_weight_sweep_dev": sweep, "selected_lm_weight": best_w,
           "dakshina_test": evaluate(t, test_g, best_w),
           "notes": ["Dakshina test native words are disjoint from training; the attested lexicon cannot help, "
                     "so these numbers measure the channel + LM model alone.",
                     "An input counts as correct if the candidate matches any attested native form for that romanization."]}
    # secondary test: Aksharantar, native words unseen in Dakshina train
    ap = AKS / AKS_CODE[lang] / f"{AKS_CODE[lang]}_test.json"
    if ap.exists():
        seen = {n for n, _, _ in train}
        rows = []
        with open(ap, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                r = d["english word"].lower()
                if r.isascii() and r.isalpha() and d["native word"] not in seen:
                    rows.append((d["native word"], r, 1))
        g = gold_map(rows); ks = sorted(g); ks = [ks[i] for i in rng.permutation(len(ks))[:2000]]
        res["aksharantar_test_sample"] = {**evaluate(t, {k_: g[k_] for k_ in ks}, best_w),
                                          "sampled_from": len(g), "seed": SEED}
    meta.update({"lm_weight": best_w, "test_top1": res["dakshina_test"]["top1_accuracy"],
                 "test_top5": res["dakshina_test"]["top5_accuracy"], "test_cer": res["dakshina_test"]["cer_top1"]})
    OUT_MODELS.mkdir(parents=True, exist_ok=True); OUT_RES.mkdir(parents=True, exist_ok=True)
    joblib.dump({"channel": channel, "lm_order": lm.order, "lm_counts": lm.counts, "lm_vocab": lm.vocab,
                 "lexicon": lexicon, "meta": meta}, OUT_MODELS / f"{lang}.joblib", compress=3)
    res["train_seconds"] = round(time.time() - t0, 1)
    (OUT_RES / f"{lang}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(lang, "done", res["dakshina_test"], flush=True)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=["kn", "ta", "ml", "te"])
    a = ap.parse_args()
    langs = [a.lang] if a.lang else ["kn", "ta", "ml", "te"]
    if len(langs) == 1:
        run(langs[0])
    else:
        with ProcessPoolExecutor(4) as ex:
            list(ex.map(run, langs))


if __name__ == "__main__":
    main()
