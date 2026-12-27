"""B86, SEBI's board meeting of 22 Dec 2026 (coordinator, 24 Dec 2026; KC-3 found it, KC-PLAN checked it on main): the page said "now every
issue but an offer for sale needs one" (a monitoring agency), but the board's decisions are approved, not notified, so today's thresholds still
apply. SEBI's release (PR No. 85/2026) gives them: a monitoring agency only when an IPO, preferential issue or QIP raises more than ₹100 crore,
₹50 crore in an SME IPO. The page now states each decision's stage and today's rules, and adds the SME offer-for-sale framework the release has."""
import json
import re

from finlit.learn import chunker, content, loader

PR = "https://www.sebi.gov.in/sebi_data/attachdocs/dec-2026/1798102768606.pdf"
SLIPS = [r"\bnow every issue\b", r"\bevery issue now needs\b", r"\bnow follows\b", r"\bmust list\b", r"\bmade a monitoring agency compulsory\b",
         r"\bAIFs get\b", r"\bis removed\b", r"\bCustodians must\b", r"\bWas ₹2 lakh\b"]


def _doc():
    return loader.checked(content.stored("B86"))


def _text(d):
    return re.sub(r"<[^>]+>", " ", json.dumps([d.get("meta")] + [[s["lead"], s["body_html"]] for s in d["sections"]], ensure_ascii=False))


def test_no_decision_is_described_as_in_force():
    d, issues = _doc()
    assert not [i for i in issues if i.level == "error"]
    t = _text(d)
    for slip in SLIPS:
        assert not re.search(slip, t), slip
    pieces = " ".join(p["text"] for p in chunker.pieces(d, "d"))
    assert "now every issue but an offer for sale needs one" not in pieces


def test_todays_monitoring_agency_thresholds_and_the_stage_are_stated():
    d, _ = _doc()
    proc = next(s for s in d["sections"] if s["key"] == "proc")
    body = proc["body_html"]
    assert "Today a monitoring agency is needed only when an IPO, a preferential issue or a QIP raises more than ₹100 crore, or more than ₹50 crore in an SME IPO" in body
    assert "would need one once it is notified" in body and "not notified as of 24 Dec 2026" in body
    assert proc["lead"].startswith("Approved by the board, not yet notified:")


def test_every_decision_has_its_stage_and_the_source_is_the_live_release():
    d, _ = _doc()
    what = next(s for s in d["sections"] if s["key"] == "what")["body_html"]
    rows = re.findall(r"<tr>(.*?)</tr>", what)[1:]
    assert len(rows) == 8
    for r in rows[:7]:
        assert "Approved 22 Dec 2026; not notified" in r, r[:80]
    assert "Approved 22 Dec 2026; not a rule change" in rows[7]
    assert "each was approved by SEBI's board on 22 Dec 2026, and none was notified as of 24 Dec 2026" in what
    assert "the NISM decision is an application to the UGC, not a rule change" in what
    assert PR in what and "1797943932566" not in json.dumps(d)                    # the old address answers 404


def test_the_sme_offer_for_sale_framework_is_given_and_the_faq_keeps_the_question():
    d, _ = _doc()
    sme = next(s for s in d["sections"] if s["key"] == "sme")["body_html"]
    assert "Offer for sale in an SME IPO" in sme and "one-year holding requirement" in sme and "<th>Today</th><th>Once notified</th>" in sme.replace("\n", "")
    faq = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    assert re.findall(r"<summary>(.*?)</summary>", faq) == ["What did SEBI change at its latest board meeting?", "What are SEBI's new SME IPO rules?"]
    assert "none was notified as of 24 Dec 2026, so today's rules still apply" in faq


def test_the_monitoring_agency_scope_reads_the_same_everywhere_and_no_template_mark_is_left():
    """Coordinator, 26 Dec 2026: the summary and the FAQ said "for every issue" while the table and the section said "every issue but an offer
    for sale"; the release (3.1) excludes an offer for sale by selling shareholders. And the last FAQ answer printed "(SEBI, {D})"."""
    d, _ = _doc()
    t = json.dumps([d["meta"], d["sections"]], ensure_ascii=False) + json.dumps(content.stored("B86"), ensure_ascii=False)
    raw = json.loads(open(content.pack.concept_files()["B86"], encoding="utf-8").read())
    t += json.dumps(raw["ai_answers"], ensure_ascii=False)
    assert not re.search(r"every issue(?! but an offer for sale)", t)
    assert len(re.findall(r"every issue but an offer for sale", t)) >= 4
    assert "{D}" not in t and "(SEBI, 22 Dec 2026)." in t

