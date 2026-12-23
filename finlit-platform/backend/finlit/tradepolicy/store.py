"""trade_notice and trade_source (migration 323): keep each new notice once, record each family's state, read them back (task #884).

A notice is never changed in place (the table refuses an UPDATE): a corrigendum is its own row, linked to the notice it corrects when its number
or title names that notice. Notices are kept oldest first, so a corrected notice read in the same run is already there for its corrigendum."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

from .families import DGFT_FILE_HOSTS, FAMILIES, NEXT
from .industries import match_patterns


@dataclass
class Notice:
    family: str
    kind: str                         # notice | corrigendum
    number: str                       # as published
    number_key: str                   # spaces out, lower case, the financial year written one way ("2025-26")
    year: Optional[str]               # as published
    year_key: str                     # the financial year it is numbered in (from the number, else the year column)
    title: str                        # as published
    issued: Optional[date]
    link: Optional[str]
    hs_codes: List[str] = field(default_factory=list)
    hs_chapters: List[int] = field(default_factory=list)
    industries: List[str] = field(default_factory=list)
    corrects: Optional[str] = None    # the number key of the notice a corrigendum corrects
    listed_at: Optional[datetime] = None
    source_sha: str = ""


OFFICIAL_HOSTS = {"dgft_notification": DGFT_FILE_HOSTS, "dgft_public_notice": DGFT_FILE_HOSTS, "dgft_trade_notice": DGFT_FILE_HOSTS}


def refusal(n: Notice) -> Optional[str]:
    """Why the store will not keep this notice, or None. Every kept notice has its number, date of issue, title and official link."""
    if n.family not in OFFICIAL_HOSTS:
        return f"{n.family} is not a family FinLit reads"
    if not (n.number or "").strip():
        return "no number"
    if not isinstance(n.issued, date):
        return "no date of issue"
    if not (n.title or "").strip():
        return "no title"
    p = urlsplit(n.link or "")
    if p.scheme != "https" or (p.hostname or "").lower() not in OFFICIAL_HOSTS[n.family]:
        return "no official link" if not n.link else "the link is not on the publisher's own site"
    if n.kind not in ("notice", "corrigendum") or not n.source_sha:
        return "not a parsed notice"
    return None


async def put_notices(conn, notices: Iterable[Notice]) -> Dict[str, Any]:
    """Adds the notices not held yet (by family, number and year), oldest first; returns the counts and the refused ones' reasons."""
    added = held = 0
    refused: List[str] = []
    todo = sorted(notices, key=lambda n: (n.issued or date.min, n.listed_at or datetime.min))
    for n in todo:
        why = refusal(n)
        if why:
            refused.append(f"{n.number[:40] or 'no number'}: {why}")
            continue
        target = None
        if n.corrects:
            target = await conn.fetchval("SELECT id FROM trade_notice WHERE family = $1 AND number_key = $2 AND kind = 'notice' ORDER BY issued DESC LIMIT 1",
                                         n.family, n.corrects)
        new = await conn.fetchval(
            "INSERT INTO trade_notice (family, kind, number, number_key, year, year_key, title, issued, link, hs_codes, hs_chapters, industries, "
            "corrects, corrects_id, listed_at, source_sha) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::text[], $11::smallint[], $12::text[], "
            "$13, $14, $15, $16) ON CONFLICT (family, number_key, year_key) DO NOTHING RETURNING id",
            n.family, n.kind, n.number, n.number_key, n.year, n.year_key, n.title, n.issued, n.link, list(n.hs_codes), list(n.hs_chapters),
            list(n.industries), n.corrects, target, n.listed_at, n.source_sha)
        if new is None:
            held += 1
        else:
            added += 1
    return {"added": added, "held": held, "refused": len(refused), "refusedWhy": refused[:20]}


async def record_family(conn, family: str, state: str, why: Optional[str], links: Sequence[str] = (), listed: int = 0, added: int = 0,
                        refused_rows: int = 0) -> None:
    ok = state == "ok"
    await conn.execute(
        "INSERT INTO trade_source (family, state, why, last_try, last_ok, links_read, rows_listed, rows_refused, notices) "
        "VALUES ($1, $2, $3, now(), CASE WHEN $4 THEN now() END, $5::text[], $6, $7, $8) "
        "ON CONFLICT (family) DO UPDATE SET state = EXCLUDED.state, why = EXCLUDED.why, last_try = now(), "
        "last_ok = CASE WHEN $4 THEN now() ELSE trade_source.last_ok END, "
        "links_read = CASE WHEN $4 THEN EXCLUDED.links_read ELSE trade_source.links_read END, "
        "rows_listed = CASE WHEN $4 THEN EXCLUDED.rows_listed ELSE trade_source.rows_listed END, "
        "rows_refused = CASE WHEN $4 THEN EXCLUDED.rows_refused ELSE trade_source.rows_refused END, "
        "notices = trade_source.notices + EXCLUDED.notices",
        family, state, (why or None) and why[:900], ok, list(links), listed, refused_rows, added)


async def families(conn) -> Dict[str, Dict[str, Any]]:
    rows = {r["family"]: r for r in await conn.fetch("SELECT * FROM trade_source")}
    out = {}
    for fam, meta in FAMILIES.items():
        r = rows.get(fam)
        out[fam] = {"name": meta["name"], "publisher": meta["publisher"], "page": meta["page"],
                    "state": r["state"] if r else "waiting", "why": r["why"] if r else "not read yet",
                    "lastTry": r["last_try"].isoformat() if r and r["last_try"] else None,
                    "lastOk": r["last_ok"].isoformat() if r and r["last_ok"] else None,
                    "linksRead": list(r["links_read"] or []) if r else [], "rowsListed": r["rows_listed"] if r else 0,
                    "rowsRefused": r["rows_refused"] if r else 0, "notices": r["notices"] if r else 0}
    return out


def refused(fams: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The families that could not be read, and why (refused, not reachable or failed on their last try)."""
    return [{"family": k, "name": v["name"], "state": v["state"], "why": v["why"], "lastTry": v["lastTry"]}
            for k, v in fams.items() if v["state"] in ("refused", "not_reachable", "failed")]


def not_read() -> List[Dict[str, str]]:
    return [{"family": k, "why": v} for k, v in NEXT.items()]


def _item(r) -> Dict[str, Any]:
    c = None
    if r["corrects"]:
        c = {"number": r["corrects"], "id": r["corrects_id"], "link": r["corrects_link"], "issued": r["corrects_issued"].isoformat() if r["corrects_issued"] else None}
    return {"id": r["id"], "family": r["family"], "kind": r["kind"], "number": r["number"], "year": r["year"], "title": r["title"],
            "issued": r["issued"].isoformat(), "link": r["link"], "hsCodes": list(r["hs_codes"] or []), "hsChapters": list(r["hs_chapters"] or []),
            "industries": list(r["industries"] or []), "corrects": c, "firstSeen": r["first_seen"].isoformat()}


# Fixed statements: every filter is a parameter, an absent one NULL.
_COUNT = ("SELECT count(*) FROM trade_notice n "
          "WHERE ($1::text IS NULL OR n.family = $1) AND ($2::text IS NULL OR EXISTS (SELECT 1 FROM unnest(n.industries) AS i WHERE i = $2 OR i LIKE $3)) "
          "AND ($4::date IS NULL OR n.issued >= $4)")
_LIST = ("SELECT n.*, c.link AS corrects_link, c.issued AS corrects_issued FROM trade_notice n LEFT JOIN trade_notice c ON c.id = n.corrects_id "
         "WHERE ($1::text IS NULL OR n.family = $1) AND ($2::text IS NULL OR EXISTS (SELECT 1 FROM unnest(n.industries) AS i WHERE i = $2 OR i LIKE $3)) "
         "AND ($4::date IS NULL OR n.issued >= $4) ORDER BY n.issued DESC, n.listed_at DESC NULLS LAST, n.id DESC LIMIT $5")


async def notices(conn, family: Optional[str] = None, doc_id: Optional[str] = None, since: Optional[date] = None,
                  limit: int = 50) -> Tuple[List[Dict[str, Any]], int]:
    """(notices newest first, how many match), filtered by family, Learn industry (an industry takes its sub-industries' notices) and date.
    One fixed statement; every filter is a parameter (an absent one is NULL)."""
    exact, like = match_patterns(doc_id) if doc_id else (None, None)
    total = await conn.fetchval(_COUNT, family, exact, like, since)
    rows = await conn.fetch(_LIST, family, exact, like, since, limit)
    return [_item(r) for r in rows], int(total or 0)
