"""Task #753 (Sector Pulse and Sector Rotation packs of 17 Dec 2026): the alert windows' other choices, worked out from the release files like the first three.
    flag     a standout stock of the sector made its new 1-year high in the week to this close (one alert per stock and week)
    bounce   any sector starts bouncing back (slug "any")
    top3     any sector enters the top 3 by rank (slug "any")
    week     a weekly summary (slug "all")
Made-up groups and symbols."""
import json

from finlit import sector_alerts as sa


def _release(tmp_path, closed=True):
    base = tmp_path / "by-sector"
    (base / "sectors").mkdir(parents=True, exist_ok=True); (base / "rotation").mkdir(parents=True, exist_ok=True)
    board = {"rows": [{"slug": "power", "name": "Power", "state_code": "thrust_c"}, {"slug": "realty", "name": "Realty", "state_code": "washout"},
                      {"slug": "metals", "name": "Metals", "state_code": "fading"}],
             "leader_flags": [{"symbol": "AAA", "name": "Alpha Steel", "group_slug": "metals", "sessions_ago": 2},
                              {"symbol": "BBB", "name": "Beta Alloys", "group_slug": "metals", "sessions_ago": 9},
                              {"symbol": "CCC", "name": "Gamma Homes", "group_slug": "realty", "sessions_ago": 0}]}
    (base / "sectors" / "_board.json").write_text(json.dumps(board))
    hist = {"power": ["washout", "thrust_c"], "realty": ["washout", "washout"], "metals": ["confirmed", "fading"]}
    for slug, codes in hist.items():
        (base / "sectors" / f"{slug}.json").write_text(json.dumps({"history": {"dates": ["2026-12-08", "2026-12-15"], "state_code": codes}}))
    rows = [{"slug": "power", "ranked": 3, "rank_history": [{"date": "2026-12-08", "rank": 5}, {"date": "2026-12-15", "rank": 2}]},
            {"slug": "realty", "ranked": 3, "rank_history": [{"date": "2026-12-08", "rank": 2}, {"date": "2026-12-15", "rank": 3}]},
            {"slug": "metals", "ranked": 3, "rank_history": [{"date": "2026-12-08", "rank": 1}, {"date": "2026-12-15", "rank": 4}]}]
    (base / "rotation" / "_map.json").write_text(json.dumps({"week_closed": closed, "rows": rows}))
    return tmp_path


def test_the_new_entries_are_kept_and_count_once_per_group():
    entries = ["flag:sectors:metals", "state:sectors:metals", "bounce:sectors:any", "top3:sectors:any", "week:sectors:all", "week:industries:all", "nope:sectors:any"]
    assert sa.parse(entries) == [("flag", "sectors", "metals"), ("state", "sectors", "metals"), ("bounce", "sectors", "any"), ("top3", "sectors", "any"),
                                 ("week", "sectors", "all"), ("week", "industries", "all")]
    assert sa.groups_alerted({"sectorAlerts": entries}) == 4      # metals, any, all (sectors), all (industries)


def test_any_reaches_every_group_and_all_stays_one_summary(tmp_path):
    rel = _release(tmp_path)
    assert sa.all_slugs(rel, "sectors") == ["power", "realty", "metals"]
    asked = sa.wanted(sa.parse(["bounce:sectors:any", "week:sectors:all", "flag:sectors:metals"]), None, {"sectors": sa.all_slugs(rel, "sectors")})
    assert asked == {("sectors", "power"): {"bounce"}, ("sectors", "realty"): {"bounce"}, ("sectors", "metals"): {"bounce", "flag"}, ("sectors", "all"): {"week"}}


def test_bounce_top3_and_flags_at_the_weekly_close(tmp_path):
    rel = _release(tmp_path)
    power = {e["kind"]: e for e in sa.events(rel, "sectors", "power")}
    assert power["bounce"]["to"] == "Bouncing back" and power["top3"]["rank"] == 2
    realty = sa.events(rel, "sectors", "realty")
    assert not [e for e in realty if e["kind"] in ("bounce", "top3", "state")]          # rank 2 -> 3 stays in the top 3; no state change
    assert [e["stock"] for e in realty if e["kind"] == "flag"] == ["Gamma Homes"]
    metals = sa.events(rel, "sectors", "metals")
    flags = [e for e in metals if e["kind"] == "flag"]
    assert [(e["stock"], e["period"]) for e in flags] == [("Alpha Steel", "2026-12-15:AAA")]   # Beta Alloys' high is older than the week
    assert not [e for e in metals if e["kind"] in ("bounce", "top3")]                   # Rising together -> Losing steam is no bounce; it left the top 3
    t, b = sa.message("Metals", "sectors", flags[0])
    assert t == "Alpha Steel made a new 1-year high, in Metals" and "2 sessions before this week's close" in b and "not investment advice" in b
    t, _ = sa.message("Power", "sectors", power["top3"])
    assert t == "Power entered the top 3 sectors by rank"
    t, _ = sa.message("Power", "sectors", power["bounce"])
    assert t == "Power started bouncing back on Sector Pulse"


def test_weekly_summary(tmp_path):
    rel = _release(tmp_path)
    w = sa.week_summary(rel, "sectors")
    assert w["period"] == "2026-12-15" and w["total"] == 3
    assert w["changed"] == ["Power (Below trend to Bouncing back)", "Metals (Rising together to Losing steam)"]
    t, b = sa.message("all", "sectors", w)
    assert t == "Sector Pulse, the week to 2026-12-15: 1 of 3 sectors rising"
    assert "1 bouncing back, 1 losing steam, 1 below trend" in b and "Changed this week: Power" in b and "not investment advice" in b
    for e in [w] + sa.events(rel, "sectors", "power") + sa.events(rel, "sectors", "metals"):
        t, b = sa.message("Power", "sectors", e)
        assert not any(x in (t + b).lower() for x in ("buy", "sell ", "target", "best"))


def test_nothing_before_the_week_has_closed(tmp_path):
    rel = _release(tmp_path, closed=False)
    assert sa.events(rel, "sectors", "metals") == [] and sa.week_summary(rel, "sectors") is None
