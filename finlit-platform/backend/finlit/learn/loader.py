"""Load the docs into the database: the publish step of spec 11 (steps 5 and 7) for the content this package holds.

sync(pool) runs after the migrations (Store.migrate) and whenever the package's data changes (content.content_hash). One transaction:
  1. every doc of the list (383: 12 + 22 + 59 + 197 tree docs, 41 economy, 7 index and 45 tool-guide docs) into `doc`; published (phase 1, every doc
     the Learn pack has written: all 383 in pack v44) docs are 'live', the rest 'draft';
  2. each published view's sections (590 views: the 373 Quick views, every page but the ten single-child sub-industries, and their 217 Full reports) into `doc_section`, run through the checks first: an error holds its section (or its Platinum block), a warning is
     kept for review; every issue goes to `check_result`. A section whose text changed gets a new version; the old one stays, not current;
  3. the dated "What changed" lines into `doc_change` (once each, by line_key), held when a line fails the checks;
  4. FinLit AI's chunks (`ai_chunk`, one per section) and pieces (`ai_piece`, the sections cut at their sub-headings: task #760), rebuilt in the
     same transaction with the page's version, so the page and the AI never disagree.
It never raises: a failure is logged and the site keeps the docs it had. The views are built, checked and written one at a time (task #723: the pack
holds 19 MB of text), so the sync never holds more than one doc's text at once.

Rework point 5: the nightly job `learn-docs` (command refresh-learn-docs, after the morning's Sector Pulse build) calls sync(force=True) with the
nightly data date, so the checks run again, FinLit AI's chunks carry the same date as the page, and every section that reads FinLit's data is
stamped with that night's date (doc_section.as_of).
"""
from __future__ import annotations

import asyncio
import copy
import logging
import os
from collections import Counter
from datetime import date, datetime, time, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple

from .. import jsonx
from . import checks, chunker, content, figures, groups, pack, templates, tree

log = logging.getLogger(__name__)

PACK_KEY = "learn:pack"      # flows_meta: the Learn pack the stored docs were last written from (task #723 follow-up)
RELEASES_KEY = "learn:releases"   # flows_meta: when each release (APP_VERSION) first reached the docs, to tell an older release from a newer one
ALLOW_OLDER_ENV = "LEARN_DOCS_ALLOW_OLDER_RELEASE"   # set to 1 (or `refresh-learn-docs --allow-older-release`) after a deliberate rollback: the older release writes the docs


def allow_older_release() -> bool:
    """The explicit rollback override (deploy/aws/README.md, Rollback): never automatic, only this environment flag or the worker option."""
    return (os.getenv(ALLOW_OLDER_ENV) or "").strip().lower() in ("1", "true", "yes")


def release() -> Optional[str]:
    """The commit this process was built from (the image's APP_VERSION), or None outside an image (tests, a hand run)."""
    v = (os.getenv("APP_VERSION") or "").strip()
    return None if v in ("", "unknown") else v


async def _older_than_writer(conn, me: Optional[str], writer: Optional[str]) -> bool:
    """True when this process's release first reached the docs before the release that last wrote them (22 Dec 2026, #910: the jobs container,
    still on the previous release while the website ran the new one, wrote the docs back from its own older deep reports once an hour; the team
    pack's number, the only guard, does not change when deep reports do). Each release's first sighting is recorded here, once; a process
    without a known release (tests, a hand run) is never held back. A deliberate rollback to a release seen before is held too, unless the
    explicit override is given (LEARN_DOCS_ALLOW_OLDER_RELEASE=1, or `refresh-learn-docs --allow-older-release`)."""
    if me is None:
        return False
    raw = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", RELEASES_KEY)
    seen: Dict[str, str] = (jsonx.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw)) if raw else {}
    if me not in seen:
        seen[me] = datetime.now(timezone.utc).isoformat(timespec="microseconds")
        await conn.execute("""INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now())
                              ON CONFLICT (key) DO UPDATE SET body = flows_meta.body || EXCLUDED.body, updated_at = now()""",
                           RELEASES_KEY, jsonx.dumps({me: seen[me]}).decode())
        raw = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", RELEASES_KEY)   # another process may have recorded it first
        seen = (jsonx.loads(raw) if isinstance(raw, (str, bytes)) else dict(raw)) if raw else seen
    return bool(writer and writer != me and writer in seen and seen[me] < seen[writer])


def pack_number(v: Any) -> Optional[int]:
    """'v44' -> 44; None when there is no pack or the name has no number."""
    digits = "".join(ch for ch in str(v or "") if ch.isdigit())
    return int(digits) if digits else None


async def _figures_for(conn, doc_id: str) -> Optional[Dict[str, Any]]:
    """A deep report's figures for tonight: worked out from the stored scores and kept (doc_figures); when they cannot be worked out, the ones
    kept last (None: the written figures stay). Never raises."""
    d = tree.by_id().get(doc_id) or {}
    g = groups.of(d)        # task #776: the doc's own group (a macro sector, sector, industry or basic industry), never its parent industry
    try:
        async with conn.transaction():          # a savepoint: a failed read never spoils the docs' own transaction
            figs = await figures.compute(conn, d.get("industry") or d.get("name") or "", g)
            if figs:
                await figures.store(conn, doc_id, groups.key(g), figs)
                return figs
    except Exception:
        log.exception("learn figures: %s not worked out; the ones kept last stay", doc_id)
    return await figures.read(conn, doc_id)


def checked(doc: Dict[str, Any]) -> Tuple[Dict[str, Any], List[checks.Issue]]:
    """The doc with its failing sections and blocks held, and the issues found."""
    issues = checks.run_doc(doc)
    bad = {i.key for i in issues if i.level == "error"}
    for s in doc["sections"]:
        if s["key"] in bad:
            s["held"] = True
        for b in s.get("blocks") or []:
            if f"{s['key']}/{b['id']}" in bad:
                b["held"] = True
    return doc, issues


def views(texts: Optional[Dict[Tuple[str, str], Dict[str, Dict[str, str]]]] = None) -> Iterator[Tuple[str, str, Dict[str, Any], List[checks.Issue]]]:
    """Every published view, built and checked one at a time. Task #838 (plan C3): `texts` are the published rewrites of results season
    (learn/rewrites.py), laid over the pack's sections before the checks, so a rewrite is checked here as any text is and held if it fails."""
    from . import rewrites
    for doc_id, view in content.every_view():
        doc, issues = checked(rewrites.apply(content.stored(doc_id, view), (texts or {}).get((doc_id, view))))
        yield doc_id, view, doc, issues


def change_rows() -> List[Dict[str, Any]]:
    rows = content.all_changes()
    for r in rows:
        errs = [i for i in checks.check_words("change", r["text_html"]) + checks.check_samples("change", r["text_html"]) + checks.check_links("change", r["text_html"])
                if i.level == "error"]
        r["held"] = bool(errs)
    return rows


def _layer(tpl: str, key: str) -> str:
    for s in templates.all_templates().get(tpl, {}).get("sections", []):
        if s["key"] == key:
            return s.get("layer") or "primer"
    return "primer"


def _same(row, s: Dict[str, Any], no: int) -> bool:
    return (row["section_no"] == no and row["title"] == s["title"] and row["access"] == s["access"] and row["answer_line"] == (s.get("lead") or "")
            and row["body_html"] == (s.get("body_html") or "") and jsonx.loads(row["blocks"]) == (s.get("blocks") or [])
            and row["writing"] == bool(s.get("writing")) and row["held"] == bool(s.get("held"))
            and list(row["live_block_ids"]) == ([s["live"]] if s.get("live") else []) and (row["short_title"] or None) == (s.get("short") or None))


def stamp_of(data_date: Optional[str]) -> datetime:
    """The as-of time stored with the sections and chunks: the nightly data date (its close, 15:30 IST = 10:00 UTC), else now."""
    try:
        return datetime.combine(date.fromisoformat(str(data_date)[:10]), time(10, 0), tzinfo=timezone.utc) if data_date else datetime.now(timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


WRITE_LOCK = 7660640   # task #766: the advisory lock one docs writer holds at a time (pg_advisory_xact_lock)


async def _write(conn, stamp: str, data_date: Optional[str] = None) -> Dict[str, int]:
    now = stamp_of(data_date)
    docs = tree.doc_list()
    slugs = Counter(d["slug"] for d in docs)
    dup = [s for s, n in slugs.items() if n > 1]
    if dup:
        raise ValueError(f"duplicate doc addresses: {dup[:5]}")        # spec 3: the loader stops on any duplicate address
    for d in docs:
        page = content.head(d["doc_id"], "quick")
        status = "live" if d.get("phase") == 1 else "draft"
        await conn.execute(
            """INSERT INTO doc (doc_id, family, template, level, code, name, slug, canonical_slug, parent_ids, has_full_report, order_driven, synonyms, phase,
                                status, title, eyebrow, sub, meta_html, group_name, refresh, publisher, classification_version, content_hash, updated_at)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$20,$21,$22,$23, now())
               ON CONFLICT (doc_id) DO UPDATE SET family = EXCLUDED.family, template = EXCLUDED.template, level = EXCLUDED.level, code = EXCLUDED.code,
                   name = EXCLUDED.name, slug = EXCLUDED.slug, canonical_slug = EXCLUDED.canonical_slug, parent_ids = EXCLUDED.parent_ids,
                   has_full_report = EXCLUDED.has_full_report, order_driven = EXCLUDED.order_driven, synonyms = EXCLUDED.synonyms, phase = EXCLUDED.phase,
                   status = EXCLUDED.status, title = EXCLUDED.title, eyebrow = EXCLUDED.eyebrow, sub = EXCLUDED.sub, meta_html = EXCLUDED.meta_html,
                   group_name = EXCLUDED.group_name, refresh = EXCLUDED.refresh, publisher = EXCLUDED.publisher,
                   classification_version = EXCLUDED.classification_version, content_hash = EXCLUDED.content_hash, updated_at = now()""",
            d["doc_id"], d["family"], d["template"], d["level"], d.get("code") or d["doc_id"], d["name"], d["slug"], d.get("canonical"),
            [d["parent_id"]] if d.get("parent_id") else [], bool(d.get("full_report")), bool(d.get("order_driven")), list(d.get("synonyms") or []),
            d.get("phase"), status, page.get("title") or d["name"], content.eyebrow(d, "quick"), page.get("sub"), page.get("meta"),
            content.GROUP_OF.get(d["doc_id"]) or d.get("group"), d.get("refresh"), d.get("publisher"), d.get("classification_version"), stamp)
    counts = {"docs": len(docs), "sections": 0, "new_versions": 0, "held": 0, "changes": 0, "chunks": 0, "pieces": 0}
    # task #723 follow-up: sanitizing and checking the pack's 590 views is about 11 s of pure CPU; done in a worker thread, so the process that loads
    # them (a new website container at start, or the nightly learn-docs job) keeps answering in the meantime instead of stalling for 11 s
    from . import rewrites
    texts = await rewrites.overlay(conn)          # task #838 (plan C3): the published rewrites, laid over their sections below
    counts["rewritten"] = sum(len(v) for v in texts.values())
    # task #766 (the team's comparison, point 7: the Banks Full report sent 15 of its 17 sections live): two processes writing the docs at once
    # (a new website container at start and the nightly job, or two containers while a release rolls out) could each take a section's current
    # row away, leaving it with none; and a section without a current row could never come back, since its next version was "1" again and that
    # row already existed (ON CONFLICT DO NOTHING). Now one writer at a time (a lock held to the end of this transaction), and the next version
    # is always past every version the section has ever had.
    await conn.execute("SELECT pg_advisory_xact_lock($1)", WRITE_LOCK)
    for doc_id, view, doc, issues in await asyncio.to_thread(views, texts):
        current = {r["section_key"]: r for r in await conn.fetch(
            "SELECT * FROM doc_section WHERE doc_id = $1 AND view = $2 AND is_current", doc_id, view)}
        latest = {r["section_key"]: r["v"] for r in await conn.fetch(
            "SELECT section_key, max(version) AS v FROM doc_section WHERE doc_id = $1 AND view = $2 GROUP BY section_key", doc_id, view)}
        keys = []
        for no, s in enumerate(doc["sections"], 1):
            keys.append(s["key"])
            counts["sections"] += 1
            counts["held"] += bool(s.get("held"))
            row = current.get(s["key"])
            if row and _same(row, s, no):
                continue
            version = max(latest.get(s["key"]) or 0, row["version"] if row else 0) + 1
            if row:
                await conn.execute("UPDATE doc_section SET is_current = false WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND is_current", doc_id, view, s["key"])
            await conn.execute(
                """INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, short_title, layer, access, answer_line, body_html, blocks,
                                            live_block_ids, lenses, as_of, sources, word_count, writing, held, is_current)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13,$14,$15,'[]'::jsonb,$16,$17,$18,true)
                   ON CONFLICT (doc_id, view, section_key, version) DO NOTHING""",
                doc_id, view, s["key"], version, no, s["title"], s.get("short"), s.get("layer") or _layer(doc["template"], s["key"]), s["access"],
                s.get("lead") or "", s.get("body_html") or "", jsonx.dumps(s.get("blocks") or []).decode(), [s["live"]] if s.get("live") else [],
                list(s.get("lenses") or []), now, len((s.get("body_html") or "").split()), bool(s.get("writing")), bool(s.get("held")))
            counts["new_versions"] += 1
        # a section the template no longer has stops being current
        await conn.execute("UPDATE doc_section SET is_current = false WHERE doc_id = $1 AND view = $2 AND is_current AND NOT (section_key = ANY($3::text[]))",
                           doc_id, view, keys)
        await conn.execute("DELETE FROM check_result WHERE doc_id = $1 AND view = $2 AND resolved_at IS NULL", doc_id, view)
        for i in issues:
            await conn.execute("INSERT INTO check_result (doc_id, view, section_key, level, rule, detail) VALUES ($1,$2,$3,$4,$5,$6)",
                               doc_id, view, i.key, i.level, i.rule or "", i.what)
        # task #764 (plan A5): a deep report's price-moved figures (marked in its text, learn/figures.py) are worked out from the stored scores and
        # kept in doc_figures; the stored sections above keep the marks, so a price move never makes a new version. FinLit AI's chunks and pieces
        # below are written from the text filled with the same figures the page shows.
        if figures.has_marks(doc):
            figs = await _figures_for(conn, doc_id)
            counts["figures"] = counts.get("figures", 0) + bool(figs)
            doc = figures.fill_doc(copy.deepcopy(doc), figs, (content.head(doc_id, view) or {}).get("as_of"))
        # FinLit AI's chunks: the same sections, the same version (spec 10.1)
        page_version = int(await conn.fetchval("SELECT coalesce(max(version), 1) FROM doc_section WHERE doc_id = $1 AND view = $2 AND is_current", doc_id, view))
        prefix = doc_id if view == "quick" else f"{doc_id}:full"
        await conn.execute("DELETE FROM ai_chunk WHERE doc_id = $1 AND view = $2", doc_id, view)
        rows = [(f"{prefix}#{c['section_key']}", doc_id, view, c["section_key"], c["access"], now, c["answer_line"], c["text"], c["table_rows"],
                 c["tokens_est"], page_version) for c in chunker.chunks(doc, now.isoformat()) if c["access"] in ("free", "paid")]
        if rows:
            await conn.executemany(
                """INSERT INTO ai_chunk (chunk_id, doc_id, view, section_key, access, as_of, answer_line, text, table_rows, sources, tokens_est, page_version)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,'[]'::jsonb,$10,$11)""", rows)
        counts["chunks"] += len(rows)
        # task #760 (plan B2): the same sections cut at their own sub-headings, for FinLit AI's search; same transaction, same page version
        await conn.execute("DELETE FROM ai_piece WHERE doc_id = $1 AND view = $2", doc_id, view)
        prows = [(f"{prefix}#{p['section_key']}~{p['piece_no']}", f"{prefix}#{p['section_key']}", doc_id, view, p["section_key"], p["piece_no"],
                  p["heading"], p["access"], now, p["text"], p["table_rows"], p["symbols"], p["tokens_est"], page_version,
                  f"{doc['title']} {p['section_title']} {p['heading']}", " ".join(p["table_rows"]),
                  chunker.embed_sha(chunker.embed_context(doc["title"], p["section_title"], p["heading"]), chunker.embed_text(p["text"], p["table_rows"])))
                 for p in chunker.pieces(doc, now.isoformat()) if p["access"] in ("free", "paid")]
        if prows:
            await conn.executemany(
                """INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, table_rows, symbols,
                                         tokens_est, page_version, embed_sha, tsv)
                   VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$17,
                           setweight(to_tsvector('english', $15), 'A') || setweight(to_tsvector('english', $10), 'B')
                           || setweight(to_tsvector('english', $16), 'C'))""", prows)
        counts["pieces"] = counts.get("pieces", 0) + len(prows)
    # the sections that read FinLit's data carry the night's data date, written or not this time (rework point 5)
    await conn.execute("UPDATE doc_section SET as_of = $1 WHERE is_current AND cardinality(live_block_ids) > 0 AND as_of IS DISTINCT FROM $1", now)
    for r in change_rows():
        res = await conn.execute(
            """INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at)
               VALUES ($1,$2,$3,$4,$5,$6::jsonb,$7,$8, CASE WHEN $7 THEN NULL ELSE now() END)
               ON CONFLICT (doc_id, line_key) DO UPDATE SET held = EXCLUDED.held, importance = EXCLUDED.importance, text_html = EXCLUDED.text_html""",
            r["doc_id"], r["happened_on"], r["text_html"], r["kind"], r["importance"], jsonx.dumps(r["source"]).decode(), r["held"], r["line_key"])
        counts["changes"] += res.endswith("1")
    # a line found wrong and rewritten in the pack (content.RETIRED_LINES) is held, not deleted, so neither the page nor the hub feed shows it
    for doc_id, key in content.RETIRED_LINES:
        res = await conn.execute("UPDATE doc_change SET held = true WHERE doc_id = $1 AND line_key = $2 AND NOT held", doc_id, key)
        counts["retired"] = counts.get("retired", 0) + int(res.split()[-1])
    return counts


async def sync(pool, force: bool = False, data_date: Optional[str] = None, allow_older: bool = False) -> Dict[str, Any]:
    """Write the docs when the package's content changed (or `force`), stamped with `data_date` (the nightly data date) when given. Never raises."""
    try:
        try:                                    # task #862: the published pipeline reports, laid over the repo seed before anything is written
            from .autowrite import store as auto_store
            async with pool.acquire() as conn:
                pack.set_overlay(await auto_store.published(conn))
        except Exception:                       # noqa: BLE001 - the seed alone, as before
            log.exception("learn docs: the pipeline's published reports could not be read; the repo seed alone is written")
        stamp = content.content_hash()
        if not data_date:
            # task #723 follow-up: a start-up sync (a new website or job process) stamps the live sections with the board's data date, not the
            # clock; stamping "now" made the learn-docs probe see a date that is not the board's and run the job again after every release
            from . import live
            data_date = live.data_date()
        mine = pack_number(pack.version())
        async with pool.acquire() as conn:
            # task #723 follow-up: while a release rolls out, the website and the job processes run different code against one database. A process
            # whose Learn pack is older than the one already written leaves the docs alone (seen live 14 Dec 2026: the old job code wrote the 52
            # index and tool-guide docs back to draft, so they answered "no doc at this address"). The same or a newer pack writes as before.
            held = await conn.fetchval("SELECT body->>'pack' FROM flows_meta WHERE key = $1", PACK_KEY)
            if held is not None and mine is not None and pack_number(held) is not None and pack_number(held) > mine:
                log.info("learn docs: pack %s already written; this process holds the older pack %s and leaves them alone", held, pack.version())
                return {"skipped": True, "newer_pack": held}
            writer = await conn.fetchval("SELECT body->>'writer' FROM flows_meta WHERE key = $1", PACK_KEY)
            me = release()
            if await _older_than_writer(conn, me, writer):
                if allow_older or allow_older_release():
                    log.warning("learn docs: release %s wrote them last; this process runs the older release %s and writes them anyway "
                                "(the explicit rollback override)", writer, me)
                else:
                    log.info("learn docs: release %s already wrote them; this process runs the older release %s and leaves them alone", writer, me)
                    return {"skipped": True, "newer_release": writer}
            if not force:
                have = await conn.fetchval("SELECT count(*) FROM doc WHERE content_hash = $1", stamp)
                if have == len(tree.doc_list()):
                    return {"skipped": True}
            async with conn.transaction():
                counts = await _write(conn, stamp, data_date)
                if pack.version():
                    await conn.execute("""INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now())
                                          ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body, updated_at = now()""",
                                       PACK_KEY, jsonx.dumps({"pack": pack.version(), "content_hash": stamp, "writer": me}).decode())
        log.info("learn docs loaded: %s", counts)
        return counts
    except Exception:
        log.exception("learn docs: load failed; the docs already stored stay as they were")
        return {"error": True}


# ------------------------------------------------------------------------------------------------ the nightly job (rework point 5)
async def stamped(pool) -> Optional[date]:
    """The data date the docs' live sections were last stamped with (doc_section.as_of), or None."""
    async with pool.acquire() as conn:
        v = await conn.fetchval("SELECT max(as_of) FROM doc_section WHERE is_current AND cardinality(live_block_ids) > 0")
    return v.astimezone(timezone.utc).date() if v else None


async def has_work(store) -> Optional[bool]:
    """The probe of `learn-docs`: the nightly Sector Pulse build holds a session the docs are not stamped with yet. None when it cannot tell."""
    from . import live
    want = live.data_date()
    if not want:
        return None
    try:
        return await stamped(store.pool) != date.fromisoformat(want)
    except Exception:
        log.exception("learn docs probe")
        return None


async def nightly(store, allow_older: bool = False) -> Dict[str, Any]:
    """`refresh-learn-docs`: the docs written again with the nightly data date (checks, versions, FinLit AI's chunks, the live sections' as-of)."""
    from . import live
    data_date = live.data_date()
    counts = await sync(store.pool, force=True, data_date=data_date, allow_older=allow_older)
    from ..hotcache import bump_version          # task #728: the website's kept hub is built again on the next visit (never raises)
    await bump_version(store, "learn")
    if counts.get("error"):
        return {"status": "failed", "error": "the docs could not be written; the stored docs stay as they were", "data_date": data_date}
    from . import versions                       # task #764 (plan A5): old section versions measured, and taken out (copied first) while switched on
    kept = await versions.nightly(store.pool)
    from . import nightfacts                     # task #802 (plan C1): every Full report's facts from the database; a doc whose written figures moved is flagged
    try:
        facts = await nightfacts.run(store.pool)
    except Exception:                            # never stops the docs' own run
        log.exception("nightly facts not worked out")
        facts = {"error": "not worked out"}
    return {"status": "ok", "data_date": data_date, **counts, "facts": facts,
            "versions": {k: kept.get(k) for k in ("switch", "rows", "older", "old_rows", "table_bytes", "trimmed", "error") if k in kept}}
