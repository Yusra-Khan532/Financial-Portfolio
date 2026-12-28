"""FAQ rows, batch 16 (the coordinator, 28 Dec 2026): seventeen more plain questions asked of FinLit AI that no Learn row asked. A row for
each on the page where it belongs, eleven on concept pages and two through pack corrections (B36, what STT is and what it is on a sale of
shares, and C01, the Nifty 50's sector weights, each as its page's first row); 4 (exports), 5 (GST on gold), 11 (CAGR) and 13 (NAV) are
skipped with their reasons in the texts file. Each first sentence answers within 45 words; each row's heading leads Learn search for its
own question, and for three other ways a member asks it the row is among the first three results. The rows' wording, the three other ways
and the facts each row carries are in faq_rows_batch16.json, written by the same script as the rows."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-16.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch16.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGC-03", "B42", "What is the CRR now?"),
    ("BGC-06", "B94", "What is a lot size in futures and options?"),
    ("BGC-07", "B49", "What is an NPA?"),
    ("BGC-08", "B49", "What is the difference between a cooperative bank and a commercial bank?"),
    ("BGC-09", "B91", "How many mutual fund folios are there in India?"),
    ("BGC-12", "B93", "What is book building in an IPO?"),
    ("BGC-14", "B98", "What is a primary market, and what is a secondary market?"),
    ("BGC-15", "B80", "Why does the price of crude oil fall?"),
    ("BGC-17", "B58", "What is a sovereign gold bond?"),
    ("BGC-01", "B72", "How fast is India's economy growing?"),
    ("BGC-16", "B82", "What is long-term capital gains tax on shares?"),
]
SOURCES = {"BGC-03": ["Id=24106", "section II.1", 'href="/macro"'], "BGC-07": ["id=12934", "paragraph 7(3)"],
           "BGC-08": ["guide-to-deposit-insurance", "paragraph 2.2"], "BGC-09": ["amnov2026repo.pdf", 'href="/sip-pulse"'],
           "BGC-12": ["regulations 2(1)(g) (book building) and 32"], "BGC-17": ["PRID=1834549"],
           "BGC-01": ['href="/learn/economy/gdp-and-gva"'], "BGC-16": ['href="/learn/economy/income-tax-and-capital-gains"']}


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _rows_of(d):
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    return body, {_text(q): _text(a) for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _concept(doc_id):
    return json.loads(pack.concept_files()[doc_id].read_text(encoding="utf-8"))


def _pack(key):
    with lzma.open(DATA / "docs.jsonl.xz", "rt", encoding="utf-8") as f:
        for line in f:
            k, _, body = line.partition("\t")
            if k == key:
                return json.loads(body)
    raise AssertionError(f"{key} not in the pack")


def _first(row):
    return re.split(r"(?<=[.?!])\s+(?=[A-Z₹])", row, maxsplit=1)[0]


def _check(r, row):
    first = _first(row)
    assert first == r["first"] and len(first.split()) <= 45, (r["id"], len(first.split()))
    for n in r["facts"]:
        assert n in row, (r["id"], n)
    assert "What to watch:" in row, r["id"]
    assert not ADVICE.search(row) and not POINTER.search(row) and not CALL_WORDS.search(row), r["id"]
    assert not ANSWER_GUARD.search(row), r["id"]
    assert len(r["alt"]) == 3 and len(set(r["alt"])) == 3, r["id"]


def test_the_concept_rows_are_the_spec_rows():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS
    assert len(ROWS) + len(SPEC["pack"]) == 13 and [x[0] for x in SPEC["skipped"]] == ["4", "5", "11", "13"]


def test_each_concept_row_answers_in_its_first_sentence():
    for r in SPEC["rows"]:
        d = _concept(r["home"])
        _, rows = _rows_of(d)
        _check(r, rows[r["q"]])
        short = next(x for x in d["ai_answers"] if x["q"] == r["q"])["a"]
        assert short == r["first"] and "&" not in re.sub(r"&(?!amp;|#)", "", short) and not re.search(r"&\w+;", short), r["id"]
        assert r["q"] in d["questions"], r["id"]


def test_the_sources_are_listed_on_each_page():
    for rid, needles in SOURCES.items():
        home = next(r["home"] for r in SPEC["rows"] if r["id"] == rid)
        src = next(s for s in _concept(home)["sections"] if s["key"] == "src")["body_html"]
        for n in needles:
            assert n in src, (rid, n)


def test_the_pack_row_is_in_place_and_answers_in_its_first_sentence():
    for r in SPEC["pack"]:
        body, rows = _rows_of(_pack(r["doc"]))
        _check(r, rows[r["q"]])
        assert body.count(" open>") == 1, r["id"]
    stt, _ = _rows_of(_pack("B36|quick"))
    assert stt.startswith('<details class="kd-dd" open><summary>What is STT, and how much is it when I sell shares?</summary>')
    assert '<details class="kd-dd"><summary>Is income up to ₹12 lakh tax-free?</summary>' in stt
    nifty, _ = _rows_of(_pack("C01|quick"))
    assert nifty.startswith('<details class="kd-dd" open><summary>Which sectors have the highest weight in the Nifty 50?</summary>')
    assert '<details class="kd-dd"><summary>What is the Nifty 50 at now?</summary>' in nifty


def test_the_skipped_questions_are_answered_where_the_texts_file_says():
    _, exports = _rows_of(_concept("B104"))
    assert "India's largest goods exports in 2025-26" in exports["Which are India's top 10 export products and destinations?"]
    _, money = _rows_of(_concept("B90"))
    assert "CAGR = (end value ÷ start value)^(1 ÷ years) − 1" in money["What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?"]
    _, funds = _rows_of(_concept("B91"))
    assert "net assets divided by the units outstanding" in funds["What is NAV, and does a low NAV make a fund cheap?"]
    assert not any("GST" in a and "gold" in a for a in money.values())


def test_what_finlit_does_not_hold_is_named_exactly():
    _, rows = _rows_of(_pack("B36|quick"))
    assert "FinLit's Learn pages give its rates for futures and options, not the rate on a sale of shares" in rows["What is STT, and how much is it when I sell shares?"]
    _, gold = _rows_of(_concept("B58"))
    assert "whether new tranches are being issued, are held nowhere on FinLit" in gold["What is a sovereign gold bond?"]
    assert not any("holds no official terms" in a for a in gold.values())
    _, crr = _rows_of(_concept("B42"))
    assert "India macro insights page shows today's rate" in crr["What is the CRR now?"]


def test_the_texts_file_lists_every_row_and_each_skip():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"] + SPEC["pack"]:
        assert f"## {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for n, q, why in SPEC["skipped"]:
        assert f'- {n} "{q}": {why}' in t


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"] + SPEC["pack"]:
            home = r.get("home") or r["doc"].split("|")[0]
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == home and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
