"""Task #640: FinLit Learn, Phase 1. The pre-publish checks (spec 11, acceptance check 13.3): the pack's reference/checks.py tests ported, and every
published page passes them (a section or line with an error is held, never shown)."""

from finlit import jsonx
from pathlib import Path

from finlit.learn import checks, content, live, loader, tree


ROOT = Path(__file__).resolve().parents[2]
PSB = content.PSB
AD = content.AD
ALLOW = checks.ALLOW


def checked(doc_id, view="quick"):
    return loader.checked(content.stored(doc_id, view))[0]


# ------------------------------------------------------------------------------------------------ checks (spec 11; reference/tests ported)
def test_check_scale_sum_and_base():
    hist = [3327400, 3190000, 3050000, 2980000]
    assert checks.check_scale("HDFCBANK_DEPOSITS", 33274000, hist) and not checks.check_scale("HDFCBANK_DEPOSITS", 3327400, hist)
    assert not checks.check_sum("GST", [35.0, 44.5, 90.2, 12.3], 182.0, tol=0.5) and checks.check_sum("GST", [35.0, 44.5, 90.2, 12.3], 190.0)
    assert checks.check_base("IIP", "2022-23", "2011-12")


def test_call_words_and_broker_names_are_errors_procurement_phrases_are_not():
    assert checks.check_words("x", "Investors should buy the stock before results.")
    assert checks.check_words("x", "Price target of ₹2,000.")
    assert checks.check_words("x", "Open an account on Upstox.") and checks.check_words("x", "Dhan shows it too.")
    assert not checks.check_words("x", "You hold HDFC Bank. The government holds 71.6% of HAL. Who's buying.")
    assert not checks.check_words("x", "Items the forces may buy only from Indian makers.")
    assert not checks.check_words("x", "Category Buy (Indian-IDDM) comes first.", allow=("Buy (Indian-IDDM)",))


def test_one_line_answers_must_answer():
    assert checks.check_lead("x", "read", "Five numbers tell most of the story.")
    assert not checks.check_lead("x", "res", "Profit grew at 14 of the 16 private banks reviewed.")
    assert not checks.check_lead("x", "src", "Where each number comes from.")
    assert [i.level for i in checks.check_lead("x", "res", " ".join(["word"] * 46) + " 4")] == ["warn"]


def test_links_samples_and_disclaimer():
    assert checks.check_links("x", '<a href="https://www.rbi.org.in/x">RBI</a>') == []
    assert checks.check_links("x", '<a href="https://www.kotakneo.com/x">a</a>')[0].level == "error"
    assert checks.check_links("x", '<a href="https://example-news.com/x">a</a>')[0].level == "warn"
    assert checks.check_samples("x", '<span class="kd-s">sample</span>')[0].level == "error"
    assert checks.run_page("<footer>Information only, not investment advice.</footer>") == []
    assert checks.run_page("<footer></footer>")[0].level == "error"


def test_every_published_one_line_answer_passes_and_no_page_carries_an_error():
    for doc_id, view in content.every_view():
        d = checked(doc_id, view)
        shown = {s["key"] for s in d["sections"] if not s.get("held") and not s.get("writing")}
        sec_err = [i for i in checks.run_doc(d) if i.level == "error" and i.key in shown and "/" not in (i.key or "")]
        assert sec_err == [], (doc_id, view, sec_err)
        for s in d["sections"]:
            if s["key"] in shown and s.get("lead"):
                assert [i for i in checks.check_lead("x", s["key"], s["lead"]) if i.rule == "lead_length"] == [], (doc_id, s["key"])


def test_the_sanitiser_keeps_the_pack_html_safe():
    html = content.stored(PSB, "full")
    flat = jsonx.dumps(html).decode()
    assert "<script" not in flat and "onclick" not in flat.lower() and "javascript:" not in flat.lower()
    assert 'data-g="' not in flat and 'data-toast' not in flat
    from finlit.learn import sanitize
    out = sanitize.clean('<p onclick="x()">a<script>alert(1)</script><a href="javascript:alert(1)">b</a><a href="https://rbi.org.in">c</a></p>', lambda p: None, lambda k: None)
    assert "script" not in out and "onclick" not in out and "javascript" not in out and 'rel="noopener noreferrer"' in out


def test_live_section_answers_are_facts_with_numbers_and_pass_the_lead_check():
    d = tree.by_id()["B05"]
    cards = {"cards": [{"key": "cpi", "label": "CPI inflation", "value": 6.09, "unit": "%", "period": "Oct 2026", "date": "2026-10-31", "prev": 5.54,
                        "prevPeriod": "Sep 2026", "source": "MoSPI"}]}
    lead = live.lead_for("series_glance", cards, d)
    assert lead == "CPI inflation was 6.09% for Oct 2026 (MoSPI), against 5.54% in Sep 2026."
    for kind, data in (("t1_glance", {"companies": 21, "state": {"word": "Rising together", "date": "2026-12-09"}}),
                       ("policy_glance", {"rates": [{"key": "repo", "value": 6.0}], "as_of": "2026-12-10", "last_decision": {"date": "2026-12-04", "bp": 50}}),
                       ("calendar", {"rows": [{"title": "Union Budget 2027-28", "date": "2027-02-01"}]})):
        lead = live.lead_for(kind, data, tree.by_id()[PSB])
        assert lead and not [i for i in checks.check_lead("x", "glance", lead) if i.level == "error"] and not checks.check_words("x", lead), lead
    assert live.lead_for("series_glance", None, d) == ""
