"""FAQ rows, batch 21 (the coordinator, 29 Dec 2026): companies, accounts, sectors and derivatives. 301 questions as a first-time investor types
them, in small letters, on company debt and health, profit and cash, dividends, results, statements, ratios and valuation, governance, sectors
and futures and options. Each was scored with FinLit AI's question-meaning search (finlit/ask/meaning.py, bge-small over FinLit's own rows,
their asked_as wordings and the Glossary) and every one whose best row was under 0.88 or about something else was read; they are in four
groups in the texts file. The 40 rows written answer the not-held kinds (how much debt a company has and whether its profit covers its
interest, the warning signs of a weak company, profit up and cash down, why some companies pay no dividends or high ones, an option buyer's
and seller's risk, losses beyond the margin on futures, why most traders lose in F&O, time decay, options in a scare, hedging shares, how a
sector is doing and what it depends on, what makes results good or bad, one-time gains, how the statements link, a high ROE from borrowing,
governance, an auditor resigning, fixed costs and profit, value traps, negative cash flow, market value, a loan against shares, whether a dividend is owed, results-day moves, the risk in futures, rating agencies, face value, how a bank makes money, EBITDA and net profit, margin funding, what an auditor checks, US generics); each answers in its first sentence within 45 words, leads Learn
search for its own question, and for three other ways a member asks it is among the first three results; five older wordings the new rows
answer more nearly moved to them (MOVES); test_learn_faq_rows_batch21_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-21.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch21.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BCO-001", "B100", "How do I find out how much a company owes its lenders?"),
    ("BCO-008", "B100", "How do I know if a company's profit covers its interest cost?"),
    ("BCO-005", "B78", "Is a company with no debt always better?"),
    ("BCO-011", "B100", "What are the warning signs of a weak company?"),
    ("BCO-013", "B100", "How can I tell if a company's profits are not real?"),
    ("BCO-022", "B100", "Why can a company's profit rise while its cash falls?"),
    ("BCO-031", "B100", "Why do some companies never pay dividends?"),
    ("BCO-035", "B100", "Why do some companies pay high dividends?"),
    ("BCO-041", "B94", "Can an option buyer lose the whole premium?"),
    ("BCO-043", "B61", "What is the risk for an option seller?"),
    ("BCO-042", "B94", "Can losses on a futures trade exceed the margin paid?"),
    ("BCO-044", "B61", "Why do most individual traders lose money in F&O?"),
    ("BCO-054", "B94", "Why does an option lose value every day?"),
    ("BCO-062", "B61", "Why do options get more expensive when the market is scared?"),
    ("BCO-065", "B94", "How can a put option or futures protect shares I own?"),
    ("BCO-067", "B94", "How is profit or loss on a futures contract worked out?"),
    ("BCO-071", "B64", "How do I see how a sector is doing?"),
    ("BCO-073", "B64", "What does a sector's business depend on?"),
    ("BCO-091", "B100", "What makes a company's quarterly results good or bad?"),
    ("BCO-098", "B100", "Why do raw material prices change a company's margins?"),
    ("BCO-102", "B100", "Why do one-time gains matter when reading results?"),
    ("BCO-114", "B100", "How are the balance sheet, profit and loss account and cash flow statement linked?"),
    ("BCO-135", "B78", "Why can borrowing or buybacks make a company's ROE look high?"),
    ("BCO-156", "B46", "What is corporate governance, and why does it matter to shareholders?"),
    ("BCO-016", "B46", "Why does it matter when a company's auditor resigns?"),
    ("BCO-191", "B78", "Why does a company's profit rise and fall faster than its sales?"),
    ("BCO-223", "B100", "What is a value trap?"),
    ("BCO-302", "B100", "What does negative cash flow mean for a company?"),
    ("BCO-303", "B100", "How is a company's market value worked out?"),
    ("BCO-304", "B94", "Can I take a loan against shares I own?"),
    ("BCO-305", "B100", "Can a company refuse to pay a dividend?"),
    ("BCO-306", "B100", "Why do shares jump or fall on results day?"),
    ("BCO-308", "B94", "What is the risk in futures trading?"),
    ("BCO-309", "B46", "What does a credit rating agency do?"),
    ("BCO-311", "B100", "What is face value, and why does it differ from the share price?"),
    ("BCO-312", "B78", "How does a bank make money?"),
    ("BCO-313", "B100", "How is EBITDA different from net profit?"),
    ("BCO-314", "B94", "What is margin funding when purchasing shares?"),
    ("BCO-315", "B46", "What does a company's auditor check, and can it catch fraud?"),
    ("BCO-316", "B65", "How do pharma companies earn from US generics?"),
]
SOURCES = {"BCO-073": ["FinLit: macro outlook by sector"], "BCO-044": ["PR No.50/2026"], "BCO-043": ["PR No.50/2026"], "BCO-041": ["Trading Behaviour of Individual Traders"]}
COUNTS = {"held_reached": 149, "held_not_reached": 42, "not_held_written": 97, "not_held_left_out": 28}
MOVES = [
    ("B46", "What governance red flags matter most for Indian companies?", "Are sudden auditor resignations a red flag?", "BCO-016"),
    ("B78", "Why can two companies with the same ROE be very different?", "Why is ROE driven by leverage riskier?", "BCO-135"),
    ("B94", "What do delta, gamma, theta and vega tell me about an option?", "How does theta affect an option's price each day?", "BCO-054"),
    ("B100", "Does a high dividend yield make a share a sound purchase?", "Can a company keep paying a high dividend?", "BCO-035"),
    ("B100", "Does a high dividend yield make a share a sound purchase?", "Does a high dividend mean a strong company?", "BCO-035"),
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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 40
    groups = SPEC["groups"]
    assert [g[0] for g in groups] == list(range(1, 317)) and len({g[1].lower() for g in groups}) == 316
    assert {k: sum(g[2] == k for g in groups) for k in COUNTS} == COUNTS
    # each written question names the row that answers it, and every row answers its own question number at least
    ids = {r["id"] for r in SPEC["rows"]}
    written = [g for g in groups if g[2] == "not_held_written"]
    assert {g[3] for g in written} == ids and all(f"BCO-{g[0]:03d}" in ids or g[3] in ids for g in written)
    assert all(f"BCO-{n:03d}" in {g[3] for g in written if g[0] == n} for n in (int(i[4:]) for i in ids))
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
        assert wording not in asked[page][old] and 8 <= len(asked[page][old]) <= 12, (page, old)
        assert wording in asked[byid[rid]["home"]][byid[rid]["q"]], (rid, wording)


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 12, r["id"]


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
