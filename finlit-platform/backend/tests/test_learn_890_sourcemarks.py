"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4): a deep report's statement figures linked, when served, to the company's own results
filing for that exact period (finlit/learn/sourcemarks.py; the coordinator's approval of 22 Dec 2026).

1. Periods: Jul–Sep 2026, Q2 FY27, FY26 and FY2025-26 read to their last day; "Q2 FY27" is never also read as the year FY27.
2. Which figure: the named company's own statement figure for the period named; never a group's, another company's, the far end of a
   comparison or a range, a half-year, four quarters added up or a forecast; one mark per company and period in a section.
3. Which filing: the exchange filing whose title names that quarter's end (or the filing history's fiscal year and quarter), the earliest;
   a BSE-code feed row counts for its company; the exchange's file is the link, FinLit's kept copy only when the file is gone.
4. The mark: the figure's text unchanged, an https link that passes sources.check, the label honest; no stored filing, no mark.
5. Fail-open: an error serves the report unmarked and is counted.
6. Every deep report: every mark's sentence names its company and period, and marking changes no text.
7. The page: /api/learn/doc serves the mark from the stored filing, the admin route counts it, and nobody else reads the route.
"""
import glob
import hashlib
import html
import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit.learn import sourcemarks as M
from finlit.learn import pack
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, store  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]
LINK = "https://nsearchives.nseindia.com/corporate/HDFCBANK_18102026_results.pdf"
NAMES = {"HDFCBANK": "HDFC Bank Ltd", "ICICIBANK": "ICICI Bank Ltd", "TATACHEM": "Tata Chemicals Ltd", "DEEPAKFERT": "Deepak Fertilizers & Petrochemicals Corporation Ltd",
         "DEEPAKNTR": "Deepak Nitrite Ltd", "COFFEEDAY": "Coffee Day Enterprises Ltd"}
SEP = ("HDFCBANK", "2026-09-30")
FILING = {SEP: {"link": LINK, "filed": "2026-10-18"}}


def _sec(body, key="money", lead=""):
    return {"key": key, "lead": lead, "body_html": body}


def _marks(body, filings=None, names=NAMES):
    secs = [_sec(body)]
    cands = M.candidates(secs, names)
    n = M.apply_marks(secs, cands, names, FILING if filings is None else filings)
    return secs[0]["body_html"], n, cands


def _text(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h))


# ---------------------------------------------------------------------------------------------------- 1. periods
def test_periods_read_to_their_last_day():
    assert M.periods("revenue in Jul–Sep 2026") == {(date(2026, 9, 30), "Jul–Sep 2026")}
    assert M.periods("revenue in Jul-Sep 2026") == {(date(2026, 9, 30), "Jul–Sep 2026")}
    assert M.periods("its Q2 FY27 revenue") == {(date(2026, 9, 30), "Jul–Sep 2026")}        # never also the year FY27
    assert M.periods("its Q4 FY26 revenue") == {(date(2026, 3, 31), "Jan–Mar 2026")}
    assert M.periods("Oct–Dec 2025") == {(date(2025, 12, 31), "Oct–Dec 2025")}
    assert {p[0] for p in M.periods("its FY26 revenue")} == {date(2026, 3, 31)}
    assert {p[0] for p in M.periods("in FY2025-26")} == {date(2026, 3, 31)}
    assert M.periods("in 2026, a year of growth") == set()
    assert M.fy_quarter_end(2027, 2) == date(2026, 9, 30) and M.fy_quarter_end(2026, 4) == date(2026, 3, 31) and M.fy_quarter_end(2026, 0) is None


# ---------------------------------------------------------------------------------------------------- 2. which figure
def test_the_named_companys_own_figure_for_the_period_gets_the_mark():
    h, n, c = _marks("<p>HDFC Bank turned ₹95,132 Cr of Jul–Sep 2026 revenue into ₹20,700 Cr of net profit.</p>")
    assert n == 1 and c[0]["figure"] == "₹20,700 Cr" and c[0]["end_date"] == "2026-09-30"
    assert f'href="{LINK}"' in h and 'class="fsrc"' in h and ">₹20,700 Cr</a>" in h
    assert "HDFC Bank: check in the company&#x27;s results for Jul–Sep 2026, filed 18 Oct 2026" in h


def test_a_sentence_without_one_company_one_period_and_a_statement_figure_gets_none():
    for body in ("<p>HDFC Bank earned ₹20,700 Cr of net profit in Jul–Sep 2026 and ICICI Bank ₹13,000 Cr.</p>",      # two companies
                 "<p>In Jul–Sep 2026 HDFC Bank earned net profit of ₹20,700 Cr, against Jul–Sep 2025's ₹16,800 Cr.</p>",   # two periods, no figure beside its own

                 "<p>HDFC Bank earned net profit of ₹20,700 Cr.</p>",                                                    # no period
                 "<p>HDFC Bank is worth ₹14,00,000 Cr in Jul–Sep 2026.</p>",                                             # not a statement figure
                 "<p>Its net profit was ₹20,700 Cr in Jul–Sep 2026.</p>",                                                 # refers back
                 "<p>HDFC Bank's H1 FY27 net profit was ₹38,000 Cr, in Jul–Sep 2026 ₹20,700 Cr.</p>",                     # a half-year
                 "<p>HDFC Bank earned ₹80,000 Cr of net profit over the last four quarters, to Jul–Sep 2026.</p>",       # four quarters added
                 "<p>HDFC Bank expects revenue above ₹1,00,000 Cr in FY27.</p>"):                                          # a forecast
        h, n, _ = _marks(body, {SEP: FILING[SEP], ("HDFCBANK", "2027-03-31"): FILING[SEP]})
        assert n == 0 and "fsrc" not in h, body


def test_never_a_groups_figure_or_the_far_end_of_a_comparison_or_a_range():
    for body in ("<p>HDFC Bank and the 12 other banks earned net profit of ₹70,000 Cr in Jul–Sep 2026.</p>",
                 "<p>HDFC Bank is 30% of the group, and the banks' combined profit was ₹70,000 Cr in Jul–Sep 2026.</p>",
                 "<p>HDFC Bank's net profit was below its peak, against ₹16,800 Cr in Jul–Sep 2026.</p>",
                 "<p>HDFC Bank's margin stayed between 3.1% and 3.4% in Jul–Sep 2026.</p>",
                 "<p>HDFC Bank's revenue fell about 12% in Jul–Sep 2026.</p>"):                     # an approximation is not the filed figure
        h, n, _ = _marks(body)
        assert n == 0, body
    # "from X to Y": Y is the period's; the "from" end and a figure whose period belongs to another figure are not
    h, n, c = _marks("<p>HDFC Bank moved from a loss of ₹200 Cr a year earlier to a profit of ₹20,700 Cr in Jul–Sep 2026.</p>")
    assert n == 1 and c[0]["figure"] == "₹20,700 Cr"
    h, n, _ = _marks("<p>HDFC Bank's net profit went from ₹16,800 Cr in Jul–Sep 2025 to ₹20,700 Cr.</p>",
                     {("HDFCBANK", "2025-09-30"): FILING[SEP]})
    assert n == 0


def test_another_entity_with_the_same_first_words_or_a_possessive_between_is_not_the_company():
    h, n, _ = _marks("<p>Coffee Day Global reported revenue of ₹1,034 Cr in FY25.</p>", {("COFFEEDAY", "2025-03-31"): FILING[SEP]})
    assert n == 0                                       # Coffee Day Global is not Coffee Day Enterprises
    h, n, _ = _marks("<p>Suppliers such as HDFC Bank reported higher sales, while Airtel's capital spending fell 16% in Jul–Sep 2026.</p>")
    assert n == 0
    h, n, _ = _marks("<p>Deepak earned revenue of ₹3,334 Cr in Jul–Sep 2026.</p>",
                     {("DEEPAKFERT", "2026-09-30"): FILING[SEP], ("DEEPAKNTR", "2026-09-30"): FILING[SEP]})
    assert n == 0                                       # a key two companies share names both


def test_one_mark_per_company_and_period_in_a_section_and_none_in_the_glossary_or_a_table():
    body = ("<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p><p>HDFC Bank's revenue was ₹95,132 Cr in Jul–Sep 2026.</p>"
            "<table><tr><th>Jul–Sep 2026 revenue</th></tr><tr><td>HDFC Bank revenue ₹95,132 Cr in Jul–Sep 2026</td></tr></table>")
    h, n, _ = _marks(body)
    assert n == 1 and h.count("fsrc") == 1 and "<td>HDFC Bank revenue ₹95,132 Cr" in h
    secs = [_sec("<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>", key="gloss")]
    assert M.candidates(secs, NAMES) == []


def test_a_figure_inside_a_link_or_a_live_mark_is_left_alone():
    h, n, _ = _marks('<p>HDFC Bank earned net profit of <a class="fsrc" href="https://x.nseindia.com/a.pdf" title="t">₹20,700 Cr</a> in Jul–Sep 2026.</p>')
    assert n == 0 and h.count("fsrc") == 1
    h, n, _ = _marks('<p>HDFC Bank earned net profit of <span class="lv" data-lv="c:HDFCBANK:x:0">₹20,700 Cr</span> in Jul–Sep 2026.</p>')
    assert n == 0 and "fsrc" not in h


def test_a3_autos_computed_figures_never_get_a_filing_mark_plain_or_already_marked():
    """A3-auto (via the coordinator, 22 Dec 2026): its writer's q.* sums, g.median_* medians and worked-out annual values are computed, not
    filed, so no statement-filing mark; and a figure it already marked with sources.mark is never marked again."""
    from finlit.learn import sources
    fy = {SEP: FILING[SEP], ("HDFCBANK", "2026-03-31"): FILING[SEP]}
    plain = [
        # (1) q.*: the quarter's sums across companies
        "<p>The companies the quarter's sums add up earned revenue of ₹3,97,165 Cr in Jul–Sep 2026, HDFC Bank among them.</p>",
        "<p>HDFC Bank and its peers' revenue sums to ₹3,97,165 Cr in Jul–Sep 2026.</p>",
        # (2) g.median_*: medians of the ₹100 Cr+ companies, P/E on TTM profit included
        "<p>Against HDFC Bank, the median net profit margin was 12.4% in Jul–Sep 2026 for the companies worth ₹100 Cr or more.</p>",
        "<p>HDFC Bank trades near the median P/E on TTM profit of 24.1 for Jul–Sep 2026.</p>",
        # (3) worked_out from the annual statements, a changed period labelled
        "<p>HDFC Bank's cash conversion was 84% of operating profit in FY26 (period to Dec 2025, not a full year).</p>",
        "<p>HDFC Bank's capital spending was 8.1% of revenue in FY26.</p>",
        "<p>HDFC Bank's receivable days were 42 and its revenue grew in FY26.</p>",
        "<p>HDFC Bank had net debt of ₹1,200 Cr against revenue of ₹95,132 Cr in FY26 (period to Dec 2025, not a full year).</p>",
    ]
    for body in plain:
        h, n, _ = _marks(body, fy)
        assert n == 0 and "fsrc" not in h, body
    src = {"doc": "FinLit data, the industry's sums for Jul–Sep 2026", "date": "2026-12-18", "kind": "finlit"}
    for fig in ("₹20,700 Cr", "18.2%"):
        marked = sources.mark(fig, dict(src, url="https://nsearchives.nseindia.com/a.pdf"))
        body = f"<p>HDFC Bank earned net profit of {marked} in Jul–Sep 2026.</p>"
        h, n, _ = _marks(body, fy)
        assert n == 0 and h == body, body              # a writer's own mark comes first and is never marked again
        spanned = sources.mark(fig, src)               # a mark without a link (a span) counts the same
        body = f"<p>HDFC Bank earned net profit of {spanned} in Jul–Sep 2026.</p>"
        h, n, _ = _marks(body, fy)
        assert n == 0 and h == body, body


# ---------------------------------------------------------------------------------------------------- 2b. tables
T_CAP = ('<table class="kd-t"><caption>Jul–Sep 2026, company by company (₹ Cr; FinLit data unless marked)</caption><thead><tr><th>Company</th>'
         '<th class="kd-r">Revenue</th><th class="kd-r">Revenue YoY</th><th class="kd-r">P/E</th><th class="kd-r">Op. margin a year earlier</th></tr></thead><tbody>'
         '<tr><td><a class="kd-lk2" href="/stocks/HDFCBANK">HDFC Bank</a></td><td class="kd-r">95,132</td><td class="kd-r"><span class="kd-up">+9.4%</span></td>'
         '<td class="kd-r">16.8</td><td class="kd-r">3.2%</td></tr>'
         '<tr><td><a class="kd-lk2" href="/stocks/ICICIBANK">ICICI Bank</a></td><td class="kd-r">–</td><td class="kd-r">+16.2%</td><td class="kd-r">20.2</td><td class="kd-r">x</td></tr>'
         '<tr><td><a class="kd-lk2" href="/stocks/TATACHEM">Tata Chemicals</a></td><td class="kd-r">4,177*</td><td class="kd-r">7.7%†</td><td></td><td></td></tr>'
         '<tr><td>Others (12)</td><td class="kd-r">10,000</td><td></td><td></td><td></td></tr></tbody></table>')
T_COLS = ('<table><caption>Net profit, five quarters (₹ Cr)</caption><tr><th>Company</th><th>Apr–Jun 2026</th><th>Jul–Sep 2026</th><th>H1 FY27</th></tr>'
          '<tr><td><a href="/stocks/HDFCBANK">HDFC Bank</a></td><td>18,155</td><td>20,700</td><td>38,855</td></tr></table>')


def test_a_company_table_marks_the_first_statement_figure_of_each_row_and_period():
    cands = M.table_candidates(T_CAP)
    got = {(c["symbol"], c["end_date"]): M._text_of(c["figure"]) for c in cands}
    assert got == {("HDFCBANK", "2026-09-30"): "95,132", ("ICICIBANK", "2026-09-30"): "+16.2%"}
    # never: a P/E or "a year earlier" column, a blank, a footnoted cell (another source), a row with no company link
    filings = {("HDFCBANK", "2026-09-30"): FILING[SEP], ("ICICIBANK", "2026-09-30"): FILING[SEP], ("TATACHEM", "2026-09-30"): FILING[SEP]}
    secs = [_sec("<p>Results.</p>" + T_CAP)]
    n = M.apply_marks(secs, M.candidates(secs, NAMES), NAMES, filings)
    h = secs[0]["body_html"]
    assert n == 2 and _text(h) == _text("<p>Results.</p>" + T_CAP)
    assert '>95,132</a>' in h and '><span class="kd-up">+9.4%</span></td>' in h        # the first statement cell only, its text unchanged
    assert "4,177*" in h and ">4,177*</a>" not in h and ">10,000</a>" not in h and ">16.8</a>" not in h


def test_a_table_with_periods_as_columns_marks_each_period_from_its_own_column_never_a_half_year():
    cands = M.table_candidates(T_COLS)
    assert {(c["symbol"], c["end_date"]) for c in cands} == {("HDFCBANK", "2026-06-30"), ("HDFCBANK", "2026-09-30")}
    assert {c["end_date"]: M._text_of(c["figure"]) for c in cands} == {"2026-06-30": "18,155", "2026-09-30": "20,700"}
    other = T_COLS.replace("Net profit, five quarters", "P/E, five quarters")
    assert M.table_candidates(other) == []                         # a column of another measure: no mark
    assert M.table_candidates(T_COLS.replace("<caption>Net profit", "<caption>Net profit over four quarters added up")) == []


# ---------------------------------------------------------------------------------------------------- 3. which filing
def _feed(id_, sym, title, day, link=LINK, category="Outcome of Board Meeting", source="Exchange filing"):
    return {"id": id_, "symbol": sym, "title": title, "link": link, "item_date": day, "category": category, "source": source}


def test_the_filing_for_that_exact_quarter_the_earliest_and_a_bse_code_row_counts():
    sep = "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026."
    jun = "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended June 30, 2026."
    feed = [_feed(3, "HDFCBANK", sep, date(2026, 10, 25), link="https://nsearchives.nseindia.com/later.pdf"),
            _feed(2, "HDFCBANK", sep, date(2026, 10, 18)),
            _feed(1, "HDFCBANK", jun, date(2026, 7, 19), link="https://nsearchives.nseindia.com/jun.pdf"),
            _feed(4, "500180", sep.replace("HDFC Bank", "ICICI Bank"), date(2026, 10, 20), link="https://www.bseindia.com/x.pdf"),
            _feed(5, "TATACHEM", "Tata Chemicals: board meeting intimation for results", date(2026, 10, 1), category="Board Meeting Intimation")]
    got = M.pick_filings({SEP, ("HDFCBANK", "2026-06-30"), ("ICICIBANK", "2026-09-30"), ("TATACHEM", "2026-09-30")}, feed, [], {"500180": "ICICIBANK"})
    assert got[SEP] == {"link": LINK, "filed": "2026-10-18"}
    assert got[("HDFCBANK", "2026-06-30")]["link"].endswith("jun.pdf")
    assert got[("ICICIBANK", "2026-09-30")]["link"] == "https://www.bseindia.com/x.pdf"
    assert ("TATACHEM", "2026-09-30") not in got                  # a meeting notice is not the results
    assert M.pick_filings({("HDFCBANK", "2026-12-31")}, feed, [], {}) == {}        # no filing for that quarter: no mark
    # the feed keeps the exchange's subject cut short: a results filing without its period is the quarter that ended last before it, within
    # 75 days (results.assign's rule); one filed later than that is no quarter's
    cut = "Outcome of Board Meeting: Lodha Developers Limited has submitted to the Exchange, the financial results (consolidated and standalone) for th"
    got = M.pick_filings({("LODHA", "2026-09-30")}, [_feed(6, "LODHA", cut, date(2026, 10, 30))], [], {})
    assert got[("LODHA", "2026-09-30")]["filed"] == "2026-10-30"
    assert M.pick_filings({("LODHA", "2026-09-30")}, [_feed(7, "LODHA", cut, date(2026, 12, 20))], [], {}) == {}
    # the outcome of the board meeting kept as news counts on the day the results calendar names for the results, and on no other day
    held = _feed(8, "AETHER", "Outcome of the Board Meeting held on October 30, 2026", date(2026, 10, 30))
    cal = {"id": 9, "symbol": "AETHER", "title": "Aether Industries Ltd: board meeting for results", "link": None, "item_date": date(2026, 10, 30),
           "category": "Results date", "source": "FinEdge results calendar"}
    assert M.pick_filings({("AETHER", "2026-09-30")}, [held, cal], [], {})[("AETHER", "2026-09-30")]["filed"] == "2026-10-30"
    assert M.pick_filings({("AETHER", "2026-09-30")}, [held], [], {}) == {}
    assert M.pick_filings({("AETHER", "2026-09-30")}, [held, dict(cal, item_date=date(2026, 10, 20))], [], {}) == {}


def test_the_filing_history_counts_and_a_gone_file_links_finlits_copy_only_when_kept():
    gone = "https://nsearchives.nseindia.com/gone.pdf"
    hist = [{"link": LINK, "symbol": "HDFCBANK", "filed": date(2026, 4, 19), "fy": 2026, "quarter": 4, "state": "kept", "reason": None, "kept": True},
            {"link": gone, "symbol": "ICICIBANK", "filed": date(2026, 4, 20), "fy": 2026, "quarter": 4, "state": "failed", "reason": "HTTP 404", "kept": True},
            {"link": "https://nsearchives.nseindia.com/g2.pdf", "symbol": "TATACHEM", "filed": date(2026, 4, 21), "fy": 2026, "quarter": 4,
             "state": "failed", "reason": "HTTP 404", "kept": False},
            {"link": "https://nsearchives.nseindia.com/ar.pdf", "symbol": "HDFCBANK", "filed": date(2026, 6, 1), "fy": 2026, "quarter": 0,
             "state": "kept", "reason": None, "kept": True}]
    pairs = {("HDFCBANK", "2026-03-31"), ("ICICIBANK", "2026-03-31"), ("TATACHEM", "2026-03-31")}
    got = M.pick_filings(pairs, [], hist, {})
    assert got[("HDFCBANK", "2026-03-31")] == {"link": LINK, "filed": "2026-04-19"}
    assert got[("ICICIBANK", "2026-03-31")]["kept"] == "/filing/" + hashlib.md5(gone.encode()).hexdigest()[:16] + "/1"
    assert ("TATACHEM", "2026-03-31") not in got                  # gone and not kept: no mark, never a search page
    secs = [_sec("<p>ICICI Bank earned net profit of ₹12,000 Cr in FY26.</p>")]
    assert M.apply_marks(secs, M.candidates(secs, NAMES), NAMES, got) == 1
    assert 'href="/filing/' in secs[0]["body_html"]


# ---------------------------------------------------------------------------------------------------- 4. the mark
def test_the_figure_text_is_unchanged_and_a_link_that_fails_the_check_writes_no_mark():
    body = "<p>Deepak Fertilizers &amp; Petrochemicals earned revenue of ₹3,334 Cr in Jul–Sep 2026, 10.9% more than a year earlier.</p>"
    h, n, _ = _marks(body, {("DEEPAKFERT", "2026-09-30"): FILING[SEP]})
    assert n == 1 and _text(h) == _text(body) and "Deepak Fertilizers &amp; Petrochemicals Corporation: check in" in h
    for bad in ("http://nsearchives.nseindia.com/a.pdf", "https://www.screener.in/x.pdf", None):
        h, n, _ = _marks(body, {("DEEPAKFERT", "2026-09-30"): {"link": bad, "filed": "2026-11-07"}})
        assert n == 0 and h == body
    secs = [_sec(body)]
    cands = M.candidates(secs, NAMES)
    secs[0]["body_html"] = body.replace("₹3,334 Cr", "₹3,335 Cr")     # the text moved since: no mark at the old place
    assert M.apply_marks(secs, cands, NAMES, {("DEEPAKFERT", "2026-09-30"): FILING[SEP]}) == 0


# ---------------------------------------------------------------------------------------------------- 5. fail-open
class _Broken:
    async def fetchval(self, *a, **k):
        return True

    async def fetch(self, *a, **k):
        raise RuntimeError("the database went away")


class _Conn:
    def __init__(self, feed, on=True):
        self.feed, self.on = feed, on

    async def fetchval(self, sql, *args):
        assert "feature_flags" in sql and args == ("learn_source_marks",)
        return self.on

    async def fetch(self, sql, *args):
        if "FROM companies" in sql:
            return [{"symbol": s, "name": n, "bse_code": None} for s, n in NAMES.items() if s in args[0]]
        if "FROM feed_items" in sql:
            return self.feed
        return []


async def test_an_error_serves_the_report_unmarked_and_is_counted():
    body = "<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>"
    doc = {"doc_id": "x", "sections": [_sec(body)]}
    M._NAMES.clear()
    M.reset()
    before = M.STATS["failed"]
    assert await M.add(_Broken(), doc, {"companies": {"HDFCBANK": {}}}) == 0
    assert doc["sections"][0]["body_html"] == body and M.STATS["failed"] == before + 1 and "database went away" in M.STATS["lastError"]
    title = "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026."
    ok = _Conn([_feed(2, "HDFCBANK", title, date(2026, 10, 18))])
    assert await M.add(ok, doc, {"companies": {"HDFCBANK": {}}}) == 1 and f'href="{LINK}"' in doc["sections"][0]["body_html"]
    doc2 = {"doc_id": "x", "sections": [_sec(body)]}
    assert await M.add(ok, doc2, None) == 0 and doc2["sections"][0]["body_html"] == body      # no night's figures: no group, no marks


async def test_the_off_switch_serves_every_report_as_written_and_is_read_again_after_a_change():
    body = "<p>HDFC Bank earned net profit of ₹20,700 Cr in Jul–Sep 2026.</p>"
    title = "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026."
    feed = [_feed(2, "HDFCBANK", title, date(2026, 10, 18))]
    M.reset()
    off = M.STATS["switchedOff"]
    doc = {"doc_id": "x", "sections": [_sec(body)]}
    assert await M.add(_Conn(feed, on=False), doc, {"companies": {"HDFCBANK": {}}}) == 0
    assert doc["sections"][0]["body_html"] == body and M.STATS["switchedOff"] == off + 1
    assert await M.add(_Conn(feed, on=True), doc, {"companies": {"HDFCBANK": {}}}) == 0      # the switch is cached for FLAG_TTL seconds
    M.reset()                                                                                  # an administrator changed it
    assert await M.add(_Conn(feed, on=True), doc, {"companies": {"HDFCBANK": {}}}) == 1
    M.reset()
    assert await M.add(_Conn(feed, on=None), {"doc_id": "x", "sections": [_sec(body)]}, {"companies": {"HDFCBANK": {}}}) == 0   # no row: off
    M.reset()


# ---------------------------------------------------------------------------------------------------- 6. every deep report
def _report_names(rep):
    facts = json.loads((ROOT / rep["facts"].split("finlit-platform/")[-1]).read_text())
    return {c["symbol"]: c["name"] for c in facts.get("companies") or [] if c.get("name")}


def test_every_deep_reports_marks_name_their_company_and_period_and_change_no_text():
    files = sorted(glob.glob(str(pack.DEEP / "*.json")))
    assert len(files) >= 200
    total = 0
    for f in files:
        rep = json.loads(Path(f).read_text())
        names = _report_names(rep)
        secs = [dict(s) for s in rep["sections"]]
        cands = M.candidates(secs, names)
        allp = " ".join((s.get("lead") or "") + " " + (s.get("body_html") or "") for s in secs)
        lw = set(re.findall(r"\b[a-z][a-z]{3,}\b", html.unescape(re.sub(r"<[^>]+>", " ", allp))))
        keys, words = M.company_keys(names, lw), M.name_words(names)
        for c in cands:
            if c["sentence"].startswith("table: "):        # a table cell: its period from its column or the caption, its company the row's link
                cap, head, row = c["sentence"][7:].split(" | ", 2)
                own = {p[0].isoformat() for p in M.periods(head)}
                assert own == {c["end_date"]} or (not own and {p[0].isoformat() for p in M.periods(cap)} == {c["end_date"]}), c
                h = secs[c["section"]][c["field"]]
                row_html = h[h.rfind("<tr", 0, c["start"]):c["start"]]
                assert f'href="/stocks/{c["symbol"]}"' in html.unescape(row_html), c
                assert M._CELL_FIG.match(M._text_of(c["figure"])), c
                continue
            if c.get("via", "").startswith("own period"):  # several periods: its own is beside it (test_learn_890_own_period_marks)
                assert c["end_date"] in {p[0].isoformat() for p in M.periods(c["sentence"])}, c
            else:
                assert {p[0].isoformat() for p in M.periods(c["sentence"])} == {c["end_date"]}, c
            if c.get("via") in ("heading", "own period, heading"):                  # a snapshot's own sentence: its heading names the company (test_learn_890_snapshot_marks)
                assert not M.named(c["sentence"], keys, words), c
            else:
                assert set(M.named(c["sentence"], keys, words)) == {c["symbol"]}, c
            assert html.unescape(c["figure"]) in c["sentence"], c
        texts = [_text((s.get("lead") or "") + (s.get("body_html") or "")) for s in secs]
        filings = {(c["symbol"], c["end_date"]): {"link": LINK, "filed": "2026-10-18"} for c in cands}
        n = M.apply_marks(secs, cands, names, filings)
        assert n == len(cands), rep["doc_id"]
        assert [_text((s.get("lead") or "") + (s.get("body_html") or "")) for s in secs] == texts, rep["doc_id"]
        total += n
    assert total >= 900                                  # sentences and tables: about 15,000 candidates on 22 Dec 2026


# ---------------------------------------------------------------------------------------------------- 7. the page
pg = pytest.mark.integration


@pg
async def test_the_page_serves_the_mark_from_the_stored_filing_and_the_admin_route_counts_it(app, anon):  # noqa: F811
    import time
    from finlit.auth import crypto
    from finlit.learn import tree
    from test_auth import make_admin, new_client
    from test_learn_640 import _seed
    from test_learn_764_figures import BANKS, _scores
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_figures")
        await _scores(conn, [("HDFCBANK", "HDFC Bank Ltd", 1400000, 17.06, 12.3)])
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('HDFCBANK', 'HDFC Bank Ltd') ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name")
        await conn.execute("DELETE FROM feed_items WHERE dedupe = 'sm890'")
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) VALUES "
                           "('result', 'HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.', "
                           "'HDFCBANK', 'HDFC Bank Ltd', 'Exchange filing', $1, '2026-10-18', 'Outcome of Board Meeting', true, 'sm890')", LINK)
    await _seed(st)
    async with st.pool.acquire() as conn:
        figs = await conn.fetchval("SELECT count(*) FROM doc_figures WHERE doc_id = $1", BANKS)
        if not figs:
            await conn.execute("INSERT INTO doc_figures (doc_id, industry, as_of, figures, made_at) VALUES ($1, 'Banks', '2026-12-18', $2::jsonb, now())",
                               BANKS, json.dumps({"as_of": "2026-12-18", "group": {}, "companies": {"HDFCBANK": {"pe": 17.06}}}))
    M._CANDS.clear()
    M._NAMES.clear()
    slug = tree.by_id()[BANKS]["slug"]
    async with new_client(app) as out:
        r = await out.get("/api/learn/doc", params={"path": slug, "view": "full"})
    assert r.status_code == 200
    body = json.dumps(r.json(), ensure_ascii=False)
    assert f'href=\\"{LINK}\\"' in body and "HDFC Bank: check in the company&#x27;s results for Jul–Sep 2026, filed 18 Oct 2026" in body
    assert (await anon.get("/api/admin/learn/source-marks")).status_code in (401, 403)
    a = await make_admin(app, "sourcemarks890@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    s = await a.get("/api/admin/learn/source-marks")
    assert s.status_code == 200 and "no-store" in s.headers["cache-control"]
    assert s.json()["marks"] >= 1 and s.json()["withMarks"] >= 1
    # the off switch: on by default (migration 335), listed in Console > Feature switches, and off at once for the next view, with no deploy
    feats = {f["name"]: f["enabled"] for f in (await a.get("/api/admin/features")).json()["features"]}
    assert feats.get("learn_source_marks") is True
    assert (await a.put("/api/admin/features/learn_source_marks", json={"enabled": False})).status_code == 200
    async with new_client(app) as out:
        r = await out.get("/api/learn/doc", params={"path": slug, "view": "full"})
    assert r.status_code == 200 and LINK not in json.dumps(r.json(), ensure_ascii=False)
    assert (await a.put("/api/admin/features/learn_source_marks", json={"enabled": True})).status_code == 200
    async with new_client(app) as out:
        r = await out.get("/api/learn/doc", params={"path": slug, "view": "full"})
    assert LINK in json.dumps(r.json(), ensure_ascii=False)
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE dedupe = 'sm890'")
        await conn.execute("DELETE FROM snapshots WHERE etag = 'e766'")
