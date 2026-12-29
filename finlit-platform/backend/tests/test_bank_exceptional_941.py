"""Task #941: a bank's exceptional items come from its own field, with the sign that makes the bank's own lines reach its profit before tax. The figures
of Kotak Mahindra Bank (quarter to June 2024, consolidated: a gain of 3,803.40 crore, printed as added) and Axis Bank (year to March 2023: a cost of
12,489.82 crore, printed as taken away) are their own; the other rows are made up."""
import gzip
import json

import pytest

from finlit import bank_exceptional as be, integrity
from finlit.analytics import derived
from finlit.normalize import statements
from finlit.outlook.model import adjust_profit

CR = 1e7


def bank(income, cost, provisions, pbt, sent, end="2025-03-31", **more):
    r = {"period_end": end, "year": int(end[:4]), "interestEarned": income * 0.9 * CR, "otherIncome": income * 0.1 * CR, "income": income * CR,
         "expenditureExcludingProvisions": cost * CR, "provisionsForLoanLoss": provisions * CR, "profitLossBeforeTax": pbt * CR,
         "taxExpense": pbt * 0.25 * CR, "profitLossForThePeriod": pbt * 0.75 * CR}
    if sent is not None:
        r["exceptionalItems"] = sent * CR
    return {**r, **more}


def shown(r, period="yearly"):
    return statements.profit_and_loss([r], period)["rows"].get("exceptional_items", [None])      # a row without a figure is not kept


@pytest.mark.parametrize("sent", [3803.40, -3803.40])
def test_a_gain_is_above_zero_whichever_way_it_was_sent(sent):
    assert shown(bank(103076.10, 73000.00, 4890.47, 28989.03, sent)) == [3803.40]


@pytest.mark.parametrize("sent", [12489.82, -12489.82])
def test_a_cost_is_below_zero_whichever_way_it_was_sent(sent):
    assert shown(bank(106154.75, 72300.00, 2743.75, 18621.18, sent)) == [-12489.82]


def test_the_lines_then_add_up_to_the_profit_before_tax():
    rows = statements.profit_and_loss([bank(106154.75, 72300.00, 2743.75, 18621.18, 12489.82)], "yearly")["rows"]
    assert rows["total_income"][0] - rows["expenses"][0] + rows["exceptional_items"][0] == pytest.approx(rows["profit_before_tax"][0], abs=0.02)


def test_the_share_of_associates_may_stand_between_the_two():
    assert shown(bank(1000, 700, 100, 260, 50, profitOrLossOfAssociates=10 * CR)) == [50.0]


@pytest.mark.parametrize("row", [
    bank(1000, 700, 100, 260, 25),                                       # neither +25 nor -25 makes 260: something else is in between
    bank(1000, 700, 100, 200, 25),                                       # the lines add up without it
    {**bank(1000, 700, 100, 260, 60), "profitLossBeforeTax": None},      # a line is missing
    bank(1000, 700, 100, 260, None),                                     # none was sent
])
def test_a_figure_that_fits_with_neither_sign_stays_blank(row):
    assert shown(row) == [None]


@pytest.mark.parametrize("pbt", [200, 200.4, 199.6])
def test_a_very_small_figure_that_fits_with_both_signs_stays_blank(pbt):
    assert shown(bank(1000, 700, 100, pbt, 0.45)) == [None]
    assert shown(bank(1000, 700, 100, 204.5, 4.5)) == [4.5], "a small one that fits with one sign only is filled"


def test_a_line_left_blank_says_why_and_only_then():
    t = statements.profit_and_loss([bank(1000, 700, 100, 260, 60, "2024-03-31"), bank(1000, 700, 100, 260, 25)], "yearly")
    assert t["notFilled"] == [{"row": "exceptional_items", "period": "FY25", "periodEnd": "2025-03-31", "reason": statements.EXCEPTIONAL_OPEN}]
    assert "notFilled" not in statements.profit_and_loss([bank(1000, 700, 100, 260, 60)], "yearly")


def test_a_year_without_any_is_zero_beside_a_year_with_some_as_for_any_other_company():
    t = statements.profit_and_loss([bank(1000, 700, 100, 200, 0, "2024-03-31"), bank(1000, 700, 100, 260, 60)], "yearly")
    assert t["rows"]["exceptional_items"] == [0.0, 60.0]


def test_a_company_that_is_no_bank_is_unchanged():
    firm = {"period_end": "2025-03-31", "year": 2025, "revenueFromOperations": 100 * CR, "otherIncome": 5 * CR, "income": 105 * CR, "expenses": 80 * CR,
            "profitBeforeTax": 32 * CR, "profitLossForPeriod": 24 * CR}
    assert shown({**firm, "exceptionalItemsBeforeTax": 7 * CR, "exceptionalItems": 9 * CR}) == [7.0], "its own field, never the bank's"
    assert shown({**firm, "exceptionalItems": 7 * CR}) == [None], "the bank's name on another company's row is not read"
    assert shown({**bank(1000, 700, 100, 260, 60), "exceptionalItemsBeforeTax": 0}) == [None], "the first name decides whenever it is there"


def test_the_profit_without_one_offs_takes_it_out_once():
    rows = statements.profit_and_loss([bank(103076.10, 73000.00, 4890.47, 28989.03, 3803.40)], "yearly")["rows"]
    g = {k: v[0] for k, v in rows.items() if isinstance(v, list)}
    profit, adjusted = adjust_profit(g["net_profit"], g.get("net_profit_continuing"), g["exceptional_items"], g["tax"], g["profit_before_tax"])
    assert adjusted and profit == pytest.approx(g["net_profit"] - 3803.40 * 0.75, rel=1e-3)
    assert derived.__name__ and g["operating_profit"] == pytest.approx(103076.10 - 73000.00, abs=0.02), "the operating profit never held it"


def test_the_check_names_every_changed_cell_and_what_stays_blank():
    rows = [bank(1000, 700, 100, 260, 60, "2023-03-31"), bank(1000, 700, 100, 200, 0, "2024-03-31"), bank(1000, 700, 100, 260, 25, "2025-03-31")]
    old = {"yearly": {"pl": {"periodEnds": ["2022-03-31", "2023-03-31", "2024-03-31", "2025-03-31"], "rows": {"exceptional_items": [None] * 4}}}}
    changed, left = be.compare(old, "yearly", rows)
    assert [(c["periodEnd"], c["before"], c["after"]) for c in changed] == [("2023-03-31", None, 60.0), ("2024-03-31", None, 0.0)]
    assert [(c["periodEnd"], c["sent"]) for c in left] == [("2025-03-31", 25.0)]
    done = {"yearly": {"pl": {**old["yearly"]["pl"], "rows": {"exceptional_items": [None, 60.0, 0.0, None]}}}}
    assert be.compare(done, "yearly", rows)[0] == [], "a report built again has nothing left to change"
    assert be.compare(old, "yearly", rows[1:2])[0] == [], "zero in every period: the table looks the same before and after"


async def test_the_command_writes_nothing_unless_told_to(monkeypatch):
    import contextlib
    monkeypatch.setattr(be.taxonomy, "quote_pages", lambda: {"ZZBANK": "Banks", "ZZCO": "Cement"})
    raw = {"financials": [bank(1000, 700, 100, 260, 60, "2025-03-31")]}
    asked = []

    class Conn:
        async def fetch(self, sql, banks):
            assert banks == ["ZZBANK"] and sql.startswith("SELECT")
            return [{"symbol": "ZZBANK", "statement": "consolidated", "body": json.dumps({"yearly": {"pl": {"periodEnds": ["2025-03-31"], "rows": {"exceptional_items": [None]}}}})}]

        async def fetchrow(self, sql, *a):
            asked.append(a)
            return {"body_gz": gzip.compress(json.dumps(raw).encode())} if a[1].endswith("annual") else None

    class Store:
        low = []

        class pool:
            @staticmethod
            @contextlib.asynccontextmanager
            async def acquire():
                yield Conn()

        async def enqueue_low(self, sym, statement):
            self.low.append((sym, statement))
            return True
    st = Store()
    out = await be.run(st)
    assert out["figures"] == [{"report": "ZZBANK|consolidated", "part": "yearly", "periodEnd": "2025-03-31", "before": None, "after": 60.0, "sent": 60.0}]
    assert out["reports"] == out["reportsChanged"] == 1 and out["queued"] == 0 and st.low == [] and asked[0] == ("ZZBANK", "financials:pl:annual", "c")
    assert (await be.run(st, go=True))["queued"] == 1 and st.low == [("ZZBANK", "consolidated")]


def test_the_answer_is_short_enough_to_paste():
    cell = {"report": "ZZBANK|consolidated", "part": "yearly", "periodEnd": "2025-03-31", "before": None, "after": -60.0, "sent": 60.0}
    out = {"reports": 39, "reportsChanged": 1, "figures": [cell], "zeros": 4, "stillBlank": [{**cell, "report": "ZZBANK|standalone", "part": "quarterly", "after": None}], "queued": 0}
    assert be.text(out).split("\n") == [
        "39 bank reports: 1 figure to fill in 1 of them (and 4 blanks become 0 beside them); 1 stays blank; 0 queued",
        "Y = year, Q = quarter; crore; a cost is below zero; sent = the provider's figure",
        "ZZBANK Y 2025-03-31: blank -> -60.00, fits (sent 60.00)",
        f"Not filled in ({statements.EXCEPTIONAL_OPEN}):",
        "ZZBANK (standalone) Q 2025-03-31: blank -> blank (sent 60.00)"]
    many = be.text({**out, "figures": [cell] * 200}).split("\n")
    assert len(many) <= 60 and many[-1] == "... and 146 more lines" and many[0].startswith("39 bank reports: 200 figures")


def test_the_integrity_check_reads_the_filled_line_as_right_and_a_refused_one_as_not_checked():
    """main's own check (integrity.read_identities, task #675): a bank's gap is "not checked" while the line is blank, and must add up once it is filled."""
    def read(r):
        table = statements.profit_and_loss([r], "yearly")
        table["rows"].pop("operating_profit", None)          # the made-up rows have no interest paid, so only the profit before tax is read here
        return integrity.read_identities(table, lender=True)[0]
    filled = read(bank(106154.75, 72300.00, 2743.75, 18621.18, 12489.82))
    assert not filled["problems"] and not filled["notChecked"]
    beside = read(bank(1000, 700, 100, 260, 50, profitOrLossOfAssociates=10 * CR))           # the associates' 10 stay inside the check's tolerance
    assert not beside["problems"] and not beside["notChecked"]
    refused = read(bank(1000, 700, 100, 260, 25))
    assert not refused["problems"] and "is 60.00 crore over its stored lines" in refused["notChecked"]
