"""Task #869 (the owner's Multibagg/FinLit member run of 20 Dec 2026): three live faults in the deep reports, each fixed where it starts and
guarded here so it cannot ship again.

1. A sentence with its figure missing ("RBI raised the repo rate by 0.5 points to . reprice first"): the audit refuses a word that needs a number
   followed straight by punctuation (scripts/deep_report_audit.py missing_figures).
2. Two median P/Es for the same 43 companies (42.1x and 34.3x): a lead kept the median as fixed text inside a ranking sentence while the body's
   copy was live and refilled every night. The audit refuses a fixed copy of a live group median (frozen_twins); the ranking stays dated, the
   median is marked.
3. The Quick view said 18 Dec and the Full report 20 Dec for the same prices: the night's figures took the day the scores were last worked out (a
   Sunday run) instead of the day their prices traded (learn/figures.figures_day)."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.learn import figures, pack

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit as audit  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
FACTS = {"as_of": "2026-12-17", "aggregate": {"with_pe_ttm": 43, "companies_100cr_plus": 164, "with_pe": 148, "with_return_1y": 150, "companies": 233}}
LIVE = '<p>The median P/E is <span class="lv" data-lv="a:median_pe_ttm:1">42.1</span>× across the 43 companies with a profit.</p>'


def _doc(lead: str, body: str = LIVE) -> dict:
    return {"sections": [{"key": "val", "lead": lead, "body_html": body}]}


def test_a_figure_missing_from_a_sentence_fails_the_audit():
    doc = _doc("Rates rose.", "<p>RBI raised the repo rate by 0.5 points to . Repo-linked loans reprice first.</p>")
    assert any("a figure is missing" in e and "points to ." in e for e in audit.missing_figures(doc))
    ok = _doc("Rates rose.", "<p>RBI raised the repo rate by 0.5 points to <b>6.00%</b>. <span class=\"kd-term\">Repo-linked loans</span> reprice first.</p>")
    assert audit.missing_figures(ok) == []


def test_a_fixed_copy_of_a_live_median_fails_and_the_split_sentence_passes():
    twin = _doc("Median P/E is 42.1× across the 43 companies worth ₹100 Cr or more, and among the leaders P/E runs from 19.3× to 155.0×.")
    assert any("fixed copy of the live median_pe_ttm" in e for e in audit.frozen_twins(twin, FACTS))
    split = _doc('Median P/E is <span class="lv" data-lv="a:median_pe_ttm:1">42.1</span>× across the 43 companies worth ₹100 Cr or more. '
                 "Among the leaders P/E runs from 19.3× to 155.0× (prices of 17 Dec 2026).")
    assert audit.frozen_twins(split, FACTS) == []


def test_another_group_or_another_day_is_not_a_twin():
    part = _doc("The median P/E is 20.9× across the 26 software and consulting companies.")      # a part of the industry, named with its count
    words = _doc("The three exchanges with four quarters of results have a median P/E of 55.6×.")
    other_day = _doc("The team's report gave a median P/E of 32.1× on 10 Dec 2026.")              # another source and day, named with its date
    assert audit.frozen_twins(part, FACTS) == [] and audit.frozen_twins(words, FACTS) == [] and audit.frozen_twins(other_day, FACTS) == []


@pytest.mark.parametrize("doc_id", pack.deep_ids())
def test_no_deep_report_holds_a_missing_figure_or_a_fixed_copy_of_a_live_median(doc_id):
    root = Path(__file__).resolve().parents[2]
    doc = json.loads((root / "backend" / "finlit" / "learn" / "data" / "deep" / f"{doc_id}.json").read_text(encoding="utf-8"))
    facts = json.loads((root / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text(encoding="utf-8"))
    assert audit.missing_figures(doc) == [] and audit.frozen_twins(doc, facts) == []


def test_the_figures_date_is_the_day_their_prices_traded():
    sunday_run = datetime(2026, 12, 20, 3, 15, tzinfo=timezone.utc)              # the weekend's scores, worked out on Sunday morning
    friday_close = datetime(2026, 12, 18, 15, 59, tzinfo=IST)                     # the last trade in the quote list
    assert figures.figures_day(sunday_run, friday_close) == "2026-12-18"
    assert figures.figures_day(sunday_run, None) == "2026-12-20"                   # no trade time stored: the scores' own day
    assert figures.figures_day(datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc), datetime(2026, 12, 19, 10, 0, tzinfo=IST)) == "2026-12-18"
    assert figures.figures_day(None, friday_close) is None
    late_evening = datetime(2026, 12, 18, 19, 0, tzinfo=timezone.utc)             # 00:30 IST on 19 Dec, still Friday's prices
    assert figures.figures_day(late_evening, friday_close) == "2026-12-18"


def test_a_listed_company_whose_name_begins_like_a_banned_one_is_a_company_not_that_site():
    # A3-odd's Software Products and Garments reports name IRIS RegTech Solutions and Iris Clothings, listed companies of their groups (as their
    # fact files hold them); the bare word, or a company the group does not list, is still refused
    facts = {"companies": [{"symbol": "IRIS", "name": "IRIS Regtech Solutions Ltd"}, {"symbol": "IRISDOREME", "name": "Iris Clothings Ltd"}]}
    assert not audit.names_another_site('<p><a href="/stocks/IRIS">IRIS RegTech Solutions</a> grew its sales.</p>', facts)
    assert not audit.names_another_site("<p>Iris Clothings, a kids' wear maker, and IRIS <b>Regtech</b>'s revenue.</p>", facts)
    assert audit.names_another_site("<p>Iris says the sector looks cheap.</p>", facts)
    assert audit.names_another_site("<p>IRIS Research notes a turn.</p>", facts)
    assert audit.names_another_site("<p>IRIS RegTech Solutions grew.</p>", {"companies": []})       # not a listed company of this group
    assert audit.names_another_site("<p>a multibagger story</p>", facts) and audit.names_another_site("<p>our research desk</p>", facts)
    assert not audit.names_another_site("<p>IRIS Business Services filed results.</p>", None)            # the rule's own exception holds
    doc = {"doc_id": "x", "sections": [{"key": "cos", "lead": "", "body_html": "<p>IRIS RegTech Solutions grew.</p>"}]}
    assert not any("names another site" in e for e in audit.depth(doc, facts))
    assert any("names another site" in e for e in audit.depth(doc, {"companies": []}))
