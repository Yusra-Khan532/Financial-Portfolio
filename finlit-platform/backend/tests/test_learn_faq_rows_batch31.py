"""FAQ rows, batch 31 (the coordinator, 30 Dec 2026): from AI-CONTENT's coverage list of 250 beginner questions (146 with a row or term,
49 writable, 55 with no text held; docs/finlit-ai/measured/coverage250-ai-content-30dec.txt) and the third fresh 100, with the coordinator's
reads. Seventeen rows, each written to be read whole: its first sentence answers within 45 words, two to four sentences explain, an example of
its own follows, and "What to watch: ..." is its last sentence. Two rest on official text read on 30 Dec 2026: the post office savings rates
(India Post's savings page, updated 28.12.2026) and hallmarking (BIS's Brief on Hallmarking Scheme); mark to market uses the F&O Academy's
three-day example. Older wordings that fell nearer a new row which answers them move onto it; two that a new heading drew by a hair are said
more plainly; two that ask whether one person may have two demat accounts, which their row never says, come out. Each question and its
other wordings lead Learn search; test_learn_faq_rows_batch31_ask.py sends each through FinLit AI."""
import html
import json
import lzma
import re
from pathlib import Path

from finlit.ask.service import ADVICE as ANSWER_GUARD
from finlit.learn import pack, search
from test_learn_concepts import _seed, pg, store  # noqa: F401

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-31.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch31.json").read_text(encoding="utf-8"))
# batch 33 (the coordinator, 30 Dec 2026) gives BHE-020 a first sentence naming both kinds of FD, and moves its interest-arithmetic
# wordings to the row that works the interest out; each is checked here as batch 33 left it
LATER = json.loads((Path(__file__).resolve().parent / "faq_rows_batch33.json").read_text(encoding="utf-8"))
FIRST = {r["id"]: LATER["first_changed"].get(r["id"], r["first"]) for r in SPEC["rows"]}
MOVED_LATER = {(p, q, w) for p, q, w, _, _ in LATER["moved"]}
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)
CROSS = re.compile(r"\bas the answer on\b", re.I)

ROWS = [
    ("BHE-001", "B98", "What is brokerage, and how much does it cost?"),
    ("BHE-002", "B91", "How does an AMC earn from the expense ratio?"),
    ("BHE-004", "B90", "What difference does starting to invest earlier make?"),
    ("BHE-005", "B91", "Does investing at an all-time high lose money?"),
    ("BHE-006", "B92", "Where is money parked for about three months?"),
    ("BHE-009", "B93", "Why was my IPO application rejected?"),
    ("BHE-010", "B99", "Should emergency money be in a liquid fund or an FD?"),
    ("BHE-011", "B94", "What is mark to market in futures?"),
    ("BHE-012", "B94", "Which has weekly options on NSE, Nifty or Bank Nifty?"),
    ("BHE-013", "B90", "What interest do post office savings schemes pay?"),
    ("BHE-014", "B58", "What is hallmarking of gold jewellery?"),
    ("BHE-015", "B82", "How much can I save under section 123 (earlier 80C)?"),
    ("BHE-016", "B82", "Why is tax deducted at source on a fixed deposit?"),
    ("BHE-017", "B92", "How is a liquid fund different from a savings account?"),
    ("BHE-018", "B93", "Is IPO money released if no shares are allotted?"),
    ("BHE-019", "B98", "How big is a 500-point move in the Sensex?"),
    ("BHE-020", "B90", "What is the difference between a cumulative and a non-cumulative FD?"),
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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 17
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
        assert first == FIRST[r["id"]] and len(first.split()) <= 45, (r["id"], len(first.split()))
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
        assert short == FIRST[r["id"]] and not re.search(r"&\w+;", short), r["id"]
        assert r["q"] in d["questions"], r["id"]


def test_the_post_office_row_carries_india_posts_dated_rates_and_its_source():
    body, rows = _rows_of(_concept("B90"))
    row = rows["What interest do post office savings schemes pay?"]
    for n in ("28 December 2026", "PPF at 7.1%", "8.2%", "NSC at 7.7%", "KVP at 7.5%", "4%", "6.7% compounded quarterly", "7.4% paid monthly",
              "6.9% to 7.5%", "115 months", "9 years and 7 months"):
        assert n in row, n
    page = json.dumps(_concept("B90"), ensure_ascii=False)                # the source is listed in the page's sources
    assert 'href=\\"https://www.indiapost.gov.in/banking-services/savings\\"' in page and "last updated 28.12.2026" in page
    assert round(1.075 ** (115 / 12), 2) >= 1.99          # 7.5% a year compounded yearly roughly doubles in 115 months


def test_the_hallmark_row_follows_the_bis_brief():
    body, rows = _rows_of(_concept("B58"))
    row = rows["What is hallmarking of gold jewellery?"]
    for n in ("Bureau of Indian Standards", "1 July 2021", "six-digit alphanumeric HUID", "23 June 2021", "256 districts", "392 districts",
              "3 August 2026", "seven caratages", "2 grams"):
        assert n in row, n
    assert "bis.gov.in/wp-content/uploads/2020/12/brief-on-Hallmarking.pdf" in json.dumps(_concept("B58"), ensure_ascii=False)
    # the gold comparison row now says something about physical gold, for "is a gold ETF better than physical gold"
    cmp_ = rows["Compare gold ETFs, gold funds and sovereign gold bonds."]
    assert "Physical gold jewellery differs again" in cmp_ and cmp_.split(". ")[-1].startswith("What to watch")


def test_the_mark_to_market_row_uses_the_academy_example():
    row = _rows_of(_concept("B94"))[1]["What is mark to market in futures?"]
    for n in ("24,500", "24,620", "₹7,800", "24,410", "₹13,650", "24,450", "₹2,600", "₹3,250", "last half hour"):
        assert n in row, n
    assert (24620 - 24500) * 65 == 7800 and (24410 - 24620) * 65 == -13650 and (24450 - 24410) * 65 == 2600
    assert 7800 - 13650 + 2600 == (24450 - 24500) * 65 == -3250
    lesson = (Path(__file__).resolve().parents[1] / "finlit" / "data" / "fno_academy.json").read_text(encoding="utf-8")
    assert "Day 2 settles at 24,410: −210 × 65 = −₹13,650" in lesson


def test_the_worked_figures_add_up():
    rows = {**_rows_of(_concept("B90"))[1], **_rows_of(_concept("B91"))[1], **_rows_of(_concept("B98"))[1]}
    r = 0.12 / 12
    fv = lambda n: 5000 * ((1 + r) ** n - 1) / r * (1 + r)
    assert 1.75e7 < fv(360) < 1.77e7 and 4.9e6 < fv(240) < 5.1e6                              # ₹1.76 crore and about ₹50 lakh
    assert "₹1.76 crore" in rows["What difference does starting to invest earlier make?"]
    assert round(100000 * (1 + 0.07 / 4) ** 12) == 123144                                          # ₹23,144 compounded quarterly
    assert "₹23,144" in rows["What is the difference between a cumulative and a non-cumulative FD?"]
    units = sum(10000 / n for n in (100, 90, 80, 80, 90, 100))
    assert round(units * 100) == 67222 and "₹67,222" in rows["Does investing at an all-time high lose money?"]
    assert abs(500 / 75000 * 100 - 0.67) < 0.01 and 500 / 80000 * 100 == 0.625
    assert 12 / 800 * 100 == 1.5 and "₹150 a year on ₹10,000" in rows["How does an AMC earn from the expense ratio?"]


def test_wordings_moved_reworded_and_taken_out():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        kept = [a for a in r["alt"] if (r["home"], r["q"], a) not in MOVED_LATER]
        assert ws[:len(kept)] == kept and len(kept) >= 2 and 8 <= len(ws) <= 20, r["id"]
    for page, q, w, p2, q2 in SPEC["moved"]:
        where = [(p, k) for p, qs in asked.items() for k, ws in qs.items() if w in ws]
        assert where == [(p2, q2)], (w, where)
    for page, q, old, new in SPEC["reworded"]:
        assert all(old not in ws for qs in asked.values() for ws in qs.values()), old
        assert new in asked[page][q] or any(x[2] == new for x in SPEC["moved"]), new
    assert len(SPEC["taken_out"]) == 2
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
