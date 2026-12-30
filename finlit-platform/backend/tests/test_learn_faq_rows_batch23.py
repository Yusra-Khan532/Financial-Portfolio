"""FAQ rows, batch 23 (the coordinator, 29 Dec 2026): companies, accounts, sectors and derivatives, the kinds pass. For each of six
fields (accounts and company health, ratios and valuation, results, governance, sectors, futures and options) about 30 questions a first-time
investor asks, by kind (what is, how does it work, what happens if, who decides, how is X different from Y, how much, how long, is it safe),
159 in all. Each was scored with FinLit AI's question-meaning search over the rows, their asked_as wordings and the Glossary, and every one
under 0.88 or about something else was read; they are in four groups in the texts file. The 28 rows written answer the not-held kinds
(negative net worth, revenue and profit, when results are due, a loss-making company's runway, how a company raises money, capex and opex,
a big cash reserve, P/E when profits fall, ROE and ROA, valuation when growth slows, how analysts value a share, EPS and dividend, value with
no profit, earnings calls, operating and net profit, who decides a company's sector, the cement, real estate, electricity, telecom, FMCG
and metal businesses, the other side of a futures contract, how long a contract lasts, an option's premium, market share, asset-light
businesses and straddles); each answers in its first sentence within 45 words, leads Learn search for its own question, and for three other
ways a member asks it is among the first three results; test_learn_faq_rows_batch23_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-23.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch23.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BCP-009", "B100", "What does negative net worth mean for a company?"),
    ("BCP-005", "B100", "What is the difference between revenue and profit?"),
    ("BCP-062", "B100", "How often do listed companies publish their results?"),
    ("BCP-015", "B100", "How long can a loss-making company survive?"),
    ("BCP-026", "B100", "How does a company raise money to grow?"),
    ("BCP-020", "B100", "What is the difference between capital expenditure and operating expenditure?"),
    ("BCP-030", "B78", "Is a big cash reserve good for a company?"),
    ("BCP-033", "B100", "What happens to a P/E when profits fall?"),
    ("BCP-042", "B78", "How do ROE and ROA compare?"),
    ("BCP-047", "B100", "Why does a share's valuation fall when growth slows?"),
    ("BCP-052", "B100", "How do analysts work out what a share is worth?"),
    ("BCP-058", "B100", "What is the difference between EPS and dividend per share?"),
    ("BCP-060", "B70", "Why are some loss-making companies valued so highly?"),
    ("BCP-070", "B100", "What is an earnings call, and why does management's commentary move shares?"),
    ("BCP-073", "B100", "Why is net profit smaller than operating profit?"),
    ("BCP-104", "B64", "Who decides which sector a company is in?"),
    ("BCP-110", "B64", "What drives the cement sector?"),
    ("BCP-112", "B64", "What drives real estate companies' business?"),
    ("BCP-113", "B64", "What drives electricity companies' business?"),
    ("BCP-114", "B64", "What drives telecom companies' business?"),
    ("BCP-116", "B64", "What affects FMCG companies' sales?"),
    ("BCP-121", "B64", "What drives metal companies' profits?"),
    ("BCP-132", "B94", "Who is on the other side of a futures contract?"),
    ("BCP-135", "B94", "How long does a futures or options contract last?"),
    ("BCP-145", "B94", "What is an option's premium made of?"),
    ("BCP-157", "B89", "What is market share, and why does it matter?"),
    ("BCP-158", "B78", "What is an asset-light business?"),
    ("BCP-159", "B61", "What is a straddle in options?"),
]
SOURCES = {"BCP-062": ["SEBI: SEBI (Listing Obligations and Disclosure Requirements) Regulations"], "BCP-110": ["FinLit: macro outlook by sector"], "BCP-112": ["FinLit: macro outlook by sector"], "BCP-113": ["FinLit: macro outlook by sector"], "BCP-114": ["FinLit: macro outlook by sector"], "BCP-116": ["FinLit: macro outlook by sector"], "BCP-121": ["FinLit: macro outlook by sector"], "BCP-157": ["FinLit company results"], "BCP-159": ["Black-Scholes"], "BCP-135": ["2025/76"]}
COUNTS = {"held_reached": 63, "held_not_reached": 46, "not_held_written": 41, "not_held_left_out": 9}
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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 28
    groups = SPEC["groups"]
    assert [g[0] for g in groups] == list(range(1, 160)) and len({g[1].lower() for g in groups}) == 159
    assert {k: sum(g[2] == k for g in groups) for k in COUNTS} == COUNTS
    # each written question names the row that answers it, and every row answers its own question number at least
    ids = {r["id"] for r in SPEC["rows"]}
    written = [g for g in groups if g[2] == "not_held_written"]
    assert {g[3] for g in written} == ids and all(f"BCP-{g[0]:03d}" in ids or g[3] in ids for g in written)
    assert all(f"BCP-{n:03d}" in {g[3] for g in written if g[0] == n} for n in (int(i[4:]) for i in ids))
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
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]   # 20 since 29 Dec 2026 (the coordinator: more wordings for every row)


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
