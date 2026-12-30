"""FAQ rows, batch 33 (the coordinator, 30 Dec 2026): from AI-CONTENT's fourth fresh 100 (docs/finlit-ai/measured/fresh100d-ai-content-30dec.txt),
questions on investing, funds, tax and rates under 0.9 from every earlier question, scored strictly before any fitting. Nine writable
questions become rows, with the coordinator's gold ETF against physical gold (ten more writable ones follow in batch 35), each written to be read whole: its first sentence answers within 45 words, two to four
sentences explain, an example of its own follows, and "What to watch: ..." is its last sentence. Their figures are FinLit's arithmetic on assumed sums or text FinLit holds.
Batch 31's FD row opens with the coordinator's sentence naming both kinds of FD, and its interest-arithmetic wordings move to the row that
works the interest out; the bond-yields row gains the rate-cut direction; four older wordings that a new heading drew by a hair are said
more plainly. Each question and its other wordings lead Learn search; test_learn_faq_rows_batch33_ask.py sends each through FinLit AI."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-33.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch33.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)
CROSS = re.compile(r"\bas the answer on\b", re.I)

ROWS = [
    ("BHF-001", "B91", "How much does a 1% exit load take from a mutual fund redemption?"),
    ("BHF-002", "B91", "Is money lost when a fund's NAV falls but no units are redeemed?"),
    ("BHF-003", "B91", "Why do index funds copying one index give different returns?"),
    ("BHF-004", "B90", "How much does ₹5 lakh earn in a fixed deposit in a year?"),
    ("BHF-005", "B92", "What is an FD ladder?"),
    ("BHF-006", "B49", "How does a current account compare with a savings account?"),
    ("BHF-007", "B82", "How is the 4% health and education cess worked out?"),
    ("BHF-008", "B42", "What does a 25 basis point cut mean in rupees for an EMI?"),
    ("BHF-009", "B91", "What is a value fund, and how does it pick shares?"),
    ("BHF-011", "B58", "How do gold jewellery and coins differ from a gold ETF?"),
]
ADDED_N = 4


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


def _sentences(row):
    return re.split(r"(?<=[.?!])\s+(?=[A-Z₹])", row)


def test_the_concept_rows_are_the_spec_rows_and_every_gap_has_a_row_or_a_reason():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 10
    ids = {r["id"] for r in SPEC["rows"]}
    gaps = SPEC["gaps"]
    assert all(g["qs"] for g in gaps) and len({q.lower() for g in gaps for q in g["qs"]}) == sum(len(g["qs"]) for g in gaps)
    assert all(g.get("why") and not g["row"] for g in gaps)
    assert sum(len(g["qs"]) for g in gaps) == 81       # the fourth 100's 57 wrong and 23 borderline, and the coordinator's gold question
    written = next(g for g in gaps if g["why"].startswith("written as rows"))
    assert len(written["qs"]) == len(ids) - 1 and all(i in written["why"] for i in ids - {"BHF-011"})
    assert any("BHF-011" in g["why"] for g in gaps)
    waiting = [g for g in gaps if g["why"].startswith("waiting for a file")]
    assert sum(len(g["qs"]) for g in waiting) == 26 and len(next(g for g in gaps if g["why"].startswith("advice"))["qs"]) == 5


def test_each_row_reads_whole_answer_explanation_example_and_what_to_watch_last():
    for r in SPEC["rows"]:
        d = _concept(r["home"])
        row = _rows_of(d)[1][r["q"]]
        first = _first(row)
        assert first == r["first"] and len(first.split()) <= 45, (r["id"], len(first.split()))
        parts = _sentences(row)
        ex = next(i for i, s in enumerate(parts) if s.startswith("For example"))
        assert 3 <= ex <= 5, (r["id"], ex)                                   # the answer, then two to four that explain
        assert parts[-1].startswith("What to watch: ") and ex == len(parts) - 2, r["id"]   # the example ends before "What to watch"
        assert "What to watch" not in " ".join(parts[:-1]), r["id"]
        for n in r["facts"]:
            assert n in row, (r["id"], n)
        assert not ADVICE.search(row) and not POINTER.search(row) and not CALL_WORDS.search(row) and not CROSS.search(row), r["id"]
        assert not ANSWER_GUARD.search(row) and not ADVICE.search(r["q"]), r["id"]
        assert len(r["alt"]) == 3 and len(set(r["alt"])) == 3 and not any(ADVICE.search(a) for a in r["alt"]), r["id"]
        short = next(x for x in d["ai_answers"] if x["q"] == r["q"])["a"]
        assert short == r["first"] and not re.search(r"&\w+;", short), r["id"]
        assert r["q"] in d["questions"], r["id"]


def test_the_worked_figures_add_up():
    rows = {**_rows_of(_concept("B90"))[1], **_rows_of(_concept("B91"))[1], **_rows_of(_concept("B42"))[1], **_rows_of(_concept("B92"))[1],
            **_rows_of(_concept("B82"))[1]}
    assert 100000 * 0.01 == 1000 and 2000 * 50 == 100000                                       # a 1% exit load on ₹1 lakh
    assert 1000 * (52 - 50) == 2000                                                            # 1,000 units, NAV ₹52 to ₹50
    assert 500000 * 0.07 == 35000 and round(500000 * ((1 + 0.07 / 4) ** 4 - 1)) == 35930 and 500000 * 0.065 == 32500
    emi = lambda p, r, n: p * (r / 12) * (1 + r / 12) ** n / ((1 + r / 12) ** n - 1)
    a, b = emi(5_000_000, 0.085, 240), emi(5_000_000, 0.0825, 240)
    assert round(a) == 43391 and round(b) == 42603 and round(a - b) == 788 and 1_000_000 * 0.0025 == 2500
    assert 50000 * 1.04 == 52000 and 21875 * 1.04 == 22750                                     # the 4% cess
    assert 100000 * 0.03 == 3000 and round((500 - 350) / 500 * 100) == 30
    row = rows["How much does ₹5 lakh earn in a fixed deposit in a year?"]
    assert "₹35,930" in row and "₹32,500" in row
    assert "₹788" in rows["What does a 25 basis point cut mean in rupees for an EMI?"]
    assert "₹22,750" in rows["How is the 4% health and education cess worked out?"]
    assert "₹22,750" in json.dumps(_concept("B82"), ensure_ascii=False).replace(rows["How is the 4% health and education cess worked out?"], "")


def test_the_gold_row_and_the_nav_row():
    rows = {**_rows_of(_concept("B58"))[1], **_rows_of(_concept("B91"))[1]}
    gold = rows["How do gold jewellery and coins differ from a gold ETF?"]
    assert 100000 * 10 // 100 == 10000 and 100000 * 5 // 1000 == 500 and "₹10,000" in gold and "₹500" in gold
    assert "making charge" in gold and "demat" in gold and not re.search(r"\bbetter\b", gold)
    nav = rows["Is money lost when a fund's NAV falls but no units are redeemed?"]
    assert _first(nav) == ("When a fund's NAV falls, the units are worth less at once, but the loss becomes final, and counts for tax, only when units "
                           "are redeemed; until then a later rise can win it back, though nothing assures one.")
    assert "the value is back where it was" in nav and "nothing has been lost" not in nav


def test_the_older_rows_text_changes():
    b90 = _rows_of(_concept("B90"))[1]["What is the difference between a cumulative and a non-cumulative FD?"]
    assert _first(b90) == SPEC["first_changed"]["BHE-020"] == ("A cumulative FD adds its interest to the deposit and pays everything at the "
                                                            "end, while a non-cumulative FD pays the interest out monthly or quarterly.")
    assert next(x for x in _concept("B90")["ai_answers"] if x["q"].startswith("What is the difference between a cumulative"))["a"] == _first(b90)
    assert "₹23,144" in b90 and b90.split(". ")[-1].startswith("What to watch")
    b92 = _rows_of(_concept("B92"))[1]["Why do bond prices fall when yields rise?"]
    assert "A cut in the RBI's repo rate usually works the other way" in b92 and _sentences(b92)[-1].startswith("What to watch")


def test_wordings_moved_reworded_and_taken_out():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]
    for page, q, w, p2, q2 in SPEC["moved"]:
        where = [(p, k) for p, qs in asked.items() for k, ws in qs.items() if w in ws]
        assert where == [(p2, q2)], (w, where)
    for page, q, old, new in SPEC["reworded"]:
        assert all(old not in ws for qs in asked.values() for ws in qs.values()), old
        assert new in asked[page][q] or any(x[2] == new for x in SPEC["moved"]), new
    assert len(SPEC["taken_out"]) == 89                    # the yes/no audit
    for page, q, w, why in SPEC["taken_out"]:
        assert why and all(w not in ws for qs in asked.values() for ws in qs.values()), w
    assert len(SPEC["added"]) == ADDED_N
    for page, q, w in SPEC["added"]:
        assert w in asked[page][q] and 8 <= len(asked[page][q]) <= 20, (page, q)
        assert sum(x.lower() == w.lower() for qs in asked.values() for ws in qs.values() for x in ws) == 1, w
    seen = [w.lower() for p, qs in asked.items() if p != "glossary" for ws in qs.values() for w in ws]
    assert len(seen) == len(set(seen))


def test_the_texts_file_lists_every_row_every_gap_and_every_wording_change():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for g in SPEC["gaps"]:
        assert f"- {g['row'] or 'no row'}: " + "; ".join(f'"{q}"' for q in g["qs"]) in t, g["qs"][0]
    for page, q, w in SPEC["added"] + SPEC["made_room"]:
        assert f'- {page} "{q}": "{w}"' in t, w
    for page, q, w, why in SPEC["taken_out"]:
        assert f'- {page} "{q}": "{w}" ({why})' in t, w


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
