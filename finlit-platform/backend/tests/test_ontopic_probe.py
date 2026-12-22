"""The coordinator's launch bar for the serve-time on-topic guard (22 Dec 2026): no off-topic general question answered with an excerpt, and no
genuine finance answer newly refused. The probe (tests/fixtures/ontopic_probe.json): 207 general questions (sport, history, geography, food,
films, people, science, trivia, with "world", "India", "market", "price", "bank of the river", "share a meal", "interest in music" on purpose),
each tested against every one of 327 Learn lines FinLit's own path served (the worst case), and 200 finance questions with a genuine answer line;
plus held-out sets of 50 and 50 written after the rule was tuned. The three finance answers that shared no word with their question ("How is
the stock market doing today?" answered "The Nifty 50 closed at ...") are shown since the market's own names were joined (the Nifty and the
Sensex are "the market", worth is value, market cap is a company's value, passenger vehicles are cars): none is refused now."""
import json
from pathlib import Path

from finlit.ask import ontopic as O

P = json.loads((Path(__file__).parent / "fixtures" / "ontopic_probe.json").read_text(encoding="utf-8"))
INTRO = "Here is what FinLit's own data shows on this, each with its source (answered from FinLit's data, without a written answer):\n"


def _served(question):
    return [line for line in P["lines"] if O.on_topic(question, INTRO + "- " + line) >= O.ON_TOPIC]


def test_no_off_topic_question_is_answered_with_any_learn_line():
    leaks = {q: _served(q)[0][:100] for q in P["offtopic"] + P["heldout_offtopic"] if _served(q)}
    assert not leaks, leaks


def test_every_genuine_finance_answer_is_shown():
    refused = [f["q"] for f in P["finance"] + P["heldout_finance"] if O.on_topic(f["q"], INTRO + "- " + f["a"]) < O.ON_TOPIC]
    assert refused == P["known_refused"], refused
