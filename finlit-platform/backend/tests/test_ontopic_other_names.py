"""One thing under its other name (the coordinator, 27 Dec 2026, after #2813): a right reply that writes the long name for the short one, or the
other way round, is read as naming it. The names come from lists FinLit already holds only: the Glossary's own names and aliases, and the company
list's names and symbols (companies.ALIASES, and the loaded list). Both directions; a short form only in capitals; every pair has a one-sided
twin that stays 0. No threshold moves. Also: "compare" is no topic word once both compared things stand, the criterion after the second thing
("on margins") is no part of it, and one thing per clause is read together. Company names are listed companies' own; every figure is invented."""
import time

import pytest

from finlit.ask import companies as C
from finlit.ask import ontopic as O

ROWS = [["TCS", "Tata Consultancy Services Ltd", "532540", 1], ["INFY", "Infosys Ltd", "500209", 1], ["SBIN", "State Bank of India", "500112", 1],
        ["HDFCBANK", "HDFC Bank Ltd", "500180", 1], ["MARUTI", "Maruti Suzuki India Ltd", "532500", 1], ["HYUNDAI", "Hyundai Motor India Ltd", "544274", 1],
        ["IDEA", "Vodafone Idea Ltd", "532822", 1]]


@pytest.fixture
def listed(monkeypatch):
    names, symbols = C.index_from(ROWS)
    monkeypatch.setitem(C._cache, "at", time.monotonic())
    monkeypatch.setitem(C._cache, "names", names)
    monkeypatch.setitem(C._cache, "symbols", symbols)
    monkeypatch.setitem(C._cache, "codes", C.codes_from(ROWS))
    monkeypatch.setitem(O._COMPANY_GROUPS, "at", None)
    yield


# (question, right reply under the other name, its one-sided twin)
PAIRS = [
    ("What is the difference between a SIP and a lump sum investment?",
     "A systematic investment plan puts in a fixed amount each month; a lump sum goes in at once.",
     "A systematic investment plan puts in a fixed amount each month."),
    ("What is the difference between a systematic investment plan and a lump sum?",
     "A SIP invests a fixed amount each month; a lump sum is invested at once.",
     "A SIP invests a fixed amount each month."),
    ("What is the difference between ROE and ROCE?",
     "Return on equity divides profit by shareholders' equity; ROCE divides operating profit by all capital employed.",
     "Return on equity was 18% at Vega Foods."),
    ("What is the difference between an FD and a debt fund?",
     "A fixed deposit pays a set rate; a debt fund's return moves with bond prices.",
     "A fixed deposit pays a set rate of interest."),
    ("What is the difference between a fixed deposit and a debt fund?",
     "An FD pays a set rate; a debt fund's return moves with bond prices.",
     "An FD pays a set rate of interest."),
    ("Compare TCS and Infosys on margins",
     "Tata Consultancy Services' operating margin was 24.5% and Infosys' 21.0% in Jul–Sep 2026.",
     "Tata Consultancy Services' operating margin was 24.5% in Jul–Sep 2026."),
    ("Compare SBI and HDFC Bank",
     "State Bank of India's net profit was ₹18,000 Cr and HDFC Bank's ₹17,000 Cr in Jul–Sep 2026.",
     "State Bank of India's net profit was ₹18,000 Cr in Jul–Sep 2026."),
    ("Compare State Bank of India and HDFC Bank",
     "SBI's net profit was ₹18,000 Cr and HDFC Bank's ₹17,000 Cr in Jul–Sep 2026.",
     "SBI's net profit was ₹18,000 Cr in Jul–Sep 2026."),
]


@pytest.mark.parametrize("question, right, one_side", PAIRS)
def test_a_compared_thing_stands_under_its_other_name_and_one_side_alone_stays_0(listed, question, right, one_side):
    assert O.compared_stand(question, right) is True
    assert O.on_topic(question, right) > 0.0
    assert O.comparison_unanswered(question, one_side)
    assert O.on_topic(question, one_side) == 0.0 and O.direct_of(question, one_side) == 0.0


@pytest.mark.parametrize("question, right, one_side", [
    ("Compare Maruti and Hyundai", "Maruti's revenue grew 9% and Hyundai's 4% in FY26.", "Maruti's revenue grew 9% in FY26."),
    ("Compare SBI and HDFC Bank", "SBI's net profit was ₹18,000 Cr and HDFC Bank's ₹17,000 Cr in Jul–Sep 2026.",
     "SBI's net profit was ₹18,000 Cr in Jul–Sep 2026."),
    ("Compare TCS and Infosys on margins", "TCS's operating margin was 24.5% and Infosys' 21.0% in Jul–Sep 2026.",
     "TCS's operating margin was 24.5% in Jul–Sep 2026."),
])
def test_both_named_by_their_short_names_is_no_longer_0_and_one_alone_stays_0(question, right, one_side):
    # "compare" is no topic word once both stand; "on margins" is the criterion, not the second company (#2813 read it as "infosys margin")
    assert O.on_topic(question, right) >= 0.8
    assert O.on_topic(question, one_side) == 0.0


def test_the_criterion_is_cut_from_the_second_thing():
    assert O.compared_sides("Compare TCS and Infosys on margins") == [["tcs"], ["infosy"]]
    assert O.compared_sides("Compare Maruti Suzuki and Tata Motors in terms of growth") == [["maruti", "suzuki"], ["tata", "motor"]]


def test_a_short_form_counts_only_in_capitals(listed):
    q = "What is the difference between a systematic investment plan and a lump sum?"
    assert not O.compared_stand(q, "Take a sip of tea; a lump sum is paid at once.")      # "sip" is no SIP: its other name needs capitals
    assert O.compared_stand(q, "A SIP invests each month; a lump sum is paid at once.")
    # "idea" is no Vodafone Idea: a symbol is a name only as written in capitals
    assert O.other_names("Compare Vodafone Idea and Bharti Airtel", "Here is an idea: compare the two.") == set()
    assert "vodafone" in O.other_names("Compare Vodafone Idea and Bharti Airtel", "IDEA's revenue fell; Bharti Airtel's rose.")


def test_two_acronyms_under_one_entry_name_a_kind_not_one_thing():
    # the Glossary's stock-exchange entry lists NSE and BSE: neither stands for the other
    assert not any({("nse",), ("bse",)} <= {f[0] for f in g} for g in O._glossary_groups())
    assert O.on_topic("What is the difference between NSE and BSE?", "BSE is Asia's oldest stock exchange.") == 0.0


def test_only_what_the_question_asked_is_added_never_every_alias():
    q, a = "What is the difference between ROE and ROCE?", "Return on equity divides profit by equity; ROCE divides operating profit by capital."
    assert O.other_names(q, a) == {"roe"}
    assert O.other_names("What is Vega Foods' revenue?", a) == set()          # the question named neither name of ROE


def test_a_period_or_peer_comparison_is_not_held_to_two_sides():
    assert O.compared_stand("What is the 2-year vs 10-year spread?", "FinLit holds no US 2-year yield figure.") is None
    assert O.compared_stand("Compare Sahyog Bank's NIM with its peers", "Sahyog Bank's NIM was 3.4%.") is None
