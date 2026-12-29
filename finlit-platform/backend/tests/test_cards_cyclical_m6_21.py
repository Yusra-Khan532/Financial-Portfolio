"""M6-21 (h2h run 6, an honest gap): "Which industries are most cyclical, and how did their profits behave in the last downturn?" FinLit's nightly
industry facts (doc_facts) hold five quarters of each industry's combined profit: the card gives the widest swings over those quarters, says they
are not a cycle, and says plainly that the last downturn is not held. The figures below are made up for the tests."""
import asyncio
import json

from finlit.ask import cards as C
from finlit.ask.irischeck import rows

Q = {r["id"]: r["question"] for r in rows()}["M6-21"]
QS = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def ind(name, profit, companies=25, cont=None):
    qs = {"quarters": QS, "companies": companies, "net_profit": profit}
    if cont is not None:
        qs["net_profit_continuing"] = cont
    return {"name": name, "as_of": "2026-12-20", "quarter_sums": qs}


ROWS = [
    ind("Ferrous Metals", [9000.0, 4000.0, 6000.0, 11000.0, 8000.0]),
    ind("IT - Software", [33020.5, 29714.6, 37348.7, 36627.9, 37029.4]),
    ind("Cement & Cement Products", [3000.0, 1500.0, 4500.0, 2500.0, 3500.0]),
    ind("Banks", [80000.0, 82000.0, 84000.0, 85000.0, 86000.0]),
    ind("Tiny Industry", [10.0, 400.0, -50.0, 300.0, 20.0]),                      # under Rs 500 Cr a quarter: left out
    ind("Automobiles", [76170.0, 9000.0, 10000.0, 11000.0, 12000.0], cont=[9554.0, 9000.0, 10000.0, 11000.0, 12000.0]),   # a demerger gain
]


def test_the_question_is_asked_and_others_are_not():
    assert C.cyclical_ask(Q)
    assert C.cyclical_ask("Which sectors are cyclical?")
    assert C.cyclical_ask("How did industries do in the last downturn?")
    assert not C.cyclical_ask("Is Tata Steel a cyclical stock?")               # one company, no industry or sector asked
    assert not C.cyclical_ask("Which industries grew profit fastest last quarter?")
    assert not C.cyclical_ask("What is a business cycle?")                     # a definition, no industry asked


def test_the_widest_swings_with_their_low_and_high_quarters_and_never_called_a_cycle():
    lines = C.cyclical_lines(ROWS)
    text = "\n".join(lines)
    assert "not a full business cycle" in text and "cannot say which industries are cyclical" in text
    assert lines[1].startswith("- Cement & Cement Products: from ₹1,500 Cr in Dec 2025 to ₹4,500 Cr in Mar 2026, a swing of 100%")
    assert lines[2].startswith("- Ferrous Metals: from ₹4,000 Cr in Dec 2025 to ₹11,000 Cr in Jun 2026, a swing of 92%")
    assert "Tiny Industry" not in text                                            # too small to read
    assert "₹76,170 Cr" not in text and "Automobiles: from ₹9,000 Cr in Dec 2025 to ₹12,000 Cr in Sep 2026" in text   # continuing operations
    assert all("[FinLit Learn: " in l and "nightly industry figures, 20 Dec 2026]" in l for l in lines[1:-1])
    assert lines[-1].startswith("FinLit does not hold industry profits through the last downturn (2020–21)")


def test_too_few_industries_is_no_card():
    assert C.cyclical_lines(ROWS[:2]) is None
    assert C.cyclical_lines([ind("A", [1.0, 2.0])] * 5) is None                  # fewer than four quarters


def test_a_loss_keeps_its_sign():
    lines = C.cyclical_lines(ROWS[:3] + [ind("Airlines", [2000.0, -1500.0, 1000.0, 1800.0, 2200.0])])
    assert any("Airlines: from −₹1,500 Cr in Dec 2025" in l for l in lines)


class _Conn:
    def __init__(self, rows):
        self.rows, self.sql = rows, None

    async def fetch(self, sql, *args):
        self.sql = sql
        return self.rows


def test_the_card_reads_the_industry_level_nightly_facts():
    from datetime import date
    db = [{"name": r["name"], "slug": "/learn/x", "as_of": date(2026, 12, 20), "qs": json.dumps(r["quarter_sums"])} for r in ROWS]
    conn = _Conn(db)
    card = asyncio.run(C.cyclical_card(conn, Q))
    assert card["kind"] == "cyclical" and card["shared"] and "Cement & Cement Products" in card["text"]
    assert "f.level = 'industry'" in conn.sql and "d.status = 'live'" in conn.sql
    assert asyncio.run(C.cyclical_card(_Conn(db), "What is the repo rate?")) is None
