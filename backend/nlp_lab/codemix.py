"""Code-mixing statistics computed from word-level language tags.

Script and language are kept apart: 'kn_rom' and 'kn' are the same language
(Kannada) in different scripts, so mixing indices use the base language.

Metrics:
  CMI      - Code-Mixing Index, Das & Gambäck (2014).
  M-index  - Multilingual index, Barnett et al. (2000).
  I-index  - Integration index (switch points / (n-1)), Guzmán et al. (2017).
"""
from __future__ import annotations

from collections import Counter

INDIC_LANGS = ("kn", "ta", "ml", "te", "hi", "mr", "gu", "pa", "bn", "ur", "sd", "si")
BASE = {"en": "en", **{l: l for l in INDIC_LANGS}, **{f"{l}_rom": l for l in INDIC_LANGS}}


def stats(tags: list[str]) -> dict:
    n = len(tags)
    lang_tags = [BASE[t] for t in tags if t in BASE]
    u = n - len(lang_tags)  # language-independent / unsupported tokens
    counts = Counter(lang_tags)
    total = len(lang_tags)
    dist = {k: round(v / total, 4) for k, v in counts.most_common()} if total else {}

    cmi = 0.0
    if total:
        cmi = 100.0 * (1 - max(counts.values()) / total)

    k = len(counts)
    m_index = 0.0
    if k > 1:
        s = sum(p * p for p in dist.values())
        m_index = (1 - s) / ((k - 1) * s)

    switches = sum(1 for a, b in zip(lang_tags, lang_tags[1:]) if a != b)
    i_index = switches / (total - 1) if total > 1 else 0.0

    # Spans of consecutive same-language tokens (over the language tokens only).
    spans: list[dict] = []
    for t in lang_tags:
        if spans and spans[-1]["lang"] == t:
            spans[-1]["length"] += 1
        else:
            spans.append({"lang": t, "length": 1})

    return {
        "tokens": n,
        "language_tokens": total,
        "language_independent_tokens": u,
        "language_distribution": dist,
        "languages": list(counts),
        "is_code_mixed": k > 1,
        "cmi": round(cmi, 2),
        "m_index": round(m_index, 4),
        "i_index": round(i_index, 4),
        "switch_points": switches,
        "spans": spans,
    }


def scripts_mixing(tags_with_scripts: list[tuple[str, str]]) -> dict:
    """Script distribution over language tokens (Latin vs native)."""
    c = Counter(s for t, s in tags_with_scripts if t in BASE)
    total = sum(c.values())
    return {k: round(v / total, 4) for k, v in c.items()} if total else {}


# ============================================================ v2 (NLP Lab 2.0)
V2_LANGS = ("en", "kn", "ta", "ml", "te", "other_indic")
MIN_LANGUAGE_TOKENS = 2

METRIC_DEFINITIONS = {
    "token_sets": "n = all tokens; u = language-independent tokens (numbers, punctuation, emoji, URLs, mentions) "
                  "plus mixed-script/unsupported tokens; N = n - u language tokens. Script is not part of the "
                  "language: Kannada in Kannada script and in Latin letters are both 'kn'. 'other_indic' counts as "
                  "one language. Uncertain tokens are counted with their best label and reported separately.",
    "cmi": "Code-Mixing Index (Das & Gambäck, 2014): CMI = 100 x (1 - max_i(w_i) / N), w_i = tokens of language i. "
           "0 = monolingual; for k languages the maximum is 100 x (1 - 1/k).",
    "m_index": "M-index (Barnett et al., 2000): M = (1 - sum_j p_j^2) / ((k - 1) x sum_j p_j^2), p_j = share of "
               "language j among the N language tokens, k = number of languages OBSERVED in the text (k >= 2). "
               "0 = monolingual, 1 = perfectly even mix. Defined as 0 when k = 1.",
    "i_index": "I-index (Guzmán et al., 2017): switch points / (N - 1), counting a switch between consecutive "
               "LANGUAGE tokens (language-independent tokens are skipped, not treated as boundaries).",
    "insufficient": f"If N < {MIN_LANGUAGE_TOKENS}, no index is computed (status 'insufficient_tokens'): one word "
                    "cannot show mixing.",
}


def metrics_v2(labels: list[str | None], uncertain: list[bool] | None = None) -> dict:
    """Code-mixing metrics over v2 token labels (see METRIC_DEFINITIONS)."""
    uncertain = uncertain or [False] * len(labels)
    lang = [(l, u) for l, u in zip(labels, uncertain) if l in V2_LANGS]
    N, n = len(lang), len(labels)
    seq = [l for l, _ in lang]
    counts = Counter(seq)
    base = {"tokens": n, "language_tokens": N, "language_independent_tokens": n - N,
            "uncertain_language_tokens": sum(u for _, u in lang),
            "language_counts": dict(counts.most_common()),
            "language_distribution": {k: round(v / N, 4) for k, v in counts.most_common()} if N else {}}
    spans: list[dict] = []
    for t in seq:
        if spans and spans[-1]["lang"] == t:
            spans[-1]["length"] += 1
        else:
            spans.append({"lang": t, "length": 1})
    base["spans"] = spans
    if N < MIN_LANGUAGE_TOKENS:
        return {**base, "status": "insufficient_tokens", "cmi": None, "m_index": None, "i_index": None,
                "switch_points": None, "is_code_mixed": None, "dominant_language": seq[0] if seq else None}
    k = len(counts)
    s = sum((v / N) ** 2 for v in counts.values())
    switches = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
    return {**base, "status": "ok", "languages": list(counts), "k": k, "is_code_mixed": k > 1,
            "dominant_language": counts.most_common(1)[0][0],
            "cmi": round(100.0 * (1 - max(counts.values()) / N), 2),
            "m_index": round((1 - s) / ((k - 1) * s), 4) if k > 1 else 0.0,
            "i_index": round(switches / (N - 1), 4), "switch_points": switches,
            "transitions": [{"from": a, "to": b, "after_language_token": i}
                            for i, (a, b) in enumerate(zip(seq, seq[1:])) if a != b]}
