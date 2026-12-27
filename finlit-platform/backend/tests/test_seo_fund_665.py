"""Task #665 (search stage S5, part 6): a fund page's crawler text says what FinLit stores about the scheme, not two lines and the site's shared links.

The 12 Dec 2026 audit found fund pages with 44 to 79 words of their own (the bar is 120): the page said the name, the category, the NAV and up to three
returns. Now it also says AMFI's scheme type, the ISIN, the NAV move from the NAV before it, when the stored history starts, 1 and 6 month returns,
volatility, the largest falls, fund size with its source and date, the expense ratio with its date, why returns are missing (the visitor page's words),
the Growth option of a payout option, the fund's other plans and options as links, and the glossary entries of the words used. A return the nightly
fund check held back is left out with the reason. Never a SIP or XIRR figure (task #530), never a score or a verdict. All data here is made up."""
import asyncio
import html
import re
from collections import Counter
from datetime import date

from finlit import seo, web
from test_seo import BASE

D = date
ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|top pick|undervalued|overvalued|multibagger|cheap|expensive|should|recommend\w*)\b", re.I)
OK = re.compile(r"not a recommendation[^.]*\.|not investment advice", re.I)
FULL = {"name": "Example Flexi Cap Fund", "amc": "Example Mutual Fund", "category": "Equity Scheme - Flexi Cap Fund", "scheme_type": "Open Ended", "plan": "Direct",
        "option_class": "Growth", "option_label": "Growth Option", "nav": 118.4321, "nav_date": D(2026, 12, 11), "prev_nav": 117.9012, "prev_date": D(2026, 12, 10),
        "active": True, "has_hist": True, "r1m": -1.234, "r6m": 4.5, "r1y": 9.16, "r3y": 11.56, "r5y": 7.76, "vol1y": 13.2, "vol3y": 14.05, "mdd": -32.41,
        "metrics_date": D(2026, 12, 11), "sip3y": 19.76, "sip5y": 21.77, "mdd3y_m": -15.48, "aum_lakh": 3214376.0, "aum_asof": D(2026, 9, 30), "aum_kind": "q",
        "ter": 0.61, "ter_date": D(2026, 11, 5), "ret_hold": None, "isin": "INF000X01AB1", "family": 77, "hist_from": D(2013, 1, 2), "etf": None,
        "kin": [{"code": 900002, "plan": "Regular", "option_class": "Growth", "option_label": "Growth Option", "nav": 101.25, "nav_date": D(2026, 12, 11)},
                {"code": 900003, "plan": "Direct", "option_class": "IDCW", "option_label": "IDCW Option", "nav": 31.4, "nav_date": D(2026, 12, 11)}], "growth": None}
# a scheme a few months old (like a new index fund): one month's return, a fall since launch, size and cost
NEW = {**FULL, "name": "Example Auto Index Fund", "category": "Index Funds - Equity Funds", "r6m": None, "r1y": None, "r3y": None, "r5y": None, "vol1y": None,
       "vol3y": None, "mdd": -17.37, "mdd3y_m": None, "sip3y": None, "sip5y": None, "hist_from": D(2026, 7, 7), "aum_lakh": 15054.0, "r1m": 0.62, "kin": FULL["kin"][:1]}
IDCW = {**FULL, "name": "Example Banking and PSU Debt Fund", "category": "Income/Debt Oriented Schemes - Banking and PSU Debt Fund", "option_class": "IDCW",
        "option_label": "IDCW-Reinvestment", "r1m": None, "r6m": None, "r1y": None, "r3y": None, "r5y": None, "vol1y": None, "vol3y": None, "mdd": None,
        "mdd3y_m": None, "kin": [], "growth": {"code": 900010, "name": "Example Banking and PSU Debt Fund", "r1y": 3.92, "r3y": 6.72, "r5y": 6.16,
                                               "retDate": "2026-12-11", "label": "Growth option's returns (before payouts)"}}
# a fixed maturity plan with no stored history, size or cost yet
BARE = {"name": "Example Fixed Maturity Plan Series 9 (93 Days)", "amc": "Example Mutual Fund", "category": "Income/Debt Oriented Schemes - Fixed Term Plan",
        "scheme_type": "Close Ended", "plan": "Direct", "option_class": "Growth", "option_label": "Growth", "nav": 10.0044, "nav_date": D(2026, 12, 11),
        "prev_nav": 10.002, "prev_date": D(2026, 12, 10), "active": True, "has_hist": False, "isin": "INF000X01CD9", "family": 78, "etf": None,
        "kin": [{"code": 900021, "plan": "Regular", "option_class": "Growth", "option_label": "Growth", "nav": 10.0031, "nav_date": D(2026, 12, 11)}], "growth": None}


def _own(code: int, row: dict) -> str:
    body = seo.render_fund(BASE, code, row).body
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body.split('<nav aria-label="Main pages">')[0]))).strip()


def test_the_page_says_every_stored_figure_with_its_date():
    t = _own(900001, FULL)
    for want in ("Example Flexi Cap Fund is a Flexi Cap Fund scheme from Example Mutual Fund (Direct Growth plan).",
                 "AMFI lists it as an open-ended scheme in the category Equity Scheme - Flexi Cap Fund, ISIN INF000X01AB1, scheme code 900001.",
                 "Latest NAV Rs 118.4321 on 11 Dec 2026.", "That is up 0.45% from Rs 117.9012 on 10 Dec 2026, the NAV before it.",
                 "The daily NAV history FinLit stores for this scheme starts on 2 Jan 2013.",
                 "Past returns on the stored NAV history to 11 Dec 2026: 1 month −1.23%; 6 months 4.50%; 1 year 9.16%; 3 years a year 11.56%; 5 years a year 7.76%.",
                 "Volatility, the yearly spread of daily NAV changes: 13.20% over 1 year and 14.05% over 3 years.",
                 "Largest fall from a NAV high to a later low since 2 Jan 2013: −32.41%.", "Largest fall between month-end NAVs over the last 3 years: −15.48%.",
                 "Fund size Rs 32,144 crore, the average for the quarter to 30 Sep 2026, all plans together (AMFI).",
                 "Expense ratio 0.61% a year as of 5 Nov 2026, from AMFI's TER data.", seo.MF_NOTE):
        assert want in t, want
    assert "-" not in re.sub(r"[A-Za-z]-[A-Za-z]| - |INF\w+", "", t.split("Terms on this page")[0]).replace("month-end", ""), "a negative figure carries the minus sign"
    assert "19.76" not in t and "21.77" not in t and not re.search(r"\bSIP\b|XIRR", t)          # task #530: no SIP or XIRR figure on the page
    assert not ADVICE.search(OK.sub(" ", t)), ADVICE.search(OK.sub(" ", t))


def test_other_plans_and_glossary_terms_are_links():
    body = seo.render_fund(BASE, 900001, FULL).body
    assert '<a href="/funds/900002">Regular Growth</a> (NAV Rs 101.2500 on 11 Dec 2026)' in body
    assert '<a href="/funds/900003">Direct IDCW</a>' in body
    for slug in ("net-asset-value-nav", "expense-ratio", "isin", "direct-plan", "growth-option", "volatility", "drawdown", "assets-under-management-aum", "amfi"):
        assert f'href="/glossary/{slug}"' in body, slug
    shared = body.split('<nav aria-label="Main pages">')[1]
    assert 'href="/glossary/net-asset-value-nav"' not in shared        # the shared blocks do not repeat a link the page already gives


def test_a_month_end_size_names_the_fund_house_file():
    t = _own(900001, {**FULL, "aum_kind": "m", "aum_asof": D(2026, 10, 31), "aum_lakh": 4530.0})
    assert "Fund size Rs 45.30 crore, net assets at the end of Oct 2026, all plans together (fund house's portfolio file)." in t


def test_a_young_scheme_says_why_it_has_no_yearly_returns():
    t = _own(900004, NEW)
    assert "Example Auto Index Fund is an Equity Funds scheme" in t
    assert "1 month 0.62%." in t and "Not enough NAV history yet. The first NAV on file is dated 7 Jul 2026." in t
    assert "Largest fall from a NAV high to a later low since 7 Jul 2026: −17.37%." in t and "Volatility" not in t
    assert 'href="/glossary/index-fund"' in seo.render_fund(BASE, 900004, NEW).body


def test_a_payout_option_points_to_its_growth_option():
    body = seo.render_fund(BASE, 900005, IDCW).body
    t = _own(900005, IDCW)
    assert "Returns are not worked out for IDCW (payout) options: each payout lowers the NAV. See the Growth option of the same fund." in t
    assert ('The <a href="/funds/900010">Growth option of the same fund and plan</a> (scheme code 900010) returned, before payouts: '
            "1 year 3.92%; 3 years a year 6.72%; 5 years a year 6.16%.") in body
    assert "Past returns on the stored NAV history" not in t and 'href="/glossary/idcw-income-distribution-cum-capital-withdrawal"' in body


def test_a_bare_scheme_says_what_is_missing():
    t = _own(900020, BARE)
    assert "AMFI lists it as a close-ended scheme in the category Income/Debt Oriented Schemes - Fixed Term Plan" in t
    for want in ("NAV history for this scheme is not loaded yet.", "Fund size is not in the AMFI or fund-house files loaded.", "Expense ratio not in AMFI's latest TER file."):
        assert want in t, want


def test_a_held_back_return_is_left_out_with_the_reason():
    held = {**FULL, "ret_hold": {"date": "2026-12-11", "keys": ["r3y"]}}
    t = _own(900001, held)
    assert "3 years a year 11.56%" not in t and "1 year 9.16%" in t
    assert "The 3 years a year return is not shown: worked out again from the stored NAVs, it did not match, so the nightly fund check is looking at it." in t
    assert "3 years a year 11.56%" in _own(900001, {**held, "ret_hold": {"date": "2026-12-10", "keys": ["r3y"]}})   # an older check no longer applies


def test_each_kind_of_fund_page_has_at_least_120_words_of_its_own():
    """The audit's rule: a sentence on more than a third of the pages (at least 2) is shared. Six made-up schemes of four shapes, figures varied."""
    rows = {900001: FULL, 900004: NEW, 900005: IDCW, 900006: {**FULL, "name": "Example Large Cap Fund", "nav": 54.2101, "r1y": 6.1, "mdd": -28.2, "ter": 0.92},
            900007: {**NEW, "name": "Example Nifty Bank Index Fund", "mdd": -9.11, "aum_lakh": 2210.5}, 900020: BARE}
    sentences = {c: set(x for x in re.split(r"(?<=[.!?:])\s+", _own(c, r)) if x) for c, r in rows.items()}
    common = Counter(x for s in sentences.values() for x in s)
    for c in rows:
        own = sum(len(x.split()) for x in sentences[c] if common[x] <= max(2, len(rows) // 3))
        assert own >= 120, (c, own)


class _Conn:
    def __init__(self, row):
        self.row, self.asked = row, []

    async def fetchrow(self, q, *a):
        self.asked.append(q)
        return self.row

    async def fetch(self, q, *a):
        self.asked.append(q)
        if "family = $1" in q:
            return [{"code": 900002, "plan": "Regular", "option_class": "Growth", "option_label": "Growth Option", "nav": 101.25, "nav_date": D(2026, 12, 11)}]
        return [{"of_code": 900005, "code": 900010, "name": "x", "r1y": 3.92, "r3y": None, "r5y": None, "metrics_date": D(2026, 12, 11)}]


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False
        return Ctx()


def test_the_page_reads_the_list_columns_the_history_start_and_the_fund_family():
    conn = _Conn({"code": 900005, "option_class": "IDCW", "family": 77, "etf": None})
    row = asyncio.run(web.fund_row(_Pool(conn), 900005))
    first = conn.asked[0]
    assert "isin" in first and "mf_history" in first and "hist_from" in first and "aum_lakh" in first and "ret_hold" in first and "etf_funds" in first
    assert "active" in conn.asked[1] and "etf_funds" in conn.asked[1]          # only live, non-ETF siblings are linked
    assert row["kin"][0]["code"] == 900002 and row["growth"]["code"] == 900010
    etf = _Conn({"code": 140084, "option_class": "Growth", "family": 9, "etf": "NIFTYBEES"})
    assert asyncio.run(web.fund_row(_Pool(etf), 140084))["etf"] == "NIFTYBEES" and len(etf.asked) == 1   # an ETF's page moves; nothing more is read
    none = _Conn(None)
    assert asyncio.run(web.fund_row(_Pool(none), 1)) is None
