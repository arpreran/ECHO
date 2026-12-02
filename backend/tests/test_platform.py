"""Platform-level regression and completion tests (research worktree).

1. Every baseline request (commit 2ad406b, 471 requests over every endpoint, option and validation case; recorded by
   scripts/audit/golden_compare.py) returns exactly the baseline response, except the documented additive status
   keys. This is what "nothing existing changed" means, checked byte for byte.
2. The three endpoints that had no test: /datasets, /benchmarks/lid, /research/v2.
3. Native-script refinement (opt-in): Hindi vs Marathi and Urdu vs Sindhi.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from nlp_lab.paths import MODELS_DIR

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "audit"))
import golden_compare  # noqa: E402

GOLD = json.loads((Path(__file__).parent / "golden" / "baseline_2ad406b_fingerprints.json").read_text(encoding="utf-8"))
ADDITIVE = set(GOLD["allowed_additive_status_keys"])
pytestmark = pytest.mark.skipif(not (MODELS_DIR / "lid_v2").exists(), reason="models not present")


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as c:
        yield c


def _strip(path, j):
    if path == "/api/nlp/status" and isinstance(j, dict):
        return {k: v for k, v in j.items() if k not in ADDITIVE}
    if path == "/api/health" and isinstance(j, dict) and isinstance(j.get("nlp_lab"), dict):
        return {**j, "nlp_lab": {k: v for k, v in j["nlp_lab"].items() if k not in ADDITIVE}}
    return j


def test_every_baseline_response_is_unchanged(client):
    reqs = golden_compare.requests()
    assert len(reqs) == GOLD["n"]
    mismatches = []
    for (m, path, body), fp in zip(reqs, GOLD["fingerprints"]):
        r = client.request(m, path, json=body) if body is not None else client.request(m, path)
        try:
            payload = r.json()
        except Exception:
            payload = r.text[:500]
        canon = json.dumps({"status": r.status_code, "json": _strip(path, golden_compare.mask(payload))}, ensure_ascii=False, sort_keys=True)
        if hashlib.sha256(canon.encode("utf-8")).hexdigest() != fp["sha256"]:
            mismatches.append((fp["i"], m, path, json.dumps(body, ensure_ascii=False)[:80] if body else ""))
    assert not mismatches, f"{len(mismatches)} responses differ from baseline 2ad406b: {mismatches[:10]}"


def test_status_additions_are_only_the_documented_ones(client):
    s = client.get("/api/nlp/status").json()
    assert len(s["sentiment_models"]) == 6 and set(s) - {"lid_ready", "sentiment_models", "short_text_fusion_alpha", "errors", "lid_v2_ready",
                                                         "transliteration_languages"} == ADDITIVE


# ------------------------------------------------------------------ previously untested endpoints
def test_datasets_endpoint(client):
    d = client.get("/api/nlp/datasets").json()
    names = {s["name"] for s in d["sources"]}
    assert {"DravidianCodeMix-2020", "Dakshina v1.0", "Tatoeba English sentences"} <= names
    assert all(s["licence"] and s["url"].startswith("https://") for s in d["sources"])
    assert set(d["audit"]) >= {"kn", "ta", "ml"} or d["audit"] is None or "raw_audit" in d["audit"]


def test_lid_benchmarks_endpoint(client):
    b = client.get("/api/nlp/benchmarks/lid").json()
    assert {"systems", "label_space", "test_set_sizes", "sentence_slices", "per_class", "confusion_matrices"} <= set(b)
    assert b["label_space"] == ["en", "kn", "ta", "ml", "te", "other_indic"]
    assert b["test_set_sizes"]["sentences"] == 129548 and b["sentence_slices"]["all"]["v2.0"]["n"] == 129548


def test_research_v2_endpoint(client):
    r = client.get("/api/nlp/research/v2").json()
    assert set(r["transliteration"]) == {"kn", "ta", "ml", "te"}
    assert all(0 < v["dakshina_test"]["top1_accuracy"] <= v["dakshina_test"]["top5_accuracy"] <= 1 for v in r["transliteration"].values())
    assert r["sentiment_routing"]["n_test"] > 0 and 0 < r["sentiment_routing"]["routing_accuracy_v1"] <= 1


# ------------------------------------------------------------------ native-script refinement (opt-in)
needs_refiner = pytest.mark.skipif(not (MODELS_DIR / "native_script" / "v1" / "deva.joblib").exists(), reason="native refiner not trained")


@needs_refiner
def test_native_refinement_is_opt_in(client):
    t = "मी आज ऑफिसला जाणार आहे"
    plain = client.post("/api/nlp/language-identification", json={"text": t}).json()
    assert "native_script_refinement" not in plain and plain["primary_language"] == "hi"     # script rule, unchanged
    r = client.post("/api/nlp/language-identification", json={"text": t, "native_refine": True}).json()
    assert {k: v for k, v in r.items() if k != "native_script_refinement"} == plain


@needs_refiner
@pytest.mark.parametrize("text,expected", [("मी आज ऑफिसला जाणार आहे", "mr"), ("मैं आज दफ्तर जा रहा हूँ", "hi"),
                                           ("میں آج دفتر جاؤں گا", "ur"), ("مان اڄ آفيس ويندس", "sd")])
@pytest.mark.parametrize("version", ["v1", "v2"])
def test_native_refinement_separates_shared_scripts(client, text, expected, version):
    r = client.post("/api/nlp/language-identification", json={"text": text, "version": version, "native_refine": True}).json()
    ref = r["native_script_refinement"]
    assert ref["applies"] and ref["best_guess"] == expected and ref["status"] in ("predicted", "uncertain")
    assert abs(sum(ref["probabilities"].values()) - 1) < 1e-3 and ref["model_version"] == "native-script-refine-v1"
    assert ref["label"] == (expected if ref["status"] == "predicted" else "uncertain")


@needs_refiner
def test_native_refinement_other_scripts_and_short_input(client):
    r = client.post("/api/nlp/language-identification", json={"text": "ನಾನು ಬರುತ್ತೇನೆ", "native_refine": True}).json()
    assert r["native_script_refinement"]["applies"] is False and r["primary_language"] == "kn"
    r = client.post("/api/nlp/language-identification", json={"text": "nan office ge hogbeku", "native_refine": True}).json()
    assert r["native_script_refinement"]["applies"] is False
    r = client.post("/api/nlp/language-identification", json={"text": "आहे", "native_refine": True}).json()["native_script_refinement"]
    assert r["short_input"] is True and r["threshold"] > 0.5      # stricter threshold for <= 3 words
    assert client.post("/api/nlp/language-identification", json={"text": "x", "native_refine": "yes please"}).status_code == 422
