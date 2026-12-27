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


def test_nothing_read_is_no_document():
    assert AF.mix({"symbol": "X", "name": "X", "mix": {"mix": {}, "missing": {}}}, "segments?") is None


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
    assert "The last was on 18 Oct 2026." in v and "the last was 25 Jul 2026" in v
    assert "Its notice of 22 Dec 2026" in D.to_text(doc)


def test_the_calendar_alone_is_named_as_the_calendar_and_nothing_announced_is_said_so():
    doc = AF.dates(_who(calendar=[date(2026, 10, 18), date(2027, 1, 16)]), "When are its next results?", TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    assert "by the results calendar" in doc["blocks"][0]["text"]
    doc = AF.dates(_who(calendar_ended=True), Q37, TODAY)
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert v.startswith("No board meeting for results has been announced yet.") and "the results calendar no longer comes" in v
    assert "No record date for the dividend is announced in its filings." in v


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
    doc = AF.words(_co(annual=ANNUAL), "auditor", "Has the auditor resigned or qualified the accounts recently?")
    assert D.validate(doc) == [], D.validate(doc)
    v = doc["blocks"][0]["text"]
    assert "gives an unmodified opinion" in v and "No auditor's resignation or change" in v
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


def test_nothing_read_is_no_document_and_asks_are_told_apart():
    assert AF.words(_co(), "contingent", "contingent liabilities?") is None
    assert AF.asked_words("What are the contingent liabilities, and are any of them material?") == "contingent"
    assert AF.asked_words("Are there related-party transactions worth knowing about?") == "related_parties"
    assert AF.asked_words("Has the auditor resigned or qualified the accounts recently?") == "auditor"
