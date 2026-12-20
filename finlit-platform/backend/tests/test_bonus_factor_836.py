"""Task #836: the read-only measurement script (scripts/bonus_factor_836.py) finds the stored dividend adjustments filled by the old bonus factor.
Made-up actions only; the script's database part is a plain SELECT run in a read-only transaction and is not exercised here."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("bonus_factor_836", Path(__file__).resolve().parents[1] / "scripts" / "bonus_factor_836.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

BONUS = {"date": "2026-08-24", "type": "bonus", "ratio": "1:1", "amount": None, "adjustedAmount": None}


def div(day, amount, adjusted):
    return {"date": day, "type": "interim_dividend", "amount": amount, "adjustedAmount": adjusted}


def test_a_dividend_filled_by_the_old_factor_is_listed_and_a_valid_one_is_not():
    acts = [BONUS, div("2026-11-01", 3.0, 3.0), div("2025-11-06", 4.0, 4.0), div("2025-05-01", 5.0, 2.5)]
    hit = B.affected(acts)
    assert [(h["date"], h["stored"], h["oldRule"], h["newRule"]) for h in hit] == [("2025-11-06", 4.0, 4.0, 2.0)]
    # after the bonus (no factor applies) and FinEdge's own adjustment (2.5 = 5.0 / 2): not listed
    assert hit[0]["bonuses"] == ["2026-08-24 1:1"]


def test_no_bonus_or_an_already_right_figure_lists_nothing():
    assert B.affected([div("2025-11-06", 4.0, 4.0)]) == []
    assert B.affected([BONUS, div("2025-11-06", 4.0, 2.0)]) == []
    assert B.affected([{**BONUS, "ratio": "10:2", "type": "split"}, div("2025-11-06", 4.0, 0.8)]) == []    # a split was always read right


def test_the_script_only_selects():
    src = (Path(__file__).resolve().parents[1] / "scripts" / "bonus_factor_836.py").read_text()
    assert "readonly=True" in src and B.BONUS_SQL.lstrip().upper().startswith("SELECT")
    for word in ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "TRUNCATE "):
        assert word not in src.upper().replace("UPDATE THE", ""), word
