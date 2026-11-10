"""Unit tests for deterministic NLP Lab components (no trained models needed)."""
from nlp_lab import codemix
from nlp_lab.data import map_label, parse_line
from nlp_lab.normalize import basic_normalize, romanized_fold
from nlp_lab.script import script_profile, token_script, tokenize


def test_script_identification():
    assert script_profile("ನಾನು ಚೆನ್ನಾಗಿದ್ದೀನಿ")["text_type"] == "native"
    assert script_profile("ನಾನು ಚೆನ್ನಾಗಿದ್ದೀನಿ")["dominant_script"] == "Kannada"
    assert script_profile("நான் நல்லா இருக்கேன்")["dominant_script"] == "Tamil"
    assert script_profile("സുഖമാണോ")["dominant_script"] == "Malayalam"
    assert script_profile("Yeno hengidiyaa")["text_type"] == "romanized"
    assert script_profile("ನಾನು today ತುಂಬಾ busy ಇದ್ದೀನಿ")["text_type"] == "mixed_script"
    assert script_profile("123 !!")["text_type"] == "other"


def test_tokenizer_keeps_indic_words_whole():
    toks = tokenize("ಇವತ್ತು class ತುಂಬಾ boring ide.")
    assert toks == ["ಇವತ್ತು", "class", "ತುಂಬಾ", "boring", "ide", "."]
    assert [token_script(t) for t in toks] == ["Kannada", "Latin", "Kannada", "Latin", "Latin", "Punct"]


def test_normalisation():
    # punctuation is tokenised one character at a time; elongation is reduced inside words
    assert basic_normalize("Superrrr movie!! https://x.y @fan 2020") == "superr movie ! ! <url> <user> <num>"
    assert romanized_fold("hengidiyaa") == romanized_fold("hengidiyaaa") == romanized_fold("hengidiya")
    assert romanized_fold("Pwoli") == "pvoli"


def test_codemix_indices():
    s = codemix.stats(["kn_rom", "en", "kn_rom", "kn_rom", "en", "univ"])
    assert s["language_tokens"] == 5 and s["language_independent_tokens"] == 1
    assert s["cmi"] == 40.0                     # 100 * (1 - 3/5)
    assert s["switch_points"] == 3 and s["i_index"] == 0.75
    assert abs(s["m_index"] - (1 - (0.36 + 0.16)) / (0.36 + 0.16)) < 1e-3
    mono = codemix.stats(["en", "en"])
    assert mono["cmi"] == 0 and not mono["is_code_mixed"]
    # script variants of one language are the same language
    assert not codemix.stats(["kn", "kn_rom"])["is_code_mixed"]


def test_dataset_line_parsing_and_labels():
    assert parse_line("Bro nin ello hogbutte bedu bro;Positive;\n") == ("Bro nin ello hogbutte bedu bro", "Positive")
    assert parse_line("a;b; c;Negative;") == ("a;b; c", "Negative")
    assert parse_line("Thala mass\tPositive\n") == ("Thala mass", "Positive")
    assert map_label("unknown_state") == "neutral"
    assert map_label("Mixed_feelings") is None
    assert map_label("not-kannada") is None


def _word(**probs):
    from nlp_lab.lid import LATIN_CLASSES
    return {c: probs.get(c, 0.0) for c in LATIN_CLASSES}


def _context(**probs):
    from nlp_lab.lid import SentenceContext
    top = max((c for c in probs if c != "en"), key=probs.get)
    return SentenceContext([], top, probs[top], max(probs, key=probs.get) == "en", probs)


def _decode(words, ctx):
    from nlp_lab.lid import LIDSystem
    lid = object.__new__(LIDSystem)  # decode_latin needs no trained model
    return [t.lang for t in lid.decode_latin([w for w, _ in words], [f for _, f in words], ctx)]


NAN = _word(ta_rom=0.44, hi_rom=0.44, kn_rom=0.01, en=0.003)
HOGBEKU = _word(kn_rom=0.95)
PANRINGA = _word(ta_rom=0.95)


def test_shared_word_follows_a_kannada_english_sentence():
    ctx = _context(kn_rom=0.8, ta_rom=0.01, en=0.1)
    assert _decode([("nan", NAN), ("hogbeku", HOGBEKU)], ctx) == ["kn_rom", "kn_rom"]


def test_shared_word_picks_its_likelier_language_in_a_kannada_tamil_sentence():
    ctx = _context(kn_rom=0.5, ta_rom=0.4, en=0.05)
    tags = _decode([("nan", NAN), ("hogbeku", HOGBEKU), ("panringa", PANRINGA)], ctx)
    assert tags == ["ta_rom", "kn_rom", "ta_rom"]


def test_language_the_sentence_rules_out_is_not_evidence():
    ctx = _context(kn_rom=0.9, si_rom=0.001, en=0.05)
    assert _decode([("nan", NAN), ("ge", _word(si_rom=0.95, kn_rom=0.01))], ctx) == ["kn_rom", "kn_rom"]


def test_english_word_stays_english_in_an_indic_sentence():
    ctx = _context(kn_rom=0.8, en=0.1)
    assert _decode([("office", _word(en=0.6, kn_rom=0.05))], ctx) == ["en"]


def test_new_native_scripts_decide_the_language():
    from nlp_lab.script import NATIVE_SCRIPT_LANG, token_script
    for word, lang in [("తెలుగు", "te"), ("বাংলা", "bn"), ("ਪੰਜਾਬੀ", "pa"), ("ગુજરાતી", "gu"), ("සිංහල", "si"), ("اردو", "ur")]:
        assert NATIVE_SCRIPT_LANG[token_script(word)] == lang
