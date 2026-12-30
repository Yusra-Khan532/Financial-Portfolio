"""FAQ rows, batch 18 (the coordinator, 29 Dec 2026): ten beginner questions, written only where no Learn row holds the answer. Question 8
(CAGR and absolute return) is held in the Glossary and listed under "Held" in the texts file; question 10 (India's GDP per person) is left
out, since no open official figure for the level is held. The other eight get a row on the concept page where they belong, and wordings in
asked_as.json. Each first sentence answers within 45 words; each row's heading leads Learn search for its own question, and for three other
ways a member asks it the row is among the first three results. That the question and one other wording reach the row through FinLit AI
itself is tested in test_learn_faq_rows_batch18_ask.py."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
GLOSSARY = Path(__file__).resolve().parents[1] / "finlit" / "normalize" / "glossary_data.json"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-18.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch18.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGE-01", "B98", "What charges are deducted when selling shares?"),
    ("BGE-02", "B100", "How can I tell if a company is financially sound?"),
    ("BGE-03", "B100", "Does a high dividend yield make a share a sound purchase?"),
    ("BGE-04", "B92", "Are government bonds safer than company bonds?"),
    ("BGE-05", "B81", "What does disinvestment mean for a PSU's shareholders?"),
    ("BGE-06", "B81", "What does GST mean for a company's prices and costs?"),
    ("BGE-07", "B93", "How long are shares locked in after an IPO?"),
    ("BGE-08", "B49", "How is an NBFC different from a bank?"),
]
SOURCES = {"BGE-04": ["Government Securities Market in India – A Primer, 1 Apr 2020, paragraph 1.2"],
           "BGE-07": ["regulations 16(1) and 17(1) and Schedule XIII, Part A, paragraph (10)(j)", "amended up to 21 Mar 2026"],
           "BGE-08": ["DICGC: A Guide to Deposit Insurance, what is not covered"]}
HELD = ["8"]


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


def test_the_concept_rows_are_the_spec_rows():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 8
    assert [x[0] for x in SPEC["held"]] == HELD and [x[0] for x in SPEC["left_out"]] == ["10"]
    assert len(ROWS) + len(HELD) + len(SPEC["left_out"]) == 10   # questions (a) to (j)


def test_each_concept_row_answers_in_its_first_sentence():
    for r in SPEC["rows"]:
        d = _concept(r["home"])
        _, rows = _rows_of(d)
        row = rows[r["q"]]
        first = _first(row)
        assert first == r["first"] and len(first.split()) <= 45, (r["id"], len(first.split()))
        for n in r["facts"]:
            assert n in row, (r["id"], n)
        assert not ADVICE.search(row) and not POINTER.search(row) and not CALL_WORDS.search(row), r["id"]
        assert not ANSWER_GUARD.search(row) and not ADVICE.search(r["q"]), r["id"]
        assert len(r["alt"]) == 3 and len(set(r["alt"])) == 3, r["id"]
        short = next(x for x in d["ai_answers"] if x["q"] == r["q"])["a"]
        assert short == r["first"] and not re.search(r"&\w+;", short), r["id"]
        assert r["q"] in d["questions"], r["id"]


def test_the_sources_are_listed_on_each_page():
    for rid, needles in SOURCES.items():
        home = next(r["home"] for r in SPEC["rows"] if r["id"] == rid)
        src = next(s for s in _concept(home)["sections"] if s["key"] == "src")["body_html"]
        for n in needles:
            assert n in src, (rid, n)


def test_each_held_question_is_answered_where_the_texts_file_says():
    terms = {t["term"] for t in json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"]}
    for n, q, home, row, found in SPEC["held"]:
        if home == "Glossary":
            for term in row.split("; "):
                assert term in terms, (n, term)
        elif home.endswith("(pack)"):
            _, rows = _rows_of(_pack(home.split()[0] + "|quick"))
            assert row in rows, (n, row)
        else:
            _, rows = _rows_of(_concept(home))
            assert row in rows, (n, row)
    _, b90 = _rows_of(_concept("B90"))
    assert any("CAGR" in q for q in b90), "B90 keeps its CAGR row"


def test_what_finlit_does_not_hold_is_named_exactly():
    rows = {r["id"]: _rows_of(_concept(r["home"]))[1][r["q"]] for r in SPEC["rows"]}
    assert "Their rates on a sale of shares are held nowhere on FinLit" in rows["BGE-01"]
    assert "FinLit gives no verdict on any company." in rows["BGE-02"] and "FinLit gives no verdict on any share." in rows["BGE-03"]


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]


def test_the_texts_file_lists_every_row_the_held_question_and_the_one_left_out():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"## {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for n, q, home, row, found in SPEC["held"]:
        assert f'- {n} "{q}": {home}, "{row}" ({"found" if found else "not found"})' in t
    for n, q, why in SPEC["left_out"]:
        assert f'- {n} "{q}": {why}' in t


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
