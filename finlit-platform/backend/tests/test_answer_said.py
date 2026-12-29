"""The WHAT MANAGEMENT SAID answer (ask/answersaid.py; task #938, the coordinator, 27 Dec 2026). Every transcript, card and figure here is made up
(no filing text: the 24 Dec rule); the shapes follow the transcripts FinLit holds (a cover letter, a management list with roles, "Name:" turns)."""
from __future__ import annotations

from finlit.ask import answerdoc as D
from finlit.ask import answersaid as S

LINK = "https://nsearchives.nseindia.com/corporate/KAPPA_04112026_Transcript.pdf"
PAGES = [
    "Kappa Foods Limited. Sub: Transcript of the Earnings Call for the quarter ended 30th September, 2026.",
    "Kappa Foods Limited Q2 FY27 Earnings Conference Call. MANAGEMENT: Ms. Asha Rao - Chief Executive Officer & Managing Director "
    "Mr. Vikram Sen - Chief Financial Officer Moderator: Good evening and welcome.",
    "Asha Rao: Thank you. Rural demand picked up again this quarter, helped by a good monsoon and higher crop prices. We see both urban and "
    "rural markets growing at this moment. Our exports to the Middle East grew in double digits. Analyst One: Can you talk about pricing?",
    "Vikram Sen: We took a price increase of about 3% in the quarter. Volumes grew 6% on a year earlier, so growth came mostly from volume. "
    "On the capex front, the new plant of 500 crores will be funded entirely from internal accruals and should start in Q4 FY27.",
]
ARTICLE = {"sections": {
    "demand": [{"point": "Rural demand picked up again, helped by a good monsoon and higher crop prices.", "page": 3,
                "quote": "Rural demand picked up again this quarter, helped by a good monsoon and higher crop prices."},
               {"point": "Exports to the Middle East grew in double digits.", "page": 3, "quote": "Our exports to the Middle East grew in double digits."}],
    "margins": [{"point": "A price increase of about 3% was taken; volumes grew 6%.", "page": 4,
                 "quote": "We took a price increase of about 3% in the quarter."}],
    "capex": [{"point": "The new plant of Rs 500 crore is funded from internal accruals and should start in Q4 FY27.", "page": 4,
               "quote": "On the capex front, the new plant of 500 crores will be funded entirely from internal accruals"}],
}}
CARD = {"date": "2026-10-28", "quarter": "Q2 FY27", "resultsCall": True, "transcript": {"doc": {"link": LINK, "filed": "2026-11-04", "pages": 4}}}
FIN = {"meta": {"statement": "consolidated"}, "quarterly": {"pl": {"periods": ["Q2 FY26", "Q1 FY27", "Q2 FY27"],
                                                                    "periodEnds": ["2025-09-30", "2026-06-30", "2026-09-30"],
                                                                    "rows": {"revenue": [1000.0, 1050.0, 1090.0], "net_profit": [100.0, 104.0, 110.0]}}}}


def who(call=True, cards=(CARD,), fin=FIN, claims=None):
    return {"symbol": "KAPPA", "name": "Kappa Foods", "short": "Kappa", "fin": fin, "lender": False,
            "call": {"link": LINK, "filed": "2026-11-04", "article": ARTICLE, "pages": PAGES} if call else None, "cards": list(cards), "claims": claims or []}


def blocks(doc, kind):
    return [b for b in doc["blocks"] if b["kind"] == kind]


def test_which_questions_it_answers():
    assert S.asked("What did management say about demand on the last earnings call?") == "demand"
    assert S.asked("What is Kappa's capex plan and how is it funded?") == "capex"
    assert S.asked("Is Kappa's growth coming from volume or price?") == "volprice"
    assert S.asked("Is Kappa gaining or losing market share?") == "share"
    assert S.asked("What did the CEO say on the call?") == "general"
    assert S.asked("What is Kappa's revenue?") is None and S.asked("Is demand for steel rising?") is None


def test_line_one_says_what_was_said_by_whom_when_and_why_then_whole_quotes_with_speaker_date_and_page():
    doc = S.company(who(), "What did management say about demand on the last earnings call?")
    assert D.validate(doc) == []
    lead = blocks(doc, "verdict")[0]["text"]
    assert lead.startswith("On the call of 28 Oct 2026 (Q2 FY27), Kappa's chief executive and managing director said that rural demand picked up again")
    assert "monsoon" in lead and D.words_in(lead, {}) <= 45                     # the reason the call gives
    q = blocks(doc, "quote")[0]["items"]
    assert 1 <= len(q) <= 2 and q[0]["text"] == "Rural demand picked up again this quarter, helped by a good monsoon and higher crop prices."
    assert q[0]["speaker"] == "Asha Rao, chief executive and managing director; the call of 28 Oct 2026 (Q2 FY27), page 3"
    src = {s["id"]: s for s in blocks(doc, "sources")[0]["items"]}
    assert src[q[0]["source"]]["page"] == 3 and src[q[0]["source"]]["link"] == LINK


def test_the_companys_own_split_and_the_quarters_figures_sit_beside_what_was_said():
    doc = S.company(who(), "What did management say about demand on the last earnings call?")
    pts = blocks(doc, "points")[0]["items"]
    assert any(p["about"] == "abroad" and "Exports" in p["claim"] for p in pts)  # India and abroad, as the company splits it
    fig = next(p for p in pts if p["about"] == "figures")
    assert fig["claim"].startswith("Revenue in Q2 FY27:") and "does not grade" in fig["meaning"]
    assert doc["cells"]["rev.now"]["value"] == 1090.0


def test_volume_or_price_says_the_split_when_given_and_says_none_when_not():
    doc = S.company(who(), "Is Kappa's growth coming from volume or price?")
    assert D.validate(doc) == []
    assert "gave no split" not in blocks(doc, "verdict")[0]["text"]              # page 4 gives both: a 3% price rise, 6% volume growth
    quiet = dict(ARTICLE["sections"])
    quiet["margins"] = []
    w = who()
    w["call"] = {**w["call"], "article": {"sections": quiet}, "pages": PAGES[:3]}
    doc = S.company(w, "Is Kappa's growth coming from volume or price?")
    assert blocks(doc, "verdict")[0]["text"].startswith("On the call of 28 Oct 2026 (Q2 FY27), Kappa's") and "gave no split between volume and price" in blocks(doc, "verdict")[0]["text"]


def test_capex_and_its_funding_quote_the_whole_sentence_never_a_cut_one():
    doc = S.company(who(), "What is Kappa's capex plan and how is it funded?")
    assert D.validate(doc) == []
    q = blocks(doc, "quote")[0]["items"][0]
    assert q["text"] == "On the capex front, the new plant of 500 crores will be funded entirely from internal accruals and should start in Q4 FY27."
    assert q["speaker"].startswith("Vikram Sen, chief financial officer; ")


def test_a_subject_the_whole_transcript_never_touches_is_said_so():
    doc = S.company(who(), "What did management say about market share?")
    assert D.validate(doc) == []
    assert blocks(doc, "verdict")[0]["text"] == "The call of 28 Oct 2026 doesn't mention market share: FinLit searched the whole transcript it holds."


def test_a_call_not_read_says_so_with_the_filing_and_what_is_held_instead():
    card = {"date": "2026-11-05", "quarter": "Q2 FY27", "resultsCall": True, "transcript": {"doc": {"link": LINK, "filed": "2026-11-07", "pages": 1}}}
    doc = S.company(who(call=False, cards=(card,)), "What did management say about demand?")
    assert D.validate(doc) == []
    assert blocks(doc, "verdict")[0]["text"] == ("FinLit hasn't read Kappa Foods' call of 5 Nov 2026: the filing holds only a cover letter pointing to the "
                                                 "company's site.")
    assert blocks(doc, "points")[0]["items"][0]["claim"].startswith("Revenue in Q2 FY27:")
    assert S.company(who(call=False, cards=(), fin=None), "What did management say about demand?") is None


def test_the_guidance_table_gives_by_when_with_a_year_and_what_was_reported_since():
    claims = [{"link": LINK, "point": "Revenue growth of 10-12% for FY27", "quote": "we expect revenue growth of 10 to 12 percent", "metric": "revenue_growth",
               "low": 10.0, "high": 12.0, "period": "FY27", "verdict": "not reported yet"},     # not about capex: left out of a capex answer
              {"link": LINK, "point": "Capex of Rs 200 crore in FY27 for debottlenecking", "quote": "capex of about 200 crores this year", "metric": None,
               "low": None, "high": None, "period": "FY27", "verdict": "not reported yet"},
              {"link": LINK, "point": "Capex of Rs 500 crore for the new plant", "quote": "the new plant of 500 crores", "metric": None,
               "low": None, "high": None, "period": "Q4 FY27", "verdict": "not measured"},
              {"link": LINK, "point": "Margins to improve", "quote": "margins should improve", "metric": "opm", "low": None, "high": None,
               "period": None, "verdict": "not measured"}]                          # no period with a year: left out
    doc = S.company(who(claims=claims), "What is Kappa's capex plan and how is it funded?")
    assert D.validate(doc) == []
    t = blocks(doc, "table")
    assert len(t) == 1 and [r["cells"]["when"]["text"] for r in t[0]["rows"]] == ["FY27", "Q4 FY27"]
    # the company's figures are cells sourced to the transcript, never typed: "Capex of {m0_0} in FY27 ..." with m0_0 = Rs 200 crore
    assert [r["cells"]["measure"]["text"] for r in t[0]["rows"]] == ["Capex of {m0_0} in FY27 for debottlenecking", "Capex of {m1_0} for the new plant"]
    assert (doc["cells"]["m0_0"]["value"], doc["cells"]["m0_0"]["unit"], doc["cells"]["m1_0"]["value"]) == (200.0, "inr_cr", 500.0)
    src = {x["id"]: x for x in blocks(doc, "sources")[0]["items"]}
    assert src[doc["cells"]["m0_0"]["source"]]["link"] == LINK
    assert [r["cells"]["since"]["text"] for r in t[0]["rows"]] == ["not reported yet", "not measured by FinLit's figures"]


def test_the_companys_words_stay_its_own_and_follow_ups_are_ones_finlit_answers():
    doc = S.company(who(), "What did management say about demand on the last earnings call?")
    lead = blocks(doc, "verdict")[0]["text"]
    assert "Kappa's chief executive and managing director said" in lead and "FinLit" not in lead
    assert [f["text"] for f in blocks(doc, "followups")[0]["items"]] == [
        "What went well and what did not in Kappa's latest results?", "What are Kappa's strengths and risks?", "How has Kappa changed over the last five years?"]


def test_the_planner_gives_these_questions_this_type_and_build_reads_the_call_cards_and_claims(monkeypatch):
    import asyncio
    from finlit.ask import answerplan, answersend
    assert answerplan.plan("What did management say about demand on the last earnings call?", ["company"], named=1)["type"] == "management"
    assert "management" in answersend.FILLED
    read = []

    async def company(gw, sym, pool, **kw):
        read.append(("company", sym))
        return {k: v for k, v in who().items() if k not in ("call", "cards", "claims")}

    async def calls(pool, syms):
        read.append(("calls", tuple(syms)))
        return {"KAPPA": who()["call"]}

    async def fetch(gw, path, subject, params=None):
        read.append(("read", path))
        return {"items": [CARD]} if "concalls" in path else {"claims": []}
    monkeypatch.setattr(answersend, "_company", company)
    monkeypatch.setattr(answersend, "_calls", calls)
    monkeypatch.setattr(answersend, "_read", fetch)
    doc = asyncio.run(S.build(None, None, "KAPPA", "What did management say about demand on the last earnings call?"))
    assert D.validate(doc) == [] and doc["type"] == "management"
    assert ("read", "/api/concalls/company/KAPPA") in read and ("read", "/api/stocks/KAPPA/promises") in read and ("calls", ("KAPPA",)) in read
    assert asyncio.run(S.build(None, None, "KAPPA", "What is Kappa's revenue?")) is None


def test_a_transcript_is_listed_once_by_each_page_cited_never_again_without_a_page():
    doc = S.company(who(), "What did management say about demand on the last earnings call?")
    items = blocks(doc, "sources")[0]["items"]
    assert all(x.get("page") for x in items if x["link"] == LINK)


def test_the_planner_hands_over_capex_volume_and_share_questions_and_keeps_its_own():
    """ANSWER-FORMAT's hook: asked() widens a missing or "management" plan; a question the plan gives to another type stays there."""
    from finlit.ask import answerplan
    for q in ("What is Kappa's capex plan and how is it funded?", "Is Kappa's growth coming from volume or price?"):
        p = answerplan.plan(q, ["company"], named=1)
        assert (p is None or p["type"] == "management") and S.asked(q)
    # market share is the planner's "report" (FinLit's own industry reports): it stays there
    assert answerplan.plan("Is Kappa gaining or losing market share?", ["company"], named=1)["type"] == "report"
    assert answerplan.plan("What went well and what did not in Kappa's latest results?", ["company"], named=1)["type"] != "management"


# ---------------------------------------------------------------------------------------------------- the coordinator's review of db7ce9bdc
NOLIST = ["Delta Ltd. Sub: Transcript of the Earnings Call.",
          "Moderator: Good evening. Ravi Menon: Thank you. Our capex this year is 300 crores, funded from internal accruals. Moderator: The first "
          "question is from the line of Asha Iyer from Alpha Capital. Asha Iyer: What is the capex for next year? Neha Shah: We expect the capex "
          "programme to be funded by debt as well as accruals over the next few years, and we will share the amount next quarter."]


def _nolist(pages=NOLIST):
    w = who()
    w["call"] = {**w["call"], "article": {}, "pages": pages}
    return w


def test_with_no_management_list_a_named_speaker_with_no_role_is_never_taken_for_the_company():
    """Neha Shah is not on any list and has no role on her line: her words are not quoted as the company's; the opening remarks (Ravi Menon's,
    before the first question) are, and are attributed as the opening remarks only if Ravi Menon has no role either."""
    doc = S.company(_nolist(), "What is Kappa's capex plan and how is it funded?")
    assert D.validate(doc) == []
    texts = [q["text"] for b in blocks(doc, "quote") for q in b["items"]]
    assert not any("funded by debt as well as accruals" in t for t in texts)
    q = next(q for b in blocks(doc, "quote") for q in b["items"] if "300 crores" in q["text"])
    assert q["speaker"].startswith("Kappa's management, opening remarks")
    only_qa = [NOLIST[0], "Moderator: The first question is from the line of Asha Iyer from Alpha Capital. Neha Shah: We expect the capex programme "
                          "to be funded by debt as well as accruals over the next few years."]
    doc = S.company(_nolist(only_qa), "What is Kappa's capex plan and how is it funded?")
    assert "can't tell from the transcript it holds whose words they are" in blocks(doc, "verdict")[0]["text"]


def test_one_surname_on_two_people_gives_no_role():
    assert S._role_of("Shah", {"Neha Shah": "chief financial officer", "Raj Shah": "chairman"}) == ""
    assert S._role_of("Shah", {"Neha Shah": "chief financial officer"}) == "chief financial officer"


def test_a_measure_is_a_whole_phrase_or_as_in_its_words_never_cut():
    long = ("Capex for the greenfield expansion of the specialty chemicals plant at the western coastal site in the next financial year")
    claims = [{"link": LINK, "point": long, "quote": "capex of about 200 crores", "metric": None, "low": None, "high": None, "period": "FY28", "verdict": "not reported yet"},
              {"link": LINK, "point": "Capex of Rs 500 crore for the new plant", "quote": "500 crores", "metric": None, "low": None, "high": None, "period": "Q4 FY27", "verdict": "not measured"}]
    doc = S.company(who(claims=claims), "What is Kappa's capex plan and how is it funded?")
    assert blocks(doc, "table")[0]["rows"][0]["cells"]["measure"]["text"] == "As in its words"


def test_line_one_says_first_when_the_call_gives_no_amount_or_no_figure():
    pages = PAGES[:3] + ["Vikram Sen: On the capex front, the new plant will be funded entirely from internal accruals and should start in Q4 FY27."]
    w = who()
    w["call"] = {**w["call"], "article": {}, "pages": pages}
    lead = blocks(S.company(w, "What is Kappa's capex plan and how is it funded?"), "verdict")[0]["text"]
    assert "gave no figure for its capex plan" in lead
    bank = PAGES[:2] + ["Vikram Sen: The credit cost will stay within our comfort range as the book seasons over the coming quarters."]
    w["call"] = {**w["call"], "pages": bank}
    assert "gave no credit-cost figure" in blocks(S.company(w, "What is Kappa's management guiding on credit cost?"), "verdict")[0]["text"]


def test_a_sentence_that_leans_on_the_one_before_is_never_a_quote():
    pages = PAGES[:2] + ["Asha Rao: Our share in the category rose to 14% in the quarter. Corresponding market share for the previous period was 12%."]
    w = who()
    w["call"] = {**w["call"], "article": {}, "pages": pages}
    doc = S.company(w, "What did management say about market share on the call?")
    texts = [q["text"] for b in blocks(doc, "quote") for q in b["items"]]
    assert not any(t.startswith("Corresponding") for t in texts)


def test_the_companys_filed_volume_growth_sits_beside_the_quote_when_held():
    w = who()
    w["registry"] = {"company": {"kpis": {"volume_growth": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": 4.0, "valueText": "4%",
                                                          "document": {"kind": "Investor presentation", "filed": "2026-10-28", "page": 6,
                                                                       "link": "https://nsearchives.nseindia.com/corporate/KAPPA_deck.pdf"}}]}}}
    doc = S.company(w, "Is Kappa's growth coming from volume or price?")
    assert D.validate(doc) == []
    pts = blocks(doc, "points")[0]["items"]
    assert any(p["claim"] == "Volume growth in Q2 FY27: {volume_growth.now}, as the company filed it." for p in pts)
    assert doc["cells"]["volume_growth.now"]["value"] == 4.0


def test_line_one_drops_a_spoken_opener_ends_in_a_stop_and_keeps_a_names_capital():
    assert S._first_sentence("So, we are adding a second line at the plant", 20) == "We are adding a second line at the plant."
    text = "Orders for Zentrix rose. We expect Zentrix to grow. The domestic market was steady and domestic orders held."
    assert S._lower_first("Zentrix sales doubled.", text) == "Zentrix sales doubled."              # a name, written so mid-sentence
    assert S._lower_first("Domestic demand was steady.", text) == "domestic demand was steady."
    assert S._lower_first("ARPU rose.", text) == "ARPU rose."


def test_a_turns_label_is_not_part_of_the_quote_and_line_ones_point_is_not_told_again():
    pages = PAGES[:3] + ["Vikram Sen: The new plant will be funded entirely from internal accruals and should start in Q4 FY27."]
    art = {"sections": {"capex": [{"point": "The new plant is to be funded from internal accruals", "page": 4,
                                   "quote": "The new plant will be funded entirely from internal accruals and should start in Q4 FY27."}]}}
    w = who()
    w["call"] = {**w["call"], "article": art, "pages": pages}
    doc = S.company(w, "What is Kappa's capex plan and how is it funded?")
    assert D.validate(doc) == []
    assert blocks(doc, "quote")[0]["items"][0]["text"].startswith("The new plant will be funded")
    assert blocks(doc, "verdict")[0]["text"].endswith("said that the new plant is to be funded from internal accruals.")
    told = [p["claim"] for b in blocks(doc, "points") for p in b["items"]]
    assert "The new plant is to be funded from internal accruals." not in told


def test_a_pages_contact_footer_and_a_sentence_cut_at_a_comma_are_never_quoted():
    pages = PAGES[:2] + ["Asha Rao: For further updates on demand, please visit www.kappafoods.example or write to ir@kappafoods.example. "
                         "Rural demand in the north stayed firm through the festive months, Our urban demand was steady through the quarter,"]
    w = who()
    w["call"] = {**w["call"], "article": {}, "pages": pages}
    doc = S.company(w, "What did management say about demand on the last earnings call?")
    texts = [q["text"] for b in blocks(doc, "quote") for q in b["items"]]
    assert not any("www." in t or t.endswith(",") for t in texts)


def test_a_reason_or_a_figure_stands_in_line_one_only_in_their_own_words_as_the_first_quote():
    pages = PAGES[:3] + ["Vikram Sen: Margins fell this quarter because milk prices rose sharply across our sourcing regions."]
    art = {"sections": {"margins": [{"point": "Margins fell because milk prices rose", "page": 4,
                                     "quote": "Margins fell this quarter because milk prices rose sharply across our sourcing regions."}]}}
    w = who()
    w["call"] = {**w["call"], "article": art, "pages": pages}
    doc = S.company(w, "What did management say about margins on the last call?")
    assert D.validate(doc) == []
    v, q = blocks(doc, "verdict")[0], blocks(doc, "quote")[0]["items"][0]
    assert v["text"] == ("On the call of 28 Oct 2026 (Q2 FY27), Kappa's chief financial officer said "
                         "\u201cMargins fell this quarter because milk prices rose sharply across our sourcing regions.\u201d")
    assert v["quoted"] == {"source": q["source"], "text": q["text"]}
    plain = S.company(who(), "What did management say about demand on the last earnings call?")       # a point with no cause or figure: FinLit's words
    assert "quoted" not in blocks(plain, "verdict")[0] and "\u201c" not in blocks(plain, "verdict")[0]["text"]


async def test_build_reads_the_company_through_the_readers_own_one_so_the_plans_gate_sees_it(monkeypatch):
    from finlit.ask import answersend as A
    read = []

    async def one(gw, sym, pool, **k):
        read.append(sym)
        return {**who(), "symbol": sym}

    async def calls(pool, syms):
        return {s: who()["call"] for s in syms}

    async def site(gw, path, label, params=None):
        return {"items": [CARD]} if path.startswith("/api/concalls/company/") else {"claims": []}
    monkeypatch.setattr(A, "_calls", calls)
    monkeypatch.setattr(A, "_read", site)
    doc = await S.build(None, None, "KAPPA", "What did management say about demand on the last earnings call?", ("free",), one)
    assert read == ["KAPPA"] and doc["type"] == "management"


def _call(pages, sections=None):
    w = who()
    w["call"] = {**w["call"], "article": {"sections": sections or {}}, "pages": PAGES[:2] + pages}
    return w


def test_rule1_line_one_carries_the_figure_asked_for_and_never_says_less_than_its_first_quote():
    q = "What did Kappa's management say about credit cost on the last call?"
    said = "Vikram Sen: Credit costs came in at 52 basis points for the quarter on the whole book."
    with_fig = S.company(_call([said], {"guidance": [{"point": "Credit costs were 52 basis points", "page": 3, "quote": said[12:]}]}), q)
    assert D.validate(with_fig) == [] and "52 basis points" in D.to_text(with_fig).split("\n")[0]
    bare = S.company(_call([said], {"guidance": [{"point": "Credit costs were contained", "page": 3, "quote": said[12:]}]}), q)
    v = blocks(bare, "verdict")[0]
    assert D.validate(bare) == [] and "52 basis points" in v["text"] and v["quoted"]["text"] == blocks(bare, "quote")[0]["items"][0]["text"]


def test_rule2_a_two_part_question_gets_both_parts_or_says_which_the_call_did_not_give():
    q = "What is Kappa's capex plan and how is it funded?"
    none = S.company(_call(["Vikram Sen: We are adding new capacity with a second packing line at the Pune plant this year."]), q)
    assert "gave no figure for its capex plan, and didn't say how it's funded" in blocks(none, "verdict")[0]["text"]
    amount = "Vikram Sen: The new plant will cost Rs 400 crore and should start in Q3 FY28."
    unfunded = S.company(_call([amount], {"capex": [{"point": "The new plant will cost Rs 400 crore", "page": 3, "quote": amount[12:]}]}), q)
    assert "Kappa's management didn't say how its capex plan is funded; its chief financial officer said that the new plant will cost" in blocks(unfunded, "verdict")[0]["text"]
    funds = "Asha Rao: The whole plant will be paid for from internal accruals, with no new debt at all."
    both = S.company(_call([amount + " " + funds], {"capex": [{"point": "The new plant will cost Rs 400 crore", "page": 3, "quote": amount[12:]},
                                                             {"point": "It is to be paid for from internal accruals, with no new debt", "page": 3, "quote": funds[10:]}]}), q)
    lead = blocks(both, "verdict")[0]["text"]
    assert D.validate(both) == [] and "didn't say" not in lead and "internal accruals" in lead and "{" in lead      # the amount a cell


def test_rule3_reported_is_not_guided():
    said = "Vikram Sen: Credit costs were low at 48 basis points in the quarter across the book."
    doc = S.company(_call([said], {"guidance": [{"point": "Credit costs were low at 48 basis points", "page": 3, "quote": said[12:]}]}),
                    "What is Kappa's management guiding on credit cost?")
    assert blocks(doc, "verdict")[0]["text"].startswith("On the call of 28 Oct 2026 (Q2 FY27), Kappa's management gave no guidance on credit cost; its chief financial officer said that credit costs were low at")
    ahead = said + " We expect credit costs to stay within that range through the next year."
    doc = S.company(_call([ahead], {"guidance": [{"point": "Credit costs were low at 48 basis points", "page": 3, "quote": said[12:]}]}),
                    "What is Kappa's management guiding on credit cost?")
    assert "gave no guidance" not in blocks(doc, "verdict")[0]["text"]


def test_rule4_a_quote_is_on_the_subject_and_stands_alone():
    assert not S.on_subject("capex", "We are also investing in our brand and in customer acquisition this year.")
    assert S.on_subject("capex", "We are investing in a new plant and more capacity at the Nashik site.")
    assert S.leans("We are seeing better across most of these portfolios on the slippages, so it's not mix.")
    assert not S.leans("Demand in rural markets was firm, and these markets will grow again next year.")


def test_rule5_one_products_share_is_never_told_as_the_companys():
    said = "Asha Rao: How much market share we can get for the new molecule is linked with the final clinical outcome we will get."
    doc = S.company(_call([said]), "Is Kappa gaining or losing market share?")
    assert blocks(doc, "verdict")[0]["text"] == "On the call of 28 Oct 2026 (Q2 FY27), Kappa's management gave no figure for its market share."
    assert not blocks(doc, "quote")


def test_rule6_a_point_below_never_only_points_at_a_page_nor_repeats_a_quote():
    for q in ("What did management say about demand on the last earnings call?", "What is Kappa's capex plan and how is it funded?"):
        doc = S.company(who(), q)
        shown = {i["text"] for b in blocks(doc, "quote") for i in b["items"]}
        for b in blocks(doc, "points"):
            for p in b["items"]:
                assert "its page is in the source" not in p["meaning"] and not any(t in p["meaning"] for t in shown)


def test_rule7_pdf_spacing_is_mended_by_moving_spaces_only():
    vocab = S.vocabulary("the the the both both we we we into in in to to to broad-based results")
    for raw, good in (("Against this, th e market grew", "Against this, the market grew"), ("Overall , the price held", "Overall, the price held"),
                      ("growth is 2% YoY .in constant currency", "growth is 2% YoY. in constant currency"), ("w e saw b oth", "we saw both"),
                      ("we went in to the market", "we went in to the market")):          # "in" and "to" both stand as words: never joined
        out = S.mend(raw, vocab)
        assert out == good and out.replace(" ", "") == raw.replace(" ", "")


def test_rule8_a_part_too_long_is_shortened_at_a_clause_not_dropped():
    assert S._fit("The prepaid price change has played out, and the company is now looking at all the other levers it has for growth", 9) == "The prepaid price change has played out."
    long = ("Vikram Sen: The price increase taken across the whole portfolio in the second quarter has fully played out in the market, "
            "and we are now looking at all the other levers for steady growth over the coming quarters.")
    doc = S.company(_call([long], {"margins": [{"point": "The price increase taken across the portfolio in the second quarter has fully played out, and the company is now looking at all the other levers for steady growth", "page": 3, "quote": long[12:]}]}),
                    "Is Kappa's growth coming from volume or price?")
    lead = blocks(doc, "verdict")[0]["text"]
    assert "Kappa's management gave no split between volume and price; its chief financial officer said that the price increase" in lead and D.words_in(lead, doc["cells"]) <= 45


def test_gave_no_is_said_of_the_whole_call_so_its_subject_is_the_management():
    doc = S.company(_call(["Vikram Sen: We are adding new capacity with a second packing line at the Pune plant this year."]), "What is Kappa's capex plan and how is it funded?")
    assert blocks(doc, "verdict")[0]["text"].startswith("On the call of 28 Oct 2026 (Q2 FY27), Kappa's management gave no figure")


def test_a_later_sentence_that_tempers_the_first_is_told_in_line_one_and_one_that_does_not_is_not():
    q = "What did management say about demand on the last earnings call?"
    good = "Asha Rao: Demand in the snacks business stayed healthy through the quarter, particularly in the large cities."
    soft = "Asha Rao: I would not call it high growth demand, but we have a steady demand in snacks."
    same = "Asha Rao: Demand for our new pack sizes has also been strong in every region we sell in."
    pts = lambda second: {"demand": [{"point": "Demand in the snacks business stayed healthy, particularly in large cities", "page": 3, "quote": good[10:]},
                                     {"point": second[0], "page": 3, "quote": second[1][10:]}]}
    tempered = S.company(_call([good + " " + soft], pts(("Demand is steady rather than high-growth", soft))), q)
    lead = blocks(tempered, "verdict")[0]["text"]
    assert D.validate(tempered) == [] and lead.endswith("though it was described as steady rather than high-growth.") and " he " not in lead
    assert blocks(tempered, "quote")[0]["items"][1]["text"] == soft[10:]
    plain = S.company(_call([good + " " + same], pts(("Demand for new pack sizes has been strong", same))), q)
    assert "though" not in blocks(plain, "verdict")[0]["text"]


def test_the_questions_own_word_comes_first_and_an_order_book_answer_is_told_as_one():
    q = "What did management say about demand on the last earnings call?"
    figs = "Asha Rao: Revenue rose 40% in the metros and 25% in rural markets in the half year."
    judge = "Asha Rao: Turning to demand, the festive season has been encouraging across our stores."
    doc = S.company(_call([figs + " " + judge], {"demand": [{"point": "Revenue rose 40% in metros and 25% in rural markets", "page": 3, "quote": figs[10:]},
                                                            {"point": "The festive season has been encouraging", "page": 3, "quote": judge[10:]}]}), q)
    assert "said that the festive season has been encouraging" in blocks(doc, "verdict")[0]["text"]
    assert [i["text"] for i in blocks(doc, "quote")[0]["items"]] == [judge[10:], figs[10:]]          # the figures stand as its evidence
    book = "Asha Rao: Our balance order book stands at approximately Rs 812.40 crores across the three businesses."
    doc = S.company(_call([book], {"demand": [{"point": "Its balance order book is about Rs 812.40 crore", "page": 3, "quote": book[10:]}]}), q)
    lead = blocks(doc, "verdict")[0]["text"]
    assert D.validate(doc) == [] and lead.startswith("On demand, Kappa's management pointed to its order book on the call of 28 Oct 2026 (Q2 FY27): about {")
    assert D.to_text(doc).split("\n")[0].endswith("about \u20b9812 crore.")


def test_the_outlook_gives_every_guidance_the_call_gave_and_a_call_with_no_card_takes_the_quarter_its_transcript_names():
    rev = "Vikram Sen: Our revenue growth guidance for the year is now 4% to 6% in constant currency."
    mar = "Vikram Sen: Our operating margin guidance remains at 18% to 20% for the year as a whole."
    w = _call([rev + " " + mar, "Asha Rao: That was the Q2 FY27 call; Q2 FY27 was a good quarter."], {"guidance": [
        {"point": "Revenue growth guidance for the year is 4% to 6% in constant currency", "page": 3, "quote": rev[12:]},
        {"point": "The operating margin guidance was kept at 18% to 20%", "page": 3, "quote": mar[12:]}]})
    w["cards"] = []
    doc = S.company(w, "What did management say about the outlook on the last call?")
    text = D.to_text(doc).split("\n")[0]
    assert D.validate(doc) == [] and "4% to 6%" in text and "18% to 20%" in text and "(Q2 FY27)" in text


def test_a_second_quote_must_add_something():
    q = "What did management say about demand on the last earnings call?"
    own = "Asha Rao: Demand for our biscuits stayed strong in the quarter across all our channels."
    eco = "Asha Rao: In India, the economic activity remained resilient, supported by domestic consumption."
    doc = S.company(_call([own + " " + eco], {"demand": [{"point": "Demand for its biscuits stayed strong", "page": 3, "quote": own[10:]},
                                                         {"point": "Economic activity stayed resilient", "page": 3, "quote": eco[10:]}]}), q)
    assert [i["text"] for i in blocks(doc, "quote")[0]["items"]] == [own[10:]]


def test_what_finlit_does_hold_is_offered_when_the_call_gave_no_figure():
    said = "Asha Rao: How much market share we can get for the new molecule is linked with the final clinical outcome we will get."
    w = _call([said])
    w["registry"] = {"company": {"kpis": {"india_revenue": [{"value": 1200.0, "periodEnd": "2026-09-30"}]}}}
    doc = S.company(w, "Is Kappa gaining or losing market share?")
    assert blocks(doc, "followups")[0]["items"][0]["text"] == "How have Kappa's India sales grown?"
    assert "India sales" not in str(blocks(S.company(_call([said]), "Is Kappa gaining or losing market share?"), "followups"))


def test_a_sentence_on_the_economy_or_one_joined_by_however_never_tempers():
    q = "What did management say about demand on the last earnings call?"
    own = "Asha Rao: Demand for our biscuits stayed strong in the quarter across all our channels."
    eco = "Asha Rao: In India, however, demand in the economy was not as broad as a year ago."
    joined = "Asha Rao: When I look at demand, however, we continue to see new stores picking up."
    for other in (eco, joined):
        doc = S.company(_call([own + " " + other], {"demand": [{"point": "Demand for its biscuits stayed strong", "page": 3, "quote": own[10:]},
                                                               {"point": "Demand is picking up in new stores", "page": 3, "quote": other[10:]}]}), q)
        assert "though" not in blocks(doc, "verdict")[0]["text"]


def test_a_second_quote_with_a_figure_adds_only_the_figure_the_subject_asks_for():
    q = "What did management say about demand on the last earnings call?"
    own = "Asha Rao: Rural demand for our biscuits stayed strong in the quarter across all channels."
    reach = "Asha Rao: Our direct reach in rural markets has gone up by more than 1.5x over two years."
    grew = "Asha Rao: Rural volumes grew 9% in the quarter, ahead of the urban markets we serve."
    for other, kept in ((reach, False), (grew, True)):
        doc = S.company(_call([own + " " + other], {"demand": [{"point": "Rural demand for its biscuits stayed strong", "page": 3, "quote": own[10:]},
                                                               {"point": "Its rural reach widened", "page": 3, "quote": other[10:]}]}), q)
        assert (other[10:] in [i["text"] for i in blocks(doc, "quote")[0]["items"]]) is kept


def test_didnt_say_how_its_funded_only_when_the_whole_call_holds_no_word_of_funding():
    q = "What is Kappa's capex plan and how is it funded?"
    plan = "Vikram Sen: We are adding new capacity with a second packing line at the Pune plant this year."
    assert "didn't say how it's funded" in blocks(S.company(_call([plan]), q), "verdict")[0]["text"]
    for elsewhere in ("Analyst One: What is the net debt at the end of the half?", "Asha Rao: Our return on equity improved again this half."):
        lead = blocks(S.company(_call([plan, elsewhere]), q), "verdict")[0]["text"]
        assert "funded" not in lead and lead.startswith("On the call of 28 Oct 2026 (Q2 FY27), Kappa's management gave no figure for its capex plan")


def test_com10_says_when_no_one_on_the_call_mentioned_acquisitions():
    q = "Is the company's growth coming from volume, price or acquisitions?"
    said = "Vikram Sen: Volumes grew 6% and we took a price increase of about 3% in the quarter."
    pts = {"margins": [{"point": "Volumes grew 6%, with a price increase of about 3%", "page": 3, "quote": said[12:]}]}
    assert "didn't mention acquisitions" in blocks(S.company(_call([said], pts), q), "verdict")[0]["text"]
    lead = blocks(S.company(_call([said, "Analyst One: Any plans for acquisitions in the south?"], pts), q), "verdict")[0]["text"]
    assert "acquisitions" not in lead


def test_com17_says_when_no_plan_was_given_for_the_years_asked():
    q = "What is the company's capex plan for the next three years, and how will it be funded?"
    done = "Vikram Sen: On the capex front, the Rs 400 crore programme is nearly complete and was funded from internal accruals."
    pts = {"capex": [{"point": "The Rs 400 crore programme is nearly complete and was funded from internal accruals", "page": 3, "quote": done[12:]}]}
    doc = S.company(_call([done], pts), q)
    assert D.validate(doc) == [] and "Kappa's management gave no three-year capex plan; its chief financial officer said" in blocks(doc, "verdict")[0]["text"]
    ahead = done + " Over the next three years we plan capex of Rs 900 crore across two plants."
    assert "capex plan" not in blocks(S.company(_call([ahead], pts), q), "verdict")[0]["text"]


def test_bnk10_the_trend_from_the_filings_stands_beside_what_was_said():
    q = "What is the bank's credit cost trend, and what is management guiding?"
    said = "Vikram Sen: Credit costs were low at 48 basis points in the quarter across the book."
    w = _call([said], {"guidance": [{"point": "Credit costs were low at 48 basis points", "page": 3, "quote": said[12:]}]})
    doc_ = {"link": "https://nsearchives.nseindia.com/corporate/KAPPA_deck.pdf", "title": "Kappa Foods: investor presentation", "filed": "2026-10-28", "page": 9}
    w["registry"] = {"company": {"kpis": {"credit_cost": [{"value": v, "periodEnd": e, "quarter": qn, "document": doc_} for v, e, qn in
                                                          ((0.52, "2026-03-31", "Q4 FY26"), (0.50, "2026-06-30", "Q1 FY27"), (0.48, "2026-09-30", "Q2 FY27"))]}}}
    doc = S.company(w, q)
    assert D.validate(doc) == []
    assert any(p["about"] == "trend" for b in blocks(doc, "points") for p in b["items"])
    assert "Q4 FY26 0.52%, Q1 FY27 0.50%, Q2 FY27 0.48%" in D.to_text(doc)
    assert not blocks(S.company(_call([said], {"guidance": [{"point": "Credit costs were low at 48 basis points", "page": 3, "quote": said[12:]}]}), q), "points")


def test_a_quote_is_a_whole_sentence_ending_in_its_stop():
    said = "Asha Rao: We don't see any credit cost impact from the new rules on our book"
    w = _call([said])
    doc = S.company(w, "What did management say about credit cost on the last call?")
    assert not blocks(doc, "quote")


def test_guidance_asked_puts_the_period_ahead_first_and_with_no_point_line_one_quotes_it():
    q = "What is the bank's credit cost trend, and what is management guiding?"
    now = "Asha Rao: Overall it was a strong quarter across all key metrics, including credit cost and growth."
    ahead = "Asha Rao: And we are reasonably comfortable with the credit cost outlook for FY28."
    doc = S.company(_call([now + " " + ahead]), q)
    v = blocks(doc, "verdict")[0]
    assert D.validate(doc) == [] and blocks(doc, "quote")[0]["items"][0]["text"] == ahead[10:]
    assert v["text"].endswith("said \u201cwe are reasonably comfortable with the credit cost outlook for FY28.\u201d") and v["quoted"]["text"] == ahead[10:]


def test_line_one_leads_with_a_sentence_short_enough_to_quote():
    q = "What is the bank's credit cost trend, and what is management guiding?"
    long = ("Asha Rao: Overall I would just say that the first half shows that we will keep growing the book in every segment, in every city and in every "
            "product line that we run, while credit costs and the cost of funds and the opex all stay where we have guided them for the year as a whole and beyond.")
    ahead = "Asha Rao: And we are reasonably comfortable with the credit cost outlook for FY28."
    doc = S.company(_call([long + " " + ahead]), q)
    assert D.validate(doc) == [] and blocks(doc, "quote")[0]["items"][0]["text"] == ahead[10:] and "quoted" in blocks(doc, "verdict")[0]
