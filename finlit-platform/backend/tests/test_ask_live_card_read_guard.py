"""B3's pass of the 130 answer-check prompts on main 3bfdd6b3 (23 Dec 2026): MKT-17 ("How much did foreign investors (FIIs) buy or sell this
month?") raised ToolError out of card_for when the flows route did not answer: live_card's reads had no guard, so every card rung after it
(gold against the Nifty, results, value, KPI, profile, IPO, library) was skipped. A live card whose route does not answer is now no card, and
the ladder goes on, as the page figures card already does."""
import pytest

from finlit.ask import cards
from finlit.mcp.gateway import ToolError


class DownGW:
    """Every route fails as the member gateway does when a route does not answer."""
    async def json(self, path, params=None, **k):
        raise ToolError(f"{k.get('subject', 'That')} could not be read just now.")


@pytest.mark.parametrize("q", [
    "How much did foreign investors (FIIs) buy or sell this month?",           # flows (MKT-17)
    "How far is the Nifty from its all-time high?",                            # an index against its high
    "What is India's CPI inflation now?",                                      # the India economy page
])
async def test_a_live_card_whose_route_does_not_answer_is_no_card_never_an_error(q):
    assert await cards.live_card(DownGW(), q) is None


async def test_the_flows_card_still_answers_when_the_route_does():
    from test_ask_flows_card import FLOWS

    class GW:
        async def json(self, path, params=None, **k):
            return FLOWS
    got = await cards.live_card(GW(), "How much did foreign investors (FIIs) buy or sell this month?")
    assert got is not None and got["kind"] == "flows"
