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


# The coordinator (26 Dec 2026): the check failed in 2 of KC-1's 4 full runs on a loaded machine (_POLICY_NOT, _OWNER_MOVE, _INDEX_NOT at 10 to
# 12 times), while each pattern, timed alone, doubles exactly when the text doubles: the measuring was unsteady, not the patterns. So the time is
# CPU time (a process waiting for the CPU is not the pattern) and the best of three for BOTH texts (the short one was timed once). The limits
# (0.02 s, 10 times), N, the units and the patterns are unchanged. Each unit is also timed after PREFIXES: a pattern can be quadratic only once
# its match has started (CodeQL's _OWNER_MOVE before its fix, OLD_OWNER_MOVE below, is linear on "rise " repeated but quadratic after
# "rise by"), and the unit repeated alone never starts it.
PREFIXES = ("", "rise by")
TIMES = 3


def _took(rx, s):
    best = None
    for _ in range(TIMES):
        t = time.process_time()
        list(rx.finditer(s))
        took = time.process_time() - t
        best = took if best is None else min(best, took)
    return best


def _slow(rx, u, prefix=""):
    """(small, big) when the pattern takes more than 0.02 s on 4N units and more than 10 times its time on N; else None."""
    small, big = _took(rx, prefix + u * N), _took(rx, prefix + u * N * 4)
    return (round(small, 4), round(big, 4)) if big > 0.02 and big > 10 * max(small, 1e-4) else None


def test_every_ladder_pattern_grows_linearly_on_pathological_input():
    slow = []
    for name, rx in patterns():
        for prefix in PREFIXES:
            for u in UNITS:
                got = _slow(rx, u, prefix)
                if got:
                    slow.append((name, prefix + u, *got))
    assert not slow, slow


# _OWNER_MOVE as it was before the CodeQL fix (#2349, 23 Dec 2026): "\bby\s+" then "\s*" both take a run of spaces, so a failing match tries
# every split of it
OLD_OWNER_MOVE = re.compile(
    r"\b(?P<verb>rise|rises|rose|risen|rising|increase[ds]?|increasing|gain(?:ed|s)?|up|raised?|fall|falls|fell|fallen|falling|"
    r"drop(?:ped|s)?|decline[ds]?|declining|cut|down|decrease[ds]?|reduced?)\b[^.?;]{0,45}?(?:\bby\s+)?(?:more than|over|above|at least)?"
    r"\s*(?P<n>\d+(?:\.\d+)?)\s*(?:percentage points?|pp|pts?|points?|%)", re.I)


def test_the_check_still_catches_a_known_quadratic_pattern():
    """The steadier measure loosens nothing: the pattern CodeQL flagged fails the very check above, on the inputs it walks."""
    caught = [(prefix + u, got) for prefix in PREFIXES for u in UNITS if (got := _slow(OLD_OWNER_MOVE, u, prefix))]
    assert caught, "the check no longer catches the pre-fix _OWNER_MOVE"
    assert not _slow(ladder._OWNER_MOVE, " ", "rise by") and not _slow(ladder._OWNER_MOVE, "\t\t", "rise by")    # and the fixed one passes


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
