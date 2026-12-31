"""FAQ rows, batch 11 (the coordinator, 27 Dec 2026). Half A: XIM-07 opened on the top products and destinations with the total after,
FinLit's own practice questions (EDU-25, EDU-27) with answers and working and no claim to be an exam body's, and explanations whose
sources FinLit holds. Each first sentence answers within 45 words; a law, date or figure carries a dated official source; a mechanism or
worked arithmetic needs none. Three questions already had their answers word for word or nearly, named for routing (HELD)."""
import html
import json
import re
from pathlib import Path

import pytest

from finlit.learn import pack

TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-11.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)

REWRITES = []
ROWS = [
    ("XIM-07", "B104", "Which are India's top 10 export products and destinations?", "India's largest goods exports in 2025-26"),
    ("XIM-11", "B66", "Why do India's reported exports to the UAE differ from the UAE's reported imports from India?", "Two countries' records of the same trade rarely match"),
    ("EDU-25", "B92", "Give me five CFA Level 1 questions on fixed income with answers.", "FinLit's own five fixed-income practice questions"),
    ("EDU-27", "B78", "Quiz me on accounting ratios, harder each time.", "FinLit's own accounting-ratio quiz comes in three levels"),
    ("CBK-18", "B55", "Why did the Bank of Japan's rate move shake global markets?", "A Bank of Japan rate rise can shake markets far beyond Japan"),
    ("MAC-16", "B42", "Are global financial conditions tight or loose right now?", "Financial conditions measure how easy it is to borrow"),
    ("MAC-20", "B72", "What are the biggest risks to the global economy right now?", "The IMF's October 2026 outlook said risks lean to the downside"),
    ("MAC-23", "B92", "Is global government debt becoming a problem for bond markets?", "high and rising government debt is pushing up long-term bond yields"),
    ("MAC-25", "B74", "How big is AI-related capital spending, and what does it do to growth?", "about $5.5 trillion in all by 2030"),
    ("MAC-28", "B56", "Which countries gain from supply chains moving out of China?", "Countries gain from supply chains leaving China through"),
    ("CTY-EM-02", "B72", "How are Vietnam, Indonesia and Mexico benefiting from supply-chain shifts?", "FinLit holds the IMF's 2026 growth projections for the three"),
    ("CTY-IN-02", "B72", "What are India's biggest economic strengths and weaknesses right now?", "CPI inflation of 6.17% in November 2026"),
    ("CTY-IN-03", "B68", "Why are Indian stocks valued at a premium to other emerging markets?", "Indian shares trade at a higher P/E than many emerging markets"),
    ("NEW-09", "B67", "How have markets historically reacted to wars and geopolitical shocks?", "Markets often fall when a war or shock breaks out"),
    ("MFD-09", "B91", "Is an index fund better than an active large-cap fund over 10 years?", "FinLit holds no study of index funds against active large-cap funds"),
    ("FIS-16", "B85", "Which sectors gain most from higher infrastructure spending?", "Higher infrastructure spending reaches construction and engineering firms first"),
    ("PEQ-09", "B71", "Why has PE fundraising slowed, and which strategies are still raising?", "Private equity fundraising slows when funds return less cash"),
    ("XIM-12", "B57", "How dependent is India on China for electronics components and APIs?", "India bought 29.5% of its integrated-circuit imports from China"),
    ("XIM-15", "B66", "How would a 25% tariff affect Indian exporters of auto parts?", "A 25% tariff raises what buyers pay for Indian auto parts"),
    ("XIM-24", "B80", "How have Red Sea disruptions changed shipping times and costs?", "When ships avoid the Red Sea they sail round Africa's Cape of Good Hope"),
    ("CMD-15", "B85", "What is the outlook for lithium and other battery metals?", "Battery-metal prices turn on how fast electric-car and grid-storage demand grows"),
    ("CTY-EM-04", "B58", "How do Gulf economies' sovereign wealth funds invest in India and abroad?", "Gulf sovereign wealth funds invest in India as direct investors"),
    ("TRD-22", "B93", "What is the short-selling and pledge-margin framework in India?", "SEBI permits short selling by all classes of investor"),
    ("TRD-23", "B94", "How do US options and futures trading hours and settlement differ from India's?", "9:15 am to 3:45 pm IST"),   # the rule changed: SEBI circular of 15 Oct 2026, from 7 Dec 2026
    ("CMD-20", "B85", "Why did India restrict sugar and rice exports?", "Sugar exports have been prohibited since 13 May 2026"),
]
FACTS = {
    # one home per question (the coordinator, 28 Dec 2026): XIM-07 is B104's own question; B66's row came out, B104's row opens the same way
    "XIM-07": ["US$55.87 billion", "US$53.98 billion", "US$87.31 billion", "63.2% of exports", "together 51.5%", "US$441.45 billion, 0.9% more than a year earlier"],
    "XIM-11": ["$37.36 billion", "FinLit holds no UAE import figures"],
    "EDU-25": ["not taken from the CFA Institute or any exam", "about ₹95.03", "about 8.42%", "about ₹71.30", "about 1.91 years",
               "about 1.74", "about 2.25%"],
    "EDU-27": ["1.5 (600 ÷ 400)", "1.0 ((600 − 200) ÷ 400)", "ROE 20%", "interest cover 6 times", "about 63.2 days"],
    "CBK-18": ["around 1.5% from 21 Dec 2026", "answer on the yen carry trade"],
    "MAC-16": ["FinLit holds no index of them", "13 Oct 2026", "18 Nov 2026"],
    "MAC-20": ["FinLit makes no ranking of its own", "13 Oct 2026", "18 Nov 2026"],
    "MAC-23": ["highest in over two decades", "84.3% of GDP in 2025", "18 Nov 2026"],
    "MAC-25": ["estimates vary widely", "more than 3% of US GDP a year between 2025 and 2032", "18 Nov 2026"],
    "MAC-28": ["52% of that lost trade, 39 points of it", "Box 1.1, 13 Oct 2026", "FinLit names no winners"],
    "CTY-EM-02": ["8.0% in 2025, 8.4% in 2026 and 7.5% in 2027", "0.5%, 1.5% and 1.8%", "AI value chains",
                  "but no measure of trade or investment moving to them"],
    "CTY-IN-02": ["7.9% in Jul–Sep 2026", "7.4%", "$53.9 billion", "$700.87 billion in the week ended 18 Dec", "6.09% in October", "2.0% of GDP",
                  "84.3% of GDP in 2025", "food and beverages group at 8.64% in November", "read 28 Dec 2026",
                  "What to watch: December inflation"],
    "CTY-IN-03": ["FinLit holds no emerging-market P/E", "20.82 times earnings on 22 Dec 2026", "₹31,965 crore in November 2026", "39.2%"],
    "NEW-09": ["15.6% from its high of 2 Jan to 8 Oct", "28 Feb 2026", "FinLit holds no study of past wars"],
    "MFD-09": ["at least 80%", "1st to 100th", "26 Feb 2026", "para 3.9.1", "about ₹3.05 lakh", "₹2.84 lakh", "about 7.4% more",
               "two funds of one category can be set side by side over ten years", "over at most five years"],
    "FIS-16": ["57.7% of its capital spending target for 2026-27 by October 2026", "FinLit names these channels, not gainers"],
    "PEQ-09": ["$68.1 billion in 2025", "($19.6 billion)", "($18.6 billion)", "($13.3 billion)", "($8.2 billion)", "filed 27 Feb 2026",
               "FinLit holds no industry fundraising total"],
    "XIM-12": ["$8.94 billion of $30.32 billion", "17.6%", "($3.41 billion)", "($3.33 billion)", "23.0%", "read 27 Dec 2026",
               "FinLit holds no import figures for active pharmaceutical ingredients"],
    "XIM-15": ["$100 costs a US buyer $125", "$112.50", "$24.0 billion in FY26, up 5%", "FinLit holds no split of those exports by country"],
    "XIM-24": ["FinLit holds no freight-rate or transit-time series", "Substantial", "24 Aug 2026"],
    "CMD-15": ["FinLit holds no lithium, nickel or cobalt price or projection", "lithium iron phosphate"],
    "CTY-EM-04": ["SWAGAT-FI", "under 10% of a company's equity", "$3.86 billion of equity in Apr–Sep 2026", "FinLit holds no figure for their holdings"],
    "TRD-22": ["30 Dec 2024", "20 Dec 2007", "may not square off intraday", "by the end of trading that day", "publish them weekly",
               "FinLit holds no SEBI text on pledge margins", "in the shares eligible for it, those traded in the futures and options segment"],
    "TRD-23": ["index contracts settled in cash", "by delivery of the shares", "FinLit holds no official text on US trading hours",
               "last Tuesday of the month from 1 Sep 2025", "26 May 2025"],
    "CMD-20": ["13 May 2026", "30 Sep 2026", "9 Nov 2026", "FinLit holds no text of the rice rules",
               "with no extension confirmed on FinLit", "8 lakh tonnes went out in 2025-26"],
}
SOURCES = {
    "B66": ["tradestat, Export, Commodity-wise (two-digit HS chapters), 2025-26", "tradestat, Export, Country-wise, 2025-26"],
    "B91": ["Categorization and Rationalization of Mutual Fund Schemes, 26 Feb 2026", "Master Circular for Mutual Funds"],
}
LINKS = {
    "B66": ["tradestat.commerce.gov.in/eidb/country_wise_export", "tradestat.commerce.gov.in/eidb/commodity_wise_export"],
    "B42": ["ecb.fsr202611", "world-economic-outlook-october-2026"],
    "B72": ["ecb.fsr202611", "world-economic-outlook-october-2026"],
    "B92": ["ecb.fsr202611", "world-economic-outlook-october-2026"],
    "B56": ["world-economic-outlook-october-2026"],
    "B71": ["d48618d10k.htm"],
    "B91": ["feb-2026/1772079826878.pdf", "mar-2026/1774024028162.pdf"],
    "B57": ["eidb/commodity_wise_all_countries_import"],
    "B93": ["dec-2024/RE_Chapter%201%20-%20Trading%20-%20NEW_p.pdf"],
    "B85": ["www.dgft.gov.in/CP/?opt=notification"],
}
# Answered already, named for WRITER's routing (no second row, which would only compete with the first in the Learn search).
# MKT-27 left batch 11 (the coordinator, 27 Dec 2026): the Glossary's two meanings answer it.
HELD = {"CTY-JP-03": ("B55", "What happens to global markets if the yen carry trade unwinds?"),
        "CTY-TW-04": ("B57", "How would a conflict over Taiwan affect chip supply and markets?")}
# Answered on pack pages (B01-B41), whose text the pack step owns: named for routing.
HELD_PACK = {"FIS-14": ("B37", ["Who decides GST rates?", "57th Council meeting on 8 Oct 2026"]),
             "XIM-20": ("B33", ["Which trade agreements are in force?", "India's 17th trade pact in force"])}
# Left out, with the reason (the coordinator's rule: no bare "not held" row).
LEFT_OUT = {"XIM-17": "China's export-control texts: mofcom.gov.cn closed to FinLit's fetches; nothing held",
            "CUR-06": "the PBOC's fixing notice: pbc.gov.cn disallows it in robots.txt; nothing held",
            "VCS-14": "the Registrar filing rules: mca.gov.in and indiacode closed; nothing held",
            "VCS-17": "no held data on time from first funding to listing or sale"}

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
            assert "What to watch:" in row or rid.startswith("EDU-"), rid       # a practice set ends on its last answer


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


def test_no_pointer_words_and_no_valuation_labels():
    for rid, doc_id, q, _ in ALL:
        row = _faq_rows(_doc(doc_id))[q]
        assert not POINTER.search(row), (rid, POINTER.search(row).group(0))
        assert not re.search(r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", q + " " + row, re.I), rid


@pytest.mark.parametrize("rid", sorted(HELD))
def test_the_questions_already_answered_keep_their_one_row(rid):
    doc_id, q = HELD[rid]
    assert list(_faq_rows(_doc(doc_id))).count(q) == 1, rid


def test_xim07_opens_on_products_and_destinations_and_gives_the_total_after():
    row = _faq_rows(_doc("B104"))[ROWS[0][2]]
    first = row.split(". ")[0]
    assert "mineral fuels" in first and "the United States" in first and "$441.45" not in first
    assert row.index("US$441.45 billion") > row.index("Hong Kong") and " bn" not in row   # batch 13: "billion"
    assert ROWS[0][2] not in _faq_rows(_doc("B66"))


def test_the_practice_questions_are_finlits_own_and_their_arithmetic_holds():
    for rid, doc_id, q, _ in ROWS:
        if rid.startswith("EDU-"):
            row = _faq_rows(_doc(doc_id))[q]
            assert "FinLit's own" in row and "Answer:" in row, rid
    assert round(8 / 1.1 + 8 / 1.1 ** 2 + 108 / 1.1 ** 3, 2) == 95.03 and round(100 / 1.07 ** 5, 2) == 71.30
    c1, c2 = 10 / 1.1, 110 / 1.21
    assert round((c1 + 2 * c2) / (c1 + c2), 2) == 1.91 and round((c1 + 2 * c2) / (c1 + c2) / 1.1, 2) == 1.74
    assert round(120 / 1500 * 1500 / 1000 * 1000 / 600, 2) == 0.20 and round(200 / 1095 * 365 + 36.5 - 120 / 1095 * 365, 1) == 63.2
    assert round(1.118 ** 10, 2) == 3.05 and round(1.11 ** 10, 2) == 2.84


@pytest.mark.parametrize("rid", sorted(HELD_PACK))
def test_the_pack_pages_already_answer_these(rid):
    import lzma
    doc_id, needles = HELD_PACK[rid]
    with lzma.open(pack.DATA / "docs.jsonl.xz", "rt", encoding="utf-8") as f:
        line = next(x for x in f if x.startswith(f"{doc_id}|quick\t"))
    d = json.loads(line.split("\t", 1)[1])
    text = _text(" ".join((s.get("lead") or "") + " " + (s.get("body_html") or "") for s in d["sections"]))
    for n in needles:
        assert n in text, (rid, n)


def test_left_out_ids_have_no_row_and_a_reason():
    ids = {r[0] for r in ALL}
    assert not ids & set(LEFT_OUT) and all(LEFT_OUT.values())


# The coordinator's review of 27 Dec 2026: wording that must not come back.
GONE = {"CTY-IN-02": ["What to watch: November inflation", "8.94%", "$698.59 billion"],
        "TRD-22": ["may take short positions in shares in the futures and options segment"],
        "CMD-20": ["sugar exports are allowed only within government quotas"],
        "MFD-09": ["FinLit has no ten-year record"]}


def test_the_reviewed_wording_is_gone():
    by_id = {r[0]: r for r in ALL}
    for rid, olds in GONE.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for o in olds:
            assert o not in row, (rid, o)
