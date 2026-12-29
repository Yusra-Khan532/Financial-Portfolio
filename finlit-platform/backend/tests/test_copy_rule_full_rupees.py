"""22 Dec 2026 (for #899, the coordinator's ruling after the owner's Console compare): copies are judged at build time on the provider's full-rupee
figures (statements._copied_rows; at least 4 equal non-zero lines to the rupee and 80% of the lines, plus the run rule), and at read time, for a
section stored before its rebuild, on two-decimal crore (6 lines and 80%). A table built at full precision is marked "copiesBy": "rupees" and the
read-time rule leaves its copies as the build judged them."""
from finlit.normalize import duplicates, statements
from finlit.normalize.common import crore


def _rows(cols):
    """Provider rows (rupees) from {period_end: {field: rupees}}."""
    return [{"period_end": end, **vals} for end, vals in cols.items()]


def _fields(keys):
    return {k: (lambda kk: (lambda r: crore(r.get(kk))))(k) for k in keys}


def test_504346_is_served_at_build_time_its_rupees_differ():
    """RRP Semiconductor: FY22 and FY23 both read -0.07 Cr at two decimals, but expenses and the loss differ in rupees (6.57 lakh against 7.23
    lakh): no copy at build, and the stored table, marked as judged in rupees, is not blanked at read time either."""
    keys = ["revenue", "other_income", "total_income", "expenses", "operating_profit", "profit_before_tax", "net_profit"]
    cols = {
        "2021-03-31": {"other_income": 100_000, "total_income": 100_000, "expenses": 900_000, "operating_profit": -900_000, "profit_before_tax": -800_000, "net_profit": -800_000},
        "2022-03-31": {"expenses": 657_000, "operating_profit": -657_000, "profit_before_tax": -657_000, "net_profit": -657_000},
        "2023-03-31": {"expenses": 723_000, "operating_profit": -723_000, "profit_before_tax": -723_000, "net_profit": -723_000},
        "2024-03-31": {"expenses": 500_000, "operating_profit": -500_000, "profit_before_tax": -500_000, "net_profit": -500_000},
    }
    built = statements._table(_rows(cols), "yearly", _fields(keys), 10, kind="pl")
    assert not built.get("blanked") and built["copiesBy"] == "rupees"
    assert built["rows"]["expenses"] == [0.09, 0.07, 0.07, 0.05]                  # shown in two-decimal crore, as ever
    again, added = duplicates.guard_table(built, "pl")
    assert added == [] and again is built


def test_512065_jun_2026_stays_blank_on_both_paths():
    """512065's Jun 2026 quarter repeats Jun 2024 to the rupee on 10 of 12 non-zero lines: blank at build (rupees) and, for the section stored
    before its rebuild, at read time (two decimals)."""
    ends = ["2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"]
    base = {"revenue": 4_338_000, "other_income": 2_755_000, "total_income": 7_093_000, "expenses": 5_517_000, "operating_profit": 1_200_123,
            "finance_costs": 101_000, "depreciation": 203_000, "exceptional_items": 307_000, "profit_before_tax": 1_611_000, "tax": 431_000,
            "net_profit": 868_000, "discontinued_profit": 512_000}
    cols = {}
    for i, end in enumerate(ends):
        cols[end] = {k: round(v * (1 + 0.1 * i)) for k, v in base.items()}
    cols["2026-06-30"] = {**cols["2024-06-30"], "finance_costs": 700_000, "depreciation": 900_000}
    built = statements._table(_rows(cols), "quarterly", _fields(list(base)), 12, kind="pl")
    assert [(b["period"], b["sameAs"]) for b in built["blanked"]] == [("Jun 2026", "Jun 2024")]
    assert all(v[-1] is None for v in built["rows"].values())
    stored = {k: v for k, v in built.items() if k not in ("copiesBy", "blanked")}   # as stored before its rebuild: two decimals, no mark
    stored["rows"] = {k: [crore(cols[e].get(k)) for e in ends] for k in base}
    out, added = duplicates.guard_table(stored, "pl")
    assert [(b["period"], b["sameAs"]) for b in added] == [("Jun 2026", "Jun 2024")]


def test_a_thin_four_line_period_equal_to_the_rupee_is_a_copy_at_build_time():
    keys = ["revenue", "expenses", "operating_profit", "net_profit"]
    cols = {
        "2022-03-31": {"revenue": 1_234_567, "expenses": 1_000_001, "operating_profit": 234_566, "net_profit": 175_925},
        "2023-03-31": {"revenue": 1_534_567, "expenses": 1_200_001, "operating_profit": 334_566, "net_profit": 250_925},
        "2024-03-31": {"revenue": 1_534_567, "expenses": 1_200_001, "operating_profit": 334_566, "net_profit": 250_925},
        "2025-03-31": {"revenue": 1_934_567, "expenses": 1_500_001, "operating_profit": 434_566, "net_profit": 325_925},
    }
    built = statements._table(_rows(cols), "yearly", _fields(keys), 10, kind="pl")
    assert [(b["period"], b["sameAs"]) for b in built["blanked"]] == [("FY24", "FY23")]
    # The same four lines a few rupees apart are two periods of their own; and at two decimals (read time) four lines are under the rule's 6.
    cols["2024-03-31"] = {**cols["2024-03-31"], "net_profit": 250_931}
    cols["2024-03-31"]["expenses"] = 1_200_004
    built = statements._table(_rows(cols), "yearly", _fields(keys), 10, kind="pl")
    assert not built.get("blanked")
    three = {k: v for k, v in cols["2023-03-31"].items() if k != "net_profit"}
    cols["2024-03-31"] = dict(three)
    cols["2023-03-31"] = {**three, "net_profit": 1}
    built = statements._table(_rows(cols), "yearly", _fields(keys), 10, kind="pl")
    assert not built.get("blanked")                                              # 3 equal non-zero lines: under 4 (run rule needs 3 repeats)


def test_crore_digits_default_and_the_build_scope_do_not_leak():
    assert crore(12_345_678) == 1.23
    statements._copied_rows([{"period_end": "2024-03-31", "revenue": 1}], {"revenue": lambda r: crore(r.get("revenue"))}, "pl")
    assert crore(12_345_678) == 1.23 and crore(12_345_678, 7) == 1.2345678
