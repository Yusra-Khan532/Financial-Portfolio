"""Task #890 step e (A14, UPGRADE-PLAN.md L4 "one data date"; train 26): a sentence whose priced figures are all live figures says the date
they are of. The writer wrote "(prices of 20 Dec 2026)" beside figures that the nightly row now fills with 23 Dec's prices, so the page said
two dates for one set of figures (the airline report, 23 Dec 2026: "−20.1% (prices of 20 Dec 2026)" beside the 23 Dec figure).

1. "prices of <date>" in a sentence whose every priced figure is a filled live figure takes the figures' date (finlit/learn/onedate.py,
   called by figures.fill, so the page, the crawler HTML and FinLit AI's chunks say the same).
2. Never: a sentence with a written priced figure (it is of its written day), one whose live figure kept its written value (no row that
   night), a sentence with no live figure, or any text when the night's figures have no date. "₹100 Cr or more" is a fixed threshold, not a
   price, so it does not keep the written date.
3. Every deep report: only "prices of <date>" changes, and only in sentences of filled live figures.
"""
import glob
import html
import json
import re
from pathlib import Path

from finlit.learn import figures as F
from finlit.learn import onedate as D
from finlit.learn import pack

FIGS = {"as_of": "2026-12-23", "group": {"median_return_1y": -20.1, "rose_1y": 60, "fell_1y": 54, "median_pe": 31.2},
        "companies": {"INDIGO": {"market_cap": 208000.0, "pe": 41.5}}}


def lv(key, text):
    return f'<span class="lv" data-lv="{key}">{text}</span>'


def _plain(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h))


def test_a_sentence_of_live_figures_says_the_figures_date():
    h = f"<p>Of those 114, {lv('a:rose_1y:0', '58')} rose and {lv('a:fell_1y:0', '56')} fell (prices of 20 Dec 2026).</p>"
    assert "(prices of 23 Dec 2026)" in F.fill(h, FIGS, "2026-12-20")
    h = f"<p>The median one-year return across the 4 is {lv('a:median_return_1y:1s', '−20.1')}% (prices of 20 Dec 2026).</p>"
    assert _plain(F.fill(h, FIGS, "2026-12-20")).endswith("is −20.1% (prices of 23 Dec 2026).")
    h = f"<p>The median moved {lv('a:median_return_1y:1s', '−18.0')}% across the companies worth ₹100 Cr or more (prices of 20 Dec 2026).</p>"
    assert "(prices of 23 Dec 2026)" in F.fill(h, FIGS, "2026-12-20")       # a fixed threshold is not a price


def test_never_a_written_price_a_kept_figure_no_live_figure_or_no_date():
    w = "(prices of 20 Dec 2026)"
    mixed = f"<p>IndiGo is worth ₹{lv('c:INDIGO:market_cap:0g', '2,15,845')} Cr and SpiceJet ₹3,410 Cr {w}.</p>"
    assert w in F.fill(mixed, FIGS, "2026-12-20")                                  # SpiceJet's value is written, of 20 Dec
    kept = f"<p>Akasa's P/E is {lv('c:AKASA:pe:1', '22.0')}× {w}.</p>"
    assert w in F.fill(kept, FIGS, "2026-12-20")                                   # no row for it: it stays the written figure
    plain = f"<p>IndiGo is the largest, worth ₹2,15,845 Cr {w}.</p>"
    assert F.fill(plain, FIGS, "2026-12-20") == plain                              # no live figure: nothing to fill
    h = f"<p>The median P/E is {lv('a:median_pe:1', '30.0')}× {w}.</p>"
    assert w in F.fill(h, {k: v for k, v in FIGS.items() if k != "as_of"}, "2026-12-20")
    two = f"<p>IndiGo's P/E is {lv('c:INDIGO:pe:1', '40.0')}× {w}. SpiceJet was worth ₹3,410 Cr {w}.</p>"
    out = _plain(F.fill(two, FIGS, "2026-12-20"))
    assert "40.0" not in out and out.count("(prices of 23 Dec 2026)") == 1 and out.count(w) == 1   # only the live sentence moves


def test_align_is_pure_and_leaves_other_dates_alone():
    h = f'<p>FinLit\'s data of 20 Dec 2026 lists 4 companies; the median is <span class="lv" title="x">−20.1</span>% (prices of 20 Dec 2026).</p>'
    out = D.align(h, "2026-12-23")
    assert "FinLit's data of 20 Dec 2026" in out and "(prices of 23 Dec 2026)" in out
    assert D.align(h, None) == h and D.align("", "2026-12-23") == ""


def test_every_deep_report_changes_only_prices_of_dates_in_live_sentences():
    moved = 0
    for f in sorted(glob.glob(str(pack.DEEP / "*.json"))):
        rep = json.loads(Path(f).read_text())
        for s in rep["sections"]:
            for fld in ("lead", "body_html"):
                h = s.get(fld) or ""
                if 'class="lv"' not in h:
                    continue
                same = F.MARK.sub(lambda m: f'<span class="lv" title="t">{m.group(2)}</span>', h)   # every mark filled with its own text
                out = D.align(same, "2031-01-02")
                a, b = _plain(same), _plain(out)
                moved += b.count("prices of 2 Jan 2031")
                assert re.sub(r"prices of \d{1,2} [A-Z][a-z]{2} 20\d\d", "prices of D", a) == re.sub(r"prices of \d{1,2} [A-Z][a-z]{2} 20\d\d", "prices of D", b), rep["doc_id"]
    assert moved >= 300                                     # measured when written; see onedate.py


def test_a_tables_caption_or_cell_keeps_its_written_date():
    w = "(prices of 20 Dec 2026)"
    t = (f"<table><caption>The {lv('a:companies:0', '15')} companies side by side {w}</caption><tr><th>Company</th><th>P/E</th></tr>"
         f"<tr><td>IndiGo</td><td>41.0</td></tr></table>")
    figs = dict(FIGS, group=dict(FIGS["group"], companies=15))
    assert w in F.fill(t, figs, "2026-12-20")              # the caption's date is the table's cells', which are written
    cap = f"<p>The {lv('a:companies:0', '15')} companies side by side {w}</p>"
    assert "(prices of 23 Dec 2026)" in F.fill(cap, figs, "2026-12-20")   # the same words outside a table move
