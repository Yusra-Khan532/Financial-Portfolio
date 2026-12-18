"""FinLit AI plan D2 part 1 (task #835): the history test, checked by hand."""
import pytest

from finlit.ask import history_test as HT
from finlit.mcp.schema import ArgError

DATES = [f"2026-01-{d:02d}" for d in range(1, 31)]


def test_cases_are_found_and_one_episode_is_counted_once():
    #           0    1    2   3   4   5   6    7    8    9 ...
    trig = [100, 100, 96, 95, 99, 99, 99, 99, 99, 99, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95, 95]
    # day 2 falls 4% in a day; day 3 falls 1% (not 3); day 10 falls 4.04% from 99 -> counted (gap 5 has passed)
    assert HT.find_cases(DATES, trig, "fall", 3, 1, 5) == [2, 10]
    # over two sessions day 2 (-4%) and day 3 (-5%) are one episode
    assert HT.find_cases(DATES, trig, "fall", 3, 2, 5) == [2, 10]
    assert HT.find_cases(DATES, trig, "rise", 3, 1, 5) == [4]


def test_outcomes_and_the_summary_by_hand():
    trig = [100.0] * 30
    outc = [100.0 + i for i in range(30)]
    rows = HT.outcomes([2, 27], DATES, trig, outc, 1, [1, 5])
    assert rows[0] == {"date": "2026-01-03", "triggerMovePct": 0.0, "afterPct": {"1": round(103 / 102 * 100 - 100, 2), "5": round(107 / 102 * 100 - 100, 2)}}
    assert rows[1]["afterPct"]["5"] is None                    # the window has not passed yet: "not yet", never guessed
    s = HT.summary(rows, [1, 5])
    assert s[0]["cases"] == 2 and s[0]["endedHigher"] == 2 and s[0]["tooFew"]
    assert s[1]["cases"] == 1 and s[1]["medianPct"] == s[1]["lowestPct"] == s[1]["highestPct"] == round(107 / 102 * 100 - 100, 2)


class Gw:
    def __init__(self, series):
        self.series, self.asked = series, []

    async def json(self, path, params=None, **k):
        self.asked.append(path)
        if path.startswith("/api/indices/"):
            code = path.split("/")[3]
            return {"name": code, "rows": [{"d": d, "c": c} for d, c in self.series[code].items()]}
        if path.startswith("/api/stocks/"):
            sym = path.split("/")[3]
            lv = self.series[sym]
            return {"series": {"t": list(lv), "c": list(lv.values())}, "grain": "daily"}
        raise AssertionError(path)


async def test_the_tool_reads_two_series_and_says_it_is_not_a_forecast():
    days = [f"2025-{m:02d}-{d:02d}" for m in range(1, 13) for d in range(1, 29)]
    nifty = {d: 100.0 * (0.96 if i in (50, 200) else 1.0) for i, d in enumerate(days)}
    bank = {d: 200.0 + i for i, d in enumerate(days)}
    gw = Gw({"NIF50": nifty, "NIFBAN": bank})
    out = await HT.history_test(gw, {"trigger": "Nifty 50", "move": "fall", "pct": 3, "outcome": "NIFBAN", "after_sessions": [5, 20]})
    assert out.data["caseCount"] == 2 and [c["date"] for c in out.data["cases"]] == [days[50], days[200]]
    assert out.data["byHorizon"][0]["endedHigher"] == 2 and out.data["byHorizon"][0]["tooFew"]
    assert "not a forecast" in out.notes[0] and any("too few" in n for n in out.notes)
    assert out.data["trigger"]["series"] == "NIF50" and out.data["outcome"]["series"] == "NIFBAN"
    stock = await HT.history_test(Gw({"TCS": bank}), {"trigger": "TCS", "move": "rise", "pct": 50})
    assert stock.data["caseCount"] == 0 and stock.data["byHorizon"][0]["cases"] == 0


async def test_bad_arguments_are_said_plainly():
    for a in ({"trigger": "NIF50", "pct": 0}, {"trigger": "NIF50", "pct": 3, "move": "sideways"}, {"trigger": "NIF50", "pct": 3, "over_sessions": 30},
              {"trigger": "NIF50", "pct": 3, "after_sessions": [500]}):
        with pytest.raises(ArgError):
            await HT.history_test(Gw({}), a)
