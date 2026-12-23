"""22 Dec 2026 (for #899, the coordinator from #2253's inventory, docs/finlit-ai/FINEDGE-AFTER-26-DEC.md): after FinEdge's access ends (26 Dec 2026)
no source gives FinLit a new split or bonus (FinEdge's /corporate-actions stops; NSE refuses the server, BSE's site is closed to it), so per-share
history and yields would go unadjusted with no word. Two visible marks, nothing guessed:
- from the end, the events section carries a standing note: actions after 26 Dec 2026 are not in the data unless marked;
- a one-day fall of more than 40% in the company's own closes after the end, that no recorded action explains (candles.ACTIONS), is named on
  the report as a possible split or bonus not yet adjusted (the price history before it stays on the old footing)."""
from datetime import datetime, timezone

from finlit import candles
from finlit.snapshot import build


def test_a_fall_after_the_end_no_action_explains_is_named():
    t = ["2026-12-24", "2026-12-28", "2026-12-29", "2026-12-30"]
    c = [1000.0, 1010.0, 202.0, 205.0]
    got = candles.unadjusted_after("ZZACT", t, c)
    assert got == [{"from": "2026-12-28", "fromClose": 1010.0, "day": "2026-12-29", "close": 202.0, "fall": 80.0}]
    assert candles.unadjusted_after("ZZACT", t[:2], c[:2]) == []                     # no fall
    assert candles.unadjusted_after("ZZACT", ["2026-11-01", "2026-11-02"], [1000.0, 200.0]) == []   # before the end: FinEdge's actions cover it


def test_a_recorded_action_explains_its_fall(monkeypatch):
    monkeypatch.setitem(candles.ACTIONS, "ZZACT", [("2026-12-29", 5.0, "1:5 split")])
    assert candles.unadjusted_after("ZZACT", ["2026-12-28", "2026-12-29"], [1010.0, 202.0]) == []


def test_the_report_carries_the_standing_note_from_the_end_and_names_the_fall(reliance_bundle):
    before = build(reliance_bundle, now=datetime(2026, 12, 22, 10, tzinfo=timezone.utc))
    assert "actionsNote" not in before["events"]
    after = build(reliance_bundle, now=datetime(2026, 12, 27, 10, tzinfo=timezone.utc))
    assert "26 Dec 2026" in after["events"]["actionsNote"] and "not adjusted" in after["events"]["actionsNote"]
    assert after["events"].get("unadjustedFalls", []) == []                          # RELIANCE's recorded closes hold no such fall
