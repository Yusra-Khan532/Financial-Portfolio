"""Task #867 (the owner's signed-in check of 22 Dec 2026): an answer never contradicts its own figures (ask/claims.py, run in ask/api.py).
(c) TCS's dividend was called "unchanged" beside ₹12 and ₹11; (d2) UltraTech's 210.1 mtpa and 46.1 mtpa sat beside management's 240 mt and were
never reconciled."""
import inspect

from finlit.ask import api, claims
from own_cpu import own_cpu


def test_unchanged_beside_two_different_amounts_loses_the_claim():
    for was, now in (
        ("- Interim dividend ₹12 a share, unchanged from ₹11 last year", "- Interim dividend ₹12 a share, against ₹11 last year"),
        ("- The dividend was unchanged at ₹12 (₹11 a year ago)", "- The dividend was at ₹12 (₹11 a year ago)"),
        ("- Dividend ₹12 against ₹11, unchanged", "- Dividend ₹12 against ₹11"),
        ("- The payout ratio is the same as last year: 41% against 44%", "- The payout ratio compares with last year: 41% against 44%"),
    ):
        text, n = claims.unchanged_claims(was)
        assert n == 1 and text == now, (was, text)


def test_a_true_unchanged_and_unrelated_amounts_are_left_alone():
    same = [
        "- Interim dividend ₹11 a share, unchanged from ₹11 last year",                  # truly unchanged
        "- Revenue ₹2,40,893 Cr; the dividend was unchanged at ₹11",                      # one amount per unit near the claim; Cr against ₹ plain
        "- Net profit ₹48,553 Cr, flat; dividend ₹11",                                     # far apart: not one measure at two dates
        "- Dividend ₹12 against ₹11",                                                       # no claim
    ]
    for t in same:
        assert claims.unchanged_claims(t) == (t, 0), t


def test_parts_that_do_not_add_up_to_a_total_get_one_arithmetic_note():
    ans = ("UltraTech's grey cement capacity is 210.1 mtpa.\n"
           "- 46.1 mtpa is under construction\n"
           "- Management guides to 240 mt by FY28\n\n"
           "Sources: UltraTech investor presentation, Q2 FY27")
    text, note = claims.parts_and_total(ans)
    assert note == "Note: 210.1 + 46.1 = 256.2 mtpa, which differs from the 240 mtpa also given above."
    assert text.endswith(note + "\n\nSources: UltraTech investor presentation, Q2 FY27")          # above the Sources line
    assert claims.parts_and_total(text) == (text, None)                                                # said once


def test_figures_that_add_up_or_are_not_capacities_get_no_note():
    same = [
        "Capacity 210.1 mtpa.\n- 29.9 mtpa being added\n- 240 mtpa by FY28",                 # 210.1 + 29.9 = 240: they add up
        "Capacity 210.1 mtpa.\n- Management guides to 240 mtpa",                                # two figures only
        "Revenue ₹210 Cr, profit ₹46 Cr and assets ₹240 Cr.",                                   # not capacities
        "Capacity 100 MW, 900 MW under way and 5,000 MW planned.",                              # nothing near a sum
    ]
    for t in same:
        assert claims.parts_and_total(t) == (t, None), t


def test_a_long_table_of_capacities_is_read_quickly():
    import time
    big = "\n".join(f"- Plant {i}: {100 + i * 7.3:.1f} MW" for i in range(2000))
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        claims.parts_and_total(big)
    assert took() < 0.5


def test_both_run_on_every_answer():
    src = inspect.getsource(api)
    assert "claims.unchanged_claims(result[\"text\"])" in src and "claims.parts_and_total(consistent)" in src
