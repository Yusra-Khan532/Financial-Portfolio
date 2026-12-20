"""S6 (task #666): the company page's report sections in one call. GET /api/batch/stocks/{symbol}/sections?names=… answers each part exactly as the
section's own address does (finlit/section_batch.py); a section that is not stored says "missing" (the page then asks its own address, which builds it);
the answer is public only when every part is."""
from __future__ import annotations

import json
from pathlib import Path

from test_auth import app, new_client  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

from finlit import section_batch
from finlit.auth.entitlements import varies_by_plan


async def test_each_part_is_what_its_own_address_answers(app):  # noqa: F811
    c = new_client(app)
    names = ["financials", "ownership", "events"]
    singles = {n: await c.get(f"/api/stocks/RELIANCE/{n}") for n in names}
    assert all(r.status_code == 200 for r in singles.values())
    r = await c.get("/api/batch/stocks/reliance/sections", params={"names": "ownership,financials,events,financials"})
    assert r.status_code == 200
    parts = r.json()["sections"]
    assert list(parts) == sorted(names)                                    # each once, in a fixed order: the same set is the same answer
    for n in names:
        assert parts[n]["status"] == 200 and parts[n]["body"] == singles[n].json(), n
    # public parts only: the answer may be kept and shared, as each part's own answer may
    assert r.headers["cache-control"] == singles["financials"].headers["cache-control"] and r.headers["cache-control"].startswith("public")
    again = await c.get("/api/batch/stocks/RELIANCE/sections", params={"names": "events,financials,ownership"}, headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304
    await c.aclose()


async def test_a_part_that_follows_the_plan_makes_the_answer_private(app):  # noqa: F811
    c = new_client(app)
    single = await c.get("/api/stocks/RELIANCE/ratios")
    r = await c.get("/api/batch/stocks/RELIANCE/sections", params={"names": "ratios,peers,segments"})
    assert r.status_code == 200 and r.headers["cache-control"].startswith("private")
    parts = r.json()["sections"]
    assert parts["ratios"]["status"] == single.status_code == 200 and parts["ratios"]["body"] == single.json()   # trimmed to the plan the same way
    assert set(parts) == {"peers", "ratios", "segments"}
    await c.aclose()


async def test_a_section_not_stored_is_missing_and_nothing_is_built(app):  # noqa: F811
    c = new_client(app)
    r = await c.get("/api/batch/stocks/NOSUCHCO1/sections", params={"names": "financials,events"})
    assert r.status_code == 200 and r.json()["sections"] == {"events": {"status": "missing"}, "financials": {"status": "missing"}}
    assert r.headers["cache-control"].startswith("public")      # nothing private in it; "missing" changes the validator once the section is stored
    await c.aclose()


async def test_bad_asks_are_refused(app):  # noqa: F811
    c = new_client(app)
    for names in ("", ",", "summary", "financials,price", "financials,stats", "ownership-insights"):
        assert (await c.get("/api/batch/stocks/RELIANCE/sections", params={"names": names})).status_code == 404, names
    assert (await c.get("/api/batch/stocks/RELI%20ANCE/sections", params={"names": "financials"})).status_code == 400
    assert (await c.get("/api/batch/stocks/RELIANCE/sections", params={"names": "financials", "statement": "x"})).status_code == 400
    assert (await c.get("/api/batch/stocks/RELIANCE/sections", params={"names": "a" * 201})).status_code == 422
    await c.aclose()


def test_the_page_groups_the_sections_the_way_the_server_caches_them():
    """frontend/src/lib/api.ts asks for the public sections and the plan's sections in separate calls, so the public answer stays shareable."""
    src = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "api.ts").read_text()
    batched = json.loads("[" + src.split("export const BATCHED_SECTIONS = [", 1)[1].split("]", 1)[0] + "]")
    plan = json.loads("[" + src.split("export const PLAN_SECTIONS = new Set<string>([", 1)[1].split("]", 1)[0] + "]")
    assert sorted(batched) == sorted(section_batch.BATCHABLE)
    assert set(plan) == {n for n in batched if varies_by_plan(n) or n == "peers"}
