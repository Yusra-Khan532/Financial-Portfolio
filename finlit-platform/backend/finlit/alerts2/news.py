"""Company news (the pack's alert-rules.md, section 4): filings -> one of the 10 kinds -> the review list -> the members who follow the company.

    run       every few minutes (job alerts2-news): sorts the new filings, reads the files whose line says too little, adds promoter sales and pledges, sends
              what is approved
    send      one alert for each member who holds or follows the company and has company news on
    listing, decide, counts       the review page (/admin/alerts-news): nothing is sent without approval while the setting news_review is on

The filings are those FinLit already keeps (feed_items): NSE's arrive every day, those of companies listed only on BSE in patches (bsefilings.py). A size that the
filing does not give in words that can be read is never guessed: the news goes to the review list with the reason.
"""
from __future__ import annotations

import json
import logging
import time as clock
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..feed import FILING_SOURCE
from ..filingday import filed_at, source_name
from . import auto, fire, instruments, newskinds, newssort as ns
from . import options
from .flag import anyone
from .text import IST, clock as hhmm, day

log = logging.getLogger("finlit.alerts2.news")
LOOK_DAYS = 3                  # filings older than this are never sorted: the first run does not go through the past
SEND_DAYS = 4                  # news approved later than this after it was filed is not sent any more: a long weekend fits in
SAME_NEWS = timedelta(hours=24)
KEEP_DAYS = 120
READ_TRIES, READ_AGAIN = 3, timedelta(minutes=40)
PDF_CAP, PDF_PAGES, TEXT_MAX = 4 * 1024 * 1024, 4, 9000
TO_READ = "to_read"
# what the size of a kind is measured against, and the setting with its limit
SIZED = {"order": ("sales", "large_order_pct"), "deal": ("market_value", "large_deal_pct"), "action": ("profit", "large_tax_pct")}

# every kind is named so that the index (kind, item_date) is used: 5 ms instead of reading the whole table
FIND_SQL = """
SELECT f.id, f.symbol, f.company, f.title, f.category, f.link, f.item_date, f.lead, f.created_at, s.sorted, s.tries FROM feed_items f LEFT JOIN company_news_filings s ON s.feed_id = f.id
WHERE f.kind IN ('news', 'result', 'document') AND f.source = $1 AND f.auto AND f.symbol IS NOT NULL AND f.created_at > $2 AND f.item_date >= $3 AND (s.feed_id IS NULL OR (s.sorted = 'to_read' AND (s.next_try IS NULL OR s.next_try <= $4)))
ORDER BY f.id LIMIT 4000"""


class Found:
    """One filing with what the sorter made of it."""

    def __init__(self, r: Any, s: ns.Sorted, text: str):
        self.r, self.s, self.text = r, s, text
        self.guess = s.kind if s.kind != ns.NOT_SURE else (s.what if s.what in newskinds.IDS else "")
        self.size: Optional[float] = None
        self.pct: Optional[float] = None
        self.basis: Optional[str] = None
        self.why = s.why

    @property
    def sure(self) -> bool:
        return self.s.kind in newskinds.IDS


def words_of(r: Any, text: Optional[str] = None) -> str:
    return f"{r['title'] or ''}. {text or r['lead'] or ''}"


def measure(f: Found, known: Dict[str, Dict[str, float]], opts: Dict[str, Any]) -> Optional[ns.Sorted]:
    """Gives the filing its size and share. Returns LEFT_OUT when it is too small; a size that is needed and not there makes it NOT_SURE."""
    kind, what = f.s.kind, f.s.what
    f.size = ns.amount(words_of(f.r, f.text), kind)
    if kind not in SIZED or kind == "action" and what != "tax":
        return None
    f.basis, limit = SIZED[kind]
    base = (known.get(f.r["symbol"]) or {}).get(f.basis)
    if f.size is None:
        return ns.Sorted(ns.NOT_SURE, kind, "The size is not given, or cannot be read")
    if not base or base <= 0:
        return ns.Sorted(ns.NOT_SURE, kind, "The company made no profit last year, so the size cannot be compared" if f.basis == "profit" and base is not None else f"FinLit has no figure for {ns.BASIS[f.basis]}")
    f.pct = round(100 * f.size / base, 2)
    return ns.Sorted(ns.LEFT_OUT, kind, f"below {opts[limit]}% of {ns.BASIS[f.basis]}") if f.pct < opts[limit] else None


async def bases(conn: Any, syms: Sequence[str]) -> Dict[str, Dict[str, float]]:
    """{share: last year's sales and profit and the market value, in rupees crore}."""
    out: Dict[str, Dict[str, float]] = {}
    for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, market_cap, metrics->>'revenue' AS sales, metrics->>'net_profit' AS profit FROM scores WHERE symbol = ANY($1::text[]) "
                              "ORDER BY symbol, (statement = 'consolidated') DESC", list(syms)):
        out[r["symbol"]] = {k: float(v) for k, v in (("sales", r["sales"]), ("profit", r["profit"]), ("market_value", r["market_cap"])) if v is not None}
    return out


def when_filed(link: Optional[str], filed: Optional[date], first_seen: datetime) -> Tuple[datetime, bool]:
    t = filed_at(link or "", filed)
    return (t, True) if t else (first_seen, False)


async def keep(conn: Any, f: Found, isin: Optional[str]) -> Optional[int]:
    """Writes the news, or adds the filing to the same news that is there: same company and kind, filed within 24 hours. Returns the id of a new row."""
    at, exact = when_filed(f.r["link"], f.r["item_date"], f.r["created_at"])
    source = {"id": f.r["id"], "title": ns.plain(f.r["title"])[:300], "link": f.r["link"], "source": source_name(f.r["link"] or "")}
    headline = ns.said(f.guess, f.s.what, f.size, f.pct, f.basis, words_of(f.r, f.text)) if f.sure else ""
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", f"company_news:{f.r['symbol']}")
        old = await conn.fetchrow("SELECT * FROM company_news WHERE (symbol = $1 OR isin = $2) AND guess = $3 AND $3 <> '' AND filed_at BETWEEN $4 AND $5 ORDER BY id LIMIT 1", f.r["symbol"], isin, f.guess, at - SAME_NEWS,
                                  at + SAME_NEWS)
        if old:
            have = json.loads(old["sources"]) if isinstance(old["sources"], str) else old["sources"]
            if all(x["id"] != source["id"] for x in have):
                await conn.execute("UPDATE company_news SET sources = $2::jsonb WHERE id = $1", old["id"], json.dumps(have + [source]))
            if old["review"] == "waiting" and old["kind"] == ns.NOT_SURE and f.sure:            # the second filing says what the first did not
                await conn.execute("UPDATE company_news SET kind = $2, headline = $3, size_value = $4, size_percent = $5, size_basis = $6, why = NULL WHERE id = $1", old["id"], f.s.kind, headline, f.size, f.pct,
                                   f.basis if f.pct is not None else None)
            return None
        return await conn.fetchval("INSERT INTO company_news (symbol, isin, kind, guess, headline, size_value, size_percent, size_basis, filed_at, filed_exact, sources, why) "
                                   "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12) RETURNING id", f.r["symbol"], isin, f.s.kind, f.guess, headline, f.size, f.pct, f.basis if f.pct is not None else None, at, exact,
                                   json.dumps([source]), f.why or None)


async def mark(conn: Any, feed_id: int, sorted_: str, why: str = "", tries: int = 0, next_try: Optional[datetime] = None) -> None:
    await conn.execute("INSERT INTO company_news_filings (feed_id, sorted, why, tries, next_try) VALUES ($1, $2, $3, $4, $5) ON CONFLICT (feed_id) DO UPDATE SET sorted = EXCLUDED.sorted, why = EXCLUDED.why, "
                       "tries = EXCLUDED.tries, next_try = EXCLUDED.next_try, sorted_at = now()", feed_id, sorted_, why or None, tries, next_try)


# ------------------------------------------------------------------------------------------------------------------ sorting and reading

async def read_file(fetcher: Any, link: str) -> Optional[str]:
    """The filing's own words: the letter without its furniture, then the next pages (an order's value often stands in the annexure). None: no text in it."""
    from ..earnings import transcripts as T
    from ..filing_text import lead_of
    pages = T.extract_pages(await fetcher.pdf(link, cap=PDF_CAP), max_pages=PDF_PAGES)
    whole = " ".join(pages)
    return f"{lead_of(pages)} {whole}"[:TEXT_MAX] if len(whole.split()) >= 8 else None


async def sort_new(store: Any, now: datetime, opts: Dict[str, Any], fetcher: Any = None, max_files: int = 20, max_minutes: float = 4.0) -> Dict[str, int]:
    from ..earnings import transcripts as T
    did: Counter = Counter()
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(FIND_SQL, FILING_SOURCE, now - timedelta(days=LOOK_DAYS), now.astimezone(IST).date() - timedelta(days=LOOK_DAYS), now)
        known = await bases(conn, sorted({r["symbol"] for r in rows}))
        isins = {k[1]: v.get("isin") for k, v in (await instruments.find(conn, [("stock", s) for s in sorted({r["symbol"] for r in rows})])).items()}
    did["filings"] = len(rows)
    t0, files, own, gone = clock.monotonic(), 0, fetcher is None, set()
    f_ = fetcher
    left_out: List[Tuple[int, str, Optional[str], int]] = []

    async def settle(f: Found) -> None:
        """A kind with its size, or the review list, or left out."""
        if f.sure:
            small = measure(f, known, opts)
            if small and small.kind == ns.LEFT_OUT:
                f.s = small
            elif small:
                f.s, f.why = small, small.why
        kind = f.s.kind
        did[kind] += 1
        async with store.pool.acquire() as conn:
            if kind != ns.LEFT_OUT:
                await keep(conn, f, isins.get(f.r["symbol"]))
            await mark(conn, f.r["id"], kind, f.s.why)

    try:
        for r in rows:
            s = ns.sort(r["category"], r["title"], r["lead"])
            f = Found(r, s, r["lead"] or "")
            if s.kind == ns.LEFT_OUT:
                did[ns.LEFT_OUT] += 1
                left_out.append((r["id"], ns.LEFT_OUT, s.why, 0))
                continue
            sized = s.kind in SIZED and not (s.kind == "action" and s.what != "tax")
            if not (ns.amount(words_of(r), s.kind) is None if sized else s.read):              # the line says enough, with the size when one is needed
                await settle(f)
                continue
            # the file itself has to be read
            tries, why, text, again = r["tries"] or 0, "", None, False
            if not (r["link"] or "").lower().split("?")[0].endswith(".pdf"):
                why = "The file is not a PDF"
            elif files >= max_files or (clock.monotonic() - t0) / 60 >= max_minutes or source_name(r["link"]) in gone:
                did["left_to_read"] += 1
                if r["sorted"] is None:
                    left_out.append((r["id"], TO_READ, None, 0))
                continue
            else:
                if f_ is None:
                    f_ = T.Fetcher(budget=max_files + 20)
                files += 1
                try:
                    text = await read_file(f_, r["link"])
                    why = "" if text else "The file is a picture: its words cannot be read"
                except T.BudgetSpent:
                    did["left_to_read"] += 1
                    continue
                except T.Blocked:
                    gone.add(source_name(r["link"]))            # the exchange refuses for now: nothing more is asked of it in this run
                    again, why = True, "The exchange did not give the file"
                except Exception as e:
                    again, why = True, "The file could not be opened"
                    log.info("news: %s: %s", r["link"], type(e).__name__)
            if again and tries + 1 < READ_TRIES:
                async with store.pool.acquire() as conn:
                    await mark(conn, r["id"], TO_READ, why, tries + 1, now + READ_AGAIN)
                did["left_to_read"] += 1
                continue
            did["files_read"] += bool(text)
            if text:
                f = Found(r, ns.sort(r["category"], r["title"], text), text)
            elif s.kind != ns.NOT_SURE and s.kind in newskinds.IDS:
                f.s, f.why = ns.Sorted(ns.NOT_SURE, s.kind, why), why
            else:
                f.why = why or f.why
            await settle(f)
        if left_out:
            async with store.pool.acquire() as conn:
                await conn.executemany("INSERT INTO company_news_filings (feed_id, sorted, why, tries) VALUES ($1, $2, $3, $4) ON CONFLICT (feed_id) DO UPDATE SET sorted = EXCLUDED.sorted, why = EXCLUDED.why, sorted_at = now()",
                                       left_out)
    finally:
        if own and f_ is not None:
            await f_.aclose()
    return dict(did)


async def promoters(conn: Any, now: datetime, opts: Dict[str, Any]) -> int:
    """Sales and pledges by promoters, from the insider trades FinLit reads (insider/): one piece of news for a company and filing day, when together they are
    large enough. The same trade is often filed in two forms, so the larger form counts, not the sum of both."""
    rows = await conn.fetch(
        "SELECT t.symbol, t.how, t.form, coalesce(t.filed, t.intimated, t.read_at::date) AS day, t.feed_id, f.link, f.title, f.created_at, "
        "coalesce(abs(t.change_pct), abs(t.before_pct - t.after_pct)) AS pct FROM insider_trade t LEFT JOIN feed_items f ON f.id = t.feed_id "
        "WHERE t.promoter AND t.read_at > $1 AND coalesce(t.filed, t.intimated, t.read_at::date) >= $2 AND (t.how = 'pledge' OR (t.direction = 'disposed' AND t.how IN ('sale', 'invocation')))",
        now - timedelta(days=LOOK_DAYS), now.astimezone(IST).date() - timedelta(days=LOOK_DAYS))
    groups: Dict[Tuple[str, date, str], Dict[str, Any]] = {}
    for r in rows:
        g = groups.setdefault((r["symbol"], r["day"], "pledge" if r["how"] == "pledge" else "sale"), {"forms": Counter(), "rows": []})
        g["forms"][r["form"]] += float(r["pct"] or 0)
        g["rows"].append(r)
    made = 0
    for (sym, d, what), g in groups.items():
        pct = round(max(g["forms"].values()), 2)
        if pct < opts["promoter_news_pct"]:
            continue
        key = f"{sym}:{d.isoformat()}:{what}"
        if await conn.fetchval("SELECT 1 FROM company_news WHERE symbol = $1 AND guess = 'promoter' AND why = $2", sym, key):
            continue
        linked = [r for r in g["rows"] if r["link"]]
        at, exact = when_filed(linked[0]["link"], d, linked[0]["created_at"]) if linked else (datetime(d.year, d.month, d.day, 18, tzinfo=IST), False)
        seen: Dict[str, Dict[str, Any]] = {r["link"]: {"id": r["feed_id"], "title": ns.plain(r["title"])[:300], "link": r["link"], "source": source_name(r["link"])} for r in linked}
        isin = ((await instruments.find(conn, [("stock", sym)])).get(("stock", sym)) or {}).get("isin")
        await conn.execute("INSERT INTO company_news (symbol, isin, kind, guess, headline, size_percent, size_basis, filed_at, filed_exact, sources, why) VALUES ($1, $2, 'promoter', 'promoter', $3, $4, 'company', $5, $6, $7::jsonb, $8)",
                           sym, isin, ns.said("promoter", what, pct=pct), pct, at, exact, json.dumps(list(seen.values())[:10]), key)
        made += 1
    return made


# ------------------------------------------------------------------------------------------------------------------ sending

def filed_words(at: datetime, exact: bool, now: datetime) -> str:
    """"11:02 am", with the day when it was not today."""
    t = at.astimezone(IST)
    if not exact:
        return f"some time on {day(t.date())}"
    return hhmm(t) + ("" if t.date() == now.astimezone(IST).date() else f" on {day(t.date())}")


def evening(now: datetime, opts: Dict[str, Any]) -> datetime:
    """The next "Once a day" message."""
    t, (h, m) = now.astimezone(IST), opts["news_day_at"].split(":")
    at = t.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    return at if t < at else at + timedelta(days=1)


async def send(conn: Any, now: datetime, opts: Dict[str, Any], ms: Optional[List[auto.Member]] = None) -> int:
    """Gives every approved piece of news to the members who follow the company, once."""
    rows = await conn.fetch("SELECT * FROM company_news WHERE review = 'approved' AND sent_at IS NULL AND filed_at > $1 ORDER BY filed_at, id", now - timedelta(days=SEND_DAYS))
    if not rows:
        return 0
    ms = await auto.members(conn, now) if ms is None else ms
    who = auto.followers(ms, "company_news")
    called = await auto.names(conn, [("stock", r["symbol"]) for r in rows])
    slot, n = evening(now, opts), 0
    for r in rows:
        name = called.get(("stock", r["symbol"])) or r["symbol"]
        filed = filed_words(r["filed_at"], r["filed_exact"], now)
        events = []
        for m, c in who.get(r["symbol"], []):
            e = auto._event(m, c, "company_news", f"{name} {r['headline']}", f"News on {name}: {r['headline']}. It was filed with the exchange at {filed}.", f"news:{r['id']}",
                            ("finlit_company_news", [name, r["headline"], filed]), isin=r["isin"], facts={"news": r["id"], "news_kind": r["kind"]}, **auto._stock(r["symbol"]))
            events.append(e._replace(group=f"news:{slot.date()}", send_at=slot) if c["frequency"] == "day" else e)
        n += len(await fire.save(conn, events, now, opts))
        await conn.execute("UPDATE company_news SET sent_at = $2 WHERE id = $1", r["id"], now)
    return n


async def run(store: Any, now: datetime, fetcher: Any = None, max_files: int = 20, max_minutes: float = 4.0) -> Dict[str, Any]:
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return {"status": "off"}
        opts = await options.read(conn)
    did = await sort_new(store, now, opts, fetcher, max_files, max_minutes)
    async with store.pool.acquire() as conn:
        did["promoter"] = await promoters(conn, now, opts)
        if not opts["news_review"]:                       # only what the rules are sure of; the rest always waits for a person
            await conn.execute("UPDATE company_news SET review = 'approved', reviewed_by = 'no review', reviewed_at = $1 WHERE review = 'waiting' AND kind <> 'not_sure' AND filed_at > $2", now, now - timedelta(days=SEND_DAYS))
        did["alerts"] = await send(conn, now, opts)
        await conn.execute("DELETE FROM company_news_filings WHERE sorted_at < $1", now - timedelta(days=KEEP_DAYS))
    return {"status": "ok", **did}


async def due(store: Any) -> bool:
    """Whether a run has anything to do: a new filing, a file to read, or approved news that is not sent."""
    async with store.pool.acquire() as conn:
        if not await anyone(conn):
            return False
        now = datetime.now(IST)
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 FROM ({FIND_SQL.replace('ORDER BY f.id LIMIT 4000', 'LIMIT 1')}) x) OR EXISTS (SELECT 1 FROM company_news WHERE review = 'approved' AND sent_at IS NULL "   # nosec B608
                                        "AND filed_at > $5)", FILING_SOURCE, now - timedelta(days=LOOK_DAYS), now.date() - timedelta(days=LOOK_DAYS), now, now - timedelta(days=SEND_DAYS)))


# ------------------------------------------------------------------------------------------------------------------ the review page

SHOW_SQL = {"waiting": "n.review = 'waiting' AND n.filed_at > $1", "late": "n.review = 'waiting' AND n.filed_at <= $1", "approved": "n.review = 'approved'", "rejected": "n.review = 'rejected'"}


async def listing(conn: Any, show: str, now: datetime, before: Optional[int] = None, limit: int = 40) -> Dict[str, Any]:
    late = now - timedelta(days=SEND_DAYS)
    args: List[Any] = [late, before, limit + 1] if "$1" in SHOW_SQL[show] else [before, limit + 1]
    k = len(args) - 1
    rows = await conn.fetch(f"SELECT n.* FROM company_news n WHERE {SHOW_SQL[show]} AND (${k}::bigint IS NULL OR n.id < ${k}) ORDER BY n.id DESC LIMIT ${k + 1}", *args)   # nosec B608 - constants
    called = await auto.names(conn, [("stock", r["symbol"]) for r in rows])
    return {"news": [as_json(r, called.get(("stock", r["symbol"])) or r["symbol"], now) for r in rows[:limit]], "next": rows[limit - 1]["id"] if len(rows) > limit else None}


def as_json(r: Any, name: str, now: datetime) -> Dict[str, Any]:
    src = json.loads(r["sources"]) if isinstance(r["sources"], str) else r["sources"]
    return {"id": r["id"], "symbol": r["symbol"], "name": name, "kind": r["kind"] if r["kind"] != ns.NOT_SURE else None, "guess": r["guess"] or None, "headline": r["headline"], "size": float(r["size_value"]) if r["size_value"] is not None else None,
            "percent": float(r["size_percent"]) if r["size_percent"] is not None else None, "basis": ns.BASIS.get(r["size_basis"] or ""), "filed": filed_words(r["filed_at"], r["filed_exact"], now), "filed_at": r["filed_at"],
            "sources": src, "why": r["why"] if r["kind"] == ns.NOT_SURE else None, "review": r["review"], "changed": r["changed"], "reviewed_by": r["reviewed_by"], "reviewed_at": r["reviewed_at"], "sent_at": r["sent_at"],
            "can_send": r["filed_at"] > now - timedelta(days=SEND_DAYS)}


async def counts(conn: Any, now: datetime, days: int = 28) -> Dict[str, Any]:
    """How the sorting does: how many filings, each kind, left out, not sure; and how many of the reviewed ones were wrong (rejected or changed)."""
    since = now - timedelta(days=days)
    by = {r[0]: r[1] for r in await conn.fetch("SELECT sorted, count(*) FROM company_news_filings WHERE sorted_at > $1 GROUP BY 1", since)}
    r = await conn.fetchrow("SELECT count(*) FILTER (WHERE review = 'waiting' AND filed_at > $2) AS waiting, count(*) FILTER (WHERE review = 'waiting' AND filed_at <= $2) AS late, "
                            "count(*) FILTER (WHERE review = 'approved') AS approved, count(*) FILTER (WHERE review = 'rejected') AS rejected, "
                            "count(*) FILTER (WHERE review <> 'waiting' AND kind <> 'not_sure' AND why IS DISTINCT FROM 'team') AS sure, "
                            "count(*) FILTER (WHERE kind <> 'not_sure' AND why IS DISTINCT FROM 'team' AND (review = 'rejected' OR (review = 'approved' AND changed))) AS wrong FROM company_news WHERE created_at > $1", since, now - timedelta(days=SEND_DAYS))
    return {"days": days, "filings": sum(by.values()), "kinds": {k: by.get(k, 0) for k in newskinds.IDS}, "left_out": by.get(ns.LEFT_OUT, 0), "not_sure": by.get(ns.NOT_SURE, 0), "to_read": by.get(TO_READ, 0), **dict(r)}


class Refused(ValueError):
    """Why a decision was not taken, in a sentence for the page."""


def checked_headline(text: str) -> str:
    """The sentence a team member wrote: a plain fact, no call to act, no "Ltd"."""
    from ..learn.checks import check_words
    t = ns.plain(text).strip(" .")
    if not 8 <= len(t) <= 160:
        raise Refused("Write the headline in 8 to 160 characters.")
    if check_words("headline", t):
        raise Refused("The headline sounds like advice. State the fact and its size only.")
    if ns._rx(r"\b(?:ltd|limited)\b").search(t):
        raise Refused("Leave out \"Ltd\" and \"Limited\".")
    if ns._rx(r"\b(?:good|bad|great|strong|weak|positive|negative for|bullish|bearish|likely|may (?:rise|fall)|will (?:rise|fall)|best|huge|massive)\b").search(t):
        raise Refused("The headline gives a view. State the fact and its size only.")
    return t


async def decide(conn: Any, nid: int, approve: bool, kind: Optional[str], headline: Optional[str], by: str, now: datetime) -> Dict[str, Any]:
    async with conn.transaction():
        r = await conn.fetchrow("SELECT * FROM company_news WHERE id = $1 FOR UPDATE", nid)
        if r is None:
            raise LookupError(nid)
        if r["review"] != "waiting":
            raise Refused(f"Already {r['review']} by {r['reviewed_by'] or 'the team'}.")
        if not approve:
            r = await conn.fetchrow("UPDATE company_news SET review = 'rejected', reviewed_by = $2, reviewed_at = $3 WHERE id = $1 RETURNING *", nid, by, now)
        else:
            k = kind or (r["kind"] if r["kind"] != ns.NOT_SURE else None)
            if k not in newskinds.IDS:
                raise Refused("Choose the kind of news first.")
            if r["filed_at"] <= now - timedelta(days=SEND_DAYS):
                raise Refused(f"This was filed more than {SEND_DAYS} days ago. It is too old to send.")
            h = checked_headline(headline if headline is not None else r["headline"])
            sure = r["kind"] != ns.NOT_SURE
            # a filing the rules were not sure of is not a wrong one: its own mark ('team') keeps it out of the share of wrong ones
            r = await conn.fetchrow("UPDATE company_news SET review = 'approved', kind = $2, headline = $3, changed = $4, why = CASE WHEN $5 THEN why ELSE 'team' END, reviewed_by = $6, reviewed_at = $7 WHERE id = $1 RETURNING *",
                                    nid, k, h, sure and (k != r["kind"] or h != r["headline"]), sure, by, now)
        name = (await auto.names(conn, [("stock", r["symbol"])])).get(("stock", r["symbol"])) or r["symbol"]
    return as_json(r, name, now)
