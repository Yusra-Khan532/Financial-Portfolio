"""27 Dec 2026: a ratio group never lists a ratio without a figure. Steps that take a figure out of `latest` (and give its reason in `blanks`)
left the ratio in its group, so the page's "All ratios today" failed on it (Vodafone Idea's stored report: cash_conversion_cycle)."""
import json
from pathlib import Path

from finlit import snapshot
from finlit.auth.entitlements import redact_section

IDEA = json.loads((Path(__file__).parent / "fixtures" / "idea_ratios_27dec2026.json").read_text(encoding="utf-8"))   # live, 27 Dec 2026


def _bad_groups(view):
    latest = view.get("latest") or {}
    return [(g["id"], k) for g in view.get("groups") or [] for k in g.get("keys") or [] if k not in latest]


def test_vodafone_ideas_stored_report_lists_a_ratio_without_a_figure_and_is_served_without_it():
    assert _bad_groups(IDEA) == [("efficiency", "cash_conversion_cycle")]                       # the fault as stored
    for plan in ("free", "silver", "gold"):
        served = redact_section("ratios", json.loads(json.dumps(IDEA)), plan)
        assert _bad_groups(served) == []
        assert "cash_conversion_cycle" in served["blanks"]                                       # the reason for the blank still goes out


def test_every_ratio_taken_out_in_turn_leaves_its_group():
    keys = [k for g in IDEA["groups"] for k in g["keys"] if k in IDEA["latest"]]
    for k in keys:
        view = json.loads(json.dumps(IDEA))
        view["latest"].pop(k)
        view.setdefault("blanks", {})[k] = "taken out"
        snapshot.groups_follow_latest(view)
        assert _bad_groups(view) == [] and view["blanks"][k] == "taken out"
        assert sum(len(g["keys"]) for g in view["groups"]) == sum(len([x for x in g["keys"] if x in IDEA["latest"]]) for g in IDEA["groups"]) - 1


def test_the_days_bound_takes_the_ratio_out_of_its_group_too():
    view = {"latest": {"debtor_days": {"value": 5000.0, "label": "Debtor days"}, "roe": {"value": 10.0}},
            "groups": [{"id": "efficiency", "keys": ["debtor_days"]}, {"id": "returns", "keys": ["roe"]}], "history": {"rows": {}, "periods": []}}
    snapshot._days_bound(view)
    snapshot.groups_follow_latest(view)
    assert view["groups"][0]["keys"] == [] and "debtor_days" in view["blanks"]


def test_a_full_build_lists_no_ratio_without_a_figure(reliance_bundle):
    from finlit.snapshot import build
    assert _bad_groups(build(reliance_bundle)["ratios"]) == []
