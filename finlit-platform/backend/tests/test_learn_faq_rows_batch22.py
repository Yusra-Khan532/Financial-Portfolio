"""FAQ rows, batch 22 (the coordinator, 29 Dec 2026; written as batch 21 beside C2's, renamed so the two do not clash): 296 questions as a
first-time investor types them, over this session's pages (investing, funds, shares, orders, IPOs, demat and the tax B82 holds), were run
through FinLit AI's meaning search (finlit/ask/meaning.py); each whose best match was under 0.88, or was about something else, was read;
so were the coordinator's 13 questions of 29 Dec 2026 and two money-field gaps. The gaps are grouped in the texts file, each with the row
written for it or the reason none was. 39 rows answer them (the IPO lot and least amount, market hours and holidays, a forgotten broker
password, a stockbroker's registration, fund categories under SEBI's circular of 26 Feb 2026, ETFs and mutual funds, NAVs, tax on a loss,
how inflation is measured, India's trade gap, FD rates at smaller banks, gold and shares, a country's debt trap, the rupee and IT
companies, what weakens the rupee, why people invest in government bonds, and others). Each answers in its first sentence within 45 words,
leads Learn search for its own question, and for three other ways a member asks it is among the first three results;
test_learn_faq_rows_batch22_ask.py sends each through FinLit AI."""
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
TEXTS = Path(__file__).resolve().parents[2] / "docs" / "finlit-ai" / "faq-rows" / "batch-22.md"
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch22.json").read_text(encoding="utf-8"))
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\b(this page|here)\b|\b(see|shown|listed|mentioned|as) (above|below)\b|\b(above|below)\.", re.I)
CALL_WORDS = re.compile(r"over-?valued|under-?valued|fairly valued|attractively valued", re.I)

# the concept rows, as the form test reads every batch's rows
ROWS = [
    ("BHB-002", "B93", "How much money is needed to apply for an IPO?"),
    ("BHB-003", "B93", "Why do some IPOs open far above their issue price?"),
    ("BHB-004", "B93", "Why didn't my dividend arrive in my bank account?"),
    ("BHB-005", "B93", "Why are small company shares on the SME platform riskier?"),
    ("BHB-006", "B93", "What happens to shareholders if a company goes bankrupt?"),
    ("BHB-007", "B98", "When is the Indian share market open for trading?"),
    ("BHB-008", "B98", "Can I trade shares on a Saturday or a market holiday?"),
    ("BHB-009", "B98", "What do I do if I forget my broker app's password?"),
    ("BHB-011", "B98", "Who gets a person's shares after they die?"),
    ("BHB-012", "B98", "Why does a share's price on a website differ from my broker's app?"),
    ("BHB-013", "B98", "Why can't I get out of a share that is stuck falling every day?"),
    ("BHB-014", "B98", "How do I check a stockbroker's registration?"),
    ("BHB-015", "B98", "What is the margin trading facility (MTF), and what is a margin call?"),
    ("BHB-016", "B91", "What are multi cap and flexi cap funds?"),
    ("BHB-017", "B91", "What do large cap, mid cap and smaller company mutual funds invest in?"),
    ("BHB-018", "B91", "What is a balanced advantage fund?"),
    ("BHB-019", "B91", "How are ETFs different from mutual funds?"),
    ("BHB-020", "B91", "Why is my fund's NAV different from another fund's NAV?"),
    ("BHB-021", "B91", "What is an international fund?"),
    ("BHB-022", "B91", "Can I top up or step up a systematic investment plan?"),
    ("BHB-023", "B91", "Does a fund's size matter?"),
    ("BHB-024", "B91", "What do alpha, beta and standard deviation say about a fund?"),
    ("BHB-025", "B91", "What is an NFO in mutual funds?"),
    ("BHB-026", "B91", "How do I see all my mutual funds in one place?"),
    ("BHB-027", "B91", "Can a diversified mutual fund become worthless?"),
    ("BHB-028", "B82", "Is tax due on shares sold at a loss?"),
    ("BHB-029", "B82", "How are units from a systematic investment plan taxed?"),
    ("BHB-030", "B99", "What is the safest investment in India?"),
    ("BHB-031", "B99", "Is it better to repay a loan or invest the money?"),
    ("BHB-032", "B99", "How do I plan for a goal like retirement or a child's education?"),
    ("BHB-033", "B99", "What is averaging down, and what are its risks?"),
    ("BHB-034", "B90", "How is inflation measured in India?"),
    ("BHB-035", "B72", "Does India export more than it imports?"),
    ("BHB-036", "B49", "Why do smaller banks often pay higher FD rates?"),
    ("BHB-037", "B58", "Why do gold and shares often move differently?"),
    ("BHB-038", "B72", "What is a debt trap for a country?"),
    ("BHB-039", "B85", "What does a weak rupee do to IT companies?"),
    ("BHB-040", "B87", "What drags the rupee down?"),
    ("BHB-041", "B92", "Why do people invest in government bonds?"),
]
SOURCES = {"BHB-016": ["5764/2026"], "BHB-017": ["5764/2026"], "BHB-018": ["5764/2026"], "BHB-034": ["/learn/economy/cpi-inflation"],
           "BHB-035": ["/learn/economy/trade", "13 Nov 2026"]}
# wordings added to older rows (and to C2's BCO-031, which answers BHB-001's dropped question); each passes the wording check
ADDED = [
    ("B92", "Can I lose money in a debt fund?", "What happens to a debt fund when interest rates rise?"),
    ("B98", "What are the annual charges on a demat account?", "Why does my broker charge an annual fee?"),
    ("B58", "What is the FPI framework, and what are the investment limits per investor?", "What is the limit on a foreign investor's stake in a listed company?"),
    ("B43", "How can I buy government bonds through RBI Retail Direct?", "What is the minimum to invest in RBI Retail Direct?"),
    # BHB-001's wordings, in place of three near-copies on C2's row (the coordinator: one row on this subject, C2's)
    ("B100", "Why do some companies never pay dividends?", "Why do young companies pay no dividend?"),
    ("B100", "Why do some companies never pay dividends?", "Why would a profitable company skip its dividend?"),
    ("B100", "Why do some companies never pay dividends?", "Do all companies pay dividends?"),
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
    assert [(r["id"], r["home"], r["q"]) for r in SPEC["rows"]] == ROWS and len(ROWS) == 39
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


def test_the_sources_are_listed_on_each_page():
    for rid, needles in SOURCES.items():
        home = next(r["home"] for r in SPEC["rows"] if r["id"] == rid)
        src = next(s for s in _concept(home)["sections"] if s["key"] == "src")["body_html"]
        for n in needles:
            assert n in src, (rid, n)


def test_what_finlit_does_not_hold_is_named_exactly():
    r = next(r for r in SPEC["rows"] if r["id"] == "BHB-028")
    row = _rows_of(_concept(r["home"]))[1][r["q"]]
    assert "held nowhere on FinLit" in row and "FinLit holds no" not in row


def test_each_row_has_its_asked_as_wordings():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for r in SPEC["rows"]:
        ws = asked[r["home"]][r["q"]]
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert ws[:3] == r["alt"] and 8 <= len(ws) <= 20, r["id"]


def test_the_added_wordings_are_in_asked_as():
    asked = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
    for page, q, w in ADDED:
        # 8 to 20 since batch 26 (the coordinator, 30 Dec 2026: more beginner wordings per row raised right answers in a fresh 100)
        assert w in asked[page][q] and 8 <= len(asked[page][q]) <= 20, (page, q)


def test_the_texts_file_lists_every_row_every_gap_and_the_routing_cases():
    t = TEXTS.read_text(encoding="utf-8")
    for r in SPEC["rows"]:
        assert f"### {r['id']}: {r['q']}" in t and "Also asked as: " + " / ".join(r["alt"]) in t, r["id"]
    for g in SPEC["gaps"]:
        assert f"- {g['row'] or 'no row'}: " + "; ".join(f'"{q}"' for q in g["qs"]) in t, g["qs"][0]
    assert "## Routing cases for WRITER" in t


@pg
async def test_each_question_and_its_other_wordings_find_the_row(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for r in SPEC["rows"]:
            for i, q in enumerate([r["q"]] + r["alt"]):
                top = await search.search(conn, q, "free", limit=6)
                pos = [k for k, p in enumerate(top) if p["doc_id"] == r["home"] and html.unescape(p["heading"]) == r["q"]]
                assert pos and pos[0] <= (0 if i == 0 else 2), (r["id"], q, [p["piece"] for p in top])
