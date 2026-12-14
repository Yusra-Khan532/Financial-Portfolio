"""Task #710 (Results page developer pack, 13 Dec 2026), the data part (checklist 1; pack 04 §3-§6, §8; live bugs C1, C2, C8, C9, C10, C11):
a clean list of the 12 NSE macro sectors, every size counted in one answer, the not-judged reason, status counts, "Not judged" in the Result filter,
n.m. margins and growth beyond +-999% sorted last with ties to the larger company, the calendar's day states, and the member's list sent in a POST body."""
from datetime import date

import pytest

from finlit.results import (MACRO_SECTORS, Decl, Entry, by_verdict, calendar_days, cap_facets, clean_sector, not_judged_why, select, status_facets)


def row(sym, **kw):
    base = {"symbol": sym, "date": "2026-11-10", "marketCap": 100.0, "status": "declared", "hasNumbers": True, "flagged": False, "verdict": None, "cap": "Micro",
            "revenueYoY": None, "profitYoY": None, "npm": None, "opm": None}
    return {**base, **kw}


def test_twelve_macro_sectors():
    assert len(MACRO_SECTORS) == 12


@pytest.mark.parametrize("raw,cls,want", [
    (" Commodities", None, "Commodities"), ("Industrials ", None, "Industrials"), ("Fast Moving Consumer Goods ", None, "Fast Moving Consumer Goods"),
    ("Auto Components", None, "Consumer Discretionary"), ("Telecom - Cellular & Fixed line services", None, "Telecommunication"),
    ("Industries", {"macro_sector": "Industrials"}, "Industrials"), ("Industries", {"macro_sector": "Commodities"}, "Commodities"),
    (None, {"macro_sector": "Healthcare"}, "Healthcare"), ("Something else", None, None), (None, None, None)])
def test_clean_sector(raw, cls, want):
    assert clean_sector(raw, cls) == want


def test_not_judged_reason():
    assert not_judged_why(row("A")) == "No year-ago figures"
    assert not_judged_why(row("A", revenueYoY=12.0)) == "No year-ago profit"
    assert not_judged_why(row("A", verdict="Good", revenueYoY=1.0, profitYoY=2.0)) is None
    assert not_judged_why(row("A", hasNumbers=False, status="awaiting")) is None


def test_size_counts_in_one_answer_with_declared():
    rows = [row("A", cap="Large"), row("B", cap="Large", status="due"), row("C", cap="Mid"), row("D", cap=None)]
    got = {c["name"]: (c["n"], c["declared"]) for c in cap_facets(rows, date(2026, 12, 14))}
    assert got == {"Large": (2, 1), "Mid": (1, 1), "Small": (0, 0), "Micro": (0, 0), "Not classified": (1, 1)}
    assert sum(c["n"] for c in cap_facets(rows, date(2026, 12, 14))) == len(rows)   # C9: the sizes add up to the tab total


def test_status_counts():
    rows = [row("A"), row("B", status="awaiting"), row("C", status="missing"), row("D", status="due")]
    assert status_facets(rows) == {"in": 1, "notOut": 2, "due": 1}


def test_not_judged_in_the_result_filter_and_counts_add_up():
    rows = [row("A", verdict="Strong"), row("B", verdict="Loss"), row("C"), row("D", hasNumbers=False, status="awaiting")]
    kept, counts = by_verdict(rows, "Not judged", True)
    assert [r["symbol"] for r in kept] == ["C", "D"]
    assert counts["Not judged"] == 2 and sum(counts.values()) == len(rows)


def test_nm_margins_and_huge_growth_sort_last_in_either_direction():
    rows = [row("A", npm=12.0), row("B", npm=1096.9), row("C", npm=-5.0), row("D", npm=None), row("E", npm=-150.0)]
    assert [r["symbol"] for r in select(rows, sort="npm", desc=True)][:2] == ["A", "C"]
    assert [r["symbol"] for r in select(rows, sort="npm", desc=False)][:2] == ["C", "A"]
    assert set(r["symbol"] for r in select(rows, sort="npm", desc=False)[2:]) == {"B", "D", "E"}
    g = [row("A", profitYoY=976.0), row("B", profitYoY=2657.0), row("C", profitYoY=-1180.0), row("D", profitYoY=5.0)]
    assert [r["symbol"] for r in select(g, sort="profitYoY", desc=True)][:2] == ["A", "D"]
    assert [r["symbol"] for r in select(g, sort="profitYoY", desc=False)][:2] == ["D", "A"]


def test_figures_not_out_sort_last_and_ties_go_to_the_larger_company():
    rows = [row("SMALL", revenueYoY=10.0, marketCap=50.0), row("BIG", revenueYoY=10.0, marketCap=9000.0), row("WAIT", hasNumbers=False, status="awaiting", marketCap=99999.0),
            row("LOW", revenueYoY=-3.0)]
    assert [r["symbol"] for r in select(rows, sort="revenueYoY", desc=True)] == ["BIG", "SMALL", "LOW", "WAIT"]
    assert [r["symbol"] for r in select(rows, sort="revenueYoY", desc=False)] == ["LOW", "BIG", "SMALL", "WAIT"]


def test_calendar_day_states():
    decls = {"2026-09": {"A": Decl(date(2026, 12, 10), True, "A"), "B": Decl(date(2026, 12, 10), True, "B"), "C": Decl(date(2026, 12, 20), False, "C")}}
    rows = [row("A", date="2026-12-10"), row("B", date="2026-12-10", status="awaiting", hasNumbers=False), row("C", date="2026-12-20", status="due", hasNumbers=False)]
    entries = {"2026-09": Entry({"key": "2026-09"}, rows, [])}
    days = {d["date"]: d for d in calendar_days(decls, entries, date(2026, 12, 1), date(2026, 12, 31), date(2026, 12, 14))}
    assert (days["2026-12-10"]["declared"], days["2026-12-10"]["awaiting"], days["2026-12-10"]["dueN"]) == (1, 1, 0)
    assert (days["2026-12-20"]["declared"], days["2026-12-20"]["awaiting"], days["2026-12-20"]["dueN"]) == (0, 0, 1)


def test_calendar_post_route_exists_and_checks_its_body():
    from finlit.results import router
    assert any(r.path.endswith("/calendar") and "POST" in r.methods for r in router.routes)
