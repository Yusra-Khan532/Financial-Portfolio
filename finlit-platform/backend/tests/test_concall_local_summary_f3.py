"""OWN-AI (NO-API.md F3, the owner's decision of 22 Dec 2026: no outside API key; FinLit relies on its own AI): a concall summary asked with no
outside key (or with the concall summary in local mode) answered 503 "AI summaries are not switched on yet". It is now written by FinLit's own rules
(ask/articles_local.py) from the company's own sentences, each point checked on its page, under the same headings, never counted against the
member's summaries and never stored (so a model's summary can still be written once a key is back)."""

import dataclasses

import pytest

from finlit.concall import api as A
from test_auth import app, new_client, signed_in  # noqa: E402,F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)
from test_concall_466 import LINK, _ready

PAGES = [
    "Good evening. Revenue grew 12% to Rs 2,450 crore this quarter, led by strong demand in the retail business. "
    "Management said the quarter was about volume growth and new customers across all regions of the country.",
    "Our EBITDA margin improved to 18.4% as raw material costs eased and we passed on price increases to customers in October. "
    "We expect revenue growth of 15% for the full year, and our outlook for the second half remains positive on demand.",
    "Capex for the year will be Rs 600 crore, mostly for the new plant in Gujarat, which adds 20% capacity by March. "
    "The key risk we see is a slowdown in rural demand and higher competition in the premium segment this year.",
]


def test_the_local_summary_has_headings_and_page_cited_points_from_the_file():
    text = A.local_summary("transcript", PAGES)
    heads = [ln for ln in text.splitlines() if ln.startswith("## ")]
    points = [ln for ln in text.splitlines() if ln.startswith("- ")]
    assert len(heads) >= 2 and points
    for ln in points:
        refs = A._refs(ln)
        assert refs and all(1 <= r <= len(PAGES) for r in refs)
        body = A.PAGE_REF.sub("", ln)[2:].strip()
        assert body in " ".join(" ".join(p.split()) for p in PAGES)      # the company's own sentence, word for word
    assert A.is_sectioned(text)


def test_a_file_with_too_little_to_check_gives_no_local_summary():
    assert A.local_summary("transcript", ["Thank you all for joining.", ""]) == ""
    assert A.local_summary("presentation", []) == ""


def test_a_stored_local_article_is_used_as_it_was_checked():
    art = {"sections": {"overview": [{"point": "Revenue grew 12% to Rs 2,450 crore this quarter.", "page": 1}],
                        "risks": [{"point": "The key risk is a slowdown in rural demand.", "page": 3}]}}
    text = A.local_summary("transcript", [], article=art)
    assert "## Overview" in text and "## Risks and challenges management named" in text
    assert "- Revenue grew 12% to Rs 2,450 crore this quarter. (p. 1)" in text


@pytest.mark.integration
async def test_no_key_serves_the_local_summary_free_and_never_a_503(app, monkeypatch):
    await _ready(app, monkeypatch)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    from finlit.ask import pages as P

    async def pages(*a, **k):
        return PAGES, None
    monkeypatch.setattr(P, "_read_pages", pages)

    async def never(*a, **k):
        raise AssertionError("no model is called with no key")
    monkeypatch.setattr(A, "_write_summary", never)
    gold = await signed_in(app, "f3local@example.com", plan="gold")
    r = await gold.post("/api/concalls/summary", json={"link": LINK})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["local"] is True and A.is_sectioned(body["text"]) and "no AI model wrote" in body["note"]
    from finlit.ask import quota
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = $1", "f3local@example.com")
        assert await conn.fetchval("SELECT count(*) FROM concall_summaries WHERE link = $1", LINK) == 0      # not stored: a model can write it later
    assert await quota.used(app.state.store.pool, uid, quota.month_of(), "summary") == 0                 # not counted


@pytest.mark.integration
async def test_local_mode_with_a_key_serves_the_local_summary_too(app, monkeypatch):
    await _ready(app, monkeypatch)
    from finlit import ai_modes
    from finlit.ask import pages as P

    async def pages(*a, **k):
        return PAGES, None
    monkeypatch.setattr(P, "_read_pages", pages)

    async def never(*a, **k):
        raise AssertionError("no model is called in local mode")
    monkeypatch.setattr(A, "_write_summary", never)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO ai_feature_modes (feature, mode) VALUES ('concall_summary', 'local') "
                           "ON CONFLICT (feature) DO UPDATE SET mode = EXCLUDED.mode")
    try:
        await ai_modes.load(app.state.store.pool, force=True)
        gold = await signed_in(app, "f3mode@example.com", plan="gold")
        r = await gold.post("/api/concalls/summary", json={"link": LINK})
        assert r.status_code == 200 and r.json()["local"] is True
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ai_feature_modes WHERE feature = 'concall_summary'")
        await ai_modes.load(app.state.store.pool, force=True)


@pytest.mark.integration
async def test_no_key_and_nothing_checkable_says_why_without_a_503(app, monkeypatch):
    await _ready(app, monkeypatch)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    from finlit.ask import pages as P

    async def pages(*a, **k):
        return ["Thank you all for joining the call today and good evening."], None
    monkeypatch.setattr(P, "_read_pages", pages)
    gold = await signed_in(app, "f3thin@example.com", plan="gold")
    r = await gold.post("/api/concalls/summary", json={"link": LINK})
    assert r.status_code == 422 and r.json()["detail"]["status"] == "too_thin"
