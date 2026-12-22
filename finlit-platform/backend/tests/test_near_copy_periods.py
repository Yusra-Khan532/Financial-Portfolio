"""22 Dec 2026 (A3-odd's depth pass, for #899's data list): a later period that is an earlier one's figures with one line patched (Welspun
Enterprises' FY23 balance sheet = FY22, 15 of 16 lines, two 0.01 apart; only receivables differ) is blanked with its reason, as an exact copy is
(normalize/duplicates.py, task #907). Figures as stored on the live site, read on 22 Dec 2026."""
from finlit.normalize import duplicates, statements

WELENT_BS = {
    "unit": "Cr", "period": "yearly", "periods": ["FY21", "FY22", "FY23", "FY24"],
    "periodEnds": ["2021-03-31", "2022-03-31", "2023-03-31", "2024-03-31"],
    "rows": {
        "equity_capital": [148.86, 149.78, 149.78, 136.51], "reserves": [1535.62, 1641.3, 1641.3, 2186.86],
        "total_equity": [1684.48, 1791.08, 1791.08, 2323.37], "minority_interest": [1.28, 2.68, 2.68, 166.81],
        "borrowings": [2141.15, 2514.97, 2514.97, 752.47], "other_liabilities": [961.57, 1585.87, 1585.86, 1706.08],
        "total_liabilities": [3102.72, 4100.84, 4100.83, 2458.55], "total_assets": [4788.48, 5894.6, 5894.59, 4948.73],
        "fixed_assets": [45.66, 38.56, 38.56, 150.44], "cwip": [63.81, 63.81, 63.81, 6.72], "investments": [158.43, 111.1, 111.1, 484.11],
        "inventories": [4.89, 48.07, 48.07, 156.64], "receivables": [134.52, 1779.41, 137.68, 1476.61], "cash": [198.58, 234.24, 234.24, 252.3],
        "current_assets": [1307.35, 1616.97, 1616.96, 2985.36], "current_liabilities": [1014.04, 1449.36, 1449.35, 1585.42],
    },
}


def test_welspun_fy23_balance_sheet_is_blanked_as_a_near_copy_of_fy22():
    out, added = duplicates.guard_table(WELENT_BS, "bs")
    assert [b["period"] for b in added] == ["FY23"] and added[0]["sameAs"] == "FY22"
    assert added[0]["reason"] == "Nearly the same figures as FY22 (15 of 16 lines equal); being checked"
    assert all(v[2] is None for v in out["rows"].values())                         # every FY23 line blank, so no ratio or growth takes it in
    assert out["rows"]["borrowings"][:2] == [2141.15, 2514.97] and out["rows"]["borrowings"][3] == 752.47   # the others untouched
    assert WELENT_BS["rows"]["borrowings"][2] == 2514.97                             # the input is never changed
    again, more = duplicates.guard_table(out, "bs")
    assert more == [] and again is out                                              # running it twice changes nothing more


def test_two_lines_apart_or_too_few_equal_lines_is_a_period_of_its_own():
    t = {**WELENT_BS, "rows": {**WELENT_BS["rows"], "cash": [198.58, 234.24, 240.0, 252.3]}}       # receivables and cash both differ
    assert duplicates.guard_table(t, "bs")[1] == []
    small = {"periods": ["FY22", "FY23"], "periodEnds": ["2022-03-31", "2023-03-31"],
             "rows": {k: v[1:3] for k, v in list(WELENT_BS["rows"].items())[:9]}}              # 9 lines + receivables: 9 equal, under 10
    small["rows"]["receivables"] = [1779.41, 137.68]
    assert duplicates.guard_table(small, "bs")[1] == []


def test_a_stored_section_read_back_and_a_fresh_build_both_blank_it():
    section = {"yearly": {"bs": WELENT_BS}, "quarterly": {}}
    out, changed = duplicates.guard_financials(section)
    assert changed and out["yearly"]["bs"]["rows"]["cash"][2] is None
    rows = []
    for i, end in enumerate(WELENT_BS["periodEnds"]):
        rows.append({"period_end": end, **{f"x{k}": WELENT_BS["rows"][k][i] for k in WELENT_BS["rows"]}})
    fields = {k: (lambda kk: (lambda r: r.get(f"x{kk}")))(k) for k in WELENT_BS["rows"]}
    built = statements._table(rows, "yearly", fields, 10, kind="bs")
    assert built["periods"] == ["FY21", "FY22", "FY23", "FY24"] and built["rows"]["total_assets"][2] is None
    assert [b["period"] for b in built["blanked"]] == ["FY23"] and "Nearly the same figures as FY22" in built["blanked"][0]["reason"]


def test_rrp_semiconductor_fy23_is_served_one_equal_non_zero_line_is_no_copy():
    """The owner's Console compare (22 Dec 2026): 504346's FY23 and FY22 differ (expenses and the net loss -7.23 lakh against -6.57 lakh). At two
    decimals of a crore both read -0.07 and revenue is 0 both years; zero lines never count, so they share few equal non-zero lines: served."""
    pl = {"unit": "Cr", "period": "yearly", "periods": ["FY21", "FY22", "FY23", "FY24"],
          "periodEnds": ["2021-03-31", "2022-03-31", "2023-03-31", "2024-03-31"],
          "rows": {"revenue": [0.0, 0.0, 0.0, 0.0], "other_income": [0.01, 0.0, 0.0, 0.0], "total_income": [0.01, 0.0, 0.0, 0.0],
                   "expenses": [0.09, 0.07, 0.07, 0.05], "operating_profit": [-0.09, -0.07, -0.07, -0.05], "profit_before_tax": [-0.08, -0.07, -0.07, -0.05],
                   "net_profit": [-0.08, -0.07, -0.07, -0.05]}}
    out, added = duplicates.guard_table(pl, "pl")
    assert added == [] and out is pl and out["rows"]["expenses"][2] == 0.07


def test_512065_apr_jun_2026_is_still_a_copy_of_apr_jun_2024_however_small():
    """The owner's compare: 512065's Jun 2026 quarter = Jun 2024 on 12 of 14 non-zero fields (revenue 43.38 lakh, total income 70.93 lakh, net
    profit 8.68 lakh): size is not the signal, the share of equal non-zero lines is."""
    q = ["Jun 2024", "Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026"]
    base = {"revenue": 0.43, "other_income": 0.28, "total_income": 0.71, "expenses": 0.55, "operating_profit": 0.12, "finance_costs": 0.01,
            "depreciation": 0.02, "exceptional_items": 0.03, "profit_before_tax": 0.16, "tax": 0.04, "net_profit": 0.09, "discontinued_profit": 0.05}
    rows = {k: [] for k in base}
    for i, _ in enumerate(q):
        for k, v in base.items():
            rows[k].append(round(v * (1 + 0.1 * i), 2))
    for k in base:                                                     # Jun 2026: Jun 2024's figures, two lines different
        rows[k][8] = rows[k][0]
    rows["finance_costs"][8], rows["depreciation"][8] = 0.07, 0.09
    t = {"unit": "Cr", "period": "quarterly", "periods": q, "periodEnds": [None] * len(q), "rows": rows}
    out, added = duplicates.guard_table(t, "pl")
    assert [(b["period"], b["sameAs"]) for b in added] == [("Jun 2026", "Jun 2024")]
    assert duplicates.equal_lines(*[duplicates.column_signatures(t, "pl")[i] for i in (0, 8)]) == (10, 12)


def test_the_share_rule_needs_six_equal_non_zero_lines_and_eighty_percent():
    def sig(d):
        return tuple(sorted(d.items()))
    five = sig({"revenue": 10.0, "expenses": 8.0, "operating_profit": 2.0, "tax": 0.5, "net_profit": 1.5})
    assert duplicates.copies([five, five]) == {}                                 # 5 equal non-zero lines: under 6
    a = sig({k: float(i + 1) for i, k in enumerate(duplicates.LINES["pl"][:10])})
    b = dict(a)
    b.update({"revenue": 99.0, "other_income": 98.0, "total_income": 97.0})       # 7 of 10 equal: 70%
    assert duplicates.copies([a, tuple(sorted(b.items()))]) == {}
    b = dict(a)
    b.update({"revenue": 99.0, "other_income": 98.0})                             # 8 of 10 equal: 80%
    assert duplicates.copies([a, tuple(sorted(b.items()))]) == {1: 0}


def test_the_run_rule_three_or_more_periods_equal_to_the_same_earlier_one():
    small = (("revenue", 0.02), ("expenses", 0.01), ("net_profit", 0.01))      # 3 non-zero lines: under the share rule's 6
    other = (("revenue", 0.05), ("expenses", 0.03), ("net_profit", 0.02))
    assert duplicates.copies([small, other, small, small]) == {}                 # two repeats: not a run
    assert duplicates.copies([small, other, small, small, small]) == {2: 0, 3: 0, 4: 0}


def test_the_near_copy_list_is_unchanged_by_the_new_exact_rule():
    out, added = duplicates.guard_table(WELENT_BS, "bs")
    assert [(b["period"], b["reason"]) for b in added] == [("FY23", "Nearly the same figures as FY22 (15 of 16 lines equal); being checked")]
