"""Task #915: the live audit's own false alarms (22 Dec 2026). Sentences a person has read and one moved address that is kept out of search on purpose
are no longer listed; the same verbs in any other sentence, and any other such move, still are."""
import asyncio
import importlib.util
from pathlib import Path

import pytest

from test_seo_pipeline import REDIRECT_TO_PRIVATE_OK

spec = importlib.util.spec_from_file_location("seo_audit", Path(__file__).parents[1] / "scripts" / "seo_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def verbs(text: str) -> list:
    return audit.VERBS.findall(audit.READ_OK.sub(" ", audit.ADVICE_OK.sub(" ", text)))


@pytest.mark.parametrize("text", [
    "Can I still sell my gold fund of funds units? Yes.",
    "the bank sells bonds to the RBI and agrees to buy them back the next day",
    "listed dealer chains, which buy vehicles from makers and sell and service them for buyers",
    "covers the companies that design, build and sell finished vehicles in India: cars",
    "Makers of the packs that hold food, medicines, cosmetics and goods: films",
])
def test_a_sentence_a_person_has_read_is_not_listed_again(text):
    assert verbs(text) == []


@pytest.mark.parametrize("text", ["You should sell your units now.", "Buy bonds before the RBI meets.", "Hold this company for five years.",
                                  "Sell finished vehicles makers and buy tyre makers."])
def test_the_same_verbs_in_any_other_sentence_still_are(text):
    assert verbs(text)


def test_a_move_to_a_page_out_of_search_is_accepted_only_where_it_was_decided():
    assert {k.strip("/") for k in audit.MOVED_NOINDEX_OK} <= set(REDIRECT_TO_PRIVATE_OK) and all(audit.MOVED_NOINDEX_OK.values())


class Site:
    """Stands in for httpx.AsyncClient: counts the requests that are open at the same time."""
    open = most = 0

    async def get(self, url, **_):
        self.open += 1
        self.most = max(self.most, self.open)
        await asyncio.sleep(0.01)
        self.open -= 1
        return url


def test_one_request_at_a_time_with_a_pause_unless_asked_otherwise(monkeypatch):
    async def ask(a):
        site = Site()
        await asyncio.gather(*(a.get(site, f"/{n}") for n in range(6)))
        return site.most

    slept, real = [], asyncio.sleep
    monkeypatch.setattr(audit.asyncio, "sleep", lambda s: slept.append(s) or real(min(s, 0.01)))
    assert asyncio.run(ask(audit.Audit("http://x", 2, 12))) == 1
    assert slept.count(2.0) == 6
    assert asyncio.run(ask(audit.Audit("http://x", 2, 12, at_once=4, pause=0))) == 4
