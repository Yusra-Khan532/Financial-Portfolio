"""OWN-AI (A12b's analysis of ai-h2h-check run 6, #873, 22 Dec 2026): with no model, an industry question read 3 pieces of the industry's doc
(2 at most from a section) and never its sub-industries' docs, so figures the docs hold never reached the answer: steel's risks (M6-22),
five years of IT margins (M6-09, in a sub-industry's doc), the electric share of two-wheelers (M6-17, likewise), the banks' dates ahead (M6-29).
The question's topic names a section; that section's lead line is read from every doc the question names, as the member's plan shows it."""
from __future__ import annotations

import json
import time

import pytest

from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

from finlit.ask import ladder
from finlit.learn import loader

STEEL = "What are the key risks for India's steel industry, and which companies are most exposed to each?"
EV = "What is the electric vehicle share of two-wheeler sales in India, and which listed companies lead it?"
IT = "How do Indian IT companies earn money, and what are their margins over the last five years?"
FERROUS = "/learn/sectors/metals-mining/ferrous-metals"


def _doc(name, link, *sections, as_of="2026-12-18"):
    return {"found": True, "doc": name, "link": link, "as_of": as_of, "sections": [
        {"key": k, "section": t, "answer_line": lead, "link": f"{link}#{k}", **({"not_read": "locked for this plan"} if locked else {})}
        for k, t, lead, locked in sections]}


STEEL_DOC = _doc("Ferrous Metals", FERROUS,
                 ("key", "Key highlights", "36 listed ferrous metals companies are worth ₹8,46,117 Cr.", False),
                 ("risk", "Risks and who is most exposed", "Imports (+65.8% in October 2026), the EU carbon charge and slower output are the main risks.",
                  False),
                 ("peer", "Scale and peers", "JSW Steel and Tata Steel hold 38.0% and 23.9% of the industry's value.", True))
GENERIC = [{"doc": "Ferrous Metals", "heading": "The industry today", "text": "Steel is made in blast furnaces and electric furnaces.",
            "cite": "FinLit Learn: Ferrous Metals › The industry today · 18 Dec 2026", "link": FERROUS + "#overview"}]


class GW:
    def __init__(self, docs=None, pieces=None):
        self.calls, self.docs, self.pieces = [], docs or {}, pieces if pieces is not None else GENERIC

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        if path == "/api/learn/ai":
            return self.docs.get((params or {}).get("id"), {"found": False})
        return {"pieces": self.pieces}


# ------------------------------------------------------------------------------------------------ pure
@pytest.mark.parametrize("q, keys", [
    (STEEL, ["risk", "peer", "cos"]),
    (IT, ["profit", "money"]),
    ("Which RBI rules changed in 2026 for banks?", ["policy", "pol"]),
    ("What should an investor watch in the next three months for the banking industry: which data releases and dates?", ["watch", "ind"]),
    ("What is P/E?", ["val"]),
    ("Tell me about the cement industry", []),
])
def test_the_questions_topic_names_its_sections(q, keys):
    assert ladder.section_topics(q) == keys


def test_the_docs_read_are_the_sub_industries_named_then_the_industry_then_a_small_industrys_sub_industries():
    assert ladder.sub_docs(EV, ladder.industry_doc(EV)) == ["/learn/sectors/automobile-and-auto-components/automobiles/2-3-wheelers",
                                                            "/learn/sectors/automobile-and-auto-components/automobiles"]
    it = ladder.sub_docs(IT, ladder.industry_doc(IT))
    assert it[0] == "/learn/sectors/information-technology/it-software" and \
        "/learn/sectors/information-technology/it-software/computers-software-consulting" in it and len(it) == 3
    assert ladder.sub_docs(STEEL, ladder.industry_doc(STEEL)) == [FERROUS]            # four sub-industries, none named: the industry alone
    paints = "Which companies in the paints industry gained or lost market share over the last two years?"
    assert ladder.sub_docs(paints, ladder.industry_doc(paints)) == ["/learn/sectors/consumer-durables/consumer-durables/paints"]


def test_a_sections_lead_becomes_a_cited_line_and_a_locked_one_says_the_page_opens_it_on_a_paid_plan():
    got = ladder.section_pieces([STEEL_DOC], ["risk", "peer"], STEEL)
    assert [p["heading"] for p in got] == ["Risks and who is most exposed", "Scale and peers"]
    assert got[0]["text"].startswith("Ferrous Metals, risks and who is most exposed: Imports (+65.8% in October 2026)")    # its subject first
    assert ladder.LOCKED_NOTE not in got[0]["text"]
    assert got[0]["cite"] == "FinLit Learn: Ferrous Metals › Risks and who is most exposed · 2026-12-18" and got[0]["link"] == FERROUS + "#risk"
    assert got[1]["text"].endswith(ladder.LOCKED_NOTE)                    # the page shows this line to every plan; the rest opens on a paid plan
    assert len(ladder.section_pieces([STEEL_DOC] * 3, ["key", "risk", "peer"], STEEL)) == 3              # one line per lead, however often read
    exports = _doc("Specialty Chemicals", "/learn/x", ("policy", "Policy", "India exported ₹20,895 Cr of dyes and pigments in FY25.", False))
    assert ladder.section_pieces([exports], [], "How big is India's specialty chemicals export market?")[0]["heading"] == "Policy"


# ------------------------------------------------------------------------------------------------ the ladder, with no model
async def test_with_no_model_the_steel_risks_question_answers_from_the_risks_section_first_and_never_sends_the_question():
    gw = GW({FERROUS: STEEL_DOC})
    got = await ladder.no_model(gw, STEEL, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "offTopic" not in got
    text = got["text"]
    assert text.index("Imports (+65.8% in October 2026)") < text.index("JSW Steel and Tata Steel")
    assert "(FinLit Learn: Ferrous Metals › Risks and who is most exposed · 2026-12-18, finlitventures.com" + FERROUS + "#risk)" in text
    assert "blast furnaces" not in text                       # the open search's nearest piece is not added beside the sections that answer
    ai = [p for path, p in gw.calls if path == "/api/learn/ai"]
    assert ai == [{"id": FERROUS, "q": ""}]                   # the question is never sent with the read (the docs' log would keep it)


async def test_a_question_with_no_topic_or_with_a_company_named_reads_as_before():
    gw = GW({FERROUS: STEEL_DOC})
    await ladder._quick_reads(gw, "Tell me about the steel industry", [], until=time.monotonic() + 5)
    assert not [c for c in gw.calls if c[0] == "/api/learn/ai"]
    gw = GW({FERROUS: STEEL_DOC})
    await ladder._quick_reads(gw, "What are the risks for Tata Steel in the steel industry?", ["TATASTEEL"], until=time.monotonic() + 5)
    assert not [c for c in gw.calls if c[0] == "/api/learn/ai"]


async def test_sections_with_nothing_to_say_leave_the_open_search_as_it_was():
    gw = GW({FERROUS: {"found": True, "doc": "Ferrous Metals", "sections": []}})
    reads = await ladder._quick_reads(gw, STEEL, [], until=time.monotonic() + 5)
    assert [json.loads(t)["data"].get("sections") for n, a, t in reads if n == "search_documents"] == [None]


# ------------------------------------------------------------------------------------------------ the whole route, as members
@pg
async def test_a_gold_member_reads_the_paid_risks_section_and_a_free_member_its_line_with_the_plan_named(app, ingested):  # noqa: F811
    await loader.sync(app.state.store.pool)
    texts = {}
    for plan in ("gold", "free"):
        m = await signed_in(app, f"sections-{plan}@example.com", plan=plan)
        r, ev = await ask(m, STEEL)
        texts[plan] = "".join(d["text"] for e, d in ev if e == "text")
        assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", texts[plan][:400]
    for plan, t in texts.items():
        line = next((x for x in t.splitlines() if "(FinLit Learn: Ferrous Metals › " in x and "#risk)" in x), "")
        assert line, (plan, t[:1500])
        assert (ladder.LOCKED_NOTE in line) is (plan == "free"), (plan, line)


def test_a_measure_no_section_carries_is_named_first_never_answered_by_another_figure():
    # #873 M6-14 and M6-15: the pharma docs hold no US FDA warning letter of 2026 and no PLI line; the sections read carry other figures
    # (exports, tariffs), so the reply says first that FinLit holds nothing on the measure asked, and an import alert is not an import
    q = "Which Indian pharma companies received USFDA warning letters or import alerts in 2026?"
    assert "demand" not in ladder.section_topics(q)
    assert ladder.unheld(q, ["- Pharma exports reached $18.89 bn in Apr–Oct 2026."]) == ladder.UNHELD.format(what="US FDA warning letters or import alerts")
    pli = "What does the PLI scheme give to pharmaceuticals and to automobiles, and which companies were selected?"
    assert ladder.unheld(pli, ["- The US tariff of 100% on patented medicines from 2 Apr 2026 exempts generics."]) == \
        ladder.UNHELD.format(what="the PLI scheme")
    assert ladder.unheld(pli, ["- The ₹6,322 Cr PLI scheme for speciality steel."]) is None


# ------------------------------------------------------------------------------------------------ B7's dry run (23 Dec 2026): M6-01
M6_01 = "How concentrated is India's cement industry? What share of capacity do the top five companies hold?"
CEMENT = "/learn/sectors/construction-materials/cement-cement-products"
CEMENT_DOC = _doc("Cement & Cement Products", CEMENT,
                  ("risk", "Risks and who is most exposed", "ACC's kiln fuel cost rose; fuel, new capacity, slower building and debt are the main risks.",
                   False))
CEMENT_FAQ = [{"doc": "Cement & Cement Products", "heading": "How concentrated is the cement industry?",
               "text": "Very. The 46 listed cement companies are worth ₹6,80,330 Cr together; the largest five hold 71% of the industry's capacity.",
               "cite": "FinLit Learn: Cement & Cement Products › Questions people ask › How concentrated is the cement industry? · 17 Dec 2026",
               "link": CEMENT + "#faq"}]


async def test_m6_01_a_section_picked_only_by_a_word_never_pushes_out_the_on_topic_answer_that_leads():
    gw = GW({CEMENT: CEMENT_DOC}, pieces=CEMENT_FAQ)
    got = await ladder.no_model(gw, M6_01, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"]
    facts = [x for x in got["text"].splitlines() if x.startswith("- ")]
    # the coordinator (28 Dec 2026, point 4, approved): "Very concentrated: ..." from the row's own words, not a bare "Very."
    assert "Very concentrated: the 46 listed cement companies" in facts[0], got["text"]     # the first line answers the question asked
    assert any("new capacity, slower building" in x for x in facts[1:])                      # the section the word picked follows


async def test_a_section_the_topic_names_still_answers_in_place_of_the_open_search():
    gw = GW({FERROUS: STEEL_DOC}, pieces=[dict(GENERIC[0], text="Steel risks: imports and blast furnaces.")])
    got = await ladder.no_model(gw, STEEL, intro=ladder.DATA_INTRO_NO_MODEL)
    assert "blast furnaces" not in got["text"] and got["text"].index("Imports (+65.8%") > 0
