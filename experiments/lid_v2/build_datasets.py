"""Stage 2: build the LID v2 datasets with provenance, de-duplication and leak-free splits.

Run from the project root:
    .venv\\Scripts\\python experiments\\lid_v2\\build_datasets.py

Reads only datasets/raw/** (never modifies it). Writes datasets/processed/lid_v2/:
    sentences.jsonl.gz        sentence-level data, all splits (train / val / test)
    words.jsonl.gz            word-level data, one row per (romanized string, split)
    codemix_synthetic_test.jsonl.gz   SYNTHETIC token-level code-mixed test sentences (with offsets)
    spelling_variants_test.jsonl.gz   AUGMENTED spelling variants of test sentences (traceable to parents)
    manifest.json             input checksums, rules applied and row counts
No model is trained here.

Split policy
------------
Sentences: upstream splits are kept (Dakshina dev -> train/val, Dakshina test -> test; DravidianCodeMix
train/dev/test -> train/val/test; Tatoeba: the exact v1 permutation, so v1's test sentences stay test).
Duplicates are found with common.norm_key. A key that occurs in train is removed from val and test, and a
key in val is removed from test (train wins, because the v1 models already trained on it, so the test
set stays unseen by both v1 and any v2 model). A key labelled with two different languages anywhere is
removed from every split. Script variants of one Dakshina line (native and romanized) share one group.
Words: upstream lemma-aware splits (Dakshina / Aksharantar) are kept; a romanized string is kept in only
one split, with priority test > val > train, so upstream test sets stay intact.
"""
from __future__ import annotations

import bz2
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
from nlp_lab.data import load_all  # noqa: E402

ALPHA = re.compile(r"^[a-z]+$")
rng_global = np.random.default_rng(C.SEED)

# v1 used exactly these Tatoeba index ranges of the seeded permutation (experiments/train_lid.py).
V1_TATOEBA_TRAIN = (0, 12000)
V1_TATOEBA_TEST = (12000, 15000)
TATOEBA_VAL = (15000, 18000)
TATOEBA_TRAIN_EXTRA = (18000, 60000)      # never seen by v1
TATOEBA_SHORT_TEST_FROM = 60000            # extra short English test sentences, never seen by v1
TATOEBA_SHORT_TEST_N = 1500
AKS_INDICCORP_CAP = 150_000                # per language, machine-mined pairs kept for the training pool
EN_LEX_MIN_COUNT = 10                      # Tatoeba frequency for the English reference lexicon (flags only)


# ===================================================================== inputs
def load_tatoeba() -> list[str]:
    """Identical to experiments/train_lid.py::load_tatoeba (ASCII English sentences, file order)."""
    with bz2.open(C.TATOEBA, "rt", encoding="utf-8") as f:
        sents = [line.rstrip("\n").split("\t", 2)[2] for line in f]
    return [s for s in sents if s.isascii()]


def english_lexicon(eng: list[str]) -> tuple[set[str], Counter]:
    counts = Counter(w for s in eng for w in re.findall(r"[a-z]+", s.lower()))
    return {w for w, c in counts.items() if c >= EN_LEX_MIN_COUNT and len(w) >= 2}, counts


# ================================================================== sentences
def dakshina_sentences() -> list[dict]:
    rows = []
    for lang in C.DAKSHINA_LANGS:
        d = C.DAKSHINA / lang / "romanized"
        for up in ("dev", "test"):
            roman = (d / f"{lang}.romanized.rejoined.{up}.roman.txt").read_text(encoding="utf-8").splitlines()
            native = (d / f"{lang}.romanized.rejoined.{up}.native.txt").read_text(encoding="utf-8").splitlines()
            assert len(roman) == len(native), (lang, up)
            for i, (r, nv) in enumerate(zip(roman, native)):
                group = f"dakshina:{lang}:{up}:{i}"
                for text, form in ((r.strip(), "romanized"), (nv.strip(), "native")):
                    if text:
                        rows.append({"text": text, "label": C.to_v2(lang), "fine_label": lang, "source": "dakshina",
                                     "source_split": up, "source_id": f"{group}:{form}", "group": group,
                                     "variant": form, "licence": "CC BY-SA 4.0"})
    return rows


def dcm_sentences() -> tuple[list[dict], list[dict]]:
    """DravidianCodeMix sentiment comments. Rows labelled not-<lang> go to a separate pool."""
    df = load_all()
    rows, not_lang = [], []
    counters = Counter()
    for _, r in df.iterrows():
        counters[(r.lang, r.split)] += 1
        rid = f"dcm:{r.lang}:{r.split}:{counters[(r.lang, r.split)]}"
        base = {"text": r.text, "fine_label": r.lang, "source": "dravidiancodemix", "source_split": r.split,
                "source_id": rid, "group": rid, "form": r.text_type, "raw_label": r.raw_label,
                "licence": "CC BY 4.0"}
        if str(r.raw_label).strip().lower().startswith("not"):
            not_lang.append(base)
        else:
            rows.append({**base, "label": r.lang})
    return rows, not_lang


def tatoeba_sentences(eng: list[str]) -> list[dict]:
    idx = np.random.default_rng(C.SEED).permutation(len(eng))   # same call as train_lid's first rng use
    rows = []

    def add(i, subset, up):
        rows.append({"text": eng[i], "label": "en", "fine_label": "en", "source": "tatoeba", "source_split": up,
                     "source_id": f"tatoeba:{i}", "group": f"tatoeba:{i}", "form": "romanized",
                     "subset": subset, "licence": "CC BY 2.0 FR"})

    for a, b, subset, up in ((*V1_TATOEBA_TRAIN, "v1-train", "train"), (*V1_TATOEBA_TEST, "v1-test", "test"),
                             (*TATOEBA_VAL, "val", "val"), (*TATOEBA_TRAIN_EXTRA, "train-extra", "train")):
        for i in idx[a:b]:
            add(i, subset, up)
    k = 0
    for i in idx[TATOEBA_SHORT_TEST_FROM:]:
        if C.n_word_tokens(eng[i]) <= 3:
            add(i, "short-extra-test", "test")
            k += 1
            if k == TATOEBA_SHORT_TEST_N:
                break
    return rows


def assign_sentence_splits(rows: list[dict]) -> None:
    for r in rows:
        if r["source"] == "dakshina":
            # Dakshina dev -> train/val by a stable hash of the line group; Dakshina test -> test.
            r["split"] = "test" if r["source_split"] == "test" else ("val" if C.stable_bucket(r["group"]) < 10 else "train")
        elif r["source"] == "dravidiancodemix":
            r["split"] = {"train": "train", "dev": "val", "test": "test"}[r["source_split"]]
        else:
            r["split"] = r["source_split"]


def v1_seen_sentence(r: dict) -> bool:
    """Was this exact row in the v1 sentence-model training data? (v1 trained on Latin-only text.)"""
    if r["source"] == "dakshina":
        return r["source_split"] == "dev" and r["variant"] == "romanized"
    if r["source"] == "dravidiancodemix":
        return r["source_split"] == "train" and r["form"] == "romanized"
    return r.get("subset") == "v1-train"


def quality_flags(r: dict, en_lex: set[str]) -> list[str]:
    flags = []
    words = [t["token"] for t in C.tokens_with_offsets(r["text"]) if t["script"] == "Latin"]
    alpha = [w.lower() for w in words if w.isalpha()]
    if r["label"] != "en" and alpha and all(w in en_lex for w in alpha):
        flags.append("english_lexicon_only")          # e.g. "software", "So good song" labelled Indic
    if r["label"] != "en" and alpha and sum(w in en_lex for w in alpha) / len(alpha) >= 0.5:
        flags.append("mostly_english_lexicon")
    if r["source"] == "dakshina" and r["variant"] == "romanized" and 0 < len(words) <= 3 \
            and all(w[:1].isupper() for w in words):
        flags.append("capitalised_fragment")          # Wikipedia titles / names, e.g. "Shalini Pande"
    if r["form"] == "romanized" and not alpha:
        flags.append("no_latin_words")
    return flags


def dedupe_sentences(rows: list[dict], blocklist: set[str]) -> tuple[list[dict], dict]:
    report = Counter()
    for r in rows:
        r["key"] = C.norm_key(r["text"])
    rows = [r for r in rows if r["key"]]
    # 1. keys labelled with more than one language anywhere -> drop everywhere
    labels_of = defaultdict(set)
    for r in rows:
        labels_of[r["key"]].add(r["label"])
    conflict = {k for k, v in labels_of.items() if len(v) > 1}
    report["cross_language_conflict_rows_removed"] = sum(r["key"] in conflict for r in rows)
    report["cross_language_conflict_keys"] = len(conflict)
    rows = [r for r in rows if r["key"] not in conflict]
    # 2. groups: all members of a group move with the group; a group's split is its first member's
    # 3. cross-split: train wins over val, val over test
    keys_in = {s: {r["key"] for r in rows if r["split"] == s} for s in ("train", "val", "test")}
    kept = []
    for r in rows:
        if r["split"] in ("train", "val") and r["key"] in blocklist:
            report["gold_blocklist_removed"] += 1
            continue
        if r["split"] == "val" and r["key"] in keys_in["train"]:
            report["val_removed_seen_in_train"] += 1
            continue
        if r["split"] == "test" and (r["key"] in keys_in["train"] or r["key"] in keys_in["val"]):
            report["test_removed_seen_in_train_or_val"] += 1
            continue
        kept.append(r)
    # 4. within-split exact-key duplicates: keep the first occurrence
    seen, out = set(), []
    for r in kept:
        k = (r["split"], r["key"])
        if k in seen:
            report[f"within_split_duplicates_removed_{r['split']}"] += 1
            continue
        seen.add(k)
        out.append(r)
    # sanity: no key in two splits
    by_key = defaultdict(set)
    for r in out:
        by_key[r["key"]].add(r["split"])
    assert all(len(s) == 1 for s in by_key.values()), "split leakage"
    return out, dict(report)


# ====================================================================== words
def read_lexicon(lang: str, split: str) -> pd.DataFrame:
    return pd.read_csv(C.DAKSHINA / lang / "lexicons" / f"{lang}.translit.sampled.{split}.tsv", sep="\t", header=None,
                       names=["native", "roman", "count"], quoting=3, dtype=str)


def word_rows(eng: list[str], en_counts: Counter) -> list[dict]:
    rows = []
    for lang in C.DAKSHINA_LANGS:
        for up in ("train", "dev", "test"):
            df = read_lexicon(lang, up)
            for nat, rom, cnt in df.itertuples(index=False):
                w = str(rom).lower()
                if ALPHA.match(w):
                    rows.append({"word": w, "label": C.to_v2(lang), "fine_label": lang, "source": "dakshina-lexicon",
                                 "source_split": up, "native": nat, "attestations": int(cnt) if str(cnt).isdigit() else None,
                                 "human_attested": True, "named_entity": False, "licence": "CC BY-SA 4.0"})
    code = {"kan": "kn", "tam": "ta", "mal": "ml", "tel": "te"}
    rng = np.random.default_rng(C.SEED)
    for al, lang in code.items():
        for up in ("train", "valid", "test"):
            recs = [json.loads(l) for l in open(C.AKSHARANTAR / al / f"{al}_{up}.json", encoding="utf-8")]
            if up == "train":
                mined = [i for i, d in enumerate(recs) if d["source"] == "IndicCorp"]
                keep = set(rng.choice(mined, size=min(AKS_INDICCORP_CAP, len(mined)), replace=False).tolist())
                recs = [d for i, d in enumerate(recs) if d["source"] != "IndicCorp" or i in keep]
            for d in recs:
                src = d["source"]
                if src == "Dakshina":
                    continue                          # the same pairs are read from the Dakshina lexicons above
                w = d["english word"].lower()
                if not ALPHA.match(w):
                    continue
                rows.append({"word": w, "label": lang, "fine_label": lang, "source": f"aksharantar-{src}",
                             "source_split": {"valid": "dev"}.get(up, up), "native": d["native word"], "attestations": None,
                             "human_attested": src in ("AK-Freq", "AK-NEI", "AK-NEF", "Existing"),
                             "named_entity": src in ("AK-NEI", "AK-NEF", "Wikidata"),
                             "licence": "CC BY (manual) / CC0 (mined, existing)"})
    # English vocabulary: same rule and same hash split as v1 (experiments/train_lid.py::hash_split)
    import hashlib
    for w, c in sorted(en_counts.items()):
        if c >= 3 and len(w) >= 2:
            h = int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16) % 10
            up = "train" if h < 8 else ("dev" if h == 8 else "test")
            rows.append({"word": w, "label": "en", "fine_label": "en", "source": "tatoeba-vocab", "source_split": up,
                         "native": None, "attestations": c, "human_attested": True, "named_entity": False,
                         "licence": "CC BY 2.0 FR"})
    return rows


def v1_word_training_strings() -> set[str]:
    """Strings the deployed v1.1 word model was trained on (reconstructed exactly from train_lid.word_data)."""
    sys.path.insert(0, str(C.ROOT / "experiments"))
    import train_lid as T
    wd = T.word_data(T.load_tatoeba())
    return set(wd[wd.split == "train"].word)


def aggregate_words(rows: list[dict], v1_train: set[str]) -> tuple[list[dict], dict]:
    df = pd.DataFrame(rows)
    df["split"] = df["source_split"].map({"train": "train", "dev": "val", "test": "test"})
    rank = {"test": 0, "val": 1, "train": 2}
    best = df.groupby("word")["split"].agg(lambda s: min(s, key=rank.get))
    df["final_split"] = df["word"].map(best)
    moved = df[df.split != df.final_split]
    report = {"rows_in": int(len(df)),
              "rows_moved_to_higher_priority_split": {f"{a}->{b}": int(n) for (a, b), n in
                                                      moved.groupby(["split", "final_split"]).size().items()}}
    out = []
    for (w, sp), g in df.groupby(["word", "final_split"], sort=True):
        g = g[g.split == sp]                                       # labels attested in the split it lives in
        lab = Counter(g.label)
        out.append({"word": w, "split": sp, "labels": sorted(lab), "label_counts": dict(lab),
                    "fine_labels": sorted(set(g.fine_label)), "sources": sorted(set(g.source)),
                    "human_attested": bool(g.human_attested.any()),
                    "machine_mined_only": bool((~g.human_attested).all()),
                    "named_entity": bool(g.named_entity.any()),
                    "ambiguous": len(lab) > 1, "seen_by_v1": w in v1_train, "length": len(w)})
    report["unique_strings"] = len(out)
    return out, report


# ============================================================ synthetic sets
def codemix_synthetic(sent_rows: list[dict], word_out: list[dict], en_lex: set[str], per_lang: int = 1000) -> list[dict]:
    """SYNTHETIC token-level test: held-out Dakshina test sentences (kn/ta/ml/te) with ~30% of words
    replaced by held-out English test words. Gold token labels come from construction. Indic tokens
    that are also common English words (loanwords such as 'screen', 'play') get label 'en_or_loan'
    and are excluded from scoring."""
    rng = np.random.default_rng(C.SEED + 1)
    en_test = sorted(w["word"] for w in word_out if w["split"] == "test" and w["labels"] == ["en"]
                     and len(w["word"]) >= 3 and not w["seen_by_v1"])
    out = []
    for lang in ("kn", "ta", "ml", "te"):
        cands = [r for r in sent_rows if r["split"] == "test" and r["source"] == "dakshina" and r["form"] == "romanized"
                 and r["fine_label"] == lang]
        order = rng.permutation(len(cands))
        k = 0
        for j in order:
            words = [t["token"] for t in C.tokens_with_offsets(cands[j]["text"]) if t["script"] == "Latin" and t["token"].isalpha()]
            if len(words) < 3:
                continue
            words = words[:12]
            toks, gold = [], []
            for w in words:
                if rng.random() < 0.3:
                    toks.append(en_test[int(rng.integers(len(en_test)))]); gold.append("en")
                else:
                    toks.append(w); gold.append("en_or_loan" if w.lower() in en_lex else lang)
            text = " ".join(toks)
            spans = C.tokens_with_offsets(text)
            assert [s["token"] for s in spans] == toks
            out.append({"id": f"cm-syn:{lang}:{k}", "text": text, "matrix_language": lang, "synthetic": True,
                        "parent_source_id": cands[j]["source_id"],
                        "tokens": [{**s, "gold": g} for s, g in zip(spans, gold)]})
            k += 1
            if k == per_lang:
                break
    return out


VOWEL_RULES = [("aa", "a"), ("ee", "i"), ("oo", "u"), ("a", "aa"), ("i", "ee"), ("u", "oo"),
               ("th", "t"), ("dh", "d"), ("zh", "l"), ("sh", "s"), ("v", "w"), ("w", "v"), ("kk", "k"),
               ("tt", "t"), ("ll", "l"), ("nn", "n"), ("e", "a")]


def perturb_word(w: str, rng) -> str | None:
    ops = []
    lw = w.lower()
    for a, b in VOWEL_RULES:
        for m in re.finditer(re.escape(a), lw):
            ops.append(("sub", m.start(), a, b))
    if len(lw) >= 4:
        ops.append(("elong", None, None, None))
        ops.append(("drop_vowel", None, None, None))
    if not ops:
        return None
    op = ops[int(rng.integers(len(ops)))]
    if op[0] == "sub":
        _, i, a, b = op
        nw = lw[:i] + b + lw[i + len(a):]
    elif op[0] == "elong":
        nw = lw + lw[-1] * 2 if lw[-1] in "aeiou" else lw + lw[-1]
    else:
        vs = [i for i, ch in enumerate(lw[1:-1], 1) if ch in "aeiou"]
        if not vs:
            return None
        i = vs[int(rng.integers(len(vs)))]
        nw = lw[:i] + lw[i + 1:]
    return nw if nw != lw else None


def spelling_variants(sent_rows: list[dict], per_lang: int = 400) -> list[dict]:
    """AUGMENTED test-only set: each item is a test sentence with 1-2 words respelled by a documented rule.
    parent_id links every variant to its unmodified test sentence."""
    rng = np.random.default_rng(C.SEED + 2)
    out = []
    for lang in C.PRIMARY:
        cands = [r for r in sent_rows if r["split"] == "test" and r["label"] == lang and r["form"] == "romanized"
                 and not r["quality_flags"] and 1 <= r["n_words"] <= 7]
        order = rng.permutation(len(cands))
        k = 0
        for j in order:
            spans = [t for t in C.tokens_with_offsets(cands[j]["text"]) if t["script"] == "Latin" and t["token"].isalpha()]
            if not spans:
                continue
            text = cands[j]["text"]
            n_change = 1 if len(spans) < 3 else 2
            picks = sorted(rng.choice(len(spans), size=min(n_change, len(spans)), replace=False).tolist(), reverse=True)
            changed = []
            for p in picks:
                s = spans[p]
                nw = perturb_word(s["token"], rng)
                if nw:
                    text = text[:s["start"]] + nw + text[s["end"]:]
                    changed.append({"from": s["token"], "to": nw})
            if not changed:
                continue
            out.append({"id": f"spell:{lang}:{k}", "text": text, "label": lang, "augmented": True,
                        "parent_id": cands[j]["source_id"], "parent_text": cands[j]["text"], "changes": changed,
                        "n_words": C.n_word_tokens(text), "source": cands[j]["source"]})
            k += 1
            if k == per_lang:
                break
    return out


# ======================================================================= main
def main() -> None:
    C.PROCESSED.mkdir(parents=True, exist_ok=True)
    eng = load_tatoeba()
    en_lex, en_counts = english_lexicon(eng)
    blocklist_file = C.GOLD_DIR / "blocklist_keys.txt"
    blocklist = set(blocklist_file.read_text(encoding="utf-8").split("\n")) - {""} if blocklist_file.exists() else set()

    # ---------------- sentences
    dak = dakshina_sentences()
    dcm, dcm_not_lang = dcm_sentences()
    tat = tatoeba_sentences(eng)
    rows = dak + dcm + tat
    for r in rows:
        r["form"] = C.text_type(r["text"])   # romanized / native / mixed_script / other (Unicode script, not source)
    rows = [r for r in rows if r["form"] != "other"]          # no letters at all
    assign_sentence_splits(rows)
    n_before = Counter((r["source"], r["split"]) for r in rows)
    rows, dedup_report = dedupe_sentences(rows, blocklist)
    for r in rows:
        r["n_words"] = C.n_word_tokens(r["text"])
        r["length_bucket"] = C.length_bucket(r["n_words"])
        r["quality_flags"] = quality_flags(r, en_lex)
        r["clean"] = not ({"english_lexicon_only", "capitalised_fragment", "no_latin_words"} & set(r["quality_flags"]))
        r["v1_seen"] = v1_seen_sentence(r)
        r["augmented"] = False
        r["id"] = r["source_id"]
        r.pop("key")
    assert not any(r["v1_seen"] and r["split"] == "test" for r in rows)
    n_sent = C.write_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz", rows)
    C.write_jsonl_gz(C.PROCESSED / "dcm_not_language_pool.jsonl.gz", dcm_not_lang)

    # ---------------- words
    wrows = word_rows(eng, en_counts)
    v1_train = v1_word_training_strings()
    words, word_report = aggregate_words(wrows, v1_train)
    n_words = C.write_jsonl_gz(C.PROCESSED / "words.jsonl.gz", words)

    # ---------------- synthetic / augmented test sets
    cm = codemix_synthetic(rows, words, en_lex)
    C.write_jsonl_gz(C.PROCESSED / "codemix_synthetic_test.jsonl.gz", cm)
    sv = spelling_variants(rows)
    C.write_jsonl_gz(C.PROCESSED / "spelling_variants_test.jsonl.gz", sv)

    inputs = {
        "dakshina_tar": "datasets/downloads/dakshina_full/dakshina_dataset_v1.0.tar",
        "aksharantar": [f"datasets/downloads/aksharantar/{l}.zip" for l in ("kan", "tam", "mal", "tel")],
        "tatoeba": "datasets/raw/tatoeba/eng_sentences.tsv.bz2",
        "dravidiancodemix": "datasets/raw/dravidiancodemix/DravidianCodeMix/*_sentiment_{train,dev,test}.csv",
    }
    manifest = {
        "seed": C.SEED,
        "inputs": inputs,
        "input_sha256": {"tatoeba": C.sha256_file(C.TATOEBA),
                         "dakshina_tar": (C.ROOT / "datasets/downloads/dakshina_full/dakshina_dataset_v1.0.tar.sha256").read_text().split()[0]
                         if (C.ROOT / "datasets/downloads/dakshina_full/dakshina_dataset_v1.0.tar.sha256").exists() else None,
                         "aksharantar_revision": (C.AKSHARANTAR / "REVISION.txt").read_text().strip()},
        "label_space": C.V2_LABELS,
        "parameters": {"tatoeba_ranges": {"v1_train": V1_TATOEBA_TRAIN, "v1_test": V1_TATOEBA_TEST, "val": TATOEBA_VAL,
                                           "train_extra": TATOEBA_TRAIN_EXTRA, "short_test_from": TATOEBA_SHORT_TEST_FROM,
                                           "short_test_n": TATOEBA_SHORT_TEST_N},
                       "aksharantar_indiccorp_cap_per_language": AKS_INDICCORP_CAP,
                       "english_lexicon_min_count": EN_LEX_MIN_COUNT, "english_lexicon_size": len(en_lex)},
        "sentences": {"rows": n_sent, "rows_before_dedup_by_source_split": {f"{a}/{b}": n for (a, b), n in n_before.items()},
                      "dedup": dedup_report, "gold_blocklist_size": len(blocklist)},
        "dcm_not_language_pool": len(dcm_not_lang),
        "words": {"rows": n_words, **word_report},
        "codemix_synthetic_test": len(cm),
        "spelling_variants_test": len(sv),
    }
    (C.PROCESSED / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
