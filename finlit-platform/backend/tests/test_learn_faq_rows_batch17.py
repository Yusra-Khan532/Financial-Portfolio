"""FAQ rows, batch 17 (the coordinator, 29 Dec 2026): forty beginner questions asked of FinLit AI. Where a Learn row or the Glossary
already answers one, no second row is written: it is listed under "Held" in the texts file with the row that answers it (and "not found"
where FinLit AI did not reach that row, for WRITER). Question 7 (how many companies are listed in India) is left out: no open official count
is held. The other 25 get a row on the concept page where they belong. Each first sentence answers within 45 words; each row's heading leads
Learn search for its own question, and for three other ways a member asks it the row is among the first three results. The rows' wording,
the other ways and the facts each row carries are in faq_rows_batch17.json, written by the same script as the rows. That the question and
one other wording reach the row through FinLit AI itself is tested in test_learn_faq_rows_batch17_ask.py."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-17.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch17.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BGD-02", "B58", "Is gold a good hedge against inflation?"),
    ("BGD-04", "B98", "Why do bank shares matter so much in the Nifty 50?"),
    ("BGD-05", "B42", "How does the RBI control inflation?"),
    ("BGD-09", "B91", "What is the minimum amount for a SIP?"),
    ("BGD-10", "B93", "Why does a share price fall after a dividend?"),
    ("BGD-11", "B100", "What is a good ROE?"),
    ("BGD-12", "B98", "Are DIIs net buyers or net sellers now?"),
    ("BGD-13", "B99", "What is the difference between trading and investing?"),
    ("BGD-16", "B99", "Can I lose all my money in shares?"),
    ("BGD-17", "B93", "What happens to my shares if my broker shuts down?"),
    ("BGD-18", "B91", "How are mutual funds taxed?"),
    ("BGD-22", "B100", "What is a good profit margin?"),
    ("BGD-23", "B78", "Is a company with high debt risky?"),
    ("BGD-24", "B42", "What does a rate rise do to share prices?"),
    ("BGD-25", "B87", "What does a falling rupee mean for exporters and importers?"),
    ("BGD-26", "B72", "What is a recession, and is India in one?"),
    ("BGD-28", "B93", "What does it mean when promoters reduce their stake?"),
    ("BGD-30", "B98", "Is there a better time of day to purchase shares?"),
    ("BGD-32", "B91", "What is the difference between active and passive funds?"),
    ("BGD-33", "B42", "Which sectors gain when rates fall?"),
    ("BGD-34", "B98", "Why do some good companies' shares fall after good results?"),
    ("BGD-35", "B63", "What is a safe withdrawal rate?"),
    ("BGD-36", "B64", "How does the monsoon affect the market?"),
    ("BGD-38", "B101", "What is a penny stock, and why is it risky?"),
    ("BGD-40", "B100", "Why do share prices rise in the long run?"),
]
SOURCES = {"BGD-04": ['href="/learn/indices/nifty-50"', "30 Nov 2026"], "BGD-12": ['href="/fii-dii"', 'href="/learn/economy/fpi-and-dii-flows"', "November 2026 the newest full month"],
           "BGD-13": ['href="/learn/economy/income-tax-and-capital-gains"'], "BGD-18": ['href="/learn/economy/income-tax-and-capital-gains"']}
HELD = ["1", "3", "6", "8", "14", "15", "19", "20", "21", "27", "29", "31", "37", "39"]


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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 25
    assert [x[0] for x in SPEC["held"]] == HELD and [x[0] for x in SPEC["left_out"]] == ["7"]
    asked = {int(r["id"].split("-")[1]) for r in SPEC["rows"]} | {int(x) for x in HELD} | {7}
    assert asked == set(range(1, 41))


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
    _, b93 = _rows_of(_concept("B93"))
    assert "T+1 settlement means a trade is settled one working day after the trade day" in b93["What is T+1 settlement, and how does it affect when I get my money?"]


def test_what_finlit_does_not_hold_is_named_exactly():
    rows = {r["id"]: _rows_of(_concept(r["home"]))[1][r["q"]] for r in SPEC["rows"]}
    assert "A record of gold against Indian inflation is held nowhere on FinLit." in rows["BGD-02"]
    assert "the minimum for any one scheme is held nowhere on FinLit" in rows["BGD-09"]
    assert "the rules for claims on that money are held nowhere on FinLit" in rows["BGD-17"]
    assert "Figures on how prices behave by time of day are held nowhere on FinLit." in rows["BGD-30"]
    assert "A safe rate worked out for Indian markets is held nowhere on FinLit." in rows["BGD-35"]
    assert "free FII and DII flows page" in rows["BGD-12"] and "FinLit makes no forecast for any sector" in rows["BGD-33"]


def test_the_texts_file_lists_every_row_each_held_question_and_the_one_left_out():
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
