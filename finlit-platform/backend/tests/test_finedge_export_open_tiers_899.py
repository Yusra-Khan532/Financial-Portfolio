"""26 Dec 2026 (for #899, the coordinator at 15:25 UTC): tier 0 was exported on 25 Dec 09:11 UTC and then never again. It kept 2 pending requests,
the market-wide weekly windows, which get a new one each week, so the tier never read 0 and _due_tiers never chose it. Its answers after that export
existed only in the database, and the database backup leaves finedge_raw out. Now a tier whose only requests left have a window that is not over yet
is written again on the same day rule, as an interim export that says "still open: n". Once the capture can no longer ask (plan ended, or past its
last request time), a tier with requests left is written as the tier's export, listing what it never captured. A tier with nothing pending is
unchanged, and a tier with a closed request still to ask is not written early."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from finlit import finedge_capture as fc
from finlit.flows import get_meta, set_meta
from test_finedge_capture import _reset
from test_integration import store  # noqa: F401

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]
ROOMY = lambda: {"total": 10**12, "used": 10**11, "free": 9 * 10**11}   # noqa: E731


def _today():
    """Today in IST, read when the test runs (not when the file is imported: a run that crosses midnight IST stays right)."""
    return datetime.now(fc.IST).date()


def _week(tier, a, b):
    return fc._row(tier, 1, "corp-announcements:market", "/corp-announcements", {"from_date": a.isoformat(), "to_date": b.isoformat()}, None,
                   volatile=True, meta={"fmt": "date", "from_key": "from_date", "to_key": "to_date", "week": True})


async def _tier0(conn, pending_to):
    """Tier 0: one answered weekly window, one pending window ending on `pending_to`."""
    done = _week(0, _today() - timedelta(days=13), _today() - timedelta(days=7))
    left = _week(0, pending_to - timedelta(days=6), pending_to)
    await fc.insert_rows(conn, [done, left])
    await fc.store_answer(conn, done, 200, json.dumps({"rows": [1]}).encode(), "capture")
    await conn.execute("UPDATE finedge_plan SET state = 'ok', last_status = 200, done_at = now() WHERE req_key = $1", done["req_key"])
    return done, left


def _manifest(out, tier):
    return json.loads(max(out.glob(f"manifest_tier{tier}_*.json"), key=lambda p: p.name).read_text())


async def test_a_tier_whose_only_requests_left_are_open_windows_is_written_as_interim_still_open(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        # this week's window ends in 3 days: still open "a day on" (now + 25 h) whatever the hour; ending tomorrow, the test failed when run
        # after 22:30 IST, where now + 25 h is already the day after tomorrow in IST (train 35's CI, 26 Dec 2026)
        done, _ = await _tier0(conn, _today() + timedelta(days=3))
        assert (await fc.tiers_left(conn))[0] == {"toCapture": 1, "open": 1}
        assert await fc._due_tiers(conn, {"tiers": {}}) == [0]
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    assert [w["tier"] for w in res["written"]] == [0]
    m = _manifest(tmp_path, 0)
    assert m["partial"] is True and m["finished"] is False and m["stillOpen"] == 1 and "Still open: 1" in m["note"]
    assert m["countsMatch"] is True and m["lines"] == m["expected"] == 1
    async with store.pool.acquire() as conn:
        ex = await get_meta(conn, fc.META_EXPORT)
        assert ex["interim"]["0"]["stillOpen"] == 1 and "0" not in ex["tiers"]
        assert await fc._due_tiers(conn, ex) == []                                    # the same day: not again
        later = datetime.now(timezone.utc) + timedelta(days=1, hours=1)
        assert await fc._due_tiers(conn, ex, now=later) == []                         # a day on, but nothing newer: not again
        await fc.store_answer(conn, done, 200, json.dumps({"rows": [1, 2]}).encode(), "recheck")   # a newer answer of the tier
        assert await fc._due_tiers(conn, ex, now=later) == [0]                        # a day on with something newer: written again


async def test_a_closed_request_still_to_ask_keeps_the_tier_waiting_as_before(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await _tier0(conn, _today() - timedelta(days=1))                                # its window is over: the capture can still ask it
        assert (await fc.tiers_left(conn))[0] == {"toCapture": 1, "open": 0}
        assert await fc._due_tiers(conn, {"tiers": {}}) == []
    res = await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    assert res["written"] == [] and not list(tmp_path.glob("manifest_tier0_*.json"))


async def test_once_the_plan_has_ended_the_tier_is_written_as_its_export_listing_what_it_never_captured(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        await _tier0(conn, _today() - timedelta(days=1))                                # closed, never captured
        await set_meta(conn, fc.META_LAST, {"at": datetime.now(timezone.utc).isoformat(), "stop": f"FinEdge refused the key (HTTP 401): {fc.PLAN_ENDED_NOTE}"})
        assert await fc.capture_over(conn) is True
        assert await fc._due_tiers(conn, {"tiers": {}}) == [0]
    await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    m = _manifest(tmp_path, 0)
    assert m["notCaptured"] == 1 and m["finished"] is False and "partial" not in m and "never captured" in m["note"]
    assert m["countsMatch"] is True
    async with store.pool.acquire() as conn:
        ex = await get_meta(conn, fc.META_EXPORT)
        assert ex["tiers"]["0"]["notCaptured"] == 1 and "0" not in (ex.get("interim") or {})
        assert await fc._due_tiers(conn, ex, now=datetime.now(timezone.utc) + timedelta(days=2)) == []   # nothing newer: done


async def test_past_the_capture_s_last_request_time_it_is_over(store):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        assert await fc.capture_over(conn, now=fc.CAPTURE_STOPS_AT - timedelta(hours=1)) is False
        assert await fc.capture_over(conn, now=fc.CAPTURE_STOPS_AT) is True


async def test_a_tier_with_nothing_pending_is_unchanged(store, tmp_path):  # noqa: F811
    await _reset(store)
    async with store.pool.acquire() as conn:
        done, left = await _tier0(conn, _today() + timedelta(days=1))
        await conn.execute("UPDATE finedge_plan SET state = 'empty' WHERE req_key = $1", left["req_key"])
        assert 0 not in await fc.tiers_left(conn)
        assert await fc._due_tiers(conn, {"tiers": {}}) == [0]
    await fc.export(store, str(tmp_path), disk_bytes=ROOMY)
    m = _manifest(tmp_path, 0)
    assert m["finished"] is True and "partial" not in m and "stillOpen" not in m and "notCaptured" not in m
