"""#899 (23 Dec 2026): FinEdge's end is one setting (finedge_end.py), read everywhere, and the words shown never name a day that is not true."""
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from finlit import calendars, candles, finedge_capture, finedge_end, filingfeed, ownership_insights, provider_end
from finlit.jobs import registry

ROOT = Path(__file__).resolve().parents[2]


def test_the_end_is_the_renewed_one_and_the_capture_stops_before_it():
    assert finedge_end.ENDS == "2027-01-22T23:59:00+05:30" and finedge_end.LAST_DAY == date(2027, 1, 22) and finedge_end.LAST_DAY_TEXT == "22 Jan 2027"
    assert finedge_end.CAPTURE_STOPS_AT.isoformat() == "2027-01-22T23:30:00+05:30"


def test_everything_tied_to_the_end_reads_it_from_there():
    assert registry.FINEDGE_ENDS == finedge_end.ENDS and registry.INGEST_DAY_UNTIL == finedge_end.LAST_DAY
    assert finedge_capture.FINEDGE_ENDS == finedge_end.ENDS_AT and provider_end.PROVIDER_ENDED == finedge_end.LAST_DAY
    assert candles.ACTIONS_SOURCE_ENDS == finedge_end.LAST_DAY
    for text in (calendars.ENDED_REASON, candles.ACTIONS_NOTE, ownership_insights.REASON_ENDED):
        assert finedge_end.LAST_DAY_TEXT in text, text
    assert finedge_end.LAST_DAY_TEXT in Path(filingfeed.__file__).read_text(encoding="utf-8") or "LAST_DAY_TEXT" in Path(filingfeed.__file__).read_text(encoding="utf-8")


def test_the_final_dates_lie_before_the_stop_in_their_order():
    src = Path(finedge_capture.__file__).read_text(encoding="utf-8")           # conftest moves the names themselves far ahead
    at = {n: datetime(*map(int, re.search(rf"^{n} = datetime\(([\d, ]+),", src, re.M).group(1).split(",")), tzinfo=finedge_end.IST)
          for n in ("FINAL_EARLIEST", "FINAL_LATEST", "FINAL_PRICES_FROM", "PARTIAL_FROM")}
    assert at["FINAL_EARLIEST"] < at["FINAL_LATEST"] <= at["FINAL_PRICES_FROM"] < at["PARTIAL_FROM"] < finedge_end.CAPTURE_STOPS_AT
    assert finedge_end.CAPTURE_STOPS_AT - at["FINAL_EARLIEST"] < timedelta(days=7)


def test_the_website_has_the_same_last_day_and_no_earlier_one():
    ts = (ROOT / "frontend/src/lib/providerMark.ts").read_text(encoding="utf-8")
    assert re.search(r'FEED_LAST_DAY = "([\d-]+)"', ts).group(1) == finedge_end.LAST_DAY.isoformat()
    earlier = re.compile(r"(as of|until|after|ends?|ended|fetched by)( on)? (20|26) Dec(ember)? 2026", re.I)
    for f in ("lib/providerMark.ts", "lib/qresults.ts", "lib/portfolioOverview.ts", "components/ProviderMark.tsx", "components/dashboard/DashProviderMarks.tsx",
              "components/admin/DataSourceAdmin.tsx"):
        assert not earlier.search((ROOT / "frontend/src" / f).read_text(encoding="utf-8")), f
    for m in (calendars, candles, provider_end, ownership_insights, finedge_capture):
        assert not earlier.search(Path(m.__file__).read_text(encoding="utf-8")), m.__name__
