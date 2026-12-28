"""The coordinator's B and C (27 Dec 2026, after the 623 bank run): a closest pair about something else gets an honest first line naming
what isn't held, or the asked part; line one is never a page heading nor "Here is what FinLit holds on ..."; a second part left
unanswered is named. The pieces are the ones the bank run retrieved for each question (FinLit's own Learn text)."""
import json
import pathlib
import re

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G

BANK = json.loads((pathlib.Path(__file__).parent / "fixtures" / "answer_general" / "bank623_bc_pieces.json").read_text(encoding="utf-8"))


def _doc(qid):
    x = BANK[qid]
    return G.general(x["question"], x["pieces"], [])


def _line(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def _nothold(doc):
    return [b["text"] for b in doc["blocks"] if b["kind"] == "nothold"]


# ---- B: a closest pair about something else

def test_a_ranking_not_held_says_so_first_never_the_meaning_of_a_pair_about_another_question():
    doc = _doc("MFD-07")                    # the pair asks point-to-point against rolling returns; the member asks a ranking
    assert _line(doc) == "FinLit doesn't hold a ranking of flexi-cap funds by rolling returns."
    assert any(b["kind"] == "definition" for b in doc["blocks"])     # the meaning held still follows


def test_compare_the_x_of_names_the_x_as_not_held_never_what_a_payout_is_made_of():
    doc = _doc("ALT-02")
    assert _line(doc) == "FinLit doesn't hold the distribution yields of India's listed REITs."


def test_a_difference_asked_with_no_text_on_it_says_so_and_never_shows_one_sides_meaning_alone():
    doc = _doc("REG-06")
    assert _line(doc).startswith("FinLit doesn't hold a text on the difference between a SEBI-registered investment adviser and a research")
    assert "Securities and Exchange Board" not in D.to_text(doc)     # the SEBI definition is no side compared


def test_the_parts_of_a_list_not_held_join_line_one_when_it_fits():
    line = _line(_doc("REG-12"))
    assert line.startswith("Foreign ownership of insurers of up to 100% is allowed")
    assert re.search(r"; FinLit doesn't hold an answer for defence and banking\.$", line)
    assert len(line.split()) <= G.LINE_ONE


def test_a_size_shown_on_a_live_page_gives_the_page_never_a_false_not_held():
    line = _line(_doc("MFD-27"))
    assert line == ("The mutual fund industry's assets (AUM) and SIP flows each month, with the month before, are on FinLit's Mutual fund "
                    "insights page, kept up to date: finlitventures.com/funds/insights.")           # point 5: the subject named
    assert "doesn't hold" not in line


def test_figures_for_a_group_together_say_they_are_not_held_one_by_one():
    assert _line(_doc("M6-6")).endswith("these are for the public sector banks together, and FinLit doesn't hold them bank by bank here.")


@pytest.mark.parametrize("question", ["Which flexi-cap funds have beaten their benchmark?", "What are the largest ETFs in the world by assets?"])
def test_a_ranking_with_nothing_on_it_is_refused_but_never_where_a_ranking_is_said(question):
    assert G.refused(question)["blocks"][0]["text"].startswith("FinLit doesn't hold")
    led = [{"kind": "fact", "text": "Bank credit grew 19.3%, led by services at 24.3%.", "source": "FinLit Learn: Banks > Demand", "date": "1 Dec 2026"}]
    assert G.refused("Which sectors are getting the most new bank credit?", led) is None


# ---- C: line one's form

def test_a_page_heading_with_a_count_is_never_line_one():
    line = _line(_doc("BNK-01"))
    assert not line.startswith("Bank loans: 8 answers")
    assert line.startswith("Loans grew 19.3% against deposits at 16.4%")


@pytest.mark.parametrize("qid,start", [
    ("FIS-12", "Income tax slabs are unchanged for 2026-27"),            # the page's own first claim
    ("ALT-03", "A return of capital is what the Income-tax Act, 2025 calls"),
    ("FIS-14", "FinLit doesn't hold what changed at the last GST council meeting."),   # two parts: what isn't held leads
])
def test_here_is_what_finlit_holds_is_never_line_one(qid, start):
    line = _line(_doc(qid))
    assert not line.startswith("Here is what FinLit holds")
    assert line.startswith(start)


@pytest.mark.parametrize("qid,named", [
    ("CUR-17", "FinLit doesn't hold an answer to the other part asked."),          # "does it predict exchange rates": no one sentence holds it
    ("MKT-10", "FinLit doesn't hold an answer to the other part asked."),
    ("CTY-US-03", "FinLit doesn't hold an answer on how much of the index's return came from the Magnificent Seven."),
    ("CTY-JP-01", "FinLit doesn't hold an answer on why Japanese stocks rallied."),  # the first part asks why; no reason is given
])
def test_a_part_left_unanswered_is_named(qid, named):
    assert named in _nothold(_doc(qid))


def test_a_part_the_document_itself_shows_is_never_said_not_held():
    # the coordinator (28 Dec 2026, #2873 review, point 2, rule i): "France was weakest" is shown, so "which countries are weakest" is held
    doc = _doc("CTY-EU-01")
    assert "France was weakest" in D.to_text(doc)
    assert not any("which countries are weakest" in x for x in _nothold(doc))


def test_a_judged_part_needs_one_sentence_that_holds_it_never_its_words_scattered():
    q = "Is the euro area growing, and which countries are weakest?"
    scattered = "The euro area grew 0.4%. Countries report on their own dates. Spain was strong; the weakest data came late."
    held = "Germany and Italy are the weakest countries, with growth of 0.1%."
    assert not G._covered("which countries are weakest", q, scattered.replace("weakest data", "late data"))
    assert G._covered("which countries are weakest", q, held)


def test_a_reason_is_answered_by_a_reason_never_by_a_date():
    q = "Why did Japanese stocks rally, and what are the Tokyo Stock Exchange reforms?"
    later = G.later_part(q)
    assert G._why_unanswered(q, later, "The reforms apply since 31 Mar 2023.") == "FinLit doesn't hold an answer on why Japanese stocks rallied."
    assert G._why_unanswered(q, later, "Stocks rose on the back of the reforms.") == ""


# ---- A2 after the bank run: the part not held is named when the first part asks a figure

@pytest.mark.parametrize("question,named", [
    ("What is the Nifty's P/E now, and how does it compare with its 10-year average?", "FinLit doesn't hold an answer on what the Nifty's P/E is now."),
    ("How far is the Nifty from its all-time high?", "FinLit doesn't hold an answer on how far the Nifty is from its all-time high."),
    ("How large are India's foreign exchange reserves now?", "FinLit doesn't hold an answer on how large India's foreign exchange reserves are now."),
    ("What is the put-call ratio telling us about the Nifty?", ""),          # a reading asked: never turned into a broken sentence
    ("What is inflation?", ""),                                             # the meaning asked
    ("What is the real effective exchange rate (REER)?", ""),               # no figure word: the meaning shown is the answer
])
def test_a_figure_asked_of_a_held_term_is_named_as_not_held(question, named):
    assert G._figure_asked(question, "x", G.later_part(question)) == named


def test_a_series_not_read_stays_not_read_and_the_meaning_follows():
    # the coordinator (27 Dec 2026, 15:28, point 3): a definition never hides a failed read (CBK-01, CUR-07, ECO-01, ECO-05)
    doc = G.honest("What is the RBI repo rate now, and when did it last change?", [])
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "FinLit couldn't read Repo rate just now; ask again in a few minutes."
    assert doc["blocks"][1]["kind"] == "definition" and not any(b["kind"] == "nothold" for b in doc["blocks"])


@pytest.mark.parametrize("question,line", [
    ("How quickly do repo rate cuts reach home-loan and deposit rates?", "FinLit doesn't hold how quickly repo rate cuts reach home-loan and deposit rates."),
    ("How is crypto taxed in India (the flat tax and TDS)?", "FinLit doesn't hold how crypto is taxed in India (the flat tax and TDS)."),
    ("What do the related-party transaction rules require shareholders to approve?",
     "FinLit doesn't hold what the related-party transaction rules require shareholders to approve."),
    ('How much "dry powder" (unspent capital) do global PE funds hold?', 'FinLit doesn\'t hold how much "dry powder" (unspent capital) global PE funds hold.'),
    ("Should I invest in a REIT or buy a flat?", "FinLit doesn't say whether to invest in a REIT or buy a flat."),   # advice: described, never given
    # #2873 point B (28 Dec 2026): a Learn FAQ asks about the REER (Purchasing power parity), so never "doesn't hold" it: the plain sentence
    ("What is the real effective exchange rate (REER), and is the rupee overvalued?", "FinLit doesn't hold an answer to this question."),
    ("Where is the highest call and put open interest for this week's Nifty expiry?",
     "FinLit doesn't hold where the highest call and put open interest is for this week's Nifty expiry."),
    ("Which Nifty 500 companies saw promoter pledging rise by more than 5 percentage points in the latest quarter?",
     "FinLit doesn't hold which Nifty 500 companies saw promoter pledging rise in the latest quarter."),
])
def test_a_figure_or_judgement_asked_names_the_asked_part_first(question, line):
    # the coordinator (27 Dec 2026, 15:28, points 2 and 4): the meaning leads only when it is asked; the term must be the asked subject
    doc = G.honest(question, [])
    assert doc is not None and D.validate(doc) == [] and D.said(doc["blocks"][0]["text"], doc["cells"]) == line


@pytest.mark.parametrize("question,lead", [("What is Basel III, and why does it matter for banks?", "Basel III: "),
                                           ("What are the Basel III capital rules in plain words?", "Basel III: ")])
def test_a_meaning_asked_still_leads_with_the_meaning(question, lead):
    assert D.said(G.honest(question, [])["blocks"][0]["text"], {}).startswith(lead)


def test_the_word_pack_never_reaches_a_member():
    # the coordinator (27 Dec 2026, 15:28, point 6): XIM-14 "..., FinLit's pack records."
    doc = {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "x", "name": "x"}, "private": False, "cells": {},
           "blocks": [{"kind": "verdict", "text": "The 50% tariff ended from 7 Feb 2026 under an interim India–US trade deal, FinLit's pack records."}]}
    assert G.no_pack(doc)["blocks"][0]["text"] == "The 50% tariff ended from 7 Feb 2026 under an interim India–US trade deal."
    doc["blocks"].append({"kind": "scope", "text": "From the data pack."})
    assert G.no_pack(doc) is None


@pytest.mark.parametrize("question", ["Explain that to me like I am a beginner.", "Can you break this down?", "Tell me more about it."])
def test_a_back_reference_with_nothing_before_it_gets_no_honest_document(question):
    assert G.honest(question, []) is None


def test_explain_a_subject_still_gets_its_honest_document():
    assert G.honest("Explain the put-call ratio telling us about the Nifty.", []) is not None


def test_the_honest_reply_names_the_asked_part_when_it_has_no_subject():
    # smoke M5-Q9: the reply with the explained answers off names what was asked about, never only "this question"
    from finlit.ask import ladder
    q = "Which Nifty 500 companies saw promoter pledging rise by more than 5 percentage points in the latest quarter?"
    assert ladder._have_line(q) == "FinLit doesn't hold which Nifty 500 companies saw promoter pledging rise in the latest quarter."
    assert ladder._have_line("What is the outlook for cement?") == "FinLit doesn't hold an answer to this question."   # as before


@pytest.mark.parametrize("card,question,gives", [
    ({"kind": "define", "text": "DuPont analysis: A way of splitting return on equity ..."}, "What is the DuPont breakdown of ROE?", True),
    ({"kind": "terms", "text": "Fiscal deficit, Revenue deficit and Primary deficit, side by side from the FinLit Glossary. [FinLit Glossary]"},
     "What is the difference between fiscal deficit, revenue deficit and primary deficit?", True),
    ({"kind": "section", "text": "Key highlights: Banks (FinLit Learn, Full report)\n- ..."}, "How did the banking industry do?", True),
    ({"kind": "economy", "text": "What do inflation expectation surveys show?\n\n- ..."}, "What do inflation expectation surveys show?", True),
    ({"kind": "index_high", "text": "The Nifty 50 closed at 22,888.95 on 19 Oct 2026, 13.06% below ..."}, "How far is the Nifty from its 52-week high?", False),
    ({"kind": "concept", "text": "The EMI on a loan of ₹50,00,000 at 8.5% a year for 20 years is about ₹43,391 a month."}, "What is the EMI?", False),
    ({"kind": "compare", "text": "Both compare a futures price with today's price."}, "What is contango versus backwardation?", False),
])
def test_a_plain_card_gives_way_to_the_designed_answer_but_a_held_figure_stays(card, question, gives):
    # the coordinator (27 Dec 2026, 16:01): explain on, a designed answer wins over a plain card, except a card with a held figure asked
    assert G.card_gives_way(card, question) is gives


def test_the_meanings_side_by_side_and_a_meaning_with_figures_are_designed_documents():
    doc = G.honest("What is the difference between fiscal deficit, revenue deficit and primary deficit?", [])
    assert D.validate(doc) == [] and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Fiscal deficit: ")         # FIS-04
    assert [b["term"] for b in doc["blocks"] if b["kind"] == "definition"][-2:] == ["Revenue deficit", "Primary deficit"]
    assert doc["blocks"][-2] == {"kind": "nothold", "text": "FinLit holds no text comparing them."}
    doc = G.honest("What is the 50/30/20 budgeting rule?", [])                                                           # PFT-05
    assert D.validate(doc) == [] and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith(
        "50/30/20 budgeting rule: A simple way to split take-home pay: about 50% for needs")
    assert G.meanings_document("What is the difference between revenue, EBITDA, operating profit and net profit?") is not None   # EDU-02
    assert G.meanings_document("What is the outlook for cement?") is None


@pytest.mark.asyncio
async def test_this_year_or_last_year_is_never_asked_back_with_the_explained_answers_on(monkeypatch):
    # the coordinator (27 Dec 2026, 15:36, point 4): CMD-12, XIM-08, XIM-02, VCS-01, VCS-15, DEA-07: the words name the period
    from datetime import date
    from finlit.ask import clarify, companies

    async def none(*a, **k):
        return []
    monkeypatch.setattr(companies, "named_in", none)
    monkeypatch.setattr(clarify, "company_options", lambda *a, **k: none())
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    d = date(2026, 12, 18)
    for q in ("How has gold done this year?", "What was India's export growth last year?"):
        assert clarify.period(q, d) is not None                          # the choices themselves are unchanged (test_ask_actions_775)
        assert await clarify.ask_back(None, None, q, None, d) is None, q


def test_the_meanings_stand_in_for_a_reply_whose_lead_never_speaks_of_the_term():
    # the coordinator (27 Dec 2026, 15:36, point 5): BNK-19 opened on an Automobiles risk line for "Basel III"
    q = "What are the Basel III capital rules in plain words?"
    off = [{"role": "lead", "kind": "fact", "text": "Automobiles, risks: CAFE III fuel-use rules tighten from 1 Apr 2027."}]
    on = [{"role": "lead", "kind": "fact", "text": "Basel III sets how much capital banks must hold against their risky loans."}]
    doc = G.meanings_instead(q, off)
    assert doc is not None and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Basel III: ")
    assert G.meanings_instead(q, on) is None
    assert G.meanings_instead("What is the outlook for cement?", off) is None


def test_run_five_faults_the_meaning_asked_leads_and_no_broken_reported_line():
    # run 5 (27 Dec 2026): EDU-04 "What do the three ... show" asks the meaning; DEA-20 "What is a demerger, and ..." has its Glossary term;
    # FIS-03 never "how much is the government spending"; DEA-03's verb "packs" is no "pack"
    lead = lambda q: D.said(G.honest(q, [])["blocks"][0]["text"], {})            # noqa: E731
    assert lead("What do the three financial statements show, and how do they link?").startswith("Financial statements: ")
    assert lead("What is a demerger, and what happens to shareholders' cost of acquisition?").startswith("Demerger: ")
    assert "how much is the government" not in G.reported_line("How much is the government spending on capital expenditure?")
    doc = {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "x", "name": "x"}, "private": False, "cells": {},
           "blocks": [{"kind": "verdict", "text": "A bottler makes, packs and distributes drinks under a brand owner's licence."}]}
    assert G.no_pack(doc) == doc


def test_the_reported_line_only_where_nothing_found_speaks_of_the_subject():
    # the coordinator (27 Dec 2026, 16:33, point C), the two controls: MKT-07 (FinLit's index feed keeps the Nifty's P/E) and the cement
    # case (pages found); the reported line is sent only when no page found and no feed route speaks of the subject
    from finlit.ask import ladder
    q = "What is the Nifty's P/E now, and how does it compare with its 10-year average?"
    assert D.said(G.honest(q, [])["blocks"][0]["text"], {}) == "FinLit doesn't hold an answer to this question."      # the feed route
    ask = ladder.value_ask(q)
    lines = ladder.value_lines(ask, None, ladder._value_learn())
    assert lines[0].startswith("- The Nifty 50's P/E was 20.82 on 22 Dec 2026") and "not 10" in lines[0]               # what it holds leads; the reach in line one (run 6)
    page = [{"to": "/learn/sectors/materials/cement", "label": "FinLit Learn: Cement"}]
    q2 = "How quickly do repo rate cuts reach home-loan and deposit rates?"
    assert D.said(G.honest(q2, page)["blocks"][0]["text"], {}) == "FinLit doesn't hold an answer to this question."   # a page found
    assert D.said(G.honest(q2, [])["blocks"][0]["text"], {}).startswith("FinLit doesn't hold how quickly")          # nothing found
    assert ladder._have_line("What is the outlook for cement?") == "FinLit doesn't hold an answer to this question."


@pytest.mark.asyncio
async def test_the_nifty_pe_leads_from_the_feed_even_when_the_route_cannot_be_read(monkeypatch):
    # MKT-07 (the coordinator, 27 Dec 2026, 16:33, point A): the route failed, so the feed's reading as Learn records it, with its date
    from finlit.ask import ladder
    monkeypatch.setenv("ASK_EXPLAIN", "on")

    class GW:
        async def json(self, path, params=None, subject=""):
            raise RuntimeError("down")

        async def call(self, name, args=None, *a, **k):
            return {"text": "{}", "error": False}
    got = await ladder.no_model(GW(), "What is the Nifty's P/E now, and how does it compare with its 10-year average?",
                                intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and got["text"].startswith("The Nifty 50's P/E was 20.82 on 22 Dec 2026")   # no dash: the ruling of 19:18
    line_one = got["text"].split("\n")[0]
    assert "FinLit holds five years of this history, not 10, so no 10-year average is given." in line_one   # run 6: in line one


@pytest.mark.parametrize("q", ["Which sectors led and lagged this week?", "Which sectors are gaining relative strength against the Nifty?"])
def test_the_sector_questions_name_the_page_that_holds_them(q):
    # the coordinator (27 Dec 2026, 17:48, point 1): MKT-14 and MKT-16 are held on Sector Pulse's Sector Rotation view, never "not held"
    line = D.to_text(G.honest(q, [])).split("\n")[0]
    assert "Sector Rotation page (on the Gold and Platinum plans)" in line and "finlitventures.com/sectors/rotation" in line
    assert ("doesn't hold" not in line) if "led" in q else line.startswith("FinLit doesn't hold each sector's strength against the Nifty; ")


@pytest.mark.parametrize("raw,said", [
    ("- FinLit's market screen holds no current Gold figure: Not connected yet: this series needs a market-data key on the server (Twelve Data); "
     "nothing is guessed (finlitventures.com/world/markets).", "- FinLit has no current gold price (finlitventures.com/world/markets)."),
    ("- FinLit's market screen holds no current US 2-year yield figure: No figure stored yet; the world-markets job reads it every hour; nothing "
     "is guessed (finlitventures.com/world/markets).", "- FinLit has no current US 2-year yield (finlitventures.com/world/markets)."),
    ("- Rig counts: FinLit's calendar does not hold the weekly rig count; nothing is guessed.", "- Rig counts: FinLit's calendar does not hold the weekly rig count."),
    ("It may not be in the filings. Nothing is guessed. The nearest figures", "It may not be in the filings. The nearest figures"),
])
def test_no_bookkeeping_reaches_the_member(raw, said):
    # the coordinator (27 Dec 2026, 17:48, point 4): ALT-07, BND-03, CMD-11, CMD-06, ECO-16, NEW-12
    assert G.member_words(raw) == said
    for w in ("job reads", "on the server", "Twelve Data", "nothing is guessed", "Nothing is guessed"):
        assert w not in G.member_words(raw)


@pytest.mark.parametrize("q,line", [
    ("What does the RBI's Financial Stability Report say about bad loans?",
     "FinLit doesn't hold what the RBI's Financial Stability Report says about bad loans."),
    ("How much does India expect to raise from disinvestment this year?",
     "FinLit doesn't hold how much India expects to raise from disinvestment this year."),
    ("How long does Pidilite take to collect cash from customers (working-capital days)?",
     "FinLit doesn't hold how long Pidilite takes to collect cash from customers (working-capital days)."),
    ("What happens to global markets if the yen carry F trade unwinds?", "FinLit doesn't hold an answer to this question."),
    ("What do Korea's monthly exports say about E global trade?", "FinLit doesn't hold an answer to this question."),
    ("How is the US deficit projected to change over 10 years?", "FinLit doesn't hold an answer to this question."),
    # #2873 point B (28 Dec 2026): the Glossary (Option pool) or a Learn FAQ (MiFID II; the term premium in Bond arithmetic) holds something
    # on each, so never "doesn't hold" it: the plain sentence, with that page linked
    ("What is an ESOP pool, and how big should it be?", "FinLit doesn't hold an answer to this question."),
    ("What is MiFID II, and how does it affect research and costs in Europe?", "FinLit doesn't hold an answer to this question."),
    ("What is the term premium, and why does it matter now?", "FinLit doesn't hold an answer to this question."),
    ("What are the current interest rates on PPF, SCSS and Sukanya Samriddhi?",
     "FinLit doesn't hold the current interest rates on PPF, SCSS and Sukanya Samriddhi."),
])
def test_the_reported_line_is_clean_english_or_the_old_sentence(q, line):
    # the coordinator (27 Dec 2026, 17:48, point 2): verb agreement, or the old sentence when it can't be built cleanly; "What is X" unheld
    # is "an explanation of X"
    assert D.to_text(G.honest(q, [])).split("\n")[0] == line


def test_one_term_of_several_named_in_a_lead_is_no_comparison():
    # the coordinator (27 Dec 2026, 17:48, point 5): EDU-02's Arka Group line names EBITDA only; the four meanings side by side, as FIS-04
    q = "What is the difference between revenue, EBITDA, operating profit and net profit?"
    arka = [{"kind": "fact", "role": "lead", "doc": "Education",
             "text": "The unlisted Arka Group shows a school and college model: its combined EBITDA was ₹79.26 crore."}]
    doc = G.meanings_instead(q, arka)
    assert doc is not None and D.to_text(doc).startswith("Revenue (sales): ")
    assert "FinLit holds no text comparing them." in D.to_text(doc)



def test_the_faq_written_for_the_question_is_never_dropped_for_an_attribute():
    # REG-14 (the coordinator, 27 Dec 2026, 17:48, point 6): "can a company" reads as eligibility; the FAQ written for the question stays
    from finlit.ask import ladder
    q = "What can a company do at GIFT City that it cannot do onshore?"
    faq = ("- **What can a company do at GIFT City that it cannot do onshore?** A company in GIFT City's IFSC is treated as a non-resident. "
           "(FinLit Learn: Investing outside India › Questions people ask › What can a company do at GIFT City that it cannot do onshore? · "
           "27 Dec 2026, finlitventures.com/learn/economy/investing-outside-india#faq)")
    lines = ["From FinLit Learn:", faq]
    assert ladder.attribute_unheld(lines, [("search_documents", {})], q) == (lines, [])


def test_a_sources_list_never_answers_and_a_faq_answer_does(monkeypatch):
    # EDU-26 (the coordinator, 27 Dec 2026, 17:48, point 6): the NISM FAQ's answer leads, never the doc's list of sources and dates
    from finlit.ask import explain
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    nism = ("- NISM's Series VIII equity derivatives exam has ten units: what derivatives are and how they trade. (FinLit Learn: Options "
            "arithmetic › Questions people ask › Explain the NISM Series VIII equity derivatives syllabus in simple terms. · 27 Dec 2026, "
            "finlitventures.com/learn/economy/options#faq)")
    src = ("- SEBI: circular of 1 Oct 2024; sebi.gov.in, read 24 Dec 2026. (FinLit Learn: Options arithmetic › Sources and dates · 27 Dec 2026, "
           "finlitventures.com/learn/economy/options#src)")
    assert explain.answer_line(["From FinLit Learn:", src, nism]) == nism
    got = explain.compose("Explain the NISM Series VIII equity derivatives syllabus in simple terms.", ["From FinLit Learn:", nism, src])
    assert got is not None and got["lines"][0] == nism and not any("Sources and dates" in x for x in got["lines"])


def test_each_meaning_side_by_side_says_whose_it_is():
    # run 6 (EDU-02): the meanings after the first name their term, as the first does
    text = D.to_text(G.honest("What is the difference between revenue, EBITDA, operating profit and net profit?", []))
    for term in ("Revenue (sales): ", "EBITDA: ", "Operating profit: ", "Net income (net profit, PAT): "):
        assert term in text


@pytest.mark.parametrize("q", ["What is the outlook for lithium and other battery metals?",
                               "What is the outlook for global equities over the next 12 months?"])
def test_an_outlook_is_never_an_explanation(q):
    # run 6 (CMD-15, MAC-09): "an explanation of the outlook" is no English; the outlook is what isn't held
    assert "an explanation of" not in D.to_text(G.honest(q, [])).split("\n")[0]


def test_a_long_answer_is_cut_but_its_frame_never(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    # BNK-16 (run 6): the cut at TEXT_WORDS fell inside "FinLit answers this as: "...?"", which was then framed twice and read as not held
    from finlit.ask import ladder
    long = " ".join(["Up to ₹5 lakh per depositor per bank, principal and interest together, by the DICGC."] * 12)
    p = {"text": long, "heading": "How much of my bank deposit is insured in India?", "section": "Questions people ask",
         "cite": "FinLit Learn: Why banks fail › Questions people ask › How much of my bank deposit is insured in India? · 27 Dec 2026",
         "link": "/learn/economy/bank-failures-and-safeguards#faq"}
    line = ladder.piece_lines([p], "Is my bank deposit insured, and up to how much?")[0]
    assert 'FinLit answers this as: "How much of my bank deposit is insured in India?" (FinLit Learn:' in line
    assert line.count("FinLit answers this as") == 1 and "in…" not in line


def test_this_weeks_sector_question_says_the_week_is_held():
    # run 6 (the coordinator, 19:37, d): MKT-14 asks "this week"; the Rotation page ranks each week with the places moved on the week
    line = D.to_text(G.honest("Which sectors led and lagged this week?", [])).split("\n")[0]
    assert "places each moved on the week" in line and "doesn't hold" not in line


@pytest.mark.parametrize("raw,said", [
    ("FinLit doesn't hold factor exposures (value.", "FinLit doesn't hold factor exposures."),            # PRT-14: a bracket cut open
    ("A ratio (e.g. P/E) rose.", "A ratio (e.g. P/E) rose."),                                            # a closed bracket stays
    ("Banks › Growth drivers · 2026-12-17, finlitventures.com/x", "Banks › Growth drivers · 17 Dec 2026, finlitventures.com/x"),
    ("this week (2026-12-28 to 2027-01-03)", "this week (28 Dec 2026 to 3 Jan 2027)"),                    # NEW-12: no ISO date
    ("finlitventures.com/data/2026-12-28.csv", "finlitventures.com/data/2026-12-28.csv"),                # a link's own date is the link's
])
def test_member_lines_close_their_brackets_and_write_dates_in_words(raw, said):
    assert G.member_words(raw) == said


def test_an_answer_first_faq_that_holds_its_first_sentence_answers():
    # XIM-13 (run 6): a later "does not hold the rate" in an answer-first FAQ line says only what it leaves out; its first sentence answers
    from finlit.ask import explain
    held = ('The India–US interim trade agreement of 7 Feb 2026 lowered US tariffs on Indian goods. FinLit\'s file does not hold the rate. '
            'FinLit answers this as: "What tariff does the US charge on Indian garments now?" (FinLit Learn: Garments › Questions people ask '
            '› What tariff does the US charge on Indian garments now? · 27 Dec 2026, x)')
    assert explain._faq_holds(held)
    assert not explain._faq_holds("FinLit holds no official list of them. (FinLit Learn: China › Questions people ask › Q? · 27 Dec 2026, x)")
    assert not explain._faq_holds("FinLit holds no rate. (FinLit Learn: Garments › Growth drivers · 27 Dec 2026, x)")   # no FAQ: unchanged


def test_cross_strait_is_taiwan_and_a_verb_is_no_head_noun():
    # CTY-TW-04 (run 6): Taiwan's own FAQ answers "cross-strait tensions"; "tensions affect" is no part of "Taiwan affect"
    from finlit.ask import asksubject as A
    q, asked = "How would cross-strait tensions affect global chip supply?", "How would a conflict over Taiwan affect chip supply and markets?"
    assert A.subject(q).words == ("taiwa",)
    assert not A.place_clash(q, asked) and not A.a_part_for_the_whole(q, asked)
    assert A.a_part_for_the_whole("How did India's services exports grow?", "Are India's IT exports growing?")      # the rule still stands
    assert A.place_clash("How is China's economy doing?", "Japan's economy grew 1%.")                              # and the place rule


def test_a_lone_letter_is_no_name():
    # CTY-JP-03 (run 6): the typo "carry F trade" named no "F"; the FAQ asked word for word stays straight
    from finlit.ask import faqlead as F
    q, asked = "What happens to global markets if the yen carry F trade unwinds?", "What happens to global markets if the yen carry trade unwinds?"
    assert not F.names_lacking(asked, q) and F.straight(q, asked, "")
    assert F.names_lacking("How did Bajaj Finance do?", "How did TCS do?")                     # a real name is still a name


def _desk_asks():
    from finlit.ask import ladder
    return [(ladder.events_lines, ladder.events_ask("Which data releases are due this week, and what is expected?")),
            (ladder.policy_lines, ladder.policy_ask("When is the next RBI MPC, FOMC and ECB meeting?")),
            (ladder.release_lines, ladder.release_ask("When is the next US CPI release?"))]


def test_with_the_desk_closed_and_explain_on_the_reply_says_what_is_not_held(monkeypatch):
    # the coordinator (27 Dec 2026, 19:48 and 20:29): world_desk is off for members; never a link to the calendar, a story page or the desk,
    # never "the desk is not open"; behind the explained answers only
    from finlit.ask import ladder
    from finlit.ask.world import CLOSED
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for lines, ask in _desk_asks():
        assert ask, lines.__name__
        got = lines(ask, None, CLOSED)
        assert len(got) == 1 and got[0].startswith("- FinLit doesn't hold ") and "finlitventures.com/world" not in got[0], got
        assert CLOSED not in got[0] and ladder._NOT_HELD_LINE.match(got[0])                  # still the uncounted reply
    drv = ladder.world_lines({"kind": "driver", "code": "crude"}, None, CLOSED)
    assert drv == ["- FinLit doesn't hold how this world driver reaches Indian companies."]


def test_with_explain_off_the_closed_desk_reads_as_today(monkeypatch):
    from finlit.ask import ladder
    from finlit.ask.world import CLOSED
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    for lines, ask in _desk_asks():
        assert lines(ask, None, CLOSED) == [f"- {CLOSED} (finlitventures.com/world/calendar)"]


def test_with_the_desk_open_the_calendar_still_links(monkeypatch):
    from finlit.ask import ladder
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    ask = ladder.events_ask("Which data releases are due this week, and what is expected?")
    ev = {"day": ask["from"], "at": ask["from"] + "T09:00:00Z", "importance": 3, "country": "US", "countryName": "United States",
          "title": "Initial jobless claims", "prior": "220K"}
    got = ladder.events_lines(ask, {"events": [ev]})
    assert "(finlitventures.com/world/calendar)" in got[0] and "Initial jobless claims" in got[1]



def test_the_fastest_growing_economy_and_the_gst_council_name_their_learn_pages():
    # the sweep (the coordinator, 28 Dec 2026, point 2): CTY-IN-01's comparison and FIS-14's last GST Council meeting are held on Learn pages,
    # so line one names the page, never "not held", and never says a dated Learn page is "kept up to date"
    line = D.to_text(G.honest("Is India the fastest-growing large economy this year, and on whose numbers?", [])).split("\n")[0]
    assert line == ("Where India stands among the fastest-growing large economies this year, on the IMF's numbers (its growth forecasts for the world, "
                    "China and India), is on FinLit Learn's page \"Global growth and China\": finlitventures.com/learn/economy/global-growth-and-china.")
    line = D.to_text(G.honest("How does the GST council change rates, and what changed at the last meeting?", [])).split("\n")[0]
    assert line.startswith("How the GST Council changes rates, and the changes from the latest meeting FinLit records, are on FinLit Learn's page")
    assert "doesn't hold" not in line and "kept up to date" not in line and line.endswith("finlitventures.com/learn/economy/gst-rates-and-council.")


@pytest.mark.parametrize("a,b,same", [
    ("intervene", "interest", False), ("interest", "international", False), ("intervene", "international", False),   # three words
    ("intervene", "intervention", True), ("interest", "interests", True), ("international", "internationally", True),
    ("interest-rate", "interest", True),
    ("invest", "investing", True), ("inflate", "inflation", True),                  # near misses: a longer prefix everywhere would split these
])
def test_inter_is_a_prefix_not_a_stem(a, b, same):
    # the coordinator (27 Dec 2026, 21:46): CUR-08's "intervene" read the CBDC FAQ's "interest" as its subject
    from finlit.ask.asksubject import stem
    assert (stem(a) == stem(b)) is same


@pytest.mark.parametrize("text,symbol,exchange", [
    ("What is the difference between NSE and BSE?", "BSE", True),          # MKT-27: an exchange named as an exchange
    ("How does MCX settle gold futures?", "MCX", True),
    ("BSE share price today?", "BSE", False),                                # near misses: the company
    ("How were BSE's results?", "BSE", False),
    ("Who holds the shares of MCX?", "MCX", False),
    ("Is BSE Ltd expensive?", "BSE", False),
    ("What is the difference between NSE and BSE?", "TCS", False),          # no exchange: as before
])
def test_an_exchange_named_as_an_exchange_is_no_company(text, symbol, exchange):
    from finlit.ask import ladder
    assert ladder.exchange_as_exchange(text, symbol) is exchange


async def test_the_exchanges_faq_asks_no_company_back():
    from finlit.ask import ladder

    class GW:                                          # the company finder reads BSE in the FAQ's question
        async def json(self, path, params=None, subject=""):
            return {}
    line = ("- NSE and BSE are India's two main stock exchanges. FinLit answers this as: \"What is the difference between NSE and BSE?\" "
            "(FinLit Learn: Stock exchanges › Questions people ask › What is the difference between NSE and BSE? · 27 Dec 2026, x)")
    import finlit.ask.companies as C
    async def named_in(gw, q, *a, **k):
        return ["BSE"] if "BSE" in q else []
    orig, C.named_in = C.named_in, named_in
    try:
        import time
        assert not await ladder.company_faq_lead(GW(), [line], "What is the difference between price-return and total-return indices?",
                                                 time.monotonic() + 5)
        bse = line.replace("What is the difference between NSE and BSE?", "How were BSE's results?")
        assert await ladder.company_faq_lead(GW(), [bse], "How did results go?", time.monotonic() + 5)
    finally:
        C.named_in = orig


def test_member_words_keep_an_ellipsis():
    # test_company_default: "TCS ..." became "TCS.." with the explained answers on
    assert G.member_words("In the Sep 2026 quarter, TCS ...") == "In the Sep 2026 quarter, TCS ..."
    assert G.member_words("It rose . Done.. next") == "It rose. Done. next"


def test_a_faq_asked_with_a_full_stop_is_read_as_a_faq():
    # run 7 (BND-18): "Compare a bank fixed deposit, a corporate bond and a debt fund after tax." is the FAQ's own question
    from finlit.ask import ladder
    cite = ("- After tax the gap narrows. (FinLit Learn: Bond arithmetic › Questions people ask › Compare a bank fixed deposit, a corporate "
            "bond and a debt fund after tax. · 27 Dec 2026, finlitventures.com/learn/economy/bond-arithmetic)")
    assert ladder.faq_question_of(cite) == "Compare a bank fixed deposit, a corporate bond and a debt fund after tax."
    assert ladder.faq_question_of(cite.replace("after tax.", "after tax?")).endswith("after tax?")
    # near misses: a stop inside the question is no end, and a line with no FAQ cite is no FAQ
    us = cite.replace("Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", "Is the U.S. market dear?")
    assert ladder.faq_question_of(us) == "Is the U.S. market dear?"
    assert ladder.faq_question_of("- After tax the gap narrows. (FinLit Learn: Bond arithmetic › Sources · 27 Dec 2026, x)") is None


def test_a_reply_led_by_the_faq_of_this_very_question_is_kept():
    # run 7 (CUR-18): the rupee page's own FAQ led; the Japan page, picked as the question's page, put its yen FAQ in its place
    from finlit.ask import general
    q = "What is the carry trade, and why does it unwind suddenly?"
    own = ("- **What is the carry trade, and why does it unwind suddenly?** A carry trade is borrowing in a low-interest currency ... "
           "(FinLit Learn: The rupee › Questions people ask › What is the carry trade, and why does it unwind suddenly? · 27 Dec 2026, x)")
    assert general.leads_with_its_faq(q, own)
    cut = "- A carry trade is borrowing ... (FinLit Learn: The rupee › Questions people ask › What is the carry trade, and why does it unwind suddenly? · 27 Dec 2026, x)"
    assert general.leads_with_its_faq(q, cut)                       # the bold question dropped (drop_asked): the cite still names it
    # near misses: another FAQ's question, or a question that only shares words, is not this one
    other = own.replace("What is the carry trade, and why does it unwind suddenly?", "What happens to global markets if the yen carry trade unwinds?")
    assert not general.leads_with_its_faq(q, other)
    assert not general.leads_with_its_faq("What is the carry trade?", own)
    page = {"slug": "/learn/economy/japan-prices-boj-and-market-reforms", "doc_id": "B55"}
    res = {"rung": "data", "text": own, "calls": [("search_documents", {"query": q})], "question": q}
    assert not general.replaceable(res, page)
    assert general.replaceable({**res, "text": other}, page)


async def test_a_question_a_page_asks_as_asked_is_not_asked_back(monkeypatch):
    # run 7 (COM-39): "How does the buyback work, ...?" was asked "Which buyback do you mean?" while B93's FAQ asks it as asked
    from finlit.ask import cards, clarify

    class P:
        def __init__(self, q):
            self.question = q

    class Lib:
        pairs = [P("How does the buyback work, and what is the acceptance ratio likely to be?")]

    class Pool:
        def acquire(self):
            class C:
                async def __aenter__(s):
                    return object()

                async def __aexit__(s, *a):
                    return False
            return C()

    async def library(conn, fresh=False):
        return Lib()
    monkeypatch.setattr(cards, "library", library)
    assert await clarify.a_page_asks_it(Pool(), "How does the buyback work, and what is the acceptance ratio likely to be?")
    assert await clarify.a_page_asks_it(Pool(), "how does the buyback work and what is the acceptance ratio likely to be")
    # near misses: the same "the buyback" in another question is still asked back; no pool, no answer
    assert not await clarify.a_page_asks_it(Pool(), "How did the buyback go?")
    assert not await clarify.a_page_asks_it(None, "How does the buyback work, and what is the acceptance ratio likely to be?")
    assert clarify.unanchored("How did the buyback go?", [], None)


def test_mark_passed_never_loses_a_word():
    # run 7 (ALT-18): a piece with a look-ahead cue ("is due") was rebuilt from sentence matches that could not cross "₹9.8", and lost
    # "As a worked example ... about 8", leaving "...when the customer pays.3% a year before fees"
    from datetime import date
    from finlit.learn.content import _SENTENCE, mark_passed
    t = ("earning the difference when the customer pays. As a worked example on assumed figures, paying ₹9.8 lakh for a ₹10 lakh invoice "
         "earns ₹0.2 lakh, about 8.3% a year before fees. The money can't be got back before it is due.")
    assert mark_passed(t, date(2026, 12, 28), date(2026, 12, 27)) == t
    for x in (t, "Rs 9.8 lakh?! Yes... ok.  Two spaces.", "e.g. this. And 1.5%.", "No stop at the end 2.5"):
        assert "".join(m.group(0) for m in _SENTENCE.finditer(x)) == x
    # near miss: a passed date a cue governs is still noted, and the words around it are all kept
    got = mark_passed("The 2.5% bond pays on 3.1 terms. The next release is due on 5 Jan 2026. After 1.5 years, it ends.", date(2026, 12, 28))
    assert got.startswith("The 2.5% bond pays on 3.1 terms. The next release is due on 5 Jan 2026") and got.endswith("After 1.5 years, it ends.")
    assert got != "The 2.5% bond pays on 3.1 terms. The next release is due on 5 Jan 2026. After 1.5 years, it ends."


_FIS_Q = "What is India's general government debt to GDP?"
_FIS_OLD = ("- India's General government deficit is among the larger ones; its debt below theirs. India's deficit was 7.8% and its debt 76.5% of "
            "GDP in 2019. Source: IMF, World Economic Outlook, October 2026. (FinLit Learn: Why rating agencies watch a country's fiscal deficit › "
            "India beside other economies · 27 Dec 2026, finlitventures.com/learn/economy/fiscal-deficit-and-sovereign-ratings#cmp)")
_FIS_NEW = ("- A deficit adds to debt and its servicing cost. India's general government deficit was 7.4% of GDP in 2025, with debt at 84.3% "
            "(IMF). (FinLit Learn: Why rating agencies watch a country's fiscal deficit › At a glance · 27 Dec 2026, "
            "finlitventures.com/learn/economy/fiscal-deficit-and-sovereign-ratings#glance)")
_FIS_GDP = ("- GDP is the value of everything produced in India in a quarter. (FinLit Learn: GDP and GVA › What it measures · 27 Dec 2026, "
            "finlitventures.com/learn/economy/gdp-and-gva#what)")


def test_the_newest_held_year_leads():
    # the coordinator (28 Dec 2026, FIS-07): B72's 2019 comparison led while its own "At a glance" holds 84.3% for 2025
    from finlit.ask import ladder
    assert ladder._figure_year(_FIS_OLD) == 2019 and ladder._figure_year(_FIS_NEW) == 2025      # "October 2026" is a source's date
    got = ladder.newest_year_leads(["From FinLit Learn:", _FIS_OLD, _FIS_GDP, _FIS_NEW], _FIS_Q)
    assert got == ["From FinLit Learn:", _FIS_NEW, _FIS_OLD, _FIS_GDP]                              # moved up, nothing taken out
    # near misses: a newer line from another doc, an older later line, a FAQ that leads: all left as they are
    other = _FIS_NEW.replace("fiscal-deficit-and-sovereign-ratings#glance", "public-debt#glance")
    assert ladder.newest_year_leads(["From FinLit Learn:", _FIS_OLD, other], _FIS_Q) == ["From FinLit Learn:", _FIS_OLD, other]
    assert ladder.newest_year_leads(["From FinLit Learn:", _FIS_NEW, _FIS_OLD], _FIS_Q) == ["From FinLit Learn:", _FIS_NEW, _FIS_OLD]
    faq = _FIS_OLD.replace("› India beside other economies ·", "› Questions people ask › How big is India's debt? ·")
    assert ladder.newest_year_leads(["From FinLit Learn:", faq, _FIS_NEW], _FIS_Q) == ["From FinLit Learn:", faq, _FIS_NEW]
    assert ladder._figure_year("- The 2024-25 budget. (FinLit Learn: x · 27 Dec 2026, x)") is None


def test_line_one_never_opens_with_a_bold_faq_question():
    # the coordinator (28 Dec 2026): ECO-07, MFD-24 opened "**Why did inflation cross 6% in October 2026?** Mainly food: ..."
    from finlit.ask.ladder import _no_bold_lead
    t = ("**Why did inflation cross 6% in October 2026?** Mainly food: food inflation rose to 8.94%. (FinLit Learn: CPI › Questions people ask › "
         "Why did inflation cross 6% in October 2026? · 27 Dec 2026, x)\n\n1. What it means\n- **Bold** later stays.")
    got = _no_bold_lead(t, "What was India's CPI inflation last month, and what drove food inflation?")
    assert _no_bold_lead(t, "Why did inflation cross 6% in October 2026?") == t           # the FAQ asked word for word keeps its bold question
    assert got.startswith('Mainly food: food inflation rose to 8.94%. FinLit answers this as: "Why did inflation cross 6% in October 2026?" (FinLit Learn:')
    assert not got.startswith("**") and got.endswith("\n\n1. What it means\n- **Bold** later stays.")
    # near misses: a plain line one, a bold word that is no question, and bold further down: unchanged
    for x in ("Plain line.\n**Q?** x", "**Note** the rate is 6%.", "- Plain point. (FinLit Learn: x)"):
        assert _no_bold_lead(x) == x


def test_a_heading_over_the_figures_never_stands_as_line_one():
    # the coordinator (28 Dec 2026, MKT-21): line one ended in ":" and the VIX figure sat under it
    from finlit.ask.ladder import _no_heading_lead
    t = ("From FinLit's index prices (finlitventures.com/indices); they describe the latest levels, not where they go next:\n"
         "- INDIA VIX: 14.77 on 19 Oct 2026 (+5.05%, +0.71 points on the day) (close, FinEdge).\n- What a reading means: x.")
    assert _no_heading_lead(t) == ("INDIA VIX: 14.77 on 19 Oct 2026 (+5.05%, +0.71 points on the day) (close, FinEdge).\n\nFrom FinLit's index prices "
                                   "(finlitventures.com/indices); they describe the latest levels, not where they go next.\n- What a reading means: x.")
    # run 8: the served heading is a point itself ("- From FinLit's index prices ...:"); its dash goes with the colon
    assert _no_heading_lead("- " + t) == _no_heading_lead(t)
    # near misses: no figure in the point under it, a gap before the point, no colon: unchanged
    for x in ("Heading:\n- no figure here", "Heading:\n\n- 14.77 on 19 Oct", "Line one 14.77.\n- 2 more", "- Heading:\n- no figure here"):
        assert _no_heading_lead(x) == x


def test_these_two_funds_ask_which_funds():
    # MFD-08: "these two funds" named none, and a tool's blurb answered
    from finlit.ask import clarify
    assert clarify.unanchored("How much do these two funds' portfolios overlap?", [], None) == "these two funds"
    assert clarify.which_one("these two funds")["text"].startswith("Which funds do you mean?")
    assert clarify.unanchored("How much do two funds' portfolios usually overlap?", [], None) in (None, "")


def test_a_figure_asked_and_not_held_is_named_before_the_meaning():
    # the coordinator (28 Dec 2026, definition rule): FIS-03, VCS-15 led with the Glossary's meaning, the asked figure not held
    from finlit.ask.answergeneral import reported_line
    assert reported_line("How much is the government spending on capital expenditure, and how much has it spent so far?") == \
        "FinLit doesn't hold how much the government is spending on capital expenditure."
    assert reported_line("Which startups did a down round this year, and why?") == "FinLit doesn't hold which startups did a down round this year."
    # near misses: "did" an auxiliary before a base verb is not turned; a meaning asked is not "not held"
    assert reported_line("Which company did a fund buy?") == ""
    assert reported_line("How much is spending rising?") in ("", "FinLit doesn't hold how much spending is rising.")


def test_a_fund_figure_asked_of_this_fund_asks_which_fund_first(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    # MFD-16: "What is this fund's expense ratio, and ...": the question back leads; a meaning asked of another term still leads (BNK-08)
    from finlit.ask import clarify
    q = "What is this fund's expense ratio, and what does it cost me over 20 years?"
    got = clarify.which_one("this fund", q)["text"]
    assert got.startswith("Which fund do you mean?")
    b = clarify.which_one("the bank's", "What is the bank's CASA ratio, and why does it matter?")["text"]
    assert b.startswith("- CASA ratio:")


_KYC_Q = "What are the RBI's KYC rules for opening an account?"
_RD = ("- Since 12 Nov 2021 an individual can hold government securities in a free account with the RBI. (FinLit Learn: State development loans "
       "and RBI Retail Direct › RBI Retail Direct · 27 Dec 2026, finlitventures.com/learn/markets/sdl#rd)")
_KYC = ("- A bank checks identity and address before it opens an account. (FinLit Learn: Banks › KYC and onboarding · 27 Dec 2026, "
        "finlitventures.com/learn/sectors/banks#kyc)")
_KYC_LATER = ("- A bank opens an account once papers are checked; the KYC rules set which papers count. (FinLit Learn: Banks › Onboarding · "
              "27 Dec 2026, finlitventures.com/learn/sectors/banks#on)")


def test_the_asked_head_noun_reads_from_the_question():
    from finlit.ask.asksubject import head_noun
    assert head_noun("What is the US 10-year Treasury yield, and why has it moved this week?") == "yield"
    assert head_noun("How do I switch from a regular plan to a direct plan, and is it taxed?") == "switch"
    assert head_noun("What are the three categories of AIFs, and what does each do?") == "categories"
    assert head_noun(_KYC_Q) == "KYC"                                                     # "rules" is weak: the word before it
    assert head_noun("What stimulus has Beijing announced this year, and how big is it?") == "stimulus"
    assert head_noun("How are PE funds exiting Indian investments: IPOs, block deals or sales to strategics?") == "exiting"
    # near misses: a general head, a shape not read
    assert head_noun("What is the Nifty now?") == "" and head_noun("Is gold a good hedge?") == ""


def test_the_asked_head_noun_leads():
    # the coordinator (28 Dec 2026, run 7 B, REG-11): a Retail Direct section led the KYC rules asked, on the word "account"
    from finlit.ask.ladder import head_lead
    head = ["From FinLit Learn:"]
    assert head_lead(head + [_RD, _KYC], _KYC_Q) == (head + [_KYC, _RD], [])                 # the line holding KYC leads; nothing goes
    got, gone = head_lead(head + [_RD], _KYC_Q)
    assert gone == [_RD] and not any(x.startswith("- ") for x in got)                       # none holds it: the lead goes, the honest line follows
    # near misses: KYC only past the first sentence keeps a lone lead; the lead holding it stays; no head read, nothing moves
    assert head_lead(head + [_KYC_LATER], _KYC_Q) == (head + [_KYC_LATER], [])
    assert head_lead(head + [_KYC, _RD], _KYC_Q) == (head + [_KYC, _RD], [])
    assert head_lead(head + [_RD, _KYC], "Is it worth opening an account?") == (head + [_RD, _KYC], [])


def test_a_weak_head_gives_way_and_either_word_of_two_stands():
    from finlit.ask.asksubject import head_noun, holds_head
    h = head_noun("What is the electric vehicle share of two-wheeler sales in India, and which listed companies lead it?")
    assert h == "electric vehicle" and holds_head("electric models were 6.6% of sales", h)          # past "share": either word stands
    assert head_noun("How have raw material and fuel costs moved for cement makers over the last two years?") == "fuel costs"   # "moved" is weak; a noun before the head stands with it (run 8)
    assert head_noun("What did the latest US jobs report show (payrolls, unemployment, wages)?") == "jobs"                 # "report" is weak
    # near misses: a head nowhere in the text; "the RBI's KYC rules" never takes the RBI as the second word
    assert not holds_head("Retail Direct accounts open online.", "KYC")
    assert head_noun("What are the RBI's KYC rules for opening an account?") == "KYC"


def test_a_citation_bracket_is_never_dropped_as_a_sentence():
    # run 7 (BND-18, ALT-06, EDU-26, ETF-08, ALT-13): a FAQ's own question ending in "." inside the citation read as the end of a sentence,
    # and "(FinLit Learn: ... › Questions people ask › ..." was dropped, leaving "a 7%…. · 27 Dec 2026, finlitventures.com/...#faq)"
    from finlit.ask.answergeneral import _whole_brackets, member_words
    t = ("So it turns on tax. As a worked example, a 7%… (FinLit Learn: Bond arithmetic › Questions people ask › FD, bond or debt fund after "
         "tax. · 27 Dec 2026, finlitventures.com/learn/economy/bond-arithmetic#faq)")
    assert _whole_brackets(t) == t and "(FinLit Learn: Bond arithmetic › Questions people ask ›" in member_words(t)
    # near misses: an unclosed bracket still goes whole (PRT-14), and so does an unclosed one holding a link
    assert _whole_brackets("FinLit doesn't hold factor exposures (value.") == "FinLit doesn't hold factor exposures."
    assert _whole_brackets("Its revenue (see finlitventures.com/x. Then more.") == "Its revenue. Then more."
    # the host is read at its place, as the citation's last link (CodeQL): another opener ending on FinLit's link stays whole; an address
    # that only holds the host further along is no citation
    cite = "Debt rose (IMF data. Table 1, 27 Dec 2026, finlitventures.com/learn/economy/fiscal#cmp) last year."
    assert _whole_brackets(cite) == cite
    assert _whole_brackets("Debt rose (see x.example/finlitventures.com/a. Then more)") != "Debt rose (see x.example/finlitventures.com/a. Then more)"


def test_line_one_keeps_whole_sentences_within_45_words():
    # the coordinator (28 Dec 2026, run 7 A, 2b): no grader change; line one within 45 words, its citation left out
    from finlit.ask.ladder import cap_line_one
    s1 = "After tax the gap between the three narrows: fixed-deposit and corporate-bond interest is taxed at your slab rate."
    s2 = "So the comparison turns on the pre-tax return, the risk and the timing of tax."
    s3 = "As a worked example on assumed figures, in the 30% slab with 4% cess, a 7% deposit keeps about 4.8% after tax, and a fund held long keeps more."
    cite = "(FinLit Learn: Bond arithmetic › Questions people ask › Is an FD or a bond better after tax? · 27 Dec 2026, finlitventures.com/x#faq)"
    got = cap_line_one(f"{s1} {s2} {s3} {cite}\n\n1. What it means\n- x")
    assert got == f"{s1} {s2} {cite}\n\n{s3}\n\n1. What it means\n- x"            # the cut sentence follows, word for word
    # near misses: within the cap, unchanged; one sentence over the cap alone, unchanged (named for AI-CONTENT)
    short = f"{s1} {cite}"
    assert cap_line_one(short) == short
    long1 = " ".join(["word"] * 50) + ". Then a second sentence."
    assert cap_line_one(long1) == long1
    mid = f"{s1} {cite} {s2}"                                   # a citation mid-line is no word of the answer (MKT-07): within the cap
    assert cap_line_one(mid) == mid


def test_a_faq_asked_with_a_full_stop_is_still_its_own_question():
    # run 8 (BND-18): the page's own FAQ "Compare a bank fixed deposit, a corporate bond and a debt fund after tax." had no pair (only "?"
    # opened one), so the document fell to "FinLit doesn't hold an answer to this question"
    from finlit.ask.faqlead import _pairs, asked_with_a_stop, faq_lead
    src = ("FinLit Learn: Bond arithmetic › Questions people ask › Compare a bank fixed deposit, a corporate bond and a debt fund after tax.")
    piece = {"kind": "faq", "role": "lead", "source": src, "text": "After tax the gap between the three narrows. So the comparison turns on the pre-tax return."}
    assert asked_with_a_stop(src) and _pairs(piece)[0]["q"].endswith("after tax.")
    assert faq_lead("Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", piece)[0] == "straight"
    # near misses: a section heading ending in "." outside "Questions people ask", and a two-word one, are no question
    assert not asked_with_a_stop("FinLit Learn: Bond arithmetic › How it works.")
    assert not asked_with_a_stop("FinLit Learn: Bond arithmetic › Questions people ask › Taxes.")


def test_several_meanings_asked_as_one_list_lead_with_the_meanings():
    # run 8 (MFD-12): "What are the Sharpe ratio, standard deviation and maximum drawdown?" read "FinLit doesn't hold the Sharpe ratio, ..."
    from finlit.ask.answergeneral import _meanings_listed
    assert _meanings_listed("What are the Sharpe ratio, standard deviation and maximum drawdown?", ["Sharpe ratio", "Standard deviation", "Drawdown"])
    assert _meanings_listed("What are contango and backwardation?", ["Contango", "Backwardation"])
    # near misses: a figure of named funds, a comparison asked, one term only
    assert not _meanings_listed("What are the Sharpe ratios of the top five flexi-cap funds and their drawdowns?", ["Sharpe ratio", "Drawdown"])
    assert not _meanings_listed("Which is better, an FD or a debt fund?", ["Fixed deposit", "Debt fund"])
    assert not _meanings_listed("What is the Sharpe ratio?", ["Sharpe ratio"])
    assert not _meanings_listed("What are IRR, TVPI, DPI and PME, and why can IRR mislead?", ["IRR", "TVPI", "DPI", "PME"])   # PEQ-12
    assert not _meanings_listed("What is the market cap to GDP ratio for India and the US?", ["Market capitalisation (market cap)",
                                                                                             "Gross domestic product (GDP)"])   # MKT-09


def test_a_noun_before_the_head_names_it_with_it():
    # run 8 (XIM-06): "Taiwan's export orders" read "orders" alone, so the Taiwan export lines went and the reply read "not held"
    from finlit.ask.asksubject import head_noun, holds_head
    assert head_noun("What were Taiwan's export orders last month, and how much came from AI servers and chips?") == "export orders"
    assert holds_head("Taiwan's exports grew 44.8% in November 2026", "export orders")
    # near misses: an adjective before the head is never part of it
    assert head_noun("What are the biggest risks to the global economy right now?") == "risks"
    assert head_noun("What are the RBI's KYC rules?") == "KYC"


FIS07_LINE = ("- India's General government deficit is among the larger ones, close to the US, China and Brazil, and its debt below theirs; Indonesia "
              "runs far less of both. India's deficit was 7.8% and its debt 76.5% of GDP in 2019. Source: IMF, World Economic Outlook, October 2026. "
              "(FinLit Learn: Why rating agencies watch a country's fiscal deficit › India beside other economies · 27 Dec 2026, "
              "finlitventures.com/learn/economy/fiscal-deficit-and-sovereign-ratings#cmp)")


def test_the_sentence_that_answers_leads_its_line():
    # run 8 (FIS-07): the line's first sentence spoke of the deficit, the serve-time check dropped it, and the reply read "not held"
    from finlit.ask.ladder import answering_sentence_leads
    out = answering_sentence_leads(["From FinLit Learn:", FIS07_LINE], "What is India's general government debt to GDP?")
    assert out[1].startswith("- India's deficit was 7.8% and its debt 76.5% of GDP in 2019. India's General government deficit")
    assert out[1].endswith("fiscal-deficit-and-sovereign-ratings#cmp)") and len(out[1]) == len(FIS07_LINE)     # words unchanged, none lost
    # near misses: a first sentence on the question stays; a later sentence that points back never leads; the source never leads
    same = answering_sentence_leads(["From FinLit Learn:", FIS07_LINE], "How does India's general government deficit compare with others?")
    assert same[1] == FIS07_LINE
    back = FIS07_LINE.replace("India's deficit was 7.8%", "Its deficit was 7.8%")
    assert answering_sentence_leads(["From FinLit Learn:", back], "What is India's general government debt to GDP?")[1] == back


FIS07_PIECE = {"role": "lead", "kind": "fact", "text": "India's deficit was 7.8% and its debt 76.5% of GDP in 2019. India's General government deficit "
               "is among the larger ones, close to the US, China and Brazil, and its debt below theirs; Indonesia runs far less of both. Source: "
               "IMF, World Economic Outlook, October 2026: general government gross debt.",
               "source": "FinLit Learn: Why rating agencies watch a country's fiscal deficit › India beside other economies",
               "link": "finlitventures.com/learn/economy/fiscal-deficit-and-sovereign-ratings#cmp", "date": "28 Dec 2026",
               "doc": "fiscal-deficit-and-sovereign-ratings", "shown": True}


def test_no_not_held_document_over_a_lead_that_holds_the_figure_asked():
    # run 8 (FIS-07): the text led with India's debt to GDP, and the document replaced it with "FinLit doesn't hold ..."
    from finlit.ask.answergeneral import general
    assert general("What is India's general government debt to GDP?", [FIS07_PIECE]) is None      # the composed text stands
    # near misses: another country asked, or a lead with no figure: the rule does not hold, and the honest path runs as before
    from finlit.ask.answergeneral import _fact_on_the_question
    assert _fact_on_the_question("What is India's general government debt to GDP?", FIS07_PIECE)
    assert not _fact_on_the_question("What is China's general government debt to GDP?", FIS07_PIECE)
    words = {**FIS07_PIECE, "text": "India's debt is high against its peers, and its deficit too."}
    assert not _fact_on_the_question("What is India's general government debt to GDP?", words)


def test_the_page_s_own_question_asked_with_a_full_stop_is_never_line_one():
    # run 8 (BND-18): the FAQ line came as "**Compare ... after tax.** After tax the gap ...", and the document led with the question
    from finlit.ask.answergeneral import general
    src = "FinLit Learn: Bond arithmetic › Questions people ask › Compare a bank fixed deposit, a corporate bond and a debt fund after tax."
    piece = {"role": "lead", "kind": "faq", "source": src, "link": "finlitventures.com/learn/markets/bond-arithmetic#faq", "date": "28 Dec 2026",
             "doc": "bond-arithmetic", "shown": True,
             "text": "**Compare a bank fixed deposit, a corporate bond and a debt fund after tax.** After tax the gap between the three narrows: "
                     "deposit and bond interest is taxed at your slab rate. So the comparison turns on the pre-tax return, the risk and the timing of tax."}
    d = general("Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", [piece])
    assert d is not None and D.to_text(d).startswith("After tax the gap between the three narrows"), D.to_text(d)[:200]


def test_a_one_word_first_sentence_is_never_line_one_alone():
    # the coordinator's read of run 8 (2a, M6-1): "Very." stood as line one; it joins the next sentence
    from finlit.ask.ladder import cap_line_one
    long = " ".join(["word"] * 30)
    t = (f"- Very. The largest five make up 86.6% of the value, {long}. The Aditya Birla group and the Adani group are the two largest, {long}. "
         "(FinLit Learn: Cement › Questions people ask › How concentrated is the cement industry? · 28 Dec 2026, finlitventures.com/learn/x#faq)")
    first = cap_line_one(t).split("\n")[0]
    assert first.startswith("- Very. The largest five make up 86.6%") and first != "- Very."
    # near miss: a first sentence of four words or more is cut as before
    t2 = (f"- Cement is very concentrated. The largest five make up 86.6% of the value, {long} {long}. "
          "(FinLit Learn: Cement › x · 28 Dec 2026, finlitventures.com/learn/x#faq)")
    assert cap_line_one(t2).split("\n")[0].startswith("- Cement is very concentrated. (FinLit Learn:")


def test_past_a_weak_verb_its_object_is_the_head_asked():
    # the coordinator's read of run 8 (2b, 2d): TRD-12 asked FII positions in index futures and got cash flows; ECO-11 asked what changed
    # with the new base year and got what the CPI is
    from finlit.ask.asksubject import head_noun, holds_head
    h = head_noun("How are FIIs positioned in index futures and options?")
    assert h == "futures options" and not holds_head("FIIs bought a net ₹1,35,911.86 Cr in November 2026", h)
    assert head_noun("How has the CPI basket changed with the new base year?") == "base"
    # near misses: a strong verb keeps its own word; a weak verb with no such object keeps the subject
    assert head_noun("How are PE funds exiting their investments?") == "exiting"
    assert head_noun("How have bond yields moved?") == "bond yields"
    assert head_noun("How has the rupee moved against the dollar this year?") == "rupee"


def test_a_rules_question_in_plain_words_gets_the_name_s_glossary_meaning(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    # the coordinator's read of run 8 (2b, BNK-19): "What are the Basel III capital rules in plain words?" led with an AT1 bond line
    from finlit.ask import ladder as L
    q = "What are the Basel III capital rules in plain words?"
    assert L._asked_term(q, False) == "Basel III capital rules"
    lead = L.meaning_lead(q, ["- AT1 (Additional Tier 1) bonds are perpetual bank bonds under Basel III."])
    assert lead and lead.startswith("Basel III, as FinLit's Glossary defines it:")
    # near misses: another thing asked of a name, a meaning that does not speak of the tail, a lowercase start
    assert L._glossary_or_name("Nifty 50 rebalancing schedule") is None
    assert L._glossary_or_name("SEBI margin rules") is None
    assert (L._glossary_or_name("working capital") or {}).get("term") == "Working capital"


def test_a_line_one_with_no_figure_takes_the_figures_that_follow():
    # the coordinator's read of run 8 (CTY-US-01): "The US figures point in different directions." led and the figures followed
    from finlit.ask.answergeneral import _figures_in_line_one
    nxt = ("Real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in Apr–Jun (BEA, 23 Dec 2026), but payrolls were essentially "
           "unchanged in November 2026 (−6,000) after September and October were revised down by 78,000 together.")
    line, rest = _figures_in_line_one("The US figures point in different directions.", [nxt, "More."])
    # the coordinator (28 Dec 2026, point 5): the verdict stays in line one with its figures, within 45 words; "after X were revised" follows
    assert line == ("The US figures point in different directions: real GDP grew at an annual rate of 4.3% in Jul–Sep 2026, up from 2.2% in "
                    "Apr–Jun (BEA, 23 Dec 2026), but payrolls were essentially unchanged in November 2026 (−6,000).")
    assert rest == ["September and October were revised down by 78,000 together.", "More."]
    longer = nxt[:-1] + ", while unemployment was 4.0% against 4.5% a year earlier (BLS, 4 Dec 2026)."
    line, rest = _figures_in_line_one("The US figures point in different directions.", [longer])
    assert line.endswith("(−6,000).") and rest == ["September and October were revised down by 78,000 together, while unemployment was 4.0% "
                                                   "against 4.5% a year earlier (BLS, 4 Dec 2026)."]
    line, rest = _figures_in_line_one("Both moved.", ["Real GDP grew 4.3% in Jul–Sep 2026.", "More."])
    assert line == "Both moved: real GDP grew 4.3% in Jul–Sep 2026." and rest == ["More."]
    # near misses: a line one with a figure, or one followed by no figure, stays
    assert _figures_in_line_one("GDP grew 4.3%.", ["Payrolls fell 6,000."])[0] == "GDP grew 4.3%."
    assert _figures_in_line_one("The figures differ.", ["They point both ways."])[0] == "The figures differ."


def test_a_line_that_says_it_cannot_answer_is_never_told_so_twice():
    # the coordinator's read of run 8 (CTY-IN-05): "... so it cannot say; FinLit doesn't hold rural and urban consumption data."
    from finlit.ask.answergeneral import general
    p = {"role": "lead", "kind": "faq", "source": "FinLit Learn: Diversified FMCG › Questions people ask › Is rural or urban demand stronger?",
         "link": "finlitventures.com/learn/sectors/x#faq", "date": "28 Dec 2026", "doc": "x", "shown": True,
         "text": "**Is rural or urban demand stronger?** FinLit's data and the companies' Jul–Sep 2026 statements it holds do not split sales "
                 "into rural and urban, so it cannot say."}
    first = D.to_text(general("What do rural and urban consumption data show?", [p])).split("\n")[0]
    assert first.endswith("so it cannot say.") and "doesn't hold" not in first


def test_a_share_from_and_a_why_lagging_name_their_head():
    # the coordinator's read of run 8: M6-13 asked the US-generics share and opened on the industry's total; BNK-03 asked why deposits
    # lag and opened on margins
    from finlit.ask.asksubject import head_noun, holds_head
    h = head_noun("What share of Indian pharma companies' revenue comes from US generics, and how has it changed?")
    assert h == "generics" and not holds_head("Revenue of the 25 largest drugmakers rose 12.7% in Jul–Sep 2026", h)
    assert head_noun("Why is deposit growth lagging loan growth, and what does it do to bank margins?") == "deposit growth"
    # near misses: another verb than "comes from", a why with no "-ing" verb: no head read
    assert head_noun("What share of exports goes to the US?") == ""
    assert head_noun("Why did the Nifty fall today?") == ""


def test_the_market_after_the_last_rbi_cuts_is_read_from_decisions_and_closes():
    # the coordinator's point 3, ruling 2 (MKT-06): each cut's date and the Nifty 50's move over a fixed, named window; every row; no average
    import datetime as _dt
    from finlit.ask.ladder import cuts_ask, cuts_lines
    assert cuts_ask("How did the market react the last five times the RBI cut rates?") == {"n": 5}
    assert cuts_ask("What happened to the Nifty after the last 3 RBI rate cuts?") == {"n": 3}
    for q in ("Will the RBI cut rates next?", "How do RBI rate cuts affect home loans?", "How did bonds react to repo cuts?"):
        assert cuts_ask(q) is None, q
    decisions = {"decisions": [{"date": "2025-12-05", "rate": 5.25, "bp": -25}, {"date": "2025-10-01", "rate": 5.5, "bp": 0},
                               {"date": "2025-06-06", "rate": 5.5, "bp": -50}, {"date": "2018-06-06", "rate": 6.25, "bp": 25}]}
    rows, d = [], _dt.date(2025, 5, 1)
    while d < _dt.date(2026, 2, 1):
        if d.weekday() < 5:
            rows.append({"d": d.isoformat(), "c": 100.0 + len(rows)})
        d += _dt.timedelta(days=1)
    out = cuts_lines({"n": 5}, decisions, {"rows": rows})
    assert out[0].endswith("FinLit's RBI decisions hold 2, not 5:") and "1 trading day and 1 month later" in out[0]
    # the coordinator (28 Dec 2026, point 6): the finding leads, counts only, no average
    assert out[1] == "- After the RBI's last 2 repo-rate cuts, the Nifty 50 was higher a day later after 2 of 2, and higher a month later after 2 (finlitventures.com/macro)."
    assert "cuts (6 Jun 2025 to 5 Dec 2025), from" in out[0]
    assert out[2].startswith("- 5 Dec 2025: repo rate cut 25 basis points to 5.25%; Nifty 50 1 day +") and "1 month +" in out[2]
    assert out[3].startswith("- 6 Jun 2025: repo rate cut 50 basis points") and len(out) == 5 and "average" not in " ".join(out[:4])
    # a cut older than the closes held: said, never guessed
    assert "do not reach that date" in cuts_lines({"n": 1}, decisions, {"rows": rows[-20:]})[1]


def test_brent_comes_from_the_macro_page_when_the_world_screen_holds_none():
    # the coordinator's point 3, ruling 6 (CMD-01): the Brent price with its date from /api/macro; the "why" only from a held text
    from finlit.ask.ladder import brent_tile, market_ask, market_lines
    ask = market_ask("What is the Brent crude price today, and why did it move?")
    macro_data = {"brent": {"status": "ok", "value": 92.14, "date": "2026-11-11"}}
    out = market_lines(ask, brent_tile({"tiles": []}, macro_data))
    assert out[1] == "- Brent crude: US$92.14 a barrel (EIA daily spot price, from FinLit's macro page (finlitventures.com/macro), as of 11 Nov 2026)."
    assert out[-1].startswith("- What drives or moved it: FinLit's market screen gives the figures and their moves, not their causes")
    # near misses: the screen's own Brent figure stands; a macro page with no dated price changes nothing
    own = {"tiles": [{"key": "brent", "label": "Brent", "value": 80.0}]}
    assert brent_tile(own, macro_data) is own and brent_tile(own, {"brent": {"value": 92.14}}) is own


def test_new_age_tech_ipos_get_the_years_listings_as_a_whole_and_say_they_are_not_sorted_by_it(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")             # #2900's rule: with the explained answers on only
    # the coordinator's point 3, ruling 3, condition 2 (VCS-16): the IPO record carries the source's own sector, no "new-age tech" tag,
    # so the year's listings as a whole, with "FinLit doesn't sort IPOs by new-age tech" in line one; ipo_ask still reads no kind
    import datetime as _dt
    from finlit.ask.ladder import ipo_ask, ipo_kind_ask, ipo_lines
    q = "How have Indian new-age tech IPOs performed after listing?"
    assert ipo_ask(q) is None and ipo_kind_ask(q) == {"kind": "after", "sme": False, "unsorted": "new-age tech"}
    items = [{"name": "A", "status": "listed", "board": "mainboard", "listingDate": "2026-03-02", "listingPct": 12.5, "issueSizeCr": 900},
             {"name": "B", "status": "listed", "board": "mainboard", "listingDate": "2026-05-02", "listingPct": -3.0, "issueSizeCr": 400}]
    out = ipo_lines(ipo_kind_ask(q), {"items": items}, _dt.date(2026, 12, 28))
    assert out[0].startswith("- FinLit doesn't sort IPOs by new-age tech; across all 2 mainboard IPOs listed in 2026")
    # near misses: a kind it has no word for, advice, and a period-only question (ipo_ask's own)
    assert ipo_kind_ask("How have family-owned companies' IPOs performed after listing?") is None
    assert ipo_kind_ask("Should I apply for new-age tech IPOs?") is None and ipo_kind_ask("How have this year's IPOs done after listing?") is None

def test_foreign_selling_by_sector_is_read_and_the_domestic_side_said_not_held():
    # the coordinator's point 3, ruling 3 (M6-20): FPI flows by sector only; domestic institutions not published by sector
    import datetime as _dt
    from finlit.ask.ladder import sector_flow_ask, sector_flow_lines
    ask = sector_flow_ask("Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?")
    assert ask == {"span": "quarter", "dii": True}
    for q in ("Why are FIIs selling banks?", "Which sectors turned from weak to broad-based strength in November, and was it FII- or DII-led?",
              "Who is buying when FIIs sell: domestic funds or retail?"):
        assert sector_flow_ask(q) is None, q
    data = {"fortnights": [
        {"start": "2026-09-16", "end": "2026-09-30", "status": "ok", "sectors": [{"sector": "Financial Services", "equityNetCr": -5200},
                                                                                {"sector": "Healthcare", "equityNetCr": 1500}]},
        {"start": "2026-09-01", "end": "2026-09-15", "status": "missing"},
        {"start": "2026-07-01", "end": "2026-07-15", "status": "ok", "sectors": [{"sector": "Financial Services", "equityNetCr": -1000}]},
        {"start": "2026-10-01", "end": "2026-10-15", "status": "ok", "sectors": [{"sector": "IT", "equityNetCr": -99999}]}]}
    out = sector_flow_lines(ask, data, _dt.date(2026, 12, 28))
    assert out[0].startswith("- Foreign portfolio investors' net equity investment by sector, Jul–Sep 2026 (2 of its 6 fortnights held)")
    assert "net selling was in Financial Services (₹6,200 Cr)" in out[0] and "net buying in Healthcare (₹1,500 Cr)" in out[0] and "IT" not in out[0]
    assert out[1].startswith("- Domestic institutions' buying and selling is not published by sector")
    # the coordinator (28 Dec 2026, point 3): an empty feed is never "none held" for good, a failed read never "not held"
    empty = sector_flow_lines(ask, {"fortnights": []}, _dt.date(2026, 12, 28))
    assert empty[0].startswith("- FinLit holds no FPI figures by sector for Jul–Sep 2026") and len(empty) == 2
    failed = sector_flow_lines(ask, None, _dt.date(2026, 12, 28))
    assert failed[0].startswith("- FinLit couldn't read NSDL's FPI flows by sector just now") and "doesn't hold" not in failed[0]


def test_an_off_pair_whose_answer_holds_the_asked_subject_with_a_figure_leads_by_that_sentence(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")             # #2900's rule: with the explained answers on only
    # the coordinator's point 3 (XIM-02): an IT-exports FAQ, read as off the subject, holds the services-exports figure asked
    from finlit.ask.asksubject import head_noun
    from finlit.ask.ladder import faq_lead_lines, held_sentence
    assert head_noun("How did India's services exports grow this year?") == "services exports"
    # a list of subjects has no one head (M6-16: "passenger vehicle, two-wheeler and tractor volumes")
    assert head_noun("How did passenger vehicle, two-wheeler and tractor volumes grow in the latest quarter, and who gained market share?") != "tractor volumes"
    line = ("- **Are India's IT exports still growing?** Yes, by the RBI's figures. Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%, and "
            "software services exports were $221.4 bn in FY26. The listed firms' own real growth was slower. (FinLit Learn: Information Technology › "
            "Questions people ask › Are India's IT exports still growing? · 2026-12-20, finlitventures.com/learn/sectors/information-technology#faq)")
    out, gone = faq_lead_lines(["From FinLit Learn:", line], "How did India's services exports grow this year?")
    assert out[1].startswith("- Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%") and not gone
    assert 'FinLit answers this as: "Are India\'s IT exports still growing?"' in out[1]
    # near misses: a subject the answer never names with a figure; a sentence that is a question
    assert held_sentence("What is the Nifty's P/E?", line[2:]) == ""
    assert held_sentence("How did services exports grow?", "**Q?** Did services exports grow in 2026? Yes.") == ""


def test_a_year_alone_is_no_held_figure_and_a_long_sentence_is_read_by_its_clauses():
    from finlit.ask.ladder import held_sentence
    imf = ("**Is global government debt becoming a problem?** The IMF and the ECB both said in late 2026 that high and rising government debt is "
           "pushing up long-term bond yields; FinLit makes no judgement of its own.")
    assert held_sentence("What is India's general government debt to GDP?", imf) == ""
    long = ("Pressures: inflation rose from 6.09% in October, with the CPI's food and beverages group at 8.64% in November (MoSPI); the current "
            "account deficit was 2.0% of GDP in Jul–Sep; general government debt was 84.3% of GDP in 2025 (IMF); and India imports most of the crude "
            "it uses, so oil prices weigh on the import bill.")
    assert held_sentence("What was India's current account deficit as a share of GDP?", long) == "The current account deficit was 2.0% of GDP in Jul–Sep."


def test_the_held_sentence_needs_the_head_as_one_phrase_and_never_carries_the_guards_frame(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")             # #2900's rule: with the explained answers on only
    # run D: ECO-07 ("CPI inflation") took a Core PCE FAQ ("... PCE inflation, not CPI"); COM-07 led with the guard's own frame
    from finlit.ask.ladder import held_sentence
    pce = ("**What is core PCE inflation?** Core PCE inflation is the yearly rise in the price index for personal consumption expenditures; the "
           "Fed's 2% inflation goal is set in terms of PCE inflation, not CPI.")
    assert held_sentence("What was India's CPI inflation last month, and what drove food inflation?", pce) == ""
    framed = ('The closest question FinLit answers is: "What were the services exports of India?" Services exports were $256.8 bn in Apr–Oct '
              '2026, up 9.7%.')
    assert held_sentence("How did India's services exports grow this year?", framed) == "Services exports were $256.8 bn in Apr–Oct 2026, up 9.7%."


_ECO_HEAD = "From FinLit's India economy page:"
_ECO = {
    "usdinr": "- Rupee per US dollar: ₹93.57 (FBIL reference rate, 17 Nov 2026); ₹94.12 monthly average in Nov 2026 [RBI / FBIL, via FinLit's India "
              "economy page · updated 17 Nov 2026]",
    "iip": "- Industrial production: 6.70% (Sep 2026); 7.80% in Aug 2026; 6.10% a year earlier [MoSPI, via FinLit's India economy page · updated "
           "17 Nov 2026]",
    "unemp": "- Unemployment rate: 4.90% (Oct 2026); 5.00% in Sep 2026; 5.20% a year earlier [PLFS / MoSPI, via FinLit's India economy page · "
             "updated 17 Nov 2026]",
    "gdp": "- GDP growth: 7.82%, Q1 FY27 (Apr-Jun 2026); 8.56% in Q4 FY26 (Jan-Mar 2026); 6.86% a year earlier [NSO / MoSPI, via FinLit's India "
           "economy page · updated 17 Nov 2026]",
    "cpi": "- CPI inflation: 6.09% (Oct 2026); 5.54% in Sep 2026; 0.04% a year earlier [MoSPI, via FinLit's India economy page · updated 17 Nov 2026]",
}


def _eco(*keys, what=""):
    return {"kind": "economy", "text": "\n".join([_ECO_HEAD] + [_ECO[k] for k in keys] + ([f"- What it measures: {what} [FinLit's India economy "
                                                                                           "page]"] if what else []))}


@pytest.mark.parametrize("q, keys, first", [
    ("What is the dollar-rupee rate today?", ("usdinr",), "The rupee per US dollar was ₹93.57 (FBIL reference rate, 17 Nov 2026)"),          # CUR-01
    ("What was India's industrial production (IIP) growth last month?", ("iip",), "India's industrial production was 6.7% in Sep 2026; 7.8% in Aug "
                                                                                  "2026; 6.1% a year earlier"),                         # ECO-05
    ("What is India's unemployment rate in the latest labour force survey?", ("unemp",), "India's unemployment rate was 4.9% in Oct 2026; 5.0% in "
                                                                                         "Sep 2026; 5.2% a year earlier"),               # ECO-13
    ("What is India's GDP growth rate?", ("gdp",), "India's GDP growth was 7.8% in Q1 FY27 (Apr-Jun 2026); 8.6% in Q4 FY26"),   # one decimal
    ("What is India's CPI inflation?", ("cpi",), "India's CPI inflation was 6.09% in Oct 2026"),            # CPI: two decimals, as published
    ("What is the dollar-rupee rate today?", ("gdp", "usdinr"), "The rupee per US dollar was ₹93.57"),     # near miss: the asked part leads
])
def test_a_card_header_never_stands_in_line_one(q, keys, first):
    # the coordinator's point 2 (28 Dec 2026): the point that answers leads as a sentence; the header follows as the scope line
    from finlit.ask.answergeneral import card_line_one
    out = card_line_one(_eco(*keys, what="Reference rate."), q)["text"].split("\n")
    assert out[0].startswith(first) and out[0].endswith("updated 17 Nov 2026].") and out[1] == "" and out[2] == "From FinLit's India economy page."
    assert out[3:] and all(x.startswith("- ") for x in out[3:]) and not any(x.startswith("- " + first.split(" was ")[0][-12:]) for x in out[3:])
    assert not any(re.search(r"(?:GDP growth|Industrial production|Unemployment rate): \d+\.\d\d%", x) for x in out)   # as published, everywhere


def test_a_versus_card_leads_with_the_comparison_and_a_card_with_no_answering_point_stays():
    from finlit.ask.answergeneral import card_line_one
    vs = ("Gold against the Nifty 50, from FinLit's stored daily prices:\n"
          "- 20 years is more than FinLit holds: gold's daily prices go back to 25 Dec 2023 and the Nifty 50's daily levels to 27 Dec 2021, so the "
          "comparison covers 25 Dec 2023 to 25 Dec 2026, the span FinLit holds both. [FinLit price history]\n"
          "- Gold: ₹5,837.12 to ₹9,557.59 per gram, +63.7% (+17.9% a year compounded) [MCX futures price (via Dhan); FinLit commodity history]\n"
          "- Nifty 50: 17,178.17 to 22,680.23 points, +32.0% (+9.7% a year compounded) [FinLit index history]\n"
          "- Over the same 3.0 years, gold moved +63.7% and the Nifty 50 +32.0%. [FinLit price history]")                                    # CMD-10
    out = card_line_one({"kind": "versus", "text": vs}, "How has gold performed against the Nifty over 20 years?")["text"].split("\n")
    assert out[0] == "Over the same 3.0 years, gold moved +63.7% and the Nifty 50 +32.0%. [FinLit price history]"
    assert out[2] == "Gold against the Nifty 50, from FinLit's stored daily prices." and out[3].startswith("- 20 years is more than FinLit holds")
    # near misses: a versus card with no point comparing both sides, and a card no point of which answers, keep today's order
    one_side = {"kind": "versus", "text": "\n".join(vs.split("\n")[:4])}
    assert card_line_one(one_side, "How has gold performed against the Nifty over 20 years?") == one_side
    card = _eco("gdp")
    assert card_line_one(card, "What is the repo rate?") == card
    plain = {"kind": "figures", "text": "TCS's revenue rose 8%.\n- Revenue: ₹65,000 Cr"}
    assert card_line_one(plain, "What was TCS's revenue?") == plain


def test_pft17_a_learn_page_asking_the_question_beats_the_card_and_an_impersonal_it_needs_no_subject():
    # the coordinator (28 Dec 2026, PFT-17): with the explained answers on, B82's FAQ (asked word for word) leads and the tax card never beats it
    from finlit.ask import answergeneral as G, taxcards as T
    from finlit.ask.faqlead import answer_line
    q = "Old or new tax regime: which is better for my salary and deductions?"
    assert G.card_gives_way(T.regime_card(q), q)
    other = "New vs old tax regime, which one should I choose?"
    assert not G.card_gives_way(T.regime_card(other), other)              # no page asks this one word for word: the card stays
    said = "It depends on your deductions: at ₹15 lakh the regimes give the same tax with about ₹5.44 lakh of old-regime deductions."
    assert answer_line(said, q, q) == said                                  # "It depends": no subject stands for that "It"
    assert answer_line("It rose 8% in Q2.", "Old or new tax regime: which is better?", q) == ""     # a real "It" with no subject: no line


def test_m6_13_a_share_asked_and_not_held_is_said_first_and_a_rule_line_never_leads():
    # the coordinator (28 Dec 2026, point 3): the US generics share of pharma revenue is not held; a tariff rule never leads in its place
    from finlit.ask import ladder
    from finlit.ask.answergeneral import _cut
    q = "What share of Indian pharma companies' revenue comes from US generics, and how has it changed?"
    assert ladder.share_asked(q) == "the share of Indian pharma companies' revenue that comes from US generics"
    assert ladder.share_asked("What share of capacity do the top five companies hold?") == ""
    cite = " (FinLit Learn: Pharmaceuticals & Biotechnology › Key highlights · 28 Dec 2026, finlitventures.com/learn/sectors/healthcare/x#key)"
    rule = ("- Pharmaceuticals & Biotechnology, Risks and who is most exposed: US tariff rules. The Section 232 tariff of 100% covers specified "
            "patented drugs and leaves generics out." + cite)
    held = "- Revenue of the 25 largest drugmakers rose 12.7% in Jul–Sep 2026 to ₹1,04,943 Cr while their net profit fell 8.6%." + cite
    out = ladder.share_lead(["From FinLit Learn:", rule, held], q)
    # the coordinator (28 Dec 2026): revenue growth is not about the US, so it is never "what it holds"; nothing about the US held: the first
    # half and the page
    assert out[1] == ("- FinLit doesn't hold the share of Indian pharma companies' revenue that comes from US generics; FinLit Learn's page on "
                      "Pharmaceuticals & Biotechnology covers the sector" + cite) and out[2:] == [rule, held]     # the name is the link: the cite
    us = "- US sales at the four large makers that report them ranged from −23% (Dr Reddy's) to +25% (Aurobindo) in Jul–Sep 2026." + cite
    out = ladder.share_lead(["From FinLit Learn:", rule, held, us], q)
    assert out[1] == ("- FinLit doesn't hold the share of Indian pharma companies' revenue that comes from US generics; what it holds: US sales at "
                      "the four large makers that report them ranged from −23% (Dr Reddy's) to +25% (Aurobindo) in Jul–Sep 2026." + cite)
    lower = ladder.share_lead(["From FinLit Learn:", rule, "- Sales in the US fell 8% at Sun Pharma." + cite], q)[1]
    assert "what it holds: sales in the US fell 8%" in lower                              # no capital after "what it holds:"
    lines, _ = ladder.head_lead(["From FinLit Learn:", held, rule], q)
    assert lines[1] == held                                                 # "generics" in a rule line is no reason to lead
    shared = "- Exports made up 41% of revenue in FY26." + cite
    assert ladder.share_lead(["From FinLit Learn:", shared], "What share of Biocon's revenue comes from exports?")[1] == shared   # held: kept
    head, tail = _cut("FinLit doesn't hold the share of X that comes from US generics; what it holds: Revenue of the 25 largest drugmakers rose "
                      "12.7% in Jul–Sep 2026 to ₹1,04,943 Cr while their net profit fell 8.6%, as one-time items and lower US lenalidomide sales "
                      "offset growth in India and contract work.", q)
    assert head.endswith("to ₹1,04,943 Cr.") and tail.startswith("Their net profit fell 8.6%, as one-time items")   # never "As one-time ..." alone


def test_m6_1_very_reads_very_concentrated_and_a_learn_piece_is_cut_at_a_whole_sentence():
    # the coordinator (28 Dec 2026, point 4): "Very." never stands alone, and a piece never ends "largest…."
    from finlit.ask import ladder
    cite = " (FinLit Learn: Cement & Cement Products › Questions people ask › How concentrated is the cement industry? · 28 Dec 2026, x#faq)"
    line = ("- Very. Leaving out Grasim, The India Cements and ACC so that nothing is counted twice, the 46 listed companies in FinLit's data of "
            "17 Dec 2026 are worth ₹ 6,80,330 Cr together; the largest five make up 86.6% of that and UltraTech alone 52.2%. The Aditya Birla "
            "group (UltraTech) and the Adani group (Ambuja and ACC) are the two largest groups." + cite)
    q = "How concentrated is India's cement industry? What share of capacity do the top five companies hold?"
    out = ladder.degree_lead(["From FinLit Learn:", line], q)[1]
    assert out.startswith("- Very concentrated: the 46 listed companies in FinLit's data of 17 Dec 2026 are worth ₹ 6,80,330 Cr together; the "
                          "largest five make up 86.6% of that and UltraTech alone 52.2%. It leaves out Grasim, The India Cements and ACC so that "
                          "nothing is counted twice. The Aditya Birla group")
    plain = line.replace(" › Questions people ask › How concentrated is the cement industry?", " › At a glance")
    assert ladder.degree_lead(["From FinLit Learn:", plain], "Which cement company is largest?")[1] == plain   # no "How X is" asked: kept
    cut = line.replace("the two largest groups.", "the two largest…")
    assert ladder.degree_lead(["From FinLit Learn:", cut], q)[1].endswith("counted twice." + cite)   # never "largest…." mid-sentence


def test_point_6_and_7_the_finding_or_what_is_not_held_leads(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")             # #2900's rule: with the explained answers on only
    # the coordinator (28 Dec 2026, points 6 and 7): DEA-17 says QIPs aren't held, then the block deals; M5-T4 drops "Conditions: none" and
    # leads with the finding; CMD-01 says the cause isn't held in line one and names no Global Desk page while the desk is closed
    import datetime as _d
    from finlit.ask import explain, ladder
    ask = ladder.deals_ask("Which companies raised money through QIPs and block deals this quarter?", _d.date(2026, 12, 22))
    deal = {"day": "20 Dec 2026", "name": "ABC Ltd", "symbol": "ABCL", "client": "XYZ Fund", "side": "SELL", "qty": 1200000, "price": 845.5,
            "valueCr": 101.4}
    got = ladder.deals_lines(ask, {"deals": [deal]}, {"items": []})
    assert got[1] == ("- FinLit's News & filings holds no exchange filing about a QIP this quarter (since 1 Oct 2026) (finlitventures.com/news); the "
                      "largest block deal this quarter was on 20 Dec 2026: ABC Ltd (ABCL), XYZ Fund sell 1,200,000 shares at ₹845.5, ₹101 Cr.")
    assert len(got) == 2
    screen = {"index": {"name": "NIFTY IT", "members": 3}, "quarters": {"compared": "Jun 2026 to Sep 2026"}, "columns": {"fii": "Foreign institutions"},
              "conditions": ["none: every company with figures is listed, the largest move first"],
              "matches": [{"name": "A Ltd", "symbol": "AL", "fii": [12.5, 11.0, -1.5]}, {"name": "B Ltd", "symbol": "BL", "fii": [18.0, 19.4, 1.4]}],
              "matched": 2, "acrossTheIndex": {"fii": {"companies": 2, "rose": 1, "fell": 1, "unchanged": 0, "medianChangePts": -0.05}},
              "source": "filings", "asOf": "28 Dec 2026"}
    lines = ladder.ownership_lines(screen)
    assert not any("Conditions" in x or "Across the" in x for x in lines)
    assert lines[1] == ("- Foreign investors' holding rose at 1, fell at 1 and didn't change at 0 of the 2 Nifty IT companies FinLit has figures for (the "
                        "index has 3); the median change was −0.05 pts; the largest move was A Ltd's, 12.50% → 11.00% (−1.50 pts).")
    tile = {"key": "brent", "label": "Brent crude", "value": 92.14, "unit": "US$/bbl", "source": "EIA daily spot price", "asOf": "2026-11-11"}
    mask = {"keys": ["brent"], "kind": "level", "why": True}
    monkeypatch.setenv(explain.ENV, "on")
    out = ladder.market_lines(mask, {"tiles": [tile]})
    assert out[1].endswith("; FinLit doesn't hold why it moved.") and not any("Global Desk" in x or "/world." in x for x in out)
    monkeypatch.delenv(explain.ENV, raising=False)
    assert ladder.market_lines(mask, {"tiles": [tile]})[-1].startswith("- What drives or moved it")        # switch off: as today


def test_eco_01_growth_by_sector_is_said_from_learn_for_its_own_quarter_and_only_pointed_to_for_another(monkeypatch):
    # the coordinator (28 Dec 2026): the same quarter gives the finding; another quarter only names the page and says which quarter it is;
    # never "driven by"; the page's own table reads as held
    import datetime as _d
    from finlit.ask import answerseries as S
    qd, rows, said = S.learn_sectors()
    assert ("Manufacturing", 9.3) in rows and ("Construction", 9.8) in rows and not any("GDP" in r[0] or "GFCF" in r[0] for r in rows)
    sq = S._Series({"key": "gdp"}, _d.date(2026, 12, 28))
    line, nothold = S._sectors(sq, _d.date(2026, 9, 30), "pct")
    assert line == " By sector, manufacturing grew {sec0} and construction {sec1}."
    assert nothold is None and sq.later[0] == "Growth by sector, Q2 FY27"
    monkeypatch.setattr(S, "learn_sectors", lambda: (qd, [("Agriculture", 3.1), ("Manufacturing", 9.3), ("Mining", -0.4)], said))
    line, _ = S._sectors(S._Series({"key": "gdp"}, _d.date(2026, 12, 28)), _d.date(2026, 9, 30), "pct")
    assert line == " By sector, manufacturing grew {sec1}, the fastest; mining shrank {sec2}, the slowest."
    other = S._Series({"key": "gdp"}, _d.date(2027, 3, 1))
    line, _ = S._sectors(other, _d.date(2026, 12, 31), "pct")
    assert line == ' Growth by sector, for Q2 FY27, is on FinLit Learn\'s page "GDP and GVA" (finlitventures.com/learn/economy/gdp-and-gva).'
    assert "not the latest reading's" in other.later[0] and "driv" not in line
    monkeypatch.setattr(S, "learn_sectors", lambda: None)
    assert S._sectors(S._Series({"key": "gdp"}, _d.date(2026, 12, 28)), _d.date(2026, 9, 30), "pct")[1].startswith("FinLit holds growth for")


def test_fo_expiries_name_the_learn_page_with_its_rule_never_a_date(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")             # #2900's rule: with the explained answers on only
    # the coordinator (28 Dec 2026): the dates stay not held; the options page and SEBI's rule are named
    from finlit.ask import ladder
    ask = {"from": "2026-12-28", "to": "2027-01-03", "when": "this week", "results": False, "expiry": True, "expected": False}
    import asyncio

    class _Gw:
        async def json(self, *a, **k):
            return {"events": []}
    line = next(x for x in asyncio.run(ladder.events_read(_Gw(), ask)) if x.startswith("- F&O expiries"))
    assert line.startswith("- F&O expiries: FinLit's calendars do not hold the exchanges' expiry dates; nothing is guessed.")
    assert "finlitventures.com/learn/economy/options-payoffs-greeks-and-sebi-fo-rules" in line and "26 May 2025" in line
    assert not any(d in line for d in ("30 Dec", "1 Jan", "2027-01"))


def test_cmd_01_brent_takes_the_daily_series_newest_point_never_an_older_figure():
    # the coordinator (28 Dec 2026): brent_d's newest day (22 Dec 2026, US$93.05 live) leads; an older "brent" block never stands in its place
    from finlit.ask import ladder
    macro = {"brent": {"value": 92.14, "date": "2026-11-11"},
             "series": {"brent_d": {"points": [["2026-11-11", 92.14], ["2026-12-21", 92.01], ["2026-12-22", 93.05]]}}}
    tile = next(t for t in ladder.brent_tile(None, macro)["tiles"] if t["key"] == "brent")
    assert (tile["asOf"], tile["value"]) == ("2026-12-22", 93.05)
    newer = {"brent": {"value": 93.4, "date": "2026-12-23"}, "series": {"brent_d": {"points": [["2026-12-22", 93.05]]}}}
    assert next(t for t in ladder.brent_tile(None, newer)["tiles"] if t["key"] == "brent")["asOf"] == "2026-12-23"
    assert ladder.brent_tile(None, {"series": {"brent_d": {"points": []}}}) is None
