"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B6): with no model, "why did <a company or group> move today" (NEW-03)
and "what did <a regulator> change at its latest meeting" (NEW-10) are answered from the Global Desk's stored stories: each quoted as its
outlet's headline, with when and its links; a reason only ever the headline's own, never inferred; no story naming it said so by name; a desk
that could not be read is never "no story"."""
from __future__ import annotations

from finlit.ask import ladder
from test_ask_563 import Gw

NEW_03 = "Why did Adani group stocks fall sharply today?"
NEW_10 = "What did SEBI change at its latest board meeting?"
STORY = {"id": 4182, "title": "Adani group shares slide after US court filing", "lead": {"outlet": "Reuters", "url": "https://www.reuters.com/x"},
         "outletsText": "Reported by 6 outlets since 10:05 IST", "firstSeenText": "10:05 IST, 23 Dec", "official": False}
SEBI = {"id": 4190, "title": "SEBI board approves changes to F&O position limits", "lead": {"outlet": "Business Standard", "url": "https://bs.example/y"},
        "outletsText": "Reported by 4 outlets", "firstSeenText": "21 Dec", "official": True, "officialSource": "SEBI press release"}


def desk(*stories):
    return Gw({"/api/world/stories": {"stories": list(stories), "total": len(stories), "asOf": "2026-12-23T10:30:00+05:30"},
               "/api/learn/pieces": {"pieces": []}})


def test_what_the_desk_is_asked_and_what_it_is_not():
    assert ladder.news_ask(NEW_03) == {"words": "Adani", "hours": 24, "who": "Adani group"}
    assert ladder.news_ask(NEW_10) == {"words": "SEBI", "hours": 72, "who": "SEBI"}
    for q in ("Why is the stock market falling today?", "Why did Maruti's margins fall this quarter?", "What RBI rules changed in 2026?",
              "What is the RBI repo rate now, and when did it last change?", "Why did Japanese stocks rally, and what are the reforms?",
              "A news site says this company won a ₹5,000 crore order. Is it in the exchange filing?"):
        assert ladder.news_ask(q) is None, q


async def test_new_03_quotes_each_story_as_its_outlets_headline_with_when_and_links():
    got = await ladder.no_model(desk(STORY), NEW_03, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"]
    assert ("- FinLit's Global Desk stories naming Adani group in the last 24 hours, as their outlets headlined them; the reason is only what a "
            "headline itself says, never added by FinLit:") in got["text"]
    assert ('- Reuters: "Adani group shares slide after US court filing", first reported 10:05 IST, 23 Dec, Reported by 6 outlets since 10:05 IST '
            "(finlitventures.com/world/story/4182; https://www.reuters.com/x).") in got["text"]


def test_new_10_names_the_official_release_and_no_story_is_said_by_name():
    lines = ladder.news_lines(ladder.news_ask(NEW_10), {"stories": [ladder_row(SEBI)]})
    assert lines[1] == ('- Business Standard: "SEBI board approves changes to F&O position limits", first reported 21 Dec, Reported by 4 outlets, '
                        "official release: SEBI press release (finlitventures.com/world/story/4190; https://bs.example/y).")
    assert ladder.news_lines(ladder.news_ask(NEW_10), {"stories": []}) == [
        "- FinLit's Global Desk holds no story naming SEBI in the last 72 hours, so no reason is given; nothing is guessed (finlitventures.com/world)."]


def ladder_row(s):
    from finlit.ask.world import story_row
    return story_row(s)


async def test_an_empty_desk_says_no_story_and_an_unread_desk_never_does():
    got = await ladder.no_model(desk(), NEW_03, intro=ladder.DATA_INTRO_NO_MODEL)
    assert "FinLit's Global Desk holds no story naming Adani group in the last 24 hours" in got["text"], got["text"]
    unread = await ladder.no_model(Gw({"/api/learn/pieces": {"pieces": []}}), NEW_03, intro=ladder.DATA_INTRO_NO_MODEL)
    assert "holds no story" not in unread["text"]
    # B7's dry run (the coordinator's (D)): a desk that could not be read is said honestly, as not read right now
    assert unread["rung"] == "have" and unread["text"].startswith(
        "FinLit could not read its Global Desk right now, so no story is given; nothing is guessed. Ask again in a few minutes."), unread["text"]
    assert got["rung"] == "have" and got["text"].startswith("FinLit's Global Desk holds no story naming Adani group")      # empty: the same
