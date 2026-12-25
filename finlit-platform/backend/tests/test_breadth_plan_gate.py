"""TRD-03's breadth card without the old page's UI switch (B3, 23 Dec 2026, the coordinator): `p2_breadth` gates only the OLD Sector Pulse page's
breadth block; the pages' header and Today card already read breadth whatever it says (sector_api._pages_extra: the approved design). So the card
reads the counts from the same store (breadth.payload), behind the same plan gate as Sector Pulse (Gold, Platinum, administrators:
sector_api.opens_sectors, the rule of sector_api._locked): a Gold member gets the card with the switch OFF, a Free member gets the gate's answer,
and before the first count the card says so. A caller that passes no access (B7's route path) is unchanged."""
from __future__ import annotations

import pytest

from finlit import breadth, sector_api
from finlit.ask import cards
from test_ask_technicals_card import BREADTH

TRD_03 = "Which stocks crossed above their 200-day moving average today?"


class _Ctx:
    def __init__(self, plan, authed=True, role="member"):
        self.plan, self.authed, self.role = plan, authed, role


def test_the_sector_gate_is_one_rule():
    assert sector_api.opens_sectors(_Ctx("gold"))              # ctx.plan is the tier: Gold and Platinum members both carry "gold"
    assert not sector_api.opens_sectors(_Ctx("silver")) and not sector_api.opens_sectors(_Ctx("basic"))
    assert not sector_api.opens_sectors(_Ctx("gold", authed=False))
    assert sector_api.opens_sectors(_Ctx("basic", role="admin"))              # an administrator sees every plan's features


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis = _Redis()


class _NoRoute:
    """The breadth route must not be asked: the card reads the store (a route answer would be the switch's "hidden")."""
    paths: list = []

    async def json(self, path, params=None, **k):
        self.paths.append(path)
        if path == "/api/stocks/search-index":
            return {"rows": []}
        return {"available": False, "status": "hidden"}


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")


async def test_a_gold_member_gets_the_card_with_the_switch_off(cards_on, monkeypatch):
    async def payload(store):
        return {k: v for k, v in BREADTH.items() if k != "available"}
    monkeypatch.setattr(breadth, "payload", payload)
    gw = _NoRoute()
    c = await cards.card_for(_Store(), gw, TRD_03, ["paid"], sector_ok=True)
    assert c["kind"] == "breadth" and c["text"].startswith("On 21 Dec 2026, 640 of the 1,152 stocks")
    assert "/api/sectors/breadth" not in gw.paths


async def test_a_free_member_gets_the_gates_answer(cards_on, monkeypatch):
    async def payload(store):
        raise AssertionError("the counts are never read for a plan without Sector Pulse")
    monkeypatch.setattr(breadth, "payload", payload)
    c = await cards.card_for(_Store(), _NoRoute(), TRD_03, ["free"], sector_ok=False)
    assert c["kind"] == "breadth_gate" and c["text"] == (
        "Market breadth (how many stocks closed above their 200-day average) is part of Sector Pulse. "
        f"{sector_api.PLAN_REQUIRED['detail']} [FinLit plans]")
    assert c["pages"] == [{"to": "/plans", "label": "See the plans"}]


async def test_before_the_first_count_there_is_no_card(cards_on, monkeypatch):
    # B7's dry run 2 (23 Dec 2026): "not counted yet" as a card grades a fail (no figure); with no count the ladder goes on to the written
    # answer's honest "not held" instead (graded a gap), so the breadth card gives nothing
    async def payload(store):
        return None
    monkeypatch.setattr(breadth, "payload", payload)
    assert await cards.breadth_card_gated(_Store(), True, True) is None
    assert await cards.live_card(_NoRoute(), TRD_03, _Store(), True) is None


async def test_no_access_passed_keeps_the_route_path(cards_on):
    gw = _NoRoute()
    gw.paths = []
    assert await cards.live_card(gw, TRD_03) is None                 # the route's "hidden" answer: no card, as before
    assert gw.paths == ["/api/sectors/breadth"]                      # B7's path, unchanged when the caller passes no access
