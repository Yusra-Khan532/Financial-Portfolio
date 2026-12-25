"""OWN-AI B15 (the coordinator's queue, 23 Dec 2026): with no model, how one world driver reaches Indian companies (CMD-17 monsoon, NEW-08 US
tariffs, XIM-18 EU CBAM) is read from the Global Desk's reviewed driver library, and what moved overnight (NEW-02) from the pre-open brief;
described with sources, an exposure map, never a forecast or a call on how India opens."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from finlit.ask.world import CLOSED
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_world_channels import _desk, _reset

TARIFF = "What does the new US tariff announcement mean for Indian exporters?"
CBAM = "What does the EU's carbon border tax (CBAM) mean for Indian steel exporters?"


@pytest.mark.parametrize("q, want", [
    ("How will the monsoon affect food inflation and rural demand?", {"kind": "driver", "code": "monsoon"}),
    (TARIFF, {"kind": "driver", "code": "us-tariffs"}), (CBAM, {"kind": "driver", "code": "eu-cbam"}),
    ("Which sectors does a strong dollar hurt?", {"kind": "driver", "code": "broad-dollar"}),
    ("What moved global markets overnight?", {"kind": "brief", "edition": "morning"}),
    ("How did the Nifty close today?", {"kind": "brief", "edition": "evening"}),
])
def test_one_driver_acting_on_indian_companies_or_the_brief_reads_the_global_desk(q, want):
    got = ladder.world_ask(q)
    assert {k: v for k, v in (got or {}).items() if k != "words"} == want


@pytest.mark.parametrize("q", ["How do interest-rate differences between India and the US affect the rupee?",      # CUR-19: the rupee is acted on
                               "How quickly do repo rate cuts reach home-loan and deposit rates?",                  # CBK-16: transmission
                               "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?",   # CMD-04: a sized move
                               "How would a 25% tariff affect Indian exporters of auto parts?",                     # XIM-15: a hypothetical
                               "What tariff does the US charge on Indian textiles now?",                            # XIM-13: a rate not held
                               "How do crude and the rupee affect paint makers?", "Should I buy oil stocks as crude falls?",
                               "What is the monsoon?"])
def test_a_driver_acted_on_transmission_a_sized_move_a_hypothetical_two_drivers_advice_or_no_impact_does_not(q):
    assert ladder.world_ask(q) is None


def card(rules, **kw):
    return {"driver": {"code": "us-tariffs", "name": "US tariffs", "what": "Tariffs and trade measures announced by the United States.",
                       "reading": kw.get("reading"), "reviewedBy": "FinLit team", "reviewedAt": "2026-12-07T06:30:00+00:00",
                       "note": "Services such as IT are not tariffed.",
                       "sources": [{"title": "Office of the United States Trade Representative", "publisher": "USTR"}],
                       "channels": [{"name": "Export demand", "rules": rules}]}}


def rule(name, line, strength="moderate", sector="Consumer Durables", effect="Headwind", why="The US is a main market."):
    return {"name": name, "sector": sector, "line": line, "effectLabel": effect, "strength": strength,
            "strengthLabel": {"strong": "Direct link", "moderate": "Moderate link", "weak": "Indirect link"}[strength], "why": why}


def test_the_card_puts_the_rules_the_question_names_first_then_strong_links_and_says_exposure_not_forecast():
    rules = [rule("Seafood", "When the United States raises tariffs on Indian goods, companies in Seafood tend to see fewer US orders.", "weak", "Fast Moving Consumer Goods"),
             rule("Gems, Jewellery And Watches", "When the United States raises tariffs on Indian goods, companies in Gems tend to see fewer US orders.", "strong"),
             rule("Garments & Apparels", "When the United States raises tariffs on Indian goods, companies in Garments tend to lose price edge.", "weak", "Textiles")]
    ask_ = ladder.world_ask("How do US tariffs affect Indian textiles exporters?")
    got = ladder.world_lines(ask_, card(rules, reading={"latest": 50, "unit": "% on most goods", "source": "USTR"}))
    assert got[0] == ("- How US tariffs reaches Indian companies, from FinLit's driver library, reviewed by FinLit team on 2026-12-07: channel rules, "
                      "an exposure map, not a forecast (finlitventures.com/world/drivers/us-tariffs):")
    assert got[1] == "- What it is: Tariffs and trade measures announced by the United States."
    assert got[2] == "- Latest reading: 50 % on most goods (USTR)."
    assert got[3].startswith("- When the United States raises tariffs on Indian goods, companies in Garments")            # textiles named: first
    assert got[4].startswith("- When the United States raises tariffs on Indian goods, companies in Gems") and "(Headwind, Direct link; Export demand)" in got[4]
    assert got[5].startswith("- When the United States raises tariffs on Indian goods, companies in Seafood")
    assert got[-2] == "- Note from the library: Services such as IT are not tariffed." and got[-1].startswith("- Sources: Office of the United States")
    assert not any(w in " ".join(got).lower() for w in ("will fall", "will rise", "should", "buy"))


def test_the_brief_gives_its_headlines_with_sources_and_the_desk_closed_nothing_stored_or_a_failed_read_is_said():
    ask_ = ladder.world_ask("What moved global markets overnight?")
    brief = {"day": "2026-12-23", "edition": "morning", "editionName": "Pre-open brief", "label": "Automated brief",
             "headlines": [{"title": "Overnight in New York", "text": "The S&P 500 closed 0.4% higher", "source": "S&P Dow Jones Indices, 22 Dec"},
                           {"title": "Oil", "text": "Brent settled at US$84.2 a barrel.", "source": "ICE"}]}
    got = ladder.world_lines(ask_, brief)
    assert got[0].startswith("- FinLit's Pre-open brief for 2026-12-23, built from FinLit's own figures (Automated brief); it describes what happened, "
                             "not how India will open or trade")
    assert got[1:] == ["- Overnight in New York: The S&P 500 closed 0.4% higher. (S&P Dow Jones Indices, 22 Dec)",
                       "- Oil: Brent settled at US$84.2 a barrel. (ICE)"]
    closed = ladder.world_lines(ask_, None, CLOSED)
    empty = ladder.world_lines(ask_, {"empty": True, "why": "No brief is stored yet"})
    failed = ladder.world_lines(ask_, None)
    nodriver = ladder.world_lines({"kind": "driver", "code": "nope", "words": []}, {})
    assert closed == [f"- {CLOSED} (finlitventures.com/world)"]
    assert empty == ["- FinLit's Global Desk holds no pre-open brief yet; nothing is guessed (finlitventures.com/world/brief)."]
    assert all(ladder._NOT_HELD_LINE.match(x) for x in closed + empty + failed + nodriver)                  # the uncounted honest reply


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_asking_what_cbam_means_for_steel_exporters_gets_the_librarys_steel_rule_first(app, ingested):  # noqa: F811
    await _reset(app.state.store.pool)
    await _desk(app, True)
    try:
        m = await signed_in(app, "world-gold@example.com", plan="gold")
        r, ev = await ask(m, CBAM)
        text = "".join(d["text"] for e, d in ev if e == "text")
        assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
        assert "- How EU CBAM reaches Indian companies, from FinLit's driver library" in text and "an exposure map, not a forecast" in text, text[:2000]
        lines = [x for x in text.split("\n") if x.startswith("- When ")]
        assert lines and "steel" in lines[0].lower(), lines[:3]                                          # the industry the question names, first
        r2, ev2 = await ask(m, "What does the new US tariff announcement mean for Indian exporters?")
        t2 = "".join(d["text"] for e, d in ev2 if e == "text")
        assert "companies in Gems, Jewellery And Watches tend to see fewer US orders" in t2, t2[:2000]
        await _desk(app, False)
        r3, ev3 = await ask(m, CBAM)            # the desk closed: said in the desk's words, nothing from the library; what FinLit Learn holds on
        t3 = "".join(d["text"] for e, d in ev3 if e == "text")      # the question (its Ferrous Metals doc on CBAM) stands as it would without the desk
        assert r3.status_code == 200 and CLOSED in t3 and "driver library" not in t3 and "- When " not in t3, t3[:1500]
    finally:
        await _desk(app, False)
