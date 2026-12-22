"""Task #923: after FinEdge's feed ends (26 Dec 2026, 23:59 IST) the shareholding series keeps serving the copy it holds and says so once a
quarter is due and missing ("provider figures as of 26 Dec 2026"); the premium details (pledge, lock-in, holders) keep their last figures,
labelled with their date, never blank or an error (finlit/provider_end.py, api.py serve_hit, mcp get_shareholding, the index screen,
ownership_insights)."""
import asyncio
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from finlit import ownership_insights as oi
from finlit import provider_end as PE

SEP_BODY = {"periods": ["Mar 2026", "Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "series": {"promoters": [50.0, 50.0, 50.0]}}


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
    assert PE.shareholding_mark("Jun 2026", date(2026, 12, 26)) is None                     # late, but the provider still answers
    assert PE.shareholding_mark("Sep 2026", date(2026, 12, 27)) is None                     # ended, but Dec 2026 is not due yet
    assert PE.mark_ownership(SEP_BODY, date(2027, 1, 15)) is SEP_BODY


def test_the_mark_says_the_date_the_copy_stops_and_which_quarters_are_missing():
    mark = PE.shareholding_mark("Sep 2026", date(2027, 1, 22))
    assert mark == {"asOf": "2026-12-26", "note": "provider figures as of 26 Dec 2026", "lastQuarter": "Sep 2026",
                    "missingQuarters": ["Dec 2026"],
                    "text": "Shareholding to Sep 2026: provider figures as of 26 Dec 2026. The Dec 2026 filing is due and not in FinLit's data yet."}
    marked = PE.mark_ownership(SEP_BODY, date(2027, 1, 22))
    assert marked["provider"] == mark and marked["series"] == SEP_BODY["series"] and "provider" not in SEP_BODY   # the stored one unchanged


def test_ist_day_boundary_is_the_end():
    assert PE.today_ist(datetime(2026, 12, 26, 18, 29, tzinfo=timezone.utc)) == date(2026, 12, 26)   # 23:59 IST: still the 26th
    assert PE.ended(PE.today_ist(datetime(2026, 12, 26, 18, 30, tzinfo=timezone.utc)))              # 00:00 IST on the 27th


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
    assert unknown["note"] == "provider figures as of 26 Dec 2026"
    missing = oi.premium_block("missing", oi.REASON_ENDED, None, None, today=date(2027, 2, 1))
    assert missing["reason"].startswith("These details came from the data provider, whose feed ended on 26 Dec 2026") and "note" not in missing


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
    monkeypatch.setattr(PE, "today_ist", lambda now=None: date(2027, 1, 5) if now is None else date(2026, 12, 11))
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
    assert serve.index('if name == "ownership":') < serve.index("with_provider_mark(hit)") < serve.index("varies_by_plan(name)")
    assert "provider_end.mark_ownership(body, day)" in api
    tools = (root / "mcp" / "tools.py").read_text(encoding="utf-8")
    get = tools[tools.index("async def get_shareholding"):tools.index("RANGES = ")]
    assert 'mark = o.get("provider")' in get and "notes.insert(0, mark[\"text\"]" in get
    assert "provider_end.shareholding_mark(quarter_label(b), provider_end.today_ist())" in (root / "holdings_screen.py").read_text(encoding="utf-8")


def test_the_ai_tool_says_the_mark_before_any_figure():
    from finlit.mcp import tools as MT

    class GW:
        async def json(self, path, subject=None, **k):
            return PE.mark_ownership(dict(SEP_BODY, latest=[{"key": "promoters", "value": 50.0}]), date(2027, 1, 22))
    out = asyncio.run(MT.get_shareholding(GW(), {"symbol": "TCS"}))
    assert out.data["provider"]["missingQuarters"] == ["Dec 2026"] and out.as_of == "Sep 2026"
    assert out.notes[0].startswith("Shareholding to Sep 2026: provider figures as of 26 Dec 2026.")
