"""FAQ rows, batch 7 (the coordinator, 27 Dec 2026): seventeen questions from the general list, each one FAQ row on an existing Learn page.
Four explain themselves (a definition, a mechanism or arithmetic on assumed figures); the rest answer from official text read on 27 Dec 2026
(SEBI, IFSCA, NISM, Equifax India, BLS, ONS, the Bank of England, Japan's Ministry of Finance, the European Commission) or from figures a
FinLit page already shows (IMF on B72, Eurostat on B54, the Bank of Japan on B55, the Fed on B42), each with its source in the page's list.
Each is checked as a member meets it: the question once, a first sentence within 45 words with its subject, no advice words, its facts."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-7.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)

REWRITES = []
ROWS = [
    ("ETF-02", "B79", "How does an ETF keep its price close to its NAV (creation and redemption)?", "authorised participants"),
    ("BND-11", "B48", "What are inflation-indexed bonds (TIPS), and what is the breakeven inflation rate?", "breakeven inflation rate is the gap"),
    ("MAC-18", "B87", "How does global liquidity affect Indian stocks?", "foreign portfolio"),
    ("BNK-12", "B49", "How are NBFCs funded, and what happens when funding markets tighten?", "fund their lending mainly by borrowing"),
    ("REG-04", "B84", "How do I file a complaint against a broker or company through SCORES?", "within 21 calendar days"),
    ("REG-13", "B58", "What is the FPI framework, and what are the investment limits per investor?", "below 10% of a company's paid-up equity on a fully diluted basis"),
    ("REG-14", "B58", "What can a company do at GIFT City that it cannot do onshore?", "treated as a non-resident"),
    ("ESG-06", "B62", "What are ESG mutual funds in India, and how do they pick stocks?", "at least 80% of its assets"),
    ("ESG-11", "B103", "What is the EU carbon price now, and what drives it?", "the price of CBAM certificates for the third quarter of 2026"),
    ("EDU-26", "B94", "Explain the NISM Series VIII equity derivatives syllabus in simple terms.", "has ten units"),
    ("BNK-20", "B46", "What is my credit score made of, and how can it be checked for free?", "from 300 to 900"),
    ("ECO-15", "B53", "How is real wage growth trending in the US and Europe?", "fell 0.7% in the year to November 2026"),
    ("CTY-EU-04", "B54", "What is happening to UK inflation, gilts and the pound?", "rose 3.6% in the year to November 2026"),
    ("BND-06", "B55", "How do Japanese government bond yields affect global markets?", "2.774% on 24 Dec 2026"),
    ("CUR-05", "B55", "Why has the Japanese yen been so weak, and what could reverse it?", "gap between Japanese and US interest rates"),
    ("MAC-01", "B72", "What is the global growth outlook for 2027?", "The IMF projects world growth of 3.4% in 2027"),
    ("MAC-03", "B72", "Which major economies are growing fastest this year?", "India is projected to grow fastest in 2026, at 7.4%"),
]
FACTS = {
    "ETF-02": ["earning about ₹1 a unit before costs"],
    "BND-11": ["breakeven inflation is 2.4%", "FinLit's world markets screen shows the US 10-year yield but no TIPS yield"],
    "MAC-18": ["about ₹1.17 lakh crore in March 2026", "fell 5.7% to ₹69.57 lakh crore at 31 Mar 2026"],
    "BNK-12": ["₹300 crore of three-month paper"],
    "REG-04": ["within one year of the cause", "Up to 10 files, 20 MB in all", "within 15 calendar days", "within 10 days",
               "(SEBI, FAQs on SCORES, Oct 2024)", "smartodr.in"],
    "REG-13": ["SWAGAT-FI", "₹8,80,835 crore in 2025-26", "15.0% of it was used", "3,602", "40.7%",
               "regulation 20(7), as amended up to 7 Jul 2026", "within five trading days", "12,199 were registered at 31 Mar 2026"],
    "REG-14": ["11 foreign currencies", "its March 2024 description says", "set in the income tax law and changed by Union Budgets",
               "IFSCA Act, 2019"],
    "ESG-06": ["At least 65%", "BRSR", "paras 4.6.1 to 4.6.3", "voted on a resolution for ESG reasons"],
    "ESG-11": ["€82.32 per tonne", "5 Oct 2026", "average price of its carbon allowance auctions", "FinLit holds no daily carbon price", "62% cut by 2030", "4 Jan 2027"],
    "EDU-26": ["clearing, settlement and margins", "accounting and tax", "codes of conduct and investor protection"],
    "BNK-20": ["free once a calendar year, as RBI rules require", "own scoring model", "FinLit holds no bureau's scoring weights"],
    "ECO-15": ["rose 3.4% in Jul–Sep 2026", "4.0% in October (Eurostat, 17 Dec 2026)", "3.7% in November", "rose 3.0% while consumer prices rose 3.7%"],
    "CTY-EU-04": ["(ONS, 16 Dec 2026)", "Bank Rate at 4%", "5 votes to 4", "4.25%", "core inflation was 2.8%", "around 4% by the middle of 2027",
                  "FinLit shows no gilt yield"],
    "BND-06": ["(Ministry of Finance)", "2.724% on 1 Dec", "1.892%", "4.023%", "around 1.5% from 21 Dec 2026"],
    "CUR-05": ["around 1.5% from 21 Dec 2026", "4.00–4.25%", "9 Dec 2026", "August 2024", "the yen per dollar rate is on FinLit's world markets screen"],
    "MAC-01": ["3.1% in 2026", "4.4%", "1.8%", "7.0% for India in its fiscal year 2027/28", "These are the IMF's projections, not FinLit's"],
    "MAC-03": ["China at 4.5%", "the US is at 2.3%", "the euro area 1.1%", "Japan 0.7%", "not final figures"],
}
SOURCES = {
    "B87": ["Annual Report 2025-26, Chapter 6"], "B58": ["Annual Report 2025-26, Chapter 6", "International Financial Services Centres Authority presentation", "Foreign Portfolio Investors Regulations, 2019, as amended up to 7 Jul 2026"],
    "B84": ["Frequently Asked Questions on SCORES"], "B93": ["optional T+0 rolling settlement cycle"], "B62": ["About the EU ETS"], "B94": ["NISM-Series-VIII: Equity Derivatives Certification Examination"],
    "B46": ["Equifax India"], "B53": ["Real Earnings, November 2026", "Labour cost index, third quarter of 2026"],
    "B54": ["Consumer price inflation, UK: November 2026", "Monetary Policy Summary and minutes, December 2026"],
    "B55": ["JGB interest rates, December 2026 (daily)", "FOMC statement"],
}
LINKS = {
    "B84": ["https://www.sebi.gov.in/sebi_data/faqfiles/oct-2024/1730356475310.pdf"],
    "B55": ["https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv", "monetary20261209a.htm"],
    "B62": ["https://www.sebi.gov.in/sebi_data/attachdocs/mar-2026/1774024028162.pdf"],
    "B72": ["world-economic-outlook-october-2026"],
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


def test_reg14_gives_no_tax_rate_or_term_and_reg16_is_out():
    row = _faq_rows(_doc("B58"))["What can a company do at GIFT City that it cannot do onshore?"]
    assert not re.search(r"\d+ of \d+ years|\d+%|tax holiday|withholding|minimum alternate", row, re.I), row
    assert "What is MiFID II, and how does it affect research and costs in Europe?" not in _faq_rows(_doc("B73"))


def test_reg02_names_the_optional_t0_cycle():
    rows = _faq_rows(_doc("B93"))
    row = rows["What is T+1 settlement, and how does it affect when I get my money?"]
    assert "optional T+0 settlement cycle alongside T+1, which stays the standard cycle (circulars of 21 Mar 2024 and 10 Dec 2024)" in row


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
    for rid, _, q, _ in ALL:
        assert f"## {rid}: {q}" in t, rid
    assert t.count("\n## ") == len(ALL)
