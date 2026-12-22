"""Task #631 RS1 (UI/UX audit, 9 Dec 2026): "Results showed an empty panel ... one navigation did not finish in 10s". On live (10 Dec) the Results page's
three-month calendar request (/api/results/calendar?from=2026-09-11&to=2026-12-11) took 7.7-8 s every time, and the page's other seven requests, sent with it,
waited behind it (all answered at 10.9 s). The handler picked each announcement's quarter with majority_quarter, which re-counts every announcement: about
3,000 x 10,000 steps. day_quarters does the same in one pass."""
import random
import time
from datetime import date, timedelta

from finlit.results import Decl, calendar_days, day_quarters, majority_quarter


def _decls(n_syms=2500, quarters=("2025-12", "2026-03", "2026-06", "2026-09"), seed=7):
    """Announcements spread like a results season: each quarter's fall about 15-75 days after it ends, with overlaps between quarters."""
    rnd = random.Random(seed)
    out = {}
    for qk in quarters:
        y, m = map(int, qk.split("-"))
        end = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
        out[qk] = {f"S{qk}{i}": Decl(date=end + timedelta(days=rnd.randint(10, 80)), confirmed=rnd.random() < 0.6) for i in range(n_syms)}
    return out


def test_day_quarters_matches_majority_quarter_on_every_day():
    decls = _decls()
    lo, hi = date(2026, 1, 1), date(2026, 12, 31)
    got = day_quarters(decls, lo, hi)
    days = {d.date for by in decls.values() for d in by.values() if lo <= d.date <= hi}
    assert set(got) == days
    for day in days:
        assert got[day] == majority_quarter(decls, day, day), day


def test_ties_go_to_the_later_quarter_and_days_outside_the_range_are_left_out():
    d = date(2026, 11, 2)
    decls = {"2026-06": {"A": Decl(d, True)}, "2026-09": {"B": Decl(d, True)}, "2026-03": {"C": Decl(date(2026, 5, 1), True)}}
    assert day_quarters(decls, date(2026, 10, 1), date(2026, 12, 31)) == {d: "2026-09"}
    assert majority_quarter(decls, d, d) == "2026-09"


def test_a_three_month_calendar_is_worked_out_quickly():
    # five years of quarters held, 3,000 companies each (the old way: about 7,500 in range x 60,000 held, several seconds)
    decls = _decls(3000, tuple(f"{y}-{m:02d}" for y in range(2022, 2027) for m in (3, 6, 9, 12) if (y, m) <= (2026, 9)))
    lo, hi = date(2026, 9, 11), date(2026, 12, 11)
    t = time.thread_time()              # (was time.perf_counter(): another clock than the end's, so `took` was negative and never failed)
    wanted = set(day_quarters(decls, lo, hi).values())
    calendar_days(decls, {}, lo, hi, date(2026, 12, 10))
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    took = time.thread_time() - t
    days = {x for by in decls.values() for x in (v.date for v in by.values()) if lo <= x <= hi}
    assert wanted == {majority_quarter(decls, x, x) for x in days}
    assert took < 0.5, f"{took:.2f} s"
