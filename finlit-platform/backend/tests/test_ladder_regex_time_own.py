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
