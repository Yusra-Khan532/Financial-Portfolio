"""23 Dec 2026 (for #899; A3-odd, then the coordinator): #2457's rules (a filing with zero or nothing in every category is missing; the
year-ago filing is found by date) acted only when a company's ownership section was BUILT, so Venky's stored section of 06:24 UTC still served
its all-zero June 2026 filing (promoters 0 -> 56.11) to the industry facts. The same rules now apply when a stored section is READ, through ONE
function shared with the build (normalize/ownership.finish), so the two cannot drift apart: the report API (Store.get_section), the industry
facts and the index screen (holdings_screen.load_symbols) and the ownership insights (ownership_insights.parse_body)."""
import gzip
import hashlib
import json

import pytest

from finlit import holdings_screen as H, ownership_insights as OI
from finlit.normalize import ownership
from test_integration import store  # noqa: F401

# Venky's as stored on 23 Dec 2026 06:24 UTC (built before #2457): the June 2026 filing zero in every category, compared with "four columns back"
VENKYS = {"meta": {"symbol": "VENKEYS", "statement": "consolidated", "version": 6},
          "periods": ["Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "comparedWith": "Sep 2025",
          "series": {"promoters": [56.11, 56.11, 56.11, 56.11, 0.0, 56.11], "fii": [1.35, 1.3, 1.4, 1.14, 0.0, 2.02],
                     "dii": [0.17, 0.15, 0.15, 0.14, 0.0, 0.14], "public": [42.37, 42.44, 42.34, 42.62, 0.0, 41.74]},
          "latest": [{"key": "promoters", "label": "Promoters", "value": 56.11, "change1yPts": 0.0}]}
# PTC Industries as stored: the off-quarter Oct 2026 filing compared with Dec 2025 (four columns back)
PTC = {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026", "Oct 2026"], "asOf": "Oct 2026", "comparedWith": "Dec 2025",
       "series": {"promoters": [59.75, 59.72, 59.72, 59.72, 59.68, 56.46], "fii": [3.41, 3.86, 3.96, 3.95, 4.24, 8.39]},
       "latest": [{"key": "promoters", "label": "Promoters", "value": 56.46, "change1yPts": -3.26}]}


def test_the_build_and_the_read_share_one_function():
    payload = {"columns": VENKYS["periods"], "rows": [{"catagory": c, "data": dict(zip(VENKYS["periods"], v))}
                                                     for c, v in (("Indian", VENKYS["series"]["promoters"]), ("Institutions Foreign", VENKYS["series"]["fii"]),
                                                                  ("Institutions Domestic", VENKYS["series"]["dii"]), ("Non Institutions", VENKYS["series"]["public"]))]}
    built = ownership.shareholding(payload)
    read, changed = ownership.guard_stored(VENKYS)
    assert changed
    for k in ("periods", "asOf", "comparedWith", "series", "latest"):
        assert read[k] == built[k], k                                                          # byte for byte the same rules
    assert ownership.finish.__module__ == "finlit.normalize.ownership"


def test_venkys_stored_zero_filing_reads_as_missing():
    read, changed = ownership.guard_stored(VENKYS)
    assert changed and read["series"]["promoters"][4] is None and read["series"]["public"][4] is None
    assert read["meta"] == VENKYS["meta"]                                                      # everything else as stored
    assert VENKYS["series"]["promoters"][4] == 0.0                                            # the stored dict is never changed


def test_ptc_stored_off_quarter_filing_is_compared_by_date():
    read, changed = ownership.guard_stored(PTC)
    assert changed and read["comparedWith"] == "Sep 2025"
    assert {x["key"]: x["change1yPts"] for x in read["latest"]}["promoters"] == round(56.46 - 59.75, 2)


def test_a_clean_stored_section_is_left_exactly_as_it_is():
    built = ownership.shareholding({"columns": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
                                    "rows": [{"catagory": "Indian", "data": {"Sep 2025": 50, "Dec 2025": 51, "Mar 2026": 52, "Jun 2026": 53, "Sep 2026": 54}}]})
    read, changed = ownership.guard_stored(built)
    assert not changed and read is built
    assert ownership.guard_stored({"periods": []}) == ({"periods": []}, False)
    assert ownership.guard_stored(None) == (None, False)


def test_the_served_bytes_change_only_when_the_rules_change_something():
    raw = json.dumps(VENKYS).encode()
    body, etag = ownership.guard_body(raw, '"abc"')
    assert etag != '"abc"' and etag.startswith('"abc-o') and json.loads(body)["series"]["promoters"][4] is None
    clean = json.dumps(ownership.guard_stored(VENKYS)[0]).encode()
    assert ownership.guard_body(clean, '"def"') == (clean, '"def"')
    assert ownership.guard_body(b"not json", '"x"') == (b"not json", '"x"')                # a read never fails over this


def test_the_insights_and_the_industry_facts_read_through_the_guard():
    own = OI.parse_body(json.dumps(VENKYS))
    assert own["series"]["promoters"][4] is None
    pair, why = H.series_pair(H.guard_own(VENKYS), "promoters", (2026, 6), (2026, 9))
    assert pair is None and "Jun 2026" in why                                                  # no promoter figure in the June filing: not 0 -> 56.11


# 24 Dec 2026 (the coordinator, merging A12b's #2498): a company with no stored report is read from the capture's shareholding pattern
# (holdings_screen.captured_shareholding). That path normalises the answer with ownership.shareholding, which ends in the same finish(): the
# all-zero filing reads as missing there too, never as 0.
ZERO_JUNE = {"stock_symbol": "ZZVNK", "company_name": "Zz Venky Ltd", "status": "Success", "columns": ["Sep 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
             "rows": [{"catagory": "Indian", "name": "Indian", "data": {"Sep 2025": 56.11, "Mar 2026": 56.11, "Jun 2026": 0.0, "Sep 2026": 56.11}},
                      {"catagory": "InstitutionsForeign", "name": "Foreign institutions", "data": {"Sep 2025": 1.3, "Mar 2026": 1.14, "Jun 2026": 0.0, "Sep 2026": 2.02}},
                      {"catagory": "NonInstitutions", "name": "Non-institutions", "data": {"Sep 2025": 42.59, "Mar 2026": 42.75, "Jun 2026": 0.0, "Sep 2026": 41.87}}]}


@pytest.mark.integration
async def test_the_captured_shareholding_fallback_passes_through_the_same_rules(store):  # noqa: F811
    raw = json.dumps(ZERO_JUNE).encode()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE symbol = 'ZZVNK'")
        await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZVNK'")
        await conn.execute("INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, http_status, bytes, sha256, body_gz, rows) "
                           "VALUES ('zz|ZZVNK|pattern', 'shareholdings:pattern', '/shareholdings/pattern/ZZVNK', '{}'::jsonb, 'ZZVNK', 200, $1, $2, $3, 1)",
                           len(raw), hashlib.sha256(raw).hexdigest(), gzip.compress(raw))
        try:
            owns, _structs, _newest = await H.load_symbols(conn, ["ZZVNK"])
            own = owns["ZZVNK"]
            assert own["capturedAt"] and own["periods"][2] == "Jun 2026"
            assert own["series"]["promoters"][2] is None                                    # the all-zero June filing is missing, not 0
            assert own == {**ownership.shareholding(ZERO_JUNE), "capturedAt": own["capturedAt"]}   # the build's own function
            pair, why = H.series_pair(own, "promoters", (2026, 6), (2026, 9))
            assert pair is None and "Jun 2026" in why
            pair, why = H.series_pair(own, "promoters", (2025, 9), (2026, 9))               # the year-ago filing by date
            assert pair == (56.11, 56.11) and why is None
        finally:
            await conn.execute("DELETE FROM finedge_raw WHERE symbol = 'ZZVNK'")
