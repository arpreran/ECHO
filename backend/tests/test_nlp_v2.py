"""NLP Lab 2.0 tests: LID v2, code-mixing metrics, transliteration, text mining, registry, API compatibility."""
import gzip
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from nlp_lab import codemix, textmine
from nlp_lab.paths import DATASETS_DIR, MODELS_DIR

HAS_V2 = (MODELS_DIR / "lid_v2" / "v2.0" / "sentence_lid_v2.joblib").exists() and \
    (MODELS_DIR / "lid_v2" / "v2.0" / "word_lid_v2.joblib").exists()
HAS_TL = all((MODELS_DIR / "transliteration" / "v1" / f"{l}.joblib").exists() for l in ("kn", "ta", "ml", "te"))
need_v2 = pytest.mark.skipif(not HAS_V2, reason="LID v2 models not trained")
need_tl = pytest.mark.skipif(not HAS_TL, reason="transliteration models not trained")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    s = Settings()
    with TestClient(create_app(s)) as c:
        yield c


@pytest.fixture(scope="module")
def lid():
    from nlp_lab.lid_v2 import LIDv2
    return LIDv2.load()


# ------------------------------------------------------------ code-mixing metrics
def test_metrics_v2_definitions():
    m = codemix.metrics_v2(["kn", "kn", "en", "univ", "kn"])
    # N = 4 language tokens, max = 3 kn -> CMI = 100 * (1 - 3/4) = 25
    assert m["language_tokens"] == 4 and m["cmi"] == 25.0
    # p = (0.75, 0.25): sum p^2 = 0.625, k = 2 -> M = 0.375 / 0.625 = 0.6
    assert m["m_index"] == pytest.approx(0.6)
    # switches kn->en, en->kn over N-1 = 3 (univ skipped) -> 2/3
    assert m["switch_points"] == 2 and m["i_index"] == pytest.approx(0.6667, abs=1e-4)
    assert m["dominant_language"] == "kn" and m["is_code_mixed"]


def test_metrics_v2_monolingual_and_insufficient():
    m = codemix.metrics_v2(["ta", "ta", "ta"])
    assert m["cmi"] == 0.0 and m["m_index"] == 0.0 and m["i_index"] == 0.0 and not m["is_code_mixed"]
    one = codemix.metrics_v2(["en", "univ", "univ"])
    assert one["status"] == "insufficient_tokens" and one["cmi"] is None
    assert codemix.metrics_v2([])["status"] == "insufficient_tokens"


def test_other_indic_counts_as_one_language():
    m = codemix.metrics_v2(["other_indic", "other_indic", "en"])
    assert m["k"] == 2


# -------------------------------------------------------------------- LID v2
@need_v2
def test_lid_v2_native_script_rule(lid):
    r = lid.identify("ನಾನು ಚೆನ್ನಾಗಿದ್ದೀನಿ")
    assert r["label"] == "kn" and r["probability"] is None and r["decision_source"] == "unicode-script"
    assert lid.identify("నేను బాగున్నాను")["label"] == "te"
    assert lid.identify("मैं ठीक हूँ")["label"] == "other_indic"


@need_v2
def test_lid_v2_no_forced_prediction_without_evidence(lid):
    assert lid.identify("123 !!! 😀")["status"] == "insufficient_evidence"
    r = lid.identify("Привет как дела")
    assert r["status"] == "unsupported_script" and r["label"] == "unknown"
    assert lid.identify("Arabic سلام")["status"] in ("uncertain", "predicted")


@need_v2
def test_lid_v2_latin_sentences(lid):
    en = lid.identify("How are you doing today, my friend?")
    assert en["label"] == "en" and en["status"] == "predicted"
    assert abs(sum(en["probabilities"].values()) - 1) < 1e-3
    assert en["probability_type"].startswith("calibrated")
    kn = lid.identify("naanu naale bengaluru ge hogtha iddini mattu nimma mane ge bartini")
    assert kn["forced_label"] == "kn"


@need_v2
def test_lid_v2_short_input_threshold_and_alternatives(lid):
    r = lid.identify("nan")
    assert r["short_input"] and r["threshold"] == pytest.approx(lid.tau_short, abs=1e-4)
    assert len(r["alternatives"]) == 2
    if r["probability"] < lid.tau_short:
        assert r["label"] == "uncertain" and r["forced_label"] in ("kn", "ta", "ml", "te", "other_indic", "en")


@need_v2
def test_lid_v2_token_offsets_and_explanation(lid):
    text = "nan office ge hogbeku, today 10 baje!"
    r = lid.identify(text)
    for t in r["tokens"]:
        assert text[t["start"]:t["end"]] == t["token"]
    labels = {t["token"]: t["label"] for t in r["tokens"]}
    assert labels["10"] == "univ" and labels["!"] == "univ"
    assert r["explanation"] and r["explanation"]["features"]
    for t in r["tokens"]:
        if t["probability"] is not None:
            assert 0 <= t["probability"] <= 1


@need_v2
def test_lid_v2_batch_matches_single(lid):
    texts = ["super movie", "padam kollam", "ninna hesaru enu"]
    batch = lid.identify_batch(texts)
    for t, b in zip(texts, batch):
        s = lid.identify(t, explain=False)
        assert s["forced_label"] == b["forced_label"] and s["probability"] == b["probability"]


# ------------------------------------------------------------ transliteration
@need_tl
def test_transliteration_candidates():
    from nlp_lab import transliterate as T
    for lang in ("kn", "ta", "ml", "te"):
        out = T.transliterate_text("namaskara, 2024!", lang)
        assert out["output"].endswith(", 2024!")        # non-Latin text preserved
        w = out["words"][0]
        assert w["input"] == "namaskara" and 1 <= len(w["candidates"]) <= 5
        assert all(not c["text"].isascii() for c in w["candidates"])
        assert out["input"] == "namaskara, 2024!"         # original preserved


@need_tl
def test_transliteration_lexicon_first():
    from nlp_lab import transliterate as T
    t = T.get("kn")
    roman = next(iter(t.lexicon))
    c = t.candidates(roman)
    assert c[0]["source"] == "lexicon" and c[0]["text"] == t.lexicon[roman][0][0]


# ---------------------------------------------------------------- text mining
TEXT = ("Bengaluru is the capital of Karnataka. Bengaluru is known for its technology industry. "
        "The city has a pleasant climate. Traffic congestion is a major problem in the city.")


@pytest.mark.parametrize("method", ["tfidf", "yake", "textrank"])
def test_keywords(method):
    r = textmine.keywords(TEXT, method, 5)
    assert 1 <= len(r["keywords"]) <= 5
    for k in r["keywords"]:
        assert isinstance(k["score"], float) and k["keyphrase"]
        assert k["keyphrase"] not in textmine.all_stopwords()


def test_keywords_reject_short_input():
    with pytest.raises(textmine.InputError):
        textmine.keywords("hello", "yake")


def test_keyphrases_do_not_cross_sentences():
    r = textmine.keywords("I like Mysore. Palace tours are long.", "tfidf", 20)
    assert all("mysore palace" not in k["keyphrase"] for k in r["keywords"])


def test_summary_is_extractive_and_ordered():
    r = textmine.summarize(TEXT, n_sentences=2)
    picked = [s for s in r["sentences"] if s["selected"]]
    assert len(picked) == 2 and [s["index"] for s in picked] == sorted(s["index"] for s in picked)
    for s in picked:
        assert s["text"] in TEXT and TEXT[s["start"]:s["end"]].strip() == s["text"]
    with pytest.raises(textmine.InputError):
        textmine.summarize("Only one sentence here")


def test_topics_shapes_and_validation():
    docs = ["cricket match india won", "india cricket team batting", "phone camera good", "phone battery camera",
            "match draw cricket", "battery charging phone fast"]
    for method in ("nmf", "lda"):
        r = textmine.topics(docs, 2, method)
        assert len(r["topics"]) == 2 and len(r["document_topics"]) == 6
        for d in r["document_topics"]:
            assert abs(sum(d["distribution"]) - 1) < 1e-3
    with pytest.raises(textmine.InputError):
        textmine.topics(docs[:3], 2)


def test_similarity_verdicts():
    r = textmine.similarity(["Hello world", "hello   WORLD", "Completely different sentence"])
    top = r["pairs"][0]
    assert {top["a"], top["b"]} == {0, 1} and top["verdict"] == "exact duplicate"
    assert any(p["verdict"] == "different" for p in r["pairs"])
    M = np.array(r["matrix_char_cosine"])
    assert np.allclose(M, M.T) and np.allclose(np.diag(M), 1)


# ----------------------------------------------------------------- API layer
def test_v1_contract_unchanged(client):
    r = client.post("/api/nlp/language-identification", json={"text": "Neenga epdi irukeenga"}).json()
    for k in ("script_profile", "primary_language", "primary_language_name", "confidence", "decision_source",
              "sentence_probabilities", "uncertain", "unsupported", "tokens", "word_language_counts"):
        assert k in r
    assert r["primary_language"] == "ta_rom"
    cm = client.post("/api/nlp/code-mixing", json={"text": "nan office ge hogbeku"}).json()
    assert {"tokens", "stats", "script_mixing", "normalized"} <= set(cm)


@need_v2
def test_v2_endpoints(client):
    r = client.post("/api/nlp/language-identification", json={"text": "Padam kollam", "version": "v2"}).json()
    assert r["model_version"] == "lid-v2.0" and "status" in r
    cm = client.post("/api/nlp/code-mixing", json={"text": "nan office ge hogbeku today", "version": "v2"}).json()
    assert cm["metrics"]["status"] in ("ok", "insufficient_tokens") and cm["definitions"]["cmi"]
    assert cm["token_tagger"]["id"] == "v1.1"
    for tagger in ("v1.1", "v2.0"):
        text = "ಇವತ್ತು class ತುಂಬಾ boring ide, 10 baje!"
        r = client.post("/api/nlp/code-mixing", json={"text": text, "version": "v2", "token_tagger": tagger}).json()
        assert r["token_tagger"]["id"] == tagger
        for t in r["tokens"]:
            assert text[t["start"]:t["end"]] == t["token"]
            assert t["label"] in ("en", "kn", "ta", "ml", "te", "other_indic", "univ", "other")
        labels = {t["token"]: t["label"] for t in r["tokens"]}
        assert labels["ಇವತ್ತು"] == "kn" and labels["10"] == "univ"
    assert client.post("/api/nlp/code-mixing", json={"text": "x", "version": "v2", "token_tagger": "v9"}).status_code == 422
    ro = client.post("/api/nlp/romanized/normalize", json={"text": "naanu hogthiddini"}).json()
    assert ro["tokens"] and "variant_key" in ro["tokens"][0]
    s = client.post("/api/nlp/sentiment", json={"text": "Padam semma mass", "lid_version": "v2"}).json()
    assert s["routing"]["source"] in ("lid-v2", "user-selected")
    info = client.get("/api/nlp/lid/v2/info").json()
    assert info["labels"] == ["en", "kn", "ta", "ml", "te", "other_indic"]


@need_tl
def test_transliterate_endpoint(client):
    r = client.post("/api/nlp/transliterate", json={"text": "vanakkam", "language": "ta"})
    assert r.status_code == 200 and r.json()["words"][0]["candidates"]
    assert client.post("/api/nlp/transliterate", json={"text": "hello", "language": "hi"}).status_code == 422


def test_textmine_endpoints(client):
    assert client.post("/api/nlp/keywords", json={"text": TEXT, "method": "textrank"}).status_code == 200
    assert client.post("/api/nlp/summarize", json={"text": TEXT, "n_sentences": 1}).json()["n_selected"] == 1
    assert client.post("/api/nlp/similarity", json={"texts": ["a b c", "a b d"]}).status_code == 200
    assert client.post("/api/nlp/topics", json={"documents": ["a"], "n_topics": 2}).status_code == 422
    assert client.post("/api/nlp/keywords", json={"text": "hi"}).status_code == 422


def test_input_validation(client):
    for path in ("/api/nlp/language-identification", "/api/nlp/code-mixing", "/api/nlp/sentiment"):
        assert client.post(path, json={"text": ""}).status_code == 422
        assert client.post(path, json={"text": "   "}).status_code == 422
        assert client.post(path, json={"text": "x" * 2001}).status_code == 422
    assert client.post("/api/nlp/language-identification", json={"text": "hi", "version": "v9"}).status_code == 422


def test_modules_status_is_honest(client):
    mods = {m["id"]: m for m in client.get("/api/nlp/modules").json()}
    for planned in ("emotion", "ner", "pos"):
        assert mods[planned]["status"] == "PLANNED" and mods[planned]["page"] is None
    assert mods["codemix"]["status"] == "EXPERIMENTAL"   # no human token gold yet
    assert all(m["status"] in ("COMPLETE", "EXPERIMENTAL", "PARTIAL", "PLANNED") for m in mods.values())


def test_registry_metrics_have_sources(client):
    reg = client.get("/api/nlp/registry").json()
    for m in reg["models"]:
        for e in m.get("evaluation", []):
            assert e["source"], m["id"]


def test_inference_log_stores_no_text(client):
    client.post("/api/nlp/language-identification", json={"text": "secret words here"})
    log = client.get("/api/nlp/inference-log").json()
    assert log and all(set(e) == {"endpoint", "ms", "ok", "at"} for e in log)
    assert "secret" not in json.dumps(log)


# -------------------------------------------------------------- data integrity
def test_processed_lid_splits_are_leak_free():
    p = DATASETS_DIR / "processed" / "lid_v2" / "sentences.jsonl.gz"
    if not p.exists():
        pytest.skip("processed data missing")
    import sys
    sys.path.insert(0, str(DATASETS_DIR.parent / "experiments" / "lid_v2"))
    import common as C
    keys = {"train": set(), "val": set(), "test": set()}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            keys[r["split"]].add(C.norm_key(r["text"]))
    assert not keys["train"] & keys["test"] and not keys["train"] & keys["val"] and not keys["val"] & keys["test"]
    man = json.loads((p.parent / "manifest.json").read_text(encoding="utf-8"))
    assert sum(len(v) for v in keys.values()) <= man["sentences"]["rows"]


def test_original_artifacts_retained():
    for f in ("lid/word_lid.joblib", "lid/sentence_lid.joblib", "sentiment/kn_logreg.joblib",
              "lid_v2/baselines/v1_0_5class/sentence_lid.joblib"):
        assert (MODELS_DIR / f).exists(), f


# ------------------------------------------------------------ product scope (Companion removed)
def test_health_has_no_companion(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and "companion" not in h and h["nlp_lab"]["lid_v2_ready"] in (True, False)
    assert "version" in h and "started_at" in h


def test_companion_api_is_gone(client):
    for path in ("/api/companion/status", "/api/companion/conversations", "/api/companion/chat"):
        assert client.get(path).status_code in (404, 405)


def test_research_indexes(client):
    inv = client.get("/api/nlp/datasets/inventory")
    if inv.status_code == 503:
        pytest.skip("research index not built")
    d = inv.json()
    ids = {x["id"] for x in d["sources"] + d["derived"]}
    assert {"dakshina", "dravidiancodemix", "lid_v2_sentences", "gold_lid_v2"} <= ids
    for s in d["sources"]:
        assert s["licence"]
    gold = next(x for x in d["derived"] if x["id"] == "gold_lid_v2")
    assert "PENDING" in gold["quality_status"] or gold["rows"]
    ex = client.get("/api/nlp/experiments").json()["experiments"]
    assert ex and all(e["source"] and e["date"] and e["script"] for e in ex)
    dates = [e["date"] for e in ex]
    assert dates == sorted(dates, reverse=True)


def test_registry_status_fields(client):
    for m in client.get("/api/nlp/registry").json()["models"]:
        assert m["training_status"].startswith("trained in this project")
        assert m["deployment"]


# ------------------------------------------------------------ audit regressions (December 2026)
def test_topics_stopword_only_documents_is_422_not_500(client):
    r = client.post("/api/nlp/topics", json={"documents": ["the of and", "is a the", "and or", "the the"], "n_topics": 2})
    assert r.status_code == 422 and "content words" in r.json()["detail"]


@pytest.mark.parametrize("method", ["get", "post", "put", "delete"])
def test_unknown_api_paths_are_404_for_every_method(client, method):
    for path in ("/api/companion/chat", "/api/nlp/does-not-exist", "/api/x"):
        assert getattr(client, method)(path).status_code == 404


@need_v2
def test_v2_default_tagger_skips_v2_tagging_but_keeps_decision(client, lid):
    text = "Naanu office ge hogbeku but meeting ide"
    full, fast = lid.identify(text), lid.identify(text, tokens=False)
    for k in ("label", "forced_label", "status", "probability", "probabilities"):
        assert full[k] == fast[k]
    assert "tokens" not in fast and fast["explanation"]["features"] == full["explanation"]["features"]
    r = client.post("/api/nlp/language-identification", json={"text": text, "version": "v2"}).json()
    assert r["token_tagger"]["id"] == "v1.1" and all("v1.1" in (t["source"] or "") for t in r["tokens"] if t["script"] == "Latin")
    assert r["token_language_counts"].get("kn", 0) >= 3


@need_v2
@pytest.mark.parametrize("text,lang", [
    ("Naanu ivattu beligge bega eddu office ge hogi kelasa mugisi sanje mane ge bande.", "kn"),
    ("Naan inniki kaalaila seekiram ezhunthu office ku poitu saayangalam veetukku vanthen.", "ta"),
    ("Njan innu raavile neerathe ezhunnettu officil poyi vaikunneram veetil thirichu vannu.", "ml"),
    ("Nenu ivvala podduna tvaraga lechi office ki velli saayantram intiki vachanu.", "te"),
    ("The meeting was postponed because the manager is travelling.", "en"),
    ("ನಾನು ಮನೆಗೆ ಹೋಗುತ್ತಿದ್ದೇನೆ", "kn"), ("நான் வீட்டுக்கு போகிறேன்", "ta"), ("ഞാൻ വീട്ടിൽ പോകുന്നു", "ml"), ("నేను ఇంటికి వెళ్తున్నాను", "te"),
])
def test_lid_regression_long_and_native(lid, text, lang):
    """Regression guard from the audit's diagnostic set (auditor-written; not training data, not a benchmark)."""
    assert lid.identify(text, explain=False, tokens=False)["label"] == lang


def test_registry_artifacts_match_disk():
    import hashlib
    reg = json.loads((MODELS_DIR / "registry.json").read_text(encoding="utf-8"))
    root = MODELS_DIR.parent
    for m in reg["models"]:
        for a in m["artifacts"]:
            p = root / a["path"]
            assert p.exists(), a["path"]
            assert hashlib.sha256(p.read_bytes()).hexdigest()[:16] == a["sha256_16"], a["path"]
