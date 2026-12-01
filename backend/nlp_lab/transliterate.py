"""Romanized -> native-script transliteration for Kannada, Tamil, Malayalam and Telugu.

Model (classical noisy channel; trained by experiments/transliteration/train_translit.py):
  * Units: every native-script Unicode code point (consonant, vowel, vowel sign, virama, anusvara ...).
  * Channel P(r | u): the probability that native code point u is written as the Latin chunk r
    (0-3 letters; the empty chunk lets a virama or a vowel sign go unwritten). Learned with Viterbi-EM
    alignment on the human-attested Dakshina romanization lexicons (train split only).
  * Language model: interpolated Witten-Bell character n-gram model over native words of the same
    training lexicons (Wikipedia text is NOT used, because the Dakshina test words are drawn from it).
  * Decoding: beam search over the Latin input; score = log P(channel) + log P(LM).
  * Attested lexicon: if the exact romanized word occurs in the training lexicon, its attested native
    forms are listed first (source "lexicon"), ranked by attestation count.
Scores are reported as normalised beam scores over the returned candidates. They are NOT calibrated
probabilities: an n-best list from a beam is not a proper posterior.
"""
from __future__ import annotations

import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import joblib

from .paths import MODELS_DIR

LANGS = {"kn": "Kannada", "ta": "Tamil", "ml": "Malayalam", "te": "Telugu"}
MODEL_DIR = MODELS_DIR / "transliteration" / "v1"
MAX_CHUNK = 3
BOS, EOS = "^", "$"
WORD_RE = re.compile(r"[A-Za-z]+|[^A-Za-z]+")
INDEP_VOWELS = {"A", "AA", "I", "II", "U", "UU", "E", "EE", "AI", "O", "OO", "AU"}


@lru_cache(maxsize=None)
def unit_kind(u: str) -> str:
    try:
        name = unicodedata.name(u)
    except ValueError:
        return "other"
    if "VIRAMA" in name:
        return "virama"
    if "VOWEL SIGN" in name or "LENGTH MARK" in name:
        return "vowel"
    if "VOCALIC" in name:
        return "vocalic"
    if any(x in name for x in ("ANUSVARA", "VISARGA", "CANDRABINDU", "AYTHAM")):
        return "nasal"
    if "LETTER" in name:
        return "vowel" if name.split("LETTER ")[-1] in INDEP_VOWELS else "consonant"
    return "other"


class NgramLM:
    """Interpolated Witten-Bell character n-gram LM (counts stored as dicts)."""

    def __init__(self, order: int, counts: list[dict], vocab: list[str]):
        self.order = order
        self.counts = counts            # counts[k][context] = {char: count}, context length k
        self.vocab = vocab
        self.V = len(vocab) + 1

    @classmethod
    def train(cls, words, order: int = 5) -> "NgramLM":
        raw = [dict() for _ in range(order)]
        vocab = set()
        for w in words:
            s = BOS * (order - 1) + w + EOS
            vocab.update(w)
            for i in range(order - 1, len(s)):
                for k in range(order):
                    d = raw[k].setdefault(s[i - k:i], {})
                    d[s[i]] = d.get(s[i], 0) + 1
        counts = [{c: (d, sum(d.values())) for c, d in level.items()} for level in raw]
        return cls(order, counts, sorted(vocab))

    def logprob(self, ctx: str, ch: str) -> float:
        p = 1.0 / self.V
        for k in range(self.order):
            e = self.counts[k].get(ctx[len(ctx) - k:] if k else "")
            if e is None:
                break                       # a longer context cannot have been seen either
            d, tot = e
            lam = tot / (tot + len(d))
            p = lam * d.get(ch, 0) / tot + (1 - lam) * p
        return math.log(p)


class Transliterator:
    def __init__(self, lang: str, channel: dict, lm: NgramLM, lexicon: dict, meta: dict):
        self.lang = lang
        self.meta = meta
        self.lm = lm
        self.lexicon = lexicon                      # roman -> [(native, count), ...]
        # inverse index: latin chunk -> [(unit, log P(chunk | unit))]
        self.by_chunk: dict[str, list[tuple[str, float]]] = {}
        self.eps: list[tuple[str, float]] = []      # units that can be written with nothing
        self.kind = {u: unit_kind(u) for u in channel}
        for u, dist in channel.items():
            for r, p in dist.items():
                if p < 1e-4:
                    continue
                if r == "":
                    if p > 0.02:
                        self.eps.append((u, math.log(p)))
                else:
                    self.by_chunk.setdefault(r, []).append((u, math.log(p)))
        self._lmcache: dict = {}

    @classmethod
    def load(cls, lang: str, directory: Path = MODEL_DIR) -> "Transliterator":
        d = joblib.load(Path(directory) / f"{lang}.joblib")
        lm = NgramLM(d["lm_order"], d["lm_counts"], d["lm_vocab"])
        return cls(lang, d["channel"], lm, d["lexicon"], d["meta"])

    def _lm(self, ctx: str, ch: str) -> float:
        key = (ctx[-(self.lm.order - 1):], ch)
        v = self._lmcache.get(key)
        if v is None:
            v = self._lmcache[key] = self.lm.logprob(key[0], ch)
        return v

    def decode(self, roman: str, k: int = 5, beam: int = 24, lm_weight: float = 1.0) -> list[tuple[str, float]]:
        """Beam search. A hypothesis is (native string, closed) where `closed` means the last consonant
        was written with its inherent vowel ('ka'): such an akshara takes no vowel sign or virama."""
        r = roman.lower()
        n = len(r)
        pad = BOS * (self.lm.order - 1)
        hyps: list[dict[tuple[str, bool], float]] = [dict() for _ in range(n + 1)]
        hyps[0][("", False)] = 0.0

        def push(pos, key, v):
            if v > hyps[pos].get(key, -1e18):
                hyps[pos][key] = v

        for pos in range(n + 1):
            cur = sorted(hyps[pos].items(), key=lambda kv: -kv[1])[:beam]
            hyps[pos] = dict(cur)
            for (s, closed), sc in cur:          # one silent unit (no input consumed)
                if not s:
                    continue
                last = self.kind.get(s[-1])
                for u, lp in self.eps:
                    k_ = self.kind[u]
                    if k_ == "consonant" and last != "virama":        # gemination written once
                        continue
                    if k_ in ("virama", "vowel") and (last != "consonant" or closed):
                        continue
                    if k_ not in ("consonant", "virama", "vowel"):
                        continue
                    push(pos, (s + u, False), sc + lp + lm_weight * self._lm(pad + s, u))
            if pos == n:
                break
            for (s, closed), sc in sorted(hyps[pos].items(), key=lambda kv: -kv[1])[:beam]:
                last = self.kind.get(s[-1]) if s else None
                for L in range(1, MAX_CHUNK + 1):
                    if pos + L > n:
                        break
                    chunk = r[pos:pos + L]
                    for u, lp in self.by_chunk.get(chunk, ()):
                        k_ = self.kind[u]
                        if k_ in ("virama",) and (last != "consonant" or closed):
                            continue
                        if k_ == "vowel" and self._is_sign(u) and (last != "consonant" or closed):
                            continue
                        new_closed = k_ == "consonant" and len(chunk) > 1 and chunk[-1] == "a"
                        push(pos + L, (s + u, new_closed), sc + lp + lm_weight * self._lm(pad + s, u))
        best: dict[str, float] = {}
        for (s, _), sc in hyps[n].items():
            if s:
                v = sc + lm_weight * self._lm(pad + s, EOS)
                if v > best.get(s, -1e18):
                    best[s] = v
        return sorted(best.items(), key=lambda kv: -kv[1])[:k]

    @staticmethod
    @lru_cache(maxsize=None)
    def _is_sign(u: str) -> bool:
        try:
            return "SIGN" in unicodedata.name(u) or "LENGTH MARK" in unicodedata.name(u)
        except ValueError:
            return False

    def candidates(self, roman: str, k: int = 5) -> list[dict]:
        out, seen = [], set()
        for native, cnt in self.lexicon.get(roman.lower(), [])[:k]:
            out.append({"text": native, "source": "lexicon", "attestations": cnt})
            seen.add(native)
        dec = self.decode(roman, k=k + len(seen), lm_weight=float(self.meta.get("lm_weight", 1.0)))
        if dec:
            m = max(sc for _, sc in dec)
            z = sum(math.exp(sc - m) for _, sc in dec)
            for s, sc in dec:
                if s not in seen and len(out) < k:
                    out.append({"text": s, "source": "model", "relative_score": round(math.exp(sc - m) / z, 4)})
        return out


@lru_cache(maxsize=8)
def get(lang: str) -> Transliterator:
    if lang not in LANGS:
        raise KeyError(lang)
    return Transliterator.load(lang)


def available() -> list[str]:
    return [l for l in LANGS if (MODEL_DIR / f"{l}.joblib").exists()]


def transliterate_text(text: str, lang: str, k: int = 5) -> dict:
    """Transliterate every Latin word of `text`; everything else is copied unchanged."""
    t = get(lang)
    pieces, words = [], []
    for m in WORD_RE.finditer(text):
        seg = m.group(0)
        if seg.isascii() and seg.isalpha():
            cands = t.candidates(seg, k)
            words.append({"input": seg, "start": m.start(), "end": m.end(), "candidates": cands,
                          "ambiguous": len(cands) > 1 and (cands[0]["source"] == "model" and cands[0].get("relative_score", 1) < 0.6
                                                           or cands[0]["source"] == "lexicon" and len([c for c in cands if c["source"] == "lexicon"]) > 1)})
            pieces.append(cands[0]["text"] if cands else seg)
        else:
            pieces.append(seg)
    return {"language": lang, "language_name": LANGS[lang], "input": text, "output": "".join(pieces), "words": words,
            "model": {"id": f"translit-{lang}-v1", **{k_: t.meta.get(k_) for k_ in ("test_top1", "test_top5", "test_cer", "train_pairs")}},
            "notes": ["Top candidate per word; alternatives are listed per word. Words that are English, names or "
                      "otherwise not in the language are transliterated anyway: use the language detector first."]}
