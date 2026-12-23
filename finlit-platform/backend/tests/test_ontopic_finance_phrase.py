"""CBK-10 (dry run 2, 23 Dec 2026): "What is the neutral interest rate, and where do central banks think it is?" scored its own Learn FAQ
answer 0, so the member got "not held". "interest", "rate" and "bank" are kept out of _FINANCE ("bank of the river"), so the question was read
as a general one and needed "central" in the line too. A finance pair ("central bank", "interest rate") now only stops asking for its own
words: the question's other words ("neutral") still decide, so a line on interest rates or central banks in general stays off topic."""
from finlit.ask import ontopic as O

Q = "What is the neutral interest rate, and where do central banks think it is?"
CITE = " (FinLit Learn: Central bank meetings and the neutral rate › Questions people ask · 23 Dec 2026, finlitventures.com/learn/economy/x)"


def _score(line: str, q: str = Q) -> float:
    return O.on_topic(q, "Answer\n- " + line + CITE)


def test_its_own_faq_answer_is_on_topic():
    assert _score("The neutral interest rate is the policy rate that neither speeds up nor slows the economy once inflation is at target. "
                  "Fed officials' median long-run rate is 3.4%.") >= O.ON_TOPIC
    assert _score("The neutral rate is the policy rate at which monetary policy neither pushes growth up nor holds it back once inflation is "
                  "at target; it is estimated by models, never observed.") >= O.ON_TOPIC


def test_a_line_on_rates_or_central_banks_in_general_stays_off_topic():
    assert _score("Lodha Developers' net profit rose 28.4% in Jul–Sep 2026 on interest rate cuts.") == 0.0
    assert _score("Central banks in Asia raised the interest rate by 25 bp in 2026.") == 0.0
    assert _score("The river bank flooded in 2026 at a high rate.") == 0.0


def test_general_questions_with_the_words_stay_general():
    # the pair is only finance together: "bank" and "rate" alone still ask a general question its own words
    assert O.on_topic("What is the heart rate of a river otter?", "Answer\n- The policy rate is 5.25% at the RBI." + CITE) == 0.0
    assert O.on_topic("What do you think about the river bank in Delhi?", "Answer\n- Bank credit grew 11.2% in 2026." + CITE) == 0.0
