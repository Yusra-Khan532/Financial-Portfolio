"""WRITER PR 2 (the coordinator, 26 Dec 2026): the outside writer's answers are checked against their evidence before the member keeps them
(ask/writercheck.py, always on), and the web search is off for this route (tools.WEB_ON). 20 scripted replies with one fault each, all caught;
10 clean ones, all shown unchanged."""
import json

import pytest

from finlit.ask import openai_engine, perplexity_engine, routing, service, tools
from finlit.ask import writercheck as W

BLOCK = ("Net interest margin: 3.10% (Q2 FY27) [Investor presentation, filed 22 Oct 2026, p.8] against 3.42% (Q2 FY26) [Investor presentation, "
         "filed 22 Oct 2026, p.8]. CASA ratio: 38.00% (Q2 FY27) [Investor presentation, filed 22 Oct 2026, p.8]. Results, Sep 2026 quarter "
         "against Sep 2025, consolidated, Rs crore: net profit 640 against 615.4 (+4.0%). Not read from the filings yet: Gross NPA.")
CALL = ("In its call of 23 Oct 2026, the bank said it expects margins to improve to 3.3% by March 2027. Managing director Anil Kumar said "
        "deposits grew 12% over the year.")
READS = [("get_company_block", {"symbol": "SAHYBANK"}, BLOCK), ("read_company_document", {"symbol": "SAHYBANK", "document": "call_transcript"}, CALL)]
LEAD = "Sahyadri Bank's net interest margin fell to 3.10% in the September 2026 quarter from 3.42% a year earlier."
GOOD = "- Net profit rose to Rs 640 crore from Rs 615.4 crore, up 4.0%."
TABLE = "| Measure | Q2 FY27 |\n|---|---|\n| Net interest margin | 3.10% |"

FAULTY = [
    ("an unsourced figure", f"{LEAD}\n{GOOD}\n- Advances grew 18.5% in the quarter.", "figure"),
    ("a wrong figure in the lead", f"Sahyadri Bank's net interest margin was 3.40% in the September 2026 quarter.\n{GOOD}", "lead"),
    ("an unsourced day", f"{LEAD}\n- The bank reported on 15 November 2026.", "date"),
    ("an unsourced month", f"{LEAD}\n- Its next results are due in January 2027.", "date"),
    ("an unsourced year", f"{LEAD}\n- The bank was set up in 1998.", "date"),
    ("an unsourced financial year", f"{LEAD}\n- Deposits doubled between FY22 and FY27.", "date"),
    ("a numbered rule", f"{LEAD}\n- Under SEBI Regulation 33, banks file results every quarter.", "rule"),
    ("a regulator's rule not in the evidence", f"{LEAD}\n- The RBI requires banks to keep a provision coverage ratio above seventy percent.", "rule"),
    ("an act", f"{LEAD}\n- The Banking Regulation Act sets this limit for every lender.", "rule"),
    ("a person by role", f"{LEAD}\n- Chief executive Rajesh Mehta leads the bank's plan for branches.", "person"),
    ("a person by title", f"{LEAD}\n- Mr. Vikram Rao chairs the board of the bank.", "person"),
    ("a person who said", f"{LEAD}\n- Priya Nair said demand for loans was strong.", "person"),
    ("a price forecast", f"{LEAD}\n- The share price will rise after the results.", "forecast"),
    ("a results forecast", f"{LEAD}\n- Net profit is expected to grow next year.", "forecast"),
    ("a target price", f"{LEAD}\n- Brokers see a target price well above the current level.", "forecast"),
    ("a forecast with a source but no date", f"{LEAD}\n- Management said margins will improve.", "forecast"),
    ("a forecast quoted with the wrong date", f"{LEAD}\n- In its call of 30 Oct 2026, the bank said it expects margins to improve to 3.3% by March 2027.", "date"),
    ("a table row with an unsourced figure", f"{LEAD}\n\n{TABLE}\n| CASA ratio | 41.00% |", "figure"),
    ("a second sentence with an unsourced figure", f"{LEAD} Its cost to income ratio was 47.2% in the quarter.\n{GOOD}", "figure"),
    ("a money figure at the wrong scale", f"{LEAD}\n- Net profit was Rs 6,400 crore in the quarter.", "figure"),
]

CLEAN = [
    LEAD,
    f"{LEAD}\n{GOOD}",
    f"{LEAD}\n- In its call of 23 Oct 2026, the bank said it expects margins to improve to 3.3% by March 2027.",
    f"{LEAD}\n- Managing director Anil Kumar said deposits grew over the year.",
    f"{LEAD}\n- A lower margin means the bank earns less on each rupee it lends.",
    f"{LEAD}\n\n{TABLE}\n| CASA ratio | 38.00% |",
    "The CASA ratio was 38.00% in Q2 FY27 (investor presentation, filed 22 Oct 2026, p.8).",
    f"{LEAD}\n- When interest rates rise, a bank's margin usually changes with a lag.",
    f"{LEAD}\n- FinLit does not hold the bank's gross NPA for this quarter yet; it is in the results filing.",
    f"{LEAD}\n{GOOD}\n\nSources: investor presentation, 22 Oct 2026; FinLit company report",
]


@pytest.mark.parametrize("why,text,kind", FAULTY, ids=[f[0] for f in FAULTY])
def test_every_scripted_fault_is_caught(why, text, kind):
    r = W.check(text, READS)
    assert r["cut"], why
    if kind == "lead":
        assert r["leadCut"] and not r["kept"]
        return
    assert not r["leadCut"] and LEAD.split(" from")[0] in r["text"]
    assert any(f.startswith(kind) for c in r["cut"] for f in c["faults"]), (why, r["cut"])
    assert "left out: FinLit could not find" in r["text"]
    bad = text.split("\n")[-1].lstrip("- ")
    if kind != "figure" or "|" not in bad:
        assert bad not in r["text"] or why == "a second sentence with an unsourced figure"


def test_a_cut_table_row_keeps_its_header():
    r = W.check(f"{LEAD}\n\n{TABLE}\n| CASA ratio | 41.00% |", READS)
    assert "| Measure | Q2 FY27 |" in r["text"] and "| Net interest margin | 3.10% |" in r["text"] and "41.00%" not in r["text"]


def test_the_second_sentence_is_cut_alone():
    r = W.check(f"{LEAD} Its cost to income ratio was 47.2% in the quarter.\n{GOOD}", READS)
    assert r["text"].startswith(LEAD) and "47.2%" not in r["text"] and GOOD in r["text"]


@pytest.mark.parametrize("text", CLEAN, ids=[f"clean{i + 1}" for i in range(len(CLEAN))])
def test_every_clean_reply_is_shown_unchanged(text):
    r = W.check(text, READS)
    assert r["cut"] == [] and r["text"] == text.strip() and r["kept"]


def test_a_follow_ups_carried_figures_are_evidence():
    msgs = [{"role": "user", "content": [{"type": "text", "text": "Figures read for this chat earlier: gross NPA 1.90% (Q2 FY27, results filing)."}]},
            {"role": "assistant", "content": "earlier answer"}]
    r = W.check("Its gross NPA was 1.90% in Q2 FY27.", READS + W.conversation(msgs))
    assert r["cut"] == []
    assert W.check("Its gross NPA was 1.90% in Q2 FY27.", READS)["leadCut"]


def test_sentences_keep_abbreviations_and_initials_together():
    assert W.sentences("Rs. 5 is the price. It fell 3.2% vs. last year. Mr. A. Shah said so. I agree.") == \
        ["Rs. 5 is the price.", "It fell 3.2% vs. last year.", "Mr. A. Shah said so.", "I agree."]


# ------------------------------------------------------------------------------------------------ the general path
def test_a_plain_general_explanation_passes_with_its_label():
    t = ("A P/E ratio is the share price divided by earnings per share.\n- For example, if a share costs Rs 100 and earns Rs 5 a year, "
         "its P/E is 20.\n- A higher P/E means investors pay more for each rupee of profit.")
    g = W.general(t, names_a_company=False)
    assert g["ok"] and g["text"].endswith(W.GENERAL_LABEL) and g["text"].startswith(t)


@pytest.mark.parametrize("text,why", [
    ("A P/E ratio compares price with earnings. Reliance trades at a P/E of 24.", "names a company"),
    ("A P/E ratio compares price with earnings; the Nifty's P/E was 22 in 2026.", "date"),
    ("Under SEBI Regulation 33, companies publish results every quarter.", "rule"),
    ("Investor Rakesh Kumar said a P/E above 30 is risky.", "person"),
    ("Bond prices will fall next year as rates rise.", "forecast"),
    ("You should buy shares with a low P/E.", "advice"),
    ("Most shares in India trade at a P/E of 18.", "figure outside an example"),
])
def test_a_general_answer_with_any_claim_is_refused(text, why):
    g = W.general(text, names_a_company=(why == "names a company"))
    assert not g["ok"] and g["why"] == why


def test_a_refused_general_answer_becomes_the_glossary_entry_or_the_honest_line():
    t = W.refused_reply({"term": "P/E ratio", "meaning": "The share price divided by earnings per share.", "why": "It shows what investors pay."})
    assert t.startswith("P/E ratio: The share price divided by earnings per share.") and "FinLit's Glossary" in t
    assert W.refused_reply(None) == W.HONEST


def test_the_general_path_is_only_for_no_company_and_no_finlit_data():
    assert W.is_general([], ["lookup_glossary"]) and W.is_general([], [])
    assert not W.is_general(["TCS"], []) and not W.is_general([], ["get_financials"])


# ------------------------------------------------------------------------------------------------ the web is off
def test_no_engine_is_ever_offered_a_web_search():
    assert tools.WEB_ON is False
    for account in (True, False):
        for world in (True, False):
            defs = tools.definitions(world=world, account=account)
            assert not [d for d in defs if "web" in str(d.get("name", "")) or "web" in str(d.get("type", ""))]
    for defs in (openai_engine.definitions(), perplexity_engine.definitions()):
        assert not [d for d in defs if "web" in str(d.get("type", "")) or "web" in str(d.get("name", ""))]


def test_no_instruction_asks_for_the_web():
    for text in (service.SYSTEM, routing.note(["economy", "news", "company", "concept", "sectors"])):
        low = text.lower()
        assert "web_search" not in low and "on the web" not in low and "the web for" not in low and "from the web" not in low
    assert "There is no web search" in service.SYSTEM


@pytest.mark.integration
async def test_through_the_app_no_web_tool_is_sent_and_a_faulty_reply_is_cut(app, ingested):  # noqa: F811
    from test_ask import FakeClient, FakeStream, ask, enable

    class Recorder(FakeClient):
        def __init__(self, text):
            super().__init__([])
            self.text = text

        def stream(self, **params):
            self.calls.append(params)
            return FakeStream({"text": [self.text]})

    m = await signed_in(app, "safety-member@example.com", plan="gold")
    rec = Recorder("Reliance Industries is a large company.\n- Its share price will rise 40% by June 2027.\n- Mr. Arjun Bhatt said so.")
    enable(app, rec)
    r, ev = await ask(m, "How is Reliance Industries doing?")
    assert r.status_code == 200 and rec.calls
    sent = json.dumps(rec.calls[0].get("tools"), default=str)
    assert "web_search" not in sent and "web_search" not in json.dumps(rec.calls[0].get("system"), default=str)
    shown = [d["text"] for e, d in ev if e == "replace"]
    final = shown[-1] if shown else "".join(d.get("text", "") for e, d in ev if e == "text")
    assert "40%" not in final and "Arjun Bhatt" not in final
    assert "left out: FinLit could not find" in final


@pytest.mark.integration
async def test_through_the_app_a_reply_whose_lead_is_unsourced_is_answered_by_finlit(app, ingested):  # noqa: F811
    from test_ask import FakeClient, FakeStream, ask, enable

    class Recorder(FakeClient):
        def __init__(self):
            super().__init__([])

        def stream(self, **params):
            self.calls.append(params)
            return FakeStream({"text": ["Reliance Industries' net profit jumped 63.7% to Rs 99,999 crore last quarter.\n- It is a large company."]})

    m = await signed_in(app, "safety-member2@example.com", plan="gold")
    enable(app, Recorder())
    r, ev = await ask(m, "How did Reliance Industries do last quarter?")
    final = [d["text"] for e, d in ev if e == "replace"][-1]
    assert "99,999" not in final and "63.7%" not in final
    assert final.startswith(W.COMPOSED) or final == W.HONEST


from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401
