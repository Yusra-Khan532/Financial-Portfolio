"""Task #890 (A14, L4 filing links, the next step after #2469): a sentence that names several periods, each figure beside its own ("revenue
stepped up from ₹1,023 Cr in Oct–Dec 2025 to ₹1,456 Cr in Jan–Mar 2026"), gives each figure its own period's filing mark
(finlit/learn/sourcemarks.py `_own_period`).

1. One company named (or its snapshot heading), a statement word between the name and the figure, and the figure written right before
   "in" or "for" and its period: that figure is the company's for that period, even after "from", "against" or "than".
2. Never: a figure not right before its period ("38.3% more than a year earlier and 19.8% more than in Apr–Jun 2026"), a group or two
   companies, another's possessive or a market word between, an approximation, a half year or four quarters, a share ("51% of its").
3. Every deep report: each such mark names its company, sits right before its own period, and marking changes no text.
"""
import glob
import html
import json
import re
from pathlib import Path

from finlit.learn import pack
from finlit.learn import sourcemarks as M

NAMES = {"SPRAUTO": "SPR Auto Technologies Ltd", "INDIGO": "InterGlobe Aviation Ltd", "TIINDIA": "Tube Investments of India Ltd"}


def _c(body, names=NAMES, key="quarter"):
    return [(c["symbol"], c["end_date"], c["figure"]) for c in M.candidates([{"key": key, "lead": "", "body_html": body}], names)]


def test_each_figure_beside_its_own_period_takes_that_period():
    s = "<p>SPR Auto Technologies' quarterly revenue stepped up from ₹1,023 Cr in Oct–Dec 2025 to ₹1,456 Cr in Jan–Mar 2026.</p>"
    assert _c(s) == [("SPRAUTO", "2025-12-31", "₹1,023 Cr"), ("SPRAUTO", "2026-03-31", "₹1,456 Cr")]
    s = "<p>IndiGo's net profit was ₹2,176 Cr in Jul–Sep 2026 against ₹987 Cr in Jul–Sep 2025.</p>"
    assert _c(s) == [("INDIGO", "2025-09-30", "₹987 Cr"), ("INDIGO", "2026-09-30", "₹2,176 Cr")] or \
        sorted(_c(s)) == [("INDIGO", "2025-09-30", "₹987 Cr"), ("INDIGO", "2026-09-30", "₹2,176 Cr")]
    s = "<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026, against ₹16,800 Cr in Jul–Sep 2025.</p>"   # pinned as "none" before this rule
    assert sorted(_c(s, {"HDFCBANK": "HDFC Bank Ltd"})) == [("HDFCBANK", "2025-09-30", "₹16,800 Cr"), ("HDFCBANK", "2026-09-30", "₹20,700 Cr")]
    s = "<h3>Tube Investments of India</h3><p>Its revenue rose to ₹5,292 Cr in Jul–Sep 2026 from ₹4,366 Cr in Jul–Sep 2025.</p>"
    assert sorted(_c(s, key="cos")) == [("TIINDIA", "2025-09-30", "₹4,366 Cr"), ("TIINDIA", "2026-09-30", "₹5,292 Cr")]


def test_never_a_figure_away_from_its_period_a_group_or_an_approximation():
    assert _c("<p>In Jul–Sep 2026 IndiGo's revenue was ₹23,364 Cr, 38.3% more than a year earlier and 19.8% more than in Apr–Jun 2026.</p>") == []
    # the second period is a comparison's base, never 19.8%'s; the first figure's period opens the sentence, not beside it: no mark
    assert _c("<p>Combined revenue rose from ₹81,838 Cr in Jul–Sep 2025 to ₹1,07,885 Cr in Jul–Sep 2026.</p>") == []        # no company
    assert _c("<p>IndiGo and SPR Auto Technologies earned ₹900 Cr in Jul–Sep 2025 and ₹1,100 Cr in Jul–Sep 2026.</p>") == []  # two companies
    assert _c("<p>IndiGo's revenue was about ₹20,000 Cr in Jul–Sep 2025 and ₹23,364 Cr in Jul–Sep 2026.</p>") == [
        ("INDIGO", "2026-09-30", "₹23,364 Cr")]                                   # "about" is not the filed figure
    assert _c("<p>IndiGo's market value was ₹1,90,000 Cr in Jul–Sep 2025 and ₹2,15,845 Cr in Jul–Sep 2026.</p>") == []       # not a statement figure
    assert _c("<p>IndiGo's revenue was ₹40,000 Cr in H1 FY27 and ₹23,364 Cr in Jul–Sep 2026.</p>") == []                    # a half year
    assert _c("<p>IndiGo's revenue grew, with Akasa's ₹1,200 Cr in Jul–Sep 2025 and ₹1,500 Cr in Jul–Sep 2026.</p>") == []    # another's possessive


def test_every_deep_reports_own_period_marks_name_their_company_and_sit_before_their_period():
    total = 0
    for f in sorted(glob.glob(str(pack.DEEP / "*.json"))):
        rep = json.loads(Path(f).read_text())
        facts = json.loads((Path(__file__).resolve().parents[2] / rep["facts"].split("finlit-platform/")[-1]).read_text())
        names = {c["symbol"]: c["name"] for c in facts.get("companies") or [] if c.get("name")}
        secs = [dict(s) for s in rep["sections"]]
        cands = M.candidates(secs, names)
        for c in cands:
            if c.get("via") not in ("own period", "own period, heading"):
                continue
            total += 1
            h = secs[c["section"]][c["field"]]
            after = html.unescape(re.sub(r"<[^>]+>", "", h[c["end"]:c["end"] + 200]))      # the text right after this mark's own figure
            m = re.match(r"\s+(?:in|for)\s+(?:the\s+)?", after)
            assert m, c
            assert {p[0].isoformat() for p in M.periods(after[m.end():m.end() + 24])} >= {c["end_date"]}, c
        texts = [html.unescape(re.sub(r"<[^>]+>", "", (s.get("lead") or "") + (s.get("body_html") or ""))) for s in secs]
        M.apply_marks(secs, cands, names, {(c["symbol"], c["end_date"]): {"link": "https://nsearchives.nseindia.com/corporate/X.pdf", "filed": "2026-10-18"} for c in cands})
        assert [html.unescape(re.sub(r"<[^>]+>", "", (s.get("lead") or "") + (s.get("body_html") or ""))) for s in secs] == texts, rep["doc_id"]
    assert total >= 100


def test_two_companies_and_two_periods_give_no_figure_another_companys_mark():
    # the coordinator's pin: each company beside its own figure and period; with two companies named, neither figure takes a mark
    assert _c("<p>IndiGo's revenue of ₹23,364 Cr in Jul–Sep 2026 against SPR Auto Technologies' ₹1,456 Cr in Jan–Mar 2026.</p>") == []
    assert _c("<p>SPR Auto Technologies earned ₹1,456 Cr in Jan–Mar 2026, and IndiGo ₹23,364 Cr in Jul–Sep 2026.</p>") == []
    # under a company's heading, another (unlisted) company's possessive stops the mark of the figure after it, never moves it
    h = "<h3>InterGlobe Aviation</h3><p>Its revenue was ₹23,364 Cr in Jul–Sep 2026 against Akasa's ₹1,500 Cr in Jul–Sep 2025.</p>"
    assert _c(h, key="cos") == [("INDIGO", "2026-09-30", "₹23,364 Cr")]
