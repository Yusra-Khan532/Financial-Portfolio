"""The nightly k6 report carries each page's p95 and max (27 Dec 2026): smoke.js adds one display-only entry per page beside the overall limit."""
import importlib.util
from pathlib import Path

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
