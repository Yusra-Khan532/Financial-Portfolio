"""FAQ rows and wording, batch 13 (the coordinator, 28 Dec 2026). Rows for figures FinLit's pages hold that search could not lead with:
FIS-07 (the IMF's general government debt, B72), TRD-18 (SEBI's contract-size rule, B94) and MKT-19 (AMFI's SIP month, a correction to the
pack's B25 row "Did SIPs fall?"); VCS-06 (B70) gets a row whose first sentence names what isn't held, then the meaning; XIM-07 (B104) says
"billion". Part B, the open rows that need no closed site: FIS-13 (B81, DIPAM's receipts page), XIM-05 (B56, China Customs' tables), and
corrections to the pack's B07 (ECO-01, CTY-IN-04: MoSPI's figures the page holds) and realty page (ALT-05: the RBI index it holds). Each first
sentence is within 45 words, and each row's heading leads Learn search for its own question. B25's row says "systematic investment plans"
for "SIPs": with "SIPs" in its question as well as in the page's title, it took first place from B91's own answer for the beginners' "What
is a SIP?"; the member's words still find it first."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-13.md"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)

ROWS = [
    ("FIS-07", "B72", "What is India's general government debt to GDP?", "India's general government debt, the Centre and the states together"),
    ("TRD-18", "B94", "What are the current F&O lot sizes and margin requirements?", "SEBI sets index lot sizes by value"),
    ("VCS-06", "B70", "What are typical seed and Series A round sizes and valuations in India now?",
     "FinLit holds no figures for the sizes or valuations of seed or Series A rounds"),
    ("FIS-13", "B81", "How much does India expect to raise from disinvestment this year?", "DIPAM's receipts page showed ₹60,261.85 crore"),
    ("XIM-05", "B56", "How big is China's trade surplus, and with which countries?", "China's goods trade surplus was $1,159.51 billion"),
]
FACTS = {
    "FIS-07": ["84.3% of GDP in 2025", "the IMF's World Economic Outlook of October 2026", "the IMF projects 83.1% for 2026",
               "not the Centre's debt alone", "50±1% of GDP by 2030-31", "76.5% of GDP in 2019", "Indonesia's 40.9%", "7.4% of GDP in 2025"],
    "TRD-18": ["since 20 Nov 2024", "at least ₹15 lakh", "within ₹15–20 lakh", "a stock's own NSE lot size is on its FinLit company page", "index lots and margins are held nowhere on FinLit",
               "circular of 1 Oct 2024", "from ₹5–10 lakh, last set in 2015", "read 27 Dec 2026", "(1 Sep 2025)",
               "none that changes the contract size", "₹15.6 lakh", "₹20.15 lakh", "extra 2% margin", "from 1 Feb 2025"],
    "VCS-06": ["so it can't say what is typical", "₹5.0 crore for 19.0%", "₹26.3 crore", "₹21.3 crore", "SAFE", "liquidation preference"],
    "FIS-13": ["when read on 28 Dec 2026", "held nowhere on FinLit", "₹37,963 crore", "₹6,366.93 crore", "₹1,04,591.78 crore",
               "₹16,885.56 crore in 2025-26", "₹10,163.02 crore in 2024-25", "₹1,00,037 crore in 2017-18", "1 Feb 2027"],
    "XIM-05": ["$117.54 billion in November", "published on 9 Dec 2026", "21 Dec 2026", "$389.87 billion with Hong Kong",
               "$345.53 billion with the EU", "$299.42 billion with the United States", "$130.68 billion with India",
               "Taiwan ($162.50 billion)", "South Korea ($114.61 billion)", "up 23.4% and imports 30.2%",
               "when exports are much larger, it can grow even while imports rise faster"],
}
LINKS = {"B72": ["datamapper/GGXWDG_NGDP@WEO"], "B94": ["framework-for-intraday-position-limits-monitoring-for-equity-index-derivatives_96376"],
         "B81": ["dipam.gov.in/totalReceiptsDtls"],
         "B56": ["498f08eb-8264-4b09-b32f-2a9e356cf59f", "b2b0f20a-78ac-48a6-b7d4-0400054e379d"]}
XIM07 = ("B104", "Which are India's top 10 export products and destinations?")
MKT19_ASKED = "How much money came into equity mutual funds through SIPs last month?"
MKT19_Q = "How much money came into equity mutual funds through systematic investment plans last month?"
MKT19_FIRST = ("Money paid into mutual funds through systematic investment plans was ₹31,965 crore in November 2026, the newest month AMFI has published, 8.6% more than a "
               "year earlier (AMFI, 10 Dec 2026); AMFI's December figures are due around 10 Jan 2027.")


def _doc(doc_id):
    return json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _faq_rows(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return {_text(q): _text(a) for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _src(doc_id):
    return next(s for s in _doc(doc_id)["sections"] if s["key"] == "src")["body_html"]


def _pack(key):
    with lzma.open(DATA / "docs.jsonl.xz", "rt", encoding="utf-8") as f:
        for line in f:
            k, _, body = line.partition("\t")
            if k == key:
                return json.loads(body)
    raise AssertionError(f"{key} not in the pack")


def _b25():
    return _pack("B25|quick")


def test_each_row_is_one_faq_on_an_existing_page():
    for rid, doc_id, q, _ in ROWS:
        d = _doc(doc_id)
        assert list(_faq_rows(d)).count(q) == 1, rid
        assert d["questions"].count(q) == 1, rid
        assert [x["q"] for x in d["ai_answers"]].count(q) == 1, rid


def test_the_short_answer_is_the_first_sentence_with_its_subject():
    for rid, doc_id, q, subject in ROWS:
        d = _doc(doc_id)
        a = next(x for x in d["ai_answers"] if x["q"] == q)
        row = _faq_rows(d)[q]
        assert row.startswith(a["a"]) and a["a"].endswith("."), rid
        assert len(a["a"].split()) <= 45, (rid, len(a["a"].split()))
        assert a["a"].startswith(subject), rid
        assert "&" not in a["a"].replace("F&O", ""), rid
        assert a["src"].endswith("› Questions people ask · FinLit"), rid
        assert "What to watch:" in row, rid


def test_vcs06_names_what_is_not_held_before_the_meaning():
    _, doc_id, q, _ = ROWS[2]
    first = next(x["a"] for x in _doc(doc_id)["ai_answers"] if x["q"] == q)
    assert first.index("FinLit holds no figures") < first.index("a seed round is")


def test_no_advice_words_no_pointers_no_valuation_labels():
    for rid, doc_id, q, _ in ROWS:
        row = _faq_rows(_doc(doc_id))[q]
        assert not ADVICE.search(row), (rid, ADVICE.search(row).group(0))
        assert not ANSWER_GUARD.search(q + " " + row), rid
        assert not POINTER.search(row), (rid, POINTER.search(row).group(0))
        assert not re.search(r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", q + " " + row, re.I), rid


def test_the_rows_carry_their_facts_and_sources():
    by_id = {r[0]: r for r in ROWS}
    for rid, needles in FACTS.items():
        _, doc_id, q, _ = by_id[rid]
        row = _faq_rows(_doc(doc_id))[q]
        for n in needles:
            assert n in row, (rid, n)
    for doc_id, links in LINKS.items():
        for u in links:
            assert u in _src(doc_id), (doc_id, u)


def test_the_worked_arithmetic_holds():
    assert round(24_000 * 65 / 100_000, 2) == 15.6 and round(31_000 * 65 / 100_000, 2) == 20.15     # TRD-18, ₹ lakh
    assert round(5.0 / 26.3 * 100, 1) == 19.0 and round(26.3 - 5.0, 1) == 21.3                         # VCS-06, B70's example


def test_xim07_says_billion_in_the_row_and_its_short_answer():
    doc_id, q = XIM07
    d = _doc(doc_id)
    row = _faq_rows(d)[q]
    a = next(x["a"] for x in d["ai_answers"] if x["q"] == q)
    assert " bn" not in row and " bn" not in a and "US$55.87 billion" in a and len(a.split()) <= 45
    assert "US$441.45 billion" in row


def test_mkt19_is_b25s_first_row_in_the_members_words_with_the_next_release():
    d = _b25()
    faq = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    assert faq.startswith(f'<details class="kd-dd" open><summary>{MKT19_Q}</summary><div><p>{MKT19_FIRST} ')
    # the question asks about equity funds; the SIP figure covers all schemes, and the row says so straight after line one
    assert f"{MKT19_FIRST} The figure covers SIPs into all mutual fund schemes; a figure for equity funds alone is held nowhere on FinLit." in faq
    assert "Did SIPs fall?" not in faq and faq.count("<details") == 3 and faq.count(" open>") == 1
    assert "How much came into equity funds in November 2026?" in faq and "How large is the fund industry?" in faq
    assert len(MKT19_FIRST.split()) <= 45 and "Next release <b>Around 10 Jan 2027</b>" in d["meta"]
    assert any(x["a"] == MKT19_FIRST for x in d["ai_answers"])
    errata = json.loads((DATA / "pack_errata.json").read_text(encoding="utf-8"))
    assert sum(1 for e in errata if e["doc"] == "B25|quick" and "MKT-19" in e["why"]) == 2


def test_the_texts_file_lists_every_row():
    t = TEXTS.read_text(encoding="utf-8")
    for rid, _, q, _ in ROWS:
        assert f"## {rid}: {q}" in t, rid
    assert f"## MKT-19: {MKT19_Q}" in t and f"## XIM-07: {XIM07[1]}" in t
    for rid, q in PACK_ROWS:
        assert f"## {rid}: {q[1]}" in t, rid


PACK_ROWS = [("ECO-01", ("B07", "What was India's GDP growth last quarter, and what drove it?")),
             ("CTY-IN-04", ("B07", "How is private investment (capex) trending in India?")),
             ("ALT-05", ("A-I-realty--realty", "Are house prices in Mumbai and Bengaluru rising faster than inflation?"))]
PACK_FACTS = {"ECO-01": ["7.9% in Jul–Sep 2026", "7.8% in Apr–Jun", "30 Nov 2026", "manufacturing grew 9.3%", "construction 9.8%",
                         "Gross value added, output by sector, grew 7.8%", "rose 10.4% at constant prices", "7 Jan 2027"],
              "CTY-IN-04": ["not private investment alone", "10.4% at constant prices in Jul–Sep 2026", "held nowhere on FinLit"],
              "ALT-05": ["covers ten large cities, not figures for Mumbai or Bengaluru alone", "rose 5.5% in Jul–Sep 2026",
                         "against 2.2% a year before", "no consumer price inflation figure for Jul–Sep 2026 as a whole",
                         "on FinLit's CPI inflation page", "Which ten cities it covers, and figures for single cities, are held nowhere on FinLit"]}


def test_the_pack_rows_lead_their_pages_faq_in_the_members_words():
    for rid, (doc_id, q) in PACK_ROWS:
        d = _pack(f"{doc_id}|quick")
        faq = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
        rows = {_text(x): _text(y) for x, y in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", faq, re.S)}
        row = rows[q]
        first = re.split(r"(?<=[.?!])\s+(?=[A-Z₹])", row, maxsplit=1)[0]
        assert len(first.split()) <= 45 and "What to watch:" in row, rid
        for n in PACK_FACTS[rid]:
            assert n in row, (rid, n)
        assert not ADVICE.search(row) and not POINTER.search(row), rid
        assert faq.count(" open>") == 1, rid
    b07 = next(s for s in _pack("B07|quick")["sections"] if s["key"] == "faq")["body_html"]
    assert b07.startswith(f'<details class="kd-dd" open><summary>{PACK_ROWS[0][1][1]}</summary>') and "How fast did India grow" not in b07
    realty = next(s for s in _pack("A-I-realty--realty|quick")["sections"] if s["key"] == "faq")["body_html"]
    assert "Are house prices still rising?" not in realty


@pg
async def test_each_question_leads_learn_search_with_its_own_row(store):  # noqa: F811
    await _seed(store)
    asked = [(doc_id, q, q) for _, doc_id, q, _ in ROWS] + [("B25", MKT19_ASKED, MKT19_Q), XIM07 + (XIM07[1],)]
    asked += [(doc_id, q, q) for _, (doc_id, q) in PACK_ROWS]
    async with store.pool.acquire() as conn:
        for doc_id, q, heading in asked:
            top = await search.search(conn, q, "free", limit=6)
            assert top[0]["doc_id"] == doc_id and html.unescape(top[0]["heading"]) == heading, (q, [p["piece"] for p in top])


B82_Q = "Old or new tax regime: which is better for my salary and deductions?"
B82_FIRST = ("It depends on your deductions: for a ₹15 lakh salary the two regimes give the same tax when old-regime deductions total about "
             "₹5.44 lakh; at ₹20 lakh, about ₹7.08 lakh; from ₹25 lakh up, about ₹8 lakh.")


def test_b82_regime_row_leads_with_its_break_even_figures():
    """The coordinator, 28 Dec 2026: the first sentence was 48 words; the figures now lead (37), with the same facts, and how the tax is
    worked both ways follows."""
    d = json.loads((DATA / "concepts" / "B82.json").read_text(encoding="utf-8"))
    faq = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    rows = {_text(x): _text(y) for x, y in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", faq, re.S)}
    row = rows[B82_Q]
    assert row.startswith(B82_FIRST + " To work the tax out both ways: new-regime taxable income = salary − ₹75,000") and len(B82_FIRST.split()) <= 45
    for n in ("nil tax up to ₹12 lakh", "salary − ₹50,000 − deductions", "section 123 of the Income-tax Act, 2025, earlier 80C",
              "With fewer deductions the new regime's tax is lower", "This is arithmetic, not tax advice."):
        assert n in row, n
    assert row.count("₹5.44 lakh") == 1 and "## PFT-17: " + B82_Q in TEXTS.read_text(encoding="utf-8")
