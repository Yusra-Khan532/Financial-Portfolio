"""Task #752 (Chinmay Jain's "News & filings" developer pack, 17 Dec 2026): the merged News & filings page's data.

The pack asks for "all chip counts [to] come from one query" (03 §10.1, §12). So the page reads, for the period it shows (7, 30 or 90 days), ONE
list of every filing's facets: its day, topic, impact level, tone and company. Every count on the page (Impact, Tone, Topic, quick views, days,
routine hidden, the Filing pulse, My names) is worked out from that one list with the pack's own rule (`okF`, `nOf`), so the counts agree with each
other and with the list. The headlines of the rows on screen are then read by id (`/api/filings/items`).

    GET /api/filings/desk?range=7|30|90[&q=text]   the period's facets, newest first (columns, not objects, to keep 90 days small)
    GET /api/filings/items?ids=1,2,3               up to 60 filings as the feed gives them (feed_json), in the order asked

Both are public and the same for every visitor (nothing personal: a member's saved, read and My names stay in their browser), kept a minute in the
website process (hotcache) and by browsers and Cloudflare (Cache-Control public).

The level and tone rules are the page's (frontend src/newsFilings/model.ts and src/newsSentiments/tone.ts), written here word for word, so the
server's counts and the page's rows can never disagree; tests/test_filings_desk752.py runs both on the same cases (levelCases752.json).
Describes; never advises: "worth a look" and "routine" are a sorting aid from the filing type.
"""
from __future__ import annotations

import json
import re
from datetime import date as _date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Query, Request, Response

router = APIRouter()

RANGES = (7, 30, 90)
ITEMS_MAX = 60
KIND = "news,result"          # the page's kinds (as the old News & filings page): exchange filings and results filings, not the calendar's dates
TTL_S, STALE_S = 60, 300      # as the feed list (hotcache FEED_TTL, FEED_STALE)

# ------------------------------------------------------------------------------------------------ the rules (model.ts, word for word)
CUT = 0.25   # src/newsSentiments/tone.ts CUT: the site's one tone scale (task #752 F-11)

LEAD = re.compile(r"^(.{2,120}?)\s+(?:Limited|Ltd\.?|LIMITED)\s+has\s+(?:informed|submitted to)\s+the\s+Exchange\s*(?:,\s*)?(?:regarding|about|that|of)?\s*", re.I)
LEAD_SHORT = re.compile(r"^(.{2,120}?)\s+(?:Limited|Ltd\.?|LIMITED)\s+has\s+informed\s+(?:regarding|about|that)\s+", re.I)
NO_DETAIL = re.compile(r"^(general updates?|updates?|company updates?|corporate announcements?|announcements?|others?|press release(?: is)? attached|please find (?:the )?attached(?: (?:file|document|herewith))?|(?:the )?(?:attached|enclosed) (?:file|document|herewith)|please see attached|find attached)$", re.I)
ROUTINE_CAT = re.compile(r"^(esop\/esos\/esps|trading plan under pit|insider trading \/ sast|record date|corp\.? action)$", re.I)
ROUTINE_TEXT = re.compile(r"\besops?\b|\besos\b|\besps\b|employee stock option|stock options?\b|restricted stock units?|trading plan|book closure", re.I)
KEY_CAT = re.compile(r"orders?\b|contracts?\b|acquisition|tie ?up|credit rating|buy ?back|preferential issue|disruption|strikes?\b|litigation|action\(s\) (?:taken|initiated)|demise|commencement of (?:commercial )?(?:production|operations)|insolvency|^integrated filing\W{0,3}financials?$|^financial results?$", re.I)
KEY_TEXT = re.compile(r"(?:resign\w*|cessation).{0,80}(?:chief financial officer|\bcfo\b)|(?:chief financial officer|\bcfo\b).{0,40}(?:resign\w*|cessation)|rbi penalty|penalty.{0,40}\brbi\b|\bbonus\b|managing director|buy ?back|fire incident|financial results", re.I)
NOT_KEY_CAT = re.compile(r"^(?:reply to )?clarification\W{0,3}financial results?$", re.I)   # task #752: a reply to the exchange too (the pack sample #135)
_WS = re.compile(r"\s+")
_QUOTES = re.compile(r"^[\"“]|[\"”]$")
_CLIP_TAIL = re.compile(r"[\s,;:.\-–(]+$")
_TAIL = re.compile(r"[.…\s]+$")


def orig_of(title: Optional[str], category: Optional[str]) -> str:
    """model.ts origOf: the exchange's own headline, without a leading "Category:" and "<Company> Limited has informed the Exchange about"."""
    raw = _WS.sub(" ", str(title or "")).strip()
    cat = category or ""
    t = raw
    if cat and t.lower().startswith(cat.lower() + ":"):
        t = t[len(cat) + 1:].strip()
    m = LEAD.match(t) or LEAD_SHORT.match(t)
    if m:
        t = t[len(m.group(0)):].strip()
    t = _QUOTES.sub("", t).strip()
    if not t:
        t = cat or raw
    clipped = bool(cat) and raw.startswith(cat + ": ") and len(raw) >= len(cat) + 2 + 137
    if clipped:
        t = _CLIP_TAIL.sub("", t) + "…"
    return t[:1].upper() + t[1:]


def no_detail(orig: str, cat: str) -> bool:
    """model.ts noDetail: a headline that says nothing beyond its category."""
    o = _TAIL.sub("", orig).strip()
    return not o or bool(NO_DETAIL.search(o)) or (o.lower() == cat.strip().lower() and bool(NO_DETAIL.search(cat.strip())))


def tone_of(score: Optional[float], state: Optional[str]) -> str:
    """tone.ts toneKey on the score the feed sends (sentiment.sentiment_json): "pos", "neu", "neg", or "" when there is no score (a routine
    filing, nothing to read yet)."""
    if state == "routine" or state == "empty" or score is None:
        return ""
    v = round(float(score), 2) + 0.0
    return "pos" if v > CUT else "neg" if v < -CUT else "neu"


def level_of(cat: str, orig: str, tone: str, routine: bool) -> str:
    """model.ts levelOf: "key" (worth a look), "std" or "rtn" (routine). A routine filing always is; then the categories and words that make a
    filing worth a look, or wording that leans (F-11: the tone scale); then the routine categories and words, and a headline with no detail."""
    if routine:
        return "rtn"
    c = cat.strip()
    if not NOT_KEY_CAT.search(c) and (KEY_CAT.search(c) or tone in ("pos", "neg") or KEY_TEXT.search(orig)):
        return "key"
    if ROUTINE_CAT.search(c) or ROUTINE_TEXT.search(orig) or no_detail(orig, c):
        return "rtn"
    return "std"


MEDIUM_TOPICS = ("results", "orders", "deals", "capital", "legal", "rating")


def impact_of(lv: str, tp: str) -> str:
    """The pack's impactOf (03 §2): key → High; routine → Low; otherwise Medium for the topics that usually matter, else Low."""
    if lv == "key":
        return "hi"
    if lv == "rtn":
        return "lo"
    return "md" if tp in MEDIUM_TOPICS else "lo"


# ------------------------------------------------------------------------------------------------ the facets
LV_CODE = {"key": 0, "std": 1, "rtn": 2}
TONE_CODE = {"": 0, "neg": 1, "neu": 2, "pos": 3}


def facets(rows: List[Any], to: _date, days: int) -> Dict[str, Any]:
    """The period's filings as columns, newest first. `d` is the day counted back from `to` (0 = the newest day), `tp` the index in
    feed.TOPIC_KEYS, `lv` 0 key / 1 std / 2 routine, `tn` 0 none / 1 neg / 2 neu / 3 pos, `s` the index in `syms` (-1: no symbol), `res` 1 for
    a results filing, `c` the index in `cats` (the exchange's category; the quiz picks its questions by it). `cos` is each symbol's company
    name as filed."""
    from .feed import TOPIC_KEYS, topic_of
    tp_ix = {k: i for i, k in enumerate(TOPIC_KEYS)}
    syms: List[str] = []
    cos: List[str] = []
    s_ix: Dict[str, int] = {}
    cats: List[str] = []
    c_ix: Dict[str, int] = {}
    out: Dict[str, List[int]] = {"id": [], "d": [], "tp": [], "lv": [], "tn": [], "s": [], "res": [], "c": []}
    for r in rows:
        cat = (r["category"] or "").strip()
        orig = orig_of(r["title"], r["category"])
        tn = tone_of(r["s_score"], r["s_state"])
        lv = level_of(cat, orig, tn, r["s_state"] == "routine")
        tp = r["topic"] or topic_of(r["kind"], r["category"], r["title"])
        sym = r["symbol"] or ""
        if sym and sym not in s_ix:
            s_ix[sym] = len(syms)
            syms.append(sym)
            cos.append(r["company"] or sym)
        out["id"].append(r["id"])
        out["d"].append((to - r["item_date"]).days)
        out["tp"].append(tp_ix.get(tp, tp_ix["other"]))
        out["lv"].append(LV_CODE[lv])
        out["tn"].append(TONE_CODE[tn])
        out["s"].append(s_ix[sym] if sym else -1)
        out["res"].append(1 if r["kind"] == "result" else 0)
        if cat not in c_ix:
            c_ix[cat] = len(cats)
            cats.append(cat)
        out["c"].append(c_ix[cat])
    return {"v": 1, "from": (to - timedelta(days=days - 1)).isoformat(), "to": to.isoformat(), "range": days, "n": len(out["id"]),
            "topics": list(TOPIC_KEYS), "syms": syms, "cos": cos, "cats": cats, **out}


DESK_SQL = ("SELECT f.*, s.score AS s_score, s.state AS s_state "
            "FROM (SELECT id, kind, title, symbol, company, item_date, category, topic FROM feed_items WHERE {where}) f "
            "LEFT JOIN feed_sentiment s ON s.feed_id = f.id ORDER BY f.item_date DESC, f.id DESC")


async def _desk_body(request: Request, days: int, q: str) -> bytes:
    from .auth.routes import IST, _feed_filters
    to = datetime.now(IST).date()
    where, args = _feed_filters(KIND, "", q, True, "", "")
    args += [to - timedelta(days=days - 1), to]
    where.append(f"item_date BETWEEN ${len(args) - 1} AND ${len(args)}")
    sql = DESK_SQL.format(where=" AND ".join(where))  # nosec B608 - the feed's own fixed fragments; values are bound
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(sql, *args)
    return json.dumps(facets(rows, to, days), separators=(",", ":")).encode()


PUBLIC = {"Cache-Control": "public, max-age=60, stale-while-revalidate=300"}


@router.get("/api/filings/desk")
async def filings_desk(request: Request, range: int = Query(7), q: str = Query("", max_length=80)):  # noqa: A002 - the pack's name for the period
    """Public. Every filing of the last `range` days (7, 30 or 90, today included) as facets, for the News & filings page's counts and order."""
    from .auth.routes import fail
    from .hotcache import CACHE, query_key
    if range not in RANGES:
        raise fail(400, "bad_request", "The period is 7, 30 or 90 days.")
    q = q.strip()
    body = await CACHE.get(query_key("filings-desk", [("range", range), ("q", q.lower())]), TTL_S, lambda: _desk_body(request, range, q), stale=STALE_S)
    return Response(content=body, media_type="application/json", headers=PUBLIC)


ITEMS_SQL = ("SELECT f.*, s.score AS s_score, s.state AS s_state, s.feed_id IS NOT NULL AS s_has_row, s.content_source AS s_source, "
             "s.content_chars AS s_chars, r.status AS r_status, r.retry_after AS r_retry "
             "FROM (SELECT {cols}, {lead} FROM feed_items WHERE id = ANY($1::bigint[]) AND kind = ANY($2::text[])) f "
             "LEFT JOIN LATERAL (SELECT fs.feed_id, fs.score, fs.state, fs.content_source, fs.content_chars FROM feed_sentiment fs WHERE fs.feed_id = f.id LIMIT 1) s ON true "
             "LEFT JOIN LATERAL (SELECT fr.status, fr.retry_after FROM filing_reads fr WHERE fr.feed_id = f.id AND s.state = 'empty' LIMIT 1) r ON true")


def parse_ids(ids: str) -> List[int]:
    out: List[int] = []
    for x in ids.split(","):
        x = x.strip()
        if not x:
            continue
        if not x.isdigit() or len(x) > 12:
            raise ValueError(x)
        n = int(x)
        if n not in out:
            out.append(n)
    return out


async def _items_body(request: Request, want: List[int]) -> bytes:
    from .auth.routes import FEED_HAS_LEAD, FEED_LIST_COLS, _sentiment_last_run, feed_json
    sql = ITEMS_SQL.format(cols=FEED_LIST_COLS, lead=FEED_HAS_LEAD)  # nosec B608 - fixed column lists; values are bound
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch(sql, want, KIND.split(","))
        by = {r["id"]: feed_json(r) for r in rows}
        items = [by[i] for i in want if i in by]
        if any((i.get("notScored") or {}).get("why") == "pending" for i in items):
            last = await _sentiment_last_run(conn)
            for i in items:
                if (i.get("notScored") or {}).get("why") == "pending":
                    i["notScored"]["lastRun"] = last
    return json.dumps({"items": items}).encode()


@router.get("/api/filings/items")
async def filings_items(request: Request, ids: str = Query(..., max_length=ITEMS_MAX * 13)):
    """Public. Up to 60 filings by id (the rows on screen), as GET /api/feed gives them, in the order asked; an id that is not a filing is left out."""
    from .auth.routes import fail
    from .hotcache import CACHE
    try:
        want = parse_ids(ids)
    except ValueError:
        raise fail(400, "bad_request", "ids is a list of filing numbers.") from None
    if not want or len(want) > ITEMS_MAX:
        raise fail(400, "bad_request", f"Ask for 1 to {ITEMS_MAX} filings.")
    body = await CACHE.get("filings-items?" + ",".join(map(str, want)), TTL_S, lambda: _items_body(request, want), stale=STALE_S)
    return Response(content=body, media_type="application/json", headers=PUBLIC)
