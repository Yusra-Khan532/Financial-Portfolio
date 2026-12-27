"""The coordinator, 27 Dec 2026: an industry's glance line read "<industry> has 0 listed companies in FinLit's records" when the count was
missing. A missing or zero count for a known industry leaves that sentence out; the rest of the line stands, and with nothing left the
lead is empty, so the page says the data has not loaded."""
from finlit.learn import live

D = {"name": "Banks"}
ST = {"word": "Rising together", "date": "2026-12-09"}


def test_a_missing_or_zero_count_leaves_the_companies_sentence_out():
    for data in ({"state": ST}, {"companies": 0, "state": ST}, {"companies": None, "state": ST}):
        lead = live.lead_for("t1_glance", data, D)
        assert "listed compan" not in lead and lead == "Sector Pulse reads “Rising together” as of 9 Dec 2026.", data
    assert live.lead_for("t1_glance", {"companies": 0}, D) == ""
    rot = {"companies": 0, "rotations": [{"name": "Private banks", "corner": "Leading", "rank": 2, "ranked": 9}]}
    assert live.lead_for("t1_glance", rot, D).startswith("On Sector Rotation its 1 industry is led by Private banks")
    assert live.lead_for("t1_glance", {"companies": 24, "state": ST}, D).startswith("Banks has 24 listed companies in FinLit's records; Sector Pulse")
    assert live.lead_for("t1_glance", {"companies": 1}, D) == "Banks has 1 listed company in FinLit's records."
