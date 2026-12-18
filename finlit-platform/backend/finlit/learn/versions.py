"""Task #764 (FinLit AI plan, step A5): old section versions kept to the last few, with a verified copy first.

Every time a Learn section's text changes, the loader writes a new version of it (doc_section) and keeps the old one, not current. Nothing removed
them, so the table only grows (the estimate of 18 Dec 2026: up to 24 GB a year once the deep reports are rewritten daily; A5's live figures keep
price moves out of the text, so most nights write no new version at all).

What is kept, per section (doc_id, view, section_key):
  - the current version;
  - the newest KEEP_LAST versions (the current one counts);
  - the newest version of every calendar quarter (plan D6, the time machine: "what did the Banks report say a year ago");
  - every version made in the last KEEP_DAYS days.
Everything else is old. The nightly `learn-docs` run measures it every night (`measure`, kept in flows_meta `learn:versions` and shown at
GET /api/admin/learn/versions). While the switch `learn_version_trim` is on, it takes the old versions out in batches (`trim`): each batch is
written to doc_section_archive as gzip-compressed NDJSON of every column exactly as stored, read back, decompressed, and its SHA-256 and row count
compared, and only then are exactly those rows removed, in the same transaction; a mismatch removes nothing. `restore(archive_id)` writes a batch
back. The nightly backups (docs/STORAGE.md) hold the rows as well, for 14 days on the FinData server.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import time
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from .. import jsonx

log = logging.getLogger(__name__)

KEEP_LAST = 5
KEEP_DAYS = 30
BATCH = 500
MAX_BATCHES = 20            # a night takes out at most 10,000 versions; the rest the next night (the job stays short)
FLAG = "learn_version_trim"
META_KEY = "learn:versions"
GZIP_LEVEL = 6

# the versions that are old: not current, not among the newest KEEP_LAST of their section, not the newest of their quarter, not written in the last
# KEEP_DAYS days. A version's time is its as_of: the data date it was written with (the nightly run re-stamps only current sections, so an old
# version keeps the date it was written on)
OLD_SQL = """
WITH v AS (
    SELECT doc_id, view, section_key, version, is_current, as_of,
           row_number() OVER (PARTITION BY doc_id, view, section_key ORDER BY version DESC) AS newest,
           row_number() OVER (PARTITION BY doc_id, view, section_key, date_trunc('quarter', as_of) ORDER BY version DESC) AS in_quarter
    FROM doc_section
)
SELECT doc_id, view, section_key, version FROM v
WHERE NOT is_current AND newest > $1 AND in_quarter > 1 AND as_of < now() - make_interval(days => $2)
ORDER BY doc_id, view, section_key, version
"""


def _when(v: Any) -> Any:
    return v.isoformat() if isinstance(v, (date, datetime)) else v


async def measure(conn) -> Dict[str, Any]:
    """The table's size and how much of it is old (read-only)."""
    total = await conn.fetchrow(
        """SELECT count(*) AS rows, count(*) FILTER (WHERE is_current) AS current,
                  coalesce(sum(octet_length(body_html) + octet_length(answer_line) + octet_length(blocks::text)), 0) AS text_bytes
           FROM doc_section""")
    old = await conn.fetch(OLD_SQL, KEEP_LAST, KEEP_DAYS)
    old_bytes = 0
    if old:
        old_bytes = int(await conn.fetchval(
            """SELECT coalesce(sum(octet_length(s.body_html) + octet_length(s.answer_line) + octet_length(s.blocks::text)), 0)
               FROM doc_section s JOIN unnest($1::text[], $2::text[], $3::text[], $4::int[]) AS k(doc_id, view, section_key, version)
                 USING (doc_id, view, section_key, version)""",
            [r["doc_id"] for r in old], [r["view"] for r in old], [r["section_key"] for r in old], [r["version"] for r in old]) or 0)
    table = await conn.fetchval("SELECT pg_total_relation_size('doc_section')")
    archive = await conn.fetchrow("SELECT count(*) AS batches, coalesce(sum(rows), 0) AS rows, coalesce(sum(octet_length(body_gz)), 0) AS bytes "
                                  "FROM doc_section_archive WHERE restored_at IS NULL")
    return {"rows": int(total["rows"]), "current": int(total["current"]), "older": int(total["rows"]) - int(total["current"]),
            "text_bytes": int(total["text_bytes"]), "table_bytes": int(table or 0), "old_rows": len(old), "old_text_bytes": old_bytes,
            "archive": {"batches": int(archive["batches"]), "rows": int(archive["rows"]), "bytes": int(archive["bytes"])},
            "keep": {"last": KEEP_LAST, "per_quarter": 1, "days": KEEP_DAYS}, "measured_at": datetime.now(timezone.utc).isoformat()}


JSON_COLS = ("blocks", "sources")


def _value(col: str, v: Any) -> Any:
    if col in JSON_COLS and isinstance(v, (str, bytes)):
        return json.loads(v)            # a jsonb column read as text: kept as the JSON it holds
    return _when(v)


def pack_rows(rows: List[Dict[str, Any]]) -> Tuple[bytes, str]:
    """NDJSON of the rows (sorted keys, one row a line; the jsonb columns as JSON) and its SHA-256."""
    raw = b"".join(jsonx.dumps({k: _value(k, v) for k, v in sorted(r.items())}) + b"\n" for r in rows)
    return raw, hashlib.sha256(raw).hexdigest()


async def _archive_batch(conn, keys: List[Tuple[str, str, str, int]]) -> Dict[str, Any]:
    """Copy one batch, check the copy, then remove exactly those rows; all in one transaction. Raises on any mismatch (nothing removed)."""
    cols = ([k[0] for k in keys], [k[1] for k in keys], [k[2] for k in keys], [k[3] for k in keys])
    async with conn.transaction():
        rows = [dict(r) for r in await conn.fetch(
            """SELECT s.* FROM doc_section s JOIN unnest($1::text[], $2::text[], $3::text[], $4::int[]) AS k(doc_id, view, section_key, version)
                 USING (doc_id, view, section_key, version)
               WHERE NOT s.is_current ORDER BY s.doc_id, s.view, s.section_key, s.version FOR UPDATE OF s""", *cols)]
        if not rows:
            return {"rows": 0}
        raw, sha = pack_rows(rows)
        gz = gzip.compress(raw, GZIP_LEVEL, mtime=0)
        kept = [[r["doc_id"], r["view"], r["section_key"], r["version"]] for r in rows]
        aid = await conn.fetchval(
            "INSERT INTO doc_section_archive (rows, raw_bytes, sha256, body_gz, keys) VALUES ($1, $2, $3, $4, $5::jsonb) RETURNING id",
            len(rows), len(raw), sha, gz, json.dumps(kept))
        back = await conn.fetchrow("SELECT rows, sha256, body_gz FROM doc_section_archive WHERE id = $1", aid)
        again = gzip.decompress(bytes(back["body_gz"]))
        if hashlib.sha256(again).hexdigest() != sha or back["sha256"] != sha or again.count(b"\n") != len(rows) or back["rows"] != len(rows):
            raise RuntimeError(f"learn versions: archive {aid} does not match what was read; nothing removed")
        res = await conn.execute(
            """DELETE FROM doc_section s USING unnest($1::text[], $2::text[], $3::text[], $4::int[]) AS k(doc_id, view, section_key, version)
               WHERE s.doc_id = k.doc_id AND s.view = k.view AND s.section_key = k.section_key AND s.version = k.version AND NOT s.is_current""",
            [r["doc_id"] for r in rows], [r["view"] for r in rows], [r["section_key"] for r in rows], [r["version"] for r in rows])
        if int(res.split()[-1]) != len(rows):
            raise RuntimeError(f"learn versions: archive {aid} holds {len(rows)} rows but {res} were removed; rolled back")
        return {"archive_id": aid, "rows": len(rows), "raw_bytes": len(raw), "gz_bytes": len(gz), "sha256": sha}


async def trim(conn, max_batches: int = MAX_BATCHES) -> Dict[str, Any]:
    """Take the old versions out, copied first; at most max_batches batches of BATCH rows."""
    old = [(r["doc_id"], r["view"], r["section_key"], r["version"]) for r in await conn.fetch(OLD_SQL, KEEP_LAST, KEEP_DAYS)]
    done: List[Dict[str, Any]] = []
    for i in range(0, min(len(old), BATCH * max_batches), BATCH):
        done.append(await _archive_batch(conn, old[i:i + BATCH]))
    return {"old": len(old), "batches": len(done), "rows": sum(d["rows"] for d in done),
            "raw_bytes": sum(d.get("raw_bytes", 0) for d in done), "gz_bytes": sum(d.get("gz_bytes", 0) for d in done),
            "archives": [d["archive_id"] for d in done if d.get("archive_id")]}


def _row_value(col: str, v: Any) -> Any:
    if v is None:
        return None
    if col in ("as_of", "reviewed_at") and isinstance(v, str):
        return datetime.fromisoformat(v)
    if col in JSON_COLS and not isinstance(v, str):
        return json.dumps(v)
    return v


async def restore(conn, archive_id: int) -> Dict[str, Any]:
    """Write one archived batch back into doc_section (as not current; a row already there is left alone)."""
    a = await conn.fetchrow("SELECT rows, sha256, body_gz, restored_at FROM doc_section_archive WHERE id = $1", archive_id)
    if not a:
        raise LookupError(f"no archive {archive_id}")
    raw = gzip.decompress(bytes(a["body_gz"]))
    if hashlib.sha256(raw).hexdigest() != a["sha256"]:
        raise RuntimeError(f"archive {archive_id}: its SHA-256 does not match; nothing written")
    cols = [r["column_name"] for r in await conn.fetch(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'doc_section' AND table_schema = current_schema() ORDER BY ordinal_position")]
    written = 0
    async with conn.transaction():
        for line in raw.splitlines():
            r = json.loads(line)
            r["is_current"] = False
            use = [c for c in cols if c in r]
            casts = [f"${i + 1}::jsonb" if c in JSON_COLS else f"${i + 1}" for i, c in enumerate(use)]
            res = await conn.execute(
                f"INSERT INTO doc_section ({', '.join(use)}) VALUES ({', '.join(casts)}) ON CONFLICT (doc_id, view, section_key, version) DO NOTHING",  # nosec B608 - the table's own column names
                *[_row_value(c, r[c]) for c in use])
            written += int(res.split()[-1])
        await conn.execute("UPDATE doc_section_archive SET restored_at = now() WHERE id = $1", archive_id)
    return {"archive_id": archive_id, "rows": a["rows"], "written": written}


async def switch_on(conn) -> bool:
    try:
        return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
    except Exception:
        return False


async def nightly(pool) -> Dict[str, Any]:
    """The learn-docs run's last step: measure, and trim while the switch is on. Never raises (the docs are already written)."""
    started = time.monotonic()
    try:
        async with pool.acquire() as conn:
            on = await switch_on(conn)
            out: Dict[str, Any] = {"switch": on}
            if on:
                out["trimmed"] = await trim(conn)
            out.update(await measure(conn))
            out["seconds"] = round(time.monotonic() - started, 2)
            await conn.execute("""INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now())
                                  ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body, updated_at = now()""", META_KEY, jsonx.dumps(out).decode())
        log.info("learn versions: %s", {k: v for k, v in out.items() if k != "archive"})
        return out
    except Exception as exc:
        log.exception("learn versions: not measured or trimmed")
        return {"error": type(exc).__name__}
