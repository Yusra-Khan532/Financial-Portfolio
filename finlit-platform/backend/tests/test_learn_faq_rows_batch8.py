"""FAQ rows, batch 8 (the coordinator, 27 Dec 2026): eleven questions from the general list, each one FAQ row on an existing Learn page,
and REG-08's first sentence (batch 2), which now states the 25% minimum and who can be exempted. Four explain themselves (a definition,
a mechanism or arithmetic on assumed figures); the rest answer from official text (SEBI's ICDR Regulations, the UK government) or from
figures a FinLit page already shows, each with its source in the page's list. Each is checked as a member meets it: the question once, a
first sentence within 45 words with its subject, no advice words, its facts."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-8.md"
BATCH2 = TEXTS.with_name("batch-2.md")
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

REWRITES = [
    ("REG-08", "B93", "What is the minimum public shareholding rule, and who is exempt?", "keep at least 25% of its shares with the public"),
]
ROWS = [
    ("EDU-07", "B93", "What is the difference between a stock exchange, a broker and a depository?", "A stock exchange runs the market"),
    ("CUR-08", "B87", "Does the RBI intervene in the currency market, and how can you tell?", "The RBI does intervene"),
    ("CUR-18", "B87", "What is the carry trade, and why does it unwind suddenly?", "A carry trade is borrowing in a low-interest currency"),
    ("DEA-03", "B93", "What does the red herring prospectus say about the use of proceeds and risks?", "A red herring prospectus"),
    ("ESG-08", "B62", "How much money is in sustainable funds globally, and is it flowing in or out?", "FinLit has no figure for the money in sustainable funds worldwide"),
    ("FIS-15", "B81", "How do production-linked incentive (PLI) schemes work, and which sectors benefit?", "A production-linked incentive (PLI) scheme pays"),
    ("PRT-14", "B91", "What are factor exposures (value, momentum, size, quality) in my portfolio?", "Factor exposures show how much a portfolio leans"),
    ("PRT-15", "B91", "How often should I rebalance, and what does it cost in tax?", "There is no set frequency for rebalancing"),
    ("CBK-17", "B42", "How does a Fed rate cut affect the rupee and Indian stocks?", "A Fed rate cut tends to support the rupee and Indian stocks"),
    ("EDU-13", "B77", "Why is free cash flow more important than accounting profit for valuation?", "Free cash flow is what discounted cash flow valuation uses"),
    ("XIM-19", "B66", "What does the India–UK trade agreement change for exporters?", "has since 15 Jul 2026 let 99% of Indian goods"),
]
FACTS = {
    "REG-08": ["Rule 19A of the Securities Contracts (Regulation) Rules, 1957 requires", "only a listed company controlled by government or public sector companies can be exempted",
               "rule 19A(6), as amended up to 13 Mar 2026"],
    "EDU-07": ["a broker is the registered member", "a depository keeps your shares in electronic form in a demat account", "depository participant"],
    "CUR-08": ["the sign FinLit can show is the reserves", "every Friday for the week to the previous Friday", "fell $5.46 bn", "gold rose $4.74 bn", "$698.59 bn (RBI data, via All India Radio, 11 Dec 2026)",
               "FinLit's Rupee and forex reserves page"],
    "CUR-18": ["about 2.5 points a year", "a 3% rise in the yen", "around 1.5% from 21 Dec 2026", "4.00–4.25% from 9 Dec 2026", "August 2024"],
    "DEA-03": ["as amended up to 21 Mar 2026", "at most 25% of the amount raised", "above ₹100 crore", "credit rating agency", "approved on 22 Dec 2026",
               "in order of materiality"],
    "ESG-08": ["at least 80% of its assets", "Master Circular for Mutual Funds, 20 Mar 2026"],
    "FIS-15": ["a set percentage of its extra sales", "Fourteen sectors", "₹1.91 lakh crore", "₹2,40,138 crore", "₹64,873 crore", "₹45,158 crore", "₹44,326 crore", "released on 21 Jul 2026",
               "₹28,748 crore had been paid by 31 Dec 2025", "drones"],
    "PRT-14": ["0.6 × 1.0 + 0.4 × (−0.5) = +0.4", "market averages zero", "a loading of 0.3 on momentum"],
    "PRT-15": ["a sale at a gain can be taxed, by how long the units were owned", "taxed at 20%", "12.5% on gains above ₹1.25 lakh a year", "Income-tax Act, 2025", "₹2,500", "₹4,000", "without a taxable sale"],
    "CBK-17": ["on 9 Dec 2026 it raised the federal funds target to 4.00–4.25%", "27 Jan 2027", "higher US bond yields"],
    "EDU-13": ["100 + 20 − 30 − 60 = ₹30 crore", "₹70 crore less than profit"],
    "XIM-19": ["the UK government said on 17 Jul 2026", "Signed on 24 Jul 2025", "90% of UK goods", "seafood", "rules of origin", "£25.5 billion",
               "its own projection"],
}
SOURCES = {
    "B87": ["India's foreign exchange reserves, week to 4 Dec 2026 (RBI data)", "FOMC statement"],
    "B93": ["Issue of Capital and Disclosure Requirements Regulations, 2018, as amended up to 21 Mar 2026"],
    "B81": ["PLI schemes, data to 31 Mar 2026", "PLI scheme, data to 31 Dec 2025"],
    "B42": ["FOMC statement", "Annual Report 2025-26, Chapter 6"],
    "B66": ["Historic UK-India Free Trade Agreement is now in effect"],
}
LINKS = {
    "B87": ["newsonair.gov.in", "monetary20261209a.htm"],
    "B93": ["last-amended-on-march-21-2026-_100581.html"],
    "B81": ["PRID=2287008", "PRID=2230621"],
    "B66": ["https://www.gov.uk/government/news/historic-uk-india-free-trade-agreement-is-now-in-effect"],
}
ALL = REWRITES + ROWS


def _doc(doc_id):
    return json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _faq_rows(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return {_text(q): _text(a) for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _src(doc_id):
    return next(s for s in _doc(doc_id)["sections"] if s["key"] == "src")["body_html"]


def test_each_row_is_one_faq_on_an_existing_page():
    for rid, doc_id, q, _ in ALL:
        d = _doc(doc_id)
        assert list(_faq_rows(d)).count(q) == 1, rid
        assert d["questions"].count(q) == 1, rid
        assert [x["q"] for x in d["ai_answers"]].count(q) == 1, rid


def test_the_short_answer_is_the_first_sentence_with_its_subject():
    for rid, doc_id, q, subject in ALL:
        d = _doc(doc_id)
        a = next(x for x in d["ai_answers"] if x["q"] == q)
        row = _faq_rows(d)[q]
        assert row.startswith(a["a"]) and a["a"].endswith("."), rid
        assert len(a["a"].split()) <= 45, (rid, len(a["a"].split()))
        assert subject in a["a"], rid
        if (rid, doc_id, q, subject) in ROWS:       # a rewrite keeps its own src, e.g. CTY-EU-02's "What the ECB says · ECB"
            assert a["src"].endswith("› Questions people ask · FinLit"), rid
            assert "What to watch:" in row, rid


def test_reg08_states_the_minimum_and_the_exemption_in_its_first_sentence():
    d = _doc("B93")
    a = next(x for x in d["ai_answers"] if x["q"] == REWRITES[0][2])["a"]
    assert "at least 25%" in a and "exempted" in a and len(a.split()) <= 40, a
    assert a in BATCH2.read_text(encoding="utf-8")


def test_the_fed_row_says_the_latest_move_was_a_rise():
    row = _faq_rows(_doc("B42"))[ROWS[8][2]]
    assert "went the other way" in row and "raised" in row


def test_no_advice_words_in_the_rows():
    for rid, doc_id, q, _ in ALL:
        row = _faq_rows(_doc(doc_id))[q]
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ALL}
    for rid, needles in FACTS.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n in row, (rid, n)
    for doc_id, needles in SOURCES.items():
        for n in needles:
            assert n in _text(_src(doc_id)), (doc_id, n)
    for doc_id, links in LINKS.items():
        for u in links:
            assert u in _src(doc_id), (doc_id, u)


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, _, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ROWS)
