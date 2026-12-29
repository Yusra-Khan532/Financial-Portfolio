import pytest
"""The company-facts answers (finlit/ask/answerfacts.py): every document passes the contract, says what is not held, and types no figure."""
from finlit.ask import answerdoc as D
from finlit.ask import answerfacts as AF


def _cell(v, period, page=4):
    return {"period": period, "revenueCr": v, "basis": "consolidated", "document": {"kind": "Results filing", "filed": "2026-10-17", "page": page,
            "link": "https://example.invalid/r.pdf"}, "src": {"doc": f"Reliance Industries, results for {period}", "url": "https://example.invalid/r.pdf"}}


def _mix(geo=False):
    segs = [("Oil to Chemicals (O2C)", 160000.0), ("Retail", 79000.0), ("Digital Services", 41000.0), ("Oil and Gas", 5400.0), ("Others", 3.0)]
    body = {"mix": {"business": {"quarters": ["Q2 FY27", "Q1 FY27"], "years": ["FY26"],
                                 "segments": [{"segment": n, "quarters": [_cell(v, "Q2 FY27"), {"share": None, "reason": "x"}], "years": [{"share": None, "reason": "y"}]}
                                              for n, v in segs]}},
            "missing": {"geography": {"reason": "not_printed", "why": "Reliance Industries's quarterly results print its segments by business, not by "
                                                                    "geography; an annual report gives revenue by geography."}}}
    if geo:
        body["mix"]["geography"] = {"quarters": [], "years": ["FY26"], "segments": [{"segment": n, "quarters": [], "years": [_cell(v, "FY26", 210)]}
                                                                                   for n, v in (("India", 700000.0), ("Outside India", 280000.0))]}
        body["missing"] = {}
    return {"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance", "mix": body}


def test_segments_give_a_table_a_bar_chart_and_shares_worked_from_the_cells_shown():
    doc = AF.mix(_mix(), "What is Reliance's revenue split by segment and by geography?")
    assert D.validate(doc) == [], D.validate(doc)
    kinds = [b["kind"] for b in doc["blocks"]]
    assert kinds[:4] == ["verdict", "scope", "table", "chart"] and "nothold" in kinds
    text = D.to_text(doc)
    assert "Oil to Chemicals" in text and "O2C" not in text and AF.LITTLE in text
    assert "geography" in [b for b in doc["blocks"] if b["kind"] == "nothold"][0]["text"]
    share = [c for k, c in doc["cells"].items() if k.endswith(".share")][0]
    assert share["derived"]["op"] == "share"


def test_geography_is_the_second_table():
    doc = AF.mix(_mix(geo=True), "What is Reliance's revenue split by segment and by geography?")
    assert D.validate(doc) == [], D.validate(doc)
    tables = [b for b in doc["blocks"] if b["kind"] == "table"]
    assert len(tables) == 2 and "geography" in tables[1]["title"] and "nothold" not in [b["kind"] for b in doc["blocks"]]


def test_nothing_read_is_said_with_the_routes_reason():
    none = AF.mix({"symbol": "X", "name": "X Ltd", "short": "X", "mix": {"mix": {}, "missing": {}}}, "segments?")
    assert D.validate(none) == [] and none["blocks"][0]["text"] == "FinLit hasn't read X's revenue by segment yet." and not none["cells"]
    one = AF.mix({"symbol": "X", "name": "X Ltd", "short": "X", "mix": {"mix": {}, "missing": {"business": {"reason": "not_printed", "document": {
        "filed": "2026-11-10", "link": "https://example.invalid/r.pdf"}}}}}, "segments?")
    assert D.validate(one) == [] and one["blocks"][0]["text"].startswith("FinLit found no segment table it could read in X's results filing of 10 Nov 2026.")


from datetime import date  # noqa: E402

TODAY = date(2026, 12, 27)
NOTICE = {"item_date": date(2026, 12, 22), "category": "Board Meeting Intimation", "link": "https://example.invalid/n.pdf",
          "title": "Board Meeting Intimation for Financial Results",
          "lead": "HDFC Bank Limited has informed the Exchange about Board Meeting to be held on 16-Jan-2027 to inter-alia consider and approve the "
                  "Unaudited Financial results for the quarter ended December 31, 2026."}
OUTCOME = {"item_date": date(2026, 10, 18), "category": "Outcome of Board Meeting", "title": "Outcome of Board Meeting",
           "lead": "Board meeting held on 18-Oct-2026 approved the financial results.", "link": "https://example.invalid/o.pdf"}
RECORD = {"item_date": date(2026, 6, 20), "category": "Record Date", "title": "Record date for dividend",
          "lead": "The Company has fixed 25-Jul-2026 as the record date for the purpose of final dividend.", "link": "https://example.invalid/rd.pdf"}
Q37 = "When are the next results, and what is the record date for the dividend?"


def _who(**kw):
    return {"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "calendar": [date(2026, 10, 18)], "filings": [], **kw}


def test_a_notice_of_a_board_meeting_is_read_and_an_outcome_is_not():
    n = AF.meeting_notice(NOTICE["category"], NOTICE["title"], NOTICE["lead"], NOTICE["item_date"])
    assert n == {"on": date(2027, 1, 16), "changed": False}
    assert AF.meeting_notice(OUTCOME["category"], OUTCOME["title"], OUTCOME["lead"], OUTCOME["item_date"]) is None
    assert AF.meeting_notice("Board Meeting Intimation", "Board Meeting Intimation", "to consider raising of funds on 10-Jan-2027", TODAY) is None


def test_line_one_gives_the_date_from_the_companys_own_notice_and_names_it():
    doc = AF.dates(_who(filings=[NOTICE, OUTCOME, RECORD], calendar=[date(2026, 10, 18), date(2027, 1, 16)]), Q37, TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert v.startswith("HDFC Bank's board meets on 16 Jan 2027 to consider its results, by its own notice to the exchange.")
    assert "Its last results came on 18 Oct 2026." in v and "the last was 25 Jul 2026" in v
    assert "Its notice of 22 Dec 2026" in D.to_text(doc)


def test_the_calendar_alone_is_named_as_the_calendar_and_nothing_announced_is_said_so():
    doc = AF.dates(_who(calendar=[date(2026, 10, 18), date(2027, 1, 16)]), "When are its next results?", TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    assert "by the results calendar" in doc["blocks"][0]["text"]
    doc = AF.dates(_who(calendar_ended=True), Q37, TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert v.startswith("FinLit has no date for the next results yet: it found none in HDFC Bank's notices to the exchange up to 27 Dec 2026.")
    assert "calendar" not in v
    assert "No record date for the dividend is announced in its filings." in v
    bare = AF.dates({"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "filings": [], "calendar": [], "events": []}, "When are its next results?", TODAY)
    text = D.to_text(bare)
    assert D.validate(bare) == [] and text.startswith("FinLit has no date for the next results yet")
    assert "found no date" not in text and "The date appears among HDFC Bank's exchange filings once the company files it." in text   # said once


PAGES = ["Cover", "Risk management. Competition from new entrants could put pressure on our margins in consumer electronics. "
         "Dependence on a few large customers may affect revenue if any of them moves its orders. "
         "Shortage of semiconductor chips could disrupt production and delay deliveries.",
         "Independent Auditor's Report. In our opinion, the accompanying standalone financial statements give a true and fair view; "
         "we have issued an unmodified opinion on these statements."]
ANNUAL = {"kind": "Annual report", "filed": "2026-08-05", "link": "https://example.invalid/ar.pdf", "pages": PAGES, "article": {"sections": {
    "risks": [{"point": "x", "page": 2, "quote": "Competition from new entrants could put pressure on our margins in consumer electronics."},
              {"point": "x", "page": 2, "quote": "Dependence on a few large customers may affect revenue if any of them moves its orders."},
              {"point": "x", "page": 2, "quote": "Shortage of semiconductor chips could disrupt production and delay deliveries."},
              {"point": "x", "page": 3, "quote": "A sentence that is not on its page at all, anywhere."}],
    "auditor": [{"point": "x", "page": 3, "quote": "we have issued an unmodified opinion on these statements."}]}}}
FILINGS = [{"item_date": date(2026, 9, 1), "line": "Management change", "title": "Appointment of Mr A Kumar as Chief Financial Officer under Regulation 30 of SEBI LODR",
            "link": "https://example.invalid/m1.pdf"},
           {"item_date": date(2026, 3, 2), "line": "Management change", "title": "Resignation of Ms B Rao as Company Secretary", "link": "https://example.invalid/m2.pdf"}]


def _co(**kw):
    return {"symbol": "DIXON", "name": "Dixon Technologies", "short": "Dixon", **kw}


def test_risks_are_the_companys_own_words_checked_on_their_page_never_ranked():
    doc = AF.words(_co(annual=ANNUAL), "risks", "What are the main risks to this company's business?")
    assert D.validate(doc) == [], D.validate(doc)
    text = D.to_text(doc)
    assert "Competition from new entrants" in text and "not on its page" not in text
    assert "doesn't rank these risks" in text and "main" not in doc["blocks"][0]["text"]


def test_the_auditors_kind_of_opinion_only_when_its_word_stands_in_the_sentence():
    doc = AF.words(_co(annual=ANNUAL, filings_since=date(2025, 1, 2)), "auditor", "Has the auditor resigned or qualified the accounts recently?")
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert "gives an unmodified opinion" in v and "No auditor's resignation or change" in v
    held_none = AF.words(_co(annual=ANNUAL), "auditor", "Has the auditor resigned?")["blocks"][0]["text"]
    assert held_none.endswith("FinLit holds none of its exchange filings yet, so it can't say whether its auditor changed.")
    bare = {**ANNUAL, "article": {"sections": {"auditor": [{"point": "x", "page": 3, "quote": "In our opinion, the accompanying standalone financial statements give a true and fair view"}]}}}
    v = AF.words(_co(annual=bare), "auditor", "auditor qualified?")["blocks"][0]["text"]
    assert "don't name the kind of opinion" in v and "clean" not in v


def test_management_changes_come_from_the_filings_with_the_rule_left_out_of_the_title():
    assert AF.plain_title("Appointment of Mr A Kumar as Chief Financial Officer under Regulation 30 of SEBI LODR") == \
        "Appointment of Mr A Kumar as Chief Financial Officer"
    doc = AF.words(_co(filings=FILINGS), "management", "Who runs the company, and what is their track record?")
    assert D.validate(doc) == [], D.validate(doc)
    assert "FinLit holds no list of its directors" in doc["blocks"][0]["text"]
    assert [b["kind"] for b in doc["blocks"]].count("timeline") == 1


@pytest.mark.parametrize("claims,said", [([{"point": "x"}], True), ([], False), (None, False)])
def test_the_people_s_promises_are_named_only_where_the_tracker_holds_them(claims, said):
    call = {"filed": "2026-10-20", "link": "https://example.invalid/call.pdf", "article": {}, "pages": ["Management: Ms. Priya Nair - Chief Executive Officer; Mr. Ashok Rao - Chief Financial Officer"]}
    doc = AF.words(_co(call=call, claims=claims), "management", "Who runs the company, and what is their track record?")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "FinLit doesn't score people." in text and ("promised on its calls" in text) is said


def test_nothing_read_is_no_document_and_asks_are_told_apart():
    none = AF.words(_co(), "contingent", "contingent liabilities?")
    assert D.validate(none) == [] and none["blocks"][0]["text"] == "FinLit hasn't read the contingent liabilities note of Dixon's newest annual report yet."
    listed = AF.words(_co(filings=[{"item_date": date(2026, 8, 5), "category": "Annual Report", "title": "Annual Report 2025-26", "link": "https://example.invalid/ar26.pdf"},
                                   {"item_date": date(2026, 8, 1), "title": "Intimation of the annual report's dispatch", "link": "https://example.invalid/x.pdf"}]),
                      "risks", "What are the main risks to its business?")
    t = D.to_text(listed)
    assert D.validate(listed) == [] and listed["blocks"][0]["text"] == "FinLit hasn't read the risks section of Dixon's newest annual report yet."
    assert "FinLit hasn't read the filing of 5 Aug 2026 yet." in t and "https://example.invalid/ar26.pdf" in str(listed)
    assert AF.listed_report(_co(annual={"filed": "2026-08-05"}, filings=[{"item_date": date(2026, 8, 5), "title": "Annual Report", "link": "l"}])) is None
    assert "notes to the accounts" in D.to_text(none) and len(none["cells"]) == 0
    assert AF.asked_words("What are the contingent liabilities, and are any of them material?") == "contingent"
    assert AF.asked_words("Are there related-party transactions worth knowing about?") == "related_parties"
    assert AF.asked_words("Has the auditor resigned or qualified the accounts recently?") == "auditor"


def _paints(n=4, main=None, basis="consolidated"):
    rows = [("ASIANPAINT", "Asian Paints", 33000.0), ("BERGEPAINT", "Berger Paints", 11500.0), ("KANSAINER", "Kansai Nerolac", 7800.0),
            ("INDIGOPNTS", "Indigo Paints", 1300.0), ("SHALPAINTS", "Shalimar Paints", 600.0)][:n]
    return {"symbol": "ASIANPAINT", "name": "Asian Paints", "short": "Asian Paints", "main": main or {"held": False},
            "group": {"industry": "Paints", "rows": [{"symbol": s, "name": nm, "revenue_cr": v, "period": "FY26",
                                                      "basis": basis if s == "INDIGOPNTS" else "consolidated"} for s, nm, v in rows]}}


def test_market_share_is_said_not_held_first_then_the_share_of_the_listed_group_named_so():
    doc = AF.market_share(_paints(), "What is Asian Paints' market share, and how has it changed?")
    assert D.validate(doc) == [], D.validate(doc)
    v, t = doc["blocks"][0]["text"], D.to_text(doc)
    assert v.startswith("FinLit doesn't hold Asian Paints' market share")
    assert "Among the 4 listed companies FinLit covers in Paints, Asian Paints had" in t and "not of the whole market" in t
    assert "whole revenue from operations" in t and "other businesses included" in t
    assert "FinLit holds no segment table for Asian Paints, so its whole revenue is counted" in t
    alone = AF.market_share(_paints(2), "market share?")
    assert D.validate(alone) == [] and [b["kind"] for b in alone["blocks"]] == ["verdict", "scope", "nothold", "sources", "followups"]


def test_a_company_of_several_businesses_gets_no_group_share_and_its_own_accounts_are_named():
    many = AF.market_share(_paints(main={"held": True, "share": 52.7, "segment": "Decorative", "label": "FY26"}), "market share?")
    assert D.validate(many) == [] and "Among" not in D.to_text(many) and "has several businesses" in D.to_text(many)
    assert many["blocks"][-1]["items"][0]["text"] == "What are Asian Paints' business segments and how much does each bring in?"
    unknown = AF.market_share(_paints(main={"held": True, "share": None, "segment": None, "label": "FY26"}), "market share?")
    assert "Among" not in D.to_text(unknown)
    one = AF.market_share(_paints(main={"held": True, "share": 88.0, "segment": "Decorative", "label": "FY26"}, basis="standalone"), "market share?")
    t = D.to_text(one)
    assert D.validate(one) == [] and "Decorative brought in most of Asian Paints' segment revenue in FY26." in t
    assert "FinLit holds Indigo Paints's own accounts only" in t or "FinLit holds Indigo Paints' own accounts only" in t
    assert AF.main_part({"mix": {"business": {"years": ["FY26", "FY25"], "segments": [
        {"segment": "A", "years": [{"revenueCr": 90.0, "basis": "consolidated"}, {"revenueCr": 80.0, "basis": "consolidated"}]},
        {"segment": "B", "years": [{"revenueCr": 10.0, "basis": "consolidated"}, {"revenueCr": 9.0, "basis": "consolidated"}]}]}}})["share"] == 90.0
    assert AF.main_part(None) == {"held": False}


def test_pay_against_the_median_is_not_held_and_says_where_it_is_printed():
    doc = AF.pay(_co(annual=ANNUAL), "How much is the CEO paid compared with the median employee?")
    assert D.validate(doc) == [], D.validate(doc)
    assert "doesn't hold the ratio" in doc["blocks"][0]["text"] and "directors' report" in doc["blocks"][0]["text"]
    assert doc["blocks"][-2]["items"][0]["link"] == "https://example.invalid/ar.pdf"


INS = {"reader": {"files": {"none": 125, "failed": 5, "not_form": 729, "no_text": 32, "ok": 51}}, "rows": [
    {"person": "Rahul Sharma", "category": "promoter", "direction": "disposed", "shares": 125000, "afterPct": 41.25, "tradeTo": "2026-12-19",
     "filed": "2026-12-22", "formName": "Insider trade (Form C)", "link": "https://example.invalid/c1.pdf"},
    {"person": "Asha Rao", "category": "director", "direction": "acquired", "shares": 2000, "tradeTo": "2026-12-02", "filed": "2026-12-04",
     "formName": "Insider trade (Form C)", "link": "https://example.invalid/c2.pdf"}]}


def test_insider_trades_newest_first_and_none_read_is_never_no_trade():
    doc = AF.insiders(_co(insider=INS, insider_since=date(2026, 11, 28)), "Have insiders bought or sold shares recently?")
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert v.startswith("The latest trade FinLit has read: Rahul Sharma (promoter) sold") and "19 Dec 2026" in D.to_text(doc)
    assert "Some insider filings can't be read by FinLit yet, so a trade can be missing." in D.to_text(doc)
    none = AF.insiders(_co(insider={"rows": [], "reader": INS["reader"]}, insider_since=date(2026, 11, 28)), "insiders?")
    assert D.validate(none) == [], D.validate(none)
    assert none["blocks"][0]["text"] == ("FinLit has read no insider or takeover-code trade in Dixon's filings since 28 Nov 2026. That is what "
                                         "FinLit has read, not proof that no insider traded.")


STOCK = {"quote": {"high52": 1720.5, "low52": 1180.0, "price": 1402.35, "asOf": "2026-12-26T10:00:00+05:30"}}
STATS = {"available": True, "from": "2021-12-27", "to": "2026-12-26", "volatility": {"current": 24.6}, "drawdown": {"max": {"pct": -38.2, "date": "2023-03-20"}}}
PRISM = {"observations": {"beta": 1.12, "benchmark": "Nifty 50"}, "technical": {"asOf": "2026-12-24"}}
Q43 = "How volatile is the stock (beta, 52-week range) compared with the market?"


def test_each_plan_sees_what_the_company_page_shows_it_and_a_line_for_the_rest():
    who = _co(stock=STOCK, stats=STATS, prism=PRISM)
    free = AF.volatility(who, Q43, "basic")
    assert D.validate(free) == [], D.validate(free)
    t = D.to_text(free)
    assert "1,180" in t and "24.6" not in t and "1.12" not in t and "38.2" not in t
    assert "part of every paid plan" in t and "FinLit's beta is part of the Gold and Platinum plans." in t and "not held" not in t
    paid = AF.volatility(who, Q43, "silver")
    t = D.to_text(paid)
    assert D.validate(paid) == [] and "24.6%" in t and "38.2%" in t and "1.12" not in t and "Gold and Platinum" in t
    gold = AF.volatility(who, Q43, "gold")
    t = D.to_text(gold)
    assert D.validate(gold) == [] and "| Beta against the Nifty 50 | 1.12 |" in t and "part of" not in t
    assert AF.volatility(who, Q43, "all")["cells"]["beta"]["value"] == 1.12
    assert free["private"] is True and gold["private"] is True


CHECKS = {"fy": "FY26", "basis": "consolidated", "f": {"score": 7}, "m": {"score": -2.41}, "z": {"score": 5.83}}
Q44 = "Are there any accounting red flags in the latest annual report?"


def test_red_flags_lead_with_the_auditors_words_and_give_the_scores_as_scores_by_plan():
    gold = AF.redflags(_co(annual=ANNUAL, checks=CHECKS), Q44, "gold")
    assert D.validate(gold) == [], D.validate(gold)
    t = D.to_text(gold)
    assert gold["blocks"][0]["text"].startswith("FinLit doesn't call accounts clean or find red flags itself; the auditor's report in Dixon's annual report of 5 Aug 2026 gives an unmodified opinion")
    assert "Piotroski F-score" in t and "−2.41" in t and "doesn't call accounts clean" in t and "no red flag" not in t.lower()
    free = AF.redflags(_co(annual=ANNUAL, checks=None), Q44, "basic")
    t = D.to_text(free)
    assert D.validate(free) == [] and "−2.41" not in t and "part of the Gold and Platinum plans" in t
    off = AF.redflags(_co(annual=ANNUAL, checks=False), Q44, "basic")
    assert "part of" not in D.to_text(off)
    nothing = AF.redflags(_co(checks=False), Q44, "basic")
    assert D.validate(nothing) == [] and nothing["blocks"][0]["text"].startswith("FinLit doesn't call accounts clean or find red flags itself, and it hasn't read the auditor's report")


def test_institutions_say_mutual_funds_are_inside_the_indian_institutions():
    import test_answer_holders as TH
    doc = AF.institutions(TH.who(), "Have FIIs or mutual funds been buying or selling this stock?")
    assert D.validate(doc) == [], D.validate(doc)
    assert "Mutual funds are counted inside the Indian institutions" in D.to_text(doc)
    assert doc["blocks"][0]["text"].startswith("Foreign institutions held {fii.now} of ") and "Indian institutions, mutual funds among them, held {dii.now}" in doc["blocks"][0]["text"]
    plain = AF.institutions(TH.who(), "Have FIIs been buying this stock?")
    assert "Mutual funds" not in D.to_text(plain)


def test_each_of_the_sixteen_bank_questions_finds_its_answer():
    import json
    import pathlib
    bank = {q["id"]: q["question"] for q in json.loads((pathlib.Path(AF.__file__).parent / "qbank.json").read_text())["questions"]}
    want = {"COM-02": "mix", "COM-05": "share", "COM-19": "contingent", "COM-25": "management", "COM-26": "pay", "COM-27": "related_parties",
            "COM-28": "auditor", "COM-31": "institutions", "COM-32": "insiders", "COM-37": "dates", "COM-41": "risks", "COM-43": "volatility",
            "COM-44": "redflags", "BNK-06": "npa", "BNK-08": "casa", "BNK-09": "capital"}
    assert {k: AF.asked(bank[k]) for k in want} == want
    for q in ("Should I buy Reliance?", "What is market share?", "Why did the share price fall?", "What is a record date?"):
        assert AF.asked(q) is None, q
    claimed = {k for k, q in bank.items() if AF.asked(q)}
    assert claimed == set(want), sorted(claimed ^ set(want))        # nothing else in the bank: rules, markets, funds and other companies' answers


def _two_bases(subs=None, with_cons=True):
    """FY26 consolidated and FY25 consolidated; a newer quarter only standalone (the reader's own preference shown per period)."""
    def c(v, p, basis):
        return {**_cell(v, p), "basis": basis}
    rows = [("Oil to Chemicals", 560000.0, 590000.0, 400000.0), ("Retail", 330000.0, 300000.0, 0.0), ("Digital Services", 150000.0, 132000.0, 0.0),
            ("Oil and Gas", 22000.0, 25000.0, 21000.0)]
    segs = []
    for n, fy26, fy25, alone in rows:
        q = [c(alone, "Q2 FY27", "standalone")] if alone else [{"share": None, "reason": "x"}]
        y = [c(fy26, "FY26", "consolidated"), c(fy25, "FY25", "consolidated")] if with_cons else [{"share": None}, {"share": None}]
        segs.append({"segment": n, "quarters": q, "years": y})
    who = {"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance",
           "mix": {"mix": {"business": {"quarters": ["Q2 FY27"], "years": ["FY26", "FY25"], "segments": segs}}, "missing": {}}}
    if subs is not None:
        who["subsidiaries"] = subs
    return who


def test_the_groups_table_comes_first_with_its_change_on_a_year():
    doc = AF.mix(_two_bases(subs=True), "What are Reliance's business segments?")
    assert D.validate(doc) == [], D.validate(doc)
    t = D.to_text(doc)
    assert "in FY26" in doc["blocks"][0]["text"] and "alone" not in doc["blocks"][0]["text"]
    table = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert [c["label"] for c in table["columns"]][-1] == "Change on FY25" and "Digital Services grew the fastest on FY25" in t
    assert any(c.get("derived", {}).get("op") == "growth" for c in doc["cells"].values())
    pts = next(b for b in doc["blocks"] if b["kind"] == "points")["items"]
    assert pts[0]["claim"] == "Oil to Chemicals fell by {b.0.dsize} on FY25." and pts[0]["meaning"] == "The segments' revenue added up rose by {b.dsize}."
    assert doc["cells"]["b.dsize"]["value"] == 15000.0 and doc["cells"]["b.0.dsize"]["value"] == 30000.0
    assert all(c["basis"] == "consolidated" for k, c in doc["cells"].items() if k.startswith("b."))


def test_a_group_with_only_its_own_split_read_says_so_and_keeps_that_table_in_the_detail():
    doc = AF.mix(_two_bases(subs=True, with_cons=False), "What are Reliance's business segments?")
    assert D.validate(doc) == [], D.validate(doc)
    assert doc["blocks"][0]["text"].startswith("FinLit hasn't read Reliance's revenue by segment for the whole group")
    table = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert doc["blocks"][0]["text"].endswith("The split below is of the company alone.") and not any(r.get("detail") for r in table["rows"])
    assert table["title"].endswith(", of the company alone, without its subsidiaries")
    assert "chart" not in [b["kind"] for b in doc["blocks"]] and "points" not in [b["kind"] for b in doc["blocks"]]
    plain = AF.mix(_two_bases(subs=None, with_cons=False), "What are Reliance's business segments?")
    assert D.validate(plain) == [] and "of the company alone, without its subsidiaries" in plain["blocks"][0]["text"]
    alone = AF.mix(_two_bases(subs=False, with_cons=False), "What are Reliance's business segments?")        # no group: nothing to be without
    assert D.validate(alone) == [] and "subsidiaries" not in alone["blocks"][0]["text"]


EVENTS = {"actions": [{"date": "2026-07-25", "type": "Final dividend", "title": "Final dividend Rs 22", "amount": 22.0},
                      {"date": "2025-07-20", "type": "Final dividend", "title": "Final dividend Rs 19.5", "amount": 19.5},
                      {"date": "2024-09-01", "type": "Bonus", "title": "Bonus 1:1", "amount": None}]}


def test_the_last_dividend_comes_with_its_amount_ex_date_and_record_date():
    doc = AF.dates(_who(filings=[NOTICE, RECORD], events=EVENTS), Q37, TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert "Its last dividend was {div} a share, ex-date 25 Jul 2026, record date 25 Jul 2026." in v
    assert doc["cells"]["div"]["value"] == 22.0 and "₹22 a share" in D.to_text(doc) and "₹22.00" not in D.to_text(doc)
    plain = AF.dates(_who(events=EVENTS), "When are its next results?", TODAY)
    assert D.validate(plain) == [] and "ex-date 25 Jul 2026." in plain["blocks"][0]["text"]


FIGS = [{"match": "customers", "label": "Share of revenue from its largest customer", "value": 41.2, "unit": "pct", "period": "FY26",
         "source": {"name": "Dixon Technologies, annual report, customer concentration", "link": "https://example.invalid/ar.pdf", "date": "2026-08-05"}}]
INDUSTRY = {"name": "Electronics manufacturing services", "link": "/learn/industries/ems", "date": "2026-11-30",
            "risks": [{"risk": "Thin margins on assembly work", "says": "Most of the value sits with the brand and the chip maker."},
                      {"risk": "Dependence on government incentives", "says": "Production-linked incentives end on fixed dates."}]}


def test_line_one_names_the_risks_whole_in_the_order_listed_with_a_held_figure_beside_one():
    doc = AF.words(_co(annual=ANNUAL, risk_figures=FIGS, industry=INDUSTRY), "risks", "What are the main risks to Dixon's business?")
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert v == ("Dixon's annual report of 5 Aug 2026 names three risks: competition from new entrants, dependence on a "
                 "few large customers and shortage of semiconductor chips.")
    assert "n" not in doc["cells"]                                                             # a count of up to twelve is said in words
    tables = [b for b in doc["blocks"] if b["kind"] == "table"]
    assert len(tables) == 2 and "industry report" in tables[1]["title"] and "41.2%" in D.to_text(doc)
    assert [c["key"] for c in tables[0]["columns"]] == ["risk", "says"]          # one figure in three rows: a line, not a mostly blank column
    note = next(b for b in doc["blocks"] if b["kind"] == "howtoread")["text"]
    assert note.startswith("For dependence on a few large customers: share of revenue from its largest customer was {fig.1} in FY26")
    row = tables[0]["rows"][1]["cells"]
    assert row["risk"]["text"] == "Dependence on a few large customers" and row["says"]["text"].startswith("may affect revenue")
    assert AF.risk_name("Risks relating to the macro-economic environment in which the company and all of its many subsidiaries operate today") == ("", "")
    none = AF.words(_co(industry=INDUSTRY), "risks", "What are the main risks to Dixon's business?")
    assert D.validate(none) == [] and none["blocks"][0]["text"].startswith("FinLit hasn't read the risks section of Dixon's annual report yet.")


def test_a_record_date_question_is_answered_in_line_one():
    rec = {**RECORD, "lead": "The Company has fixed 27-Jun-2026 as the record date for the purpose of final dividend."}
    ev = {"actions": [{"date": "2026-06-27", "type": "Final dividend", "amount": 22.0}]}
    doc = AF.dates(_who(filings=[rec], events=ev), "What is HDFC Bank's record date for the dividend?", TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    assert doc["blocks"][0]["text"] == "No record date for a dividend is announced; its last dividend was {div} a share, ex-date 27 Jun 2026, record date 27 Jun 2026."
    rows = next(b for b in doc["blocks"] if b["kind"] == "table")["rows"]
    assert [r["cells"]["what"]["text"] for r in rows] == ["Last results meeting", "Last dividend, ex-date and record date"]


def test_what_grew_most_leaves_out_a_segment_too_small_to_count():
    who = _two_bases(subs=True)
    who["mix"]["mix"]["business"]["segments"].append({"segment": "Others", "quarters": [{"share": None}], "years": [
        {**_cell(40.0, "FY26"), "basis": "consolidated"}, {**_cell(10.0, "FY25"), "basis": "consolidated"}]})
    t = D.to_text(AF.mix(who, "What are Reliance's segments?"))
    assert "Digital Services grew the fastest" in t and "Others grew" not in t


NEAR_MISSES = [
    "There is no adverse effect on the financial statements.",
    "The matter could have an adverse impact on the company's operations.",
    "The report has not been qualified in respect of this matter.",
    "The company raised funds through a qualified institutional placement during the year.",
    "Our report does not contain any qualified opinion.",
    "We have not issued an adverse opinion.",
    "Our opinion is not modified in respect of this matter.",
    "No qualified opinion has been expressed by the statutory auditors.",
    "The auditors were qualified chartered accountants appointed at the annual general meeting.",
    "Adverse movements in commodity prices may affect margins.",
    "Without qualifying our opinion, we draw attention to Note 42.",
    "The disclaimer in the offer document does not form part of this report.",
]


def test_an_opinion_kind_is_named_only_where_the_auditor_names_it_as_an_opinion():
    for t in NEAR_MISSES:
        assert AF.opinion_kind([t]) is None, t
    assert AF.opinion_kind(["We have issued an unmodified opinion on these statements."]) == "unmodified"
    assert AF.opinion_kind(["In our opinion, an unqualified audit opinion is given."]) == "unmodified"
    assert AF.opinion_kind(["Basis for Qualified Opinion. We draw attention to the matter."]) == "qualified"
    assert AF.opinion_kind(["We do not express an opinion. Basis for Disclaimer of Opinion follows."]) == "disclaimer"
    assert AF.opinion_kind(["We have issued an unmodified opinion.", "Basis for Qualified Opinion."]) is None      # two kinds: none named
    assert AF.opinion_kind(["We have issued an unmodified opinion."], "conclusion") is None
    assert AF.opinion_kind(["Our review gives an unmodified conclusion on the results."], "conclusion") == "unmodified"


def test_a_near_miss_never_reaches_line_one_and_a_results_filing_gives_a_conclusion():
    pages = ["Cover", "The matter could have an adverse impact on the company's operations. Our report does not contain any qualified opinion."]
    art = {**ANNUAL, "pages": pages, "article": {"sections": {"auditor": [
        {"point": "x", "page": 2, "quote": "The matter could have an adverse impact on the company's operations."},
        {"point": "x", "page": 2, "quote": "Our report does not contain any qualified opinion."}]}}}
    doc = AF.words(_co(annual=art, filings_since=date(2025, 1, 2)), "auditor", "Has the auditor qualified the accounts?")
    v = doc["blocks"][0]["text"]
    assert D.validate(doc) == [] and "adverse" not in v and "qualified" not in v and "don't name the kind of opinion" in v
    assert v.endswith("No auditor's resignation or change is among its exchange filings since 2 Jan 2025.")
    rpages = ["Cover", "Based on our review, nothing has come to our attention. We give an unmodified conclusion on the results."]
    res = {"kind": "Results filing", "filed": "2026-10-20", "link": "https://example.invalid/r.pdf", "pages": rpages,
           "article": {"sections": {"auditor": [{"point": "x", "page": 2, "quote": "We give an unmodified conclusion on the results."}]}}}
    doc = AF.words(_co(results=res), "auditor", "Has the auditor qualified the accounts?")
    v = doc["blocks"][0]["text"]
    assert v.startswith("The auditor's limited review report in Dixon's results filing of 20 Oct 2026 gives an unmodified conclusion")
    assert "opinion" not in v and v.endswith("so it can't say whether its auditor changed.")


def test_a_segment_read_before_but_blank_now_stops_the_shares_and_is_named():
    who = _two_bases(subs=True)
    retail = next(s for s in who["mix"]["mix"]["business"]["segments"] if s["segment"] == "Retail")
    retail["years"][0] = {"share": None, "reason": "segment_not_printed"}
    doc = AF.mix(who, "What are Reliance's business segments?")
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert "FinLit hasn't read Retail for FY26, so no shares are worked out." in v and "of the revenue its segments added up to" not in v
    assert not any(k.endswith(".share") for k in doc["cells"]) and "chart" not in [b["kind"] for b in doc["blocks"]]
    table = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert [c["key"] for c in table["columns"]] == ["seg", "rev", "chg"]


def test_the_chart_title_says_the_finding():
    doc = AF.mix(_two_bases(subs=True), "What are Reliance's business segments?")
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert chart["title"] == "Oil to Chemicals brings in about half of Reliance's segment revenue, FY26"
    assert [AF.about_part(x) for x in (97, 50.2, 33, 12)] == ["nearly all", "about half", "about a third", "the largest part"]


def test_a_swing_question_leads_with_the_volatility_the_plan_shows_and_says_what_the_beta_means():
    who = _co(stock=STOCK, stats=STATS, prism=PRISM)
    gold = AF.volatility(who, Q43, "gold")["blocks"][0]["text"]
    assert gold.startswith("Dixon's yearly volatility is {vol}.") and "{beta}: it moved more than the index; one means moving with it." in gold
    assert AF.volatility(who, Q43, "basic")["blocks"][0]["text"].startswith("Dixon's share price ranged")
    assert AF.volatility(who, "What is Dixon's 52-week range?", "gold")["blocks"][0]["text"].startswith("Dixon's share price ranged")


def test_no_bank_question_is_claimed_both_by_what_management_said_and_by_the_facts():
    import importlib
    import json
    import pathlib
    try:
        said = importlib.import_module("finlit.ask.answersaid")
    except ImportError:            # the two answers land in either order; once both are in, this holds them apart
        said = None
    bank = json.loads((pathlib.Path(AF.__file__).parent / "qbank.json").read_text())["questions"]
    both = [q["id"] for q in bank if said and said.asked(q["question"]) and AF.asked(q["question"])]
    assert both == []
    if said:
        assert AF.asked("What did management say about the risks to the business?") is None


def _send(monkeypatch, store, reads):
    """The send path with FinLit's reads faked: what each read was asked for is kept in `reads`."""
    import asyncio

    from finlit.ask import answersend as S

    async def named(*_):
        return ["DIXON"]

    async def company(_gw, sym, *_, **__):
        return {**_co(), "stock": STOCK}

    async def read(_gw, path, _subject, params=None):
        reads.append(path)
        return {"/api/stocks/DIXON/stats": STATS, "/api/prism/reports/latest": PRISM}.get(path)

    async def facts_store(*_):
        return store
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_company", company)
    monkeypatch.setattr(S, "_read", read)
    monkeypatch.setattr(S, "_facts_store", facts_store)
    return lambda q, tier="gold": asyncio.run(S.build(None, q, tier=tier))


def test_the_send_path_gives_the_facts_document_and_reads_only_what_the_plan_opens(monkeypatch):
    reads = []
    build = _send(monkeypatch, {"annual": ANNUAL, "filings": FILINGS, "filings_since": date(2025, 1, 2)}, reads)
    doc = build("What are the main risks to Dixon's business?")
    assert D.validate(doc) == [] and doc["blocks"][0]["text"].startswith("Dixon's annual report of 5 Aug 2026 names")
    free = build("How volatile is Dixon's stock (beta, 52-week range) compared with the market?", tier="basic")
    assert D.validate(free) == [] and free["private"] and reads == []                 # a part the plan leaves out is never read
    assert any(b["kind"] == "plan" and b["plan"] == "gold" for b in free["blocks"]) and "24.6" not in D.to_text(free)
    gold = build("How volatile is Dixon's stock (beta, 52-week range) compared with the market?")
    assert reads == ["/api/stocks/DIXON/stats", "/api/prism/reports/latest"] and "| Beta against the Nifty 50 | 1.12 |" in D.to_text(gold)


@pytest.mark.parametrize("basis, flag", [("consolidated", True), ("standalone", False), ("", None)])
def test_the_send_path_knows_a_group_from_the_statements_finlit_holds(monkeypatch, basis, flag):
    import asyncio

    from finlit.ask import answersend as S
    got = {}

    async def company(_gw, sym, *_, **__):
        return {**_co(), "fin": {"meta": {"statement": basis}}}

    def answer(who, *_):
        got.update(who)
        return None
    _send(monkeypatch, {}, [])
    monkeypatch.setattr(S, "_company", company)
    monkeypatch.setattr(S.answerfacts, "answer", answer)
    asyncio.run(S.build(None, "What are the main risks to Dixon's business?"))
    assert got["subsidiaries"] is flag


def test_the_send_path_leaves_it_to_the_plain_answer_when_the_documents_cant_be_read(monkeypatch):
    build = _send(monkeypatch, None, [])
    doc = build("What are the main risks to Dixon's business?")
    assert doc is None or not doc["blocks"][0]["text"].startswith("FinLit hasn't read")


def test_a_condition_before_could_or_may_is_never_a_risks_name():
    assert AF.risk_name("Any delay in approvals may hold up new projects.")[0] == "Any delay in approvals"
    for said in ("If the rupee weakens, margins may come under pressure.", "When interest rates rise, demand for loans could slow.",
                 "Should the monsoon fail, rural sales may decline.", "Where a customer delays payment, cash flow may suffer.",
                 "Our ability to pass on costs is limited and margins could fall.", "Unless approvals are renewed, the plant may have to close."):
        assert AF.risk_name(said) == ("", ""), said                         # quoted whole
        assert AF.risk_name(said, "Currency and input costs")[0] == "Currency and input costs", said      # or the article's own point


def test_the_end_of_the_period_a_notice_is_about_is_never_the_meetings_day():
    for said in ("results for the quarter ended 31 December on January 22, 2027", "results for the quarter ended December 31 on 22 January 2027",
                 "quarter ended 31.12.26 on 22/01/2027", "Q3 ended December 31, 2026 on January 22, 2027",
                 "results for the quarter ended Dec 31, 2026 on Jan 22, 2027", "results for the quarter and nine months ended Dec 31, 2026 on Jan 22, 2027",
                 "results for the quarter ended December, 31 2026 on January 22, 2027", "results for the quarter ended December 2026 on 22 January 2027",
                 "results for the half year ended 31st December, 2026 on 22-Jan-2027", "H1 ended 31-12-2026, meeting on 22.01.2027",
                 "results for the period ending on the 31st of December 2026, on 22nd January, 2027",
                 "Q3FY27 ended 31st December 2026 on 22nd January 2027", "Q3 & 9M FY27 ended December 31, 2026 on January 22, 2027",
                 "quarter ended as on December 31, 2026 on January 22, 2027"):
        got = AF.meeting_notice("Board Meeting Intimation", "Board Meeting Intimation for Financial Results", said, date(2026, 12, 24))
        assert got and got["on"] == date(2027, 1, 22), said


class _Pool:
    """A store whose classification table holds the rows given."""
    def __init__(self, rows):
        self.rows = rows

    def acquire(self):
        pool = self

        class Conn:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                return False

            async def fetch(self, *_):
                return pool.rows
        return Conn()


def _fin(rev, basis="consolidated", period="FY26"):
    return {"meta": {"statement": basis}, "yearly": {"pl": {"periods": ["FY25", period, "TTM"], "rows": {"revenue": [1.0, rev, 9.9]}}}}


def test_the_listed_group_is_whole_on_one_year_and_one_basis_or_there_is_none(monkeypatch):
    import asyncio

    from finlit.ask import answersend as S
    bi = "Refineries & Marketing"
    pool = _Pool([{"symbol": s, "basic_industry": bi, "market_cap": c} for s, c in (("RELIANCE", 1900000.0), ("IOC", 200000.0), ("BPCL", 140000.0), ("HINDPETRO", 90000.0))])
    fins = {"RELIANCE": _fin(1040000.0), "IOC": _fin(860000.0), "BPCL": _fin(500000.0), "HINDPETRO": _fin(450000.0)}

    async def read(_gw, path, *_):
        return fins.get(path.split("/")[3])

    async def listed(_gw, s):
        return s.title()
    monkeypatch.setattr(S, "_read", read)
    monkeypatch.setattr(S, "_listed", listed)
    group = asyncio.run(S._peer_group(None, pool, "RELIANCE"))
    assert group["industry"] == "Refineries & Marketing" and [r["symbol"] for r in group["rows"]] == ["RELIANCE", "IOC", "BPCL", "HINDPETRO"]
    doc = AF.market_share({"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance", "group": group}, "What is Reliance's market share?")
    assert D.validate(doc) == [] and "Among the 4 listed companies FinLit covers in Refineries & Marketing, Reliance had 36.5% of their combined revenue in FY26." in D.to_text(doc)
    fins["BPCL"] = _fin(500000.0, basis="standalone")                                         # its own accounts only: counted, and named
    assert [r["basis"] for r in asyncio.run(S._peer_group(None, pool, "RELIANCE"))["rows"]] == ["consolidated", "consolidated", "standalone", "consolidated"]
    for broken in ({**fins, "IOC": _fin(860000.0, period="FY25")}, {**fins, "HINDPETRO": None}, {**fins, "BPCL": {"meta": {}, "yearly": {}}}):
        fins.clear()
        fins.update(broken)
        assert asyncio.run(S._peer_group(None, pool, "RELIANCE")) is None                     # four less one is under four: no group
    five = _Pool(pool.rows + [{"symbol": "MRPL", "basic_industry": bi, "market_cap": 50000.0}])
    fins.update({"IOC": _fin(860000.0, period="FY25"), "HINDPETRO": _fin(450000.0), "BPCL": _fin(500000.0), "MRPL": _fin(100000.0)})
    short = asyncio.run(S._peer_group(None, five, "RELIANCE"))
    assert [r["symbol"] for r in short["rows"]] == ["RELIANCE", "BPCL", "HINDPETRO", "MRPL"] and short["left_out"] == ["Ioc"]   # left out and named
    doc = AF.market_share({"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance", "group": short}, "market share?")
    assert D.validate(doc) == [] and "Ioc is left out: FinLit holds no revenue of it for FY26." in D.to_text(doc)
    fins["RELIANCE"] = _fin(1040000.0, period="FY25")
    assert asyncio.run(S._peer_group(None, five, "RELIANCE")) is None                         # never without the company asked about
    assert asyncio.run(S._peer_group(None, _Pool(pool.rows[:3]), "RELIANCE")) is None          # under four
    part = {"symbol": "RELIANCE", "name": "Reliance Industries", "short": "Reliance",
            "group": {"industry": "x", "rows": [*group["rows"][:3], {**group["rows"][3], "period": "FY25"}]}}
    assert "Among" not in AF.market_share(part)["blocks"][0]["text"]                         # the builder, too, never shares out a part


def test_the_figure_asked_leads_and_a_beta_the_plan_leaves_out_is_said_first():
    who = _co(stock=STOCK, stats=STATS, prism=PRISM)
    gold = AF.volatility(who, "What is Dixon's beta?", "gold")["blocks"][0]["text"]
    assert gold.startswith("Dixon's beta against the Nifty 50 is {beta}: it moved more than the index")
    paid = AF.volatility(who, "What is Dixon's beta?", "silver")
    assert D.validate(paid) == [] and paid["blocks"][0]["text"].startswith("FinLit's beta for Dixon is part of the Gold and Platinum plans. Its share price ranged")
    high = AF.volatility(who, "What is the 52 week high of Dixon?", "basic")["blocks"][0]["text"]
    assert high.startswith("Dixon's 52-week high is {hi}, over the 52 weeks to 26 Dec 2026; its low was {lo}.")
    assert "| Deepest fall from a high, over the last five years | 38.2% |" in D.to_text(AF.volatility(who, Q43, "gold"))


@pytest.mark.parametrize("question, meant", [("What are the main risks in small-cap stocks?", False), ("How volatile is the Nifty?", False),
                                             ("Have FIIs been buying Indian shares?", False), ("Who runs the RBI?", False), ("What does an auditor do?", False),
                                             ("What are the main risks?", True), ("Any red flags?", True), ("Who's the auditor?", True),
                                             ("How volatile is the stock?", True), ("Is this stock volatile compared with the market?", True)])
def test_on_a_page_the_company_is_meant_only_when_a_word_points_to_it_or_nothing_else_is_asked_about(question, meant):
    assert AF.page_meant(question) is meant and AF.asked(question)


@pytest.mark.parametrize("question, ask", [("Did the promoters of Titan buy shares recently?", "insiders"), ("When is ITC's dividend date?", "dates"),
                                           ("When does ITC report?", "dates"), ("How much is Infosys' CEO paid?", "pay"),
                                           ("What is the 52 week high of SBI?", "volatility"), ("What is TCS's beta?", "volatility")])
def test_the_questions_once_missed_are_routed(question, ask):
    assert AF.asked(question) == ask


def test_on_a_page_the_send_path_answers_for_the_page_only_when_it_is_meant(monkeypatch):
    import asyncio

    from finlit.ask import answersend as S
    asked = []

    async def none(*_):
        return []

    async def load(*_):
        return None, {"DIXON": "Dixon Technologies"}

    def answer(who, fact, *_):
        asked.append(fact)
        return None
    _send(monkeypatch, {}, [])
    monkeypatch.setattr(S.companies, "named_in", none)
    monkeypatch.setattr(S.companies, "load", load)
    monkeypatch.setattr(S.answerfacts, "answer", answer)
    asyncio.run(S.build(None, "How volatile is the Nifty?", page_symbol="DIXON"))
    assert asked == []
    asyncio.run(S.build(None, "How volatile is the stock?", page_symbol="DIXON"))
    assert asked == ["volatility"]


def test_the_group_is_read_three_at_a_time_and_kept_a_day_by_industry(monkeypatch):
    import asyncio
    import json as js

    from finlit.ask import answersend as S
    pool = _Pool([{"symbol": s, "basic_industry": "Refineries & Marketing", "market_cap": 100.0 - i} for i, s in enumerate(("RELIANCE", "IOC", "BPCL", "HINDPETRO", "MRPL"))])
    now, most, reads = [0], [0], []

    async def read(_gw, path, *_):
        reads.append(path)
        now[0] += 1
        most[0] = max(most[0], now[0])
        await asyncio.sleep(0.01)
        now[0] -= 1
        return _fin(1000.0)

    async def listed(_gw, s):
        return s.title()

    class Redis:
        kept = {}

        async def get(self, k):
            return self.kept.get(k)

        async def set(self, k, v, ex=None):
            self.kept[k] = (v, ex)
            return True
    redis = Redis()
    gw = type("G", (), {"app": type("A", (), {"state": type("St", (), {"store": type("So", (), {"redis": redis})()})()})()})()
    monkeypatch.setattr(S, "_read", read)
    monkeypatch.setattr(S, "_listed", listed)
    group = asyncio.run(S._peer_group(gw, pool, "RELIANCE"))
    assert most[0] <= 3 and len(reads) == 5
    (k, (v, ex)), = redis.kept.items()
    assert k == "ask:facts:group:v2:refineries-marketing" and ex == 86400 and js.loads(v) == group
    redis.kept[k] = v
    assert asyncio.run(S._peer_group(gw, pool, "RELIANCE")) == group and len(reads) == 5      # kept: no read again


@pytest.mark.parametrize("question", ["What are the biggest risks for Indian small-cap investors right now?", "How volatile is the Nifty?",
                                      "When are results due this week?", "How are insider trades reported?", "What are the red flags in an annual report?",
                                      "What are red flags I should check before I buy any stock?"])
def test_a_general_question_on_a_page_is_never_the_pages_company(question):
    assert not AF.page_meant(question) or AF.asked(question) is None


def test_its_risks_and_a_plan_line_for_every_paid_plan():
    assert AF.asked("What are its risks?") == "risks" and AF.page_meant("What are its risks?")
    free = AF.volatility(_co(stock=STOCK, stats=STATS, prism=PRISM), Q43, "basic")
    plans = {b["plan"]: b["text"] for b in free["blocks"] if b["kind"] == "plan"}
    assert D.validate(free) == [] and "every paid plan" in plans["silver"] and "Gold" in plans["gold"]


# ------------------------------------------------------------------------------------------------ BNK-08, BNK-09: a bank's CASA ratio and capital
def _kcell(kpi, end, v, text, kind="Investor presentation", filed="2026-10-18", page=12):
    from finlit.kpireg import service as KS
    from datetime import date as _d
    return {"quarter": KS.quarter_label(_d.fromisoformat(end)), "periodEnd": end, "kpi": kpi, "status": "filed", "value": v, "valueText": text,
            "document": {"kind": kind, "filed": filed, "page": page, "link": f"https://example.org/{kind[:7].lower()}-{end}.pdf"}}      # one filing, all its ratios


def _kblock(kpis, basic="Private Sector Bank", industry="Banks"):
    from finlit.kpireg import registry as R
    key = "nbfc" if industry.startswith("Finance") else "banks"
    return {"symbol": "HDFCBANK", "industry": industry, "basicIndustry": basic, "kpis": R.public(next(i for i in R.INDUSTRIES if i.key == key))["kpis"],
            "company": {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "kpis": kpis}}


CASA_CELLS = [_kcell("casa", "2026-09-30", 34.1, "34.1%"), _kcell("casa", "2026-06-30", 35.0, "35.0%", filed="2026-07-19", page=11),
              {"quarter": "Q4 FY26", "periodEnd": "2026-03-31", "kpi": "casa", "status": "not_filed", "value": None, "reason": "no_document"},
              _kcell("casa", "2025-12-31", 36.2, "36.2%", filed="2026-01-17", page=10), _kcell("casa", "2025-09-30", 37.0, "37.0%", filed="2025-10-18", page=9)]
CAP = {"car": [_kcell("car", "2026-09-30", 19.62, "19.62%", kind="Results filing", page=7), _kcell("car", "2026-06-30", 19.88, "19.88%", kind="Results filing", filed="2026-07-19", page=7)],
       "cet1": [_kcell("cet1", "2026-09-30", 17.37, "17.37%", kind="Results filing", page=7), _kcell("cet1", "2026-06-30", 17.12, "17.12%", kind="Results filing", filed="2026-07-19", page=7)]}


def _bank(kpis, **kw):
    return {"symbol": "HDFCBANK", "name": "HDFC Bank", "short": "HDFC Bank", "kpi": _kblock(kpis, **kw)}


def test_bnk08_the_casa_ratio_from_its_own_filings_and_how_it_is_read():
    from finlit.ask.figcheck import filing_id
    doc = AF.answer(_bank({"casa": CASA_CELLS}), "casa", "What is the bank's CASA ratio, and why does it matter?", "basic", date(2026, 12, 27))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    assert text.startswith("HDFC Bank's CASA ratio was 34.1% at the end of Sep 2026, against 37.0% a year earlier.")
    # the coordinator, 28 Dec 2026, point 9: a quarter not read has its row, which says so and carries no figure, its own or another quarter's
    assert "| Quarter to Sep 2026 | 34.1% |" in text and "| Quarter to Dec 2025 | 36.2% |" in text and text.count("Mar 2026") == 1
    assert "| Quarter to Jun 2026 | 35.0% |\n| Quarter to Mar 2026 | not read |\n| Quarter to Dec 2025 | 36.2% |" in text
    row = next(r for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"] if r["cells"]["q"].get("text") == "Quarter to Mar 2026")
    assert row["cells"]["casa"] == {"blank": "not read"} and not any("Mar 2026" in str(c.get("period")) for c in doc["cells"].values())
    # the coordinator, 28 Dec 2026, points 9 and "fix what repeats": why it matters is said in line one, once; the definition stays below
    assert "CASA ratio: Current-account and savings-account deposits as a share of a bank's total deposits." in text and text.count("These deposits pay little interest") == 1
    assert "These deposits pay little interest" in text.split("\n")[0]
    src = {s["id"]: s for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]}
    first = src[doc["cells"]["casa.0"]["source"]]
    assert first["link"] == f"/filing/{filing_id('https://example.org/investo-2026-09-30.pdf')}/12" and first["page"] == 12 and first["name"] == "HDFC Bank, Investor presentation"
    assert "How much capital does HDFC Bank hold above the minimum?" in [i["text"] for b in doc["blocks"] if b["kind"] == "followups" for i in b["items"]]


def test_bnk09_capital_against_the_minimum_the_glossary_gives():
    doc = AF.answer(_bank(CAP), "capital", "How much capital does the bank hold above the minimum (CRAR, CET1)?", "basic", date(2026, 12, 27))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    # the coordinator, 28 Dec 2026, point 8: how much above the minimum is the question, so it comes first; both ratios keep their figures in line one
    assert text.startswith("HDFC Bank's capital adequacy ratio (CRAR) was about 8.1 percentage points above the minimum of about 11.5% for most banks, buffers included: "
                           "19.62% at the end of Sep 2026. Its common equity tier one ratio was 17.37%.")
    assert "CRAR 19.62%: about 8.1 percentage points above the minimum of about 11.5%." in text           # never more exact than the Glossary
    assert "Common equity tier one 17.37%: FinLit's Glossary holds no minimum for it." in text
    assert "FinLit Glossary: Capital adequacy ratio (CAR) and Common equity tier one" in text                       # both terms quoted are named
    assert doc["cells"]["gap.car"]["derived"]["inputs"] == ["car.0", "min.car"]
    assert doc["cells"]["car.0"]["source"] == doc["cells"]["cet1.0"]["source"]                           # one filing, one source
    assert "HDFC Bank's capital adequacy ratio (CRAR) and common equity tier one ratio, quarter by quarter" in text


def test_bnk09_a_small_finance_bank_gets_no_borrowed_minimum():
    text = D.to_text(AF.answer(_bank(CAP, basic="Other Bank"), "capital", "What is the bank's CRAR?", "basic", date(2026, 12, 27)))
    assert "a small finance or payments bank has a minimum of its own, which FinLit doesn't hold, so FinLit doesn't work out how far above it" in text
    assert "11.5" not in text


def test_a_bank_ratio_not_read_says_so_and_a_company_not_a_bank_gets_no_document():
    blank = [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "kpi": "casa", "status": "not_filed", "value": None, "reason": "pending"}]
    doc = AF.answer(_bank({"casa": blank}), "casa", "What is HDFC Bank's CASA ratio?", "basic", date(2026, 12, 27))
    assert D.validate(doc) == [] and D.to_text(doc).startswith("FinLit hasn't read HDFC Bank's CASA ratio from its filings yet.")
    assert AF.answer(_bank({"casa": CASA_CELLS}, industry="IT"), "casa", "What is its CASA ratio?", "basic", date(2026, 12, 27)) is None


@pytest.mark.parametrize("q", ["What is a CASA ratio?", "Which bank has the highest CASA ratio?", "Compare HDFC Bank and ICICI Bank CASA",
                               "Is HDFC Bank's CRAR safe?", "Which banks hold the most capital?"])
def test_a_bank_ratio_ranked_defined_or_judged_is_not_one_banks_figure(q):
    assert AF.asked(q) is None


def test_the_send_path_reads_the_registry_block_and_falls_back_without_it(monkeypatch):
    import asyncio

    from finlit.ask import answersend as S
    from finlit.kpireg import service as KS
    seen = []

    async def table(conn, sym, today=None):
        seen.append(sym)
        return _kblock(CAP)

    async def one(_gw, sym, *_, **__):
        return {"symbol": sym, "name": "HDFC Bank", "short": "HDFC Bank"}
    monkeypatch.setattr(KS, "company_table", table)
    q = "What is HDFC Bank's CET1 ratio?"
    doc = asyncio.run(S._facts(None, _Pool([]), ["HDFCBANK"], None, q, "capital", ("free",), "basic", one))
    assert seen == ["HDFCBANK"] and D.validate(doc) == [] and doc["cells"]["cet1.0"]["value"] == 17.37
    assert asyncio.run(S._facts(None, None, ["HDFCBANK"], None, q, "capital", ("free",), "basic", one)) is None     # no store: the plain path answers


def test_the_group_is_the_ten_largest_by_market_value_and_the_company_itself(monkeypatch):
    """The coordinator, 27 Dec: the ten largest by market value FinLit covers in the basic industry, plus the company itself when it isn't
    among them (at most eleven reads); named so."""
    import asyncio

    from finlit.ask import answersend as S
    names = [f"CO{i:02d}" for i in range(14)]
    pool = _Pool([{"symbol": s, "basic_industry": "Paints", "market_cap": 1000.0 - 10 * i} for i, s in enumerate(names)] +
                 [{"symbol": "STYLAM", "basic_industry": "Paints", "market_cap": None}])
    reads = []

    async def read(_gw, path, *_):
        reads.append(path.split("/")[3])
        return _fin(5000.0 if path.split("/")[3] == "STYLAM" else 1000.0)

    async def listed(_gw, s):
        return "Stylam" if s == "STYLAM" else s.title()
    monkeypatch.setattr(S, "_read", read)
    monkeypatch.setattr(S, "_listed", listed)
    group = asyncio.run(S._peer_group(None, pool, "STYLAM"))
    assert sorted(reads) == sorted(names[:10] + ["STYLAM"]) and group["largest"] and group["added"]
    t = D.to_text(AF.market_share({"symbol": "STYLAM", "name": "Stylam Industries", "short": "Stylam", "group": group}, "market share?"))
    assert "Stylam had 33.3% of the combined revenue of the ten largest listed companies FinLit covers in Paints and itself in FY26." in t
    assert "The ten largest by market value, the latest FinLit holds, and Stylam beside them." in t
    reads.clear()
    top = asyncio.run(S._peer_group(None, pool, "CO03"))
    assert sorted(reads) == sorted(names[:10]) and not top["added"]
    t = D.to_text(AF.market_share({"symbol": "CO03", "name": "Co03", "short": "Co03", "group": top}, "market share?"))
    assert "Among the ten largest listed companies FinLit covers in Paints, Co03 had 10.0% of their combined revenue in FY26." in t



NPA = {"gnpa": [_kcell("gnpa", "2026-09-30", 1.58, "1.58%", kind="Results filing", page=6), _kcell("gnpa", "2026-06-30", 1.67, "1.67%", kind="Results filing", filed="2026-07-19", page=6)],
       "nnpa": [_kcell("nnpa", "2026-09-30", 0.39, "0.39%", kind="Results filing", page=6), _kcell("nnpa", "2026-06-30", 0.41, "0.41%", kind="Results filing", filed="2026-07-19", page=6)],
       "pcr": [_kcell("pcr", "2026-09-30", 75.4, "75.4%", kind="Investor presentation", page=21)]}


def test_bnk06_gross_and_net_npa_and_the_provision_coverage():
    """BNK-06 from the registry's bank rows (#923): gross and net NPA from the results filing, the PCR from the bank's presentation, each linked."""
    q = "What are ICICI Bank's gross and net NPAs, and its provision coverage?"
    assert AF.asked(q) == "npa"
    doc = AF.answer(_bank(NPA), "npa", q, "basic", date(2026, 12, 27))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    assert text.startswith("HDFC Bank's gross NPA was 1.58% and its net NPA 0.39% at the end of Sep 2026; its provisions covered 75.4% of its bad loans "
                           "(provision coverage ratio).")
    assert "with or without technical write-offs" in text and "| Quarter to Jun 2026 | 1.67% | 0.41% | not read |" in text
    assert "Gross and net NPA: A non-performing asset (NPA) is a loan unpaid for 90 days or more." in text
    assert "HDFC Bank, Investor presentation" in text and "HDFC Bank, Results filing" in text
    no_pcr = AF.answer(_bank({k: v for k, v in NPA.items() if k != "pcr"}), "npa", q, "basic", date(2026, 12, 27))
    t = D.to_text(no_pcr)
    assert D.validate(no_pcr) == [] and t.startswith("HDFC Bank's gross NPA was 1.58% and its net NPA 0.39% at the end of Sep 2026.")
    assert "FinLit hasn't read HDFC Bank's provision coverage ratio for Sep 2026 from its filings" in t
    none = AF.answer(_bank({}), "npa", q, "basic", date(2026, 12, 27))
    assert D.to_text(none).startswith("FinLit hasn't read HDFC Bank's gross NPA from its filings yet.")
    for q in ("What is an NPA?", "Which bank has the lowest NPA?", "What is the put-call ratio (PCR) of Nifty?"):
        assert AF.asked(q) != "npa", q



def _fcell(k, end, v, page=6, filed="2026-10-21", basis="consolidated"):
    c = _kcell(k, end, v, f"{v}%", kind="Results filing", filed=filed, page=page)
    c["basis"] = basis
    return c


ENDS = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"]


def _bajaj(kpis):
    return {"symbol": "BAJFINANCE", "name": "Bajaj Finance", "short": "Bajaj Finance",
            "kpi": _kblock(kpis, basic="Non Banking Financial Company (NBFC)", industry=AF.FINANCE)}


def test_own16_a_finance_company_asset_quality_over_five_quarters():
    """OWN-16 (ANSWER-FORMAT, 27 Dec): a finance company's gross and net stage three and its coverage, five quarters, one basis named,
    each cell with its filing page; "Stage 3" is spelled out in words (no figure typed), the columns keep the registry's names."""
    q = "Explain Bajaj Finance's asset quality over the last five quarters in plain language."
    assert AF.asked(q) == "npa"
    kpis = {"gnpa": [_fcell("gnpa", e, v) for e, v in zip(ENDS, (1.24, 1.31, 1.17, 1.12, 1.06))] + [_fcell("gnpa", ENDS[0], 1.30, basis="standalone")],
            "nnpa": [_fcell("nnpa", e, v) for e, v in zip(ENDS, (0.60, 0.62, 0.57, 0.48, 0.46))],
            "pcr": [_fcell("pcr", ENDS[0], 52.0, page=7)]}
    doc = AF.answer(_bajaj(kpis), "npa", q, "basic", date(2026, 12, 27))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    # the coordinator, 28 Dec 2026, point 14: plain language was asked, so what the change means comes first; every figure stays, and the net one gets its year-earlier figure
    assert text.startswith("A larger part of Bajaj Finance's loans is long overdue than a year earlier, though less than in Jun 2026: gross NPA was 1.24%, against 1.06%, "
                           "and net NPA 0.60%, against 0.46%, at the end of Sep 2026. Provisions covered 52.0% of its bad loans.")
    assert "| Quarter to Sep 2026 | 1.24% | 0.60% | 52.0% |" in text                               # one precision per measure: 0.60 kept as filed
    assert "Consolidated figures throughout." in text and "1.30%" not in text                     # the standalone figure is never mixed in
    assert "as the lender states it" in text and "| Gross Stage 3 (gross NPA) | Net Stage 3 (net NPA) | Provision coverage ratio |" in text
    assert text.count("| Quarter to ") == 5 and "Asset quality: For banks and lenders" in text and "price cycle" not in text
    assert "gross stage three (gross NPA), net stage three (net NPA) and stage three provision coverage, quarter by quarter" in text
    no_pcr = D.to_text(AF.answer(_bajaj({k: v for k, v in kpis.items() if k != "pcr"}), "npa", q, "basic", date(2026, 12, 27)))
    assert "lenders print it with their results or in their investor presentation." in no_pcr
    assert AF.bank_kpis(_bajaj({}), "npa", q) is None                                           # nothing filed: the other answer's fallback stays
    assert AF.bank_kpis(_bajaj(kpis), "capital") is None and AF.bank_kpis(_bajaj(kpis), "casa") is None    # its capital and deposits: the plain way



def test_own16_through_the_send_path_with_and_without_stage_three(monkeypatch):
    """ANSWER-FORMAT, 27 Dec: OWN-16 through answersend.build twice: with stage three cells filed this document answers; without them it
    gives way, and the plan's report answers with its own fallback ("FinLit hasn't read Bajaj Finance's bad-loan figures ...")."""
    import asyncio

    from test_answer_fill import FIVE

    from finlit.ask import answersend as S
    from finlit.ask import companywords as W
    from finlit.kpireg import service as KS
    q = "Explain Bajaj Finance's asset quality over the last five quarters in plain language."
    kpis = {"gnpa": [_fcell("gnpa", e, v) for e, v in zip(ENDS, (1.24, 1.31, 1.17, 1.12, 1.06))], "nnpa": [_fcell("nnpa", e, v) for e, v in zip(ENDS, (0.60, 0.62, 0.57, 0.48, 0.46))]}
    held = {"kpis": kpis}

    async def table(conn, sym, today=None):
        return _bajaj(held["kpis"])["kpi"]

    async def named(_gw, question, most):
        return ["BAJFINANCE"]

    async def company(_gw, sym, *_, levels=("free",), **__):
        return {"symbol": sym, "name": "Bajaj Finance", "short": "Bajaj Finance", "lender": "nbfc", "fin": FIVE["BAJFINANCE"], "words": W.company_words(sym, levels)}
    monkeypatch.setattr(KS, "company_table", table)
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_company", company)
    doc = asyncio.run(S.build(None, q, pool=_Pool([]), levels=("free", "paid")))
    assert D.validate(doc) == [] and D.to_text(doc).startswith("A larger part of Bajaj Finance's loans is long overdue than a year earlier") and "gross NPA was 1.24%" in D.to_text(doc)          # point 14
    held["kpis"] = {}
    doc = asyncio.run(S.build(None, q, pool=_Pool([]), levels=("free", "paid")))
    assert doc is not None and D.validate(doc) == [] and D.to_text(doc).startswith("FinLit hasn't read Bajaj Finance's bad-loan figures for the last five quarters yet")


def test_a_question_for_the_whole_company_is_not_taken_for_its_risks_section():
    from finlit.ask import nearest
    assert AF.asked(nearest.advice_facts_question("TCS")) is None          # what "should I buy TCS now?" is answered with
    assert AF.asked("Reliance: its latest results and the main risks") is None
    assert AF.asked("What are the main risks of investing in TCS?") == "risks"
