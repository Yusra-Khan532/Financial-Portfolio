"""Live blocks: the parts of a doc that read FinLit's own data when the page is asked for (live_blocks/catalog.json names each one's source).

Every block reads a table or file the site already keeps; nothing here fetches from outside or makes a number up. A block whose source has no data
returns None, and the page shows its section as not loaded yet. Each value carries its date and source (spec 4: every number carries both).

    t1_glance, now     Sector Pulse (sector_data's live release: sectors/_board.json) and Sector Rotation (rotation/_map.json)
    companies          company_classification (NSE's industry classification of every company) with the latest score's market value
    for_you            the member's own Equity portfolio and watchlists (user_state), and their funds holding these companies (ask.mine)
    macro_glance, children   the tree and its Sector Pulse states
    series_*, policy_*, econ_tiles   the India economy page's stored payload (macro_meta 'payload', the same one /api/macro sends)
    market_glance, flows_detail      the institutional flows page's payload (flows_meta 'payload', /api/flows)
    calendar           the pack's dated events (data/event_docs_fy27.csv: RBI meetings, the Union Budget) still ahead
The Platinum part of "Where it stands now" (the rotation trail and the Pulse detail) is built only for a Platinum request.
"""
from __future__ import annotations

import csv
import logging
from datetime import date
from typing import Any, Dict, List, Optional

from .. import sector_data
from . import tree
from .tree import DATA

log = logging.getLogger(__name__)

PULSE_WORD = {"thrust_cap": "Bouncing back after a deep fall", "thrust_c": "Bouncing back", "confirmed": "Rising together", "fading": "Losing steam",
              "washout": "Below trend", "neutral": "No clear signal"}      # lib/pulseWords.ts and sector_alerts.WORD: one set of words
LEVEL_COL = {"macro": "macro_sector", "sector": "sector", "industry": "industry", "sub": "basic_industry"}

# Economy doc -> the India economy page's cards it shows (macro payload keys), in order. A doc missing here has no FinLit series yet.
SERIES = {"B05": ["cpi"], "B07": ["gdp"], "B08": ["iip"], "B14": ["usdinr", "fx_reserves"]}
POLICY_RATES = [("repo", "Repo rate"), ("sdf", "Standing deposit facility"), ("msf", "Marginal standing facility"), ("crr", "Cash reserve ratio"),
                ("slr", "Statutory liquidity ratio")]
TILES = [("repo", "B03"), ("cpi", "B05"), ("gdp", "B07"), ("iip", "B08"), ("usdinr", "B14"), ("fx_reserves", "B14"), ("credit_yoy", None), ("wpi", None)]
MACRO_SOURCE = {"name": "India economy page (MoSPI, RBI, FBIL)", "url": "/macro"}
PULSE_SOURCE = "FinLit Sector Pulse, from NSE closing prices"
TREE_SOURCE = {"name": "NSE Indices industry classification", "version": "July 2023", "url": "https://www.niftyindices.com"}


# ----------------------------------------------------------------------------------------------------------- sources
def board() -> Optional[Dict[str, Any]]:
    rel = sector_data.live_release()
    return sector_data.read_json(rel / "sectors" / "_board.json") if rel else None


def rotation() -> Optional[Dict[str, Any]]:
    rel = sector_data.live_release()
    return sector_data.read_json(rel / "rotation" / "_map.json") if rel else None


def _key(s: Any) -> str:
    return tree.slug(s or "")


def pulse_rows(d: Dict[str, Any], b: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The Sector Pulse rows behind a doc: its own industry's row (a sub-industry reads its industry's), a sector's row or its industries' rows,
    and every industry of a macro sector."""
    if not b:
        return []
    rows = b.get("rows") or []
    if d["level"] in ("industry", "sub"):
        want = _key(d.get("industry"))
        return [r for r in rows if want in {_key(i) for i in r.get("industries") or []} or _key(r.get("name")) == want][:1]
    if d["level"] == "sector":
        own = [r for r in rows if r.get("kind") == "sector" and _key(r.get("name")) == _key(d.get("sector"))]
        return own or [r for r in rows if r.get("kind") == "industry" and _key(r.get("sector")) == _key(d.get("sector"))]
    sectors = {_key(x["sector"]) for x in tree.doc_list() if x.get("macro") == d.get("macro") and x.get("sector")}
    return [r for r in rows if _key(r.get("sector")) in sectors]


def state_of(r: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not r or not r.get("state_code"):
        return None
    return {"code": r["state_code"], "word": PULSE_WORD.get(r["state_code"], r.get("state")), "date": r.get("date"), "source": PULSE_SOURCE}


def state_for(d: Dict[str, Any], b: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The one Pulse state a doc shows (industries and sub-industries only: a sector or macro map shows its industries' states)."""
    if d["level"] not in ("industry", "sub"):
        return None
    rows = pulse_rows(d, b)
    return state_of(rows[0]) if rows else None


def rotation_point(d: Dict[str, Any], rot: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not rot or d["level"] not in ("industry", "sub"):
        return None
    want = _key(d.get("industry"))
    r = next((x for x in rot.get("rows") or [] if want in {_key(i) for i in x.get("industries") or []} or _key(x.get("name")) == want), None)
    if not r:
        return None
    return {"corner": r.get("corner_name"), "since": r.get("corner_since"), "rank": r.get("rank"), "ranked": r.get("ranked"), "date": rot.get("date"),
            "source": "FinLit Sector Rotation, against the average industry"}


# ----------------------------------------------------------------------------------------------------------- tree blocks
async def company_count(conn, d: Dict[str, Any]) -> int:
    col = LEVEL_COL[d["level"]]
    name = d["name"] if d["level"] != "macro" else d.get("macro") or d["name"]
    return int(await conn.fetchval(f"SELECT count(*) FROM company_classification WHERE lower({col}) = lower($1)", name) or 0)  # nosec B608 - fixed column


async def companies(conn, d: Dict[str, Any], limit: int = 200) -> List[Dict[str, Any]]:
    """The doc's companies, largest first by the latest score's market value (the company page's own figure)."""
    col = LEVEL_COL[d["level"]]
    rows = await conn.fetch(
        f"""SELECT k.symbol, coalesce(c.name, k.symbol) AS name, k.basic_industry, s.market_cap, s.updated_at::date AS as_of
            FROM company_classification k
            LEFT JOIN companies c ON c.symbol = k.symbol
            LEFT JOIN LATERAL (SELECT market_cap, updated_at FROM scores WHERE symbol = k.symbol AND model = 'v1' ORDER BY updated_at DESC LIMIT 1) s ON true
            WHERE lower(k.{col}) = lower($1)
            ORDER BY s.market_cap DESC NULLS LAST, k.symbol LIMIT $2""", d["name"], limit)  # nosec B608 - fixed column
    return [{"symbol": r["symbol"], "name": r["name"], "sub": r["basic_industry"], "mcap_cr": float(r["market_cap"]) if r["market_cap"] is not None else None,
             "as_of": r["as_of"].isoformat() if r["as_of"] else None, "to": f"/stocks/{r['symbol']}"} for r in rows]


def children(d: Dict[str, Any], b: Optional[Dict[str, Any]], counts: Dict[str, int]) -> List[Dict[str, Any]]:
    """The docs one level down, each with its Pulse state and company count; links only to docs that are published (Phase 1)."""
    kids = [x for x in tree.doc_list() if x["family"] == "A" and x.get("parent_id") == d["doc_id"]]
    out = []
    for k in kids:
        out.append({"doc_id": k["doc_id"], "name": k["name"], "level": k["level"], "to": (k["canonical"] or k["slug"]) if k.get("phase") == 1 else None,
                    "state": state_for(k, b), "companies": counts.get(k["doc_id"])})
    return out


async def for_you(conn, d: Dict[str, Any], user_id: Optional[str]) -> Dict[str, Any]:
    """The member's own holdings, watchlist names and funds in this doc's companies. Never a sample, never another member's data (spec 6.9)."""
    if not user_id:
        return {"signed_in": False}
    col = LEVEL_COL[d["level"]]
    rows = await conn.fetch(
        f"""WITH mine AS (
              SELECT upper(e->>'symbol') AS symbol, 'holding' AS how FROM user_state u,
                     jsonb_array_elements(CASE WHEN jsonb_typeof(u.portfolio->'holdings') = 'array' THEN u.portfolio->'holdings' ELSE '[]'::jsonb END) e
              WHERE u.user_id = $1 AND coalesce(e->>'symbol', '') <> ''
              UNION
              SELECT upper(s #>> '{{}}') AS symbol, 'watchlist' AS how FROM user_state u,
                     jsonb_array_elements(CASE WHEN jsonb_typeof(u.watchlist->'lists') = 'array' THEN u.watchlist->'lists' ELSE '[]'::jsonb END) l,
                     jsonb_array_elements(CASE WHEN jsonb_typeof(l->'symbols') = 'array' THEN l->'symbols' ELSE '[]'::jsonb END) s
              WHERE u.user_id = $1)
            SELECT m.symbol, m.how, coalesce(c.name, m.symbol) AS name FROM mine m
            JOIN company_classification k ON k.symbol = m.symbol AND lower(k.{col}) = lower($2)
            LEFT JOIN companies c ON c.symbol = m.symbol ORDER BY m.how, m.symbol""", user_id, d["name"])  # nosec B608 - fixed column
    held = sorted({r["symbol"] for r in rows if r["how"] == "holding"})
    watch = sorted({r["symbol"] for r in rows if r["how"] == "watchlist"} - set(held))
    names = {r["symbol"]: r["name"] for r in rows}
    funds: List[Dict[str, Any]] = []
    try:
        from ..ask import mine
        syms = [r["symbol"] for r in await conn.fetch(f"SELECT symbol FROM company_classification WHERE lower({col}) = lower($1)", d["name"])]  # nosec B608
        seen = set()
        for f in (await mine._funds(conn, user_id, syms)) if syms else []:
            if f["name"] not in seen:
                seen.add(f["name"])
                funds.append({"name": f["name"], "as_of": f["as_of"].isoformat() if f.get("as_of") else None})
    except Exception:          # a fund file that cannot be read leaves the funds line out, never the section
        log.exception("learn for_you: funds")
    return {"signed_in": True, "holdings": [{"symbol": s, "name": names[s], "to": f"/stocks/{s}"} for s in held],
            "watchlist": [{"symbol": s, "name": names[s], "to": f"/stocks/{s}"} for s in watch], "funds": funds[:10]}


# ----------------------------------------------------------------------------------------------------------- economy blocks
def _card(m: Optional[Dict[str, Any]], key: str) -> Optional[Dict[str, Any]]:
    if not m:
        return None
    c = next((x for x in m.get("cards") or [] if x.get("key") == key), None)
    if not c or c.get("value") is None:
        return None
    return {k: c.get(k) for k in ("key", "label", "value", "unit", "period", "date", "prev", "prevPeriod", "change", "changeUnit", "yearAgo", "source",
                                  "sourceUrl", "what")}


def series_glance(m: Optional[Dict[str, Any]], doc_id: str) -> Optional[Dict[str, Any]]:
    cards = [c for c in (_card(m, k) for k in SERIES.get(doc_id, [])) if c]
    return {"cards": cards} if cards else None


def series_hist(m: Optional[Dict[str, Any]], doc_id: str, n: int = 13) -> Optional[Dict[str, Any]]:
    out = []
    for k in SERIES.get(doc_id, []):
        s = ((m or {}).get("series") or {}).get(k)
        if s and s.get("points"):
            out.append({"key": k, "label": s.get("label"), "unit": s.get("unit"), "source": s.get("source"), "sourceUrl": s.get("sourceUrl"),
                        "breaks": s.get("breaks") or [], "rows": [{"date": p[0], "value": p[1]} for p in s["points"][-n:]][::-1]})
    return {"series": out} if out else None


def policy_glance(m: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    r = (m or {}).get("rates") or {}
    rates = (r.get("rates") or {})
    if not rates:
        return None
    last = ((m or {}).get("decisions") or [])[-1:] or [None]
    return {"rates": [{"key": k, "label": lab, "value": rates.get(k), "unit": "%"} for k, lab in POLICY_RATES if rates.get(k) is not None],
            "as_of": r.get("seenOn"), "source": "RBI", "sourceUrl": "https://www.rbi.org.in", "last_decision": last[0]}


def policy_hist(m: Optional[Dict[str, Any]], n: int = 12) -> Optional[Dict[str, Any]]:
    dec = (m or {}).get("decisions") or []
    if not dec:
        return None
    return {"rows": [{"date": x.get("date"), "rate": x.get("rate"), "bp": x.get("bp"), "url": x.get("url")} for x in dec[-n:]][::-1], "source": "RBI"}


def econ_tiles(m: Optional[Dict[str, Any]], flows: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    tiles = []
    by_id = tree.by_id()
    for key, doc in TILES:
        c = _card(m, key)
        if c:
            tiles.append({**c, "to": by_id[doc]["slug"] if doc else None})
    lat = (flows or {}).get("latest") or {}
    if lat.get("fii") and lat["fii"].get("net") is not None:
        tiles.append({"key": "fii_net", "label": "FII net, cash market", "value": lat["fii"]["net"], "unit": "₹ cr", "period": lat.get("d"), "date": lat.get("d"),
                      "source": "NSE provisional / NSDL", "sourceUrl": "/flows", "to": by_id["B24"]["slug"]})
    return {"tiles": tiles[:8]} if tiles else None


def flows_detail(flows: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    lat = (flows or {}).get("latest")
    if not lat:
        return None
    return {"date": lat.get("d"), "fii": lat.get("fii"), "dii": lat.get("dii"), "combined": lat.get("combinedNet"), "streaks": (flows or {}).get("streaks"),
            "source": "NSE provisional figures; NSDL for FPI", "more": "/flows"}


def market_glance(b: Optional[Dict[str, Any]], flows: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    out: Dict[str, Any] = {}
    if b and b.get("rows"):
        rows = [r for r in b["rows"] if r.get("kind") == "industry"]
        counts: Dict[str, int] = {}
        for r in rows:
            counts[r.get("state_code") or "neutral"] = counts.get(r.get("state_code") or "neutral", 0) + 1
        out["pulse"] = {"date": b.get("date"), "industries": len(rows), "by_state": [{"code": k, "word": PULSE_WORD.get(k, k), "n": v} for k, v in sorted(counts.items(), key=lambda kv: -kv[1])],
                        "source": PULSE_SOURCE}
    f = flows_detail(flows)
    if f:
        out["flows"] = f
    return out or None


def calendar(today: date, n: int = 6) -> Dict[str, Any]:
    """The dated events still ahead, from the pack's event list (RBI meetings, the Union Budget). Release dates of monthly data are not in FinLit's
    tables yet: the page says so instead of guessing them."""
    rows = []
    with (DATA / "event_docs_fy27.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                day = date.fromisoformat(r["date"])
            except ValueError:
                continue
            if day >= today:
                rows.append({"date": day.isoformat(), "title": r["title"].replace("RBI meeting note: ", "RBI policy decision, meeting of "),
                             "doc": "/learn/economy/rbi-monetary-policy" if r["doc_id"].startswith("E-RBI") else "/learn/economy/union-budget"})
    rows.sort(key=lambda x: x["date"])
    return {"rows": rows[:n], "more": len(rows) > n, "note": "Monthly release dates (CPI, IIP, GST, trade) are added when the publishers' calendars are loaded."}


# ----------------------------------------------------------------------------------------------------------- sources
def sources(d: Dict[str, Any], m: Optional[Dict[str, Any]], b: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    if d["family"] == "A":
        rows.append({"name": TREE_SOURCE["name"], "date": TREE_SOURCE["version"], "url": TREE_SOURCE["url"]})
        if b:
            rows.append({"name": PULSE_SOURCE, "date": b.get("date"), "url": "/sectors"})
        rows.append({"name": "Company list: FinLit's company records (company_classification)", "date": None, "url": None})
    else:
        for k in SERIES.get(d["doc_id"], []):
            c = _card(m, k)
            if c:
                rows.append({"name": f"{c['label']}: {c['source']}", "date": c.get("date"), "url": c.get("sourceUrl")})
        if d["doc_id"] in ("B03", "B01"):
            p = policy_glance(m)
            if p:
                rows.append({"name": "Policy rates: RBI", "date": p.get("as_of"), "url": "https://www.rbi.org.in"})
        if d.get("publisher"):
            rows.append({"name": f"Publisher: {d['publisher']}", "date": None, "url": None})
    return {"rows": rows}


def as_of_dates(data: Dict[str, Any]) -> List[str]:
    """Every date a filled block carries (the page's "data as of" is the latest)."""
    out: List[str] = []

    def walk(x: Any):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("date", "as_of") and isinstance(v, str) and len(v) >= 10 and v[:4].isdigit():
                    out.append(v[:10])
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(data)
    return out


# ----------------------------------------------------------------------------------------------------------- one-line answers of live sections
def _day(s: Optional[str]) -> str:
    try:
        d = date.fromisoformat(str(s)[:10])
    except (TypeError, ValueError):
        return str(s or "")
    return f"{d.day} {d.strftime('%b')} {d.year}"


def _num(v: Any, unit: str = "") -> str:
    if v is None:
        return "–"
    if isinstance(v, (int, float)):
        txt = f"{v:,.2f}".rstrip("0").rstrip(".") if abs(v) < 1000 else f"{v:,.0f}"
    else:
        txt = str(v)
    if unit in ("%", "pp"):
        return f"{txt}{'%' if unit == '%' else ' points'}"
    if unit in ("₹",):
        return f"₹{txt}"
    if unit.startswith("US$") or unit.startswith("₹ "):
        return f"{unit.replace('US$', '$').replace('₹ ', '₹')} {txt}" if unit.endswith(("bn", "cr")) else f"{txt} {unit}"
    return f"{txt} {unit}".strip()


def lead_for(kind: str, data: Any, d: Dict[str, Any]) -> str:
    """The one-line answer of a live section, written from its data: a fact with its number and date (spec 4), never advice. '' when the data has
    not loaded (the page then says so)."""
    if not data:
        return ""
    name = d["name"]
    try:
        if kind == "t1_glance":
            st = data.get("state")
            bits = [f"{name} has {data.get('companies', 0)} listed companies in FinLit's records"]
            if st:
                bits.append(f"Sector Pulse reads “{st['word']}” as of {_day(st.get('date'))}")
            return "; ".join(bits) + "."
        if kind == "changes":
            rows = data.get("rows") or []
            if not rows:
                return f"No dated change to {name} is recorded yet."
            return f"{len(rows)} dated changes recorded; the latest is from {_day(rows[0]['date'])}."
        if kind == "companies":
            rows = data.get("rows") or []
            if not rows:
                return ""
            top = rows[0]
            size = f" (market value ₹{_num(top['mcap_cr'])} cr)" if top.get("mcap_cr") else ""
            return f"{data.get('total', len(rows))} companies; the largest by market value is {top['name']}{size}."
        if kind == "now":
            st, br = data.get("state"), data.get("breadth") or {}
            if not st:
                return ""
            extra = f": {_num(br.get('above_50'))}% of {data.get('stocks_counted')} stocks were above their 50-day average" if br.get("above_50") is not None else ""
            return f"“{st['word']}” on {_day(st.get('date'))}{extra}."
        if kind == "for_you":
            if not data.get("signed_in"):
                return ""
            h, w = len(data.get("holdings") or []), len(data.get("watchlist") or [])
            if not h and not w:
                return f"None of your holdings or watchlist names is in {name} (0 of 0)."
            return f"You hold {h} and watch {w} companies in {name}."
        if kind == "sources":
            rows = data.get("rows") or []
            dated = sorted([r["date"] for r in rows if r.get("date") and str(r["date"])[:4].isdigit()])
            return f"{len(rows)} source{'' if len(rows) == 1 else 's'}" + (f"; the latest data is dated {_day(dated[-1])}." if dated else ".")
        if kind == "macro_glance":
            return (f"{name} holds {data['sectors']} sectors, {data['industries']} industries and {data['subs']} sub-industries, with "
                    f"{data['companies']} listed companies in FinLit's records.")
        if kind == "children":
            rows = data.get("rows") or []
            return f"{len(rows)} parts, {sum(1 for r in rows if r.get('to'))} with a doc published so far."
        if kind == "series_glance":
            c = data["cards"][0]
            prev = f", against {_num(c['prev'], c['unit'])} in {c['prevPeriod']}" if c.get("prev") is not None and c.get("prevPeriod") else ""
            return f"{c['label']} was {_num(c['value'], c['unit'])} for {c['period']} ({c['source']}){prev}."
        if kind == "series_hist":
            s = data["series"][0]
            first, last = s["rows"][-1], s["rows"][0]
            return f"{s['label']}: {_num(last['value'], s['unit'])} for {_day(last['date'])}, from {_num(first['value'], s['unit'])} for {_day(first['date'])}."
        if kind == "policy_glance":
            repo = next((r for r in data["rates"] if r["key"] == "repo"), None)
            last = data.get("last_decision") or {}
            ch = f"; the last change was {abs(last['bp'])} basis points {'up' if last['bp'] > 0 else 'down'} on {_day(last['date'])}" if last.get("bp") else ""
            return f"The repo rate is {_num(repo['value'], '%')} as of {_day(data.get('as_of'))} (RBI){ch}." if repo else ""
        if kind == "policy_hist":
            r = data["rows"][0]
            return f"The latest decision, on {_day(r['date'])}, set the repo rate at {_num(r['rate'], '%')}; {len(data['rows'])} decisions shown."
        if kind == "econ_tiles":
            t = {x["key"]: x for x in data.get("tiles") or []}
            parts = [f"{t[k]['label']} {_num(t[k]['value'], t[k]['unit'])} ({t[k]['period']})" for k in ("cpi", "repo", "gdp") if k in t]
            return "; ".join(parts) + "." if parts else ""
        if kind == "hub_feed":
            rows = data.get("rows") or []
            return f"{len(rows)} changes across the docs; the latest is from {_day(rows[0]['date'])}." if rows else ""
        if kind == "calendar":
            rows = data.get("rows") or []
            return f"Next: {rows[0]['title']}, on {_day(rows[0]['date'])}." if rows else ""
        if kind in ("market_glance", "flows_detail"):
            f = data.get("flows") if kind == "market_glance" else data
            p = data.get("pulse") if kind == "market_glance" else None
            bits = []
            if p and p.get("by_state"):
                top = p["by_state"][0]
                bits.append(f"{top['n']} of {p['industries']} industries read “{top['word']}” on {_day(p['date'])}")
            if f and (f.get("fii") or {}).get("net") is not None:
                bits.append(f"FII net flow ₹{_num(f['fii']['net'])} cr on {_day(f['date'])}")
            return "; ".join(bits) + "." if bits else ""
    except (KeyError, IndexError, TypeError):
        log.exception("learn lead %s", kind)
    return ""
