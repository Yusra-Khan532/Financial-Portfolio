"""An everyday phrase never names a company (27 Dec 2026): "all-time high" is not All Time Plastics. Read against the website's own list of names."""
import json
from pathlib import Path

import pytest

from finlit.ask import companies as C

ROWS = json.loads((Path(__file__).parents[2] / "frontend" / "public" / "demo" / "search-index.json").read_text(encoding="utf-8"))["rows"]
NAMES, SYMBOLS = C.index_from(ROWS)
BANK = {q["id"]: q["question"] for q in json.loads((Path(C.__file__).parent / "qbank.json").read_text(encoding="utf-8"))["questions"]}


def found(q):
    return C.find(q, NAMES, SYMBOLS)


@pytest.mark.parametrize("q", ["MKT-03", "BND-09", "XIM-12", "XIM-23", "COM-35"])
def test_the_bank_s_questions_that_name_no_listed_company(q):
    assert found(BANK[q]) == []


@pytest.mark.parametrize("q", [
    "Is the Sensex at an All-Time High?", "What is a time deposit?", "What does JP Morgan say about India?", "Are margins under pressure this year?", "Which electronics makers export from India?",
    "How do national securities depositories work?", "What is an investment trust?", "What does an asset reconstruction company do?", "Which cement makers are strongest in South India?",
    "How big is the Indian renewable energy sector?", "Did rates rise by one point?", "What is state trading in fertilisers?", "Why did Silicon Valley Bank fail?", "Which ports are on the east coast?",
    "How does market share India data get made?", "What are transformers and switchgear used for?", "Which firms make eco friendly packaging?", "What are inter state sales under GST?",
    "How does housing development drive cement demand?", "Which five star hotels are listed?", "What is the future market for solar power?", "What are fertilizers and how are they subsidised?"])
def test_ordinary_questions_name_no_company(q):
    assert found(q) == []


@pytest.mark.parametrize("q, sym", [
    ("titan results", "TITAN"), ("itc dividend", "ITC"), ("reliance share price", "RELIANCE"), ("infosys margins", "INFY"), ("tcs revenue growth", "TCS"), ("hdfc bank npa", "HDFCBANK"),
    ("dixon results", "DIXON"), ("maruti sales this quarter", "MARUTI"), ("sun pharma us sales", "SUNPHARMA"), ("asian paints volume growth", "ASIANPAINT"), ("jsw steels debt", "JSWSTEEL"),
    ("power grid dividend", "POWERGRID"), ("info edge valuation", "NAUKRI"), ("data patterns order book", "DATAPATTNS"), ("indian overseas bank npa", "IOB"), ("south indian bank results", "SOUTHBANK"),
    ("solar industries orders", "SOLARINDS"), ("tata consumer margins", "TATACONSUM"), ("pidilite working capital", "PIDILITIND"), ("bharat heavy electricals orders", "BHEL"), ("granules results", "GRANULES"),
    ("easy trip planners revenue", "EASEMYTRIP")])
def test_a_company_named_in_small_letters_is_still_read(q, sym):
    assert found(q) == [sym]


@pytest.mark.parametrize("q, sym", [
    ("all time plastics results", "ALLTIME"), ("What does ALLTIME make?", "ALLTIME"), ("electronics mart india sales", "EMIL"), ("morgan ventures profit", "526237"),
    ("pressure sensitive systems results", "526773"), ("transformers and rectifiers orders", "TARIL"), ("ARCIL results", "ARCIL")])
def test_the_same_companies_by_their_own_name_or_symbol(q, sym):
    assert found(q) == [sym]


def test_every_listed_phrase_is_a_short_name_and_no_company_s_whole_name():
    whole, short = {k for k, _, loose in NAMES if not loose}, {k for k, _, loose in NAMES if loose}
    assert C.PHRASES <= short and not C.PHRASES & whole


def test_every_company_is_still_found_by_its_full_name():
    lost = [(sym, key) for key, sym, loose in NAMES if not loose and key not in C.ORDINARY | C.CONCEPT_WORDS and any(key.startswith(p) for p in C.PHRASES) and sym not in C.find(key, NAMES, SYMBOLS, 3)]
    assert lost == []


@pytest.mark.parametrize("q, syms", [
    ("Compare HDFC Life, SBI Life and ICICI Prudential Life on their latest quarter's results", {"HDFCLIFE", "SBILIFE", "ICICIPRULI"}), ("icici prudential life results", {"ICICIPRULI"}),
    ("ICICI Prudential AMC results", {"ICICIAMC"}), ("HDFC AMC margins", {"HDFCAMC"}), ("ICICI Lombard results", {"ICICIGI"}),
    ("How is the HDFC Flexi Cap fund doing?", set()), ("ICICI Prudential Bluechip fund returns", set()), ("HDFC Mid Cap or HDFC Small Cap?", set()),
    ("why is icici low on last quarter", {"ICICIBANK"}), ("hdfc results", {"HDFCBANK"}), ("Compare ICICI and HDFC", {"ICICIBANK", "HDFCBANK"}), ("HDFC Bank or HDFC Life?", {"HDFCBANK", "HDFCLIFE"})])
def test_a_group_s_other_business_is_not_its_bank(q, syms):
    assert set(C.find(q, NAMES, SYMBOLS, 4)) == syms


@pytest.mark.parametrize("q, syms", [
    ("Go Fashion results", {"GOCOLORS"}), ("How did Go Fashion do last quarter?", {"GOCOLORS"}), ("go fashion india results", {"GOCOLORS"}), ("Compare Go Fashion and Titan", {"GOCOLORS", "TITAN"}),
    ("where can i go fashion shopping", set()), ("Go fashion shopping in Delhi", set()), ("Go Fashion Shopping", set()), ("What does the word go fashion mean?", set())])
def test_a_name_with_a_two_letter_first_word_is_read_only_when_written_as_one(q, syms):
    assert set(C.find(q, NAMES, SYMBOLS, 4)) == syms


def test_a_rights_entitlement_beside_a_company_does_not_take_its_short_name():
    rows = [*ROWS, ["OLAELEC-RE", "Ola Electric Mobility Ltd-RE", "", 0]]
    for listed in (rows, [*ROWS, ["OLARE", "Ola Electric Mobility RE", "", 0]]):
        names, symbols = C.index_from(listed)
        assert C.find("Ola Electric results", names, symbols) == ["OLAELEC"] and C.find("ola electric share price", names, symbols) == ["OLAELEC"]
    # two companies that do start the same way still leave it open
    names, symbols = C.index_from([*ROWS, ["OLAX", "Ola Electric Batteries Ltd", "", 0]])
    assert C.find("ola electric results", names, symbols) == []
