"""The coordinator's decision of 21 Dec 2026 (A3-extra ranks 228-282, hand-written before launch): a thin A3-extra doc is written at the length its
data supports, never padded. scripts/deep_report_audit.py scales the prose minimums to THIN_MIN_WORDS only when all three hold: an A3-extra doc
(no Full report in the team's pack), its group worth under THIN_VALUE_CR, and its fact file's own text under THIN_FACT_WORDS words. Both sides
of the rule are pinned here: a full-size A3-extra, a thin group with a long fact file, and a doc with a Full report all still need MIN_WORDS."""

import importlib.util
from pathlib import Path

from finlit.learn import pack

AUDIT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_audit.py"
CYCLES = "A-B-consumer-durables--consumer-durables--cycles"          # A3-extra rank 281: one micro-cap, the pack's Quick view only
BANKS = "A-I-financial-services--banks"                              # a doc with a Full report in the team's pack


def _audit():
    spec = importlib.util.spec_from_file_location("deep_report_audit", AUDIT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _facts(value_cr, pack_words):
    return {"aggregate": {"total_value_cr": value_cr}, "pack": {"quick": {"sections": [{"key": "what", "text": "word " * pack_words}]}}}


KEYS = ("key", "overview", "demand", "money", "quarter", "peer", "profit", "bs", "drivers", "policy", "val", "risk", "watch", "cos", "faq", "gloss",
        "meth")
THIN = {"overview": 120, "demand": 120, "money": 120, "quarter": 120, "profit": 100, "bs": 100, "drivers": 160, "policy": 80, "val": 80,
        "risk": 120, "watch": 60, "cos": 400}                       # each section at its scaled minimum (2/5 of STANDARD's): 1,580 words
OTHERS = 90                                                         # key, peer, faq, gloss, meth: 450 more, 2,030 in all


def _doc(doc_id, scale=1.0):
    words = {k: round(THIN.get(k, OTHERS) * scale) for k in KEYS}
    return {"doc_id": doc_id, "sections": [{"key": k, "body_html": "<p>" + "word " * words[k] + "</p>"} for k in KEYS]}


def _word_errors(au, doc, facts):
    return [e for e in au.depth(doc, facts) if "words of prose" in e]


def test_the_two_docs_are_what_the_rule_reads():
    assert (CYCLES, "full") not in pack._index() and (CYCLES, "quick") in pack._index()
    assert (BANKS, "full") in pack._index()


def test_a_thin_a3_extra_doc_needs_the_scaled_minimums_only():
    au = _audit()
    facts = _facts(56, 450)
    assert au.thin_extra(_doc(CYCLES), facts)
    total, per = au.word_minimums(_doc(CYCLES), facts)
    assert total == au.THIN_MIN_WORDS == 2000
    assert per == {k: round(v * 2000 / 5000) for k, v in au.MIN_SECTION_WORDS.items()} == THIN
    assert _word_errors(au, _doc(CYCLES), facts) == []                           # 2,030 words, every section at its scaled minimum
    errs = _word_errors(au, _doc(CYCLES, 0.9), facts)                            # 1,827 words: short of 2,000, and each section short too
    assert "1827 words of prose (at least 2000, a thin A3-extra doc)" in errs
    assert "cos: 360 words of prose (at least 400)" in errs


def test_a_full_size_a3_extra_still_needs_five_thousand_words():
    au = _audit()
    doc = _doc(CYCLES)
    for facts in (_facts(1000, 450), _facts(5_23_903, 450), _facts(56, 1000), _facts(56, 2400), {"aggregate": {}, "pack": {}}, None):
        assert not au.thin_extra(doc, facts)
        assert au.word_minimums(doc, facts) == (au.MIN_WORDS, au.MIN_SECTION_WORDS) and au.MIN_WORDS == 5000
        errs = _word_errors(au, doc, facts)
        assert "2030 words of prose (at least 5000)" in errs and "cos: 400 words of prose (at least 1000)" in errs


def test_a_doc_with_a_full_report_is_never_thin():
    au = _audit()
    assert not au.thin_extra(_doc(BANKS), _facts(56, 450))
    assert au.word_minimums(_doc(BANKS), _facts(56, 450))[0] == 5000


def test_the_other_depth_checks_stay_for_a_thin_doc():
    au = _audit()
    doc = _doc(CYCLES)
    doc["sections"] = [s for s in doc["sections"] if s["key"] != "watch"]
    errs = au.depth(doc, _facts(56, 450))
    assert "missing section watch" in errs and any(e.endswith(f"tables (at least {au.MIN_TABLES})") for e in errs)
