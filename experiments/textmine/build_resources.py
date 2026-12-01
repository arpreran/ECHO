"""Build data-derived resources for the text-mining modules (backend/nlp_lab/textmine.py).

    python experiments/textmine/build_resources.py

Reads only the TRAINING split of datasets/processed/lid_v2/sentences.jsonl.gz.
  * stopwords.json: for kn/ta/ml/te (romanized and native script separately) the 60 words with the highest
    document frequency in Dakshina training sentences (Wikipedia-style text, so function words dominate),
    keeping words with document frequency >= 2% and, for romanized lists, excluding English-lexicon words.
    These are frequency-derived lists: they contain mostly function words but also some frequent content words.
  * background_idf.json: smoothed IDF, log((1+N)/(1+df)) + 1, of the 100k most frequent word types over all
    training sentences (Dakshina, DravidianCodeMix, Tatoeba), lowercased; default_idf for unseen words.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments" / "lid_v2"))
sys.path.insert(0, str(ROOT / "backend"))
import common as C  # noqa: E402
from nlp_lab.textmine import words  # noqa: E402

OUT = ROOT / "models" / "textmine" / "v1"


def main():
    rows = [r for r in C.read_jsonl_gz(C.PROCESSED / "sentences.jsonl.gz") if r["split"] == "train"]
    en_df = Counter()
    for r in rows:
        if r["label"] == "en":
            en_df.update({w for w, _, _ in words(r["text"])})
    en_lex = {w for w, c in en_df.items() if c >= 10}
    stop = {}
    for lang in ("kn", "ta", "ml", "te"):
        for form in ("romanized", "native"):
            docs = [r for r in rows if r["label"] == lang and r["source"] == "dakshina" and r["form"] == form]
            df = Counter()
            for r in docs:
                df.update({w for w, _, _ in words(r["text"])})
            keep = [w for w, c in df.most_common(400) if c / len(docs) >= 0.02 and len(w) > 1
                    and not (form == "romanized" and w in en_lex)][:60]
            stop.setdefault(lang, []).extend(keep)
            print(lang, form, len(docs), keep[:15])
    df, N = Counter(), len(rows)
    for r in rows:
        df.update({w for w, _, _ in words(r["text"])})
    top = df.most_common(100_000)
    idf = {w: round(math.log((1 + N) / (1 + c)) + 1, 4) for w, c in top}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "stopwords.json").write_text(json.dumps({
        "method": "top-60 document-frequency words (df >= 2%) in Dakshina training sentences per language and script; "
                  "romanized lists exclude words in the English (Tatoeba-train, count >= 10) lexicon",
        "languages": stop}, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "background_idf.json").write_text(json.dumps({
        "n_documents": N, "formula": "log((1+N)/(1+df)) + 1", "default_idf": round(math.log(1 + N) + 1, 4),
        "idf": idf}, ensure_ascii=False), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
