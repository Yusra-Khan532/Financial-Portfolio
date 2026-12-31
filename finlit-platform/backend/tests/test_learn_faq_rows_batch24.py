"""FAQ rows, batch 24 (the coordinator, 30 Dec 2026): AI-CONTENT's fresh 100, beginner questions typed before looking at the rows
(docs/finlit-ai/measured/fresh100-ai-content-30dec.txt), were run through FinLit AI's meaning search on batch 22 merged with batch 21, and
every top match was read: 81 had the right row first at 0.86 or more. The 19 that did not are grouped in the texts file, each with what
was done or why nothing was. Six wordings go on older rows that answer (a ₹5,000 start, bonus shares, why the RBI moves rates, gold as an
investment, FD deposit insurance, a debt fund and an FD), one older wording that fell nearer a new row is swapped out, and four rows answer
the questions no row did: PPF and ELSS, the Union Budget and share prices, a mutual fund and an FD, and NRIs and mutual funds (held
nowhere on FinLit, said so). Each answers in its first sentence within 45 words, leads Learn search for its own question, and for three
other ways a member asks it is among the first three results; test_learn_faq_rows_batch24_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-24.md"
# BHC-001's ELSS units "can't be redeemed for three years" since batch 26 (the coordinator, 30 Dec 2026): "locked in for three years" made
# test_held_answer_2873 pick this row over the ELSS lock-in row; and its question names "a tax-saving mutual fund", not ELSS, since a third FAQ
# question naming ELSS changed what that test's question is about (asksubject weighs a word by how many Learn FAQ questions carry it)
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch24.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BHC-001", "B91", "How is PPF different from a tax-saving mutual fund?"),
    ("BHC-002", "B81", "How do share prices react to the Union Budget?"),
    ("BHC-003", "B91", "How is a mutual fund different from an FD?"),
    ("BHC-004", "B91", "Can an NRI invest in Indian mutual funds?"),
]
# wordings added to older rows from the fresh 100; each passes the wording check against every row
ADDED = [
    ("B99", "How do I start investing with a small amount?", "How do I start investing with 5,000 rupees?"),
    ("B93", "What does the bonus issue or stock split mean for my holding?", "What are bonus shares?"),
    ("B42", "How does the RBI control inflation?", "Why does the RBI raise or cut rates?"),
    ("B58", "Is gold a good hedge against inflation?", "Is gold a good investment?"),
    ("B49", "Is my bank deposit insured, and up to how much?", "Is my FD covered by deposit insurance?"),
    ("B91", "What is a fixed deposit, and how is it different from a debt fund?", "Is a debt fund the same as a fixed deposit?"),
]
# an older wording that fell nearer BHC-003 (a mutual fund and an FD); the debt fund wording above takes its place on the row
MOVED = [("B91", "What is a fixed deposit, and how is it different from a debt fund?", "What is the difference between bank FD and debt funds?")]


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


def test_the_concept_rows_are_the_spec_rows_and_every_gap_has_a_row_or_a_reason():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 4
    ids = {r["id"] for r in SPEC["rows"]}
    gaps = SPEC["gaps"]
    assert all(g["qs"] for g in gaps) and len({q.lower() for g in gaps for q in g["qs"]}) == sum(len(g["qs"]) for g in gaps)
    assert {g["row"] for g in gaps if g["row"]} == ids
    assert all(g.get("why") for g in gaps if not g["row"])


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


def test_what_finlit_does_not_hold_is_named_exactly():
    r = next(r for r in SPEC["rows"] if r["id"] == "BHC-004")
    row = _rows_of(_concept(r["home"]))[1][r["q"]]
    assert row.startswith("Whether a non-resident Indian (NRI) can invest in Indian mutual funds") and "held nowhere on FinLit" in row
    budget = _rows_of(_concept("B81"))[1]["How do share prices react to the Union Budget?"]
    # its last sentence, on past Budget days, came out in batch 26 (the coordinator, 30 Dec 2026: FinLit holds the index's daily closes)
    assert budget.endswith("touches the whole market.") and "past Budget days" not in budget


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]


def test_the_added_wordings_are_in_asked_as():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for page, q, w in ADDED:
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert w in asked[page][q] and 8 <= len(asked[page][q]) <= 20, (page, q)
    for page, q, w in MOVED:
        assert w not in asked[page][q] and all(w not in ws for qs in asked.values() for ws in qs.values()), (page, q)


def test_the_texts_file_lists_every_row_every_gap_and_the_routing_cases():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for g in SPEC["gaps"]:
        assert f"- {g['row'] or 'no row'}: " + "; ".join(f'"{q}"' for q in g["qs"]) in t, g["qs"][0]
    assert "fresh100-ai-content-30dec.txt" in t and "## Routing cases for WRITER" in t and "- BHC-001, own question" in t


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
