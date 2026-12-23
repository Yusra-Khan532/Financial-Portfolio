"""Task #884 (FinLit AI plan A8 gap): trade policy and tariffs, one row per official notice, linked to the industries its title names.

Fixtures (tests/fixtures/tradepolicy/) are saved copies of DGFT's live lists of 20 Dec 2026: the notifications (opt=notification) and the
public notices (opt=public-notice, read once with FinLit's agent to check the shared layout). No test touches the network: the job is given a
fake reader of the fixtures, and robots.txt is answered by a stand-in."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit.ask import coverage as C, tools as T, tradepolicy as AT
from finlit.jobs.registry import LIMIT_POLICY, build_jobs, limit_policy
from finlit.learn import tree
from finlit.tradepolicy import industries, job, store
from finlit.tradepolicy.families import FAMILIES
from finlit.tradepolicy.readers import cbic, dgft
from finlit.world.adapters.base import NoAnswer
from test_integration import store as pgstore  # noqa: F401

pg = pytest.mark.integration
FIX = Path(__file__).parent / "fixtures" / "tradepolicy"
NOTIFICATIONS = (FIX / "dgft_notifications_2026-12-20.html").read_text(encoding="utf-8")
PUBLIC = (FIX / "dgft_public_notices_2026-12-20.html").read_text(encoding="utf-8")
SUGAR = "A-B-fast-moving-consumer-goods--agricultural-food-other-products--sugar"
AGRI = "A-I-fast-moving-consumer-goods--agricultural-food-other-products"
GEMS = "A-B-consumer-durables--consumer-durables--gems-jewellery-and-watches"
STEEL = "A-B-metals-mining--ferrous-metals--iron-steel"
STEEL_GOODS = "A-B-capital-goods--industrial-products--iron-steel-products"
PHARMA = "A-B-healthcare--pharmaceuticals-biotechnology--pharmaceuticals"
AUTOS = "A-I-automobile-and-auto-components--automobiles"


# ------------------------------------------------------------------------------------------------ the reader, on the saved pages
def test_every_row_of_the_saved_notifications_list_is_parsed():
    rows = dgft.rows_in(NOTIFICATIONS)
    assert len(rows) == 228                                              # counted: 228 <tr> in the table's body (229 with the header)
    notices, refused = dgft.parse(NOTIFICATIONS, "dgft_notification")
    assert len(notices) == 228 and refused == []
    assert all(n.link.startswith("https://content.dgft.gov.in/") and " " not in n.link for n in notices)
    assert all(isinstance(n.issued, date) and n.title and n.number for n in notices)
    assert all(len(n.source_sha) == 64 for n in notices) and len({n.source_sha for n in notices}) == 228
    first = notices[0]
    assert (first.number, first.year, first.issued, first.hs_codes, first.hs_chapters, first.industries) == \
        ("54/2026-27", "2026", date(2026, 12, 12), ["170114"], [17], [SUGAR])
    assert first.title.startswith("Amendment in import policy condition for raw sugar under Exim Code 170114") and first.listed_at.hour == 20
    assert first.link == "https://content.dgft.gov.in/Website/dgftprod/f134410a-4c01-4324-aace-fc0503d1b733/Notification%20No-54%20(1).pdf"
    # one notice is listed twice (45/2025-26, uploaded again six days later with another year label): the store keeps it once
    keys = [(n.number_key, n.year_key) for n in notices]
    assert len(set(keys)) == 227 and keys.count(("45/2025-26", "2025-26")) == 2
    # odd numbers as DGFT publishes them: zero-width spaces, a spaced slash, a four-digit second year
    by = {n.number: n for n in notices}
    assert by["08/2025-2026"].number_key == "08/2025-26" and by["35 / 2025-26"].number_key == "35/2025-26"
    assert by["47"].year_key == "2026-27" and by["54/2026-27"].year_key == "2026-27"


def test_public_notices_share_the_layout_and_a_row_without_a_number_is_refused():
    rows = dgft.rows_in(PUBLIC)
    notices, refused = dgft.parse(PUBLIC, "dgft_public_notice")
    assert len(rows) == 178 and len(notices) == 177
    assert refused == ["row 123 (no number): no number"]                 # DGFT lists that corrigendum with an empty number cell: never guessed


def test_a_corrigendum_is_its_own_row_naming_the_notice_it_corrects():
    notices, _ = dgft.parse(NOTIFICATIONS, "dgft_notification")
    cor = [n for n in notices if n.kind == "corrigendum"]
    assert sorted(n.corrects for n in cor) == ["16/2024-25", "18/2025-26", "21/2025-26", "60/2025-26"]
    keys = {n.number_key for n in notices if n.kind == "notice"}
    assert all(n.corrects in keys for n in cor)                          # each corrected notice is in the same list
    rodtep = next(n for n in cor if n.corrects == "60/2025-26")
    assert rodtep.title == "Corrigendum on Rationalisation of RoDTEP rates - reg." and rodtep.number_key == "corrigendum/60/2025-26/2026-02-24"
    pn, _ = dgft.parse(PUBLIC, "dgft_public_notice")
    bare = [n for n in pn if n.number == "Corrigendum"]                  # numbered only "Corrigendum": the title names the notice
    assert sorted(n.corrects for n in bare) == ["01/2024", "28/2023"] and len({n.number_key for n in bare}) == 2
    assert dgft.corrects("Corrigendum to Public Notice no. 05/25 dated 06.05.2025", "") == "05/25"


@pytest.mark.parametrize("title, chapters, codes", [
    ("Amendment in import policy of ITC (HS) code 71131144 and 71131145 covered under Chapter 71 of ITC (HS), 2022", [71], ["71131144", "71131145"]),
    ("Amendment in Policy condition No.2 to Chapter 95 of ITC (HS), 2022 - Schedule - 1 (Import Policy).", [95], []),
    ("Amendment in export policy of Wheat flour and related items falling under HS Code 1101- regarding.", [11], ["1101"]),
    ("Amendment in Export Policy of Broken Rice under HS code 1006 40 00", [10], ["10064000"]),
    ("Amendment in Import Policy Condition of specific items covered under Chapter 70, 73, 84 and 85 of ITC (HS) 2022", [70, 73, 84, 85], []),
    ("Amendment in Import Policy under Chapter 74 (Policy Condition 3, sub-para (c)) and Chapter 76 (Policy Condition 1)", [74, 76], []),
    ("Amendment in Import Policy of Items covered under CTH 7113 under Chapter 71of ITC (HS) 2022", [71], ["7113"]),
    ("Wood Pellets (HS 44013100) and Wood Briquettes (HS 44013200) under Chapter 44", [44], ["44013100", "44013200"]),
    ("Glufosinate and its salts covered under Chapter 38 of Schedule –I (Import Policy) of IТС (HS) 2022 - reg", [38], []),   # Cyrillic letters as published
    ("Syncing of ITC (HS), 2022- Schedule-1 (Import Policy) with Finance Act 2024 (No.2 of 2024)", [], []),                   # a year is not a code
    ("Introduction of new Scheme as 'Diamond Imprest Authorisation' under Chapter 4 of Foreign Trade Policy 2023", [], []),     # not an HS chapter
    ("Notification of ITC (HS) of Export Items, 2023 [Chapter 01-39 of Schedule 2]", [], []),                                  # a range is not spread
    ("Amendment in Para 2.31 of the Foreign Trade Policy, 2023 - reg.", [], []),
])
def test_hs_codes_and_chapters_are_taken_only_where_the_title_states_them(title, chapters, codes):
    assert dgft.chapters_in(title) == (chapters, codes)


def test_the_chapter_mapping_is_checked_and_unmapped_chapters_stay_unmapped():
    ids = set(tree.by_id())
    assert set(industries.all_doc_ids()) <= ids                          # every mapped doc id is a real Learn industry or sub-industry
    m = industries.chapters()
    assert m[72]["industries"] == (STEEL,) and m[73]["industries"] == (STEEL_GOODS,) and m[30]["industries"] == (PHARMA,)
    assert m[87]["industries"] == (AUTOS,) and m[10]["industries"] == m[11]["industries"] == (AGRI,) and m[71]["industries"] == (GEMS,)
    for unsure in (9, 15, 27, 28, 29, 38, 53, 70, 84, 85):              # mixed chapters: never guessed
        assert unsure not in m and industries.for_chapters([unsure]) == []
    assert industries.for_chapters([29, 71, 71, 73]) == [GEMS, STEEL_GOODS]
    assert industries.match_patterns(AGRI) == (AGRI, "A-B-fast-moving-consumer-goods--agricultural-food-other-products--%")
    assert industries.match_patterns(SUGAR) == (SUGAR, SUGAR)
    notices, _ = dgft.parse(NOTIFICATIONS, "dgft_notification")
    mapped = [n for n in notices if n.industries]
    assert len([n for n in notices if n.hs_chapters]) == 115 and len([n for n in notices if n.hs_codes]) == 66 and len(mapped) == 51   # counted on the fixture
    assert all(set(n.industries) == set(industries.for_chapters(n.hs_chapters)) for n in notices)


def _page(*rows: str) -> str:
    body = "".join(f"<tr>{r}</tr>" for r in rows)
    return f'<html><table id="metaTable"><thead><tr><th>Sl.No.</th></tr></thead><tbody>{body}</tbody></table></html>'


def _row(serial, number, date_s, link, title="Amendment in Import Policy of items under Chapter 72 of ITC (HS) 2022"):
    a = f'<a title="Download" href="{link}">Download</a>' if link else ""
    return f"<td>{serial}</td><td>{number}</td><td>2026-27</td><td>{title}</td><td>{date_s}</td><td style=\"display:none\">{date_s} 10:00:00</td><td>{a}</td>"


def test_a_row_without_a_number_date_or_official_link_is_refused():
    good = "https://content.dgft.gov.in/Website/dgftprod/x/Noti 9.pdf"
    page = _page(_row(1, "9/2026-27", "01/12/2026", good), _row(2, "", "01/12/2026", good), _row(3, "10/2026-27", "", good),
                 _row(4, "11/2026-27", "31/02/2026", good), _row(5, "12/2026-27", "01/12/2026", None),
                 _row(6, "13/2026-27", "01/12/2026", "https://example.org/fake.pdf"), _row(7, "14/2026-27", "01/12/2026", "http://content.dgft.gov.in/a.pdf"))
    notices, refused = dgft.parse(page, "dgft_notification")
    assert [n.number for n in notices] == ["9/2026-27"] and notices[0].industries == [STEEL] and notices[0].link.endswith("Noti%209.pdf")
    assert refused == ["row 2 (no number): no number", "row 3 (10/2026-27): no date of issue", "row 4 (11/2026-27): date '31/02/2026' is not dd/mm/yyyy",
                       "row 5 (12/2026-27): no official link", "row 6 (13/2026-27): the link is not on DGFT's own site",
                       "row 7 (14/2026-27): the link is not on DGFT's own site"]
    assert dgft.parse("<html><p>Service unavailable</p></html>", "dgft_trade_notice") == (None, [])      # another layout: nothing guessed
    assert dgft.captcha("<html>Please complete the captcha</html>") and not dgft.captcha(NOTIFICATIONS)   # the list's own sign-in widgets are not a refusal


def test_the_store_refuses_a_notice_without_link_or_date():
    n, _ = dgft.parse(NOTIFICATIONS, "dgft_notification")
    ok = n[0]
    assert store.refusal(ok) is None
    from dataclasses import replace
    assert store.refusal(replace(ok, link=None)) == "no official link"
    assert store.refusal(replace(ok, link="https://example.org/x.pdf")) == "the link is not on the publisher's own site"
    assert store.refusal(replace(ok, issued=None)) == "no date of issue"
    assert store.refusal(replace(ok, number=" ")) == "no number"
    assert store.refusal(replace(ok, family="cbic_customs")) == "cbic_customs is not a family FinLit reads"


# ------------------------------------------------------------------------------------------------ the job, the registry, the docs
def test_the_job_is_registered_light_daily_at_night_with_a_fixed_time_note():
    j = {x.name: x for x in build_jobs({})}["trade-policy"]
    assert j.args == ("trade-policy",) and j.cls == "light" and j.weight_mb <= 200 and j.max_runtime_min == 5
    assert [w.window for w in j.windows] == ["NIGHT"] and j.windows[0].min_age_h == 20 and j.sla.hours == 50
    assert limit_policy(j) == LIMIT_POLICY["trade-policy"] and LIMIT_POLICY["trade-policy"].startswith("fixed: ")
    docs = Path(__file__).parents[2] / "docs"
    assert "trade-policy" in (docs / "JOBS.md").read_text() and "trade_notice" in (docs / "STORAGE.md").read_text()
    assert "tradepolicy/" in (docs / "MAINTAINER-MAP.md").read_text() and (docs / "finlit-ai" / "TRADE-POLICY.md").exists()
    assert job.GAP_S >= 3 and job.PER_HOST <= 10


class _Http:
    """DGFT's lists from the fixtures; the trade notices page refuses (403); CBIC's TLS handshake fails, as it does from FinLit's network."""

    def __init__(self, refuse=("trade-notice",), captcha=()):
        self.asked, self.refuse, self.captcha = [], refuse, captcha

    async def get(self, url, conditional=True, **kw):
        self.asked.append(url)
        if "cbic.gov.in" in url:
            raise NoAnswer("could not connect (ConnectError)")
        if any(k in url for k in self.refuse):
            raise NoAnswer("answered HTTP 403", status=403)
        if any(k in url for k in self.captcha):
            return type("A", (), {"text": "<html>Please complete the CAPTCHA to continue</html>"})()
        text = PUBLIC if "public-notice" in url else NOTIFICATIONS if "opt=notification" in url else "<html>nothing</html>"
        return type("A", (), {"text": text})()

    async def close(self):
        pass


async def _robots_ok(http, url):
    return None


async def test_cbic_is_a_static_not_covered_row_and_nothing_asks_cbic_gov_in():
    """The coordinator's decision (23 Dec 2026): CBIC is recorded as not covered (its TLS chain does not verify from FinLit's network and
    verification is never turned off) without any request, so nothing touches www.cbic.gov.in nightly."""
    r = job.read_cbic()
    assert r.state == "refused" and "TLS certificate verification" in r.why and "never turns verification off" in r.why
    assert r.links == [] and r.notices == []
    assert cbic.FAMILY in FAMILIES and FAMILIES[cbic.FAMILY]["page"] is None


async def test_robots_saying_no_or_a_captcha_is_a_refusal(monkeypatch):
    async def robots_no(http, url):
        return "robots.txt on www.dgft.gov.in asks automated readers to stay off this page, so FinLit does not read it"
    monkeypatch.setattr(job, "_allowed", robots_no)
    h = _Http()
    r = await job.read_dgft(h, "dgft_notification")
    assert r.state == "refused" and "robots.txt" in r.why and h.asked == []          # the page itself is never asked
    monkeypatch.setattr(job, "_allowed", _robots_ok)
    r = await job.read_dgft(_Http(captcha=("opt=notification",)), "dgft_notification")
    assert r.state == "refused" and "captcha" in r.why


@pg
async def test_the_job_keeps_new_notices_once_links_corrigenda_and_is_partial_when_a_family_is_refused(pgstore, monkeypatch):  # noqa: F811
    from finlit.tradepolicy import api

    monkeypatch.setattr(job, "_allowed", _robots_ok)
    async with pgstore.pool.acquire() as conn:
        await conn.execute("TRUNCATE trade_notice, trade_source")
    h = _Http()
    out = await job.run(pgstore, http=h)
    fam = out["families"]
    assert fam["dgft_notification"] == {"state": "ok", "why": None, "listed": 228, "added": 227, "held": 1, "refusedRows": 0}
    assert fam["dgft_public_notice"]["state"] == "ok" and fam["dgft_public_notice"]["added"] == 176 and fam["dgft_public_notice"]["refusedRows"] == 1
    assert fam["dgft_public_notice"]["held"] == 1          # 40/2024-25 is listed twice (uploaded again on 30 Sep 2025): kept once
    assert fam["dgft_trade_notice"]["state"] == "refused" and "403" in fam["dgft_trade_notice"]["why"]
    assert fam["cbic_customs"]["state"] == "refused" and not any("cbic" in u for u in h.asked)     # recorded, never asked (23 Dec 2026)
    assert out["status"] == "partial" and "dgft_trade_notice" in out["why"] and "cbic_customs" not in out["why"]    # CBIC is a known refusal
    assert out["added"] == 403 and sum(1 for u in h.asked if "dgft" in u) == 3

    again = await job.run(pgstore, families=["dgft_notification"], http=_Http())
    assert again["families"]["dgft_notification"]["added"] == 0 and again["families"]["dgft_notification"]["held"] == 228 and again["status"] == "ok"

    async with pgstore.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM trade_notice") == 403
        cor = await conn.fetchrow("SELECT c.corrects, n.number, n.issued FROM trade_notice c JOIN trade_notice n ON n.id = c.corrects_id "
                                  "WHERE c.family = 'dgft_notification' AND c.corrects = '60/2025-26'")
        assert (cor["number"], cor["issued"]) == ("60/2025-26", date(2026, 2, 23))
        assert await conn.fetchval("SELECT count(*) FROM trade_notice WHERE kind = 'corrigendum' AND corrects_id IS NULL") == 2   # 05/25, 28/2023: not listed
        with pytest.raises(Exception, match="never changed in place"):
            await conn.execute("UPDATE trade_notice SET title = 'changed' WHERE number = '54/2026-27'")
        bad = store.Notice("dgft_notification", "notice", "99/2026-27", "99/2026-27", "2026-27", "2026-27", "A title", None, None, source_sha="x")
        put = await store.put_notices(conn, [bad])
        assert put["added"] == 0 and put["refused"] == 1 and "no date of issue" in put["refusedWhy"][0]
        fams = await store.families(conn)
    assert fams["dgft_trade_notice"]["state"] == "refused" and fams["dgft_notification"]["rowsListed"] == 228

    app = FastAPI()
    app.include_router(api.router)
    app.state.store = pgstore
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.get("/api/trade-policy", params={"limit": 5})
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=600"
        b = r.json()
        assert b["total"] == 403 and len(b["items"]) == 5 and b["note"].endswith("not investment advice.")
        top = b["items"][0]
        assert top["issued"] == "2026-12-12" and top["link"].startswith("https://content.dgft.gov.in/") and top["number"] in ("54/2026-27", "44/2026-27")
        assert set(top) >= {"family", "kind", "number", "year", "title", "issued", "link", "hsCodes", "hsChapters", "industries", "corrects", "firstSeen"}
        assert [x["issued"] for x in b["items"]] == sorted((x["issued"] for x in b["items"]), reverse=True)
        assert {x["family"] for x in b["refused"]} == {"dgft_trade_notice", "cbic_customs"} and all(x["why"] for x in b["refused"])
        assert {x["family"] for x in b["notReadYet"]} == {"ustr", "eu_oj"}
        r = await c.get("/api/trade-policy", params={"family": "dgft_notification", "since": "2026-11-01", "limit": 200})
        assert {x["family"] for x in r.json()["items"]} == {"dgft_notification"} and all(x["issued"] >= "2026-11-01" for x in r.json()["items"])
        gems = (await c.get(f"/api/trade-policy/industry/{GEMS}", params={"limit": 200})).json()
        assert gems["docId"] == GEMS and gems["total"] == 14 and all(GEMS in x["industries"] for x in gems["items"])
        agri = (await c.get(f"/api/trade-policy/industry/{AGRI}", params={"limit": 200})).json()
        assert any(SUGAR in x["industries"] for x in agri["items"]) and any(AGRI in x["industries"] for x in agri["items"])   # an industry takes its sub-industries'
        sugar = (await c.get(f"/api/trade-policy/industry/{SUGAR}", params={"limit": 200})).json()
        assert sugar["items"] and all(x["industries"] == [SUGAR] for x in sugar["items"])                                     # rice is not sugar
        cor = next(x for x in (await c.get("/api/trade-policy", params={"family": "dgft_notification", "since": "2026-02-24", "limit": 200})).json()["items"]
                   if x["kind"] == "corrigendum")
        assert cor["corrects"]["number"] == "60/2025-26" and cor["corrects"]["link"].startswith("https://content.dgft.gov.in/")
        assert (await c.get("/api/trade-policy/industry/not-a-doc")).status_code == 422
        assert (await c.get("/api/trade-policy", params={"family": "nope"})).status_code == 422
        assert (await c.get("/api/trade-policy/industry/A-I-chemicals--chemicals-petrochemicals")).json()["items"] == []
    async with pgstore.pool.acquire() as conn:
        await conn.execute("TRUNCATE trade_notice, trade_source")


async def test_a_family_failing_never_stops_the_others(monkeypatch):
    """A family whose read raises is recorded as failed; the other families are still read and the run is partial, never an error."""
    monkeypatch.setattr(job, "_allowed", _robots_ok)
    calls = []

    async def boom(http, family):
        calls.append(family)
        raise RuntimeError("unexpected")

    class _Conn:
        def transaction(self):
            return self

        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

    class _Pool:
        def acquire(self):
            return _Conn()

    async def put(conn, notices):
        return {"added": 0, "held": 0, "refused": 0, "refusedWhy": []}

    async def rec(conn, *a, **k):
        return None
    monkeypatch.setattr(job, "read_dgft", boom)
    monkeypatch.setattr(store, "put_notices", put)
    monkeypatch.setattr(store, "record_family", rec)
    out = await job.run(type("S", (), {"pool": _Pool()})(), http=_Http())
    assert calls == ["dgft_notification", "dgft_public_notice", "dgft_trade_notice"]
    assert out["status"] == "partial" and all(out["families"][f]["state"] == "failed" for f in calls) and out["families"]["cbic_customs"]["state"] == "refused"


# ------------------------------------------------------------------------------------------------ FinLit AI's tool and the A8 coverage check
def test_the_tool_is_in_the_list_and_says_describe_only():
    assert "get_trade_policy" in T.BY_NAME and "get_trade_policy" in [d["name"] for d in T.definitions(world=False)]
    t = T.BY_NAME["get_trade_policy"]
    assert "Describe only: what was notified and when" in t.description and "never what it means for a stock" in t.description
    assert t.listing()["annotations"]["readOnlyHint"] is True and t.listing()["inputSchema"]["additionalProperties"] is False
    assert T.label("get_trade_policy", {}) == "Reading DGFT's trade-policy notices"


class _Gw:
    def __init__(self, body):
        self.body, self.asked = body, []

    async def json(self, path, params=None, **kw):
        self.asked.append((path, params))
        return self.body


async def test_the_tool_reads_the_route_and_returns_number_date_title_link():
    item = {"id": 1, "family": "dgft_notification", "kind": "notice", "number": "54/2026-27", "year": "2026", "issued": "2026-12-12",
            "title": "Amendment in import policy condition for raw sugar under Exim Code 170114 of Chapter 17", "link": "https://content.dgft.gov.in/x.pdf",
            "hsCodes": ["170114"], "hsChapters": [17], "industries": [SUGAR], "corrects": None, "firstSeen": "2026-12-20T00:00:00+00:00"}
    gw = _Gw({"items": [item], "total": 1, "filters": {}, "refused": [{"family": "cbic_customs", "name": "CBIC", "why": "TLS"}]})
    res = await T.run(gw, "get_trade_policy", {"industry": SUGAR, "since": "2026-01-01"})
    assert not res["error"] and gw.asked == [("/api/trade-policy", {"limit": "15", "industry": SUGAR, "since": "2026-01-01"})]
    body = json.loads(res["text"])
    text = json.dumps(body)
    assert "54/2026-27" in text and "2026-12-12" in text and "content.dgft.gov.in/x.pdf" in text and "firstSeen" not in text
    assert AT.RULE in text and "Not read: CBIC: TLS" in text
    assert (await T.run(_Gw({}), "get_trade_policy", {"industry": "not a doc"}))["error"]
    empty = await T.run(_Gw({"items": []}), "get_trade_policy", {})
    assert "do not describe any notice from memory" in empty["text"]


def test_the_a8_coverage_check_counts_trade_policy_as_stored_read_and_kept_fresh():
    trade = next(f for f in C.FAMILIES if f.key == "trade")
    assert trade.tables == ("trade_notice",) and trade.tools == ("get_trade_policy",) and trade.jobs == ("trade-policy",)
    from datetime import datetime, timezone
    now = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
    r = C.check_family(trade, C.tool_names(), {("T11", "us"): 1}, {}, {"trade-policy": now}, {"trade_notice": 404}, now)
    assert r["read"] == "yes" and r["fresh"] == "yes" and r["covered"] and r["rows"] == 404
    assert "trade-policy" in {j.name for j in build_jobs({})}
