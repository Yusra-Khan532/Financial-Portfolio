"""The job `ipo-docs` (worker refresh-ipo-docs; docs/JOBS.md; task #927, points 4 to 8): new links, and every link checked.

Each run, each step on its own:
  1. the links of our data source (the IPO record and the calendar) that are not held yet;
  2. once a day, SEBI's three public-issue lists (the newest 25 of each: SEBI's site refuses automated requests for older pages, and we take it at its
     word), kept in ipo_doc_filings and matched to the IPO records by exact name;
  3. the checks that are due, open and upcoming issues first: the document is opened at its source, its first page read, and the link kept only when that
     page names this company. The type and the date shown are the first page's own. Not certain: status review, for an administrator;
  4. a few issues with no readable document: the company's own website, then its lead managers', looked through once a month.

An open or upcoming issue's links are checked every day, the others every 45 days. Nothing of a document is written anywhere.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from ..world.adapters.robots import allows
from . import find, remote, rules

log = logging.getLogger("finlit.ipodocs")
LIVE_H, REST_D, FAR_D = 20, 45, 90          # hours to the next check of a live issue; days for the others; days after a link failed for good
RETRY_H = 6
FAILS_MAX = 4                               # this many runs without an answer: the link is called broken
HOSTS = 4                                   # sites asked at the same time, one request at a time to each
HOST_REFUSALS = 3                           # refusals in a row from one site: its other links wait, marked blocked, without asking
GAP_S = 1.0
HUNT_EVERY_D = 30

ISSUES_SQL = """SELECT ig_id, name, nse, bse, board, listed, open_date, close_date, listing_date, detail -> 'documents' AS documents,
    detail #>> '{company,website}' AS site, detail #> '{people,leadManagers}' AS managers, coalesce((detail #>> '{issue,withdrawn}')::boolean, false) AS withdrawn
    FROM ipo_gmp"""
# The day the cover reader learnt dates in figures and titles that stand late in the page's text: a document looked at before it that has no date, or
# whose type could not be read, is looked at once more (its own re-check is 45 days away, and one on the review list is never asked again).
READER_SINCE = datetime(2027, 1, 3, tzinfo=timezone.utc)
NO_TYPE = "its first pages do not say which document it is"
# A new link of an issue, or nothing when it is already held (a rejected one stays rejected).
ADD_SQL = """INSERT INTO ipo_docs (ipo_id, doc_type, found_url, source_url, source_name, found_by) VALUES ($1, $2, $3, $3, $4, $5)
    ON CONFLICT (ipo_id, found_url) DO NOTHING"""
DUE_SQL = """SELECT d.*, g.name, g.detail #>> '{company,website}' AS site, g.listed, g.open_date,
        (NOT g.listed AND (g.open_date IS NULL OR g.open_date > current_date - 30)) AS live
    FROM ipo_docs d JOIN ipo_gmp g ON g.ig_id = d.ipo_id
    WHERE (d.next_check <= now() AND d.status NOT IN ('not_public', 'rejected', 'review')
        OR d.last_checked < $2 AND (d.fails = 0 OR d.next_check <= now()) AND (d.status = 'ok' AND d.filing_date IS NULL OR d.status = 'review' AND d.reason = $3))
    ORDER BY live DESC, (d.status = 'new') DESC, g.open_date DESC NULLS LAST, d.id LIMIT $1"""
SAVE_SQL = """UPDATE ipo_docs SET doc_type = $2, source_url = $3, source_name = $4, filing_date = $5, status = $6, reason = $7, bytes = $8, ranges = $9,
    pages = $10, first_parts = $11, fails = $12, last_checked = now(), next_check = $13 WHERE id = $1"""

# Written before a document is opened and overwritten by its result: a file that ends the whole job (a crash inside the PDF reader) is then not the first
# one of the next run too. It waits like a site that did not answer, and is called broken after FAILS_MAX.
OPENING_SQL = "UPDATE ipo_docs SET fails = fails + 1, next_check = $2 WHERE id = $1"


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


async def add(conn, links: List[find.Link], sites: Dict[int, Optional[str]]) -> int:
    n = 0
    for x in links:
        name = rules.source_name(x.url, sites.get(x.ipo_id)) or rules.site_of(x.url)
        n += (await conn.execute(ADD_SQL, x.ipo_id, x.doc_type, x.url, name, x.found_by)).endswith(" 1")
    return n


async def our_links(conn, issues: List[Dict[str, Any]], today: date) -> List[find.Link]:
    """The IPO records' links, then the calendar's (a calendar row belongs to the record the IPO pages match it to: ipoapi.match)."""
    from ..ipoapi import CAL_RECORDS_SQL, _norm, match
    out = [x for i in issues for x in find.from_docs(i["ig_id"], _j(i["documents"]), "record")]
    recs = [dict(r) for r in await conn.fetch(CAL_RECORDS_SQL)]
    by_sym: Dict[str, Dict[str, Any]] = {}
    by_name: Dict[str, List[Dict[str, Any]]] = {}
    for r in recs:
        for s in (r.get("nse"), r.get("bse")):
            if s:
                by_sym.setdefault(s.upper(), r)
        by_name.setdefault(_norm(r["name"]), []).append(r)
    for c in await conn.fetch("SELECT name, symbol, open_date, details -> 'docs' AS docs FROM ipos WHERE details -> 'docs' IS NOT NULL"):
        hit = match({"name": c["name"], "symbol": c["symbol"], "openDate": c["open_date"].isoformat()}, recs, by_sym, by_name)
        if hit:
            out += find.from_docs(hit["ig_id"], _j(c["docs"]), "calendar")
    return out


class Run:
    """One run's manners: one request at a time to a site, GAP_S apart; a site that refuses three times in a row is left alone until the next run."""

    def __init__(self, http, deadline: float, gap_s: float = GAP_S):
        self.http, self.deadline, self.gap_s = http, deadline, gap_s
        self.proven: set = set()            # the sites that have given us a document before: silent today is not "refuses us"
        self.refusals: Dict[str, int] = {}
        self.robots: Dict[str, Optional[str]] = {}
        self.review: List[str] = []
        self.n: Dict[str, int] = {}

    def left(self) -> float:
        return self.deadline - time.monotonic()

    async def readable(self, url: str, site: Optional[str]) -> bool:
        """robots.txt of a web page's site, asked once a run. A PDF behind it is asked for when a person opens it."""
        host = rules.host_of(url)
        if host not in self.robots:
            try:
                self.robots[host] = await remote.page(self.http, f"https://{host}/robots.txt", site, 64_000)
            except remote.NotThere:
                self.robots[host] = ""
            except (remote.Refused, remote.NoAnswer):
                self.robots[host] = None
            await asyncio.sleep(self.gap_s)
        text = self.robots[host]
        return text is not None and allows(text, url, remote.UA)


def _after(hours: float) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=hours)


async def check(run: Run, d: Dict[str, Any]) -> Tuple[Any, ...]:
    """One link, looked at. The values SAVE_SQL writes."""
    kind, url, name, dated = d["doc_type"], d["found_url"], d["source_name"], d["filing_date"]
    was_ok = d["status"] == "ok"
    rest = LIVE_H if d["live"] else REST_D * 24 + d["id"] % 97          # spread, so the re-checks of one day's links do not all fall due together

    def keep(status: str, reason: Optional[str], hours: float, looked: Optional[remote.Looked] = None, fails: int = 0) -> Tuple[Any, ...]:
        b = (looked.bytes, looked.ranges, looked.pages, looked.first_parts) if looked else (d["bytes"], d["ranges"], d["pages"], d["first_parts"])
        return (d["id"], kind, pdf, name, dated, status, reason, *b, fails, _after(hours))

    pdf, listed_as = url, None            # listed_as: what SEBI's own page calls the document
    if not rules.allowed(url, d["site"]):
        return keep("review", f"{rules.host_of(url)} is not on the list of approved sites", 24 * FAR_D)
    host = rules.host_of(url)
    if run.refusals.get(host, 0) >= HOST_REFUSALS:
        if host in run.proven:
            return keep(d["status"], f"{host} is not answering just now", RETRY_H, fails=d["fails"])
        return keep("blocked", f"{host} does not answer our server", 24 * REST_D)
    try:
        pdf = rules.unwrap(url)
        if rules.site_of(pdf) == "sebi.gov.in" and not pdf.lower().split("?")[0].endswith(".pdf"):
            shown = await remote.page(run.http, pdf)
            inner, listed_as = find.sebi_pdf(shown, pdf), find.sebi_title(shown)
            if not inner:
                return keep("broken", "the SEBI page shows no PDF", 24 * FAR_D)
            pdf = rules.https(inner)
            await asyncio.sleep(run.gap_s)
        looked = await remote.look(run.http, pdf, d["site"])
    except remote.Refused as e:
        run.refusals[host] = run.refusals.get(host, 0) + 1
        return keep("blocked", str(e), 24 * REST_D)
    except remote.NotThere as e:
        return keep("broken", str(e), 24 * FAR_D)
    except remote.NoAnswer as e:
        run.refusals[host] = run.refusals.get(host, 0) + 1
        fails = d["fails"] + 1
        if fails >= FAILS_MAX:
            return keep("broken", f"{e} ({fails} checks)", 24 * REST_D, fails=fails)
        return keep("ok" if was_ok else "new", str(e), RETRY_H, fails=fails)
    run.refusals[host] = 0
    run.proven.add(host)
    cover, ours, seen = rules.judge(looked.text, d["name"], d["site"])
    if d["accepted"]:                                   # an administrator has read it and said what it is
        dated = cover.dated or dated
        return keep("ok", None, rest, looked)
    if cover.not_full:
        return keep("broken", f"this is the {cover.not_full}, not the full document", 24 * FAR_D, looked)
    if not "".join(looked.text).strip():
        return keep("review", "its first pages are pictures with no words to read", 24 * FAR_D, looked)
    if not cover.doc_type:
        # A title drawn as a picture. SEBI's own page names the document; else our source and the file's own name must say the same.
        by_name = rules.title_type(pdf.split("?")[0].rsplit("/", 1)[-1])
        cover = cover._replace(doc_type=listed_as or (by_name if by_name == d["doc_type"] else None))
    if not cover.doc_type:
        return keep("review", NO_TYPE, 24 * FAR_D, looked)
    kind, dated = cover.doc_type, cover.dated or dated
    if not ours:
        return keep("review", "its first pages do not name this company" + (f" (it reads {seen})" if seen else ""), 24 * FAR_D, looked)
    return keep("ok", None, rest, looked)


async def checks(pool, run: Run, limit: int) -> None:
    async with pool.acquire() as conn:
        due = [dict(r) for r in await conn.fetch(DUE_SQL, limit, READER_SINCE, NO_TYPE)]
        run.proven |= {rules.host_of(r["found_url"]) for r in await conn.fetch("SELECT DISTINCT ON (split_part(found_url, '/', 3)) found_url FROM ipo_docs WHERE status = 'ok'")}
    lanes: Dict[str, List[Dict[str, Any]]] = {}
    for d in due:
        lanes.setdefault(rules.site_of(d["found_url"]), []).append(d)
    gate = asyncio.Semaphore(HOSTS)

    async def lane(rows: List[Dict[str, Any]]) -> None:
        async with gate:
            for d in rows:
                if run.left() < 30:
                    return
                asks = rules.allowed(d["found_url"], d["site"]) and run.refusals.get(rules.host_of(d["found_url"]), 0) < HOST_REFUSALS      # else settled without a request
                ended = d["fails"] >= FAILS_MAX and d["status"] != "broken"      # only a run that ended while it was open leaves this
                if asks and not ended:
                    async with pool.acquire() as conn:
                        await conn.execute(OPENING_SQL, d["id"], _after(RETRY_H if d["fails"] + 1 < FAILS_MAX else 24 * REST_D))
                try:
                    v = await asyncio.wait_for(check(run, d), 90) if not ended else (
                        d["id"], d["doc_type"], d["source_url"] or d["found_url"], d["source_name"], d["filing_date"], "broken",
                        f"reading it ended the job {d['fails']} times", d["bytes"], d["ranges"], d["pages"], d["first_parts"], d["fails"], _after(24 * REST_D))
                except asyncio.TimeoutError:
                    f = d["fails"] + 1
                    v = (d["id"], d["doc_type"], d["source_url"] or d["found_url"], d["source_name"], d["filing_date"],
                         "broken" if f >= FAILS_MAX else "ok" if d["status"] == "ok" else "new", "the site was too slow to read the first page (90 s)",
                         d["bytes"], d["ranges"], d["pages"], d["first_parts"], f, _after(RETRY_H if f < FAILS_MAX else 24 * REST_D))
                async with pool.acquire() as conn:
                    await conn.execute(SAVE_SQL, *v)
                run.n[v[5]] = run.n.get(v[5], 0) + 1
                if v[5] == "review":
                    run.review.append(f"{d['name']}: {v[6]}")
                if asks:
                    await asyncio.sleep(run.gap_s)
    await asyncio.gather(*(lane(r) for r in lanes.values()))


async def sebi_lists(pool, run: Run, issues: List[Dict[str, Any]]) -> Dict[str, Any]:
    """SEBI's three lists, once a day, and every kept filing matched to the records again (a record may have come since)."""
    from ..flows import get_meta, set_meta
    async with pool.acquire() as conn:
        last = await get_meta(conn, "ipo-docs:sebi")
    out: Dict[str, Any] = {"filings": 0}
    if not last or datetime.fromisoformat(last) < datetime.now(timezone.utc) - timedelta(hours=LIVE_H):
        for u in find.SEBI_LISTS:
            try:
                if not await run.readable(u, None):
                    out["error"] = "robots.txt could not be read or asks us to stay off"
                    break
                rows = find.sebi_list(await remote.page(run.http, u))
            except (remote.Refused, remote.NotThere, remote.NoAnswer) as e:
                out["error"] = str(e)
                continue
            if not rows:
                out["error"] = "a list named no filing (the page's layout may have changed)"
            async with pool.acquire() as conn:
                await conn.executemany("INSERT INTO ipo_doc_filings (url, company, name_key, doc_type, filed_on) VALUES ($1,$2,$3,$4,$5) ON CONFLICT (url) DO NOTHING",
                                       [(f.url, f.company, rules.name_key(f.company), f.doc_type, f.filed_on) for f in rows])
            out["filings"] += len(rows)
            await asyncio.sleep(run.gap_s)
        if "error" not in out:
            async with pool.acquire() as conn:
                await set_meta(conn, "ipo-docs:sebi", datetime.now(timezone.utc).isoformat())
    async with pool.acquire() as conn:
        held = [dict(r) for r in await conn.fetch("SELECT url, name_key, doc_type, filed_on FROM ipo_doc_filings")]
        out["added"] = await add(conn, find.match_filings(held, issues), {})
    return out


HUNT_SQL = """SELECT g.ig_id FROM ipo_gmp g LEFT JOIN ipo_doc_hunts h ON h.ipo_id = g.ig_id
    WHERE NOT EXISTS (SELECT 1 FROM ipo_docs d WHERE d.ipo_id = g.ig_id AND d.status IN ('ok', 'new', 'not_public', 'review'))
      AND (h.asked_at IS NULL OR h.asked_at < now() - make_interval(days => $2)) AND NOT coalesce((g.detail #>> '{issue,withdrawn}')::boolean, false)
    ORDER BY g.listed, g.open_date DESC NULLS LAST LIMIT $1"""


async def look_through(run: Run, start: str, site: Optional[str], company: Optional[str]) -> List[tuple]:
    """(type, address) of the offer documents on a website's first page, or on the pages it links under Investors, IPO or Offer documents."""
    todo, found = [start], []
    for depth in range(2):
        nxt: List[str] = []
        for u in todo:
            if run.left() < 45 or not rules.allowed(u, site) or not await run.readable(u, site):
                continue
            page = await remote.page(run.http, u, site)
            found += find.documents_on(page, u, company)
            if depth == 0:
                nxt = find.next_pages(page, u)
            await asyncio.sleep(run.gap_s)
        if found:
            return found
        todo = nxt
    return found


async def hunt(pool, run: Run, issues: List[Dict[str, Any]], limit: int) -> int:
    """Point 5's last places for the issues with no readable document: the company's website, then its lead managers'. Each issue once a month."""
    by = {i["ig_id"]: i for i in issues}
    async with pool.acquire() as conn:
        ids = [r["ig_id"] for r in await conn.fetch(HUNT_SQL, limit, HUNT_EVERY_D)]
    n = 0
    for ig in ids:
        if run.left() < 60:
            break
        i, links, notes = by.get(ig), [], []
        if not i:
            continue
        places = [("company", "https://" + rules.host_of(rules.https(i["site"] if "//" in (i["site"] or "") else "https://" + (i["site"] or ""))) + "/", i["site"], None)] if i["site"] else []
        key = rules.name_key(i["name"])
        for m in _j(i["managers"]) or []:
            mk = rules.name_key(m)
            home = next((s for s, nm in rules.LEAD_MANAGERS.items() if mk.startswith(rules.name_key(nm))), None)
            if home:
                places.append(("manager", f"https://www.{home}/", None, key))
        for how, start, site, company in places:
            try:
                got = await look_through(run, start, site, company)
            except (remote.Refused, remote.NotThere, remote.NoAnswer) as e:
                notes.append(str(e))
                continue
            links += [find.Link(ig, kind, u, "company" if how == "company" else "manager") for kind, u in got[:4]]
            if links:
                break
        async with pool.acquire() as conn:
            added = await add(conn, links, {ig: i["site"]})
            await conn.execute("""INSERT INTO ipo_doc_hunts (ipo_id, asked_at, found, note) VALUES ($1, now(), $2, $3)
                ON CONFLICT (ipo_id) DO UPDATE SET asked_at = now(), found = EXCLUDED.found, note = EXCLUDED.note""", ig, added, "; ".join(notes)[:300] or None)
        n += added
    return n


async def mark_not_public(store, ipo_id: int) -> bool:
    """By hand: a confidential filing. No source we read says which filings are confidential, so it is never guessed. A document found later wins."""
    async with store.pool.acquire() as conn:
        if not await conn.fetchval("SELECT 1 FROM ipo_gmp WHERE ig_id = $1", ipo_id):
            return False
        await conn.execute("""INSERT INTO ipo_docs (ipo_id, doc_type, found_url, source_name, found_by, status, last_checked) VALUES ($1, 'DRHP', '', '', 'hand', 'not_public', now())
            ON CONFLICT (ipo_id, found_url) DO UPDATE SET status = 'not_public', last_checked = now()""", ipo_id)
    return True


async def run(store, limit: int = 200, max_minutes: float = 10.0, hunts: int = 6, http=None, gap_s: float = GAP_S) -> Dict[str, Any]:
    """One run. `http` is replaced in tests."""
    own = http is None
    http = http or remote.client()
    r = Run(http, time.monotonic() + max_minutes * 60, gap_s)
    out: Dict[str, Any] = {"status": "ok"}
    try:
        async with store.pool.acquire() as conn:
            issues = [dict(x) for x in await conn.fetch(ISSUES_SQL)]
            sites = {i["ig_id"]: i["site"] for i in issues}
            out["added"] = await add(conn, await our_links(conn, issues, date.today()), sites)
        out["sebi"] = await sebi_lists(store.pool, r, issues)
        await checks(store.pool, r, limit)
        if r.left() > 60:
            out["hunted"] = await hunt(store.pool, r, issues, hunts)
        async with store.pool.acquire() as conn:
            out["left"] = await conn.fetchval("SELECT count(*) FROM ipo_docs WHERE status = 'new'")
    finally:
        if own:
            await http.aclose()
    out["checked"], out["review"] = r.n, r.review[:20]
    if out["sebi"].get("error"):
        out["status"] = "partial"
        out["reason"] = "SEBI's lists: " + out["sebi"]["error"]
    return out
