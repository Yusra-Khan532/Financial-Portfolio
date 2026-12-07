"""Task #572 (the Sources page's new structure): every fallback group in the register has a plain topic name and an area (world/topics.py), and the
public answer carries the topics, the areas and each source's topic and place in its backup chain."""
import pytest

from finlit.world import api as wapi
from finlit.world import register, topics
from finlit.wording import problems as wording_check
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)


def test_every_group_in_the_register_has_a_topic_name_and_an_area():
    groups = {s["group"] for s in register.seed()}
    missing = sorted(groups - set(topics.TOPICS))
    assert missing == [], f"name these groups in world/topics.py: {missing}"
    assert sorted(set(topics.TOPICS) - groups) == []                              # no name left behind for a group that is gone
    assert {a for a, _, _ in topics.TOPICS.values()} == set(topics.AREA_IDS)       # every area has a topic; no unknown area
    names = [n for _, n, _ in topics.TOPICS.values()]
    assert len(names) == len(set(names))                                           # two topics never share a name


def test_topic_and_area_words_describe_never_advise():
    for grp, (_, name, line) in topics.TOPICS.items():
        assert name and line and not line.endswith("."), grp
        assert wording_check(f"{name}. {line}") == [], grp
    for _, name, line in topics.AREAS:
        assert wording_check(f"{name}. {line}") == [], name


def test_topics_in_area_order_with_sources_by_priority():
    rows = [dict(grp="rates-us", id="b", name="B", priority=2), dict(grp="rates-us", id="a", name="A", priority=1),
            dict(grp="wire-in-rbi", id="r", name="R", priority=1)]
    t = topics.topics(rows, {"rates-us": "a"})
    assert [x["id"] for x in t] == ["wire-in-rbi", "rates-us"]                     # official announcements come before interest rates
    assert t[1] == {"id": "rates-us", "name": "US 2-year and 10-year yields", "line": "US government bond yields", "area": "rates",
                    "serving": "a", "sources": ["a", "b"]}
    assert t[0]["serving"] is None
    assert topics.topic("no-such-group") == ("scenes", "no-such-group", "")


@pytest.mark.asyncio
async def test_the_public_answer_carries_topics_and_areas(app, anon):  # noqa: F811
    pool = app.state.store.pool
    await register.sync(pool)
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO world_groups(grp, serving, serving_since, checked_at) VALUES ('rates-us', 'fed-h15', now(), now()) "
                           "ON CONFLICT (grp) DO UPDATE SET serving = 'fed-h15'")
    await app.state.store.redis.delete(wapi.CACHE_KEY)
    try:
        b = (await anon.get("/api/world/sources")).json()
        assert [a["id"] for a in b["areas"]] == topics.AREA_IDS
        by = {t["id"]: t for t in b["topics"]}
        assert set(by) == {s["topic"] for s in b["sources"]}
        assert sum(len(t["sources"]) for t in b["topics"]) == b["count"]          # every source in exactly one topic
        assert by["rates-us"]["serving"] == "fed-h15" and by["rates-us"]["sources"][:2] == ["fed-h15", "treasury-yield-curve"]
        assert by["rates-us"]["name"] == "US 2-year and 10-year yields" and by["rates-us"]["area"] == "rates"
        src = {s["id"]: s for s in b["sources"]}
        assert src["fed-h15"]["topic"] == "rates-us" and src["fed-h15"]["priority"] == 1 and src["fed-h15"]["inUse"] is True
        assert src["treasury-yield-curve"]["priority"] == 2 and src["treasury-yield-curve"]["inUse"] is False
    finally:
        async with pool.acquire() as conn:
            await conn.execute("DELETE FROM world_groups WHERE grp = 'rates-us'")
        await app.state.store.redis.delete(wapi.CACHE_KEY)


def test_the_seed_fallback_also_carries_topics():
    rows = wapi._seed_rows()
    t = topics.topics(rows, {})
    assert len(t) == len({r["grp"] for r in rows}) and all(x["name"] != x["id"] for x in t)
