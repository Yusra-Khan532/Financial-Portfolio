"""For #789: a fact build never records a failed fetch as "no results" (data-even found six companies recorded so during a 429 spell, which moved
two reports' sums and medians). A successful empty answer and a failed call are told apart; a failed call is tried again after a wait (a 429: at
least 60 s); a company still failing stops the build, names it, and no fact file is written."""
from __future__ import annotations

import importlib.util
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest


def _facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_789", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    mod.PACE_S = 0.0           # the pace has its own test below; here only the retries' waits are counted
    return mod


class _Reply:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http(code, retry_after=None):
    hdrs = {"Retry-After": retry_after} if retry_after else {}
    return urllib.error.HTTPError("https://x/p", code, "err", hdrs, io.BytesIO(b""))


def _serve(monkeypatch, facts, plan):
    """Each call takes the next step of `plan`: a dict (a JSON reply), bytes (a raw reply), or an exception to raise."""
    calls = []

    def fake(req, timeout=60):
        calls.append(req.full_url)
        step = plan.pop(0) if len(plan) > 1 else plan[0]
        if isinstance(step, Exception):
            raise step
        return _Reply(step if isinstance(step, bytes) else json.dumps(step).encode())
    monkeypatch.setattr(facts.urllib.request, "urlopen", fake)
    return calls


def test_a_429_then_success_waits_fifteen_minutes_and_returns_the_answer(monkeypatch):
    facts = _facts()
    waits = []
    calls = _serve(monkeypatch, facts, [_http(429), {"items": {"AAA": {"quarterly": {}}}}])
    got = facts.fetch_json("https://x", "/api/batch/stocks/financials?symbols=AAA", sleep=waits.append)
    assert got == {"items": {"AAA": {"quarterly": {}}}} and len(calls) == 2 and waits == [900.0]


def test_a_shorter_retry_after_still_waits_fifteen_minutes_and_other_failures_wait_five_seconds_more_each_try(monkeypatch):
    facts = _facts()
    waits = []
    _serve(monkeypatch, facts, [_http(429, "90"), _http(503), {"ok": 1}])
    assert facts.fetch_json("https://x", "/p", sleep=waits.append) == {"ok": 1} and waits == [900.0, 10.0]
    waits.clear()
    _serve(monkeypatch, facts, [TimeoutError(), b"<html>busy</html>", {"ok": 2}])
    assert facts.fetch_json("https://x", "/p", sleep=waits.append) == {"ok": 2} and waits == [5.0, 10.0]


def test_a_404_is_an_answer_and_a_refusal_is_not_asked_again(monkeypatch):
    facts = _facts()
    _serve(monkeypatch, facts, [_http(404)])
    assert facts.fetch_json("https://x", "/p", sleep=lambda s: None) is None
    calls = _serve(monkeypatch, facts, [_http(403)])
    with pytest.raises(facts.FetchFailed):
        facts.fetch_json("https://x", "/p", sleep=lambda s: None)
    assert len(calls) == 1


def test_a_persistent_429_stops_after_three_tries(monkeypatch):
    facts = _facts()
    waits = []
    calls = _serve(monkeypatch, facts, [_http(429)])
    with pytest.raises(facts.FetchFailed) as e:
        facts.fetch_json("https://x", "/p", sleep=waits.append)
    assert "429" in str(e.value) and len(calls) == 3 and waits == [900.0, 900.0]


def test_a_company_the_batch_left_out_is_asked_once_on_the_single_route(monkeypatch):
    facts = _facts()
    waits = []
    # the batch holds AAA only; the single route: BBB answers 404 (a real "no results"), DDD answers busy (not stored at build time)
    plan = [{"items": {"AAA": {"quarterly": {"pl": {}}}}}, _http(404), {"status": "busy"}]
    calls = _serve(monkeypatch, facts, plan)
    fin, failed, not_stored = facts.fetch_financials_all("https://x", ["AAA", "BBB", "DDD"], [], sleep=waits.append, single_route=True)
    assert set(fin) == {"AAA"} and failed == {} and set(not_stored) == {"DDD"} and "busy" in not_stored["DDD"]
    assert "BBB" not in not_stored                                                   # a 404 is an answer: no results
    assert [c.rsplit("/", 2)[-2] for c in calls[1:]] == ["BBB", "DDD"] and len(calls) == 3                                   # one call each


def test_a_failed_single_call_is_named_and_a_stored_answer_is_kept(monkeypatch):
    facts = _facts()
    _serve(monkeypatch, facts, [{"items": {}}, {"quarterly": {"pl": {"periods": ["Sep 2026"]}}}, _http(429), _http(429), _http(429)])
    fin, failed, not_stored = facts.fetch_financials_all("https://x", ["AAA", "CCC"], ["AAA"], sleep=lambda s: None, single_route=True)
    assert set(fin) == {"AAA"} and set(failed) == {"CCC"} and "429" in failed["CCC"] and not_stored == {}
    # a whole batch that fails, and whose companies then fail one by one too, names every company
    _serve(monkeypatch, facts, [_http(502)])
    fin, failed, not_stored = facts.fetch_financials_all("https://x", ["AAA", "BBB"], [], sleep=lambda s: None, single_route=True)
    assert fin == {} and set(failed) == {"AAA", "BBB"} and "502" in failed["AAA"]


def test_a_build_with_a_failed_company_writes_no_fact_file(monkeypatch, tmp_path):
    facts = _facts()
    out = tmp_path / "facts"

    def fake_build(doc_id, base, top, prices_from=None):
        raise facts.FactBuildFailed("not written: the results of 1 companies could not be fetched (try again later): Balaji Amines "
                                    "(BALAMINES): its results call failed: HTTP 429")
    monkeypatch.setattr(facts, "build", fake_build)
    monkeypatch.setattr(sys, "argv", ["deep_report_facts.py", "A-I-x", "--out", str(out)])
    with pytest.raises(SystemExit) as e:
        facts.main()
    assert e.value.code and "BALAMINES" in str(e.value.code) and not (out / "A-I-x.json").exists()


def test_the_build_refuses_before_any_sum_when_a_fetch_failed(monkeypatch):
    facts = _facts()
    rows = [{"symbol": s, "name": n, "market_cap": mc, "cls_macro": "Financial Services", "cls_sector": "Financial Services", "cls_industry": "Banks",
             "nse_industry": "Banks"} for s, n, mc in (("AAA", "Aaa Bank", 50000.0), ("NEOGEN", "Neogen", 4000.0))]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {r["symbol"]: {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Banks",
                                                "basic_industry": "Private Sector Bank"} for r in rows}}
        return {}
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all",
                        lambda base, syms, prep, sleep=None: ({"AAA": {}}, {"NEOGEN": "its results call failed: HTTP 429"}, {}))
    with pytest.raises(facts.FactBuildFailed) as e:
        facts.build("A-I-financial-services--banks", "https://x", 25)
    assert "Neogen (NEOGEN): its results call failed: HTTP 429" in str(e.value.code)


def test_a_company_not_stored_at_build_time_is_named_in_the_fact_file(monkeypatch):
    facts = _facts()
    rows = [{"symbol": s, "name": n, "market_cap": mc, "cls_macro": "Financial Services", "cls_sector": "Financial Services", "cls_industry": "Banks",
             "nse_industry": "Banks"} for s, n, mc in (("AAA", "Aaa Bank", 50000.0), ("BIKAJI", "Bikaji Foods", 9000.0))]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {r["symbol"]: {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Banks",
                                                "basic_industry": "Private Sector Bank"} for r in rows}}
        raise OSError("offline")                                                      # every optional block keeps its reason
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all", lambda base, syms, prep, sleep=None: (
        {"AAA": {}}, {}, {"BIKAJI": "not stored at build time: FinLit's copy of its statements was being prepared (busy)"}))
    f = facts.build("A-I-financial-services--banks", "https://x", 25)
    assert f["results_not_stored"] == [{"symbol": "BIKAJI", "name": "Bikaji Foods",
                                        "why": "not stored at build time: FinLit's copy of its statements was being prepared (busy)"}]
    assert "results_not_stored" in f["rules"] and "never count as companies with no results" in f["rules"]


def test_every_live_call_keeps_the_builders_pace(monkeypatch):
    facts = _facts()
    facts.PACE_S = 15.0
    facts._LAST[0] = 0.0
    now = [1000.0]
    waits = []

    def sleep(s):
        waits.append(s)
        now[0] += s
    facts.pace(sleep, lambda: now[0])                        # the first call: no wait
    now[0] += 4.0
    facts.pace(sleep, lambda: now[0])                        # 4 s later: waits the other 11 s
    now[0] += 20.0
    facts.pace(sleep, lambda: now[0])                        # 20 s later: no wait
    assert waits == [11.0]
    assert facts.RATE_WAIT_S == 900.0 and facts.PACE_S >= 15.0


def test_by_default_no_single_company_call_is_made_and_the_left_out_are_named(monkeypatch):
    # the sessions share one address and the site's build queue allows 30 single-company calls an hour (the coordinator, 21 Dec 13:55Z)
    facts = _facts()
    calls = _serve(monkeypatch, facts, [{"items": {"AAA": {"quarterly": {"pl": {}}}}}])
    fin, failed, not_stored = facts.fetch_financials_all("https://x", ["AAA", "BIKAJI", "DODLA"], ["BIKAJI"], sleep=lambda s: None)
    assert len(calls) == 1 and "/api/batch/" in calls[0]                               # the batch only
    assert set(fin) == {"AAA"} and failed == {} and set(not_stored) == {"BIKAJI", "DODLA"}
    assert "not in FinLit's stored copies" in not_stored["BIKAJI"] and facts.SINGLE_ROUTE is False
    # a failed batch is still a failure, named, never "not stored"
    _serve(monkeypatch, facts, [_http(429)])
    fin, failed, not_stored = facts.fetch_financials_all("https://x", ["AAA"], [], sleep=lambda s: None)
    assert set(failed) == {"AAA"} and not_stored == {}


def test_a_runner_that_wraps_get_is_obeyed_and_its_refusal_goes_up_and_fetch_financials_keeps_its_dict_shape():
    # A3-auto's runner (finlit/world/offload/deep_writer.py polite) replaces the script's `get` with its own paced, refusal-aware one and reads
    # `fetch_financials` as a dict: every call of the builder goes through that `get`, and a refusal it raises is never retried or swallowed
    facts = _facts()
    calls = []

    class Refused(Exception):
        pass

    def runner_get(base, path, tries=1):
        calls.append(path)
        if path.startswith("/api/batch/stocks/financials"):
            return {"items": {"AAA": {"quarterly": {"pl": {}}}}}
        raise Refused(path)
    facts.get = runner_get
    got = facts.fetch_financials("https://x", ["AAA", "BBB"], ["AAA"])
    assert got == {"AAA": {"quarterly": {"pl": {}}}} and calls == ["/api/batch/stocks/financials?symbols=AAA,BBB"]
    with pytest.raises(Refused):
        facts.fetch_json("https://x", "/api/screener/universe", sleep=lambda s: None)
    assert calls[-1] == "/api/screener/universe" and calls.count("/api/screener/universe") == 1
