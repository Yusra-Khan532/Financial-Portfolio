"""FAQ rows, batch 26 (the coordinator, 29-30 Dec 2026): the field's wording pass. Every row on the field's pages (investing, funds, deposits,
bonds, rates, tax, gold, the rupee and the economy) takes up to 20 wordings the way a beginner types them, each passing the wording check
against every row; the coordinator's five questions and C2's five on these pages go first, on the rows that answer them; one new row answers
what a demerger does to a holding; and 80 Glossary terms have 6 to 8 wordings each, ready in WRITER's "glossary" shape for when WRITER's
change that reads the key is in. The row answers in its first sentence within 45 words, leads Learn search for its own question, and for
three other ways a member asks it is among the first three results; test_learn_faq_rows_batch26_ask.py sends it through FinLit AI."""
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
READY = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "glossary-wordings-ai-content.json"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-26.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch26.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BHC-005", "B93", "What happens to shareholders in a demerger?"),
]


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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 1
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
    r = next(r for r in SPEC["rows"] if r["id"] == "BHC-005")
    row = _rows_of(_concept(r["home"]))[1][r["q"]]
    assert row.endswith("How the cost is divided between the two for tax is held nowhere on FinLit.")
    budget = _rows_of(_concept("B81"))[1]["How do share prices react to the Union Budget?"]
    assert "past Budget days" not in budget   # the coordinator, 30 Dec 2026, on #2937


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 12, r["id"]


ADDED_N = 44
FIELD = "B42 B49 B50 B51 B58 B67 B71 B72 B77 B80 B82 B85 B87 B90 B91 B92 B93 B98 B99".split()
BANNED = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b|averaging down|stay invested"
                    r"|\b(now|today|latest|current)\b", re.I)


def test_the_added_and_bulk_wordings_are_in_asked_as_and_every_field_row_has_8_to_20():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    # batch 28 (the coordinator, 30 Dec 2026) moves four bulk wordings onto its new rows, which answer them, and takes four off rows at 20
    # to make room for wordings from the second fresh 100; each such wording must be accounted for there, and a moved one is on its new row
    later = Path(__file__).resolve().parent / "faq_rows_batch28.json"
    b28 = json.loads(later.read_text(encoding="utf-8")) if later.exists() else {"moved": [], "made_room": []}
    moved = {(p, q, w): (p2, q2) for p, q, w, p2, q2 in b28["moved"]}
    made_room = {tuple(x) for x in b28["made_room"]}
    reworded = {}
    # and four that ask what their row does not say (a price, how long, whether legal, which is bigger) come out, each with its reason
    made_room |= {tuple(x[:3]) for x in b28.get("taken_out", [])}
    for later31 in (Path(__file__).resolve().parent / f"faq_rows_batch{n}.json" for n in (31, 33)):
        if not later31.exists():
            continue
        # batches 31 and 33 do the same with the wordings they take out or move off a row at 20 (33: the yes/no audit)
        b31 = json.loads(later31.read_text(encoding="utf-8"))
        made_room |= {tuple(x[:3]) for x in b31.get("taken_out", [])} | {tuple(x) for x in b31.get("made_room", [])}
        moved |= {(p, q, w): (p2, q2) for p, q, w, p2, q2 in b31.get("moved", [])}
        # a wording said more plainly on its own row: the new words stand in for the old, and may then move with it
        for p, q, old, new in b31.get("reworded", []):
            moved[(p, q, old)] = next(((p2, q2) for p1, q1, w1, p2, q2 in b31.get("moved", []) if w1 == new), (p, q))
            reworded[(p, q, old)] = new
    for page, q, w in SPEC["added"] + SPEC["bulk"]:
        assert page in FIELD + ["B63", "B88"] and not BANNED.search(w), (page, q, w)
        if (page, q, w) in moved:
            p2, q2 = moved[(page, q, w)]
            now = reworded.get((page, q, w), w)
            assert now in asked[p2][q2] and w not in asked[page][q], (page, q, w)
        elif (page, q, w) in made_room:
            assert w not in asked[page][q], (page, q, w)
        else:
            assert w in asked[page][q], (page, q, w)
    assert len(SPEC["added"]) == ADDED_N and len(SPEC["bulk"]) > 2300
    for page, q, w, why in SPEC["removed"]:
        assert w not in asked[page][q] and why, (page, q, w)
    for page in FIELD:
        for q, ws in asked[page].items():
            assert 8 <= len(ws) <= 20, (page, q, len(ws))
    seen = [w.lower() for qs in asked.values() for ws in qs.values() for w in ws]
    assert len(seen) == len(set(seen))
    # the Glossary terms' wordings stay in the ready file: in the key, WRITER's routing tests moved, so WRITER brings them in with its own tests
    assert "glossary" not in asked


def test_the_glossary_wordings_are_ready_in_writers_shape():
    g = json.loads(GLOSSARY.read_text(encoding="utf-8"))
    terms = {t["term"] for t in (g if isinstance(g, list) else g["terms"])}
    ready = json.loads(READY.read_text(encoding="utf-8"))["glossary"]
    ws = [w.lower() for v in ready.values() for w in v]
    assert len(ready) == 80 and set(ready) <= terms and len(ws) == len(set(ws))
    for term, v in ready.items():
        assert 6 <= len(v) <= 8 and not any(BANNED.search(w) or re.search(r"\d", w) for w in v), term
        assert not any(w.lower().rstrip("?") == f"what is {term.lower()}" for w in v), term


def test_the_texts_file_lists_every_row_and_every_question():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for g in SPEC["gaps"]:
        assert f"- {g['row'] or 'no row'}: " + "; ".join(f'"{q}"' for q in g["qs"]) in t, g["qs"][0]
    assert "Bulk wordings added: " in t and "## Routing cases for WRITER" in t and "- BHC-005, other wording" in t


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
