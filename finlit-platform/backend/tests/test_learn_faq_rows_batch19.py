"""FAQ rows, batch 19 (the coordinator, 29 Dec 2026): 150 questions a member of an Indian share and fund site most often types, over
eleven areas, none from the question bank or the coordinator's earlier lists. Each was checked against the rows, their asked_as wordings, the
pack and the Glossary, by scripts/asked_as_check.py's model and by reading the nearest hit, and put in one of four groups in the texts file:
held and reached; held but not reached; not held, row written; not held and left out (no open official text for what it needs). The 21
rows written each answer in their first sentence within 45 words, lead Learn search for their own question, and for three other ways a
member asks them are among the first three results; test_learn_faq_rows_batch19_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-19.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch19.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGF-005", "B98", "What is a DP ID and client ID?"),
    ("BGF-008", "B98", "What is a nominee in a demat account, and why add one?"),
    ("BGF-011", "B98", "What is a discount broker?"),
    ("BGF-012", "B98", "How do I transfer shares from one demat account to another?"),
    ("BGF-022", "B98", "Why didn't my order get executed?"),
    ("BGF-023", "B98", "What is an after market order (AMO)?"),
    ("BGF-052", "B77", "What does it mean when a share trades at a premium?"),
    ("BGF-063", "B93", "What happens to shareholders in a merger?"),
    ("BGF-074", "B93", "How do I check IPO allotment status?"),
    ("BGF-079", "B93", "What is the retail quota in an IPO?"),
    ("BGF-082", "B93", "Can allotted IPO shares be sold on their first trading day?"),
    ("BGF-094", "B91", "Can I stop my SIP anytime?"),
    ("BGF-095", "B91", "What happens if I miss a SIP instalment?"),
    ("BGF-096", "B91", "What are STP and SWP in mutual funds?"),
    ("BGF-098", "B91", "How do I redeem my mutual fund units?"),
    ("BGF-107", "B98", "What are the annual charges on a demat account?"),
    ("BGF-115", "B58", "What is digital gold?"),
    ("BGF-122", "B92", "What is a corporate FD (fixed deposit)?"),
    ("BGF-131", "B42", "What does the RBI do as India's central bank?"),
    ("BGF-136", "B81", "What is the Union Budget of the Indian government?"),
    ("BGF-147", "B81", "What are PSU stocks?"),
]
SOURCES = {"BGF-079": ["regulations 2(1)(vv), 6 and 32", "amended up to 21 Mar 2026"],
           "BGF-023": ["HO/47/11/11(3)2025-MRD-POD2/I/2765/2026", "HO/47/11/11(3)2025-MRD-POD2/I/23843/2026", "15 Oct 2026"],
           "BGF-115": ["PR No. 70/2025", "8 Nov 2025"]}
COUNTS = {"held_reached": 87, "held_not_reached": 26, "not_held_written": 21, "not_held_left_out": 16}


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


def test_the_concept_rows_are_the_spec_rows_and_the_groups_add_up():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 21
    groups = SPEC["groups"]
    assert [g[0] for g in groups] == list(range(1, 151)) and len({g[1].lower() for g in groups}) == 150
    assert {k: sum(g[2] == k for g in groups) for k in COUNTS} == COUNTS
    written = {g[1] for g in groups if g[2] == "not_held_written"}
    assert len(written) == len(ROWS)
    assert all(g[3] for g in groups if g[2] != "not_held_written")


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


def test_each_held_question_points_at_a_real_row_or_glossary_term():
    terms = {t["term"] for t in json.loads(GLOSSARY.read_text(encoding="utf-8"))["terms"]}
    for n, q, group, where in SPEC["groups"]:
        if not group.startswith("held"):
            continue
        m = re.match(r'(Glossary|[A-D]\d+(?: \(pack\))?|A-[A-Z]-[\w-]+ \(pack\)) "(.+?)"', where)
        if not m:
            assert "sector page (pack)" in where, (n, where)
            continue
        home, row = m.groups()
        if home == "Glossary":
            assert row in terms, (n, row)
        elif home.endswith("(pack)"):
            _, rows = _rows_of(_pack(home.split()[0] + "|quick"))
            assert row in rows, (n, row)
        else:
            _, rows = _rows_of(_concept(home))
            assert row in rows, (n, row)


def test_what_finlit_does_not_hold_is_named_exactly():
    rows = {r["id"]: _rows_of(_concept(r["home"]))[1][r["q"]] for r in SPEC["rows"]}
    for rid in ("BGF-008", "BGF-011", "BGF-012", "BGF-074", "BGF-095", "BGF-098", "BGF-107", "BGF-115"):
        assert "held nowhere on FinLit" in rows[rid], rid


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]


def test_the_texts_file_lists_every_row_and_every_question_in_its_group():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for n, q, group, where in SPEC["groups"]:
        assert f'- {n} "{q}"' + (f": {where}" if where else "") in t, n


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
