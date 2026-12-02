"""Stage 2: leakage and split-integrity audit (read only; no training).

    E:\\ECHO\\.venv\\Scripts\\python experiments\\sentiment_v2_research\\stage2\\leakage_audit.py

A. Kannada candidate vs every corpus a v2 model could train or tune on: DravidianCodeMix sentiment (kn/ta/ml,
   all splits, incl. Mixed_feelings and not-<lang> rows), DravidianCodeMix offensive (kn), Dakshina kn
   Wikipedia sentences (dev + test, native + romanized), IndicSentiment kn (validation + test).
B. DravidianCodeMix split integrity after the production cleaning (data.clean_for_sentiment): residual
   cross-split duplicates under a stronger normalisation, and approximate near-duplicates (char 5-gram Jaccard).
C. DravidianCodeMix offensive files vs sentiment splits (same YouTube comments, different task).
D. Label inventory per language incl. Mixed_feelings (4-class feasibility).
E. IndicSentiment kn validation vs test overlap.
Writes experiments/sentiment_v2_research/stage2/results/leakage_audit.json (counts and ids; corpus text only
for the few near-duplicate examples).
"""
from __future__ import annotations

import csv, io, json, sys, time, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from nlp_lab.data import DCM_DIR, clean_for_sentiment, load_all, parse_line, canonical_raw_label  # noqa: E402

OUT = Path(__file__).resolve().parent / "results" / "leakage_audit.json"
CAND = ROOT / "datasets" / "gold" / "kn_sentiment_gold_candidate_v1.0.csv"
DAK = ROOT / "datasets" / "raw" / "dakshina_v1.0_full" / "dakshina_dataset_v1.0" / "kn" / "romanized"
ISENT = ROOT / "datasets" / "downloads" / "indicsentiment_kn"
NEAR, SIMILAR = 0.8, 0.5


def key(t: str) -> str:
    """Strong normalisation: NFC, no joiners, lower case, letters/marks/digits only, runs of >2 equal chars -> 2."""
    t = unicodedata.normalize("NFC", t).replace("\u200c", "").replace("\u200d", "").lower()
    t = "".join(ch if unicodedata.category(ch)[0] in "LMN" else " " for ch in t)
    out = []
    for ch in t:
        if len(out) >= 2 and out[-1] == ch and out[-2] == ch:
            continue
        out.append(ch)
    return " ".join("".join(out).split())


def grams(k: str, n: int = 5) -> set[str]:
    s = f" {k} "
    return {s[i:i + n] for i in range(max(1, len(s) - n + 1))}


def jacc(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def read_task_file(path: Path) -> list[str]:
    """Offensive files: ta/ml lines are 'text<TAB>label<TAB>' (trailing tab), which data.parse_line misreads
    as text='text<TAB>label'. Take the first tab field when the line has tabs."""
    out = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if "\t" in line:
                parts = line.rstrip("\r\n").split("\t")
                if i == 0 and parts[0].strip().lower() in ("text", "comment"):
                    continue
                if parts[0].strip():
                    out.append(unicodedata.normalize("NFC", parts[0].strip()))
                continue
            p = parse_line(line)
            if p and not (i == 0 and canonical_raw_label(p[1]) in ("category", "label")):
                out.append(unicodedata.normalize("NFC", p[0]))
    return out


class Index:
    """Approximate near-duplicate search: each query is compared with corpus rows sharing one of its rarest grams."""

    def __init__(self, texts: list[str], n_rare: int = 10):
        self.g = [grams(key(t)) for t in texts]
        self.df = Counter(x for g in self.g for x in g)
        self.post = defaultdict(list)
        for i, g in enumerate(self.g):
            for x in g:
                self.post[x].append(i)
        self.n_rare = n_rare

    def best(self, q: str) -> tuple[float, int]:
        gq = grams(key(q))
        rare = sorted((x for x in gq if x in self.df), key=lambda x: self.df[x])[: self.n_rare]
        cand = {i for x in rare for i in self.post[x][:5000]}
        best = max(((jacc(gq, self.g[i]), i) for i in cand), default=(0.0, -1))
        return round(best[0], 4), best[1]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    t0 = time.time()
    res: dict = {"thresholds": {"near_duplicate_jaccard": NEAR, "similar_jaccard": SIMILAR,
                                "normalisation": key.__doc__, "method": Index.__doc__}}
    cand = list(csv.DictReader(io.StringIO(CAND.read_bytes().decode("utf-8-sig"), newline="")))

    # ------------------------------------------------------------ corpora
    raw = load_all()                                   # all DCM sentiment rows incl. mixed / not-lang
    corpora: dict[str, list[str]] = {}
    for (lang, split), g in raw.groupby(["lang", "split"]):
        corpora[f"dcm_sentiment_{lang}_{split}"] = g.text.tolist()
    for split in ("train", "dev", "test"):
        corpora[f"dcm_offensive_kn_{split}"] = read_task_file(DCM_DIR / f"kannada_offensive_{split}.csv")
    for split in ("dev", "test"):
        for form in ("native", "roman"):
            corpora[f"dakshina_kn_{split}_{form}"] = [l.strip() for l in open(DAK / f"kn.romanized.rejoined.{split}.{form}.txt", encoding="utf-8") if l.strip()]
    for split in ("validation", "test"):
        corpora[f"indicsentiment_kn_{split}"] = [json.loads(l)["INDIC REVIEW"] or "" for l in open(ISENT / f"kn_{split}.jsonl", encoding="utf-8") if l.strip()]

    # ------------------------------------------------------------ A. candidate vs corpora
    ck = {r["id"]: key(r["text"]) for r in cand}
    a = {}
    for name, texts in corpora.items():
        keys = {key(t) for t in texts}
        exact = sorted(i for i, k in ck.items() if k in keys)
        idx = Index(texts)
        scored = [(r["id"], *idx.best(r["text"])) for r in cand]
        near = [(i, s, texts[j]) for i, s, j in scored if s >= NEAR and i not in exact]
        sim = sum(1 for _, s, _ in scored if SIMILAR <= s < NEAR)
        a[name] = {"corpus_rows": len(texts), "exact_after_normalisation": exact, "near_duplicates": len(near),
                   "similar_0.5_to_0.8": sim, "max_jaccard": max(s for _, s, _ in scored),
                   "near_duplicate_examples": [{"id": i, "jaccard": s, "corpus_text": t[:160]} for i, s, t in near[:10]]}
        print(f"A {name:32s} rows={len(texts):6d} exact={len(exact)} near={len(near)} similar={sim} max={a[name]['max_jaccard']}")
    res["A_candidate_vs_corpora"] = a
    # within-candidate near-duplicates (minimal pairs are intentional; listed for the record)
    cg = {r["id"]: grams(ck[r["id"]]) for r in cand}
    ids = list(cg)
    pairs = [(ids[i], ids[j], round(jacc(cg[ids[i]], cg[ids[j]]), 3)) for i in range(len(ids)) for j in range(i + 1, len(ids))
             if jacc(cg[ids[i]], cg[ids[j]]) >= 0.6]
    by_id = {r["id"]: r for r in cand}
    res["A_within_candidate_pairs_jaccard_ge_0.6"] = [
        {"a": x, "b": y, "jaccard": s, "labels": [by_id[x]["adjudicated_label"], by_id[y]["adjudicated_label"]],
         "categories": [by_id[x]["category"], by_id[y]["category"]]} for x, y, s in pairs]
    print(f"A within-candidate pairs (J>=0.6): {len(pairs)}")

    # ------------------------------------------------------------ B. DCM split integrity after production cleaning
    clean, report = clean_for_sentiment(raw)
    b = {"production_cleaning_report": report}
    for lang, g in clean.groupby("lang"):
        sp = {s: g[g.split == s] for s in ("train", "dev", "test")}
        keys = {s: Counter(sp[s].text.map(key)) for s in sp}
        lab = {s: dict(zip(sp[s].text.map(key), sp[s].label)) for s in sp}
        r = {}
        for x, y in (("test", "train"), ("dev", "train"), ("test", "dev")):
            shared = set(keys[x]) & set(keys[y])
            r[f"{x}_in_{y}_strong_key"] = {"rows": int(sum(keys[x][k] for k in shared)),
                                          "label_conflicts": int(sum(lab[x][k] != lab[y][k] for k in shared))}
        within = {s: int(sum(n - 1 for n in keys[s].values() if n > 1)) for s in sp}
        r["within_split_duplicates_strong_key"] = within
        idx = Index(sp["train"].text.tolist())
        tr_lab = sp["train"].label.tolist()
        near, near_conf = 0, 0
        for t, l in zip(sp["test"].text, sp["test"].label):
            s, j = idx.best(t)
            if s >= NEAR and key(t) not in keys["train"]:
                near += 1; near_conf += tr_lab[j] != l
        r["test_near_duplicates_of_train_not_exact"] = {"rows": near, "label_conflicts": near_conf, "test_rows": len(sp["test"])}
        b[lang] = r
        print(f"B {lang}: {r}")
    res["B_dcm_split_integrity"] = b

    # ------------------------------------------------------------ C. offensive files vs sentiment splits (kn, ta, ml)
    off_names = {"kn": "kannada_offensive", "ta": "tamil_offensive_full", "ml": "mal_full_offensive"}
    c = {}
    for lang, stem in off_names.items():
        sent = {s: {key(t) for t in raw[(raw.lang == lang) & (raw.split == s)].text} for s in ("train", "dev", "test")}
        row = {}
        for osplit in ("train", "dev", "test"):
            ok = {key(t) for t in read_task_file(DCM_DIR / f"{stem}_{osplit}.csv")}
            row[f"offensive_{osplit}"] = {f"in_sentiment_{s}": len(ok & sent[s]) for s in sent} | {"rows": len(ok)}
        c[lang] = row
        print(f"C {lang}: {row}")
    res["C_offensive_vs_sentiment"] = c

    # ------------------------------------------------------------ D. label inventory incl. Mixed_feelings
    d = {}
    for (lang, split), g in raw.groupby(["lang", "split"]):
        d.setdefault(lang, {})[split] = dict(Counter(g.raw_label.map(canonical_raw_label)).most_common())
    d["text_type_of_mixed_feelings"] = {lang: dict(Counter(raw[(raw.lang == lang) & (raw.raw_label.map(canonical_raw_label).isin(["mixed_feelings", "mixed feelings"]))].text_type))
                                       for lang in ("kn", "ta", "ml")}
    d["clean_text_type_by_label"] = {lang: {lab: dict(Counter(g[g.label == lab].text_type)) for lab in ("positive", "negative", "neutral")}
                                     for lang, g in clean.groupby("lang")}
    res["D_label_inventory"] = d
    print("D", json.dumps(d, ensure_ascii=False)[:900])

    # ------------------------------------------------------------ E. IndicSentiment val vs test
    v = {key(t) for t in corpora["indicsentiment_kn_validation"]}
    te = [key(t) for t in corpora["indicsentiment_kn_test"]]
    empty = sum(1 for t in corpora["indicsentiment_kn_test"] if not t.strip())
    res["E_indicsentiment_kn"] = {"test_in_validation_exact": sum(k in v for k in te), "test_empty_text": empty,
                                  "test_duplicates": len(te) - len(set(te))}
    print("E", res["E_indicsentiment_kn"])
    res["seconds"] = round(time.time() - t0, 1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", OUT.relative_to(ROOT), res["seconds"], "s")


if __name__ == "__main__":
    main()
