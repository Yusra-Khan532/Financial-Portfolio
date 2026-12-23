"""Task #923: after FinEdge's feed ends (22 Jan 2027, 23:59 IST) the shareholding series keeps serving the copy it holds and says so once a
quarter is due and missing ("provider figures as of <the day they were fetched>"); the premium details (pledge, lock-in, holders) keep their last figures,
labelled with their date, never blank or an error (finlit/provider_end.py, api.py serve_hit, mcp get_shareholding, the index screen,
ownership_insights)."""
import asyncio
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from finlit import ownership_insights as oi
from finlit import provider_end as PE

SEP_BODY = {"meta": {"generatedAt": "2027-01-10T20:00:00+00:00"}, "periods": ["Mar 2026", "Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "series": {"promoters": [50.0, 50.0, 50.0]}}


@pytest.mark.parametrize("text,end", [("Sep 2026", date(2026, 9, 30)), ("Dec 2026", date(2026, 12, 31)), ("Mar-27", date(2027, 3, 31)),
                                      ("June 2026", date(2026, 6, 30)), ("Aug 2026", None), ("", None), (None, None)])
def test_a_quarter_label_names_its_end(text, end):
    assert PE.quarter_end(text) == end


def test_a_quarter_is_due_21_days_after_its_end():
    assert PE.shareholding_due_missing("Sep 2026", date(2027, 1, 21)) == []                 # Dec 2026: due by 21 Jan, not yet late
    assert PE.shareholding_due_missing("Sep 2026", date(2027, 1, 22)) == ["Dec 2026"]
    assert PE.shareholding_due_missing("Sep 2026", date(2027, 4, 22)) == ["Dec 2026", "Mar 2027"]
    assert PE.shareholding_due_missing("Dec 2026", date(2027, 1, 30)) == []


def test_no_mark_before_the_feed_ends_or_while_nothing_is_due():
    assert PE.shareholding_mark("Jun 2026", date(2027, 1, 22)) is None                      # late, but the provider still answers
    assert PE.shareholding_mark("Dec 2026", date(2027, 1, 23)) is None                      # ended, and nothing is due
    assert PE.mark_ownership(SEP_BODY, date(2027, 1, 22)) is SEP_BODY


def test_the_mark_says_the_date_the_copy_stops_and_which_quarters_are_missing():
    mark = PE.shareholding_mark("Sep 2026", date(2027, 1, 23), date(2027, 1, 11))
    assert mark == {"asOf": "2027-01-11", "note": "provider figures as of 11 Jan 2027", "lastQuarter": "Sep 2026",
                    "missingQuarters": ["Dec 2026"],
                    "text": "Shareholding to Sep 2026: provider figures as of 11 Jan 2027. The Dec 2026 filing is due and not in FinLit's data yet."}
    marked = PE.mark_ownership(SEP_BODY, date(2027, 1, 23))     # its meta: built 10 Jan 20:00 UTC, the 11th in India
    assert marked["provider"] == mark and marked["series"] == SEP_BODY["series"] and "provider" not in SEP_BODY   # the stored one unchanged


def test_the_day_named_is_the_day_the_served_figures_were_fetched_never_a_made_up_one():
    """Task #899 (23 Dec 2026): the words named the feed's last day whatever was served; now the stored section's own day."""
    assert PE.served_day({"generatedAt": "2027-01-10T20:00:00+00:00"}) == date(2027, 1, 11) == PE.served_day({"generatedAt": "2027-01-10T20:00:00Z"})
    assert PE.served_day({"generatedAt": "2027-02-03T00:00:00+00:00", "providerAsOf": "2026-12-16"}) == date(2026, 12, 16)   # built from the stored copy
    assert PE.served_day({}) is None and PE.served_day(None) is None and PE.served_day({"generatedAt": "soon"}) is None
    assert PE.note(date(2026, 12, 16)) == "provider figures as of 16 Dec 2026" and PE.as_of(date(2026, 12, 16)) == "2026-12-16"
    for late in (None, date(2027, 2, 3)):                                                    # not known, or rebuilt after the end
        assert PE.note(late) == "provider figures fetched by 22 Jan 2027" and PE.as_of(late) == "2027-01-22"
    assert "26 Dec" not in Path(PE.__file__).read_text(encoding="utf-8")


def test_ist_day_boundary_is_the_end():
    assert PE.today_ist(datetime(2027, 1, 22, 18, 29, tzinfo=timezone.utc)) == date(2027, 1, 22)     # 23:59 IST: still the 22nd
    assert PE.ended(PE.today_ist(datetime(2027, 1, 22, 18, 30, tzinfo=timezone.utc)))               # 00:00 IST on the 23rd


# ------------------------------------------------------------------------------------------------ the premium details
def test_kept_premium_figures_are_labelled_with_their_date_after_the_end():
    fetched = datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)
    extra = {"structure": {"periods": ["Sep 2026"]}, "holders": [["X", "dii", 1.2, 1.0]]}
    before = oi.premium_block("ok", None, extra, fetched, today=date(2026, 12, 20))
    assert "note" not in before and before["state"] == "ok"
    after = oi.premium_block("ok", None, extra, fetched, today=date(2027, 2, 1))
    assert after["state"] == "ok" and after["reason"] is None and after["has"] == {"structure": True, "holders": True}
    assert after["asOf"] == "2026-12-11" and after["note"] == "provider figures as of 11 Dec 2026"   # 20:00 UTC is the 11th in IST
    unknown = oi.premium_block("ok", None, extra, None, today=date(2027, 2, 1))
    assert unknown["note"] == "provider figures fetched by 22 Jan 2027" and unknown["asOf"] == "2027-01-22"   # no date kept: only what is certain
    missing = oi.premium_block("missing", oi.REASON_ENDED, None, None, today=date(2027, 2, 1))
    assert missing["reason"].startswith("These details came from the data provider, whose feed ended on 22 Jan 2027") and "note" not in missing


class _Conn:
    def __init__(self):
        self.sql = []

    async def fetch(self, sql, *a):
        return []

    async def execute(self, sql, *a):
        self.sql.append((sql, a))


class _Acq:
    def __init__(self, c):
        self.c = c

    async def __aenter__(self):
        return self.c

    async def __aexit__(self, *a):
        return False


class _Redis:
    async def zrange(self, *a, **k):
        return []


class _Store:
    def __init__(self, c):
        self.pool = type("P", (), {"acquire": lambda _s: _Acq(c)})()
        self.redis = _Redis()


def test_after_the_end_the_job_makes_no_premium_call_and_says_why_for_companies_that_never_had_them(monkeypatch):
    monkeypatch.setattr(PE, "today_ist", lambda now=None: date(2027, 1, 25) if now is None else date(2026, 12, 11))
    monkeypatch.setattr(oi, "_tracked_companies", lambda store: asyncio.sleep(0, result=set()))

    def no_call(*a, **k):
        raise AssertionError("no premium call after the feed ended")
    monkeypatch.setattr(oi, "fetch_premium", no_call)
    c = _Conn()
    settings = type("S", (), {"site_api_url": "http://site", "cms_jwt_secret": "s" * 40})()
    res = asyncio.run(oi.refresh(_Store(c), settings))
    assert res["status"] == "ok" and res["premium"] == "ended"
    (sql, args), = c.sql
    assert "premium_state = 'missing'" in sql and args == (oi.REASON_ENDED, "consolidated")


# ------------------------------------------------------------------------------------------------ where the mark is served
def test_the_section_route_the_ai_tool_and_the_index_screen_carry_the_mark():
    root = Path(__file__).resolve().parents[1] / "finlit"
    api = (root / "api.py").read_text(encoding="utf-8")
    serve = api[api.index("async def serve_hit"):api.index("async def redacted")]
    assert serve.index('if name in ("ownership", "financials"):') < serve.index("provider_end.mark_hit(name, hit, provider_end.today_ist())") \
        < serve.index("varies_by_plan(name)")
    tools = (root / "mcp" / "tools.py").read_text(encoding="utf-8")
    get = tools[tools.index("async def get_shareholding"):tools.index("RANGES = ")]
    assert 'mark = o.get("provider")' in get and "notes.insert(0, mark[\"text\"]" in get
    assert "provider_end.shareholding_mark(quarter_label(b), provider_end.today_ist())" in (root / "holdings_screen.py").read_text(encoding="utf-8")


def test_the_ai_tool_says_the_mark_before_any_figure():
    from finlit.mcp import tools as MT

    class GW:
        async def json(self, path, subject=None, **k):
            return PE.mark_ownership(dict(SEP_BODY, latest=[{"key": "promoters", "value": 50.0}]), date(2027, 1, 23))
    out = asyncio.run(MT.get_shareholding(GW(), {"symbol": "TCS"}))
    assert out.data["provider"]["missingQuarters"] == ["Dec 2026"] and out.as_of == "Sep 2026"
    assert out.notes[0].startswith("Shareholding to Sep 2026: provider figures as of 11 Jan 2027.")


# ------------------------------------------------------------------------------------------------ results (Reg 33)
def test_results_are_due_45_days_after_a_quarter_and_60_after_the_year():
    sep, mar = date(2026, 9, 30), date(2026, 3, 31)
    assert PE.results_due_missing(sep, mar, date(2027, 2, 14)) == {"quarters": [], "years": []}        # Dec 2026: due by 14 Feb
    assert PE.results_due_missing(sep, mar, date(2027, 2, 15)) == {"quarters": ["Dec 2026"], "years": []}
    assert PE.results_due_missing(sep, mar, date(2027, 5, 16)) == {"quarters": ["Dec 2026"], "years": []}   # Mar 2027: the year's 60 days
    assert PE.results_due_missing(sep, mar, date(2027, 5, 31)) == {"quarters": ["Dec 2026", "Mar 2027"], "years": ["Mar 2027"]}
    dec_year = date(2025, 12, 31)                                                                  # a company whose year ends in December
    assert PE.results_due_missing(date(2026, 9, 30), dec_year, date(2027, 3, 1)) == {"quarters": [], "years": []}   # due on 1 Mar itself
    assert PE.results_due_missing(date(2026, 9, 30), dec_year, date(2027, 3, 2)) == {"quarters": ["Dec 2026"], "years": ["Dec 2026"]}
    assert PE.results_due_missing(None, None, date(2027, 6, 1)) == {"quarters": [], "years": []}


def test_the_results_mark_names_what_is_missing():
    assert PE.results_mark(date(2026, 9, 30), date(2026, 3, 31), date(2027, 1, 22)) is None            # before the end: nothing
    assert PE.results_mark(date(2026, 9, 30), date(2026, 3, 31), date(2027, 1, 30)) is None            # ended, nothing due yet
    m = PE.results_mark(date(2026, 9, 30), date(2026, 3, 31), date(2027, 2, 15), date(2026, 12, 23))
    assert m["note"] == "provider figures as of 23 Dec 2026" and m["missingQuarters"] == ["Dec 2026"] and m["missingYears"] == []
    assert m["text"] == ("Results to Sep 2026: provider figures as of 23 Dec 2026. The results for the Dec 2026 quarter are due and not in "
                         "FinLit's data yet.")
    both = PE.results_mark(date(2026, 9, 30), date(2026, 3, 31), date(2027, 6, 1))
    assert both["text"].endswith("The results for the Dec 2026 quarter, the Mar 2027 quarter and the year to Mar 2027 are due and not in FinLit's data yet.")


def test_the_financials_section_is_marked_when_served_and_the_stored_one_is_left_alone():
    body = {"unit": "Cr", "quarterly": {"pl": {"periods": ["Jun 2026", "Sep 2026"], "periodEnds": ["2026-06-30", "2026-09-30"]}},
            "yearly": {"pl": {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"]}}}
    assert PE.mark_financials(body, date(2027, 1, 10)) is body
    marked = PE.mark_financials(body, date(2027, 2, 20))
    assert marked["provider"]["missingQuarters"] == ["Dec 2026"] and "provider" not in body and marked["quarterly"] is body["quarterly"]


def test_the_served_hit_carries_the_mark_with_a_new_validator_and_unmarked_sections_pass_through():
    import json as _json
    fin = {"quarterly": {"pl": {"periodEnds": ["2026-09-30"]}}, "yearly": {"pl": {"periodEnds": ["2026-03-31"]}}}
    hit = (_json.dumps(fin).encode(), '"abc"')
    assert PE.mark_hit("financials", hit, date(2027, 1, 10)) is hit                       # nothing due: the very same hit
    body, etag = PE.mark_hit("financials", hit, date(2027, 2, 20))
    assert _json.loads(body)["provider"]["missingQuarters"] == ["Dec 2026"] and etag != '"abc"'
    assert PE.mark_hit("financials", hit, date(2027, 2, 21))[1] != etag                  # the validator carries the day
    body, _ = PE.mark_hit("ownership", (_json.dumps(SEP_BODY).encode(), '"o"'), date(2027, 1, 23))
    assert _json.loads(body)["provider"]["missingQuarters"] == ["Dec 2026"]
    assert PE.mark_hit("summary", hit, date(2027, 2, 20)) is hit and PE.mark_hit("financials", (b"not json", '"x"'), date(2027, 2, 20)) == (b"not json", '"x"')


def test_get_financials_says_the_results_mark_before_any_figure():
    from finlit.mcp import tools as MT
    body = {"unit": "Cr", "meta": {"statement": "standalone", "generatedAt": "2027-02-01T03:00:00+00:00"},
            "quarterly": {"pl": {"periods": ["Sep 2026"], "periodEnds": ["2026-09-30"], "rows": []}},
            "yearly": {"pl": {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": []}}}

    class GW:
        async def json(self, path, *a, **k):
            return PE.mark_financials(body, date(2027, 2, 20))
    out = asyncio.run(MT.get_financials(GW(), {"symbol": "TCS", "period": "quarterly", "limit": 4}))
    assert out.notes[0].startswith("Results to Sep 2026: provider figures fetched by 22 Jan 2027.") and out.data["provider"]["missingQuarters"] == ["Dec 2026"]
