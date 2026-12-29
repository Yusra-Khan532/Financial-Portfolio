"""P3 (24 Dec 2026): the answer cards in the qualitative shape (ask/shapedcards.py), with ASK_EXPLAIN on, the one switch B7's composer uses
too. Off, every card is exactly as before. On, a Glossary definition, the market breadth card (MKT-13 and the 200-day count) and a group's
revenue growth (M6-10) lead with their answer, say what it means, give context with sources and bring two or three follow-ups that FinLit
answers; a card whose parts do not explain stays as it was; kept cards of one shape are never served in the other."""
from __future__ import annotations

import pytest

from finlit.ask import answershape as A, cards, groupresults as GR, shapedcards as S
from test_ask_technicals_card import BREADTH
import test_group_results_m610 as T


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)


def _explains(card, q=""):
    assert card is not None
    assert A.problems(card["text"], card.get("followups"), q) == [], card["text"]
    assert card["parts"]["meaning"] and 2 <= len(card["followups"]) <= 3


def test_off_every_card_is_as_before(off):
    for c in (cards.glossary_card("What is P/E?"), cards.breadth_card_of(BREADTH, False, True), cards.breadth_card_of(BREADTH, False),
              GR.card(T.ROWS, T.IT, "IT companies", T.QUARTER)):
        assert "followups" not in c and "parts" not in c and "1. What it means" not in c["text"]
    assert cards.version() == cards.VERSION


def test_on_a_definition_explains(on):
    c = cards.glossary_card("What is P/E?")
    _explains(c, "What is P/E?")
    assert c["text"].startswith("Price-to-earnings ratio (P/E): Share price divided by earnings per share")
    assert c["followups"] == ["What is EPS?", "How is P/E worked out?"] and c["kind"] == "define" and c["term"]


@pytest.mark.parametrize("q", ["How is P/E worked out?", "How is ROE calculated?", "How is the current ratio computed?"])
def test_the_formula_follow_up_is_a_definition_card(q, off):
    assert cards.define_term(q) is not None, q


def test_on_the_advance_decline_card_explains(on):
    c = cards.breadth_card_of(BREADTH, False, True)
    _explains(c, "What was today's advance-decline ratio?")
    assert c["text"].split("\n")[0].startswith("On 21 Dec 2026, 700 stocks rose and 450 fell: an advance-decline ratio of 1.56")
    assert "More stocks rose than fell" in c["parts"]["meaning"][0]
    assert all(cards.breadth_ask(q) for q in c["followups"])                      # every follow-up is a breadth question FinLit answers


def test_on_the_200_day_card_explains(on):
    c = cards.breadth_card_of(BREADTH, False)
    _explains(c, "How many stocks are above their 200-day average?")
    assert c["parts"]["meaning"][0].startswith("More than half of the stocks counted") and "higher than the session before" in c["parts"]["meaning"][0]
    assert all(cards.breadth_ask(q) for q in c["followups"])


def test_on_which_stocks_crossed_keeps_its_lines(on):
    c = cards.breadth_card_of(BREADTH, True)
    assert "followups" not in c and "FinLit's breadth counts do not name the stocks" in c["text"]


def test_more_fell_and_an_even_day_are_worded_by_direction(on):
    for rose, fell, word in ((300, 800, "More stocks fell than rose"), (500, 500, "As many stocks rose as fell")):
        b = dict(BREADTH, days=BREADTH["days"][:-1] + [dict(BREADTH["days"][-1], rose=rose, fell=fell)])
        c = cards.breadth_card_of(b, False, True)
        assert word in c["parts"]["meaning"][0], word


def test_on_a_groups_growth_explains(on):
    c = GR.card(T.ROWS, T.IT, "IT companies", T.QUARTER)
    _explains(c, T.M6_10)
    assert c["text"].startswith("Coforge Ltd grew revenue fastest among the IT companies that have declared Q2 FY27 (Jul to Sep 2026): +31.2%")
    assert c["parts"]["meaning"] == ["6 of the 8 grew, 2 of them by 10% or more, while 2 sold less than a year earlier."]
    assert any(x.startswith("Shrank: Wipro Ltd -1.3%, Mphasis Ltd -0.4%.") for x in c["parts"]["context"])


def test_none_shrank_and_none_grew(on):
    up = [dict(r, revenueYoY=abs(r["revenueYoY"])) for r in T.ROWS]
    assert "and none sold less than a year earlier" in GR.card(up, T.IT, "IT companies", T.QUARTER)["parts"]["meaning"][0]
    down = [dict(r, revenueYoY=-abs(r["revenueYoY"]) - 0.1) for r in T.ROWS]
    c = GR.card(down, T.IT, "IT companies", T.QUARTER)
    assert c["text"].startswith("None of the 8 IT companies that have declared Q2 FY27 (Jul to Sep 2026) grew revenue on a year earlier")


def test_parts_that_do_not_explain_leave_the_card_as_it_was(on):
    card = {"kind": "x", "text": "as before"}
    assert S.shaped(card, A.Parts(lead="A bare line with no source."), "") is card
    assert S.shaped(card, None, "") is card and S.shaped(None, A.Parts(lead="x"), "") is None
    assert S.shaped(card, A.Parts(lead="L [s t u]", meaning=["a", "b", "c"]), "") is card          # a writer's slip: render refuses it


def test_every_glossary_definition_is_shaped_or_left_as_it_was_and_no_follow_up_asks_for_advice(on):
    idx = cards.glossary_index()
    entries = list({id(v): v for v in idx.values()}.values())
    shaped = 0
    for t in entries:
        c = cards.define_card(t)
        if "followups" in c:
            shaped += 1
            assert A.problems(c["text"], c["followups"], "") == [], t.get("term")
            assert A.followup_problems("", c["followups"]) == [], (t.get("term"), c["followups"])
        else:
            assert "1. What it means" not in c["text"]
    assert shaped >= 0.8 * len(entries), (shaped, len(entries))


def test_kept_cards_of_one_shape_are_never_served_in_the_other(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    plain = cards.version()
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert cards.version() == plain + "s"


def test_the_card_routes_send_the_follow_ups():
    import pathlib
    root = pathlib.Path(cards.__file__).resolve().parent
    assert '"followups": list(card["followups"])' in (root / "opencards.py").read_text(encoding="utf-8")
    assert (root / "api.py").read_text(encoding="utf-8").count('"followups": list(cd["followups"])') == 2


async def test_on_one_companys_one_measure_explains(on):
    from test_ask_cards_767 import FakeGateway, ratios, stock
    gw = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/TCS/ratios": ratios(pe=(17.99, "x", "As of 16 Dec 2026"))})
    rows = [await cards.company_figures(gw, "TCS", ["pe"])]
    c = cards.figures_card(rows, cards.Ask(["TCS"], ["pe"], False))
    _explains(c, "What is TCS's P/E?")
    assert c["text"].split("\n")[0] == ("Tata Consultancy Services Ltd's P/E is 17.99× (As of 16 Dec 2026). "
                                        "[FinLit company report, ratios · updated 17 Dec 2026]")
    assert c["parts"]["meaning"][0].startswith("P/E measures this: Share price divided by earnings per share")
    from finlit.ask import valuecards
    assert valuecards.asks_value(c["followups"][0]) == "peers" and cards.define_term(c["followups"][1]) is not None


async def test_off_and_several_measures_the_figures_card_is_as_before(off):
    from test_ask_cards_767 import FakeGateway, ratios, stock
    gw = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/TCS/ratios": ratios(pe=(17.99, "x", "As of 16 Dec 2026"))})
    rows = [await cards.company_figures(gw, "TCS", ["pe"])]
    assert "followups" not in cards.figures_card(rows, cards.Ask(["TCS"], ["pe"], False))


async def test_on_a_companys_latest_results_explain(on):
    from datetime import date
    from finlit.ask import companies, resultscard as RC
    from test_results_card import ART, FIN, Conn, Store, gw
    companies._cache.update(at=0.0, names=[], symbols=set())
    conn = Conn({"link": ART["link"], "filed": date(2026, 11, 7), "article": ART["article"], "pages": ART["pages"]})
    c = await RC.results_card(gw(), Store(conn), "What were the highlights of Tata Motors' latest quarterly results?")
    companies._cache.update(at=0.0, names=[], symbols=set())
    assert A.problems(c["text"], c["followups"], "") == [] and len(c["followups"]) == 2
    lines = c["text"].split("\n")
    assert lines[0] == "Tata Motors Ltd (TMCV): its latest quarterly results, Sep 2026 (ended 30 Sep 2026). [FinLit company report, quarterly results]"
    assert lines[1].startswith("- Revenue: ₹1.08 L Cr; ₹1.00 L Cr a year earlier (Sep 2025), up 8.0%")
    # a loss a year earlier: no change worked out, so "What it means" says why instead of guessing
    assert c["parts"]["missing"]["meaning"].startswith("No change on a year earlier is worked out here")
    assert c["parts"]["context"][0].startswith("“revenue from operations grew 8 per cent") and c["parts"]["context"][-1].startswith("“profit after tax of Rs 2,800 crore")
    up = {**FIN, "quarterly": {"pl": {**FIN["quarterly"]["pl"], "rows": {**FIN["quarterly"]["pl"]["rows"], "net_profit": [2000.0, 3000.0, 4000.0, 2600.0, 2800.0]}}}}
    assert RC.year_on_year(up) == {"revenue": pytest.approx(8.0), "net_profit": pytest.approx(40.0)}
    p = S.results_parts("Tata Motors Ltd", "TMCV", "Sep 2026", RC.figure_lines(up, False), [], RC.year_on_year(up))
    assert p.meaning == ["Revenue was up 8.0% and net profit up 40.0% on the same quarter a year earlier: both sales and profit were higher than a year earlier."]
    assert p.missing == {"context": "No checked words of this quarter's results filing are held yet."}


def test_results_lead_keeps_the_quarters_end_date():
    # M9 Q08 (24 Dec 2026): the plain card's "Quarter: Jun 2026 (ended 30 Jun 2026)" line was dropped by the shape, and its end date with it,
    # so a member asking what happened "in the last month" lost the one full date; the lead now carries it
    figs = ["- Quarter: Jun 2026 (ended 30 Jun 2026) [FinLit company report, quarterly results · consolidated]", "- Revenue: ₹1 Cr [s t u]"]
    p = S.results_parts("X Ltd", "X", "Jun 2026", figs, [], {"revenue": 1.0, "net_profit": 1.0})
    assert p.lead.startswith("X Ltd (X): its latest quarterly results, Jun 2026 (ended 30 Jun 2026). [FinLit")
    assert p.lead_points == ["Revenue: ₹1 Cr [s t u]"]
    assert A.problems(A.render(p), p.followups, "") == []
    assert S.results_parts("X Ltd", "X", "Jun 2026", figs[1:], [], {}).lead.startswith("X Ltd (X): its latest quarterly results, Jun 2026. [")


def test_results_meaning_follows_the_directions():
    for rev, npf, words in ((5.0, -3.0, "sales were higher than a year earlier but profit was lower"), (-5.0, 3.0, "sales were lower than a year earlier but profit was higher"),
                            (-5.0, -3.0, "both sales and profit were lower")):
        p = S.results_parts("X Ltd", "X", "Sep 2026", ["- Revenue: ₹1 Cr [s t u]"], [], {"revenue": rev, "net_profit": npf})
        assert words in p.meaning[0]


async def test_on_a_named_companys_holders_explain(on, monkeypatch):
    from finlit.ask import companies, pagecards as PG
    from test_page_cards import OWN, gw_for
    monkeypatch.setenv("ASK_CARDS", "on")
    companies._cache.update(at=0.0, names=[], symbols=set())
    c = await cards.holders_card(gw_for(**{"/api/stocks/RELIANCE/ownership": OWN}), "Have FIIs or mutual funds been buying Reliance Industries?")
    companies._cache.update(at=0.0, names=[], symbols=set())
    _explains(c, "Have FIIs or mutual funds been buying Reliance Industries?")
    lines = c["text"].split("\n")
    assert lines[0] == ("Reliance Industries Ltd (RELIANCE): what institutions hold, from its shareholding pattern for Jun 2026. "
                        "[FinLit shareholding pattern · Jun 2026 filing]")
    assert lines[1].startswith("- Foreign institutions (FII): 17.2% of the shares (Jun 2026), down 1.47 points from Mar 2026")
    assert c["parts"]["meaning"] == ["Foreign institutions own a smaller share than a year earlier; domestic institutions own a larger share than a year earlier."]
    assert c["parts"]["context"][0].startswith("Mutual funds are part of the domestic institutions")
    assert all(PG.asks_holders(q) for q in c["followups"])
    assert not any(w in c["text"].lower() for w in ("buying", "selling", "bullish", "bearish", "confidence"))     # describes shares owned, never why


def test_on_one_companys_kpi_explains(on):
    from finlit.ask import kpicards as KC
    from test_kpi_cards_868 import _block, _cell
    cells = [_cell("Q2 FY27", 34.1, "34.1%", quote="CASA ratio 34.1%"), _cell("Q1 FY27", 35.0, "35.0%", filed="2026-07-19", page=11),
             _cell("Q3 FY26", 36.2, "36.2%", filed="2026-01-17", page=10)]
    c = KC.card(_block(cells), ["casa"])
    _explains(c, "What is ZZ A Bank's CASA ratio?")
    assert c["text"].split("\n")[0] == "ZZ A Bank's CASA ratio was 34.1% in Q2 FY27. [Investor presentation, filed 18 Oct 2026, p.12]"
    assert c["parts"]["meaning"][0].startswith("CASA ratio measures this: Current and savings account deposits")
    assert c["parts"]["meaning"][1] == "The Q2 FY27 figure is lower than the Q1 FY27 figure (35.0%)."
    assert c["parts"]["context"][0] == "CASA ratio, Q1 FY27: 35.0% [Investor presentation, filed 19 Jul 2026, p.11]"
    assert KC.asks_kpi(c["followups"][0])


def test_off_the_kpi_card_is_as_before(off):
    from finlit.ask import kpicards as KC
    from test_kpi_cards_868 import _block, _cell
    assert "followups" not in KC.card(_block([_cell("Q2 FY27", 34.1, "34.1%")]), ["casa"])


def test_on_a_sectors_ipos_explain(on):
    from finlit.ask import ipocards as IC
    from test_ipo_cards_m625 import CLASSES, ITEMS, TODAY
    c = IC.card(ITEMS, "Capital Goods", 2026, CLASSES, TODAY, "2026-12-23")
    _explains(c, "Which capital goods companies listed through IPOs in 2026?")
    lines = c["text"].split("\n")
    assert lines[0] == "3 IPOs in Capital Goods listed in 2026, newest first, as of 23 Dec 2026. [FinLit IPO records, as of 23 Dec 2026]"
    assert lines[1].startswith("- ZZ Power Systems Ltd (ZZPOWER): listed 18 Sep 2026")
    assert c["parts"]["meaning"] == ["Of the 2 with a close since listing, 1 is above the issue price at the latest close and 1 below it."]
    assert c["parts"]["context"] == ["On listing day, 2 of the 3 with a listing price listed above the issue price and 1 below. [FinLit IPO records, as of 23 Dec 2026]"]
    assert c["followups"] == ["Which Capital Goods IPOs listed in 2025?", "What is issue price?"]
    assert cards.define_term(c["followups"][1]) is not None
    assert IC.asks_ipo(c["followups"][0], {"Capital Goods"}, 2026) == ("Capital Goods", 2025)


def test_on_no_ipo_found_keeps_its_plain_line(on):
    from finlit.ask import ipocards as IC
    from test_ipo_cards_m625 import CLASSES, ITEMS, TODAY
    c = IC.card(ITEMS, "Construction", 2026, CLASSES, TODAY, "2026-12-23")
    assert "followups" not in c and "hold no Construction IPO" in c["text"]


# ------------------------------------------------------------------ B7's review of the shaped define and breadth cards
@pytest.fixture
def tp_gloss(monkeypatch):
    from finlit.ask import companies
    from test_ask_glossary_define_guard import MB, ROWS, TP
    idx = dict(cards.glossary_index())
    for t in (TP, MB):
        for name in [t["term"], *t["aliases"]]:
            idx[cards._gkey(name)] = t
    monkeypatch.setattr(cards, "glossary_index", lambda: idx)
    names, symbols = companies.index_from(ROWS)
    monkeypatch.setitem(companies._cache, "names", names)
    monkeypatch.setitem(companies._cache, "symbols", symbols)
    return TP


def test_on_the_target_price_definition_is_shaped_and_still_judged_by_its_guard(on, tp_gloss):
    """The shaped text is what define_guard judges (reads_like_advice with the term); apart from the term's own name, every part passes the
    plain advice check, and the example (a company's target) stays out."""
    import re
    from finlit.ask import service
    c = cards.glossary_card("What is a target price?")
    assert c is not None and "followups" in c and "1. What it means" in c["text"]
    assert not service.reads_like_advice(c["text"], glossary_term="Target price")
    masked = service._DEFINE_ONLY_NAME.sub(" the term ", c["text"])
    assert not service.ADVICE.search(masked) and "ABC Ltd" not in c["text"] and "₹" not in c["text"]
    for part in c["parts"]["meaning"] + c["parts"]["context"]:
        assert not service.ADVICE.search(service._DEFINE_ONLY_NAME.sub(" the term ", part)), part
    from finlit.ask.advice import advice_intent
    assert "How is target price worked out?" not in c["followups"]          # the question gate refuses it, so it is never offered
    assert c["followups"] and all(advice_intent(q) is None for q in c["followups"])
    assert cards.define_term("How is target price worked out?")["id"] == "target-price"         # asked anyway, the words reach only its card


@pytest.mark.parametrize("q", ["How is Reliance's ROE calculated?", "How is TCS's P/E worked out?", "How is HDFC Bank's NIM computed?",
                               "How is Infosys's target price worked out?"])
def test_a_company_named_how_is_x_worked_out_is_never_a_definition(q, off):
    assert cards.define_term(q) is None, q


def test_on_a_single_session_says_nothing_of_a_session_before(on):
    one = dict(BREADTH, days=BREADTH["days"][-1:])
    c = cards.breadth_card_of(one, False)
    _explains(c, "How many stocks are above their 200-day average?")
    assert "session before" not in c["parts"]["meaning"][0] and "against" not in c["text"].split("\n")[0]


def test_an_entry_left_unshaped_is_byte_identical_with_the_switch_on_and_off(monkeypatch):
    """B7: every Glossary entry the shape leaves as it is (78 of 1,272 today: a lead figure with no date, judgement-only follow-ups, why/how
    words that trip ADVICE, one follow-up) gives the very same card with ASK_EXPLAIN on and off, so the switch never changes what the define
    guard sees for them."""
    idx = cards.glossary_index()
    entries = list({id(v): v for v in idx.values()}.values())
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    off_cards = {str(t.get("id")): cards.define_card(t) for t in entries}
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    left = 0
    for t in entries:
        on_card = cards.define_card(t)
        if "followups" not in on_card:
            left += 1
            assert on_card == off_cards[str(t.get("id"))], t.get("term")
    assert 0 < left < 0.2 * len(entries)


# ------------------------------------------------------------------ terms (two entries) and the calculator (the coordinator's next 23 bank answers)
def test_on_two_terms_side_by_side_explain_and_keep_their_table(on):
    c = cards.glossary_card("What is the difference between direct and regular plans?")
    _explains(c, "What is the difference between direct and regular plans?")
    lines = c["text"].split("\n")
    assert lines[0] == ("Direct plan is the version of a mutual fund you buy straight from the fund house, while regular plan is the version of a "
                        "mutual fund bought through a distributor or advisor. [FinLit Glossary]")   # a sentence, each one's first clause (never "Term:")
    assert lines[1] == "| | Direct plan | Regular plan |" and lines[2] == "|---|---|---|"            # the side-by-side table stays, under the lead
    assert lines[3].startswith("| What it is |") and "Why it matters" not in c["text"].split("1. What it means")[0]   # said once, in the parts
    assert c["followups"] == ["What is direct plan?", "What is regular plan?"]
    assert all(cards.define_term(q) for q in c["followups"])
    from finlit.ask import explainsgrade as G
    assert G.grade(c["text"], {"followups": c["followups"]}, "What is the difference between direct and regular plans?")["D8"] == 5


def test_on_three_terms_stay_as_today(on, monkeypatch):
    c = cards.glossary_card("What is the difference between fiscal deficit, revenue deficit and primary deficit?")
    monkeypatch.delenv("ASK_EXPLAIN")
    assert c == cards.glossary_card("What is the difference between fiscal deficit, revenue deficit and primary deficit?")


@pytest.mark.parametrize("q,term", [("What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?", "EMI"),
                                    ("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?", "CAGR"),
                                    ("If yields fall 1%, how much does a bond with a duration of 7 years gain?", "duration"),
                                    ("What is the real return if my fund earned 12% and inflation was 6%?", "real return")])
def test_on_a_calculation_explains_with_its_own_lines_only(q, term, on, monkeypatch):
    c = cards._calc_card(q)
    assert A.problems(c["text"], c["followups"], q, undated=True) == [] and c["followups"] == [f"What is {term}?", f"How is {term} worked out?"]
    assert all(cards.define_term(f) for f in c["followups"])
    monkeypatch.delenv("ASK_EXPLAIN")
    plain = cards._calc_card(q)["text"]
    import re
    def nums(t):                                             # the figures, without source brackets and without the section numbers ("1. What it means")
        body = "\n".join(x for x in t.split("\n") if not re.match(r"^\d\. ", x))
        return sorted(set(re.findall(r"\d[\d,]*(?:\.\d+)?", re.sub(r"\[[^\]]*\]", "", body))))
    assert nums(c["text"]) == nums(plain)                    # the shape adds no figure: every number is the calculator's own
    assert c["text"].split("\n")[0] == plain.split("\n")[0]


def test_on_a_calculation_with_no_glossary_formula_stays_as_today(on, monkeypatch):
    q = "Use the rule of 72: how long does money take to double at 9%?"
    c = cards._calc_card(q)
    monkeypatch.delenv("ASK_EXPLAIN")
    assert c == cards._calc_card(q)


# ------------------------------------------------------------------ the level a card reports (the coordinator, 24 Dec 2026: fixed in the product, not the grader)
def test_a_card_reports_standard_only_when_the_shape_made_it_longer_than_brief(on, monkeypatch):
    long_one = cards.glossary_card("What is the difference between NRE and NRO accounts?")
    assert "parts" in long_one and S.level_of(long_one) == "standard"
    short = {"kind": "x", "text": "A short shaped answer. [s t u]", "parts": {"meaning": ["m"]}}
    assert S.level_of(short) == "brief"                         # shaped, but still brief length: brief
    monkeypatch.delenv("ASK_EXPLAIN")
    plain = cards.glossary_card("What is the difference between NRE and NRO accounts?")
    assert "parts" not in plain and S.level_of(plain) == "brief"  # an unshaped card always reports brief
    assert S.level_of(None) == "brief"


def test_the_card_route_reports_the_level_in_done_and_in_the_check_and_the_check_run_keeps_it():
    import pathlib
    root = pathlib.Path(cards.__file__).resolve().parent
    assert (root / "api.py").read_text(encoding="utf-8").count("shapedcards.level_of(cd)") == 2
    assert '**({"level": info.get("level")} if info.get("level") else {})' in (root / "check.py").read_text(encoding="utf-8")
