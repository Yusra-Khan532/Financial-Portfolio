"""CodeQL (23 Dec 2026, a HIGH alert on #2349: "polynomial regular expression used on uncontrolled data" at _OWNER_MOVE): every pattern the
no-key ladder runs on a member's question finishes fast on long, repetitive input, and the ownership questions still parse the same."""
from __future__ import annotations

import re
import time

from finlit.ask import ladder

# each a unit repeated: the patterns are timed at n and 4n repeats; a linear pattern takes about 4 times as long, a polynomial one 16 times or more
UNITS = ["\t\t", " ", "a ", "rise ", "rise \t", "rose by more than ", "between Jan ", "1 ", "\t1\t", "**x** ", "growth FY21 ", "analysts cover ",
         "cement ", "what is a ", "ex-", "deposit ", "promoter holding rose \t\t"]
N = 1500


def patterns():
    def walk(name, v, depth=0):
        if isinstance(v, re.Pattern):
            yield name, v
        elif depth < 3 and isinstance(v, (tuple, list)):
            for i, x in enumerate(v):
                yield from walk(f"{name}[{i}]", x, depth + 1)
        elif depth < 3 and isinstance(v, dict):
            for k, x in v.items():
                yield from walk(f"{name}[{k}]", x, depth + 1)
    for k, v in vars(ladder).items():
        yield from walk(k, v)


def _took(rx, s):
    t = time.perf_counter()
    list(rx.finditer(s))
    return time.perf_counter() - t


def test_every_ladder_pattern_grows_linearly_on_pathological_input():
    slow = []
    for name, rx in patterns():
        for u in UNITS:
            small, big = _took(rx, u * N), _took(rx, u * N * 4)
            if big > 0.02 and big > 10 * max(small, 1e-4):
                big = _took(rx, u * N * 4)                                   # timed again: a pause of the machine is not the pattern
                if big > 0.02 and big > 10 * max(small, 1e-4):
                    slow.append((name, u, round(small, 4), round(big, 4)))
    assert not slow, slow


def test_the_ownership_screen_reads_a_pathological_question_fast_and_parses_t2_t4_q9_the_same():
    t = time.perf_counter()
    ladder.ownership_ask("Which Nifty 50 companies saw promoter holding rise by " + "\t\t" * 20000 + " 2 percentage points?")
    ladder.ownership_ask("Nifty 50 promoter holding " + "rose by more than " * 3000)
    assert time.perf_counter() - t < 0.5
    q = "In the Nifty 50, which companies saw FII holding rise\tby  more than\n2 percentage points between June 2025 and September 2026?"
    got = ladder.ownership_ask(q)
    assert got and got["where"] == "fii>2" and got["index"]


def test_the_meaning_checks_collapse_whitespace_once_and_read_a_run_of_tabs_fast_and_the_same():
    """CodeQL on #2697 (26 Dec 2026): asks_meaning's two tails and _asked_term's "what is the" check matched a \\s run on the member's text;
    the text is collapsed once now. A run of tabs or spaces reads fast, and a question with odd whitespace answers as with single spaces."""
    label = next(iter(dict(ladder.SUBJECTS)))
    for run in ("\t" * 20000, " " * 20000, "\t \n" * 7000):
        t = time.perf_counter()
        ladder.asks_meaning(f"What is {label}{run}of", label)
        ladder.asks_meaning(f"What does {label}{run}ratio{run}mean", label)
        ladder._asked_term(f"{run}what is{run}the{run}x", named=True)
        assert time.perf_counter() - t < 0.2
    for a, b in ((f"What is the {label}\t of  TCS?", f"What is the {label} of TCS?"),
                 (f"What does {label}\t\tmean?", f"What does {label} mean?")):
        assert ladder.asks_meaning(a, label) == ladder.asks_meaning(b, label)
    assert ladder._asked_term("What  is\tthe promoter holding?", named=True) is None
    assert ladder._asked_term("What is the promoter holding?", named=True) is None
