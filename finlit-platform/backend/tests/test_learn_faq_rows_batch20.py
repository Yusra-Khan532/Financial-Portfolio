"""FAQ rows, batch 20 (the coordinator, 29 Dec 2026): 160 questions as a first-time investor types them, twenty in each of eight areas
(investing, funds, shares, tax, gold, bonds, banks, sectors), none from the question bank or an earlier list. Each was checked against the
rows, their asked_as wordings, the pack and the Glossary, by scripts/asked_as_check.py's model and by reading the nearest hit, and put in one
of four groups in the texts file. 18 rows answer the not-held kinds (whether a share is costly or cheap, all savings in one fund,
a fund falling while the market rises, why a company splits its shares, gold in wars and scares, how long money stays in shares, charges on a
purchase, losing money in a debt fund, bad loans and a bank's profit and capital, and others; how much money is needed to start is held on B99 and B91). A 19th row, BHA-161, answers
the coordinator's own question on how a share's closing price is decided. Each answers
in its first sentence within 45 words, leads Learn search for its own question, and for three other ways a member asks it is among the first
three results; test_learn_faq_rows_batch20_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-20.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch20.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BHA-003", "B91", "Is it risky to put all my savings in one mutual fund?"),
    ("BHA-004", "B99", "How long should money stay in shares?"),
    ("BHA-009", "B98", "Why do share prices fall on bad news?"),
    ("BHA-015", "B99", "Why don't past returns show what future returns will be?"),
    ("BHA-021", "B91", "Why is my mutual fund falling when the market is rising?"),
    ("BHA-027", "B91", "Why does my SIP show a loss?"),
    ("BHA-041", "B77", "How do I tell if a share is costly or cheap?"),
    ("BHA-044", "B77", "How do I tell if a share is costly compared with others in its sector?"),
    ("BHA-045", "B93", "Why does a company split its shares?"),
    ("BHA-047", "B98", "What charges are added when purchasing shares?"),
    ("BHA-081", "B58", "Why does gold rise during wars and scares?"),
    ("BHA-101", "B92", "Can I lose money in a debt fund?"),
    ("BHA-103", "B92", "Are bonds safer than shares?"),
    ("BHA-121", "B49", "Why do bad loans hurt a bank's profit and capital?"),
    ("BHA-141", "B85", "Why do IT company shares fall when the US economy slows?"),
    ("BHA-142", "B80", "Why do crude oil prices matter for Indian companies?"),
    ("BHA-149", "B85", "Why do FMCG shares have higher P/Es than other shares?"),
    ("BHA-158", "B85", "Why do defence company shares rise on government orders?"),
    ("BHA-161", "B98", "What is the closing auction, and how does it set a share's closing price?"),
]
SOURCES = {"BHA-161": ["2765/2026", "23843/2026"]}
COUNTS = {"held_reached": 45, "held_not_reached": 49, "not_held_written": 38, "not_held_left_out": 28}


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


EXTRA = {"BHA-161"}   # the coordinator's own question (how a share's closing price is decided), outside the 160


def test_the_concept_rows_are_the_spec_rows_and_the_groups_add_up():
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 19
    groups = SPEC["groups"]
    assert [g[0] for g in groups] == list(range(1, 161)) and len({g[1].lower() for g in groups}) == 160
    assert {k: sum(g[2] == k for g in groups) for k in COUNTS} == COUNTS
    # each written question names the row that answers it, and every row answers its own question number at least
    ids = {r["id"] for r in SPEC["rows"]} - EXTRA
    written = [g for g in groups if g[2] == "not_held_written"]
    assert {g[3] for g in written} == ids and all(f"BHA-{g[0]:03d}" in ids or g[3] in ids for g in written)
    assert all(f"BHA-{n:03d}" in {g[3] for g in written if g[0] == n} for n in (int(i[4:]) for i in ids))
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


def test_what_finlit_does_not_hold_is_named_exactly():
    rows = {r["id"]: _rows_of(_concept(r["home"]))[1][r["q"]] for r in SPEC["rows"]}
    for rid in ("BHA-047", "BHA-081"):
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


def test_older_text_follows_sebis_october_2026_circular():
    """SEBI's circular of 15 Oct 2026 (in force from 7 Dec 2026): equity derivatives trade to 3:45 pm, expiring index contracts to 3:30 pm
    on their expiry day (paras 4.2.4, 4.2.5), and expiring contracts settle on volume-weighted prices of the last 30 minutes of continuous
    trading (para 4.9.1). B94's TRD-23 and the F&O Academy follow it."""
    d = _concept("B94")
    _, rows = _rows_of(d)
    row = rows["How do US options and futures trading hours and settlement differ from India's?"]
    assert "9:15 am to 3:45 pm IST" in row and "close at 3:30 pm on their expiry day" in row and "15:30" not in row
    assert "23843/2026" in next(s for s in d["sections"] if s["key"] == "src")["body_html"]
    academy = (Path(__file__).resolve().parents[1] / "finlit/data/fno_academy.json").read_text(encoding="utf-8")
    assert "9:15 am to 3:45 pm IST" in academy and "15:30" not in academy and "closing value of the index" not in academy
    assert "last 30 minutes of continuous trading in the cash market" in academy
