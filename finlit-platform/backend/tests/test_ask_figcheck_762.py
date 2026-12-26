"""Task #762 (FinLit AI plan, step B4): every figure of an answer checked against what that answer read (ask/figcheck.py, ask/api.py figure_check).

Pure parts first (finding the figures, the scales, the check, the cut, the line), then whole answers through /api/ask with a fake model: the done
event carries the check, the day's counts are kept in Redis, a test question is not counted, and with the switch on a point whose figure was not
found is left out (the lead line and tables never).
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime

import pytest

from finlit.ask import figcheck, service
from test_ask import FakeClient, ask, enable, store_prism
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from own_cpu import own_cpu

pg = pytest.mark.integration


def texts(s):
    return [f["text"] for f in figcheck.figures_in(s)]


# ------------------------------------------------------------------------------------------------------------------ finding the figures

def test_figures_with_their_units_are_found_and_names_years_dates_and_list_numbers_are_not():
    s = ("TCS's ROE was 41.2% in FY2026 and its P/E is 18.3x.\n"
         "- Revenue ₹2,40,893 Cr, up 6.8 per cent\n"
         "- Market value ₹13.9 lakh crore; 3 segments; 5G and 2W are names\n"
         "1. Results on 17 Dec 2026 and Dec 18; Q2 FY26 and H1\n"
         "- Debt to equity 0.12, spread 25 bps, $1.2 bn of exports\n"
         "## 2027 outlook\n"
         "- See [the page](/stocks/TCS?tab=ratios&x=55) or https://finlitventures.com/a/77")
    assert texts(s) == ["41.2%", "18.3x", "₹2,40,893 Cr", "6.8 per cent", "₹13.9 lakh crore", "0.12", "25 bps", "$1.2 bn"]
    f = figcheck.figures_in(s)
    assert f[0]["lead"] and f[1]["lead"] and not f[2]["lead"] and f[2]["value"] == 240893 and f[2]["money"] and f[3]["decimals"] == 1
    assert f[4]["unit"] == "lakh crore" and f[6]["unit"] == "bps"


def test_table_rows_are_marked_and_the_rule_is_skipped_and_a_sign_is_kept():
    s = "Growth slowed.\n\n| Year | Sales |\n|---|---|\n| FY2026 | ₹1,200 Cr |\n- Margin fell −2.5% on the year"
    f = figcheck.figures_in(s)
    assert [(x["text"], x["table"], x["lead"]) for x in f] == [("₹1,200 Cr", True, False), ("−2.5%", False, False)] and f[1]["negative"]


def test_a_lead_line_is_the_first_unmarked_line():
    f = figcheck.figures_in("## Summary\n- Sales 12.5% up\nMargins 21.4% held.\nAnd 33.1% later.")
    assert [(x["text"], x["lead"]) for x in f] == [("12.5%", False), ("21.4%", True), ("33.1%", False)]


# ------------------------------------------------------------------------------------------------------------------ the scales

READS = [("get_ratios", {"symbol": "TCS"}, json.dumps({"roe": 0.41238, "pe": 18.27, "sales": 240893.4, "mcap": 1394000.5, "rupees": 125000000000,
                                                      "growth": "6.84", "de": 0.1249}))]


@pytest.mark.parametrize("written, unit, decimals, ok", [
    (41.2, "%", 1, True),          # a fraction read, a percent written (x100)
    (18.3, "x", 1, True),          # rounded
    (18.2, "x", 1, True),          # cut, not rounded
    (240893, "cr", 0, True),       # crore as read
    (2.41, "lakh crore", 2, True), # crore written as lakh crore (2,40,893 Cr = 2.41 lakh crore)
    (13.94, "lakh crore", 2, True),
    (12500, "crore", 0, True),     # rupees written in crore
    (125, "bn", 0, True),          # rupees written in billions
    (6.8, "per cent", 1, True),    # a figure read as text
    (0.12, "", 2, True),           # as read, rounded
    (12.49, "%", 2, True),         # a plain ratio read, written as a percent
    (37.5, "%", 1, False),         # worked out (a CAGR): not read
    (41.2, "x", 1, False),         # 0.41238 is a fraction: never a multiple
    (2.41, "", 2, False),          # without its unit, crore is not lakh crore
    (99, "", 0, False),
])
def test_a_figure_is_found_in_the_scales_of_its_unit(written, unit, decimals, ok):
    scales = figcheck.SCALES[figcheck.scale_key(unit, False)]
    assert (figcheck.Sources(READS).find(written, decimals, scales) is not None) is ok


def test_units_as_written_map_to_their_scales():
    k = figcheck.scale_key
    assert (k("per cent", False), k("Cr", True), k("l cr", True), k("lakh  crore", False), k("", True), k("", False), k("times", False)) == \
        ("%", "crore", "lakh crore", "lakh crore", "money", "", "x")


def test_random_figures_are_not_found_by_chance_in_a_large_read():
    import random
    rnd = random.Random(1)
    reads = [("get_financials", {"symbol": f"S{i}"}, json.dumps({"rows": [[round(rnd.random() * 1e5, 2) for _ in range(10)] for _ in range(300)]}))
             for i in range(8)]
    ans = "Lead 12.5% here.\n" + "\n".join(f"- Point {rnd.random() * 1000:.1f} Cr and {rnd.random() * 50:.1f}%" for _ in range(20))
    figcheck.check(ans, reads)
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        r = figcheck.check(ans, reads)
    assert r["figures"] == 41 and r["found"] <= 1 and took() < 0.5


def test_no_reads_nothing_found_and_a_large_read_is_bounded():
    assert figcheck.Sources([]).find(41.2, 1) is None
    big = figcheck.Sources([("x", {}, "1.5 " * 1_000_000)])
    assert big.count <= figcheck.MAX_SOURCE_CHARS // 4 + 1 and big.find(1.5, 1) == 0



def test_a_date_or_a_clock_time_in_a_read_is_never_where_a_figure_is_found():
    # 21 Dec 2026: the company card stamps the time it was read ("2026-12-21T17:13:08.987918+00:00"); when the seconds read 37.5, the answer's
    # "37.5%" was "found" in the stamp and its point was not cut (test_with_the_switch_on... failed now and then in CI, by the clock)
    for stamp in ("2026-12-21T16:37:37.512+00:00", "2026-12-21 16:37:37.5", "16:37:37.51", "11:37:37.5+05:30", "2026-12-21T09:15:00.375Z"):
        src = figcheck.Sources([("get_company_card", {"symbol": "RELIANCE"}, json.dumps({"asOf": stamp, "pe": 24.6}))])
        assert src.find(37.5, 1, figcheck.SCALES["%"]) is None, stamp
        assert src.find(24.6, 1) == 0, stamp                        # the figures beside the stamp are read as before
    r = figcheck.check(LEAD + POINTS, [("get_company_card", {"symbol": "RELIANCE"},
                                        json.dumps({"score": 85.4, "parts": {"quality": 90, "risk": 84}, "at": "2026-12-21T17:13:37.5+00:00"}))])
    assert r["found"] == 3 and r["lines"] == [2]
    # a figure written beside a date or a ratio is still read ("12.5% on 2026-12-21", "37.5 at 10:15")
    src = figcheck.Sources([("x", {}, "growth 12.5% on 2026-12-21, price 37.5 at 10:15")])
    assert src.find(12.5, 1) == 0 and src.find(37.5, 1) == 0

# ------------------------------------------------------------------------------------------------------------------ the check, the cut and the line

ANSWER = ("TCS reads as steady: ROE 41.2% and P/E 18.3x.\n"
          "- Sales ₹2,40,893 Cr in FY2026\n"
          "- Sales grew at a 37.5% CAGR over five years\n"
          "| Year | Debt to equity |\n|---|---|\n| FY2026 | 0.99 |\n"
          "- Growth 6.8% on the year")


def test_check_counts_what_was_found_and_names_the_read_and_the_page():
    pages = []

    def link_of(name, args):
        pages.append((name, args))
        return {"label": "TCS ratios", "to": "/stocks/TCS?tab=ratios"}

    r = figcheck.check(ANSWER, READS, link_of=link_of)
    assert (r["figures"], r["found"], r["notFound"], r["reads"]) == (6, 4, 2, 1)
    assert [(i["text"], i["found"]) for i in r["items"]] == [("41.2%", True), ("18.3x", True), ("₹2,40,893 Cr", True), ("37.5%", False),
                                                            ("0.99", False), ("6.8%", True)]
    assert r["items"][0]["source"] == {"label": "TCS ratios", "to": "/stocks/TCS?tab=ratios"} and pages[0] == ("get_ratios", {"symbol": "TCS"})
    assert r["lines"] == [2]                                    # the CAGR point; the table row is never cut


def test_a_page_link_that_fails_falls_back_to_the_reads_name():
    def boom(name, args):
        raise RuntimeError("no page")
    r = figcheck.check("ROE was 41.2% in the year.", READS, link_of=boom)
    assert r["found"] == 1 and r["items"][0]["source"]["label"] and "to" not in r["items"][0]["source"]


def test_the_cut_leaves_out_only_points_and_says_how_many_and_why():
    r = figcheck.check(ANSWER, READS)
    text, n = figcheck.cut(ANSWER, r)
    assert n == 1 and "37.5%" not in text and "0.99" in text and text.startswith("TCS reads as steady")
    assert text.endswith("1 point left out: its figure could not be found in what FinLit read for this answer.")
    two = ANSWER + "\n- Margin 55.5% in FY2020"
    t2, n2 = figcheck.cut(two, figcheck.check(two, READS))
    assert n2 == 2 and t2.endswith("2 points left out: their figures could not be found in what FinLit read for this answer.")
    assert figcheck.cut("All 41.2%.", figcheck.check("All 41.2%.", READS)) == ("All 41.2%.", 0)
    lead = "ROE was 77.7% last year.\n- More text"
    assert figcheck.cut(lead, figcheck.check(lead, READS)) == (lead, 0)          # a lead line is never cut


def test_the_line_under_the_answer():
    assert figcheck.summary_line({"figures": 0, "found": 0}) == ""
    assert figcheck.summary_line({"figures": 1, "found": 1}) == "All 1 figure found in the data FinLit read for this answer"
    assert figcheck.summary_line({"figures": 14, "found": 12}) == "12 of 14 figures found in the data FinLit read for this answer"
    pub = figcheck.public(figcheck.check(ANSWER, READS))
    assert set(pub) == {"figures", "found", "line", "items"} and pub["line"].startswith("4 of 6")


def test_the_items_listed_are_bounded_but_all_are_counted():
    s = "\n".join(f"- Point {i}.5% up" for i in range(10, 70))
    r = figcheck.check(s, [])
    assert r["figures"] == 60 and r["notFound"] == 60 and len(r["items"]) == figcheck.MAX_ITEMS


def test_the_check_is_quick_on_a_large_read():
    reads = [("get_financials", {"symbol": "TCS"}, json.dumps({"rows": [[i * 1.37, i * 2.11, i / 7] for i in range(8000)]}))]
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        r = figcheck.check(ANSWER * 5, reads)
    assert r["figures"] == 30 and took() < 2.0


# ------------------------------------------------------------------------------------------------------------------ whole answers

LEAD = "Reliance's FinLit Prism reads 85.4 (Strong).\n"
POINTS = "- Quality part 90 and risk part 84\n- Sales grew at a 37.5% CAGR over five years\n"


async def counts(app):
    k = figcheck.COUNT_KEY.format(day=datetime.now(service.IST).date().isoformat())
    return {k2.decode() if isinstance(k2, bytes) else k2: int(v) for k2, v in (await app.state.store.redis.hgetall(k)).items()}


async def switch(app, on: bool):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = $2 WHERE name = $1", figcheck.FLAG, on)
    figcheck.reset()


@pg
async def test_an_answer_carries_its_figure_check_and_is_counted(app):
    await store_prism(app)
    await app.state.store.redis.delete(figcheck.COUNT_KEY.format(day=datetime.now(service.IST).date().isoformat()))
    enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
    m = await signed_in(app, "fc1@example.com", plan="gold")
    r, ev = await ask(m, "prism score?", symbol="RELIANCE")
    assert r.status_code == 200 and ev[-1][0] == "done"
    fc = ev[-1][1]["figureCheck"]
    got = {i["text"]: i["found"] for i in fc["items"]}
    assert got["85.4"] is True and got["90"] is True and got["84"] is True and got["37.5%"] is False
    assert fc["figures"] == 4 and fc["found"] == 3 and fc["line"] == "3 of 4 figures found in the data FinLit read for this answer"
    assert all(i["source"]["label"] for i in fc["items"] if i["found"])
    # the switch is off: the figure check cuts nothing (WRITER PR 2: the writer check, always on and after it, leaves the unfound point out)
    assert not [d for e, d in ev if e == "replace" and "could not be found in what FinLit read" in d["text"]] and "37.5%" not in [d["text"] for e, d in ev if e == "replace"][-1]
    c = await counts(app)
    assert c["answers"] == 1 and c["figures"] == 4 and c["found"] == 3 and c["notFound"] == 1 and "cut" not in c
    # the same question again comes from the cache, with the same check, and is not counted again
    r2, ev2 = await ask(m, "prism score?", symbol="RELIANCE")
    assert ev2[0][1]["cached"] is True and ev2[-1][1]["figureCheck"] == fc and (await counts(app))["answers"] == 1


@pg
async def test_an_answer_with_no_figures_has_no_check_but_is_counted(app):
    await app.state.store.redis.delete(figcheck.COUNT_KEY.format(day=datetime.now(service.IST).date().isoformat()))
    enable(app, FakeClient([{"text": ["P/E is price divided by earnings per share."]}]))
    m = await signed_in(app, "fc2@example.com", plan="gold")
    r, ev = await ask(m, "What is P/E?")
    assert r.status_code == 200 and "figureCheck" not in ev[-1][1]
    assert (await counts(app)) == {"answers": 1}


@pg
async def test_with_the_switch_on_a_point_whose_figure_was_not_found_is_left_out(app, caplog):
    # 21 Dec 2026: this failed once in a full CI shard with no "replace" event at all (the check cut nothing) and passes alone every time. The
    # two silent paths that give that are the switch read as off (hold_on returns False on a database error) and figure_check()'s except branch
    # (it logs a warning and returns None). Both are now named when it happens: the switch is checked on before asking, and the warnings are
    # kept and shown with the assertion. No assertion of the test is changed.
    caplog.set_level(logging.WARNING)
    await store_prism(app)
    await switch(app, True)
    try:
        assert await figcheck.hold_on(app.state.store.pool), "the figure-check switch reads off right after switch(app, True)"
        enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
        m = await signed_in(app, "fc3@example.com", plan="gold")
        r, ev = await ask(m, "prism score now?", symbol="RELIANCE")
        assert r.status_code == 200
        rep = [d["text"] for e, d in ev if e == "replace"]
        warned = [f"{x.name}: {x.getMessage()}" for x in caplog.records if x.levelno >= logging.WARNING]
        assert rep and "37.5%" not in rep[-1] and "Quality part 90" in rep[-1] and rep[-1].startswith("Reliance's FinLit Prism reads 85.4"), \
            f"no point was cut; warnings logged during the answer: {warned}"
        assert rep[-1].endswith("1 point left out: its figure could not be found in what FinLit read for this answer.")
        fc = ev[-1][1]["figureCheck"]
        assert fc["figures"] == 3 and fc["found"] == 3 and fc["line"] == "All 3 figures found in the data FinLit read for this answer"
        assert (await counts(app)).get("cut", 0) >= 1
        r2, ev2 = await ask(m, "prism score now?", symbol="RELIANCE")                     # the cached copy is the cut answer
        assert ev2[0][1]["cached"] is True and "37.5%" not in "".join(d.get("text", "") for e, d in ev2 if e in ("text", "replace"))
    finally:
        await switch(app, False)


@pg
async def test_an_administrators_test_question_shows_the_check_and_is_never_counted_or_cut(app):
    await store_prism(app)
    await switch(app, True)
    try:
        await app.state.store.redis.delete(figcheck.COUNT_KEY.format(day=datetime.now(service.IST).date().isoformat()))
        enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
        a = await admin_with_mfa(app, "fc4@example.com")
        r, ev = await ask(a, "prism score test?", symbol="RELIANCE", check=True)
        assert r.status_code == 200 and ev[-1][0] == "done"
        fc = ev[-1][1]["check"]["figureCheck"]
        assert fc["figures"] == 4 and fc["found"] == 3
        assert not [d for e, d in ev if e == "replace" and "left out" in d["text"]]
        assert (await counts(app)) == {}
    finally:
        await switch(app, False)


@pg
async def test_the_switch_can_be_set_from_the_console_and_a_failing_check_never_breaks_an_answer(app, monkeypatch):
    a = await admin_with_mfa(app, "fc5@example.com")
    names = [f["name"] for f in (await a.get("/api/admin/features")).json()["features"]]
    assert figcheck.FLAG in names
    assert (await a.put(f"/api/admin/features/{figcheck.FLAG}", json={"enabled": True})).status_code == 200
    try:
        assert await figcheck.hold_on(app.state.store.pool) is True
    finally:
        assert (await a.put(f"/api/admin/features/{figcheck.FLAG}", json={"enabled": False})).status_code == 200
    assert await figcheck.hold_on(app.state.store.pool) is False

    def boom(*a, **k):
        raise RuntimeError("check failed")
    monkeypatch.setattr(figcheck, "check", boom)
    enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
    m = await signed_in(app, "fc6@example.com", plan="gold")
    r, ev = await ask(m, "prism score please?", symbol="RELIANCE")
    assert r.status_code == 200 and ev[-1][0] == "done" and "figureCheck" not in ev[-1][1]
    assert not [d for e, d in ev if e == "replace" and figcheck.NOT_CHECKED in d["text"]]   # the switch off: as before, no note


# ------------------------------------------------------------------------------------------------------------------ fail closed (before launch)

class _DownPool:
    """A pool whose every read fails, as on a loaded server."""
    def acquire(self):
        raise ConnectionError("pool timed out")


class _FlagPool:
    def __init__(self, on: bool):
        self.on = on

    def acquire(self):
        pool = self

        class _C:
            async def __aenter__(self):
                class _Conn:
                    async def fetchval(self, *a):
                        return pool.on
                return _Conn()

            async def __aexit__(self, *a):
                return False
        return _C()


async def test_a_switch_that_cannot_be_read_counts_as_on_never_as_off():
    figcheck.reset()
    try:
        assert await figcheck.hold_on(_DownPool()) is True           # never read: a failed read counts as on
        figcheck.reset()
        assert await figcheck.hold_on(_FlagPool(False)) is False     # read as off ...
        figcheck._flag["at"] = 0.0
        assert await figcheck.hold_on(_DownPool()) is False          # ... a failed read keeps the last value read
        figcheck.reset()
        assert await figcheck.hold_on(_FlagPool(True)) is True
        figcheck._flag["at"] = 0.0
        assert await figcheck.hold_on(_DownPool()) is True
        assert 0 < 60 - (time.monotonic() - figcheck._flag["at"]) <= 5.5   # tried again within 5 seconds, not a minute
    finally:
        figcheck.reset()


@pg
async def test_with_the_switch_on_a_check_that_cannot_run_says_so_and_never_shows_figures_as_checked(app, monkeypatch):
    await store_prism(app)
    await switch(app, True)
    try:
        def boom(*a, **k):
            raise RuntimeError("check failed on a loaded server")
        monkeypatch.setattr(figcheck, "check", boom)
        enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
        m = await signed_in(app, "fc7@example.com", plan="gold")
        r, ev = await ask(m, "prism score at last?", symbol="RELIANCE")
        assert r.status_code == 200 and ev[-1][0] == "done" and "figureCheck" not in ev[-1][1]
        rep = [d["text"] for e, d in ev if e == "replace"]
        assert rep and rep[-1].endswith(figcheck.NOT_CHECKED) and rep[-1].count(figcheck.NOT_CHECKED) == 1
        assert "could not be found in what FinLit read" not in rep[-1] and "figures found" not in rep[-1]   # never a "found" line for figures not checked
        # (WRITER PR 2: the writer check still runs and leaves the unfound point out, with its own line; the "could not check" line stays last)
    finally:
        await switch(app, False)


@pg
async def test_with_the_switch_unreadable_a_check_that_cannot_run_still_says_so(app, monkeypatch):
    await store_prism(app)
    figcheck.reset()

    real = figcheck.hold_on
    monkeypatch.setattr(figcheck, "hold_on", lambda pool: real(_DownPool()))   # the real switch read, on a pool that fails

    def boom(*a, **k):
        raise RuntimeError("check failed")
    monkeypatch.setattr(figcheck, "check", boom)
    try:
        enable(app, FakeClient([{"text": [LEAD, POINTS]}]))
        m = await signed_in(app, "fc8@example.com", plan="gold")
        r, ev = await ask(m, "prism score at the end?", symbol="RELIANCE")
        assert r.status_code == 200 and ev[-1][0] == "done"
        assert [d for e, d in ev if e == "replace" and d["text"].endswith(figcheck.NOT_CHECKED)]
    finally:
        figcheck.reset()
