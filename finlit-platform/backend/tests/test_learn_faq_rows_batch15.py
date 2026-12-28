"""FAQ rows, batch 15 (the coordinator, 28 Dec 2026): seventeen more plain questions asked of FinLit AI that no Learn row asked. A row for
each on the page where it belongs, fourteen on concept pages and one through a pack correction (B27, why the gold price rises, as the Gold
and metals page's first row); 1 (a SIP with an example, which B91 already answers) and 16 (Muhurat trading) are skipped with their reasons
in the texts file. Each first sentence
answers within 45 words; each row's heading leads Learn search for its own question, and for three other ways a member asks it the row is
among the first three results. The rows' wording, the three other ways and the facts each row carries are in faq_rows_batch15.json, written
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-15.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch15.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGB-02", "B100", "Is a high P/E bad?"),
    ("BGB-03", "B99", "How do I start investing with a small amount?"),
    ("BGB-04", "B100", "How do I read a profit and loss account?"),
    ("BGB-05", "B91", "Is the fund manager important when choosing a fund?"),
    ("BGB-06", "B91", "Who regulates mutual funds in India?"),
    ("BGB-07", "B92", "What is the coupon of a bond?"),
    ("BGB-08", "B98", "What are circuit limits (price bands) in stocks?"),
    ("BGB-09", "B93", "What is the grey market premium in an IPO?"),
    ("BGB-10", "B93", "What is the record date, and what is the ex-date?"),
    ("BGB-11", "B93", "What is a promoter pledge, and is there a limit?"),
    ("BGB-12", "B49", "What does a bank merger mean for its shareholders?"),
    ("BGB-13", "B93", "What is the difference between a rights issue and a bonus issue?"),
    ("BGB-14", "B92", "What is modified duration in a debt fund?"),
    ("BGB-17", "B93", "What is T+0 settlement?"),
]
SOURCES = {"BGB-06": ["1783933012694.pdf", "1774024028162.pdf"], "BGB-08": ["RE_Chapter%201%20-%20Trading%20-%20NEW_p.pdf"],
           "BGB-10": ["1792664915776.pdf", "regulations 68, 77A, 293 and 294"], "BGB-11": ["_98643.html", "regulations 28(3) and 31"],
           "BGB-12": ["1792664915776.pdf"], "BGB-14": ["1772079826878.pdf", "Macaulay duration of each category"],
           "BGB-17": ["paragraphs 1 to 4 and 6"]}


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
    assert len(ROWS) + len(SPEC["pack"]) == 15 and [x[0] for x in SPEC["skipped"]] == ["1", "16"]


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
    gold, _ = _rows_of(_pack("B27|quick"))
    assert gold.startswith('<details class="kd-dd" open><summary>Why does the price of gold rise?</summary>')
    assert '<details class="kd-dd"><summary>What was the gold price in November 2026?</summary>' in gold


def test_the_skip_for_a_sip_with_an_example_holds():
    _, rows = _rows_of(_concept("B91"))
    sip = rows["What is a SIP?"]
    assert "rupee-cost averaging" in sip and "Example (round, made-up numbers" in sip


def test_no_row_states_a_limit_on_pledges_or_a_muhurat_time():
    _, rows = _rows_of(_concept("B93"))
    assert "No limit on how much a promoter may pledge is held anywhere on FinLit" in rows["What is a promoter pledge, and is there a limit?"]
    assert not any("muhurat" in a.lower() for a in rows.values())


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
