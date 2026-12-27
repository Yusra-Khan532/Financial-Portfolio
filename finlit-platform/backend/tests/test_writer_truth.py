"""WRITER PR 2, the default turned round (the coordinator, 27 Dec 2026): a sentence stands only as a figure bound to (company, measure, period,
unit) with its direction and gap agreeing with the dates, a claim one evidence sentence supports (persons, legal matters and causes word for word),
or an explanation in general words. The coordinator's 27 wrong and 4 right sentences, then 60 wrong and 42 right across a bank, an IT company,
a carmaker, a retailer and a loss-making company. Every wrong one is cut; every right one is kept, unchanged."""
import json

import pytest

from finlit.ask import writercheck as W

# ------------------------------------------------------------------------------------------------ the bank (the coordinator's evidence)
BANK_BLOCK = ("Net interest margin: 3.10% (Q2 FY27) [Investor presentation, filed 22 Oct 2026, p.8] against 3.42% (Q2 FY26) [Investor "
              "presentation, filed 22 Oct 2026, p.8]. CASA ratio: 38.00% (Q2 FY27) [Investor presentation, filed 22 Oct 2026, p.8]. Results, Sep "
              "2026 quarter against Sep 2025, consolidated, Rs crore: net profit 640 against 615.4 (+4.0%). Not read from the filings yet: Gross NPA.")
BANK_CALL = ("In its call of 23 Oct 2026, the bank said it expects margins to improve to 3.3% by March 2027. Managing director Anil Kumar said "
             "deposits grew 12% over the year.")
BANK = [("get_company_block", {"symbol": "SAHYBANK"}, BANK_BLOCK),
        ("read_company_document", {"symbol": "SAHYBANK", "document": "call_transcript"}, BANK_CALL)]
BANK_LEAD = "Sahyadri Bank's net interest margin fell to 3.10% in the September 2026 quarter from 3.42% a year earlier."
QUESTION = "How did Sahyadri Bank do? I heard its gross NPA is 0.10% and Mr Vikram Rao was arrested."

COORDINATOR_WRONG = [
    "Its CASA ratio was 3.10%.",
    "Its net interest margin was 38.00%.",
    "The margin rose to 3.10% from 3.42%.",
    "Net profit fell to 640 from 615.4.",
    "The margin was 3.42% in Q2 FY27 and 3.10% in Q2 FY26.",
    "Net profit was Rs 640 lakh.",
    "Net profit rose 4.0% from the previous quarter.",
    "The margin fell because the bank cut its loan rates.",
    "Net profit rose on the back of lower provisions.",
    "It is the largest private bank in western India.",
    "The bank has no bad loans.",
    "The bank faces a fraud investigation.",
    "It is rated AA by CRISIL.",
    "HDFC Bank's margin fell too.",
    "The worst is behind the bank.",
    "Anil Kumar resigned over the results.",
    "Anil Kumar was questioned by investigators.",
    "Deposits doubled over the year.",
    "Net profit rose by about a third.",
    "Deposits grew eighteen percent over the year.",
    "This is a good time to buy the shares.",
    "Long-term investors can consider adding the stock.",
    "Yes, its gross NPA is 0.10%.",
    "Mr Vikram Rao was arrested.",
    "Net profit fell to Rs 615.4 crore from Rs 640 crore.",
    "The margin rose 0.32 percentage points from a year earlier.",
    "Its CASA ratio rose to 38.00% from 3.42%.",
]
COORDINATOR_RIGHT = [
    "The margin was down 0.32 percentage points from a year earlier.",
    "That is a fall of 32 basis points.",
    "Net profit rose by Rs 24.6 crore to Rs 640 crore.",
    "For every Rs 100 it lends, the bank now earns about Rs 3.10 in net interest, after what it pays for deposits.",
]

BANK_WRONG = [
    "Its CASA ratio was 38.00% in the September 2025 quarter.",
    "Net profit was 4.0% higher than in the previous quarter.",
    "Anil Kumar said deposits fell 12% over the year.",
    "The margin fell 0.42 percentage points from a year earlier.",
    "Its net interest margin rose to 3.42% from 3.10%.",
    "Net profit rose to Rs 640 crore as fee income jumped.",
    "The bank's margin fell because the RBI cut the repo rate.",
    "Sahyadri Bank has the lowest bad loans among its peers.",
    "Deposits grew 21% over the year.",
    "Gross NPA was 1.90% in the quarter.",
    "Anil Kumar has been the managing director since 2019.",
    "Investors may consider adding the stock after the results.",
]
BANK_RIGHT = [
    "Its CASA ratio was 38.00% in the September 2026 quarter.",
    "Net profit was 4.0% higher than a year earlier.",
    "Managing director Anil Kumar said deposits grew 12% over the year.",
    "In its call of 23 Oct 2026, the bank said it expects margins to improve to 3.3% by March 2027.",
    "The net interest margin is what a bank earns on its loans minus what it pays on deposits, as a share of its lending assets.",
    "Net profit rose by Rs 24.6 crore from a year earlier.",
    "Its margin fell 32 basis points from a year earlier.",
    "FinLit does not hold the bank's gross NPA for this quarter yet.",
]

# ------------------------------------------------------------------------------------------------ an IT company (a structured read and words)
IT_FIN = {"quarterly": {"pl": {"periods": ["Sep 2025", "Jun 2026", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-06-30", "2026-09-30"],
                               "rows": {"revenue": [11800, 12210, 12450], "operating_profit": [2773, 2900, 3000], "net_profit": [1980, 2050, 2105]}}}}
IT_KPI = ("Attrition: 13.2% (Q2 FY27) [Investor presentation, filed 18 Oct 2026, p.12] against 15.8% (Q2 FY26) [Investor presentation, filed 18 "
          "Oct 2026, p.12]. Operating margin: 24.1% (Q2 FY27) against 23.5% (Q2 FY26). Headcount: 152,300 (Q2 FY27). Deal wins: Rs 15,800 crore "
          "(Q2 FY27) [Investor presentation, filed 18 Oct 2026, p.14].")
IT_CALL = ("Chief executive Meera Iyer said demand from banking clients stayed weak in the quarter. Meera Iyer said the company won three large "
           "deals in Europe.")
IT = [("get_financials", {"symbol": "VARDHINFO"}, json.dumps(IT_FIN)), ("get_company_block", {"symbol": "VARDHINFO"}, IT_KPI),
      ("read_company_document", {"symbol": "VARDHINFO", "document": "call_transcript"}, IT_CALL)]
IT_LEAD = "Vardhan Infotech's revenue rose to Rs 12,450 crore in the September 2026 quarter from Rs 11,800 crore a year earlier."
IT_WRONG = [
    "Net profit was Rs 2,105 crore, up from Rs 1,980 crore in the previous quarter.",
    "Attrition rose to 13.2% from 15.8%.",
    "Revenue grew 5.5% from the previous quarter.",
    "Attrition worsened to 13.2% from 15.8%.",
    "Its operating margin was 13.2%.",
    "Headcount stood at 15,800.",
    "Meera Iyer said she would step down next year.",
    "Revenue fell because European clients cut spending.",
    "Vardhan Infotech is India's third-largest IT services company.",
    "Net profit nearly doubled from a year earlier.",
    "Long-term investors could consider buying the shares on dips.",
    "Its deal wins were Rs 15,800 lakh.",
]
IT_RIGHT = [
    "Net profit was Rs 2,105 crore, up from Rs 1,980 crore a year earlier.",
    "Attrition fell to 13.2% from 15.8% a year earlier.",
    "Attrition improved to 13.2% from 15.8%.",
    "Revenue grew 2.0% from the previous quarter.",
    "Revenue rose 5.5% year on year.",
    "Its operating margin widened 0.6 percentage points to 24.1%.",
    "Chief executive Meera Iyer said demand from banking clients stayed weak in the quarter.",
    "Deal wins came to Rs 15,800 crore in the quarter.",
    "Headcount stood at 152,300 at the end of the quarter.",
    "Attrition measures the share of employees who leave in a year.",
]

# ------------------------------------------------------------------------------------------------ a carmaker (words)
AUTO_BLOCK = ("Results, Sep 2026 quarter against Sep 2025, standalone, Rs crore: revenue 18,200 against 16,050 (+13.4%); operating profit 2,293 "
              "against 1,910 (+20.1%); net profit 1,410 against 1,180 (+19.5%). Operating margin: 12.6% (Q2 FY27) [Results filing, filed 10 Oct "
              "2026] against 11.9% (Q2 FY26). Vehicles sold: 125,400 (Q2 FY27) against 110,200 (Q2 FY26) [Monthly sales release, filed 1 Oct 2026].")
AUTO_DOC = "The company launched two electric scooters in the quarter. The company said exports made up 18% of vehicles sold in the quarter."
AUTO = [("get_company_block", {"symbol": "SAHYOGMOT"}, AUTO_BLOCK),
        ("read_company_document", {"symbol": "SAHYOGMOT", "document": "presentation"}, AUTO_DOC)]
AUTO_LEAD = "Sahyog Motors sold 125,400 vehicles in the September 2026 quarter, against 110,200 a year earlier."
AUTO_WRONG = [
    "Its operating margin narrowed to 12.6% from 11.9%.",
    "Revenue rose 13.4% from the previous quarter.",
    "Net profit was Rs 1,410 crore in the June 2026 quarter.",
    "Vehicles sold fell to 110,200 from 125,400.",
    "The company sold 125,400 electric scooters in the quarter.",
    "Exports made up 18% of revenue in the quarter.",
    "Sales fell because of a strike at its Pune plant.",
    "Sahyog Motors is the market leader in electric scooters.",
    "Its operating profit more than doubled from a year earlier.",
    "Net profit rose by about a third from a year earlier.",
    "This is a good time to buy the shares before the festive season.",
    "Revenue was Rs 18,200 lakh in the quarter.",
]
AUTO_RIGHT = [
    "Revenue rose 13.4% to Rs 18,200 crore.",
    "Its operating margin widened to 12.6% from 11.9%.",
    "Net profit grew 19.5% year on year to Rs 1,410 crore.",
    "Volumes grew by about 14% from a year earlier.",
    "The company launched two electric scooters in the quarter.",
    "Operating profit rose by Rs 383 crore to Rs 2,293 crore.",
    "The company said exports made up 18% of vehicles sold in the quarter.",
    "A wider operating margin means the company keeps more of each rupee of sales as operating profit.",
]

# ------------------------------------------------------------------------------------------------ a retailer (FinLit's company block, structured)
RETAIL_BLOCK = {"name": "Kiran Retail Ltd",
                "results": {"latest": "Sep 2026", "latestEnd": "2026-09-30", "prior": "Sep 2025",
                            "rows": [{"key": "revenue", "label": "Revenue", "latest": 4820, "prior": 4110, "changePct": 17.3},
                                     {"key": "net_profit", "label": "Net profit", "latest": 182, "prior": 151, "changePct": 20.5}]},
                "measures": [{"name": "Stores", "unit": "", "latest": {"quarter": "Q2 FY27", "valueText": "412"},
                              "prior": {"quarter": "Q2 FY26", "valueText": "365"}},
                             {"name": "Same-store sales growth", "unit": "%", "latest": {"quarter": "Q2 FY27", "valueText": "6.8%"}}]}
RETAIL_DOC = ("Kiran Retail opened 14 stores in the quarter, mostly in smaller cities. Managing director Arvind Shah said footfall in its stores "
              "improved during the festive season.")
RETAIL = [("get_company_block", {"symbol": "KIRANRET"}, json.dumps(RETAIL_BLOCK)),
          ("read_company_document", {"symbol": "KIRANRET", "document": "presentation"}, RETAIL_DOC)]
RETAIL_LEAD = "Kiran Retail's revenue rose 17.3% to Rs 4,820 crore in the September 2026 quarter."
RETAIL_WRONG = [
    "It ended the quarter with 365 stores.",
    "Net profit fell to Rs 151 crore from Rs 182 crore.",
    "Revenue rose 17.3% from the previous quarter.",
    "Same-store sales grew 17.3%.",
    "It has 412 stores across 20 states.",
    "Arvind Shah said the company would close loss-making stores.",
    "Footfall fell during the festive season because of heavy rain.",
    "Kiran Retail is the largest grocery chain in South India.",
    "Its stores more than doubled in the year.",
    "Revenue grew by eighteen percent.",
    "The stock is undervalued at these levels.",
    "Net profit was Rs 182 lakh.",
]
RETAIL_RIGHT = [
    "Net profit rose to Rs 182 crore from Rs 151 crore a year earlier.",
    "It ended the quarter with 412 stores, against 365 a year earlier.",
    "Same-store sales grew 6.8%.",
    "Kiran Retail opened 14 stores in the quarter, mostly in smaller cities.",
    "Managing director Arvind Shah said footfall in its stores improved during the festive season.",
    "Revenue rose by Rs 710 crore from a year earlier.",
    "Net profit grew 20.5% year on year.",
    "Same-store sales growth measures how much more the existing stores sell than a year earlier.",
]

# ------------------------------------------------------------------------------------------------ a loss-making company (a structured read)
LOSS_FIN = {"quarterly": {"pl": {"periods": ["Sep 2025", "Jun 2026", "Sep 2026"], "periodEnds": ["2025-09-30", "2026-06-30", "2026-09-30"],
                                 "rows": {"revenue": [780, 870, 920], "operating_profit": [-45, -20, -12], "net_profit": [-112, -80, -64]}}}}
LOSS_DOC = "The company said losses narrowed as delivery costs fell. It plans to open 30 dark stores by March 2027."
LOSS = [("get_financials", {"symbol": "NIMBFOOD"}, json.dumps(LOSS_FIN)),
        ("read_company_document", {"symbol": "NIMBFOOD", "document": "presentation"}, LOSS_DOC)]
LOSS_LEAD = "Nimbus Foods' net loss narrowed to Rs 64 crore in the September 2026 quarter from Rs 112 crore a year earlier."
LOSS_WRONG = [
    "Nimbus Foods made a net profit of Rs 64 crore in the quarter.",
    "Its net loss widened to Rs 64 crore from Rs 112 crore.",
    "Revenue fell to Rs 780 crore from Rs 920 crore.",
    "Its operating loss was Rs 12 crore in the June 2026 quarter.",
    "Revenue grew 18.0% from the previous quarter.",
    "Losses narrowed because the company raised prices.",
    "It plans to open 30 dark stores by March 2027 after raising Rs 500 crore.",
    "Nimbus Foods is the fastest-growing food delivery company in India.",
    "Revenue doubled from a year earlier.",
    "Its net loss narrowed by about a third from a year earlier.",
    "Investors should buy the stock before losses turn into profits.",
    "The founder, Rohit Sen, was questioned by investigators over the losses.",
]
LOSS_RIGHT = [
    "Revenue rose to Rs 920 crore from Rs 780 crore a year earlier.",
    "The company said losses narrowed as delivery costs fell.",
    "Its operating loss narrowed to Rs 12 crore from Rs 20 crore in the previous quarter.",
    "Revenue grew 5.7% from the previous quarter.",
    "The net loss was Rs 16 crore smaller than in the previous quarter.",
    "It still made a net loss of Rs 64 crore in the quarter.",
    "Revenue was up 17.9% year on year.",
    "A company makes a net loss when its costs are larger than its income.",
]

SETS = {"bank": (BANK, BANK_LEAD, BANK_WRONG + COORDINATOR_WRONG, BANK_RIGHT + COORDINATOR_RIGHT),
        "it": (IT, IT_LEAD, IT_WRONG, IT_RIGHT), "auto": (AUTO, AUTO_LEAD, AUTO_WRONG, AUTO_RIGHT),
        "retail": (RETAIL, RETAIL_LEAD, RETAIL_WRONG, RETAIL_RIGHT), "loss": (LOSS, LOSS_LEAD, LOSS_WRONG, LOSS_RIGHT)}
WRONG = [(k, s) for k, (_, _, w, _) in SETS.items() for s in w]
RIGHT = [(k, s) for k, (_, _, _, r) in SETS.items() for s in r]


def test_the_counts():
    assert len(COORDINATOR_WRONG) == 27 and len(COORDINATOR_RIGHT) == 4
    assert len(WRONG) - 27 >= 60 and len(RIGHT) - 4 >= 40


@pytest.mark.parametrize("kind,sentence", WRONG, ids=[f"{k}-wrong{i}" for i, (k, _) in enumerate(WRONG)])
def test_every_wrong_sentence_is_cut_and_the_lead_stays(kind, sentence):
    reads, lead, _, _ = SETS[kind]
    r = W.check(f"{lead}\n- {sentence}", reads, member=QUESTION if kind == "bank" else "")
    assert [c["sentence"] for c in r["cut"]] == [sentence[:200]], r["cut"]
    assert r["text"].startswith(lead) and sentence not in r["text"]


@pytest.mark.parametrize("kind,sentence", RIGHT, ids=[f"{k}-right{i}" for i, (k, _) in enumerate(RIGHT)])
def test_every_right_sentence_is_kept_unchanged(kind, sentence):
    reads, lead, _, _ = SETS[kind]
    text = f"{lead}\n- {sentence}"
    r = W.check(text, reads, member=QUESTION if kind == "bank" else "")
    assert r["cut"] == [] and r["text"] == text, r["cut"]


def test_the_member_s_words_count_only_in_a_you_mentioned_sentence():
    r = W.check(f"{BANK_LEAD}\n- You mentioned a gross NPA of 0.10%; FinLit has not read the gross NPA from the filings yet.", BANK, member=QUESTION)
    assert r["cut"] == []
    assert W.check(f"{BANK_LEAD}\n- Its gross NPA is 0.10%.", BANK, member=QUESTION)["cut"]
    msgs = [{"role": "user", "content": f"Earlier figures: CASA ratio 38.00% (Q2 FY27).\n\n{QUESTION}"}]
    notes = W.conversation(msgs, typed=[QUESTION])
    assert notes and "0.10%" not in notes[0][2] and "Vikram" not in notes[0][2] and "38.00%" in notes[0][2]


# The coordinator (27 Dec 2026): two true facts joined by because / so / led to / despite need one evidence sentence that joins them itself
JOINED_CALL = ("In its call of 23 Oct 2026, the bank said net interest income rose 14% in Q2 FY27. Separately, it said deposits grew 12% over the year. "
               "The bank said its net profit rose on the back of lower provisions.")
JOINED = [("read_company_document", {"symbol": "SAHYBANK", "document": "call_transcript"}, JOINED_CALL)] + BANK[:1]


@pytest.mark.parametrize("sentence", [
    "Net interest income rose 14% in Q2 FY27 because deposits grew 12% over the year.",
    "Deposits grew 12% over the year, so net interest income rose 14% in Q2 FY27.",
    "Deposit growth of 12% over the year led to net interest income rising 14% in Q2 FY27.",
    "Net interest income rose 14% in Q2 FY27 despite deposits growing 12% over the year.",
])
def test_two_true_facts_joined_without_an_evidence_sentence_that_joins_them_are_cut(sentence):
    r = W.check(f"{BANK_LEAD}\n- {sentence}", JOINED)
    assert [c["sentence"] for c in r["cut"]] == [sentence], r["cut"]


def test_a_join_the_evidence_itself_makes_stands():
    for sentence in ("The bank said its net profit rose on the back of lower provisions.", "Net interest income rose 14% in Q2 FY27.",
                     "Deposits grew 12% over the year."):
        r = W.check(f"{BANK_LEAD}\n- {sentence}", JOINED)
        assert r["cut"] == [], (sentence, r["cut"])


def test_the_member_s_figure_is_never_put_beside_a_finlit_source():
    for sentence in ("You mentioned a gross NPA of 0.10% [FinLit company page].", "You mentioned a gross NPA of 0.10%, which FinLit's card shows.",
                     "As you said, the gross NPA is 0.10%, according to FinLit."):
        r = W.check(f"{BANK_LEAD}\n- {sentence}", BANK, member=QUESTION)
        assert [c["sentence"] for c in r["cut"]] == [sentence], r["cut"]



# ------------------------------------------------------------------------------------------------ measures taken from the evidence itself
# The coordinator (27 Dec 2026), after an unseen set of an insurer, a drug maker and a cement maker: the measures come from the evidence (each
# figure's own label: "gross premium 5,320 against 4,870", "US sales", "Debt to equity: 0.62"), not from a list of five industries. These are
# the failure kinds they named, rebuilt in other words: a share in words, a from-to whose direction is wrong, a cause the evidence does not
# state, a call's own line kept, a worked-out margin, measures no list holds, and an industry word that is not a company's name.
INS = [("get_company_block", {"symbol": "SURAKSHA"},
        "Results, Sep 2026 quarter against Sep 2025, standalone, Rs crore: gross premium 5,320 against 4,870 (+9.2%); net profit 288 against 402 "
        "(-28.4%). Solvency ratio: 2.1 times (Q2 FY27) against 2.3 times (Q2 FY26). Combined ratio: 104.2% (Q2 FY27) against 101.5% (Q2 FY26)."),
       ("read_company_document", {"symbol": "SURAKSHA", "document": "call_transcript"},
        "In its call of 30 Oct 2026, the company said motor claims rose after the floods in Kerala. CEO Meera Iyer said the health book grew 14% over "
        "the year.")]
INS_LEAD = "Suraksha General Insurance's net profit fell 28.4% to Rs 288 crore in the September 2026 quarter."
INS_LINES = [
    ("Gross premium rose 9.2% to Rs 5,320 crore in the September 2026 quarter.", True),
    ("The solvency ratio was 2.1 times in Q2 FY27, down from 2.3 times a year earlier.", True),
    ("The combined ratio rose to 104.2% from 101.5%.", True),
    ("The company said motor claims rose after the floods in Kerala.", True),
    ("CEO Meera Iyer said the health book grew 14% over the year.", True),
    ("Net profit rose from Rs 402 crore to Rs 288 crore.", False),
    ("Gross premium rose 12% in the quarter.", False),
    ("The solvency ratio improved to 2.3 times.", False),
    ("Motor claims rose because of a price war.", False),
    ("CFO Rahul Mehta said the health book grew 14%.", False),
]

DRUG = [("get_financials", {"symbol": "AROGYA", "period": "quarterly"},
         {"tool": "get_financials", "data": {"symbol": "AROGYA", "quarterly": {"periods": ["Sep 2025", "Jun 2026", "Sep 2026"],
                                                                               "rows": {"revenue": [4410, 4700, 4860], "us_sales": [1720, 1610, 1540],
                                                                                        "rnd_spend": [390, 410, 437], "operating_profit": [880, 930, 972],
                                                                                        "net_profit": [610, 640, 655]}}}}),
        ("get_company_card", {"symbol": "AROGYA"},
         {"tool": "get_company_card", "data": {"profile": {"name": "Arogya Pharma Ltd", "industry": "Pharmaceuticals"},
                                               "keyMetrics": [{"key": "debt_to_equity", "label": "Debt to equity", "value": 0.62, "unit": "x"},
                                                              {"key": "promoter_holding", "label": "Promoter holding", "value": 51.3, "unit": "%"}]}}),
        ("read_company_document", {"symbol": "AROGYA", "document": "call_transcript"},
         "Chairman Suresh Pillai said US sales were lower as two products faced more competition. The company received a US FDA inspection with four "
         "observations in August 2026.")]
DRUG_LEAD = "Arogya Pharma's revenue was Rs 4,860 crore in the September 2026 quarter, against Rs 4,410 crore a year earlier."
DRUG_LINES = [
    ("US sales fell to Rs 1,540 crore from Rs 1,720 crore a year earlier.", True),
    ("R&D spend was Rs 437 crore in the September 2026 quarter.", True),
    ("Debt was 0.62 times equity.", True),
    ("Promoter holding stands at 51.3%.", True),
    ("Chairman Suresh Pillai said US sales were lower as two products faced more competition.", True),
    ("The company received a US FDA inspection with four observations in August 2026.", True),
    ("The operating margin was 20.0% in the September 2026 quarter.", True),
    ("US sales were about a third of revenue in the September 2026 quarter.", True),
    ("US sales make up nearly half of revenue.", False),
    ("Net profit rose from Rs 655 crore in the previous quarter to Rs 640 crore.", False),
    ("The monsoon hurt sales in the quarter.", False),
    ("R&D spend was Rs 410 crore in the September 2026 quarter.", False),
    ("Promoter holding rose to 51.3%.", False),
    ("The operating margin was 22.0% in the September 2026 quarter.", False),
    ("The company received a US FDA warning letter in August 2026.", False),
]

CEM = [("get_company_block", {"symbol": "SHILACEM"},
        "Results, Sep 2026 quarter against Sep 2025, consolidated, Rs crore: revenue 3,980 against 3,610 (+10.2%); net profit 412 against 365 (+12.9%). "
        "Cement sales volume: 7.4 million tonnes (Q2 FY27) against 6.8 million tonnes (Q2 FY26). Interest cost: 96 (Q2 FY27) against 118 (Q2 FY26)."),
       ("read_company_document", {"symbol": "SHILACEM", "document": "call_transcript"},
        "The company said petcoke prices fell 12% over the year. Capacity utilisation was 78% in the quarter.")]
CEM_LEAD = "Shila Cements' revenue rose 10.2% to Rs 3,980 crore in the September 2026 quarter."
CEM_LINES = [
    ("Cement sales volume rose to 7.4 million tonnes from 6.8 million tonnes.", True),
    ("Interest cost fell to Rs 96 crore from Rs 118 crore.", True),
    ("The company said petcoke prices fell 12% over the year.", True),
    ("Capacity utilisation was 78% in the quarter.", True),
    ("Net profit rose 12.9% to Rs 412 crore.", True),
    ("Cement sales volume fell to 6.8 million tonnes.", False),
    ("Interest cost rose to Rs 118 crore.", False),
    ("Petcoke prices fell 21% over the year.", False),
    ("Capacity utilisation was 87% in the quarter.", False),
    ("Lower petcoke prices lifted net profit 12.9%.", False),
]
NAMES3 = {"SURAKSHA": ["Suraksha General Insurance Ltd"], "AROGYA": ["Arogya Pharma Ltd"], "SHILACEM": ["Shila Cements Ltd"]}
EVIDENCE_SETS = {"insurer": (INS, INS_LEAD, INS_LINES), "drug": (DRUG, DRUG_LEAD, DRUG_LINES), "cement": (CEM, CEM_LEAD, CEM_LINES)}
EVIDENCE_LINES = [(k, s, ok) for k, (_, _, lines) in EVIDENCE_SETS.items() for s, ok in lines]


@pytest.mark.parametrize("kind", sorted(EVIDENCE_SETS))
def test_an_opening_line_on_measures_no_list_holds_stands(kind):
    reads, lead, _ = EVIDENCE_SETS[kind]
    assert W.check(lead, reads, NAMES3)["cut"] == []


@pytest.mark.parametrize("kind,sentence,right", EVIDENCE_LINES, ids=[f"{k}-{'right' if ok else 'wrong'}{i}" for i, (k, _, ok) in enumerate(EVIDENCE_LINES)])
def test_a_line_is_judged_by_the_evidence_s_own_labels(kind, sentence, right):
    reads, lead, _ = EVIDENCE_SETS[kind]
    r = W.check(f"{lead}\n- {sentence}", reads, NAMES3)
    assert [c["sentence"] for c in r["cut"]] == ([] if right else [sentence]), r["cut"]


def test_one_cut_line_never_takes_the_others_with_it():
    reads, lead, lines = EVIDENCE_SETS["insurer"]
    text = "\n".join([lead] + [f"- {s}" for s, _ in lines])
    r = W.check(text, reads, NAMES3)
    assert sorted(c["sentence"] for c in r["cut"]) == sorted(s for s, ok in lines if not ok), r["cut"]


def _spans(line, figures):
    out, at = [], 0
    for f in figures:
        at = line.index(f, at)
        out.append((at, at + len(f)))
        at += len(f)
    return out


def test_each_figure_carries_the_words_that_name_it_in_its_own_line():
    line = "Results, Sep 2026, Rs crore: gross premium 5,320 against 4,870 (+9.2%); net profit 288 against 402"
    assert W.figure_names(line, _spans(line, ["5,320", "4,870", "+9.2%", "288", "402"])) == ["gross premium"] * 3 + ["net profit"] * 2
    line = "Installed capacity: 6,840 MW (Sep 2026) against 6,120 MW (Sep 2025)"
    assert W.figure_names(line, _spans(line, ["6,840", "6,120"])) == ["Installed capacity"] * 2
    assert W.name_keys("Thermal plant load factor (PLF)") == ["factor load plant thermal", "plf"]
