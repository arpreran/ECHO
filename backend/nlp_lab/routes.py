from __future__ import annotations

import time
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, field_validator

from .service import NotReady
from .textmine import InputError

router = APIRouter(prefix="/api/nlp", tags=["nlp-lab"])


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must contain at least one non-space character")
        return v


class VersionedTextIn(TextIn):
    # v1 (default) keeps the original response contract; v2 returns the NLP Lab 2.0 schema.
    version: Literal["v1", "v2"] = "v1"
    # v2 only: which token tagger fills `tokens` (see service.TAGGER_NOTE)
    token_tagger: Literal["v1.1", "v2.0"] = "v1.1"


class LIDIn(VersionedTextIn):
    # research, opt-in: adds `native_script_refinement` (Hindi vs Marathi, Urdu vs Sindhi in native script)
    native_refine: bool = False


class SentimentIn(TextIn):
    model: Literal["logreg", "linear_svm"] = "logreg"
    language: Literal["auto", "kn", "ta", "ml"] = "auto"
    lid_version: Literal["v1", "v2"] = "v1"
    # Sentiment v2 (research, opt-in). Without it the v1 contract is unchanged.
    sentiment_version: Literal["v1", "v2"] = "v1"
    abstain: bool = True        # v2 only: apply the calibrated abstention threshold


class BatchIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=100)
    model: Literal["logreg", "linear_svm"] = "logreg"
    language: Literal["auto", "kn", "ta", "ml"] = "auto"
    lid_version: Literal["v1", "v2"] = "v1"
    sentiment_version: Literal["v1", "v2"] = "v1"
    abstain: bool = True


class TranslitIn(TextIn):
    language: Literal["kn", "ta", "ml", "te"]
    k: int = Field(5, ge=1, le=10)


class KeywordsIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    method: Literal["tfidf", "yake", "textrank"] = "yake"
    top: int = Field(10, ge=1, le=50)


class TopicsIn(BaseModel):
    documents: list[str] = Field(min_length=1, max_length=500)
    n_topics: int = Field(3, ge=2, le=10)
    method: Literal["lda", "nmf"] = "nmf"


class SimilarityIn(BaseModel):
    texts: list[str] = Field(min_length=2, max_length=50)


class SummarizeIn(BaseModel):
    text: str = Field(min_length=1, max_length=50000)
    n_sentences: int | None = Field(None, ge=1, le=50)
    ratio: float | None = Field(None, gt=0, le=1)


def nlp(request: Request):
    return request.app.state.nlp


def guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except NotReady as e:
        raise HTTPException(503, str(e))
    except InputError as e:
        raise HTTPException(422, str(e))


def timed(request: Request, endpoint: str, fn, *args, **kwargs):
    t = time.perf_counter()
    try:
        out = guard(fn, *args, **kwargs)
    except HTTPException:
        nlp(request).log(endpoint, t, ok=False)
        raise
    nlp(request).log(endpoint, t)
    return out


@router.get("/status")
def status(request: Request):
    return nlp(request).status()


@router.post("/language-identification")
def language_identification(body: LIDIn, request: Request):
    return timed(request, f"lid-{body.version}", nlp(request).language_identification, body.text, body.version,
                 body.token_tagger, body.native_refine)


@router.post("/code-mixing")
def code_mixing(body: VersionedTextIn, request: Request):
    return timed(request, f"code-mixing-{body.version}", nlp(request).code_mixing, body.text, body.version,
                 body.token_tagger)


@router.post("/sentiment")
def sentiment(body: SentimentIn, request: Request):
    if body.sentiment_version == "v2":
        return timed(request, "sentiment-v2", nlp(request).sentiment_v2, body.text, body.model, body.language, body.lid_version, body.abstain)
    return timed(request, "sentiment", nlp(request).sentiment, body.text, body.model, body.language, body.lid_version)


@router.post("/sentiment/batch")
def sentiment_batch(body: BatchIn, request: Request):
    return timed(request, f"sentiment-batch-{body.sentiment_version}", nlp(request).batch, body.texts, body.model, body.language,
                 body.lid_version, body.sentiment_version, body.abstain)


@router.get("/sentiment/v2/info")
def sentiment_v2_info(request: Request):
    """Sentiment v2 (research): models, calibration, abstention, evaluation summaries and limitations."""
    return nlp(request).sentiment_v2_info()


@router.post("/compare")
def compare(body: SentimentIn, request: Request):
    if body.sentiment_version == "v2":
        return guard(nlp(request).compare_v2, body.text, body.language, body.lid_version, body.abstain)
    return guard(nlp(request).compare, body.text, body.language)


@router.post("/analyze")
def analyze(body: SentimentIn, request: Request):
    if body.sentiment_version == "v2":
        return guard(nlp(request).analyze_v2, body.text, body.model, body.language, body.lid_version, body.abstain)
    return guard(nlp(request).analyze, body.text, body.model, body.language)


@router.get("/models")
def models(request: Request, sentiment_version: Literal["v1", "v2"] = "v1"):
    return nlp(request).models_info_v2() if sentiment_version == "v2" else nlp(request).models_info()


@router.get("/models/{model_id}/features")
def model_features(model_id: str, request: Request, n: int = Query(20, ge=5, le=100),
                   sentiment_version: Literal["v1", "v2"] = "v1"):
    try:
        return nlp(request).global_features(model_id, n, sentiment_version)
    except KeyError:
        raise HTTPException(404, "Unknown model")


@router.get("/results")
def results(request: Request):
    return nlp(request).results()


@router.get("/datasets")
def datasets(request: Request):
    res = nlp(request).results()
    return {
        "sources": [
            {"name": "DravidianCodeMix-2020", "use": "Sentiment (Kannada, Tamil, Malayalam)",
             "licence": "CC BY 4.0", "url": "https://zenodo.org/record/4750858",
             "citation": "Chakravarthi et al. (2022), Language Resources and Evaluation, doi:10.1007/s10579-022-09583-7"},
            {"name": "Dakshina v1.0", "use": "Romanized LID: attested romanization lexicons (kn, ta, ml, hi) and "
                                             "romanized sentences (12 South Asian languages)",
             "licence": "CC BY-SA 4.0", "url": "https://github.com/google-research-datasets/dakshina",
             "citation": "Roark et al. (2020), LREC"},
            {"name": "Tatoeba English sentences", "use": "English class for LID",
             "licence": "CC BY 2.0 FR", "url": "https://tatoeba.org/en/downloads", "citation": "Tatoeba Project"},
        ],
        "audit": res["dataset_audit"],
        "lid_data": {k: (res["lid_results"] or {}).get(k) for k in ("word_data", "sentence_data")},
    }


@router.get("/datasets/samples")
def samples(request: Request, lang: Literal["kn", "ta", "ml"] | None = None,
            label: Literal["positive", "negative", "neutral"] | None = None,
            text_type: Literal["romanized", "native", "mixed_script"] | None = None,
            split: Literal["train", "dev", "test"] | None = None, q: str | None = Query(None, max_length=100),
            offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)):
    return nlp(request).samples(lang, label, text_type, split, q, offset, limit)


# ------------------------------------------------------------ NLP Lab 2.0
@router.get("/lid/v2/info")
def lid_v2_info(request: Request):
    return guard(nlp(request).lid_v2_info)


@router.post("/romanized/normalize")
def romanized_normalize(body: TextIn, request: Request):
    return timed(request, "romanized", nlp(request).romanized, body.text)


@router.post("/transliterate")
def transliterate(body: TranslitIn, request: Request):
    return timed(request, "transliterate", nlp(request).transliterate, body.text, body.language, body.k)


@router.post("/keywords")
def keywords(body: KeywordsIn, request: Request):
    return timed(request, "keywords", nlp(request).keywords, body.text, body.method, body.top)


@router.post("/topics")
def topics(body: TopicsIn, request: Request):
    return timed(request, "topics", nlp(request).topics, body.documents, body.n_topics, body.method)


@router.post("/similarity")
def similarity(body: SimilarityIn, request: Request):
    return timed(request, "similarity", nlp(request).similarity, body.texts)


@router.post("/summarize")
def summarize(body: SummarizeIn, request: Request):
    return timed(request, "summarize", nlp(request).summarize, body.text, body.n_sentences, body.ratio)


@router.get("/registry")
def registry(request: Request):
    return nlp(request).registry()


@router.get("/modules")
def modules(request: Request):
    return nlp(request).modules()


@router.get("/benchmarks/lid")
def benchmarks_lid(request: Request):
    return guard(nlp(request).lid_benchmarks)


@router.get("/inference-log")
def inference_log(request: Request, n: int = Query(100, ge=1, le=500)):
    """Recent request latencies (endpoint, ms, ok). No input text is stored."""
    return nlp(request).inference_log[-n:]


@router.get("/research/v2")
def research_v2(request: Request):
    """Evaluation files of the NLP Lab 2.0 modules other than LID (read from experiments/results)."""
    return nlp(request).research_v2()


@router.get("/datasets/inventory")
def datasets_inventory(request: Request):
    """Dataset inventory: sources, licences, sizes, splits, class distributions, quality and annotation status."""
    return guard(nlp(request).research_file, "dataset_inventory.json")


@router.get("/experiments")
def experiments(request: Request):
    """Experiment history: every experiment output file with date, script, models and headline metrics."""
    return guard(nlp(request).research_file, "experiment_index.json")
