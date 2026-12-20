"""Task #852 (FinLit AI plan F3, world family, part 1; docs/finlit-ai/NO-API.md rows 16 and 17): the Global Desk's story and wire one-liners
without an outside model, kept beside the model's line (world_local_lines, migration 287), shadow only.

What must hold: a story's local line is its first headline that reads as a report, cleaned (labels, a wire slug and an outlet's tail off, one
full stop), never a question, an opinion or an explainer, and never a headline the desk's wording check refuses (the next one is tried); a wire
item's line is its headline with its publisher in front unless the headline names it (its initials count); every line passes the model line's
own check, so no figure is added; the jobs make one row per story version and per wire item, refresh it when the model's line arrives, and
measure the two lines against each other; the desk's own columns are never touched; a fault never fails a job; the admin measure is admin only.
"""
from datetime import datetime, timezone

import pytest

from finlit.world import cluster, local_lines as L, wire
from test_ask_answer_v2 import admin_with_mfa
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_cluster import EVENT, OTHERS, T, _clean, _seed, _story
from test_world_wire import NOW, FakeRouter, _reset, fx, mock_http  # noqa: F401


# ------------------------------------------------------------------------------------------------ pure: the line
def test_a_headline_is_cleaned_into_a_line():
    assert L.clean("LIVE | Currency Check: Rupee opens marginally higher at 92.94 per dollar") == "Rupee opens marginally higher at 92.94 per dollar."
    assert L.clean("INDIA RUPEE-Rupee to receive fresh support from weak US payrolls") == "Rupee to receive fresh support from weak US payrolls."
    assert L.clean("RBI revises forex reserve rules for import hedges | Business Standard - newspaper") == "RBI revises forex reserve rules for import hedges."
    assert L.clean("Rupee rises 14 paise against US dollar in early trade - Deccan Herald", "Deccan Herald") == "Rupee rises 14 paise against US dollar in early trade."
    assert L.clean("  Tata Steel to cut 2,500 jobs at   Netherlands plant\u2026") == "Tata Steel to cut 2,500 jobs at Netherlands plant."
    assert L.clean("rbi holds repo rate.") == "Rbi holds repo rate."                     # one full stop, never two
    assert L.clean("   ") == ""


@pytest.mark.parametrize("title", [
    "How far will RBI go? Banks divided on future rate action",          # a question
    "What the RBI hike means for your EMI",                              # an explainer
    "Costlier EMIs, Better FDs: Decoding the RBI's 50 bps Hike",        # an explainer after a colon
    "Rupee edges higher to 92.94 against dollar: Key factors to watch this week",
    "Opinion: The RBI has moved too fast",                               # an opinion
    "Sensex ends higher",                                                # a label, not a statement (under five words)
])
def test_a_question_an_opinion_or_an_explainer_is_never_the_line(title):
    assert not L.is_report(title)


def test_a_story_line_is_the_first_report_that_passes_the_check():
    heads = [{"title": "Why is the rupee rising today?", "outlet": "Mint"},
             {"title": "Pre-Market 07 December 2026: GIFT Nifty Hints at a Positive Start After RBI Rate Hike", "outlet": "Kotak Neo"},
             {"title": "RBI raises repo rate by 50 basis points to 6% to contain rising inflation", "outlet": "News On AIR"}]
    line, how = L.story_line(heads)
    assert line == "RBI raises repo rate by 50 basis points to 6% to contain rising inflation." and how == "headline 3 of 3 (News On AIR)"
    line, why = L.story_line(heads[:2])                    # the opening call ("a positive start") fails the desk wording check, as a model's would
    assert line is None and "failed the check: wording" in why
    assert L.story_line([]) == (None, "no headline")
    assert L.story_line(heads[:1])[0] is None


def test_a_wire_line_names_its_publisher_unless_the_headline_does():
    assert L.wire_line("Monetary penalty imposed on State Bank of India", "Reserve Bank of India") == (
        "Reserve Bank of India: Monetary penalty imposed on State Bank of India.", "headline with its publisher")
    assert L.wire_line("RBI imposes monetary penalty on State Bank of India", "Reserve Bank of India") == (
        "RBI imposes monetary penalty on State Bank of India.", "headline")                            # "RBI" names it
    assert L.wire_line("Reserve Bank of India releases its Financial Stability Report", "Reserve Bank of India")[0] == (
        "Reserve Bank of India releases its Financial Stability Report.")
    long = "Draft framework for " + "general-purpose bonds issued by scheduled commercial banks and " * 4 + "comments"
    line, how = L.wire_line(long, "Reserve Bank of India")
    assert line is None and "schema" in how                                   # longer than the model's own limit (240): not kept, with the reason
    assert L.wire_line("", "Reserve Bank of India") == (None, "no headline")


def test_every_line_passes_the_model_lines_own_check_so_no_figure_is_added():
    line, _ = L.story_line([{"title": "Rupee rises 14 paise to 92.89 against US dollar in early trade", "outlet": "PTI"}])
    assert line and not L._checked(line, cluster.SUMMARY_SCHEMA, {"headlines": "Rupee rises 14 paise to 92.89 against US dollar in early trade"})
    assert L._checked("Rupee rises 15 paise to 92.89 against US dollar.", cluster.SUMMARY_SCHEMA, {"headlines": "Rupee rises 14 paise to 92.89"})


def test_the_two_lines_are_compared_word_for_word():
    c = L.compare("RBI raises repo rate by 50 basis points to 6% to contain rising inflation.",
                  "The Reserve Bank of India raised its repo rate by 50 basis points to 6% to curb inflation.")
    assert 0.5 < c["recall"] < 0.7 and 0.5 < c["precision"] < 0.8 and c["localWords"] == 14 and c["modelWords"] == 18
    assert L.compare("A line of words here.", None) == {"recall": None, "precision": None, "localWords": 5, "modelWords": None}
    assert L.compare(None, None)["recall"] is None


# ------------------------------------------------------------------------------------------------ the jobs: shadow rows
async def _lines(store, feature):
    async with store.pool.acquire() as conn:
        return {r["item_id"]: dict(r) for r in await conn.fetch("SELECT * FROM world_local_lines WHERE feature = $1", feature)}


async def _drop_lines(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_local_lines")


@pytest.mark.asyncio
async def test_the_cluster_job_keeps_a_story_line_beside_the_models_and_never_touches_the_desk(store):  # noqa: F811
    await _clean(store)
    await _drop_lines(store)
    try:
        ids = await _seed(store, EVENT[:4] + OTHERS[3:5])
        out = await cluster.run(store, now=T, embedder=None)                   # no provider ready in tests: the router writes nothing
        assert out["summaries"]["asked"] == 0 and out["localLines"]["made"] == 2 and out["localLines"]["lines"] == 2
        basf, rbi = await _story(store, ids[EVENT[0][4]]), await _story(store, ids[OTHERS[3][4]])
        rows = await _lines(store, "story")
        assert rows[basf["id"]]["local_line"] == "Aether Industries Limited: joint venture agreement with BASF SE for specialty chemicals."
        assert rows[basf["id"]]["local_how"] == "headline 1 of 4 (BSE notices)" and rows[basf["id"]]["model_line"] is None   # the official item leads
        assert rows[rbi["id"]]["local_line"] == "RBI keeps repo rate unchanged at 5.25 per cent." and rows[rbi["id"]]["version"] == rbi["version"]
        assert basf["summary"] is None and rbi["summary"] is None                # the desk's own columns are untouched: shadow only
        # a second run makes nothing new: one row per story version
        assert (await cluster.run(store, now=T, embedder=None))["localLines"]["made"] == 0
        # the model's line for that version arrives: the row is refreshed and the two lines are measured
        good = FakeRouter('{"summary": "BASF and Aether Industries agreed a joint venture for specialty chemicals in India, several outlets reported.", '
                          '"entities": ["co:T587AETHER"]}')
        good.store = store
        assert (await cluster.summarise(store, T, router=good))["written"] >= 1
        out = await cluster.run(store, now=T, embedder=None, summaries=True)
        row = (await _lines(store, "story"))[basf["id"]]
        assert row["model_line"].startswith("BASF and Aether") and row["model_by"] == "fake" and 0 < row["recall"] <= 1 and row["precision_"] > 0
        m = await L.measure(store, now=T)
        s = m["features"]["story"]
        assert s["rows"] == 2 and s["local"] == 2 and s["model"] >= 1 and s["both"] >= 1 and s["recall"] is not None
        assert s["pairs"][0]["local"].startswith("Aether Industries Limited") and s["pairs"][0]["model"].startswith("BASF and Aether")
    finally:
        await _drop_lines(store)
        await _clean(store)


@pytest.mark.asyncio
async def test_the_wire_job_keeps_a_wire_line_beside_the_models(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    await _drop_lines(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_cards WHERE story_id LIKE 'wire:%'")
    then = datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc)        # within a day of the releases, as test_world_wire's summary test
    try:
        async with mock_http({"rbi.org.in": (200, fx("rbi_press.xml"))}) as http:
            async with store.pool.acquire() as conn:
                await conn.execute("UPDATE world_sources SET enabled = false WHERE grp LIKE 'wire-%' AND id <> 'rbi-press'")
            try:
                await wire.run(store, http=http, now=NOW, summaries=False)
            finally:
                async with store.pool.acquire() as conn:
                    await conn.execute("UPDATE world_sources SET enabled = true WHERE grp LIKE 'wire-%'")
        out = await L.run(store, "wire", then)
        assert out["made"] >= 2 and out["lines"] == out["made"]
        rows = await _lines(store, "wire")
        async with store.pool.acquire() as conn:
            items = {r["id"]: dict(r) for r in await conn.fetch("SELECT id, title, summary FROM news_items WHERE source_id = 'rbi-press'")}
        for iid, r in rows.items():
            assert r["local_line"] and items[iid]["summary"] is None and r["model_line"] is None
            assert r["local_line"].rstrip(".").endswith(items[iid]["title"].strip().rstrip(".")[-20:])         # the headline, its own words
        assert (await L.run(store, "wire", then))["made"] == 0                                                 # once per item
        good = FakeRouter('{"summary": "The Reserve Bank of India asked for public comments on a draft framework for bonds issued by banks.", '
                          '"entities": ["cb:rbi"]}')
        good.store = store
        assert (await wire.summarise(store, then, limit=2, router=good))["written"] == 2
        assert (await L.run(store, "wire", then))["made"] == 2                                                # refreshed with the model's line
        rows = await _lines(store, "wire")
        assert sum(1 for r in rows.values() if r["model_line"] and r["recall"] is not None) == 2
    finally:
        await _drop_lines(store)


@pytest.mark.asyncio
async def test_a_fault_is_counted_never_raised(store):  # noqa: F811
    class Broken:
        pool = None
    out = await L.run(Broken(), "story")
    assert out["made"] == 0 and out["error"] == "AttributeError"
    assert (await L.run(Broken(), "wire"))["error"] == "AttributeError"


@pytest.mark.asyncio
async def test_the_measure_is_admin_only(app, anon):  # noqa: F811
    assert (await anon.get("/api/admin/world-local")).status_code in (401, 403)
    admin = await admin_with_mfa(app, "wl852-admin@example.com")
    r = await admin.get("/api/admin/world-local")
    assert r.status_code == 200 and set(r.json()["features"]) == {"story", "wire"} and r.headers["cache-control"].startswith("no-store")
