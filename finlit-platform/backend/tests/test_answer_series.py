"""A figure read again and again as a document (27 Dec 2026): the newest reading with its date, the change, the line, what it measures, when the next
is due, its source. The payloads have the real routes' shape (macro.build, macro.usdinr_daily, indices.history, commodity_history.shape_history);
the September 2026 inflation figures and the RBI's decisions are the real ones, the other readings are made up for these tests."""
import datetime as dt
import json
import math
from pathlib import Path

import pytest

from finlit import macro
from finlit.ask import answerdoc as D, answersend, answerseries as A

TODAY = dt.date(2026, 12, 27)
BANK = {q["id"]: q["question"] for q in json.loads((Path(A.__file__).parent / "qbank.json").read_text())["questions"]}


def ends(first, n, step=1):
    """n month ends, `step` months apart."""
    out, y, m = [], *first
    for _ in range(n):
        nxt = dt.date(y + (m == 12), m % 12 + 1, 1)
        out.append(nxt - dt.timedelta(days=1))
        m += step
        y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return out


def line(key, days, values):
    m = macro.SERIES[key]
    return {"label": m["label"], "unit": m["unit"], "freq": m["freq"], "source": m["source"], "points": [[d.isoformat(), v] for d, v in zip(days, values)]}


def page():
    months = ends((2014, 1), 153)                                     # January 2014 to September 2026
    # a calm made-up path, as inflation moves: slow swings between 3.5% and 6.5%, a slide to 2.05% and the way back (the coordinator, 27 Dec 2026: the old one jumped each month and drew as a band)
    cpi = [round(5 + 1.5 * math.sin(i / 9), 2) for i in range(153)]
    for i in range(12):
        cpi[128 + i] = round(cpi[128] + (2.05 - cpi[128]) * i / 12, 2)
        cpi[140 + i] = round(2.05 + (5.10 - 2.05) * i / 11, 2)
    cpi[-1], cpi[-2], cpi[-13] = 5.54, 5.10, 2.05
    dec = [{"date": x.date.isoformat(), "rate": x.rate, "bp": x.change_bp, "url": x.source} for x in macro.load_decisions()]
    repo = [next((x["rate"] for x in reversed(dec) if x["date"] <= d.isoformat()), 6.75) for d in months]
    q = ends((2023, 6), 14, 3)
    weeks = [dt.date(2025, 12, 5) + dt.timedelta(days=7 * i) for i in range(55)]
    return {"series": {"cpi": line("cpi", months, cpi), "repo": line("repo", months, repo), "gdp": line("gdp", q, [7.0, 7.5, 8.1, 7.8, 6.7, 5.6, 6.4, 7.4, 7.8, 8.2, 7.6, 7.3, 7.82, 7.1]),
                       "gdp_nominal": line("gdp_nominal", q, [9.0] * 13 + [10.33]), "iip": line("iip", months[-30:], [3.0 + i % 4 for i in range(29)] + [-1.2]),
                       "iip_mining": line("iip_mining", months[-1:], [-4.0]), "iip_mfg": line("iip_mfg", months[-1:], [0.4]), "iip_elec": line("iip_elec", months[-1:], [2.1]),
                       "fx_reserves": line("fx_reserves", weeks, [700 + i / 10 for i in range(55)])},
            "cpiDivisions": [{"key": "cpi_div_01", "label": "Food and beverages", "points": [[months[-1].isoformat(), 7.36]]}, {"key": "cpi_div_04", "label": "Housing", "points": [[months[-1].isoformat(), 3.1]]}],
            "targetWatch": {"target": macro.TARGET, "band": list(macro.BAND)}, "decisions": dec}


def daily(n, start, step, last=dt.date(2026, 12, 24)):
    days = [d for d in (last - dt.timedelta(days=i) for i in range(n)) if d.weekday() < 5]
    return [{"d": d.isoformat(), "c": round(start - i * step, 4)} for i, d in enumerate(days)][::-1]


def due(code, day):
    return {"events": [{"country": "US", "code": "us-cpi", "day": "2026-12-28", "actual": None}, {"country": "IN", "code": code, "day": "2026-12-27", "actual": "5.1%"}, {"country": "IN", "code": code, "day": day, "actual": None}]}


ANSWERS = {
    "/api/macro": page(),
    "/api/macro/usdinr/daily": {"rows": daily(1000, 94.5, 0.01)},
    "/api/indices": {"marketOpen": False, "items": [{"code": "NIF50", "close": 26150.4, "changePct": 0.42, "points": 109.0, "date": "2026-12-24"}, {"code": "SNSXSENSEX", "close": 85410.15, "changePct": -0.1, "points": -85.0, "date": "2026-12-24"}]},
    "/api/indices/NIF50/history": {"rows": daily(3300, 26150.4, 6.5)},
    "/api/indices/SNSXSENSEX/history": {"rows": daily(700, 85410.15, 20)},
    "/api/commodity-prices/history": {"unit": "\u20b9 per gram", "candles": [{"day": r["d"], "close": f"{r['c']:.2f}"} for r in daily(1000, 13500, 5)]},
    "/api/world/calendar": due("in-cpi", "2027-01-12"),
}


class Gw:
    def __init__(self, **changed):
        self.has, self.asked = {**ANSWERS, **changed}, []

    async def json(self, path, params=None, **k):
        self.asked.append(path)
        if self.has.get(path) is None:
            raise RuntimeError(path)
        return self.has[path]


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr("finlit.calendars.today_ist", lambda: TODAY)

    async def none(*a, **k):
        return []
    monkeypatch.setattr(answersend.companies, "named_in", none)


async def made(q, **changed):
    return await answersend.build(Gw(**changed), BANK.get(q, q))


def lead(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def kinds(doc):
    return [b["kind"] for b in doc["blocks"]]


TEN = ("MKT-01", "MKT-02", "CBK-01", "ECO-01", "ECO-05", "ECO-07", "ECO-22", "CUR-01", "CUR-07", "CMD-08")


@pytest.mark.parametrize("q", TEN)
async def test_each_of_the_ten_is_a_whole_document(q):
    doc = await made(q)
    assert doc and D.validate(doc) == [] and doc["private"] is False
    assert {"verdict", "scope", "table", "chart", "points", "sources", "followups"} <= set(kinds(doc))
    assert D.words_in(doc["blocks"][0]["text"], doc["cells"]) <= 45
    assert all(c["period"] and c["source"] for c in doc["cells"].values())
    assert "FinLit" in json.dumps(next(b for b in doc["blocks"] if b["kind"] == "sources"))


async def test_inflation_gives_the_month_before_the_year_before_and_food():
    doc = await made("ECO-07")
    assert lead(doc) == "India's CPI inflation was 5.54% in Sep 2026, up from 5.10% in Aug 2026 and 2.05% a year earlier; food prices rose 7.36%."
    said = D.to_text(doc)
    held = next(b["text"] for b in doc["blocks"] if b["kind"] == "nothold")
    assert held == "FinLit holds food as one group. It doesn't hold which foods drove it." and said.count("which foods") == 1
    assert "It was above the repo rate, which stood at 5.25% then." in said          # the coordinator's ruling of 27 Dec 2026: no target until its notification has been read
    assert "The next inflation figure is due on 12 Jan 2027." in said          # not the one already out, nor another country's


async def test_without_a_date_on_the_calendar_none_is_given():
    said = D.to_text(await made("ECO-07", **{"/api/world/calendar": None}))
    assert "due on" not in said and "5.54%" in said


async def test_the_repo_rate_gives_the_day_and_the_size_of_the_last_change():
    doc = await made("CBK-01")
    assert lead(doc) == "The RBI's repo rate is 6.00%. It last changed on 4 Dec 2026, when the RBI raised it from 5.50%."
    assert "| 5 Dec 2025 | 5.25% | 0.25 percentage points | Cut |" in D.to_text(doc)


async def test_growth_says_what_is_not_held_about_its_cause():
    doc = await made("ECO-01")
    # the coordinator (28 Dec 2026, approved): the old sentences were false; FinLit Learn's "GDP and GVA" holds growth by sector for the same
    # quarter, so line one gives its figures (never "driven by") and a "Growth by sector" block shows the rows
    assert lead(doc) == ("India's economy grew 7.1% in Q2 FY27 against the same quarter a year earlier. That growth is down from 7.8% in Q1 FY27 and "
                         "8.2% a year earlier. By sector, manufacturing grew 9.3% and construction 9.8%.")
    said = D.to_text(doc)
    assert "Growth by sector, Q2 FY27" in said and "drove" not in said and "driven" not in said


async def test_a_quarter_in_which_the_economy_shrank_is_not_said_to_have_grown():
    p = page()
    p["series"]["gdp"]["points"][-1][1] = -2.4
    doc = await made("ECO-01", **{"/api/macro": p})
    assert lead(doc).startswith("India's economy shrank 2.4% in Q2 FY27")


async def test_output_that_fell_is_said_to_have_fallen():
    assert lead(await made("ECO-05")) == "India's industrial production fell 1.2% in Sep 2026 against the same month a year earlier. That change is down from 3.0% in Aug 2026 and 4.0% a year earlier."


async def test_reserves_say_that_months_of_imports_are_not_held():
    doc = await made("CUR-07")
    assert lead(doc).startswith("India's foreign exchange reserves were US$705.4 billion on 18 Dec 2026, up from US$705.3 billion on 11 Dec 2026")
    assert "can't say how many months of imports they cover" in D.to_text(doc)


async def test_inflation_and_the_repo_rate_are_two_lines_since_the_year_asked():
    doc = await made("ECO-22")
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert [s["name"] for s in chart["series"]] == ["CPI inflation", "Repo rate"] and chart["x"][0] == "Jan 2014" and len(chart["x"]) == 153
    cpi, repo = (s["values"] for s in chart["series"])
    assert doc["cells"]["months"]["value"] == sum(a > b for a, b in zip(cpi, repo)) and doc["cells"]["all"]["value"] == 153


async def test_a_line_that_starts_later_than_asked_says_so():
    p = page()
    p["series"]["repo"]["points"] = p["series"]["repo"]["points"][27:]
    assert "FinLit holds both from Apr 2016." in D.to_text(await made("ECO-22", **{"/api/macro": p}))


async def test_the_rupee_gives_the_day_before_and_the_year():
    doc = await made("CUR-01")
    assert lead(doc) == "One US dollar cost \u20b994.50 on 24 Dec 2026, up from \u20b994.49 on 23 Dec 2026. A year earlier it was \u20b991.89, so a dollar costs 2.8% more. The latest is the highest in a year."          # the coordinator's rulings of 27 Dec 2026: the highest is told once, here
    assert "A higher figure means a weaker rupee." in D.to_text(doc)


async def test_gold_is_the_exchange_s_ten_grams_and_no_jeweller_s_price():
    doc = await made("CMD-08")
    assert lead(doc).startswith("Gold closed at \u20b91,35,000 for 10 grams on 24 Dec 2026, up from \u20b91,34,950 on 23 Dec 2026.")
    assert "before GST" in D.to_text(doc) and "A jeweller's price is different." in D.to_text(doc)


async def test_the_two_indices_at_their_last_close():
    doc = await made("MKT-01")
    assert lead(doc) == "The Nifty 50 closed at 26,150.40 on 24 Dec 2026, up 0.42%, and the Sensex at 85,410.15, down 0.10%."          # the coordinator's ruling of 27 Dec 2026
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert len(chart["series"]) == 2 and all(90 < v < 130 for s in chart["series"] for v in s["values"] if v is not None)


async def test_while_the_market_is_open_the_level_is_not_called_a_close():
    live = {**ANSWERS["/api/indices"], "marketOpen": True}
    doc = await made("MKT-01", **{"/api/indices": live})
    assert lead(doc).startswith("In trading now on 24 Dec 2026") and "still moving" in D.to_text(doc)


async def test_the_index_s_returns_are_the_text_answer_s_own():
    from finlit.ask import ladder
    doc = await made("MKT-02")
    ask = ladder.index_ask(BANK["MKT-02"])
    text = "\n".join(ladder.index_return_lines(ask, ANSWERS["/api/indices/NIF50/history"])).replace("-", D.MINUS)
    for n in (3, 5):
        assert f"{doc['cells'][f'y{n}']['value']:+.2f}% in all, {doc['cells'][f'y{n}a']['value']:+.2f}% a year".replace("-", D.MINUS) in text
    assert f"{doc['cells']['ytd']['value']:+.2f}%" in text
    assert "y10" not in doc["cells"] and "FinLit's daily closes for the Nifty 50 start on" in D.to_text(doc)        # nine years held, ten asked


async def test_no_reading_no_document():
    assert await made("ECO-07", **{"/api/macro": None}) is None
    assert await made("MKT-01", **{"/api/indices": None}) is None
    assert await made("CMD-08", **{"/api/commodity-prices/history": {"unit": "\u20b9 per kg", "candles": ANSWERS["/api/commodity-prices/history"]["candles"]}}) is None


@pytest.mark.parametrize("q", ["Will the repo rate fall next year?", "How do changes in the repo rate affect banks?", "What is US CPI inflation now?", "What is GDP?", "Should I buy gold at today's price in rupees?",
                               "Why did the Nifty fall today?", "Where did Bank Nifty close today?", "Which stocks gain from a lower repo rate now?", "Is the Nifty 50 expensive now compared with its own history?"])
def test_other_questions_are_left_alone(q):
    assert A.asked(q) is None


async def test_no_inflation_target_is_told_while_its_notification_is_unread():
    # the coordinator's ruling of 27 Dec 2026: the page's own target has no source read first-hand, so the answer leaves it out
    said = D.to_text(await made("ECO-07"))
    assert "target" not in said and "gazette" not in said and page()["targetWatch"]["target"] == 4.0


async def test_both_indices_start_at_a_hundred_exactly():
    chart = next(b for b in (await made("MKT-01"))["blocks"] if b["kind"] == "chart")
    assert [x["values"][0] for x in chart["series"]] == [100.0, 100.0]


async def test_a_period_not_held_is_said_under_line_one():
    doc = await made("MKT-02")
    assert "FinLit's daily closes for the Nifty 50 start on 12 Dec 2017, so ten years isn't held." in lead(doc) and D.to_text(doc).count("isn't held") == 1          # the coordinator's ruling of 27 Dec 2026: in line one, once


# ---- the coordinator's rulings of 27 Dec 2026, after reading the eleven answers on the real payloads
def output(last, year, prev=4.0, **parts):
    p = page()
    pts = p["series"]["iip"]["points"]
    pts[-1][1], pts[-2][1], pts[-13][1] = last, prev, year
    for k, v in parts.items():
        p["series"][k] = line(k, [dt.date.fromisoformat(pts[-1][0])], [v])
    return {"/api/macro": p}


async def test_growth_on_a_weak_month_says_so_in_line_one_and_a_fall_is_never_a_minus():
    said = lambda doc: lead(doc)          # noqa: E731
    assert said(await made("ECO-05", **output(13.2, -0.9))) == ("India's industrial production grew 13.2% in Sep 2026 against the same month a year earlier, when it had fallen 0.9%. That growth is up from 4.0% in Aug 2026.")
    assert said(await made("ECO-05", **output(-1.2, -0.9))).endswith("a year earlier, when it had also fallen 0.9%. That change is down from 4.0% in Aug 2026.")
    assert said(await made("ECO-05", **output(5.0, 3.0, prev=-2.0))).endswith("a year earlier. In Aug 2026 it had fallen 2.0%, and a year earlier it had grown 3.0%.")
    assert said(await made("ECO-05", **output(5.0, -3.0, prev=-2.0))).endswith("when it had fallen 3.0%. In Aug 2026 it had fallen 2.0%.")
    for doc in [await made("ECO-05", **output(5.0, -3.0, prev=-2.0))]:
        assert D.validate(doc) == [] and "\u2212" not in said(doc)


async def test_the_parts_of_output_are_told_the_fastest_first():
    doc = await made("ECO-05", **output(13.2, -0.9, iip_mfg=14.3, iip_capital=22.5, iip_durables=21.4, iip_nondurables=11.4, iip_infra=10.2, iip_mining=2.0, iip_elec=3.0))
    table = [b for b in doc["blocks"] if b["kind"] == "table"][1]
    assert D.validate(doc) == [] and table["title"] == "What rose fastest in Sep 2026" and len(table["rows"]) == 7 and "overlap" in table["note"]
    assert table["rows"][0]["cells"]["c0"]["text"].startswith("Machinery") and doc["cells"][table["rows"][0]["cells"]["c1"]["cell"]]["display"] == "22.5%"


async def test_the_jobs_figure_is_a_whole_document_with_one_decimal():
    p = page()
    p["series"]["unemployment"] = {"label": "Unemployment rate", "unit": "%", "freq": "M", "source": "MoSPI", "points": [[d.isoformat(), v] for d, v in zip(ends((2025, 4), 18), [5.1, 5.6, 5.6, 5.2] * 4 + [4.9, 4.7])]}
    doc = await made("ECO-13", **{"/api/macro": p})
    said = D.to_text(doc)
    assert doc and D.validate(doc) == [] and "unemployment rate was 4.7% in Sep 2026" in lead(doc) and "people aged 15 and above" in said
    assert "The latest is the lowest FinLit holds, since Apr 2025." in said and "Highest FinLit holds, since Apr 2025" in said          # the record's start, not all of history


async def test_reserves_name_their_unit_and_the_year_ago_row_is_not_told_twice():
    assert "| Reading | Reserves, US$ billion | When |" in D.to_text(await made("CUR-07"))
    rows = [r["cells"]["c0"]["text"] for r in next(b for b in (await made("CUR-01"))["blocks"] if b["kind"] == "table")["rows"]]
    assert rows == ["Latest", "The day before", "Lowest in a year"]          # the lowest is the day a year earlier, told once


async def test_an_index_whose_last_close_is_older_says_its_own_day():
    level = {"marketOpen": False, "items": [dict(ANSWERS["/api/indices"]["items"][0]), {**ANSWERS["/api/indices"]["items"][1], "date": "2026-12-23"}]}
    doc = await made("MKT-01", **{"/api/indices": level})
    assert D.validate(doc) == [] and lead(doc) == "The Nifty 50 closed at 26,150.40 on 24 Dec 2026, up 0.42%, and the Sensex at 85,410.15 on 23 Dec 2026, the last close FinLit holds, down 0.10%."


async def test_a_year_ago_that_is_the_lowest_is_one_row_and_one_equal_to_the_latest_keeps_its_own():
    rows = lambda doc: [r["cells"]["c0"]["text"] for r in next(b for b in doc["blocks"] if b["kind"] == "table")["rows"]]          # noqa: E731
    assert rows(await made("ECO-05", **output(13.2, -0.9))) == ["Latest", "The one before", "Lowest since Oct 2024"]
    assert "A year earlier" in rows(await made("ECO-05", **output(-0.9, -0.9)))


async def test_no_sentence_or_title_has_a_minus_for_a_reading_below_zero():
    def titles(doc):
        return D.said(next(b for b in doc["blocks"] if b["kind"] == "chart")["title"], doc["cells"])
    p = output(13.2, -0.9)
    p["/api/macro"]["series"]["iip"]["points"][-24][1] = -0.9
    doc = await made("ECO-05", **p)
    assert D.validate(doc) == [] and titles(doc) == "Industrial production (IIP) went up from a fall of 0.9% to growth of 13.2%, Oct 2024 to Sep 2026"
    w = page()
    w["series"]["wpi"] = line("wpi", ends((2024, 10), 24), [-0.5] + [1.0] * 10 + [-0.2] + [1.5] * 10 + [0.3, -0.7])
    doc = await made("What was India's WPI inflation last month?", **{"/api/macro": w})
    assert D.validate(doc) == [] and "\u2212" not in lead(doc) + titles(doc)
    assert "inflation was 0.70% below zero in Sep 2026, down from 0.30% in Aug 2026" in lead(doc) and "from 0.50% below zero to 0.70% below zero" in titles(doc)


async def test_reserves_say_in_line_one_that_the_months_of_imports_are_not_held():
    said = lead(await made("CUR-07"))
    assert said.endswith(" a year earlier; FinLit can't say how many months of imports they cover.") and len(said.split()) <= 45


@pytest.mark.parametrize("last,prev,year,says", [(4.7, 4.9, 4.7, "was 4.7% in Sep 2026, down from 4.9% in Aug 2026 and the same as a year earlier."), (4.7, 4.7, 4.7, "was 4.7% in Sep 2026, the same as in Aug 2026 and a year earlier."),
                                                 (4.7, 4.7, 5.2, "was 4.7% in Sep 2026, the same as in Aug 2026 and down from 5.2% a year earlier.")])
async def test_a_figure_that_has_not_changed_is_not_said_twice(last, prev, year, says):
    p = page()
    v = [5.0] * 18
    v[-1], v[-2], v[-13] = last, prev, year
    p["series"]["unemployment"] = {"label": "Unemployment rate", "unit": "%", "freq": "M", "source": "MoSPI", "points": [[d.isoformat(), x] for d, x in zip(ends((2025, 4), 18), v)]}
    doc = await made("ECO-13", **{"/api/macro": p})
    assert D.validate(doc) == [] and lead(doc).endswith(says)
