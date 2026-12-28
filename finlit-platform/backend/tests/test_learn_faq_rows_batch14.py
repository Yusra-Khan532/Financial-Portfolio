"""FAQ rows, batch 14 (the coordinator, 28 Dec 2026): plain beginner questions asked of FinLit AI that no Learn row asked. A row for each on
the page where it belongs, sixteen on concept pages and four through pack corrections (B36 STT, B07 how GDP is measured, the pharmaceuticals
page's US generics, the cement page's price drivers); 14, 21 and 22 are skipped with their reasons in the texts file. Each first sentence
answers within 45 words; each row's heading leads Learn search for its own question, and for three other ways a member asks it the row is
among the first three results. The rows' wording, the three other ways and the facts each row carries are in faq_rows_batch14.json, written
by the same script as the rows."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-14.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch14.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGN-01", "B93", "What is the IPO process in India, from filing to listing?"),
    ("BGN-02", "B93", "How is an IPO's price band decided?"),
    ("BGN-03", "B94", "What are call and put options, explained simply?"),
    ("BGN-04", "B94", "What happens at F&O expiry?"),
    ("BGN-05", "B100", "How do I read a balance sheet?"),
    ("BGN-06", "B100", "How do I check if a company is in debt trouble?"),
    ("BGN-07", "B91", "What happens to my mutual fund if the fund house shuts down?"),
    ("BGN-08", "B91", "What is the lock-in for ELSS funds?"),
    ("BGN-10", "B84", "What does SEBI say about finfluencers?"),
    ("BGN-11", "B92", "What does an inverted yield curve mean?"),
    ("BGN-13", "B93", "What is a stock buyback, and why do companies do it?"),
    ("BGN-17", "B87", "Why does the rupee fall when crude oil prices rise?"),
    ("BGN-18", "B49", "Why do banks need capital?"),
    ("BGN-19", "B49", "How do rising bond yields hurt bank profits?"),
    ("BGN-20", "B100", "What is free cash flow, with a worked example?"),
    ("BGN-23", "B91", "How do I choose a mutual fund, and what should I compare?"),
]
SOURCES = {"BGN-01": ["_100581.html"], "BGN-07": ["1783933012694.pdf", "1727242783639.pdf"], "BGN-08": ["FAQsOnMfs-3-1.pdf"],
           "BGN-10": ["1792753250139.pdf"], "BGN-13": ["1784895062551.pdf"]}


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
    assert len(ROWS) + len(SPEC["pack"]) == 20 and [x[0] for x in SPEC["skipped"]] == ["14", "21", "22"]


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
    assert "regulations 25, 26(1), 29 and 46" in next(s for s in _concept("B93")["sections"] if s["key"] == "src")["body_html"]


def test_the_pack_rows_are_in_place_and_answer_in_their_first_sentence():
    for r in SPEC["pack"]:
        body, rows = _rows_of(_pack(r["doc"]))
        _check(r, rows[r["q"]])
        assert body.count(" open>") == 1, r["id"]
    cement, _ = _rows_of(_pack("A-I-construction-materials--cement-cement-products|quick"))
    assert cement.startswith('<details class="kd-dd" open><summary>What drives cement prices in India?</summary>')
    b07, _ = _rows_of(_pack("B07|quick"))
    assert b07.index("How is GDP measured in India?") < b07.index("What is the difference between GDP and GVA?")


def test_the_stt_row_gives_the_rates_start_date():
    _, rows = _rows_of(_pack("B36|quick"))
    row = rows["What is the STT on futures and options?"]
    assert row.startswith("Securities transaction tax (STT) on futures and options is 0.05% on futures, 0.15% on the option premium and 0.15% "
                          "on exercised options, from 1 Apr 2026")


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
