"""scripts/answer_facts_counts.py: read-only, and its copy of the notice test answers as finlit/ask/answerfacts.meeting_notice does."""
import asyncio
import importlib.util
import pathlib
from datetime import date

from finlit.ask import answerfacts as AF

P = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "answer_facts_counts.py"
spec = importlib.util.spec_from_file_location("answer_facts_counts", P)
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

CASES = [
    ("Board Meeting Intimation", "Board Meeting Intimation for Financial Results",
     "X has informed the Exchange about Board Meeting to be held on 16-Jan-2027 to consider the results for the quarter ended December 31, 2026.", date(2026, 12, 22)),
    ("Board Meeting Intimation", "Board meeting rescheduled", "The board meeting to approve the financial results is postponed to January 20, 2027.", date(2026, 12, 22)),
    ("Outcome of Board Meeting", "Outcome of Board Meeting", "Board meeting held on 18-Oct-2026 approved the financial results.", date(2026, 10, 18)),
    ("Board Meeting Intimation", "Board Meeting Intimation", "to consider raising of funds on 10-Jan-2027", date(2026, 12, 27)),
    ("General Updates", "Intimation of board meeting", "Meeting of the Board on 05/02/2027 to approve unaudited results.", date(2026, 12, 27)),
]


def test_the_copy_answers_as_the_answer_module_does():
    for c in CASES:
        assert S.meeting_notice(*c) == AF.meeting_notice(*c), c
    assert S.meeting_notice(*CASES[0])["on"] == date(2027, 1, 16) and S.meeting_notice(*CASES[1])["changed"] is True
    from finlit.myinvest.week import PERIOD_END
    assert S._PERIOD_END.pattern == PERIOD_END.pattern and S._PERIOD_END.flags == PERIOD_END.flags      # one pattern, copied only for the server's older code


def test_counts():
    fil = [{"symbol": "A", "item_date": d, "title": t, "lead": l, "category": c} for c, t, l, d in CASES[:1]] + \
          [{"symbol": "B", "item_date": d, "title": t, "lead": l, "category": c} for c, t, l, d in CASES[4:]]
    cal = [{"symbol": "A", "item_date": date(2027, 1, 16)}, {"symbol": "B", "item_date": date(2027, 2, 6)}, {"symbol": "C", "item_date": date(2027, 1, 9)}]
    assert S.notice_counts(fil, cal, date(2026, 12, 27)) == {"notices": 2, "companies": 2, "calendar": 3, "same_day": 1, "other_day": 1, "none": 1}
    assert S.form_kinds(["Disclosure of encumbrance under Regulation 31(1)", "Form C under Regulation 7(2)", "Trading window closure", "Letter"]) == \
        {"pledge or encumbrance": 1, "Form C or Regulation 7(2) by its title": 1, "trading window": 1, "other": 1}


class Conn:
    def __init__(self):
        self.sql = []

    async def fetch(self, sql, *a):
        self.sql.append(sql)
        return []


def test_it_only_reads(capsys):
    c = Conn()
    assert asyncio.run(S.main(c, date(2026, 12, 27))) == 0
    assert c.sql and all(s.lstrip().upper().startswith("SELECT") for s in c.sql)
    assert capsys.readouterr().out.rstrip().endswith("END")
