"""Questions about the market that name no company (ask/answertopic.py): answered from FinLit's own Learn pages, at the member's level, or not at all."""
import re

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answersend as S
from finlit.ask import answertopic as T

CRUDE = "What is happening with crude oil prices, and which Indian sectors does it affect?"
WHO = "Which listed companies are most exposed to crude oil prices?"
SIMPLY = "Explain crude oil prices to me as a beginner."
SMALL = "What are the biggest risks for Indian small-cap investors right now?"
IT = "Why have Indian IT stocks moved the way they have over the last three months?"
REIT = "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"
ALL = ("free", "paid")


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("levels", [("free",), ALL])
@pytest.mark.parametrize("q", [CRUDE, WHO, SIMPLY, SMALL, REIT, IT])
def test_every_topic_is_sound_and_each_figure_stands_on_a_page_open_to_the_member(q, levels):
    doc = T.topic(q, levels)
    assert D.validate(doc) == [] and doc["private"] is False
    src = {s["id"]: s for s in block(doc, "sources")["items"]}
    assert all(s["date"] and s["link"].startswith("/learn/") for s in src.values())
    held = {}
    for i, view in [*T.pack.keys(), *((i, "full") for i in T.pack.deep_ids())]:
        d = T.pack.doc(i, view)
        if d and d["path"] in {s["link"] for s in src.values()}:
            held[d["path"]] = held.get(d["path"], "") + " " + T._text(" ".join(s["body_html"] for s in d["sections"] if s["access"] in levels)).replace(" %", "%")
    for cid, c in doc["cells"].items():
        printed = c["display"].replace(" crore", " Cr").removeprefix("loss of ").removesuffix(" times")
        assert printed in held[src[c["source"]]["link"]], (cid, printed)


def test_line_one_gives_the_price_against_a_year_ago_and_who_it_helps_and_hurts():
    assert first(T.topic(CRUDE)) == ("Crude oil is much dearer than a year ago: the crude India buys averaged $119.91 a barrel in Oct 2026, against $65.08 in Oct 2025. "
                                     "Oil producers gain; refiners, airlines and makers of paints and tyres face higher costs.")


def test_the_companies_are_a_list_and_never_a_ranking_of_exposure():
    doc = T.topic(WHO)
    text = D.to_text(doc)
    assert "This is a list by business, not a ranking" in text
    assert "Oil & Natural Gas Corporation, Oil India" in text and "InterGlobe Aviation" in text and "loss of \u20b91,879 crore" in text


def test_a_beginner_gets_no_unexplained_term():
    text = D.to_text(T.topic(SIMPLY)).split("Sources")[0]
    assert not any(w in text for w in ("basket", "Brent", "margin", "upstream", "Hormuz")) and "Example (made-up figures)" in text


def test_why_shares_moved_is_never_answered_with_a_cause_that_is_not_held():
    doc = T.topic(IT)
    assert first(doc).startswith("Most Indian IT shares fell over the year to 20 Dec 2026: 41 of 62, the middle one by")
    text = D.to_text(doc)
    assert "no move for the last three months" in text and "not causes" in text and not D.CAUSAL.search(text)


def test_what_is_not_held_is_said():
    assert "FinLit doesn't hold payout figures for the Embassy Office Parks REIT" in D.to_text(T.topic(REIT))
    assert "hold payout" not in D.to_text(T.topic("What is a REIT?"))
    assert "not measured here" in D.to_text(T.topic(SMALL))


def test_paid_figures_stay_out_of_a_free_answer():
    assert "15.16%" in D.to_text(T.topic(SMALL, ALL)) and "15.16%" not in D.to_text(T.topic(SMALL))


def test_a_page_that_lost_its_figure_gives_no_document(monkeypatch):
    whole = T.pack.doc

    def cut(i, view="quick"):
        d = whole(i, view)
        return {**d, "sections": [s for s in d["sections"] if s["key"] != "glance"]} if d else d
    monkeypatch.setattr(T.pack, "doc", cut)
    assert T.topic(CRUDE) is None and T.topic(SMALL) is None


def test_the_words_turn_round_when_the_price_falls(monkeypatch):
    whole = T.pack.doc

    def fell(i, view="quick"):
        d = whole(i, view)
        return {**d, "sections": [{**s, "body_html": s["body_html"].replace("<b>$119.91</b>", "<b>$59.10</b>")} for s in d["sections"]]} if d else d
    monkeypatch.setattr(T.pack, "doc", fell)
    text = D.to_text(T.topic(CRUDE))
    assert "Crude oil is cheaper than a year ago" in text and "Oil producers earn less a barrel" in text and "high price" not in text
    assert "The price came down" in D.to_text(T.topic(SIMPLY))


@pytest.mark.parametrize("q", ["How does crude oil affect this company?", "Should I buy a REIT?", "What was Brent on 8 Dec?", "What is a P/E ratio?", "Which small-cap stocks grew fastest?", "What are the risks for my small-cap shares?", ""])
def test_other_questions_are_left_alone(q):
    assert T.asked(q) is None and T.topic(q) is None


def test_a_follow_up_keeps_the_topic_of_the_chat():
    who, simply = "Which listed companies are most exposed?", "Explain that to me like I am a beginner."
    assert T.carried(who, [CRUDE]) == WHO and T.carried(simply, [who, CRUDE]) == SIMPLY and T.carried(simply, [WHO, CRUDE]) == SIMPLY
    assert T.carried(simply, ["Tell me about Titan", CRUDE]) == simply and T.carried(simply, []) == simply and T.carried(CRUDE, [SMALL]) == CRUDE
    assert T.carried("Which listed companies are most exposed to GST changes?", [CRUDE]) != WHO


async def test_the_one_door_sends_it_without_reading_a_company(monkeypatch):
    async def none(gw, q, limit=2):
        return []
    monkeypatch.setattr(S.companies, "named_in", none)
    assert await S.build(None, CRUDE, "TITAN") == T.topic(CRUDE) and await S.build(None, REIT, levels=ALL) == T.topic(REIT, ALL)


PAID = ("free", "paid")
GST = "What GST changes in the last year affected car and two-wheeler makers, and how?"
OWNERS = "How are mutual funds and foreign investors positioned in Indian banks this year?"
RURAL = "What did FMCG companies say about rural demand in their latest earnings calls?"
SAID = "Rural demand grew ahead of urban for the seventh quarter in a row"


def call(sections, filed="2026-10-30", page_text=SAID + "."):
    return {"filed": filed, "link": "https://example.test/call.pdf", "pages": [page_text], "article": {"sections": sections}}


def test_a_tax_change_is_told_with_its_date_and_the_cut_is_not_named_as_the_cause():
    doc = T.topic(GST, PAID)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "22 Sep 2025" in first(doc) and "fell to 18%" in first(doc)
    assert "How much of this is the tax cut is not held" in text and not D.CAUSAL.search(text)
    assert T.asked("What GST rates apply to cement, cars and two-wheelers today, and what changed in the last year?") != "gst"          # cement's rate is not in it


def test_who_owns_the_banks_stands_on_paid_pages_and_is_never_shown_to_a_free_member():
    doc = T.topic(OWNERS, PAID)
    assert D.validate(doc) == [] and "29.0%" in first(doc) and T.topic(OWNERS, ("free",)) is None


def test_rural_demand_is_the_calls_own_words_only_when_they_stand_on_their_page():
    good = {"demand": [{"page": 1, "quote": SAID}]}
    doc = T.rural({"HINDUNILVR": call(good), "ITC": call({}), "DABUR": call(good, page_text="Something else.")}, ("free",))
    quotes = next(b for b in doc["blocks"] if b["kind"] == "quote")["items"]
    assert D.validate(doc) == [] and [x["text"] for x in quotes] == [SAID] and "Hindustan Unilever spoke of rural demand" in first(doc)
    assert "ITC, Dabur India say nothing" in D.to_text(doc)
    none = T.rural({"ITC": call({})}, ("free",))
    assert D.validate(none) == [] and "nothing to quote" in first(none)
    old = T.rural({"HINDUNILVR": call(good, filed="2025-01-30"), "ITC": call({})}, ("free",))
    assert "Hindustan Unilever" not in D.to_text(old).split("Calls read")[1].split("\n")[0]
    assert T.rural({}, ("free",)) is None and T.topic(RURAL) is None


# ------------------------------------------------------------------------------------------------ the series a market answer draws
def daily(months, base=60.0):
    return [[f"{y}-{m:02d}-{d:02d}", base + 5 * i] for i, (y, m) in enumerate(months) for d in range(1, 29)]


def test_the_crude_chart_is_brent_by_full_month_and_one_month_has_one_figure():
    months = [(2026, m) for m in range(5, 11)]
    doc = T.topic(CRUDE, PAID, {"brent": [*daily(months), ["2026-11-02", 500.0]]})
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert D.validate(doc) == [] and chart["title"].startswith("Brent") and chart["x"] == ["Jun 2026", "Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026"]          # the first may be cut off, the last is not over
    assert doc["cells"]["brent.month"]["value"] == "$85.00" and "124.77" not in D.to_text(doc)
    assert not any(b["kind"] == "chart" for b in T.topic(CRUDE, PAID)["blocks"])


def test_refiners_rose_all_the_same_and_the_reason_is_only_told_where_it_is_open():
    paid, free = (D.to_text(T.topic(CRUDE, lv)) for lv in (PAID, ("free",)))
    assert "$32.53 a barrel, against $10.78" in paid and "$32.53" not in free and "doesn't show how much of that came from the price of crude" in free


def test_the_crude_list_names_companies_first_links_them_and_says_its_limit_last():
    doc = T.topic(WHO, PAID)
    assert "Oil & Natural Gas Corporation and Oil India" in first(doc) and "ranking" not in first(doc)
    assert doc["links"]["Oil India"] == "/stocks/OIL" and [b["kind"] for b in doc["blocks"]][-3] == "nothold"


def test_the_deepest_falls_are_measured_from_a_high_to_the_low_after_it():
    def row(d, c):
        return {"d": d, "c": c}
    rows = [row("2022-01-10", 100), row("2022-06-20", 73.1), row("2023-01-02", 120), row("2024-09-24", 200), row("2025-03-03", 148), row("2026-01-01", 190)]
    got = T.falls(rows)
    assert [(round(a, 1), b, c) for a, b, c in got] == [(26.9, "Jan 2022", "Jun 2022"), (26.0, "Sep 2024", "Mar 2025")] and T.falls([]) == []
    doc = T.topic(SMALL, PAID, {"small": rows, "nifty": [row("2022-01-10", 100), row("2022-06-20", 85), row("2026-01-01", 180)]})
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "lost 26.9% between Jan 2022 and Jun 2022 and 26.0% between Sep 2024 and Mar 2025" in text and "Foreign investors" not in text


def test_a_reit_answer_opens_with_the_difference_and_says_what_is_not_held_once():
    doc = T.topic(REIT, PAID)
    text = D.to_text(doc)
    assert first(doc).startswith("A bank deposit fixes your interest and returns your money.") and text.count("doesn't hold payout figures") == 1 and "\u20b95 lakh" in text


def test_the_it_index_s_own_move_over_the_months_asked_leads_with_both_dates():
    from datetime import date, timedelta
    q = "Why have Indian IT stocks fallen over the last three months?"
    end = date(2026, 12, 24)
    rows = [{"d": (end - timedelta(days=n)).isoformat(), "c": 40000.0 - (200 - n) * 50} for n in range(200, -1, -1)]
    doc = T.topic(q, ("free", "paid"), {"it": rows})
    line = first(doc)
    assert D.validate(doc) == [] and line.startswith("The Nifty IT index fell 13.2% from 24 Sep 2026 to 24 Dec 2026. Over the year to 20 Dec 2026, 41 of 62 Indian IT shares fell.")
    assert doc["cells"]["ix.then"]["period"] == "24 Sep 2026" and "holds no move" not in D.to_text(doc)
    assert not first(T.topic(q, ("free", "paid"), {"it": rows[:100]})).startswith("The Nifty IT index")          # an old series is not today's


QUARTERS = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def _held(fii, dii, public=(9.0, 9.0, 9.0, 9.0, 9.0), periods=QUARTERS):
    return {"periods": list(periods), "series": {"fii": list(fii), "dii": list(dii), "public": list(public)}}


MADE_BANKS = {          # made-up holdings: the shape only
    "HDFCBANK": _held((50.0, 48.0, 46.0, 44.0, 41.5), (30.0, 32.0, 34.0, 36.0, 38.5)),
    "ICICIBANK": _held((45.0, 44.0, 34.0, 49.0, 50.0), (45.0, 46.0, 40.0, 42.0, 41.0), (9.0, 9.0, 25.0, 8.0, 8.0)),
    "KOTAKBANK": _held((30.0, 29.0, 28.0, 27.0, 26.0), (31.0, 32.0, 33.0, 34.0, 35.0)),
    "AXISBANK": _held((42.0, 42.0, 42.0, 41.0, 41.0), (42.0, 42.0, 43.0, 43.0, 44.0), periods=["Jun 2025", *QUARTERS[1:4], "Jun 2026"])}


def test_the_large_banks_stand_one_by_one_and_a_year_with_holders_put_under_other_heads_is_not_compared():
    doc = T.topic(OWNERS, PAID, {"banks": MADE_BANKS})
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc).endswith("The fall was in private banks, the largest of those shown at HDFC Bank: from 50.00% to 41.50%.")
    table = [b for b in doc["blocks"] if b["kind"] == "table"][1]
    assert [r["cells"]["name"]["text"] for r in table["rows"]] == ["HDFC Bank", "ICICI Bank", "Kotak Mahindra Bank"]          # Axis Bank's newest filing is of another quarter: left out
    assert "| ICICI Bank | 50.00% | not like for like | 41.00% | not like for like |" in text and "ICICI Bank's Mar 2026 filing put some holders under other heads" in text
    assert "Foreign investors hold less and Indian institutions more in both that can be compared. They are HDFC Bank and Kotak Mahindra Bank." in text and "\u22128.50" in text
    assert {"FinLit company report, ownership, HDFC Bank, Sep 2026"} <= {s["name"] for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]}
    assert "one by one" not in D.to_text(T.topic(OWNERS, PAID, {})) and T.topic(OWNERS, ("free",), {"banks": MADE_BANKS}) is None


def test_a_leap_that_goes_back_is_a_filing_under_another_head_and_a_steady_fall_is_not():
    assert T.refiled(MADE_BANKS["ICICIBANK"]) == "Mar 2026" and T.refiled(MADE_BANKS["HDFCBANK"]) == "" and T.refiled(None) == "" and T.refiled({"periods": QUARTERS, "series": {"fii": [1, None]}}) == ""


PLEDGE = "What do promoter pledging and promoter selling tell an investor? Give recent Indian examples with dates."


def _filed(sym, how, part, day, **more):
    return {"symbol": sym, "company": f"{sym.title()} Limited", "promoter": True, "how": how, "direction": "disposed" if how == "sale" else None, "changePct": part, "tradeTo": day, "filed": day, "link": None, **more}


def test_pledging_and_selling_are_told_apart_and_the_recent_cases_are_dated_from_filings():
    rows = [_filed("ALPHA", "sale", 2.5, "2026-12-20", afterPct=48.0), _filed("ALPHA", "sale", 0.1, "2026-12-22", afterPct=47.9), _filed("BETA", "pledge", 1.25, "2026-12-18", link="https://nsearchives.nseindia.com/corporate/beta.pdf"),
            _filed("GAMMA", "sale", 9.0, "2026-12-19", promoter=False), _filed("DELTA", "invocation", 0.75, "2026-12-01"), _filed("OLD", "pledge", 5.0, "2025-01-01"), _filed("NONE", "pledge", None, "2026-12-19")]
    doc = T.topic(PLEDGE, ("free",), {"filed": rows})
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc).startswith("A pledge tells you the promoters have borrowed against their own shares. A sale tells you they own less")
    assert "| 20 Dec 2026 | Alpha | Sold shares | 2.50% | 48.00% |" in text and "| 18 Dec 2026 | Beta | Pledged shares for a loan | 1.25% |" in text and "| 1 Dec 2026 | Delta | The lender took pledged shares | 0.75% |" in text
    assert not any(n in text for n in ("Gamma", "Old", "None |")) and doc["links"]["Alpha"] == "/stocks/ALPHA"
    assert "They don't give the reason." in text


def test_a_pledge_answer_says_which_cases_it_does_not_hold():
    assert "the cases are sales" in D.to_text(T.topic(PLEDGE, ("free",), {"filed": [_filed("ALPHA", "sale", 2.5, "2026-12-20", afterPct=48.0)]}))
    for got, words in (({}, "could not read the promoters' filings"), ({"filed": []}, "has read no recent promoter pledge or sale")):
        doc = T.topic(PLEDGE, ("free",), got)
        assert D.validate(doc) == [] and words in D.to_text(doc) and not any(b["kind"] == "table" for b in doc["blocks"])


@pytest.mark.parametrize("q,key", [(PLEDGE, "pledge"), ("What do pledges by promoters mean? Show me recent cases", "pledge"), ("What is a promoter pledge?", None), ("How much of my company's shares are pledged, with examples?", None)])
def test_which_pledge_questions_the_filings_answer(q, key):
    assert T.asked(q) == key


def test_a_leap_in_the_newest_quarter_is_not_compared_and_the_note_says_why():
    banks = {**MADE_BANKS, "INDUSINDBK": _held((30.0, 30.0, 30.0, 30.0, 24.0), (40.0, 40.0, 40.0, 40.0, 46.0))}
    assert T.leapt(banks["INDUSINDBK"]) == 6.0 and T.leapt(banks["HDFCBANK"]) is None and T.leapt(None) is None
    doc = T.topic(OWNERS, PAID, {"banks": banks})
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "| IndusInd Bank | 24.00% | not like for like | 46.00% | not like for like |" in text
    assert "IndusInd Bank's holders moved by 6.00 points in one quarter. FinLit can't yet tell a sale from a change of heads" in text and "HDFC Bank: from 50.00%" in text


def test_a_rise_of_three_months_inside_a_year_that_is_down_is_told_with_both():
    from datetime import date, timedelta
    end = date(2026, 12, 24)
    rows = [{"d": (end - timedelta(days=n)).isoformat(), "c": 39000.0 - (400 - n) * 30 if n > 92 else 28000.0 + (92 - n) * 40} for n in range(400, -1, -1)]
    doc = T.topic("Why have Indian IT stocks moved the way they have over the last three months?", PAID, {"it": rows})
    line = first(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert re.match(r"The Nifty IT index rose [\d.]+% from \d+ Sep 2026 to 24 Dec 2026, but is still [\d.]+% below a year earlier\. Over the year to 20 Dec 2026, 41 of 62 Indian IT shares fell\.", line), line


async def test_a_reit_named_in_the_question_still_gets_the_reit_page():
    """The trust is itself on FinLit's company list, so the question names one "company": the topic is answered all the same."""
    from finlit.ask import answersend as S

    class GW:
        async def json(self, path, params=None, **k):
            return {"rows": [["EMBASSY", "Embassy Office Parks REIT", None, True]]} if path.endswith("search-index") else None
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    try:
        doc = await S.build(GW(), "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?", levels=PAID)
        assert doc and doc["subject"]["id"] == "reit"
    finally:
        S.companies._cache.update(at=0.0, names=[], symbols=set())


def test_reits_and_invits_are_set_side_by_side():
    q = "What are REITs and InvITs, and how do they pay investors?"
    assert T.asked("What is an InvIT?") == "invit" and T.asked("What is a REIT?") == "reit"
    doc = T.topic(q, ("free",), {})
    said = D.to_text(doc)
    assert D.validate(doc) == [] and doc["private"] is False and T.topic("What is an InvIT?", ("free",), {})["subject"]["id"] == "invit"
    assert "InvIT" not in D.to_text(T.topic("What is a REIT?", ("free",), {}))
    assert "| What it owns | Mostly finished offices and malls" in said and "2,345 km of roads" in said and "\u20b943,638 crore" in said
    assert "FinLit doesn't hold what each trust paid for a unit" in said


def test_the_newest_day_s_price_stands_with_the_picture_when_line_one_gives_a_month():
    days = [[f"2026-{m:02d}-{d:02d}", 60.0 + m] for m in range(5, 13) for d in range(1, 29)]
    doc = T.topic(CRUDE, ("free", "paid"), {"brent": days})
    note = next(b for b in doc["blocks"] if b["kind"] == "chart")["note"]
    assert D.validate(doc) == [] and D.said(note, doc["cells"]).startswith("The newest daily price FinLit's page gives is $101.36, on 8 Dec 2026.")


def test_the_beginner_s_answer_and_the_it_shares_have_a_picture():
    days = [[f"2026-{m:02d}-{d:02d}", 60.0 + m] for m in range(5, 13) for d in range(1, 29)]
    simple = T.topic("Explain crude oil prices to me as a beginner.", ("free",), {"brent": days})
    shares = T.topic("Why have Indian IT stocks moved the way they have over the last three months?", ("free", "paid"), {})
    bars = next(b for b in shares["blocks"] if b["kind"] == "chart")
    assert D.validate(simple) == [] and any(b["kind"] == "chart" for b in simple["blocks"])
    assert D.validate(shares) == [] and bars["form"] == "bar" and bars["series"][0]["values"] == [-13.0, -22.6, -29.1, -32.5] and bars["x"][0] == "HCL Technologies"
