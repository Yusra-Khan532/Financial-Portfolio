"""What a FinLit Prism report lists for its readers and what only administrators see (finlit/prism_listed.py, the founder, 25 Dec 2026).

The tests take the names of what is left out from the fixture (every measure and signal the list does not name), so nothing private is written here.
"""

import json
import re
from pathlib import Path

import pytest

from finlit import prism
from finlit.prism_listed import FACTORS, FIGURES, HORIZONS, LISTED, SIGNALS, listed, listed_view, plain_rules, private_view
from finlit.prism_public import leaks, public_report
from finlit.prism_view import page_view
from test_integration import store  # noqa: F401  (fixture)
from test_prism import client, env, member  # noqa: F401  (fixtures and helpers)

HERE = Path(__file__).parent
SNAPSHOT = json.loads((HERE / "fixtures" / "prism" / "snapshot_example.json").read_text())
PAGE = page_view(public_report(prism.reader_view(SNAPSHOT)))
VIEW = listed_view(PAGE)
RULES = re.compile(r"or more scores|scoring range|estimate used: ?\d|limited to \d+/100|the divisor|× avg|as the formula", re.I)
SETTINGS = re.compile(r"\bEMA\b|\bSMA\b|\bMACD\b|\bRSI\b|\bADX\b|\bOBV\b|\bATR\b|\d+-day|\bsessions\b")


def left_out():
    """(measures, signals) of the fixture that the list does not name."""
    metrics = [m for m in PAGE["rating"]["metrics"] if not listed(m["part"], m["metric"])]
    signals = [f for h in HORIZONS for f in PAGE["technicalAssessment"][h]["factors"] if f["key"] not in SIGNALS[h]]
    return metrics, signals


def carries_nothing_private(answer) -> None:
    text = json.dumps(answer, ensure_ascii=False)
    metrics, signals = left_out()
    assert len(metrics) >= 4 and len(signals) >= 8
    shown_labels = {f["label"] for h in HORIZONS for f in PAGE["technicalAssessment"][h]["factors"] if f["key"] in SIGNALS[h]}
    shown_keys = {k for keys in SIGNALS.values() for k in keys} | {k for keys in FACTORS.values() for k in keys}
    for name in {m["metric"] for m in metrics} | {f["key"] for f in signals}:
        assert name in shown_keys or f'"{name}"' not in text, name
    for label in {m["label"] for m in metrics} | {f["label"] for f in signals}:
        assert label in shown_labels or label not in text, label
    assert not RULES.search(text) and "Count\"" not in text
    assert leaks(answer) == []


def test_the_page_and_the_server_use_one_list():
    page = HERE.parents[1] / "frontend" / "src" / "lib" / "prismListed.json"
    assert page.read_bytes() == (HERE.parents[0] / "finlit" / "prism_listed.json").read_bytes()
    metrics, signals = left_out()
    text = json.dumps(LISTED)
    assert not [n for n in {m["metric"] for m in metrics} | {f["label"] for f in signals} if n in text and n not in {k for v in FACTORS.values() for k in v}]


def test_a_report_carries_only_what_it_lists():
    before = json.dumps(PAGE)
    carries_nothing_private(listed_view(PAGE))
    assert json.dumps(PAGE) == before                                  # the argument is not changed
    assert listed_view(VIEW) == VIEW                                   # safe to run twice
    r = VIEW["rating"]
    assert r["final"] == PAGE["rating"]["final"] and r["parts"] == PAGE["rating"]["parts"] and r["metrics"]
    assert all(listed(m["part"], m["metric"]) for m in r["metrics"])
    assert set(r["unlisted"]) == set(FACTORS) and all(u["lean"] in ("up", "down", "mixed") for u in r["unlisted"].values())
    assert {x["key"] for x in VIEW["financialHistory"]["latest"]} <= FIGURES
    assert VIEW["warnings"] == []


def test_a_signal_says_what_it_means_without_its_settings():
    for h in HORIZONS:
        t = VIEW["technicalAssessment"][h]
        assert [f["key"] for f in t["factors"]] == [k for k in SIGNALS[h] if k in {f["key"] for f in PAGE["technicalAssessment"][h]["factors"]}]
        assert t["signalsComplete"] is True and "availableCount" not in t and "requiredCount" not in t and t["unlisted"] in ("up", "down", "mixed")
        for f in t["factors"]:
            assert f["detail"].endswith(".") and not SETTINGS.search(f["detail"]), f


def test_notes_never_state_a_rule():
    assert plain_rules("Financial leverage (assets divided by equity, 10x or more scores 0, 4x or less scores 100) in their place.") == \
        "Financial leverage (assets divided by equity) in their place."
    assert plain_rules("Uses assets divided by equity. Its 5x–20x scoring range is provisional, pending calibration.") == \
        "Uses assets divided by equity. How it is read for insurers is still being refined."
    assert plain_rules("Group estimate used: 52/100.") == ""
    assert plain_rules("Young listing: this company has 280 sessions of daily prices, from 10 Nov 2025. As on the chart, the rule is used.") == \
        "Young listing: this company has 280 sessions of daily prices, from 10 Nov 2025."
    page = {**PAGE, "review": {"parts": [{"key": "quality", "notes": [], "unavailable": [{"metric": "A_NEW_ONE", "label": "Brand new measure"}, {"metric": "ROE", "label": "Return on equity"}]}],
                               "notes": ["Unavailable information: Brand new measure, Return on equity. Estimates are not presented as company strengths or weaknesses."]}}
    assert listed_view(page)["review"]["notes"] == ["Unavailable information: Return on equity. Estimates are not presented as company strengths or weaknesses."]


def test_what_the_model_adds_later_is_not_sent_until_it_is_listed():
    page = json.loads(json.dumps(PAGE))
    page["rating"]["metrics"].append({"part": "quality", "metric": "A_NEW_ONE", "label": "Brand new measure", "value": 7, "status": "A", "reading": "weak"})
    page["technicalAssessment"]["shortTerm"]["factors"].append({"key": "new_one", "label": "Brand new signal", "status": "available", "direction": "adverse", "detail": "secret"})
    page["financialHistory"]["latest"].append({"key": "new_one", "label": "Brand new figure", "value": 1, "unit": "%"})
    text = json.dumps(listed_view(page))
    assert "Brand new" not in text and "secret" not in text
    private = json.dumps(private_view(page))
    assert all(w in private for w in ("Brand new measure", "Brand new signal", "secret", "Brand new figure"))


def test_administrators_get_everything_that_is_left_out_and_no_weight():
    metrics, signals = left_out()
    p = private_view(PAGE, "MFG")
    assert sum(len(x["rows"]) for x in p["parts"]) == len(metrics) and sum(len(p[h]["rows"]) for h in HORIZONS) == len(signals)
    assert all(r["label"] and r["value"] and r["status"] for x in p["parts"] for r in x["rows"])
    assert [len(p[h]["settings"]) for h in HORIZONS] == [len(VIEW["technicalAssessment"][h]["factors"]) for h in HORIZONS]
    assert p["group"] == "MFG" and leaks(p) == [] and p["shortTerm"]["available"] == p["shortTerm"]["required"] > 0


# ------------------------------------------------------------------ over HTTP
@pytest.mark.integration
async def test_only_an_administrator_who_sees_everything_gets_the_private_answer(env):  # noqa: F811
    app = env[0]
    gold, admin = await member(app, "gold"), await member(app, "basic", role="admin")
    made = await gold.post("/api/prism/reports", json={"symbol": "TCS", "statement": "consolidated"})
    assert made.status_code == 200
    rid = made.json()["id"]
    latest = "/api/prism/reports/latest?symbol=TCS"
    for body in (made.json(), (await gold.get(latest)).json(), (await admin.get(latest)).json(), (await gold.get(latest + "&view=summary")).json()):
        carries_nothing_private(body)
    # the report itself has one shape for everyone: nothing an administrator opens can be served to a member
    drop = ("freshness", "technical", "cached")
    one, two = [{k: v for k, v in (await c.get(latest)).json().items() if k not in drop} for c in (gold, admin)]
    assert one == two
    url = f"/api/prism/private?report={rid}"
    seen = await admin.get(url)
    assert seen.status_code == 200 and "no-store" in seen.headers["cache-control"]
    metrics, signals = left_out()
    text = json.dumps(seen.json(), ensure_ascii=False)
    assert all(f["label"] in text for f in signals) and sum(len(x["rows"]) for x in seen.json()["parts"]) == len(metrics) and leaks(seen.json()) == []
    # a member, a visitor and an administrator previewing a plan: the address does not exist
    for who, extra in ((gold, {}), (client(app), {}), (admin, {"X-FinLit-View-As": "gold"}), (gold, {"X-FinLit-View-As": "all"})):
        r = await who.get(url, headers=extra)
        assert r.status_code == 404 and r.json() == {"detail": "Not Found"}, (r.status_code, r.text[:200])
    assert (await admin.get("/api/prism/private?report=nonsense")).status_code == 422
    assert (await admin.get("/api/prism/private?report=" + "f" * 32)).status_code == 404

    def flat(routes):
        for r in routes:
            yield r
            yield from flat(getattr(getattr(r, "original_router", None) or r, "routes", None) or [])
    assert [r.include_in_schema for r in flat(app.routes) if getattr(r, "path", "").endswith("/private") and "prism" in getattr(r, "path", "") + getattr(r, "name", "")] == [False]          # not in the public list of addresses


@pytest.mark.integration
async def test_scores_leave_the_server_as_they_are_shown(env):  # noqa: F811
    app = env[0]
    gold = await member(app, "gold")
    assert (await gold.post("/api/prism/reports", json={"symbol": "TCS", "statement": "consolidated"})).status_code == 200
    one = (await gold.get("/api/prism/scores?symbols=TCS")).json()["scores"]["TCS"]
    point = (await gold.get("/api/prism/history?symbol=TCS")).json()["points"][-1]
    for final, parts, st, lt in ((one["final"], one["parts"], one["shortTerm"]["score"], one["longTerm"]["score"]), (point["final"], point["parts"], point["shortTerm"], point["longTerm"])):
        assert all(v == round(v, 1) for v in (final, *parts.values())) and all(v == round(v) for v in (st, lt))
