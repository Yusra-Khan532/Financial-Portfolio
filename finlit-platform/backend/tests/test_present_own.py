"""present.tidy (A14's audit of 27 Dec 2026, F1, F5, F9; OWN-AI): behind ASK_EXPLAIN a no-model reply has no fixed intro line, writes a date
one way ("26 Dec 2026") and never ends a line at "…". Switch off, the reply is main's to the byte."""

from __future__ import annotations

import asyncio
import types

from finlit.ask import explain, ladder, present

INTRO = ladder.DATA_INTRO_NO_MODEL


def test_f1_the_fixed_intro_line_and_its_blank_line_are_dropped():
    assert present.tidy(f"{INTRO}\n\n- Repo rate: 5.50%.", (INTRO,)) == "- Repo rate: 5.50%."
    assert present.tidy(INTRO, (INTRO,)) == INTRO           # never empty


def test_f5_a_date_is_written_one_way_and_a_date_inside_a_link_is_left():
    assert present.day("2026-12-26") == "26 Dec 2026" and present.day("2026-13-40") == "2026-13-40"
    got = present.dates_in("as of 2026-12-26 (finlitventures.com/stocks/X?d=2026-12-26, https://x.example/2026-12-26/a)")
    assert got == "as of 26 Dec 2026 (finlitventures.com/stocks/X?d=2026-12-26, https://x.example/2026-12-26/a)"
    assert present.dates_in("from 2026-12-01 to 2026-12-26") == "from 1 Dec 2026 to 26 Dec 2026"
    assert present.dates_in("ISIN INE002A01018, 12-2026, FY2026-27") == "ISIN INE002A01018, 12-2026, FY2026-27"


def test_f9_a_cut_line_ends_at_its_last_full_sentence():
    got = present.tidy("- Cement demand grew 6% in the quarter. Housing drove most of it while roads…")
    assert got == "- Cement demand grew 6% in the quarter."
    assert "…" not in got


def test_no_model_tidies_with_the_switch_on_and_is_main_s_with_it_off(monkeypatch):
    raw = f"{INTRO}\n\n- Price: ₹300, as of 2026-12-26.\n- It grew 6% in the quarter. Then it…"

    async def inner(*a, **k):
        return {"rung": "data", "text": raw, "calls": [], "tools": [], "pages": []}

    monkeypatch.setattr(ladder, "_no_model", inner)
    monkeypatch.setattr(explain, "on", lambda: False)
    assert asyncio.run(ladder.no_model(None, "q", intro=INTRO))["text"] == raw
    monkeypatch.setattr(explain, "on", lambda: True)
    assert asyncio.run(ladder.no_model(None, "q", intro=INTRO))["text"] == "- Price: ₹300, as of 26 Dec 2026.\n- It grew 6% in the quarter."


# ---------------------------------------------------------------- A14's audit replies (tests/bench fullchain, ASK_EXPLAIN on)

def test_f5_a14s_price_card_and_learn_cite_dates_are_written_one_way():
    card = "- Price: ₹300 (-0.60% on the day), as of 2026-12-26 (FinLit's RATH company page, finlitventures.com/stocks/RATH)"
    assert present.tidy(card) == "- Price: ₹300 (-0.60% on the day), as of 26 Dec 2026 (FinLit's RATH company page, finlitventures.com/stocks/RATH)"
    cite = "- P/E compares price with profit. (FinLit Learn: Banks > Valuation in context · 2026-12-17, finlitventures.com/learn/banks#v)"
    assert "· 17 Dec 2026, finlitventures.com/learn/banks#v)" in present.tidy(cite)


def test_f9_end_cut_ends_a14s_three_cut_lines_at_a_sentence_or_clause_with_their_cite():
    l19 = ("- Wipro Enterprises' rating rationale of 16 Dec 2024 said muted rural off-take weighed on its Indian consumer business in FY24, when "
           "its consumer care and lighting sales grew 3%, and CavinKare changed its distribution in FY2025 to raise rural… (FinLit Learn: FMCG › "
           "Rural demand · 26 Dec 2026)")
    assert present.end_cut(l19) == ("- Wipro Enterprises' rating rationale of 16 Dec 2024 said muted rural off-take weighed on its Indian consumer business "
                                 "in FY24, when its consumer care and lighting sales grew 3%. (FinLit Learn: FMCG › Rural demand · 26 Dec 2026)")
    l19b = ("- Consumer inflation was 6.09% that month, which matters because a household whose budget is squeezed by prices may buy smaller "
            "packs… (FinLit Learn: FMCG › Inflation)")
    assert present.end_cut(l19b).endswith("may buy smaller packs. (FinLit Learn: FMCG › Inflation)")
    l21 = "- Next is fee income: charges on payments, cards, loan processing,… (FinLit Learn: Banks › Income · 26 Dec 2026)"
    assert present.end_cut(l21) == "- Next is fee income: charges on payments, cards, loan processing. (FinLit Learn: Banks › Income · 26 Dec 2026)"
    for line in (l19, l19b, l21):
        assert "…" not in present.end_cut(line)


def test_f9_tidy_ends_a_cut_line_at_its_sentence_or_clause_only_until_the_grader_reads_word_forms():
    faq = ("- SVB failed because its board did not manage its risks: it tripled in size on uninsured deposits, put them into long bonds "
           "that lost value as rates rose, and lost over $40 billion… (FinLit Learn: Why banks fail › Questions people ask › What caused "
           "past bank failures? · 23 Dec 2026)")
    assert present.tidy(faq) == faq                     # no sentence or "; " before the cut: as main shows it (end_cut waits: see present)
    two = "- Fee income rose 9%. It came from cards and loan processing,… (FinLit Learn: Banks)"
    assert present.tidy(two) == "- Fee income rose 9%. (FinLit Learn: Banks)"


CARD = ("**Megh Infosoft Ltd** (MEGH), Information Technology · IT - Software\n- Price: ₹812 (+0.40% on the day), as of 26 Dec 2026\n"
        "**Sindhu Bank Ltd** (SINDHU), Financial Services · Banks\n- Price: ₹64 (-1.10% on the day), as of 26 Dec 2026")


def test_f8_a_reply_that_is_an_earlier_answer_again_is_found():
    assert present.repeats(CARD, [CARD]) and present.repeats(CARD, ["something else", CARD])
    gap1 = ('FinLit does not hold a figure that answers this directly on "What is happening with crude oil prices?":\n'
            "- Brent crude: $71.20 a barrel, as of 26 Dec 2026 (Global markets)\n- Crude oil moves the costs of paints, tyres and airlines (FinLit Learn)")
    gap3 = gap1.replace("What is happening with crude oil prices?", "Explain that to me like I am a beginner. (about crude oil)")
    assert present.repeats(gap3, ["Listed companies most exposed: …", gap1])
    assert not present.repeats("- Repo rate: 5.50%, as of 5 Dec 2026", [CARD])
    assert present.nothing_new(gap3).endswith("FinLit found nothing to add to its earlier answer above.")
    assert present.nothing_new(gap3).startswith('FinLit does not hold a figure that answers this directly on "Explain that')


def test_f8_no_model_answers_again_without_the_card_then_says_nothing_new_is_held(monkeypatch):
    seen = []

    async def inner(gw, q, cards=True, **k):
        seen.append(cards)
        return {"rung": "data", "text": CARD if cards else "- Megh Infosoft and Sindhu Bank sit in two sectors: IT and banks.", "calls": [],
                "tools": [], "pages": []}

    monkeypatch.setattr(ladder, "_no_model", inner)
    monkeypatch.setattr(explain, "on", lambda: True)
    got = asyncio.run(ladder.no_model(None, "Which sectors am I missing?", earlier=[("Which sectors do I hold?", CARD)]))
    assert seen == [True, False] and got["text"] == "- Megh Infosoft and Sindhu Bank sit in two sectors: IT and banks."

    async def same(gw, q, cards=True, **k):
        return {"rung": "data", "text": CARD, "calls": [], "tools": [], "pages": [], "followups": ["What is P/E?", "Who owns MEGH?"]}

    monkeypatch.setattr(ladder, "_no_model", same)
    got = asyncio.run(ladder.no_model(None, "Which sectors am I missing?", earlier=[("Which sectors do I hold?", CARD)]))
    assert got["text"] == "FinLit found nothing to add to its earlier answer above." and "followups" not in got
    monkeypatch.setattr(explain, "on", lambda: False)
    assert asyncio.run(ladder.no_model(None, "Which sectors am I missing?", earlier=[("Which sectors do I hold?", CARD)]))["text"] == CARD


def test_f16_a_chip_the_reply_already_answers_is_dropped():
    text19 = ("- **Is rural or urban demand stronger?** Rural demand grew faster than urban in the September quarter. (FinLit Learn: FMCG › "
              "Questions people ask › Is rural or urban demand stronger?)")
    assert present.chips(["Is rural or urban demand stronger?"], text19) == []
    text22 = "What it means\n- Capital adequacy ratio (CAR): a bank's capital as a share of its risk-weighted assets."
    assert present.chips(["What is Capital adequacy ratio?", "What is GST?"], text22) == ["What is GST?"]
    assert present.chips(["What is ROE?"], "- ROE of 14% is above the sector's 12%.") == ["What is ROE?"]   # used, not explained


def test_earlier_answers_are_the_assistant_turns_newest_first_each_with_its_question():
    from finlit.ask import carryover
    hist = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "one"}, {"role": "user", "content": "b"},
            {"role": "assistant", "content": "two"}]
    assert carryover.earlier_answers(hist) == [("b", "two"), ("a", "one")] and carryover.earlier_answers([]) == []


def test_f8_the_same_question_again_or_a_request_to_reword_is_answered_again(monkeypatch):
    # the coordinator's review of #2774: a re-ask ("What is Titan's price?" twice, a chip pressed twice) is answered again; "explain that
    # simply" asks for another form, and "nothing to add" is no answer to it
    seen = []

    async def same(gw, q, cards=True, **k):
        seen.append(cards)
        return {"rung": "data", "text": CARD, "calls": [], "tools": [], "pages": []}

    monkeypatch.setattr(ladder, "_no_model", same)
    monkeypatch.setattr(explain, "on", lambda: True)
    got = asyncio.run(ladder.no_model(None, "which sectors am I missing", earlier=[("Which sectors am I missing?", CARD)]))
    assert got["text"] == present.tidy(CARD, (ladder.DATA_INTRO_NO_MODEL,)) and seen == [True]
    for q in ("Explain that simply", "Can you make it shorter?", "Say it in more detail"):
        seen.clear()
        got = asyncio.run(ladder.no_model(None, q, earlier=[("Which sectors am I missing?", CARD)]))
        assert "nothing to add" not in got["text"] and seen == [True], q
    assert not present.asks_reword("Which sectors am I missing?")


def test_f8_both_passes_share_one_deadline(monkeypatch):
    calls = []

    async def slow(gw, q, cards=True, seconds=12.0, **k):
        calls.append((cards, seconds))
        return {"rung": "data", "text": CARD, "calls": [], "tools": [], "pages": []}

    monkeypatch.setattr(ladder, "_no_model", slow)
    monkeypatch.setattr(explain, "on", lambda: True)
    clock = iter([100.0, 104.0])                                    # the first pass took 4 s of 12: the second gets what is left
    monkeypatch.setattr(ladder, "time", types.SimpleNamespace(monotonic=lambda: next(clock)))
    asyncio.run(ladder.no_model(None, "Which sectors am I missing?", seconds=12.0, earlier=[("Which sectors do I hold?", CARD)]))
    assert calls[0] == (True, 12.0) and calls[1][0] is False and abs(calls[1][1] - 8.0) < 1e-9
    calls.clear()
    clock = iter([100.0, 110.5])                                    # 1.5 s left: the second pass is not tried
    monkeypatch.setattr(ladder, "time", types.SimpleNamespace(monotonic=lambda: next(clock)))
    got = asyncio.run(ladder.no_model(None, "Which sectors am I missing?", seconds=12.0, earlier=[("Which sectors do I hold?", CARD)]))
    assert calls == [(True, 12.0)] and got["text"] == "FinLit found nothing to add to its earlier answer above."
