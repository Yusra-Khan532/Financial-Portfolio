"""Task #890 (A14, L4 filing links, train 24): a company snapshot's own sentences ("In Jul–Sep 2026 its revenue was ₹38,280 Cr") get the
filing mark of the company its heading names (finlit/learn/sourcemarks.py candidates).

1. Under an <h3> that names exactly one company of the group, a sentence that names no company and says "its" or "It" before the statement
   figure is that company's.
2. Never: a heading that names no company or two; a block where another company was named since the heading (then "its" could be either);
   a sentence about the industry or a group; text before the first heading; a lead.
3. Every deep report: each such mark sits under a heading naming its company, and marking changes no text.
"""
import glob
import html
import json
import re
from pathlib import Path

from finlit.learn import pack
from finlit.learn import sourcemarks as M

NAMES = {"MOTHERSON": "Samvardhana Motherson International Ltd", "TIINDIA": "Tube Investments of India Ltd", "SONACOMS": "Sona BLW Precision Forgings Ltd"}
H3 = '<h3><a href="/stocks/MOTHERSON">Samvardhana Motherson International</a></h3>'


def _c(body, names=NAMES, key="cos", lead=""):
    return [(c["symbol"], c["end_date"], c["figure"]) for c in M.candidates([{"key": key, "lead": lead, "body_html": body}], names)]


def test_a_snapshot_sentence_with_its_takes_the_headings_company():
    body = H3 + "<p>Samvardhana Motherson makes wiring harnesses and mirrors. In Jul–Sep 2026 its revenue was ₹38,280 Cr, 26.9% more than a year earlier.</p>"
    assert _c(body) == [("MOTHERSON", "2026-09-30", "₹38,280 Cr")]
    body = H3 + "<p>It earned ₹1,175 Cr of net profit in Jul–Sep 2026.</p>"
    assert _c(body) == [("MOTHERSON", "2026-09-30", "₹1,175 Cr")]
    body = '<h3>Tube Investments of India</h3><p>Its FY26 revenue was ₹22,847 Cr.</p>'      # the heading names it in words
    assert _c(body) == [("TIINDIA", "2026-03-31", "₹22,847 Cr")]


def test_never_without_one_company_in_the_heading_or_after_another_is_named():
    p = "<p>In Jul–Sep 2026 its revenue was ₹38,280 Cr.</p>"
    assert _c("<h3>The next listed companies</h3>" + p) == []                                   # no company in the heading
    assert _c("<h3>Samvardhana Motherson International and Sona BLW Precision Forgings</h3>" + p) == []   # two
    assert _c(H3 + "<p>Sona BLW Precision Forgings is its supplier of motors.</p>" + p) == []   # another company named since the heading
    assert _c(p) == []                                                                          # before any heading
    assert _c("", lead="In Jul–Sep 2026 its revenue was ₹38,280 Cr.") == []                    # a lead
    assert _c(H3 + "<p>In Jul–Sep 2026 the industry's revenue was ₹1,80,000 Cr and its margin 11.2%.</p>") == []
    assert _c(H3 + "<p>In Jul–Sep 2026 its 14 peers earned ₹9,000 Cr of net profit.</p>") == []
    # the next heading ends the block: a sentence under a heading with no company is never the earlier one's
    assert _c(H3 + "<p>It makes mirrors.</p><h3>Smaller companies</h3>" + p) == []


def test_every_deep_reports_snapshot_marks_sit_under_their_companys_heading_and_change_no_text():
    total = 0
    for f in sorted(glob.glob(str(pack.DEEP / "*.json"))):
        rep = json.loads(Path(f).read_text())
        facts = json.loads((Path(__file__).resolve().parents[2] / rep["facts"].split("finlit-platform/")[-1]).read_text())
        names = {c["symbol"]: c["name"] for c in facts.get("companies") or [] if c.get("name")}
        secs = [dict(s) for s in rep["sections"]]
        cands = M.candidates(secs, names)
        allp = " ".join((s.get("lead") or "") + " " + (s.get("body_html") or "") for s in secs)
        lw = set(re.findall(r"\b[a-z][a-z]{3,}\b", html.unescape(re.sub(r"<[^>]+>", " ", allp))))
        keys, words = M.company_keys(names, lw), M.name_words(names)          # the same keys as candidates
        for c in cands:
            if c.get("via") != "heading":
                continue
            total += 1
            h = secs[c["section"]][c["field"]]
            head = h[:c["start"]].rfind("<h3")
            assert head >= 0 and "<h2" not in h[head:c["start"]], c
            ht = re.search(r"<h3\b[^>]*>([\s\S]*?)</h3>", h[head:]).group(1)
            assert f'/stocks/{c["symbol"]}"' in ht or c["symbol"] in M.named(M._text_of(ht), keys, words), c
            assert re.search(r"(?i)\bits?\b", c["sentence"]), c
        texts = [html.unescape(re.sub(r"<[^>]+>", "", (s.get("lead") or "") + (s.get("body_html") or ""))) for s in secs]
        M.apply_marks(secs, cands, names, {(c["symbol"], c["end_date"]): {"link": "https://nsearchives.nseindia.com/corporate/X.pdf", "filed": "2026-10-18"} for c in cands})
        assert [html.unescape(re.sub(r"<[^>]+>", "", (s.get("lead") or "") + (s.get("body_html") or ""))) for s in secs] == texts, rep["doc_id"]
    assert total >= 1000                        # 1,199 on the 268 reports of 23 Dec 2026 (219 reports)


def test_a_growth_over_several_years_or_a_figure_finlit_worked_out_otherwise_gets_no_mark():
    names = {"JKCEMENT": "JK Cement Ltd", "CERA": "Cera Sanitaryware Ltd"}
    assert _c("<p>JK Cement's sales grew 15.7% a year over five years to FY26.</p>", names, key="money") == []
    assert _c("<p>JK Cement's sales grew 15.7% over the last five years, to FY26.</p>", names, key="money") == []
    assert _c("<h3>JK Cement</h3><p>FY26 revenue was ₹13,722 Cr, and its sales grew 15.7% a year over five years.</p>", names) == []
    assert _c("<h3>Cera Sanitaryware</h3><p>In Jul–Sep 2026 its revenue rose 23.6% to ₹603.0 Cr in FinLit's data (27.4% as the company "
              "reported it).</p>", names) == []
    assert _c("<p>JK Cement's FY26 revenue was ₹13,722 Cr.</p>", names, key="money") == [("JKCEMENT", "2026-03-31", "₹13,722 Cr")]


def test_a_period_that_opens_the_next_clause_is_not_the_figures():
    names = {"DALBHARAT": "Dalmia Bharat Ltd"}
    assert _c("<h3>Dalmia Bharat</h3><p>It reported a net loss of ₹207 Cr after a ₹339 Cr exceptional charge, and in Apr–Jun 2026 it booked "
              "acquisition costs.</p>", names) == []
    assert _c("<p>Dalmia Bharat reported a net loss of ₹207 Cr, and in Apr–Jun 2026 it booked acquisition costs.</p>", names, key="money") == []
    assert _c("<p>Dalmia Bharat's revenue was ₹3,417 Cr in Apr–Jun 2026, and its margin rose.</p>", names, key="money") == [
        ("DALBHARAT", "2026-06-30", "₹3,417 Cr")]
