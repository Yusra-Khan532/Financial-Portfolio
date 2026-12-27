"""The written company answer's pieces (B7, 25 Dec 2026; the owner's member run M9/M10, Q2: "HDFC Bank's Sep 2026 quarter is on its page and was
never used"): the latest quarter against a year earlier as a verdict and a table, what went well and what did not when asked, and the
five-year growth from the company card. Every figure is the company report's own; nothing judges the company."""
from finlit.ask import companyexplain as X
from finlit.ask.figcheck import figures_in

# synthetic figures, round on purpose: a fixture never carries a figure from another site's answer (the coordinator's guard, 25 Dec 2026)
HDFC = {"meta": {"statement": "standalone"},
        "quarterly": {"pl": {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
                             "periodEnds": ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
                             "rows": {"revenue": [80000, 82000, 84000, 86000, 88000], "operating_profit": [20000, 20400, 20800, 21000, 20000],
                                      "net_profit": [16000, 16200, 16400, 16000, 17000], "eps": [20.0, 20.2, 20.4, 20.0, 21.0]}}}}
Q2 = "Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?"


def test_the_latest_quarter_is_read_against_a_year_earlier_and_the_quarter_before():
    rows = X.quarter_rows(HDFC, lender=True)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert np_["period"] == "Sep 2026" and np_["year_period"] == "Sep 2025" and np_["before_period"] == "Jun 2026"
    assert round(np_["yoy"], 2) == 6.25 and round(np_["qoq"], 2) == 6.25
    assert next(r for r in rows if r["key"] == "operating_profit")["label"].startswith("Operating profit (after interest")


def test_the_verdict_restates_the_held_figures_only_and_cites_them():
    v = X.verdict("HDFC Bank", X.quarter_rows(HDFC, lender=True))
    assert v == ("In the Sep 2026 quarter, HDFC Bank's net profit was ₹17,000 Cr, up 6.2% on the Sep 2025 quarter, on revenue up 10.0%. "
                 "[FinLit company report, quarterly results · standalone, quarter ended 30 Sep 2026]")


def test_the_quarter_is_a_small_table_the_panel_draws():
    t = X.table(X.quarter_rows(HDFC, lender=True))
    assert t[0] == "| Sep 2026 quarter | Sep 2026 | Sep 2025 | Change |" and t[1] == "|---|---|---|---|"
    assert "| Net profit | ₹17,000 Cr | ₹16,000 Cr | +6.2% |" in t
    # B3, D5: the source line sits directly under the last row (no gap), naming the source and the quarter's date
    assert t[-1] == "Source: FinLit company report, quarterly results · standalone, quarter ended 30 Sep 2026" and t[-2].startswith("| ")
    assert len(t) == 7


def test_what_went_well_and_what_did_not_are_the_signs_of_held_changes():
    assert X.asks_well_and_not(Q2) and not X.asks_well_and_not("What were HDFC Bank's latest results?")
    w = X.well_and_not(X.quarter_rows(HDFC, lender=True))
    assert "Net profit rose 6.2% on a year earlier, to ₹17,000 Cr. [FinLit company report, quarterly results · standalone, quarter ended 30 Sep 2026]" in w["well"]
    assert "Operating profit fell 4.8% on the quarter before (Jun 2026). [FinLit company report, quarterly results · standalone, quarter ended 30 Sep 2026]" in w["not"]
    from finlit.ask.answershape import _JUDGE
    for line in w["well"] + w["not"]:                          # describes only: B3's judgement rule and the coordinator's words find nothing
        assert not _JUDGE.search(line), line
        assert not any(x in line.lower() for x in ("good", "bad", "strong", "weak", "disappoint", "impressive", "healthy", "solid", "poor"))


def test_a_loss_gives_no_percentage_and_no_quarter_gives_nothing():
    loss = {"quarterly": {"pl": {"periods": ["Sep 2025", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-09-30"],
                                 "rows": {"net_profit": [-120, 35], "revenue": [400, 520]}}}}
    rows = X.quarter_rows(loss, lender=False)
    np_ = next(r for r in rows if r["key"] == "net_profit")
    assert np_["yoy"] is None
    # the change from a loss in words, never a percentage on a negative base (the coordinator's (c), 26 Dec 2026)
    assert X.verdict("Eternal", rows) == ("In the Sep 2026 quarter, Eternal's net profit turned to ₹35 Cr, from a loss of ₹120 Cr in the Sep 2025 quarter, "
                                          "on revenue up 30.0%. [FinLit company report, quarterly results, quarter ended 30 Sep 2026]")
    assert "| Net profit | ₹35 Cr | loss ₹120 Cr | — |" in X.table(rows)          # a loss in the table reads as one, never "₹−120 Cr"
    assert X.quarter_rows({}, lender=False) == [] and X.verdict("X", []) is None and X.table([]) == []


def test_five_year_growth_from_the_company_card_is_said_with_its_span_and_cited():
    metrics = [{"label": "Sales CAGR", "value": 32.26, "unit": "%", "period": "5Y"}, {"label": "Profit CAGR", "value": 19.02, "unit": "%",
               "period": "5Y"}, {"label": "P/E", "value": 60.56, "unit": "x", "period": "TTM"}]
    lines = X.growth_lines(metrics, "TITAN", "2026-12-24")
    assert lines == ["Sales grew 32.3% a year, compounded, over the last 5 years. [FinLit's TITAN company page, 24 Dec 2026]",
                     "Profit grew 19.0% a year, compounded, over the last 5 years. [FinLit's TITAN company page, 24 Dec 2026]"]
    assert X.growth_lines(metrics, "TITAN")[0].endswith("[FinLit's TITAN company page]")
    assert [f["text"] for f in figures_in(lines[0])][:1] == ["32.3%"]


def test_the_evidence_pack_is_one_list_for_the_composer_and_the_writer():
    metrics = [{"label": "Sales CAGR", "value": 22.0, "unit": "%", "period": "5Y"}]
    p = X.pack(Q2, "HDFC Bank", "HDFCBANK", HDFC, lender=True, metrics=metrics, about="HDFC Bank is a private-sector bank. (synthetic)",
               risk="Asset quality is the main risk for a lender. (synthetic)", watch="Next results: 18 Jan 2027. (synthetic)", as_of="2026-12-24")
    parts = [i["part"] for i in p["items"]]
    # the table holds a year earlier and its change: each asked part stays, as one short line naming the rows, then the quarter-before
    # point the table does not hold (the coordinator, 27 Dec 2026)
    assert parts[:3] == ["about", "quarter", "table"] and "well" in parts and "not" in parts and parts[-3:] == ["growth", "risk", "watch"]
    assert p["asOf"] == "2026-12-24" and p["symbol"] == "HDFCBANK"
    assert all(set(i) == {"part", "text", "source", "date"} for i in p["items"])
    assert next(i for i in p["items"] if i["part"] == "quarter")["date"] == "2026-09-30"
    plain = X.pack("What were HDFC Bank's latest results?", "HDFC Bank", "HDFCBANK", HDFC, lender=True)
    assert "well" not in [i["part"] for i in plain["items"]] and plain["asOf"] == "2026-09-30"      # asked plainly: no went-well headings
    assert X.pack("Tell me about X", "X", "X", {}, lender=False)["items"] == []                       # nothing held: nothing invented


def test_the_pack_renders_in_the_house_shape_the_graders_read():
    from finlit.ask import answershape
    metrics = [{"label": "Sales CAGR", "value": 22.0, "unit": "%", "period": "5Y"}]
    p = X.pack(Q2, "HDFC Bank", "HDFCBANK", HDFC, lender=True, metrics=metrics, about="HDFC Bank is a private-sector bank. (synthetic)")
    got = X.render(p, Q2)
    text = got["text"]
    assert text.startswith("In the Sep 2026 quarter, HDFC Bank's net profit was ₹17,000 Cr")      # the answer first (D1)
    assert "| Net profit | ₹17,000 Cr | ₹16,000 Cr | +6.2% |" in text                              # the table under it (D8)
    assert "- What went well: Revenue, net profit and EPS rose on a year earlier, as the table shows." in text      # named, not repeated
    assert "- What did not: Nothing in this table fell on a year earlier." in text
    assert "- What did not: Operating profit fell 4.8% on the quarter before (Jun 2026). [FinLit company report, quarterly results · standalone, quarter ended 30 Sep 2026]" in text
    parsed = answershape.parse(text, got["followups"])
    assert parsed.lead == text.split("\n")[0]
    assert parsed.meaning[0].startswith("Net income (net profit, PAT): Profit left after every expense")    # the measure's meaning (D2)
    assert parsed.meaning[1] == "HDFC Bank is a private-sector bank. (synthetic)" and parsed.context and parsed.watch == []
    assert not answershape.followup_problems(Q2, got["followups"]) and len(got["followups"]) == 3
    about = X.render(X.pack("Tell me about HDFC Bank.", "HDFC Bank", "HDFCBANK", HDFC, lender=True,
                            about="HDFC Bank is a private-sector bank. (synthetic)"), "Tell me about HDFC Bank.")
    assert about["text"].startswith("HDFC Bank is a private-sector bank.")                         # a broad ask leads with what it does
    assert "In the Sep 2026 quarter" in "\n".join(about["parts"]["context"])
    assert X.render({"items": []}, Q2) is None


# ------------------------------------------------------------------ the card (A2): the run's questions decide when it answers
import pytest  # noqa: E402

from finlit.ask import companies, explainswitch  # noqa: E402

RUN = {
    "What does Titan do, and how has its business changed over the last five years?": True,       # M9 Q1
    "Explain HDFC Bank's latest quarterly results in simple words. What went well and what did not?": True,   # Q2
    "What happened with Reliance Industries in the last month: results, announcements and news?": True,       # Q8
    "Tell me about Zomato.": True,                                                                 # Q9
    "Tell me about Dixon Technologies.": True,                                                     # C1.1
    "Is Asian Paints expensive right now compared with its own history and its peers?": False,    # Q3: the value card's
    "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt.": False,     # Q4: a comparison
    "Should I buy Infosys now?": False,                                                            # Q10: the advice path
    "What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?": False,   # Q5: a concept
    "What does TCS do?": False,                                                                    # B3's profile card answers it
}


@pytest.mark.parametrize("question, broad", list(RUN.items()))
def test_the_card_answers_the_runs_broad_company_asks_only(question, broad):
    assert X.asks_company_explainer(question) is broad


class GW:
    def __init__(self, routes, fail=()):
        self.routes, self.fail, self.asked = routes, set(fail), []

    async def json(self, path, subject=""):
        self.asked.append(path)
        if path in self.fail:
            raise RuntimeError("route down")
        return self.routes.get(path, {})


SUMMARY = {"profile": {"name": "HDFC Bank Ltd"}, "quote": {"asOf": "2026-12-24T15:30:00"},
           "keyMetrics": [{"label": "Profit CAGR", "value": 18.0, "unit": "%", "period": "5Y"}]}


@pytest.fixture
def one_company(monkeypatch):
    names, symbols = companies.index_from([["HDFCBANK", "HDFC Bank Ltd"], ["TITAN", "Titan Company Ltd"], ["TITANBIO", "Titan Biotech Ltd"]])

    async def load(gw):
        return names, symbols
    monkeypatch.setattr(companies, "load", load)
    import finlit.ask.cards as cards

    async def lender(gw, sym):
        return sym == "HDFCBANK"
    monkeypatch.setattr(cards, "_is_lender", lender)
    explainswitch._request.set(True)
    yield
    explainswitch._request.set(None)


async def test_the_card_composes_the_runs_q2_from_held_figures(one_company):
    gw = GW({"/api/stocks/HDFCBANK": SUMMARY, "/api/stocks/HDFCBANK/financials": HDFC})
    card = await X.company_card(gw, None, Q2)
    assert card["kind"] == "company" and card["subject"] == {"kind": "company", "id": "HDFCBANK"}
    assert card["text"].startswith("In the Sep 2026 quarter, HDFC Bank Ltd's net profit was ₹17,000 Cr, up 6.2%")
    assert "| Net profit | ₹17,000 Cr | ₹16,000 Cr | +6.2% |" in card["text"] and "- What went well:" in card["text"]
    assert "- What did not: Operating profit fell 4.8% on the quarter before (Jun 2026)." in card["text"]        # what the table does not hold
    assert "Profit grew 18.0% a year, compounded, over the last 5 years. [FinLit's HDFCBANK company page, 24 Dec 2026]" in "\n".join(card["parts"]["context"])
    assert len(card["followups"]) == 3 and card["shared"] is False and card["level"] == "standard"


async def test_one_failing_read_never_sinks_the_card_and_nothing_held_gives_none(one_company):
    gw = GW({"/api/stocks/HDFCBANK": SUMMARY, "/api/stocks/HDFCBANK/financials": HDFC}, fail={"/api/stocks/HDFCBANK/brief"})
    assert (await X.company_card(gw, None, Q2)) is not None                  # the brief's route down: the rest still answers
    empty = GW({}, fail={"/api/stocks/HDFCBANK/financials"})
    assert (await X.company_card(empty, None, "Tell me about HDFC Bank.")) is None      # nothing held: the next card or the ladder answers


async def test_off_ambiguous_or_narrow_asks_go_on_down_the_chain(one_company, monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)                              # the per-question switch alone decides here
    gw = GW({"/api/stocks/HDFCBANK": SUMMARY, "/api/stocks/HDFCBANK/financials": HDFC})
    assert await X.company_card(gw, None, "Tell me about HDFC Bank and Titan Company.") is None   # two companies: never a guess (A1 asks back)
    assert await X.company_card(gw, None, "Should I buy HDFC Bank now?") is None
    assert gw.asked == []                                                         # neither read a single route
    explainswitch._request.set(False)
    assert await X.company_card(gw, None, Q2) is None and gw.asked == []          # the switch off: no read at all



async def test_a_fault_inside_the_explainer_never_sinks_the_card_chain(one_company, monkeypatch):
    # B3's review of the cards.py hook: the explainer raising goes on down the chain to the next card (A1, each card in its own try)
    import finlit.ask.cards as cards

    async def boom(*a, **k):
        raise RuntimeError("explainer down")

    async def results(gw, store, question, page_symbol=None):
        return {"kind": "results", "text": "the next card answers"}

    class Redis:
        async def get(self, key):
            return None

    class Store:
        redis = Redis()
    monkeypatch.setenv("ASK_CARDS", "on")                                         # conftest turns the cards off by default
    monkeypatch.setattr(X, "company_card", boom)
    monkeypatch.setattr(cards, "results_card", results)
    card = await cards.card_for(Store(), GW({}), Q2, ["free"])
    assert card is not None and card["kind"] == "results"


def test_a_long_glossary_meaning_is_kept_to_its_sentences_that_fit():
    long = ("Net income: Profit left after every expense, interest and tax. Often called PAT. It is the profit that belongs to the shareholders "
            "and is the base of earnings per share, the payout and the return on equity over many years of reports. "
            "(FinLit Glossary: Net income, finlitventures.com/glossary#net-income)")
    got = X._fit(long)
    assert got == ("Net income: Profit left after every expense, interest and tax. Often called PAT. "
                   "(FinLit Glossary: Net income, finlitventures.com/glossary#net-income)")
    assert len(got.split()) <= 45



# the coordinator (25 Dec 2026): the general forms, written after the held-out check (its three questions are used up), with as many
# narrow questions that must keep their short answer
WIDE = [
    "How did Infosys's quarter go?",
    "How was Q2 for HDFC Bank?",
    "How did Titan do in the latest quarter?",
    "Explain Asian Paints' latest quarter simply.",
    "Tell me about Bajaj Finance.",
    "What's happening with Reliance Industries?",
    "Infosys ka quarter kaisa raha?",
    "HDFC Bank ke results simple bhasha mein batao.",
]
NARROW = [
    "What is TCS's P/E?",
    "What is Infosys's market cap?",
    "What was HDFC Bank's net profit last quarter?",
    "When are Infosys's next results?",
    "What is the share price of Titan?",
    "Compare TCS and Infosys on margins.",
    "Should I buy Reliance now?",
    "What does TCS do?",
]


@pytest.mark.parametrize("question", WIDE)
def test_the_general_forms_open_the_card(question):
    assert X.asks_company_explainer(question), question


@pytest.mark.parametrize("question", NARROW)
def test_a_narrow_question_keeps_its_short_answer(question):
    assert not X.asks_company_explainer(question), question


def test_without_a_table_the_year_on_year_points_stay():
    rows = X.quarter_rows(HDFC, lender=True)
    shown = X.well_and_not(rows, table_shown=True)
    assert shown["well"][0].endswith("rose on a year earlier, as the table shows.") and "%" not in shown["well"][0]
    assert shown["not"][0] == "Nothing in this table fell on a year earlier." and shown["not"][1:] == X.well_and_not(rows)["not"][-1:]
