"""The whole held answer (the coordinator, 30 Dec 2026): with the explained answers on, a reply led by a Learn FAQ row shows the rest of the
row's own answer after line one, as a designed document; off, today's one-sentence reply."""
import pytest

from finlit.ask import answerdoc, answergeneral, ladder, wholeanswer

ANSWER = ("Inflation is the rise in prices over time, so savings lose buying power when they earn less than it. "
          "In India it is measured by the Consumer Price Index. "
          "This index tracks a fixed basket of goods. "
          "The effect is worked out with the real return: real return = (1 + return) / (1 + inflation) - 1. "
          "For example, money earning 3% while prices rise 6% loses about 2.8% of its buying power a year. "
          "But the index is an average, and a household's own basket can differ. "
          "How a fixed deposit's interest is taxed is in the answer on how interest from a fixed deposit is taxed. "
          "The table above shows the latest reading.")


def test_the_parts_in_their_order():
    got = wholeanswer.parts(ANSWER, "Inflation is the rise in prices over time, so savings lose buying power when they earn less than it.")
    assert got["meaning"] == ["In India it is measured by the Consumer Price Index. This index tracks a fixed basket of goods.",   # joined: "This"
                              "The effect is worked out with the real return: real return = (1 + return) / (1 + inflation) - 1."]
    assert got["example"] == ["For example, money earning 3% while prices rise 6% loses about 2.8% of its buying power a year."]
    assert got["watch"] == ["But the index is an average, and a household's own basket can differ."]
    assert got["follow"] and got["follow"][0].lower().startswith("how interest from a fixed deposit is taxed")   # the pointer: a follow-up
    assert not any("above" in x or "the answer on" in x for k in ("meaning", "example", "watch") for x in got[k])


def test_another_line_one_or_one_sentence_adds_nothing():
    assert wholeanswer.parts(ANSWER, "A different first sentence altogether, from another row.") is None
    assert wholeanswer.parts("Only one sentence here.", "Only one sentence here.") is None


def test_an_advice_sentence_is_left_out(monkeypatch):
    import finlit.ask.service as service
    monkeypatch.setattr(service, "reads_like_advice", lambda t, *a: "you should buy" in t)
    got = wholeanswer.parts("A first sentence that explains. So you should buy it now. A second thought stands.", "A first sentence that explains.")
    assert got["meaning"] == ["A second thought stands."]


@pytest.mark.parametrize("text, claim", [
    ("Short enough to stand bold whole.", "Short enough to stand bold whole."),
    ("The figures show the quarter that has passed, while the commentary hints at the next ones, which is what the share price looks ahead to.",
     "The figures show the quarter that has passed,"),
])
def test_a_point_is_the_whole_sentence_claim_then_meaning(text, claim):
    c, rest = wholeanswer.split_claim(text)
    assert c == claim and len(c) <= answerdoc.CLAIM and " ".join(x for x in (c, rest) if x) == text


LEAD = {"role": "lead", "kind": "faq", "date": "26 Dec 2026",
        "text": "**What is an earnings call, and why does management's commentary move shares?** An earnings call is a meeting, by phone or video, "
                "where a company's managers explain its results to analysts and investors and answer their questions; what they say about demand, "
                "margins, orders and plans can move the share as much as the figures.",
        "source": "FinLit Learn: Company statements for beginners: ROE and ROCE, book value and P/B, profit and cash, equity and debt › Questions "
                  "people ask › What is an earnings call, and why does management's commentary move shares?",
        "link": "finlitventures.com/learn/economy/company-statements-for-beginners#faq"}


def test_on_the_row_grows_off_it_stays(monkeypatch):
    q = "What is an earnings call, and why does management's commentary move shares?"
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    off = answergeneral.general(q, [LEAD])
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    on = answergeneral.general(q, [LEAD])
    assert off is not None and on is not None
    assert not any(b["kind"] == "points" for b in off["blocks"])
    pts = next(b for b in on["blocks"] if b["kind"] == "points")
    assert pts["title"] == "What it means" and len(pts["items"]) == 2
    assert answerdoc.to_text(on).split("\n")[0] == answerdoc.to_text(off).split("\n")[0]      # line one unchanged
    assert not answerdoc.validate(on)
