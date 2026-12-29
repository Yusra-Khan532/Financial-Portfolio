"""Task #845 (FinLit AI plan C4): "Since you last read" on every document, and "tell me when" for a topic, company or document.

Since you last read (since() / record_read()): each time a signed-in member opens a document, the version of every section they were shown is kept
(doc_read). The next time, the page names the sections whose text was rewritten since (their version is higher), the sections that are new, and
how many "What changed" lines were published since. A live section's figures move every night without a new version, so it is never called
rewritten for that.

Tell me when (run(), the nightly `learn-tell-me` job, after the learn-docs run):
  - a document the member follows (doc_follow, the Follow button): a new published "What changed" line in it, or a section rewritten;
  - a company (learn_watch kind company): a new published line in any document that names it (its name without "Limited", or its symbol);
  - a topic (learn_watch kind topic, one to four words): a new published line in any document that has all its words.
One bell item a member a night ("Learn: 3 updates on what you follow"), its text naming what matched, linking to the first document. Each line and
each rewrite is told once (learn_tell_state: the last line read, and each document's section-version signature). The first run only takes its
bearings: it tells nothing that happened before it. By code; describes; never advises.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .sanitize import glue

MAX_WATCHES = 30              # company and topic watches a member may keep
TOPIC_WORDS = 4
_STRIP = re.compile(r"\s*(?:\(india\)|\blimited\b|\bltd\b\.?|\bprivate\b|\bpvt\b\.?)\s*", re.I)


def _plain(h: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", glue(h)))).strip()


def short_name(name: str) -> str:
    """'Tata Motors Limited' -> 'Tata Motors': the name as an update writes it."""
    return re.sub(r"\s+", " ", _STRIP.sub(" ", name or "")).strip(" ,.")


def topic_words(topic: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9&]+", (topic or "").lower()) if len(w) > 1][:TOPIC_WORDS]


def mentions_company(text: str, symbol: str, name: str) -> bool:
    t = text or ""
    nm = short_name(name)
    if nm and len(nm) >= 3 and re.search(r"(?<![A-Za-z0-9])" + re.escape(nm) + r"(?![A-Za-z0-9])", t, re.I):
        return True
    return bool(symbol) and len(symbol) >= 3 and re.search(r"(?<![A-Za-z0-9])" + re.escape(symbol.upper()) + r"(?![A-Za-z0-9])", t) is not None


def mentions_topic(text: str, words: Sequence[str]) -> bool:
    low = (text or "").lower()
    stems = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in words]   # "collections" matches "collection" and back
    return bool(words) and all(re.search(r"(?<![a-z0-9])" + re.escape(w) + r"s?(?![a-z0-9])", low) for w in stems)


# ------------------------------------------------------------------------------------------------ since you last read
async def versions(conn, doc_id: str, view: str) -> Dict[str, int]:
    return {r["section_key"]: r["version"] for r in await conn.fetch(
        "SELECT section_key, version FROM doc_section WHERE doc_id = $1 AND view = $2 AND is_current", doc_id, view)}


async def since(conn, member_id: Optional[str], doc_id: str, view: str, titles: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """What changed in this document since the member last read it, or None (first read, or signed out)."""
    if not member_id:
        return None
    prev = await conn.fetchrow("SELECT versions, read_at FROM doc_read WHERE member_id = $1 AND doc_id = $2 AND view = $3", member_id, doc_id, view)
    if not prev:
        return None
    old = json.loads(prev["versions"]) if isinstance(prev["versions"], str) else prev["versions"]
    cur = await versions(conn, doc_id, view)
    rewritten = [k for k, v in cur.items() if k in old and v > int(old[k])]
    added = [k for k in cur if k not in old]
    lines = await conn.fetchval("SELECT count(*) FROM doc_change WHERE doc_id = $1 AND NOT held AND published_at > $2", doc_id, prev["read_at"])
    order = list(titles)
    pick = lambda ks: [{"key": k, "title": titles.get(k, k)} for k in sorted(ks, key=lambda k: order.index(k) if k in order else 999)]   # noqa: E731
    return {"last_read": prev["read_at"].isoformat(), "rewritten": pick(rewritten), "added": pick(added), "changes": int(lines or 0)}


async def record_read(conn, member_id: str, doc_id: str, view: str) -> None:
    cur = await versions(conn, doc_id, view)
    await conn.execute("INSERT INTO doc_read (member_id, doc_id, view, versions, read_at) VALUES ($1, $2, $3, $4::jsonb, now()) "
                       "ON CONFLICT (member_id, doc_id, view) DO UPDATE SET versions = EXCLUDED.versions, read_at = now()",
                       member_id, doc_id, view, json.dumps(cur))


# ------------------------------------------------------------------------------------------------ tell me when
async def watches(conn, member_id: str) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT id, kind, value, label, created_at FROM learn_watch WHERE member_id = $1 ORDER BY created_at", member_id)
    return [{"id": r["id"], "kind": r["kind"], "value": r["value"], "label": r["label"], "createdAt": r["created_at"].isoformat()} for r in rows]


async def add_watch(conn, member_id: str, kind: str, value: str) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """(the watch, None) or (None, why not)."""
    if await conn.fetchval("SELECT count(*) FROM learn_watch WHERE member_id = $1", member_id) >= MAX_WATCHES:
        return None, f"At most {MAX_WATCHES} companies and topics; remove one first."
    if kind == "company":
        sym = value.strip().upper()
        name = await conn.fetchval("SELECT name FROM companies WHERE symbol = $1", sym)
        if not name:
            return None, "No listed company with that symbol."
        val, label = sym, short_name(name) or name
    else:
        words = topic_words(value)
        if not words:
            return None, "Type a topic of one to four words."
        val, label = " ".join(words), " ".join(value.split())[:60]
    row = await conn.fetchrow("INSERT INTO learn_watch (member_id, kind, value, label) VALUES ($1, $2, $3, $4) "
                              "ON CONFLICT (member_id, kind, value) DO UPDATE SET label = EXCLUDED.label RETURNING id, kind, value, label, created_at",
                              member_id, kind, val, label)
    return {"id": row["id"], "kind": row["kind"], "value": row["value"], "label": row["label"], "createdAt": row["created_at"].isoformat()}, None


def _sig(vs: Dict[str, int]) -> str:
    return hashlib.sha256(json.dumps(sorted(vs.items())).encode()).hexdigest()[:16]


async def _state(conn) -> Dict[str, str]:
    return {r["k"]: r["v"] for r in await conn.fetch("SELECT k, v FROM learn_tell_state")}


async def _put(conn, k: str, v: str) -> None:
    await conn.execute("INSERT INTO learn_tell_state (k, v) VALUES ($1, $2) ON CONFLICT (k) DO UPDATE SET v = EXCLUDED.v, updated_at = now()", k, v)


async def run(pool, max_lines: int = 5000) -> Dict[str, Any]:
    """The nightly job: tells each member, once, what changed in what they follow. Returns its counts."""
    out = {"lines": 0, "rewrittenDocs": 0, "members": 0, "told": 0, "first": False}
    async with pool.acquire() as conn:
        state = await _state(conn)
        sigs_now: Dict[str, str] = {}
        for r in await conn.fetch("SELECT doc_id, view, section_key, version FROM doc_section WHERE is_current"):
            sigs_now.setdefault(r["doc_id"], {})[f"{r['view']}:{r['section_key']}"] = r["version"]   # type: ignore[index]
        sigs = {d: _sig(v) for d, v in sigs_now.items()}           # type: ignore[arg-type]
        top = int(await conn.fetchval("SELECT coalesce(max(change_id), 0) FROM doc_change") or 0)
        if "cursor" not in state:                                   # the first run takes its bearings and tells nothing old
            async with conn.transaction():
                await _put(conn, "cursor", str(top))
                for d, s in sigs.items():
                    await _put(conn, f"sig:{d}", s)
            out["first"] = True
            return out
        cursor = int(state["cursor"])
        lines = [dict(r) for r in await conn.fetch(
            "SELECT c.change_id, c.doc_id, c.text_html, d.name, d.slug, d.canonical_slug FROM doc_change c JOIN doc d USING (doc_id) "
            "WHERE c.change_id > $1 AND NOT c.held AND c.published_at IS NOT NULL ORDER BY c.change_id LIMIT $2", cursor, max_lines)]
        out["lines"] = len(lines)
        rewritten = {d for d, s in sigs.items() if state.get(f"sig:{d}") not in (None, s)}
        out["rewrittenDocs"] = len(rewritten)
        names = {r["doc_id"]: (r["name"], r["canonical_slug"] or r["slug"]) for r in await conn.fetch(
            "SELECT doc_id, name, slug, canonical_slug FROM doc WHERE doc_id = ANY($1::text[])", list(rewritten | {x["doc_id"] for x in lines}))}
        follows = defaultdict(set)
        for r in await conn.fetch("SELECT member_id, doc_id FROM doc_follow"):
            follows[r["member_id"]].add(r["doc_id"])
        watch = defaultdict(list)
        cos = {}
        for r in await conn.fetch("SELECT member_id, kind, value, label FROM learn_watch"):
            watch[r["member_id"]].append(dict(r))
        syms = {w["value"] for ws in watch.values() for w in ws if w["kind"] == "company"}
        if syms:
            cos = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", list(syms))}
        plain = {x["change_id"]: _plain(x["text_html"]) for x in lines}
        # each distinct company and topic is matched against the night's lines once (not once per member who watches it)
        matched: Dict[Tuple[str, str], List[int]] = {}
        for kv in {(w["kind"], w["value"]) for ws in watch.values() for w in ws}:
            k, v = kv
            if k == "company":
                matched[kv] = [x["change_id"] for x in lines if mentions_company(plain[x["change_id"]], v, cos.get(v, v))]
            else:
                matched[kv] = [x["change_id"] for x in lines if mentions_topic(plain[x["change_id"]], v.split())]
        by_doc: Dict[str, List[int]] = defaultdict(list)
        for x in lines:
            by_doc[x["doc_id"]].append(x["change_id"])
        doc_of = {x["change_id"]: x["doc_id"] for x in lines}
        members = set(follows) | set(watch)
        for m in members:
            hits: Dict[str, int] = defaultdict(int)          # what matched -> how many
            ids: List[int] = []
            for d in follows.get(m, ()):
                if by_doc.get(d):
                    hits[names.get(d, (d, ""))[0]] += len(by_doc[d])
                    ids += by_doc[d]
            for w in watch.get(m, ()):
                got = matched.get((w["kind"], w["value"])) or []
                if got:
                    hits[w["label"] if w["kind"] == "company" else f"{w['label']} (topic)"] += len(got)
                    ids += got
            first_doc: Optional[str] = doc_of[min(ids)] if ids else None
            for d in sorted(rewritten & follows.get(m, set())):
                hits[f"{names.get(d, (d, ''))[0]} (sections rewritten)"] += 1
                first_doc = first_doc or d
            if not hits:
                continue
            n = sum(hits.values())
            body = " · ".join(f"{k}: {v}" for k, v in sorted(hits.items(), key=lambda kv: -kv[1])[:4])
            link = names.get(first_doc, ("", "/learn"))[1] if first_doc else "/learn"
            await conn.execute("INSERT INTO notifications (user_id, kind, title, body, link) VALUES ($1, 'learn', $2, $3, $4)",
                               m, f"Learn: {n} update{'s' if n != 1 else ''} on what you follow", body, link or "/learn")
            out["told"] += 1
        out["members"] = len(members)
        async with conn.transaction():
            # every line up to the newest is read when the batch was not cut at max_lines (a held line stays untold: it is never shown)
            await _put(conn, "cursor", str(lines[-1]["change_id"] if len(lines) >= max_lines else max(cursor, top)))
            for d, s in sigs.items():
                if state.get(f"sig:{d}") != s:
                    await _put(conn, f"sig:{d}", s)
    out["status"] = "ok"
    return out
