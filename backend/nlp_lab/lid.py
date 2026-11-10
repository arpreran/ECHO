"""Script-independent language identification.

Two classical models, both character n-gram TF-IDF + multinomial Logistic
Regression:

* WordLID     - classifies a single Latin-script token as English or one of 12
                Romanized South Asian languages. Trained on Dakshina attested
                romanisations (Roark et al., 2020) and Tatoeba English vocabulary.
* SentenceLID - classifies a Latin-script sentence into the same classes.
                Trained on Dakshina romanised sentences, DravidianCodeMix
                Latin-script comments (train split only) and Tatoeba English.

Native-script tokens never go through a model: their script decides the
language (Kannada script -> kn, etc.).
"""
from __future__ import annotations

from dataclasses import dataclass

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .codemix import BASE
from .paths import MODELS_DIR, SEED
from .script import NATIVE_SCRIPT_LANG, script_profile, token_script, tokenize

LATIN_CLASSES = ["en", "kn_rom", "ta_rom", "ml_rom", "te_rom", "hi_rom", "mr_rom", "gu_rom", "pa_rom", "bn_rom",
                 "ur_rom", "sd_rom", "si_rom"]
LANG_NAMES = {
    "en": "English",
    "kn_rom": "Romanized Kannada",
    "ta_rom": "Romanized Tamil",
    "ml_rom": "Romanized Malayalam",
    "te_rom": "Romanized Telugu",
    "hi_rom": "Romanized Hindi",
    "mr_rom": "Romanized Marathi",
    "gu_rom": "Romanized Gujarati",
    "pa_rom": "Romanized Punjabi",
    "bn_rom": "Romanized Bengali",
    "ur_rom": "Romanized Urdu",
    "sd_rom": "Romanized Sindhi",
    "si_rom": "Romanized Sinhala",
    "kn": "Kannada (native script)",
    "ta": "Tamil (native script)",
    "ml": "Malayalam (native script)",
    "te": "Telugu (native script)",
    "hi": "Hindi or Marathi (Devanagari)",
    "gu": "Gujarati (native script)",
    "pa": "Punjabi (Gurmukhi)",
    "bn": "Bengali (native script)",
    "ur": "Urdu or Sindhi (Arabic script)",
    "si": "Sinhala (native script)",
    "univ": "Language-independent (number, emoji, punctuation, URL)",
    "other": "Unsupported script",
}
INDIC_OF = {k: v for k, v in BASE.items() if k != "en"}

UNCERTAIN_THRESHOLD = 0.6
SHORT_TEXT_MAX_WORDS = 3
# Sentence-context decoding (values chosen on held-out sentences by experiments/context_lid.py).
# A word shows that the sentence also contains a second language if its best Indic language
# reaches ANCHOR_MIN and the sentence model gives that language at least ANCHOR_SENTENCE_MIN.
ANCHOR_MIN = 0.8
ANCHOR_SENTENCE_MIN = 0.05
# A word is English if English beats its sentence's languages and reaches this floor. Without
# the floor, a shared Indic word the model barely knows in this language (nan) becomes English.
ENGLISH_MIN = 0.005


def make_word_pipeline(C: float = 3.0) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 5), lowercase=True,
                                  sublinear_tf=True, min_df=2, max_features=400_000)),
        ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=SEED)),
    ])


def make_sentence_pipeline(C: float = 10.0) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(analyzer="char_wb", ngram_range=(1, 4), lowercase=True,
                                  sublinear_tf=True, min_df=3, max_features=300_000)),
        ("clf", LogisticRegression(C=C, max_iter=2000, class_weight="balanced", random_state=SEED)),
    ])


@dataclass
class TokenTag:
    token: str
    script: str
    lang: str
    confidence: float | None
    uncertain: bool
    probabilities: dict[str, float] | None


@dataclass
class SentenceContext:
    native: list[str]        # Romanized class of each native script present in the text
    fallback: str | None     # the sentence model's most likely Indic language
    fallback_prob: float
    english_sentence: bool   # the sentence model's top class is English
    probs: dict[str, float] | None = None  # sentence-model probabilities (no native script in the text)


class LIDSystem:
    def __init__(self, word_model: Pipeline, sentence_model: Pipeline, short_text_alpha: float = 0.0):
        self.word_model = word_model
        self.sentence_model = sentence_model
        self.word_classes = list(word_model.classes_)
        self.sent_classes = list(sentence_model.classes_)
        # Weight of the word model in short-input fusion (experiments/short_text_lid.py).
        # 0 = sentence model only, which is what all reported LID/sentiment experiments use.
        self.short_text_alpha = short_text_alpha

    # ------------------------------------------------------------------ io
    @classmethod
    def load(cls, directory=MODELS_DIR / "lid", short_text_alpha: float = 0.0) -> "LIDSystem":
        return cls(joblib.load(directory / "word_lid.joblib"), joblib.load(directory / "sentence_lid.joblib"),
                   short_text_alpha)

    # --------------------------------------------------------- sentence
    def is_short_fused(self, text: str) -> bool:
        latin = [t for t in tokenize(text) if token_script(t) == "Latin"]
        return bool(self.short_text_alpha) and 0 < len(latin) <= SHORT_TEXT_MAX_WORDS

    def sentence_probs(self, text: str) -> dict[str, float] | None:
        latin_toks = [t for t in tokenize(text) if token_script(t) == "Latin"]
        if not latin_toks:
            return None
        logp = np.log(np.clip(self.sentence_model.predict_proba([" ".join(latin_toks)])[0], 1e-12, 1))
        if self.short_text_alpha and len(latin_toks) <= SHORT_TEXT_MAX_WORDS:
            words = [t.lower() for t in latin_toks if t.isalpha()]
            if words:
                logp = logp + self.short_text_alpha * np.log(np.clip(self.word_model.predict_proba(words), 1e-12, 1)).mean(axis=0)
        p = np.exp(logp - logp.max())
        p /= p.sum()
        return {c: float(v) for c, v in zip(self.sent_classes, p)}

    # ------------------------------------------------------------- words
    def tag(self, text: str) -> list[TokenTag]:
        tokens = tokenize(text)
        return self.tag_token_list(tokens, context_text=text)

    def tag_token_list(self, tokens: list[str], context_text: str | None = None,
                       context: SentenceContext | None = None, word_probs: dict | None = None) -> list[TokenTag]:
        scripts = [token_script(t) for t in tokens]
        latin_idx = [i for i, s in enumerate(scripts) if s == "Latin"]
        out: list[TokenTag | None] = [None] * len(tokens)

        if context is None:
            context = self.sentence_context(context_text if context_text is not None else " ".join(tokens))
        if latin_idx:
            if word_probs is None:
                rows = self.word_model.predict_proba([tokens[i] for i in latin_idx])
            else:
                rows = [word_probs[tokens[i].lower()] for i in latin_idx]
            fulls = [{c: float(v) for c, v in zip(self.word_classes, row)} for row in rows]
            for i, tag in zip(latin_idx, self.decode_latin([tokens[i] for i in latin_idx], fulls, context)):
                out[i] = tag
        for i, (tok, s) in enumerate(zip(tokens, scripts)):
            if out[i] is not None:
                continue
            if s in NATIVE_SCRIPT_LANG:
                out[i] = TokenTag(tok, s, NATIVE_SCRIPT_LANG[s], 1.0, False, None)
            elif s in ("Digit", "Emoji", "Punct", "URL"):
                out[i] = TokenTag(tok, s, "univ", None, False, None)
            else:  # Mixed-script token or unsupported script
                out[i] = TokenTag(tok, s, "other", None, True, None)
        return out  # type: ignore[return-value]

    def decode_latin(self, tokens: list[str], fulls: list[dict[str, float]], ctx: SentenceContext) -> list[TokenTag]:
        """Tag Latin words using the languages the rest of the sentence contains.

        Many short romanized words are shared between languages ("nan" is "I" in
        Kannada, Tamil and others), so the word alone cannot decide. The sentence's
        languages are the sentence model's best Indic language (or the native
        scripts present), plus any second language that a word is sure of and the
        sentence model also finds plausible. Every other word picks, among those,
        the one its own letters favour. So "nan" is Kannada in Kannada-English
        text, and Tamil in Kannada-Tamil text, where Tamil is the likelier of the
        two for that spelling.
        """
        evidence = [self.anchor_language(f, ctx) for f in fulls]
        out = []
        for k, (tok, full) in enumerate(zip(tokens, fulls)):
            others = set(ctx.native) | {e for j, e in enumerate(evidence) if e and j != k}
            candidates = sorted(others | ({ctx.fallback} if ctx.fallback else set())) or [c for c in full if c != "en"]
            best = max(candidates, key=full.get)
            pe = full["en"]
            if evidence[k]:
                lang, conf = evidence[k], full[evidence[k]]
            elif ctx.english_sentence and not others:
                lang, conf = "en", ctx.probs["en"]
            elif pe >= max(full[best], ENGLISH_MIN):
                lang, conf = "en", pe / (pe + sum(full[c] for c in candidates))
            else:
                lang = best
                conf = (1 - pe) * full[best] / sum(full[c] for c in candidates)
                if best not in others and ctx.fallback:
                    conf *= ctx.fallback_prob  # only the sentence model vouches for this language
            # A word on its own has no sentence to say which language it belongs to.
            out.append(TokenTag(tok, "Latin", lang, round(conf, 4), conf < UNCERTAIN_THRESHOLD or len(tokens) == 1,
                                {c: round(v, 4) for c, v in full.items()}))
        return out

    @staticmethod
    def anchor_language(full: dict[str, float], ctx: SentenceContext) -> str | None:
        """The word's language if the word is sure of it and the sentence model does not rule it out."""
        if ctx.native or not ctx.probs:
            return None  # native-script words already say which language the sentence is in
        top = max((c for c in full if c != "en"), key=full.get)
        return top if full[top] >= ANCHOR_MIN and ctx.probs[top] >= ANCHOR_SENTENCE_MIN else None

    def sentence_context(self, text: str, sp: dict[str, float] | None = None) -> SentenceContext:
        prof = script_profile(text)
        native = [NATIVE_SCRIPT_LANG[s] + "_rom" for s in prof["distribution"] if s in NATIVE_SCRIPT_LANG]
        if native:
            return SentenceContext(native, None, 0.0, False)
        sp = sp if sp is not None else self.sentence_probs(text)
        if not sp:
            return SentenceContext([], None, 0.0, False)
        top = max((c for c in sp if c != "en"), key=sp.get)
        return SentenceContext([], top, sp[top], max(sp, key=sp.get) == "en", sp)

    def tag_tokens(self, tokens: list[str]) -> list[str]:
        """Tags only; used by language-aware normalisation."""
        return [t.lang for t in self.tag_token_list(tokens)]

    def tag_batch(self, token_lists: list[list[str]]) -> list[list[TokenTag]]:
        """Vectorised tagging for many texts (used in experiments)."""
        contexts = [" ".join(toks) for toks in token_lists]
        latin_texts = [" ".join(t for t in toks if token_script(t) == "Latin") for toks in token_lists]
        has_latin = [i for i, t in enumerate(latin_texts) if t.strip()]
        sent_p = {}
        if has_latin:
            P = self.sentence_model.predict_proba([latin_texts[i] for i in has_latin])
            for i, row in zip(has_latin, P):
                sent_p[i] = {c: float(v) for c, v in zip(self.sent_classes, row)}
        vocab = sorted({t.lower() for toks in token_lists for t in toks if token_script(t) == "Latin"})
        word_probs = dict(zip(vocab, self.word_model.predict_proba(vocab))) if vocab else {}
        out = []
        for i, toks in enumerate(token_lists):
            ctx = self.sentence_context(contexts[i], sent_p.get(i, {}))
            out.append(self.tag_token_list(toks, context=ctx, word_probs=word_probs))
        return out

    # ---------------------------------------------------------- analysis
    def identify(self, text: str) -> dict:
        prof = script_profile(text)
        tags = self.tag(text)
        sp = self.sentence_probs(text)
        word_langs = [t.lang for t in tags if t.lang not in ("univ",)]
        counts: dict[str, int] = {}
        for l in word_langs:
            counts[l] = counts.get(l, 0) + 1

        unsupported = any(t.lang == "other" for t in tags) and not word_langs.count("en") + sum(
            counts.get(k, 0) for k in INDIC_OF) > 0
        if prof["text_type"] == "native":
            primary = NATIVE_SCRIPT_LANG[prof["dominant_script"]]
            primary_conf, source = 1.0, "unicode-script"
        elif sp is not None and prof["text_type"] == "romanized":
            primary = max(sp, key=sp.get)
            primary_conf = sp[primary]
            source = "sentence-model + word-model fusion (short input)" if self.is_short_fused(text) else "sentence-model"
        elif prof["text_type"] == "mixed_script":
            native = [s for s in prof["distribution"] if s in NATIVE_SCRIPT_LANG]
            primary = NATIVE_SCRIPT_LANG[native[0]]
            primary_conf, source = None, "unicode-script + word-model"
        else:
            primary, primary_conf, source = "other", None, "none"

        return {
            "script_profile": prof,
            "primary_language": primary,
            "primary_language_name": LANG_NAMES.get(primary, primary),
            "confidence": None if primary_conf is None else round(primary_conf, 4),
            "decision_source": source,
            "sentence_probabilities": None if sp is None else {k: round(v, 4) for k, v in sp.items()},
            "uncertain": unsupported or (primary_conf is not None and primary_conf < UNCERTAIN_THRESHOLD)
            or sum(token_script(t) == "Latin" for t in tokenize(text)) == 1 and prof["text_type"] == "romanized",
            "unsupported": unsupported,
            "tokens": [t.__dict__ for t in tags],
            "word_language_counts": counts,
        }


def predict_matrix(model: Pipeline, items: list[str]) -> np.ndarray:
    return model.predict(items)
