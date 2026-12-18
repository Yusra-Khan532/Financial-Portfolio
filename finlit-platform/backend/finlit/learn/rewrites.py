"""Task #838 (FinLit AI plan C3): rewrites on results season. "Flagged sections rewritten (by a model in batch or in a session), audited, then
published; failing text is held, never shown."

  queue()     every Full report the nightly facts flagged (doc_facts.moved, C1) whose affected sections have no published rewrite since then; the
              sections a kind of move touches are SECTIONS_FOR (a new quarter: the highlights, the latest quarter, peers, profitability, the company
              snapshots and what to watch next)
  brief()     what a writer needs for one doc: what moved, tonight's facts, each affected section's current text and the rules (docs/learn-deep/
              STANDARD.md; describe, never advise; every figure from the facts)
  submit()    one rewritten section: audited by code, then published, or held with its reasons. The audit:
                1. the site's own checks on the section (learn/checks.py: the one-line answer, no advice words, no unofficial link, no sample
                   values) after the site's cleaning (sanitize);
                2. figures: every figure in it is in tonight's facts (doc_facts.facts), in the report's fact file, or elsewhere in the report's
                   unflagged sections (scripts/deep_report_audit.py's own number rules: rounding allowed, years and small counts are labels);
                3. depth: its prose is at least DEPTH_SHARE of the section it replaces, and it keeps the section's tables (as many as before).
  overlay()   the published texts, laid over the pack's sections by the nightly learn-docs run (loader._write), which then runs the site's checks
              again: a text that would fail them there is held there too. Nothing held is ever shown.
By code; no outside model is called here (the writer is a session, or a batch model chosen by the team under NO-API.md).
"""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import jsonx
from . import checks, content, pack, sanitize, tree

DEPTH_SHARE = 0.6
# What each kind of move (nightfacts.moved's plain words) touches in a Full report.
SECTIONS_FOR: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("a new quarter", ("key", "quarter", "peer", "profit", "cos", "watch")),
    ("results restated", ("quarter", "peer", "profit", "cos")),
    ("the quarter's sums", ("key", "quarter", "profit")),
    ("companies counted", ("key", "overview", "meth")),
    ("the split", ("overview", "peer")),
)
RULES = ("Describe, never advise: no buy, sell, hold, target, 'best', multibagger or top pick (docs/learn-deep/STANDARD.md).",
         "Every figure must come from `facts` (tonight's, from FinLit's database) or the report's fact file; a figure found in neither is held.",
         "Keep the section's tables and at least 60% of its prose; keep its live marks (<span class=\"lv\" data-lv=...>) where prices are quoted.",
         "Name the quarter and the basis (net profit attributable to shareholders; continuing operations where a one-off is named in facts).",
         "Return {doc_id, view, section_key, lead, body_html, written_by, facts_digest} per section; failing text is held, never shown.")
_AUDIT = None


def _audit_mod():
    """scripts/deep_report_audit.py, the deep reports' own audit (its number rules are reused, not copied)."""
    global _AUDIT
    if _AUDIT is None:
        path = Path(__file__).resolve().parents[2] / "scripts" / "deep_report_audit.py"
        spec = importlib.util.spec_from_file_location("deep_report_audit", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"the deep report audit was not found at {path}")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)            # nosec B102: the repository's own script, loaded from its fixed path
        _AUDIT = mod
    return _AUDIT


def sections_for(moved: Iterable[str], have: Iterable[str]) -> List[str]:
    """The section keys a doc's moves touch, in the doc's own order, limited to the sections it has."""
    want = set()
    for line in moved or []:
        for kind, keys in SECTIONS_FOR:
            if str(line).startswith(kind):
                want.update(keys)
    return [k for k in have if k in want]


def _loads(v: Any) -> Any:
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else v


def report(doc_id: str, view: str = "full") -> Optional[Dict[str, Any]]:
    return content.stored(doc_id, view)


def fact_file(doc_id: str, view: str = "full") -> Any:
    """The report's own fact file (docs/learn-deep/facts/...), when it can be read (it is in the repository, not in the server's image)."""
    raw = pack.doc(doc_id, view) or {}
    rel = raw.get("facts")
    if not rel:
        return None
    for base in (Path(__file__).resolve().parents[4], Path(__file__).resolve().parents[3]):
        p = base / rel
        if p.is_file():
            try:
                return json.loads(p.read_text())
            except ValueError:
                return None
    return None


async def queue(conn) -> List[Dict[str, Any]]:
    """The flagged Full reports and the sections still to rewrite, the most recently moved first."""
    rows = await conn.fetch("SELECT doc_id, moved, moved_at, digest FROM doc_facts WHERE moved_at IS NOT NULL ORDER BY moved_at DESC")
    done = {(r["doc_id"], r["section_key"]): r["published_at"] for r in await conn.fetch(
        "SELECT doc_id, section_key, published_at FROM doc_rewrite WHERE status = 'published' AND view = 'full'")}
    out = []
    for r in rows:
        doc = report(r["doc_id"])
        if not doc:
            continue
        keys = sections_for(_loads(r["moved"]) or [], [s["key"] for s in doc["sections"]])
        left = [k for k in keys if not (done.get((r["doc_id"], k)) and done[(r["doc_id"], k)] >= r["moved_at"])]
        if left:
            out.append({"docId": r["doc_id"], "movedAt": r["moved_at"].isoformat(), "moved": _loads(r["moved"]), "sections": left,
                        "factsDigest": r["digest"]})
    return out


async def brief(conn, doc_id: str) -> Optional[Dict[str, Any]]:
    """Everything a writer needs to rewrite one doc's flagged sections."""
    r = await conn.fetchrow("SELECT moved, moved_at, digest, facts, as_of FROM doc_facts WHERE doc_id = $1", doc_id)
    doc = report(doc_id)
    if not r or not doc:
        return None
    keys = sections_for(_loads(r["moved"]) or [], [s["key"] for s in doc["sections"]])
    published = {x["section_key"]: x for x in await conn.fetch(
        "SELECT section_key, lead, body_html FROM doc_rewrite WHERE doc_id = $1 AND view = 'full' AND status = 'published'", doc_id)}
    secs = []
    for s in doc["sections"]:
        if s["key"] in keys:
            cur = published.get(s["key"])
            secs.append({"key": s["key"], "title": s["title"], "lead": cur["lead"] if cur else s.get("lead") or "",
                         "body_html": cur["body_html"] if cur else s.get("body_html") or ""})
    return {"doc_id": doc_id, "view": "full", "title": doc["title"], "moved": _loads(r["moved"]), "moved_at": r["moved_at"].isoformat() if r["moved_at"] else None,
            "facts_digest": r["digest"], "as_of": r["as_of"].isoformat() if r["as_of"] else None, "facts": _loads(r["facts"]), "rules": list(RULES),
            "sections": secs}


def _tables(h: str) -> int:
    return len(re.findall(r"<table\b", h or "", re.I))


def audit(doc: Dict[str, Any], key: str, lead: str, body_html: str, facts: Any, file_facts: Any = None,
          flagged: Iterable[str] = ()) -> List[str]:
    """Why a rewritten section may not be published ([] when it may). `doc` is the report as published now."""
    a = _audit_mod()
    old = next((s for s in doc["sections"] if s["key"] == key), None)
    if old is None:
        return [f"the report has no section '{key}'"]
    clean = dict(old, lead=sanitize.clean(lead or ""), body_html=sanitize.clean(body_html or ""))
    out = [f"{i.level}: {i.what} [{i.rule}]" for i in checks.run_section(doc["doc_id"], clean) if i.level == "error"]
    # figures: tonight's facts, the fact file, and the report's sections that are not being rewritten (their figures did not move)
    known_from = [facts, file_facts] + [{"t": a.text_of((s.get("lead") or "") + " " + (s.get("body_html") or ""))}
                                         for s in doc["sections"] if s["key"] not in set(flagged) | {key}]
    probe = {"sections": [{"key": key, "lead": clean["lead"], "body_html": clean["body_html"]}]}
    out += a.audit_numbers(probe, known_from)
    words_old, words_new = a.prose_words(old.get("body_html") or ""), a.prose_words(clean["body_html"])
    if words_old and words_new < DEPTH_SHARE * words_old:
        out.append(f"depth: {words_new} words of prose against {words_old} before (at least {int(DEPTH_SHARE * 100)}% kept)")
    if _tables(clean["body_html"]) < _tables(old.get("body_html") or ""):
        out.append(f"depth: {_tables(clean['body_html'])} tables against {_tables(old.get('body_html') or '')} before")
    return out


async def submit(conn, doc_id: str, section_key: str, lead: str, body_html: str, written_by: str, view: str = "full",
                 facts_digest: Optional[str] = None) -> Dict[str, Any]:
    """Audits one rewritten section and publishes it, or holds it with its reasons. Returns {status, issues, id}."""
    doc = report(doc_id, view)
    row = await conn.fetchrow("SELECT facts, digest, moved FROM doc_facts WHERE doc_id = $1", doc_id)
    if not doc or not row:
        issues = ["no Full report or no nightly facts for this doc"]
    elif facts_digest and facts_digest != row["digest"]:
        issues = ["written against older facts: the night's facts changed since; ask for a new brief"]
    else:
        flagged = sections_for(_loads(row["moved"]) or [], [s["key"] for s in doc["sections"]])
        issues = audit(doc, section_key, lead, body_html, _loads(row["facts"]), fact_file(doc_id, view), flagged)
    status = "held" if issues else "published"
    async with conn.transaction():
        if status == "published":
            await conn.execute("UPDATE doc_rewrite SET status = 'superseded' WHERE doc_id = $1 AND view = $2 AND section_key = $3 AND status = 'published'",
                               doc_id, view, section_key)
        rid = await conn.fetchval(
            "INSERT INTO doc_rewrite (doc_id, view, section_key, lead, body_html, status, issues, facts_digest, written_by, published_at) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8, $9, CASE WHEN $6 = 'published' THEN now() END) RETURNING id",
            doc_id, view, section_key, lead or "", body_html, status, json.dumps(issues), row["digest"] if row else facts_digest, written_by[:120])
    return {"id": rid, "status": status, "issues": issues}


async def overlay(conn) -> Dict[Tuple[str, str], Dict[str, Dict[str, str]]]:
    """{(doc_id, view): {section_key: {lead, body_html}}} of every published rewrite, for the loader."""
    out: Dict[Tuple[str, str], Dict[str, Dict[str, str]]] = {}
    try:
        rows = await conn.fetch("SELECT doc_id, view, section_key, lead, body_html FROM doc_rewrite WHERE status = 'published'")
    except Exception:            # before migration 311 runs (a website starting ahead of the migrate step): nothing to lay over
        return out
    for r in rows:
        out.setdefault((r["doc_id"], r["view"]), {})[r["section_key"]] = {"lead": r["lead"], "body_html": r["body_html"]}
    return out


def apply(doc: Optional[Dict[str, Any]], texts: Optional[Dict[str, Dict[str, str]]]) -> Optional[Dict[str, Any]]:
    """The doc with its published rewrites laid over its sections (the site's checks then run on the result, as on any text)."""
    if not doc or not texts:
        return doc
    for s in doc["sections"]:
        t = texts.get(s["key"])
        if t:
            s["lead"] = t["lead"] or s.get("lead") or ""
            s["body_html"] = t["body_html"]
            s["rewritten"] = True
    return doc


async def listing(conn, limit: int = 200) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT id, doc_id, view, section_key, status, issues, written_by, created_at, published_at FROM doc_rewrite "
                            "ORDER BY id DESC LIMIT $1", limit)
    return [{"id": r["id"], "docId": r["doc_id"], "view": r["view"], "section": r["section_key"], "status": r["status"], "issues": _loads(r["issues"]),
             "writtenBy": r["written_by"], "createdAt": r["created_at"].isoformat(),
             "publishedAt": r["published_at"].isoformat() if isinstance(r["published_at"], datetime) else None} for r in rows]


def known_docs() -> List[str]:
    return [d["doc_id"] for d in tree.doc_list() if d.get("full_report")]
