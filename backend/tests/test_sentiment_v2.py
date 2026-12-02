"""Sentiment v2 (research) API tests, plus v1 backward-compatibility checks.

Skipped if the v2 artifacts are missing (run experiments/sentiment_v2_research/stage4/train_v2.py <lang>).
"""
import hashlib

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from nlp_lab.paths import MODELS_DIR
from nlp_lab.sentiment_v2 import CLASSES4, detect_cues, fit_temperature, choose_tau, softmax

pytestmark = pytest.mark.skipif(not all((MODELS_DIR / "sentiment_v2" / f"{l}_{k}.joblib").exists()
                                        for l in ("kn", "ta", "ml") for k in ("logreg", "linear_svm")),
                                reason="sentiment v2 models not trained")

V1_KEYS = {"confidence", "confidence_type", "decision_scores", "explanation", "feature_config", "feature_config_description", "label",
           "language_name", "model", "model_kind", "probabilities", "routing", "supported", "test_macro_f1", "trained_on"}
V2_NEW = {"sentiment_version", "model_version", "artifact_sha256_16", "classes", "uncalibrated_probabilities", "abstained", "abstention",
          "script", "language", "warnings", "linguistic_evidence", "model_metrics", "licence_note", "margin"}
KN = "ಊಟ ರುಚಿಯಾಗಿತ್ತು, ಆದರೆ ಸೇವೆ ತುಂಬಾ ನಿಧಾನವಾಗಿತ್ತು."


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app(Settings())) as c:
        yield c


def post(client, path, **body):
    r = client.post(path, json=body)
    assert r.status_code == 200, r.text
    return r.json()


# ------------------------------------------------------------------ v1 unchanged
def test_v1_default_contract_unchanged(client):
    for kind in ("logreg", "linear_svm"):
        a = post(client, "/api/nlp/sentiment", text=KN, model=kind)
        b = post(client, "/api/nlp/sentiment", text=KN, model=kind, sentiment_version="v1")
        assert a == b
        assert set(a) == V1_KEYS | ({"margin"} if kind == "linear_svm" else set())
        assert a["label"] in ("positive", "negative", "neutral") and "warnings" not in a   # D7: no warnings in v1


def test_v1_models_status_and_compare_unchanged(client):
    assert len(client.get("/api/nlp/models").json()) == 6
    assert all("mixed" not in m["test_metrics"]["per_class"] for m in client.get("/api/nlp/models").json())
    s = client.get("/api/nlp/status").json()
    assert len(s["sentiment_models"]) == 6 and len(s["sentiment_v2_models"]) == 6
    c = post(client, "/api/nlp/compare", text="padam semma mass", language="ta")
    assert len(c["results"]) == 2 and "sentiment_version" not in c


# ------------------------------------------------------------------ v2 single prediction
@pytest.mark.parametrize("kind", ["logreg", "linear_svm"])
@pytest.mark.parametrize("text,lang", [(KN, "kn"), ("Movie thumba chennagide, must watch", "kn"),
                                       ("Padam kollam, pakshe climax mosham aayi", "ml"), ("Trailer semma mass, waiting for the movie", "ta")])
def test_v2_schema_calibration_and_exact_explanation(client, kind, text, lang):
    r = post(client, "/api/nlp/sentiment", text=text, model=kind, language=lang, sentiment_version="v2")
    assert r["supported"] and r["sentiment_version"] == "v2"
    assert V1_KEYS <= set(r) and V2_NEW <= set(r)                       # every v1 key kept, new keys added
    assert r["label"] in CLASSES4 and set(r["classes"]) == set(CLASSES4)
    assert abs(sum(r["probabilities"].values()) - 1) < 1e-3
    assert r["confidence"] == max(r["probabilities"].values())
    assert max(r["decision_scores"], key=r["decision_scores"].get) == r["label"]
    assert r["abstained"] == (r["confidence"] < r["abstention"]["threshold"])
    ex = r["explanation"]
    assert abs(sum(t["contribution"] for t in ex["tokens"]) + ex["non_token_contribution"] + ex["bias"] - r["decision_scores"][r["label"]]) < 1e-3
    sha = hashlib.sha256((MODELS_DIR / "sentiment_v2" / f"{lang}_{kind}.joblib").read_bytes()).hexdigest()
    assert r["artifact_sha256_16"] == sha[:16] and r["model_version"].startswith(f"sentiment-{lang}-{kind}-2.0.0")
    assert r["trained_on"] == lang


def test_v2_abstain_off_never_abstains(client):
    r = post(client, "/api/nlp/sentiment", text="ಸರಿ", language="kn", sentiment_version="v2", abstain=False)
    assert r["abstained"] is False and r["abstention"]["enabled"] is False


def test_v2_script_and_language_metadata(client):
    r = post(client, "/api/nlp/sentiment", text="ಸಿನಿಮಾ super ಆಗಿದೆ, totally enjoyed", sentiment_version="v2")
    assert r["script"]["text_type"] == "mixed_script" and set(r["script"]["scripts"]) >= {"Kannada", "Latin"}
    assert r["language"]["detected"] == "kn" and r["language"]["selected_by"] == "lid"
    r = post(client, "/api/nlp/sentiment", text="cinema tumba chennagide", sentiment_version="v2", lid_version="v2")
    assert r["routing"]["source"] == "lid-v2"


# ------------------------------------------------------------------ warnings (v2 only, D7)
def test_v2_warnings(client):
    r = post(client, "/api/nlp/sentiment", text="This movie is very good", language="kn", sentiment_version="v2")
    assert r["supported"] and "unsupported_language_forced" in {w["code"] for w in r["warnings"]}
    r = post(client, "/api/nlp/sentiment", text="Padam kollam, pakshe climax mosham aayi", language="kn", sentiment_version="v2")
    assert "language_mismatch" in {w["code"] for w in r["warnings"]}
    r = post(client, "/api/nlp/sentiment", text="ಅದ್ಭುತ", sentiment_version="v2")
    assert "very_short_input" in {w["code"] for w in r["warnings"]}
    r = post(client, "/api/nlp/sentiment", text=KN, sentiment_version="v2", abstain=False)
    assert not {"language_mismatch", "unsupported_language_forced", "very_short_input", "low_confidence"} & {w["code"] for w in r["warnings"]}
    r = post(client, "/api/nlp/sentiment", text="This is an English sentence about the weather", sentiment_version="v2")
    assert r["supported"] is False and r["sentiment_version"] == "v2" and "Kannada, Tamil and" in r["message"]


# ------------------------------------------------------------------ evidence
def test_v2_linguistic_evidence(client):
    r = post(client, "/api/nlp/sentiment", text=KN, sentiment_version="v2")
    ev = r["linguistic_evidence"]
    assert [c["cue"] for c in ev["contrast"]] == ["ಆದರೆ"] and len(ev["clauses"]) == 2
    r = post(client, "/api/nlp/sentiment", text="ಈ ಚಿತ್ರ ನನಗೆ ಸ್ವಲ್ಪವೂ ಇಷ್ಟವಾಗಲಿಲ್ಲ.", sentiment_version="v2")
    assert [c["cue"] for c in r["linguistic_evidence"]["negation"]] == ["ಇಷ್ಟವಾಗಲಿಲ್ಲ"]
    for c in r["linguistic_evidence"]["negation"]:
        assert "ಈ ಚಿತ್ರ ನನಗೆ ಸ್ವಲ್ಪವೂ ಇಷ್ಟವಾಗಲಿಲ್ಲ."[c["start"]:c["end"]] == c["cue"]


def test_cue_rules_unit():
    assert [c["cue"] for c in detect_cues("ಎಲ್ಲರೂ ಬಂದರು, ಆದರೆ ಊಟ ಚೆನ್ನಾಗಿಲ್ಲ", "kn")["negation"]] == ["ಚೆನ್ನಾಗಿಲ್ಲ"]   # ಎಲ್ಲರೂ is not negation
    assert detect_cues("ಯಾರಾದರೂ ಬರುತ್ತಾರಾ?", "kn")["contrast"] == []                                                # indefinite -ಆದರೂ
    assert [c["cue"] for c in detect_cues("road ella gundi, yaaru kelorilla", "kn")["negation"]] == ["kelorilla"]
    assert [c["cue"] for c in detect_cues("padam nalla illa", "ta")["negation"]] == ["illa"]
    assert detect_cues("padam nalla irukku", "ta")["negation"] == [] and detect_cues("nalla padam", "ml")["negation"] == []


def test_calibration_helpers_unit():
    import numpy as np
    rng = np.random.default_rng(0)
    pred = rng.integers(0, 3, 2000)
    s = np.eye(3)[pred] * 6 + rng.normal(0, 1, (2000, 3))                   # very confident scores ...
    y = np.where(rng.random(2000) < 0.3, rng.integers(0, 3, 2000), pred)     # ... but ~20% wrong: over-confident
    T = fit_temperature(s, y)
    assert T > 1                                                             # temperature softens over-confidence
    p = softmax(s / T)
    tau = choose_tau(p.max(1), p.argmax(1) == y, target_risk=0.05, min_coverage=0.5)
    assert 0 < tau["dev_coverage"] <= 1 and tau["tau"] <= 1


# ------------------------------------------------------------------ compare / analyze / batch
def test_v2_compare_and_analyze(client):
    c = post(client, "/api/nlp/compare", text=KN, sentiment_version="v2", lid_version="v2")
    assert c["supported"] and len(c["results"]) == 2 and {r["model_kind"] for r in c["results"]} == {"logreg", "linear_svm"}
    assert c["routing"]["source"] == "lid-v2"                               # v2 honours lid_version
    a = post(client, "/api/nlp/analyze", text=KN, sentiment_version="v2")
    assert a["sentiment"]["sentiment_version"] == "v2" and "language_identification" in a and "code_mixing" in a


def test_batch_matches_single_calls(client):
    texts = [KN, "Movie thumba chennagide, must watch", "Trailer semma mass", "Worst movie ever, waste of money", "  "]
    for version in ("v1", "v2"):
        b = post(client, "/api/nlp/sentiment/batch", texts=texts, sentiment_version=version)
        assert b["n"] == 5 and len(b["results"]) == 5 and b["summary"]["errors"] == 1
        assert b["results"][4]["ok"] is False and b["results"][4]["error"]["code"] == "blank"
        for i, t in enumerate(texts[:4]):
            single = post(client, "/api/nlp/sentiment", text=t, sentiment_version=version)
            item = {k: v for k, v in b["results"][i].items() if k not in ("index", "ok")}
            assert item == single


def test_batch_limits_and_validation(client):
    assert client.post("/api/nlp/sentiment/batch", json={"texts": []}).status_code == 422
    assert client.post("/api/nlp/sentiment/batch", json={"texts": ["a"] * 101}).status_code == 422
    b = post(client, "/api/nlp/sentiment/batch", texts=["x" * 2001], sentiment_version="v2")
    assert b["results"][0]["error"]["code"] == "too_long"
    assert client.post("/api/nlp/sentiment", json={"text": "x", "sentiment_version": "v3"}).status_code == 422
    assert client.post("/api/nlp/sentiment", json={"text": "x", "abstain": "maybe"}).status_code == 422


# ------------------------------------------------------------------ models / info
def test_v2_models_features_and_info(client):
    ms = client.get("/api/nlp/models", params={"sentiment_version": "v2"}).json()
    assert len(ms) == 6 and all(set(m["classes"]) == set(CLASSES4) for m in ms)
    assert all(m["temperature"] > 0 and 0 < m["abstention_threshold"] < 1 for m in ms)
    f = client.get("/api/nlp/models/kn_logreg/features", params={"sentiment_version": "v2"}).json()
    assert set(f["features"]) == set(CLASSES4)
    assert client.get("/api/nlp/models/kn_logreg/features").json()["classes"] == ["negative", "neutral", "positive"]
    info = client.get("/api/nlp/sentiment/v2/info").json()
    assert info["status"] == "RESEARCH" and info["emotion"].startswith("PLANNED") and len(info["models"]) == 6
    kn = next(m for m in info["models"] if m["id"] == "kn_logreg")
    assert kn["kn_candidate"]["status"].startswith("PROVISIONAL") and "predictions" not in kn["kn_candidate"]
