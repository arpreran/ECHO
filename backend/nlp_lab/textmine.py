"""Classical, unsupervised text-mining modules: keywords, topics, similarity, extractive summaries.

None of these modules has a labelled evaluation set in ECHO, so none reports an accuracy. Each result
states the algorithm, its parameters and its limitations. Scores are algorithm scores, not probabilities.

Preprocessing (all modules): ECHO tokenizer (script.py), lowercase for Latin, NFC; stopwords =
sklearn's English list + per-language high-document-frequency words derived from the TRAINING split of
the LID corpora (experiments/textmine/build_resources.py; models/textmine/v1/stopwords.json). Those
derived lists are frequency-based, not curated grammatical lists, and are documented as such.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

import numpy as np
from sklearn.decomposition import NMF, LatentDirichletAllocation
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .paths import MODELS_DIR
from .normalize import romanized_fold
from .script import TOKEN_RE, token_script

RES_DIR = MODELS_DIR / "textmine" / "v1"
SENT_SPLIT = re.compile(r"(?<=[.!?।॥])\s+|\n+")


class InputError(ValueError):
    pass


# ------------------------------------------------------------------ resources
@lru_cache(maxsize=1)
def stopwords() -> dict[str, set[str]]:
    out = {"en": set(ENGLISH_STOP_WORDS)}
    p = RES_DIR / "stopwords.json"
    if p.exists():
        for lang, words in json.loads(p.read_text(encoding="utf-8"))["languages"].items():
            out[lang] = set(words)
    return out


def all_stopwords() -> set[str]:
    s = set()
    for v in stopwords().values():
        s |= v
    return s


@lru_cache(maxsize=1)
def background_idf() -> tuple[dict[str, float], float] | None:
    p = RES_DIR / "background_idf.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    return d["idf"], d["default_idf"]


# ---------------------------------------------------------------- tokenizing
def words(text: str) -> list[tuple[str, int, int]]:
    """(lowercased word, start, end) for tokens that contain a letter."""
    text = unicodedata.normalize("NFC", text)
    out = []
    for m in TOKEN_RE.finditer(text):
        t = m.group(0)
        if any(c.isalpha() for c in t) and token_script(t) not in ("URL",) and not t.startswith("@"):
            out.append((t.lower().lstrip("#"), m.start(), m.end()))
    return out


def sentences(text: str) -> list[tuple[str, int, int]]:
    out, pos = [], 0
    for part in SENT_SPLIT.split(text):
        if part is None:
            continue
        start = text.find(part, pos)
        if part.strip():
            out.append((part.strip(), start, start + len(part)))
        pos = start + len(part)
    return out


def content(w: str, stop: set[str]) -> bool:
    return w not in stop and len(w) > 1 and not w.isdigit()


# ==================================================================== keywords
def keywords(text: str, method: str = "yake", top: int = 10, max_ngram: int = 3) -> dict:
    if len(words(text)) < 3:
        raise InputError("Keyword extraction needs at least 3 words.")
    fn = {"tfidf": _kw_tfidf, "yake": _kw_yake, "textrank": _kw_textrank}[method]
    rows, desc = fn(text, top, max_ngram)
    return {"method": method, "description": desc, "keywords": rows,
            "score_meaning": "higher = more relevant" if method != "yake" else "lower YAKE score = more relevant (rank order shown)",
            "limitations": ["Unsupervised: no labelled keyphrase data for these languages exists in ECHO, so no accuracy is reported.",
                            "Stopwords for kn/ta/ml/te are frequency-derived from training data, not curated lists."]}


def _candidates(ws, stop: set[str], max_ngram: int) -> Counter:
    """Candidate n-grams that start and end with a content word; never cross a sentence boundary.
    `ws` is a list of words or a list of per-sentence word lists."""
    seqs = ws if ws and isinstance(ws[0], list) else [ws]
    c = Counter()
    for seq in seqs:
        for n in range(1, max_ngram + 1):
            for i in range(len(seq) - n + 1):
                g = seq[i:i + n]
                if content(g[0], stop) and content(g[-1], stop) and all(len(x) > 1 for x in g):
                    c[" ".join(g)] += 1
    return c


def sentence_words(text: str) -> list[list[str]]:
    return [[w for w, _, _ in words(s)] for s, _, _ in (sentences(text) or [(text, 0, len(text))])]


def _kw_tfidf(text, top, max_ngram):
    stop = all_stopwords()
    cands = _candidates(sentence_words(text), stop, max_ngram)
    bg = background_idf()
    idf, default = bg if bg else ({}, 1.0)
    scored = []
    for k, tf in cands.items():
        parts = k.split()
        i = float(np.mean([idf.get(p, default) for p in parts]))
        scored.append((k, (1 + math.log(tf)) * i * (1 + 0.15 * (len(parts) - 1)), tf))
    scored.sort(key=lambda x: -x[1])
    return ([{"keyphrase": k, "score": round(float(s), 4), "frequency": f} for k, s, f in scored[:top]],
            "TF-IDF: (1 + log tf) in this text x mean background IDF of the words (IDF from the ECHO training "
            "corpora; unseen words get the maximum IDF), small bonus for multi-word phrases.")


def _kw_yake(text, top, max_ngram):
    """YAKE (Campos et al., 2020) single-document statistics: casing, position, frequency,
    relatedness to context and spread over sentences."""
    stop = all_stopwords()
    sents = sentences(text) or [(text, 0, len(text))]
    raw_tokens = []  # (word_lower, original, sentence index)
    for si, (s, _, _) in enumerate(sents):
        for m in TOKEN_RE.finditer(s):
            t = m.group(0)
            if any(c.isalpha() for c in t):
                raw_tokens.append((t.lower(), t, si))
    if not raw_tokens:
        raise InputError("No words found.")
    tf = Counter(w for w, _, _ in raw_tokens)
    cand_words = [w for w in tf if content(w, stop)]
    if not cand_words:
        raise InputError("Only stopwords found.")
    freqs = np.array([tf[w] for w in cand_words], dtype=float)
    mean_tf, std_tf, max_tf = freqs.mean(), freqs.std(), freqs.max()
    upper = Counter(w for w, o, _ in raw_tokens if o[:1].isupper())
    positions = defaultdict(list)
    for w, _, si in raw_tokens:
        positions[w].append(si)
    left, right = defaultdict(set), defaultdict(set)
    seq = [w for w, _, _ in raw_tokens]
    for i, w in enumerate(seq):
        if i > 0: left[w].add(seq[i - 1])
        if i + 1 < len(seq): right[w].add(seq[i + 1])
    S = {}
    for w in cand_words:
        t_case = upper[w] / (1 + math.log(tf[w]))
        t_pos = math.log(math.log(3 + float(np.median(positions[w]))))
        t_freq = tf[w] / (mean_tf + std_tf)
        t_rel = 1 + (len(left[w]) / tf[w] + len(right[w]) / tf[w]) * tf[w] / max_tf
        t_sent = len(set(positions[w])) / len(sents)
        S[w] = (t_rel * t_pos) / (t_case + t_freq / t_rel + t_sent / t_rel)
    cands = _candidates(sentence_words(text), stop, max_ngram)
    rows = []
    for k, f in cands.items():
        parts = k.split()
        prod = float(np.prod([S.get(p, 1.0) for p in parts]))
        sm = sum(S.get(p, 1.0) for p in parts)
        rows.append((k, prod / (f * (1 + sm)), f))
    rows.sort(key=lambda x: x[1])
    # drop candidates contained in a better-ranked one
    kept = []
    for k, s, f in rows:
        if not any(k in kk.split(" ") or (" " + k + " ") in (" " + kk + " ") for kk, _, _ in kept):
            kept.append((k, s, f))
        if len(kept) == top:
            break
    return ([{"keyphrase": k, "score": round(float(s), 5), "frequency": f} for k, s, f in kept],
            "YAKE (Campos et al., 2020): word features (casing, position, frequency, context relatedness, "
            "sentence spread) combined per candidate n-gram; implemented in ECHO from the paper.")


def _pagerank(W: np.ndarray, d: float = 0.85, iters: int = 100, tol: float = 1e-8) -> np.ndarray:
    n = W.shape[0]
    out = W.sum(axis=1, keepdims=True)
    P = np.divide(W, out, out=np.zeros_like(W), where=out > 0)
    r = np.full(n, 1.0 / n)
    for _ in range(iters):
        nr = (1 - d) / n + d * (P.T @ r + r[(out.ravel() == 0)].sum() / n)
        if np.abs(nr - r).sum() < tol:
            r = nr
            break
        r = nr
    return r


def _kw_textrank(text, top, max_ngram, window: int = 3):
    stop = all_stopwords()
    seq = [w for w, _, _ in words(text)]
    vocab = sorted({w for w in seq if content(w, stop)})
    if len(vocab) < 2:
        raise InputError("TextRank needs at least two distinct content words.")
    ix = {w: i for i, w in enumerate(vocab)}
    W = np.zeros((len(vocab), len(vocab)))
    for i, w in enumerate(seq):
        if w not in ix:
            continue
        for j in range(i + 1, min(i + window, len(seq))):
            v = seq[j]
            if v in ix and v != w:
                W[ix[w], ix[v]] += 1; W[ix[v], ix[w]] += 1
    r = _pagerank(W)
    score = {w: float(r[ix[w]]) for w in vocab}
    cands = _candidates(sentence_words(text), stop, max_ngram)
    rows = [(k, sum(score.get(p, 0) for p in k.split()), f) for k, f in cands.items()
            if all(p in score for p in k.split() if content(p, stop))]
    rows.sort(key=lambda x: -x[1])
    return ([{"keyphrase": k, "score": round(float(s), 5), "frequency": f} for k, s, f in rows[:top]],
            f"TextRank (Mihalcea & Tarau, 2004): PageRank (d=0.85) on a word co-occurrence graph "
            f"(window {window}); a phrase scores the sum of its words' ranks.")


# ================================================================ topic models
def topics(docs: list[str], n_topics: int = 3, method: str = "nmf", top_words: int = 8) -> dict:
    docs = [d for d in (x.strip() for x in docs) if d]
    if len(docs) < 4:
        raise InputError("Topic modeling needs at least 4 documents (one per line).")
    if not 2 <= n_topics <= min(10, len(docs)):
        raise InputError(f"Number of topics must be between 2 and {min(10, len(docs))}.")
    stop = all_stopwords()
    analyzer = lambda t: [w for w, _, _ in words(t) if content(w, stop)]  # noqa: E731
    if method == "lda":
        vec = CountVectorizer(analyzer=analyzer, min_df=1)
    else:
        vec = TfidfVectorizer(analyzer=analyzer, min_df=1, sublinear_tf=True)
    try:
        X = vec.fit_transform(docs)
    except ValueError:   # sklearn: empty vocabulary (documents contain only stopwords/punctuation)
        raise InputError("The documents contain no content words after stopword removal.") from None
    vocab = vec.get_feature_names_out()
    if X.shape[1] < n_topics * 2:
        raise InputError("Too few distinct content words for this number of topics.")
    if method == "lda":
        model = LatentDirichletAllocation(n_components=n_topics, random_state=42, learning_method="batch", max_iter=50)
        D = model.fit_transform(X)
    else:
        model = NMF(n_components=n_topics, random_state=42, init="nndsvda", max_iter=500)
        D = model.fit_transform(X)
        D = D / np.clip(D.sum(axis=1, keepdims=True), 1e-12, None)
    H = model.components_
    binary = (CountVectorizer(analyzer=analyzer, vocabulary=vocab, binary=True).fit_transform(docs)).toarray()
    out_topics = []
    for k in range(n_topics):
        idx = np.argsort(-H[k])[:top_words]
        tw = [vocab[i] for i in idx]
        out_topics.append({"topic": k, "words": [{"word": vocab[i], "weight": round(float(H[k, i]), 4)} for i in idx],
                           "coherence_umass": _umass(binary, idx), "coherence_npmi": _npmi(binary, idx),
                           "documents": int((D.argmax(axis=1) == k).sum()), "label_hint": " / ".join(tw[:3])})
    return {"method": method, "n_topics": n_topics, "n_documents": len(docs), "vocabulary_size": len(vocab),
            "topics": out_topics,
            "document_topics": [{"document": i, "text": docs[i][:160], "topic": int(D[i].argmax()),
                                 "distribution": [round(float(v), 4) for v in D[i]]} for i in range(len(docs))],
            "coherence_note": "UMass and NPMI are computed on the submitted documents themselves (no external "
                              "reference corpus); with few documents they are noisy and only comparable between "
                              "runs on the same input.",
            "description": "LDA (variational Bayes, sklearn) on word counts" if method == "lda"
            else "NMF (sklearn, NNDSVDa init) on sublinear TF-IDF; document weights normalised to sum to 1"}


def _umass(B: np.ndarray, idx) -> float | None:
    s, n = 0.0, 0
    for i in range(1, len(idx)):
        for j in range(i):
            dj = B[:, idx[j]].sum()
            if dj:
                dij = (B[:, idx[i]] * B[:, idx[j]]).sum()
                s += math.log((dij + 1) / dj); n += 1
    return round(s / n, 4) if n else None


def _npmi(B: np.ndarray, idx) -> float | None:
    N = B.shape[0]; s, n = 0.0, 0
    for i in range(1, len(idx)):
        for j in range(i):
            pi, pj = B[:, idx[i]].mean(), B[:, idx[j]].mean()
            pij = (B[:, idx[i]] * B[:, idx[j]]).sum() / N
            if pi and pj:
                if pij == 0:
                    s += -1.0
                elif pij == 1:
                    s += 1.0
                else:
                    s += math.log(pij / (pi * pj)) / -math.log(pij)
                n += 1
    return round(s / n, 4) if n else None


# ================================================================== similarity
DUPLICATE = 0.95
NEAR_DUPLICATE = 0.80


def similarity(texts: list[str]) -> dict:
    texts = [t for t in (x.strip() for x in texts) if t]
    if len(texts) < 2:
        raise InputError("Give at least two texts.")
    if len(texts) > 50:
        raise InputError("At most 50 texts.")
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, sublinear_tf=True).fit_transform(texts)
    stop = all_stopwords()
    try:
        word = TfidfVectorizer(analyzer=lambda t: [w for w, _, _ in words(t) if content(w, stop)]).fit_transform(texts)
        Sw = cosine_similarity(word)
    except ValueError:
        Sw = np.zeros((len(texts), len(texts)))
    Sc = cosine_similarity(char)
    folded = [" ".join(romanized_fold(w) if w.isascii() else w for w, _, _ in words(t)) or t for t in texts]
    Sf = cosine_similarity(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True).fit_transform(folded))
    pairs = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a = {w for w, _, _ in words(texts[i])}; b = {w for w, _, _ in words(texts[j])}
            jac = len(a & b) / len(a | b) if a | b else 0.0
            exact = " ".join(texts[i].lower().split()) == " ".join(texts[j].lower().split())
            c = float(Sc[i, j])
            pairs.append({"a": i, "b": j, "char_tfidf_cosine": round(c, 4), "word_tfidf_cosine": round(float(Sw[i, j]), 4),
                          "folded_char_cosine": round(float(Sf[i, j]), 4),
                          "word_jaccard": round(jac, 4),
                          "verdict": "exact duplicate" if exact else "duplicate" if c >= DUPLICATE
                          else "near duplicate" if c >= NEAR_DUPLICATE else "different"})
    pairs.sort(key=lambda p: -p["char_tfidf_cosine"])
    return {"texts": texts, "pairs": pairs, "matrix_char_cosine": np.round(Sc, 4).tolist(),
            "thresholds": {"duplicate": DUPLICATE, "near_duplicate": NEAR_DUPLICATE},
            "folding": "folded_char_cosine applies ECHO's romanized spelling fold (repeated letters collapsed; "
                       "ph->f, w->v, q->k, ck->k, z->j) to Latin words first, so spelling variants such as "
                       "'naanu'/'nanu' match; the verdict uses the unfolded character cosine.",
            "limitations": ["LEXICAL similarity only: two sentences with the same meaning in different words or "
                            "languages can score low, and texts sharing words can score high with different meanings.",
                            "Duplicate thresholds are fixed heuristics, not tuned on labelled duplicate pairs.",
                            "IDF is computed over the submitted texts only."]}


# =============================================================== summarization
def summarize(text: str, n_sentences: int | None = None, ratio: float | None = None, redundancy: float = 0.7) -> dict:
    sents = sentences(text)
    if len(sents) < 2:
        raise InputError("Summarization needs at least two sentences.")
    n = n_sentences or max(1, round(len(sents) * (ratio or 0.3)))
    n = min(n, len(sents))
    X = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True).fit_transform([s for s, _, _ in sents])
    S = cosine_similarity(X)
    np.fill_diagonal(S, 0)
    r = _pagerank(S)
    order = list(np.argsort(-r))
    chosen = []
    for i in order:   # greedy redundancy filter (MMR-style hard cut)
        if all(S[i, j] < redundancy for j in chosen):
            chosen.append(int(i))
        if len(chosen) == n:
            break
    chosen.sort()
    return {"summary": " ".join(sents[i][0] for i in chosen),
            "sentences": [{"index": i, "text": s, "start": a, "end": b, "textrank_score": round(float(r[i]), 5),
                           "selected": i in chosen} for i, (s, a, b) in enumerate(sents)],
            "n_input_sentences": len(sents), "n_selected": len(chosen),
            "method": f"Extractive TextRank: PageRank over a sentence graph weighted by character 2-4-gram TF-IDF "
                      f"cosine; a sentence is skipped if its cosine to an already selected sentence is >= {redundancy}. "
                      f"Selected sentences are returned in source order and unchanged.",
            "limitations": ["Extractive only: the summary contains source sentences verbatim, so it cannot add claims, "
                            "but it can drop context (e.g. a pronoun's referent).",
                            "No reference summaries exist for these languages in ECHO, so no ROUGE is reported.",
                            "Sentence splitting uses . ! ? danda and newlines; texts without punctuation form one sentence."]}
