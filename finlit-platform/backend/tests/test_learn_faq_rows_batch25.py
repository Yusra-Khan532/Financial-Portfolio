"""FAQ rows, batch 25 (the coordinator, 29 Dec 2026, 21:00 IST: density of wordings over polish): companies, accounts, sectors and
derivatives. The spent fresh 100 of this field (docs/finlit-ai/measured/fresh100-c2-30dec.txt) in four groups; 12 rows for the questions
no row answered (paying suppliers on time, how often dividends come, a missing P/E, reading an annual report quickly, the directors'
report, the annual general meeting, SEBI orders, a company under investigation, the IT sector's outlook, adding capacity, acquisitions,
starting to trade options), the listing-rule ones citing SEBI's LODR Regulations; and up to 20 beginner wordings for every older row of
this field, each nearest its own row by scripts/asked_as_check.py. Each new row answers in its first sentence within 45 words, leads
Learn search for its own question, and for three other ways a member asks it is among the first three results;
test_learn_faq_rows_batch25_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-25.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch25.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BCR-006", "B100", "How can I tell if a company pays its suppliers on time?"),
    ("BCR-015", "B100", "How often do Indian companies pay dividends?"),
    ("BCR-021", "B100", "Why do some companies have no P/E?"),
    ("BCR-037", "B100", "How do I read an annual report quickly?"),
    ("BCR-038", "B100", "What does the directors' report in an annual report cover?"),
    ("BCR-040", "B46", "What is a company's annual general meeting for?"),
    ("BCR-048", "B44", "What does a SEBI order against a company mean?"),
    ("BCR-049", "B44", "What does it mean if a company is under investigation?"),
    ("BCR-054", "B64", "What shapes the outlook for the IT sector?"),
    ("BCR-062", "B100", "What does adding capacity mean for a company?"),
    ("BCR-066", "B100", "Why do companies acquire other companies?"),
    ("BCR-069", "B94", "How does someone start trading options in India?"),
]
SOURCES = {"BCR-015": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-037": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-038": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-040": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-048": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-049": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCR-054": ["FinLit: macro outlook by sector"]}
COUNTS = {"held_reached": 42, "held_not_reached": 43, "not_held_written": 12, "not_held_left_out": 3}
MOVES = [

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


def test_the_concept_rows_are_the_spec_rows_and_the_groups_add_up():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 12
    groups = SPEC["groups"]
    assert [g[0] for g in groups] == list(range(1, 101)) and len({g[1].lower() for g in groups}) == 100
    assert {k: sum(g[2] == k for g in groups) for k in COUNTS} == COUNTS
    # each written question names the row that answers it, and every row answers its own question number at least
    ids = {r["id"] for r in SPEC["rows"]}
    written = [g for g in groups if g[2] == "not_held_written"]
    assert {g[3] for g in written} == ids and all(f"BCR-{g[0]:03d}" in ids or g[3] in ids for g in written)
    assert all(f"BCR-{n:03d}" in {g[3] for g in written if g[0] == n} for n in (int(i[4:]) for i in ids))
    assert all(g[3] for g in groups)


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
        m = re.match(r'(Glossary|[A-D]\d+(?: \(pack\))?|A-[A-Z]-[\w-]+ \(pack\)) "(.+)"$', where)   # a row's own quotes stay in it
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


def test_no_row_claims_what_finlit_holds_is_missing():
    rows = {r["id"]: _rows_of(_concept(r["home"]))[1][r["q"]] for r in SPEC["rows"]}
    assert not [rid for rid, row in rows.items() if "held nowhere" in row]


def test_the_moved_wordings_left_their_old_row_for_the_new_one():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    byid = {r["id"]: r for r in SPEC["rows"]}
    for page, old, wording, rid in MOVES:
        assert wording not in asked[page][old] and 8 <= len(asked[page][old]) <= 20, (page, old)
        assert wording in asked[byid[rid]["home"]][byid[rid]["q"]], (rid, wording)


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]   # 20 since 29 Dec 2026 (the coordinator)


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
