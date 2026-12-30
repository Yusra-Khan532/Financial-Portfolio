"""FAQ rows, batch 28 (the coordinator, 30 Dec 2026): from AI-CONTENT's second fresh 100 (written before reading any row, read strictly:
75 right, 14 borderline, 8 wrong, 3 not held) and the coordinator's reads. From this batch on each row is written to be read whole: its
first sentence answers within 45 words, two to four sentences explain, an example of its own follows, and "What to watch: ..." is its
last sentence. Six rows: why banks fail (B49, the general row, from C2's draft), how F&O profits are taxed (B82, from the F&O Academy's
tax lesson, with its worked example; the older row on dividends, interest and F&O keeps its pinned heading), a share sold on the day it
is bought (B93), overlap between funds (B91), how the Nifty 50 is calculated (B98) and why FD rates move (B90). Older wordings that fell
nearer a new row move onto it; twenty wordings go onto older rows that answer, each passing the wording check against every row. Each
question and its other wordings lead Learn search; test_learn_faq_rows_batch28_ask.py sends each through FinLit AI."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-28.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch28.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)
CROSS = re.compile(r"\bas the answer on\b", re.I)

ROWS = [
    ("BHD-001", "B49", "Why do banks fail?"),
    ("BHD-002", "B82", "How are F&O profits taxed?"),
    ("BHD-003", "B93", "Can a share be sold on the day it is bought?"),
    ("BHD-004", "B91", "What does it mean when two funds overlap?"),
    ("BHD-005", "B98", "How is the Nifty calculated?"),
    ("BHD-006", "B90", "Why do FD rates go up and down?"),
]
MOVED_ONTO_NEW_ROWS = {
    "what causes banks to fail": ("B49", "Why do banks fail?"),
    "what happens if a bank has low capital": ("B49", "Why do banks fail?"),
    "f&o profit tax": ("B82", "How are F&O profits taxed?"),
    "f&o trading tax treatment": ("B82", "How are F&O profits taxed?"),
    "what is f&o tax treatment": ("B82", "How are F&O profits taxed?"),
}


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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 6
    ids = {r["id"] for r in SPEC["rows"]}
    gaps = SPEC["gaps"]
    assert all(g["qs"] for g in gaps) and len({q.lower() for g in gaps for q in g["qs"]}) == sum(len(g["qs"]) for g in gaps)
    assert {g["row"] for g in gaps if g["row"]} == ids
    assert all(g.get("why") for g in gaps if not g["row"])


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


def test_the_fno_row_carries_the_academy_lesson_and_its_worked_example():
    row = _rows_of(_concept("B82"))[1]["How are F&O profits taxed?"]
    for n in ("slab rate", "STT", "except salary", "eight years", "₹2,40,000", "₹1,90,000", "₹18,000", "₹32,000"):
        assert n in row, n
    assert 240000 - 190000 - 18000 == 32000
    lesson = json.dumps(json.loads((Path(__file__).resolve().parents[1] / "finlit" / "data" / "fno_academy.json").read_text(encoding="utf-8")),
                        ensure_ascii=False)
    assert "non-speculative business income" in lesson and "2,40,000 − 1,90,000 − 18,000 = ₹32,000" in lesson
    # the older row keeps its heading: batch 9, the page cards test and five row files pin it
    assert "How are dividends, interest and F&O profits taxed?" in _rows_of(_concept("B82"))[1]


def test_the_bank_row_is_the_general_one_and_the_svb_row_stays():
    rows = _rows_of(_concept("B49"))[1]
    assert rows["Why do banks fail?"].startswith("Banks fail when they run out of cash or of capital")
    assert any(q.startswith("What caused past bank failures like Silicon Valley Bank") for q in rows)


def test_each_row_has_its_asked_as_wordings_and_the_moved_ones_are_on_the_new_rows():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]
    for w, (page, q) in MOVED_ONTO_NEW_ROWS.items():
        where = [(p, k) for p, qs in asked.items() for k, ws in qs.items() if w in ws]
        assert where == [(page, q)], (w, where)


def test_the_added_wordings_are_in_asked_as_once():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    assert len(SPEC["added"]) == 22
    # batch 31 (the coordinator, 30 Dec 2026) takes out two of these, which ask what their row does not say, and batch 33's yes/no audit
    # four more; each is recorded there
    out = set()
    for later in (Path(__file__).resolve().parent / f"faq_rows_batch{n}.json" for n in (31, 33)):
        out |= {tuple(x[:3]) for x in json.loads(later.read_text(encoding="utf-8")).get("taken_out", [])} if later.exists() else set()
    for page, q, w in SPEC["added"]:
        if (page, q, w) in out:
            assert all(w not in ws for qs in asked.values() for ws in qs.values()), w
            continue
        assert w in asked[page][q] and 8 <= len(asked[page][q]) <= 20, (page, q)
        assert sum(x.lower() == w.lower() for qs in asked.values() for ws in qs.values() for x in ws) == 1, w
    for page, q, w in SPEC["made_room"]:
        assert w not in asked[page][q], (page, q, w)
    for page, q, old, new in SPEC["reworded"]:
        assert new in asked[page][q] and old not in asked[page][q] and [page, q, old] in SPEC["made_room"], (page, q, old)


def test_the_wordings_that_ask_what_their_row_does_not_say_are_out_and_the_qip_row_names_a_preferential_allotment():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    assert len(SPEC["taken_out"]) == 4
    for page, q, w, why in SPEC["taken_out"]:
        assert why and all(w not in ws for qs in asked.values() for ws in qs.values()), w
        assert q in _rows_of(_concept(page))[1], (page, q)
    qip = _rows_of(_concept("B93"))[1]["What is a QIP, and why do companies use it instead of a rights issue?"]
    assert "a preferential allotment issues shares or convertible securities to a select group of investors" in qip
    assert qip.startswith("A QIP (qualified institutions placement) sells new shares only to qualified institutional buyers")


def test_the_texts_file_lists_every_row_every_gap_and_every_wording_change():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for g in SPEC["gaps"]:
        assert f"- {g['row'] or 'no row'}: " + "; ".join(f'"{q}"' for q in g["qs"]) in t, g["qs"][0]
    for page, q, w in SPEC["added"] + SPEC["made_room"]:
        assert f'- {page} "{q}": "{w}"' in t, w


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
