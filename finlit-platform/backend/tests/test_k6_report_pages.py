"""The nightly k6 report carries each page's p95 and max (27 Dec 2026): smoke.js adds one display-only entry per page beside the overall limit."""
import importlib.util
import json
import urllib.error
from pathlib import Path

import pytest
from pydantic import ValidationError

from finlit import monitoring as M
from test_auth import new_client
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "monitor_report.py"
SMOKE = Path(__file__).resolve().parents[2] / "tests" / "load" / "smoke.js"


def _mod():
    spec = importlib.util.spec_from_file_location("monitor_report", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_each_page_p95_and_max_reach_the_report_and_the_overall_figures_are_unchanged():
    summary = {"metrics": {"http_req_duration": {"avg": 821.2, "p(95)": 4414.0, "max": 5049.0},
                           "http_req_duration{page:/api/health}": {"avg": 410.0, "p(95)": 480.0, "max": 15300.0},
                           "http_req_duration{page:/api/jobs/status}": {"avg": 1100.0, "p(95)": 4400.0, "max": 5049.0},
                           "http_req_failed": {"value": 0.0}, "http_reqs": {"count": 72}}}
    k = _mod().k6_body("smoke", summary, 99, 2)["k6"]
    assert k["p95Ms"] == 4414.0 and k["avgMs"] == 821.2 and k["requests"] == 72 and k["passed"] is False and k["errorPct"] == 0.0
    assert k["pages"] == {"/api/health": {"p95Ms": 480.0, "maxMs": 15300.0}, "/api/jobs/status": {"p95Ms": 4400.0, "maxMs": 5049.0}}


def test_a_summary_without_page_entries_gives_the_same_report_as_before():
    k = _mod().k6_body("weekly", {"metrics": {"http_req_duration": {"avg": 1.0, "p(95)": 2.0}, "http_reqs": {"count": 3}}}, 0, 10)["k6"]
    assert "pages" not in k and k["passed"] is True


def test_the_overall_limit_still_decides_and_every_page_has_a_display_only_entry():
    js = SMOKE.read_text()
    assert "http_req_duration: [`p(95)<${Number(__ENV.P95_MS || 1500)}`]" in js     # the pass/fail limit, unchanged
    assert "http_req_duration{page:${p}}" in js and "PAGE_SHOW_MS || 60000" in js and "...perPage" in js


# 27 Dec 2026 (the coordinator's review of #2803): the report must be one the site takes. K6In forbids unknown fields, so the page figures are part of
# it, and monitor_report keeps within its limits (20 pages, names of 100 characters).
def _summary(pages: int, name_len: int = 12) -> dict:
    m = {"http_req_duration": {"avg": 821.2, "p(95)": 4414.0, "max": 5049.0}, "http_req_failed": {"value": 0.0}, "http_reqs": {"count": 72}}
    for i in range(pages):
        m["http_req_duration{page:/" + f"{i:02d}".ljust(name_len, "x") + "}"] = {"avg": 1.0, "p(95)": 400.0 + i, "max": 900.0 + i}
    return {"metrics": m}


def test_the_real_report_is_one_the_ingest_model_takes_and_stays_within_its_limits():
    mod = _mod()
    assert (mod.PAGES_MAX, mod.PAGE_NAME_MAX) == (M.K6_PAGES_MAX, M.K6_PAGE_NAME_MAX)
    body = mod.k6_body("smoke", _summary(25, name_len=150), 99, 2)
    k = M.IngestIn.model_validate(body).k6
    assert len(k.pages) == 20 and all(len(n) == 100 for n in k.pages) and k.p95Ms == 4414.0
    assert M.IngestIn.model_validate(mod.k6_body("weekly", _summary(0), 0, 10)).k6.pages is None


def test_the_ingest_model_refuses_pages_beyond_its_limits():
    ok = {"run": "smoke", "passed": True, "requests": 1}
    for bad in ({str(i): {} for i in range(21)}, {"x" * 101: {}}, {"/": {"p95Ms": 1, "avgMs": 2}}, {"/": {"p95Ms": -1}}, {"": {}}):
        with pytest.raises(ValidationError):
            M.IngestIn.model_validate({"kind": "k6", "k6": {**ok, "pages": bad}})


class _Answer:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _sends(monkeypatch, mod, answers):
    sent = []

    def urlopen(req, timeout=None):
        sent.append(json.loads(req.data))
        code = answers.pop(0)
        if code != 200:
            raise urllib.error.HTTPError(req.full_url, code, "refused", {}, None)
        return _Answer()
    monkeypatch.setenv("MONITOR_INGEST_KEY", "k" * 40)
    monkeypatch.setattr(mod.urllib.request, "urlopen", urlopen)
    return sent


def test_a_site_that_refuses_the_page_figures_still_gets_the_nights_reading(monkeypatch, tmp_path, capsys):
    mod = _mod()
    f = tmp_path / "summary.json"
    f.write_text(json.dumps(_summary(3)))
    sent = _sends(monkeypatch, mod, [422, 200])
    assert mod.main(["k6", "smoke", str(f), "99", "2"]) == 0
    assert len(sent) == 2 and len(sent[0]["k6"]["pages"]) == 3 and "pages" not in sent[1]["k6"]
    assert {k: v for k, v in sent[0]["k6"].items() if k != "pages"} == sent[1]["k6"]     # the same reading, only the page figures left out
    out = capsys.readouterr().out
    assert "::warning::the console refused the k6 report: HTTP 422" in out and "console: 200" in out


def test_a_site_that_takes_the_report_gets_it_once_and_other_refusals_are_not_resent(monkeypatch, tmp_path, capsys):
    mod = _mod()
    f = tmp_path / "summary.json"
    f.write_text(json.dumps(_summary(3)))
    sent = _sends(monkeypatch, mod, [200])
    mod.main(["k6", "smoke", str(f), "0", "2"])
    assert len(sent) == 1 and "pages" in sent[0]["k6"]
    sent = _sends(monkeypatch, mod, [401])
    mod.main(["k6", "smoke", str(f), "0", "2"])
    assert len(sent) == 1 and "::warning::the console refused the k6 report: HTTP 401" in capsys.readouterr().out


@pytest.mark.integration
async def test_the_real_report_goes_through_the_route_and_is_kept_with_its_pages(app, monkeypatch):  # noqa: F811
    key = "m" * 40
    monkeypatch.setenv("MONITOR_INGEST_KEY", key)
    body = _mod().k6_body("smoke", _summary(25, name_len=150), 99, 2)
    async with new_client(app) as anon:
        r = await anon.post("/api/monitor/ingest", json=body, headers={"X-Monitor-Key": key})
        assert r.status_code == 200, r.text
    kept = json.loads(await app.state.store.redis.get(M.K6_KEY))
    assert len(kept["pages"]) == 20 and kept["pages"]["/00" + "x" * 97] == {"p95Ms": 400.0, "maxMs": 900.0} and kept["p95Ms"] == 4414.0
