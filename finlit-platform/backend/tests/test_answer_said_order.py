"""Which part of a call stands first (ask/answersaid.py): the company run of 28 Dec 2026, COM-10 and BNK-10. The company and its call are made up."""
import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answersaid as S
from test_answer_said import _call, blocks

VOL = "Is the company's growth coming from volume, price or acquisitions?"
RURAL = "Rural demand picked up again this quarter and the season was good, helped by a good monsoon and higher crop prices."
PRICE = "We took a price increase of about 3% in the quarter."


def first(doc):
    return D.said(blocks(doc, "verdict")[0]["text"], doc["cells"])


def told(*said, order=("demand", "margins")):
    pts = {k: [{"point": q.split(": ", 1)[1].rstrip("."), "page": n, "quote": q.split(": ", 1)[1]}] for n, (k, q) in enumerate(zip(order, said), 3)}
    return S.company(_call(list(said), pts), VOL)


def test_the_price_rise_is_the_answer_and_what_was_not_mentioned_follows():
    doc = told("Asha Rao: " + RURAL, "Vikram Sen: " + PRICE)
    line = first(doc)
    assert D.validate(doc) == [] and "price increase of about 3%" in line and "rural" not in line.lower()
    assert line.index("3%") < line.index("didn't mention acquisitions") and line.endswith("The call didn't mention acquisitions.")
    assert RURAL in D.to_text(doc)                         # the background stays, under it
    assert D.words_in(blocks(doc, "verdict")[0]["text"], doc["cells"]) <= 45


def test_with_acquisitions_spoken_of_nothing_is_said_of_them():
    doc = told("Vikram Sen: " + PRICE, "Asha Rao: We also completed one acquisition in the south.")
    assert "didn't mention" not in first(doc) and "3%" in first(doc)


@pytest.mark.parametrize("q,moved", [(PRICE, True), ("Volumes grew 6% in the quarter.", True), ("Growth was led by volume.", True), ("We raised prices twice.", True),
                                     ("Pricing is reviewed every month.", False), ("Rural demand picked up.", False), ("Our share price is up this year.", False), (RURAL, False)])
def test_what_counts_as_a_move_in_price_or_volume(q, moved):
    assert S._moved(q) is moved


CREDIT = "What is the bank's credit cost trend, and what is management guiding?"
AHEAD = "Asha Rao: And we are reasonably comfortable with the credit cost outlook for FY28."
DOC = {"link": "https://nsearchives.nseindia.com/corporate/KAPPA_deck.pdf", "title": "Kappa Foods: investor presentation", "filed": "2026-10-28", "page": 9}


def held(*rows):
    return {"company": {"kpis": {"credit_cost": [{"value": v, "periodEnd": e, "quarter": q, "document": DOC} for v, e, q in rows]}}}


THREE = held((0.48, "2026-09-30", "Q2 FY27"), (0.52, "2026-03-31", "Q4 FY26"), (0.50, "2026-06-30", "Q1 FY27"))


def bank(call=True, **more):
    w = {**_call([AHEAD]), **more}
    return w if call else {**w, "call": None, "cards": []}


def test_the_credit_cost_comes_first_and_the_guidance_in_the_speaker_s_words_after_it():
    doc = S.company(bank(registry=THREE), CREDIT)
    assert D.validate(doc) == [] and first(doc).startswith("Kappa's credit cost was 0.48% in Q2 FY27, against 0.52% in Q4 FY26. On the call of")
    assert "the credit cost outlook for FY28" in first(doc) and D.words_in(blocks(doc, "verdict")[0]["text"], doc["cells"]) <= 45
    assert "Q4 FY26 0.52%, Q1 FY27 0.50%, Q2 FY27 0.48%" in D.to_text(doc)
    one = S.company(bank(registry=held((0.48, "2026-09-30", "Q2 FY27"))), CREDIT)
    assert D.validate(one) == [] and first(one).startswith("Kappa's credit cost was 0.48% in Q2 FY27. On")


def test_a_half_that_is_missing_is_named():
    assert first(S.company(bank(), CREDIT)).startswith("FinLit doesn't hold Kappa's credit cost by quarter. On the call of")
    assert first(S.company(bank(registry_broke=True), CREDIT)).startswith("FinLit couldn't read Kappa's credit cost by quarter just now. On")
    doc = S.company(bank(call=False, registry=THREE), CREDIT)
    assert D.validate(doc) == [] and "0.48% in Q2 FY27" in first(doc) and "hasn't read a call" in first(doc) and "Q1 FY27 0.50%" in D.to_text(doc)
    doc = S.company(bank(call=False), CREDIT)
    assert D.validate(doc) == [] and first(doc).startswith("FinLit doesn't hold Kappa's credit cost by quarter. FinLit hasn't read a call")


@pytest.mark.parametrize("q", ["What did management say about credit cost on the last call?", "What did management say about demand on the call?"])
def test_a_question_that_asks_no_trend_gets_none(q):
    assert "by quarter" not in first(S.company(bank(registry=THREE), q)) and "0.48%" not in first(S.company(bank(registry=THREE), q))


def test_a_point_that_opens_on_an_article_goes_on_in_small_letters():
    assert S._lower_first("A price increase was taken") == "a price increase was taken" and S._lower_first("ARPU rose") == "ARPU rose"
