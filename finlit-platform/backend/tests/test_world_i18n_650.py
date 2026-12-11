"""Global Desk Part 21 (docs/WORLD.md D125-D132, task #650): Hindi for FinLit's own words on the desk.

The keys come from the code that owns the words (world/i18n.py english()); migration 232 seeds a Hindi line for every key, written by hand; a key
with no row falls back to English. Each Hindi line passes the Hindi advice list, keeps the English line's numbers exactly (no Devanagari digits)
and its codes (RBI, SEBI, MoSPI, GDP, LME ...). Every English line passes Part 16's checker. The frontend's copy of the desk labels equals the
server's. The route is gated like the driver library (desk_closed while the desk is closed; administrators always) and falls back per key."""
import re
from pathlib import Path

import pytest

from finlit.world import api as wapi
from finlit.world import entity_data as ED
from finlit.world import i18n as I
from finlit.world import wording as W
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

pg = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "backend" / "finlit" / "migrations" / "232_world_i18n.sql"
FRONT = ROOT / "frontend" / "src" / "lib" / "worldI18n.ts"


def seed() -> dict:
    """The Hindi lines of migration 232, read from the file."""
    body = MIGRATION.read_text()
    return {k: v.replace("''", "'") for k, v in re.findall(r"\(\s*'([^']+)',\s*'hi',\s*'((?:[^']|'')*)'\)", body)}


def test_every_key_has_a_hand_written_hindi_line_in_migration_232():
    en, hi = I.english(), seed()
    assert len(en) > 150
    assert set(hi) == set(en)
    for d in ED.DRIVERS:                                       # every driver's name and description
        assert f"driver.{d['code']}.name" in hi and f"driver.{d['code']}.what" in hi
    assert all(re.search(r"[ऀ-ॿ]", v) or k in {"desk.english", "driver.eu-cbam.name", "driver.opec.name"} for k, v in hi.items())


def test_no_hindi_line_reads_as_advice_changes_a_number_or_drops_a_code():
    assert I.check_all(seed()) == {}
    en = I.english()
    assert I.problems("x", "Hold the line", "इसे होल्ड करें") == ["reads as advice: होल्ड करें"]
    assert I.problems("x", "Every 10 minutes", "हर १० मिनट") == ["its numbers differ from the English line", "Devanagari digits: numbers are kept as written"]
    assert I.problems("x", en["driver.india-cpi.what"], "भारत की महँगाई।") == ["codes left out: MoSPI"]
    for bad in ("ये शेयर खरीदें", "बेचें", "निवेशकों को सतर्क रहना चाहिए", "सर्वश्रेष्ठ सेक्टर", "लक्ष्य मूल्य"):
        assert I.HINDI_ADVICE.search(bad), bad


def test_every_english_line_passes_the_desk_checker():
    assert W.check_all(I.english().values(), "desk") == []


def test_source_names_numbers_and_codes_stay_as_written():
    hi = seed()
    assert "MoSPI" in hi["driver.india-cpi.what"] and "GDELT" in hi["impact.noLinkWhy"] and "NSE" in hi["impact.companies"]
    assert "10" in hi["impact.pendingWhy"] and "30" in hi["tone.line"] and "7" in hi["cal.none"]
    assert "Accenture" in hi["driver.it-peers.what"] and "Gold" in hi["panel.plan"] and "Platinum" in hi["panel.plan"]


def test_the_view_falls_back_to_english_per_key():
    en = I.english()
    v = I.view("hi", {"driver.gold.name": "सोना", "panel.brief": "  "})
    assert v["lang"] == "hi" and v["name"] == "हिन्दी"
    assert v["labels"]["driver.gold.name"] == "सोना"
    assert v["labels"]["panel.brief"] == "Brief" and "panel.brief" in v["fallback"]
    assert v["labels"]["driver.rupee.name"] == en["driver.rupee.name"]
    assert v["counts"] == {"keys": len(en), "translated": 1}
    e = I.view("xx", {"driver.gold.name": "सोना"})
    assert e["lang"] == "en" and e["labels"] == en and e["fallback"] == []
    assert I.t({}, "driver.gold.name") == "Gold" and I.t({}, "nothing", "dash") == "dash"


def test_the_frontend_copy_of_the_desk_labels_equals_the_server_one():
    text = FRONT.read_text()
    block = text.split("export const EN: Record<string, string> = {", 1)[1].split("\n};", 1)[0]
    front = dict(re.findall(r'^\s*"([^"]+)":\s*"((?:[^"\\]|\\.)*)",?\s*$', block, re.M))
    assert front == I.DESK


# ------------------------------------------------------------------------------------------------ the table and the route
async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pg
async def test_migration_232_seeds_the_table_and_the_route_is_gated_like_the_library(app, anon):  # noqa: F811
    store = app.state.store
    await store.redis.delete(I.CACHE_KEY + "hi", I.CACHE_KEY + "en")
    rows = await I.rows_for(store, "hi")
    assert rows == seed()
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM world_i18n WHERE source = 'seed'") == len(I.english())
    m = await signed_in(app, "hi650@example.com", plan="basic")
    try:
        await _desk(app, False)
        for c in (anon, m):
            r = await c.get("/api/world/i18n?lang=hi")
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed"
        boss = await make_admin(app, "boss650@example.com")
        assert (await boss.get("/api/world/i18n?lang=hi")).status_code == 200
        await _desk(app, True)
        r = await anon.get("/api/world/i18n?lang=hi")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=600"
        body = r.json()
        assert body["labels"]["impact.title"] == "यह भारत तक कैसे पहुँचता है" and body["fallback"] == []
        assert body["english"]["impact.title"] == "How this reaches India"
        # a line the team removes falls back to English on the next copy
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM world_i18n WHERE key = 'panel.brief' AND lang = 'hi'")
        await store.redis.delete(I.CACHE_KEY + "hi")
        body = (await m.get("/api/world/i18n?lang=hi")).json()
        assert body["labels"]["panel.brief"] == "Brief" and body["fallback"] == ["panel.brief"]
        assert (await anon.get("/api/world/i18n?lang=fr")).json()["lang"] == "en"
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO world_i18n (key, lang, text) VALUES ('panel.brief', 'hi', $1) ON CONFLICT DO NOTHING", seed()["panel.brief"])
        await store.redis.delete(I.CACHE_KEY + "hi", I.CACHE_KEY + "en")
        await _desk(app, False)
