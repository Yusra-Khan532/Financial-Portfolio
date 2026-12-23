"""Task #862 (A3-auto, step c): a report the pipeline wrote, checked again on the server, kept as a version, and published only when it may be.

    await receive(conn, doc_id, facts, prose, mode, model=..., prompt_version=..., run_id=...)
        rebuilds the code-filled report from the same fact file, checks every slot again (Registry.check and the brief's own checks: only the
        slot's handles, each company's figure in a sentence about it, the direction words), runs the whole deep report audit, and keeps a new
        version: 'written' when every slot passed and the audit passes, else 'held' with the reasons. It is published (Learn serves it in place
        of the repo seed) only when it is written, its mode is not 'shadow' and the switch `deep_auto_publish` is on.
    await published(conn)    {doc_id: report}: what the nightly learn-docs run lays over the repo seed (pack.set_overlay)
    await summary(conn)      the Console panel: the queue, each doc's latest version and status (held with its reasons), the shadow scores

Nothing is ever removed here: a newer published version marks the older one 'superseded'. The repo's data/deep files stay the seed, and the
pipeline never commits to the repo (docs/finlit-ai/A3-AUTO.md, point 5).
"""
from __future__ import annotations

import hashlib
import html
import json
import logging
import re
from typing import Any, Dict, List, Optional

from ... import jsonx
from .. import pack, tree
from . import audit as audit_mod
from . import brief, handles, queue, sections

log = logging.getLogger(__name__)

FLAG = "deep_auto_publish"
# the 90-day guard (the coordinator, 20 Dec 2026, from the public comparison: 52 reports there were past 90 days): a published pipeline report is
# queued for its rewrite once REWRITE_DAYS old, so with a weekly pass it is never older than MAX_DAYS; any report past MAX_DAYS is flagged
REWRITE_DAYS = 75
MAX_DAYS = 90
MODES = ("shadow", "new", "rewrite")


def _sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


QUICK_MINUTES = (8, 12)          # task #890: every deep report's Quick view reads in about ten minutes (tests/test_report_quickview_890.py)


def quick_minutes(doc_id: str, report: Dict[str, Any]) -> int:
    """The minutes the report's Quick view reads in, as the page builds it (learn/quickview.compose over the Full report, with the Quick view's
    live blocks) and counts it (api.reading)."""
    from .. import api as learn_api, quickview          # here, not at the top: learn.api imports the loader, which imports this module
    live = set(quickview.LIVE_FIRST) | set(quickview.LIVE_AFTER) | set(quickview.LIVE_LAST)
    full = [dict(s, live=None) for s in report.get("sections") or []]
    quick = [dict(s, live=("x" if s["key"] in live else None)) for s in (pack.doc(doc_id, "quick") or {}).get("sections") or []]
    return learn_api.reading(quickview.compose(full, quick, "/x?view=full"))["minutes"]


def build(doc_id: str, facts: Dict[str, Any], prose: Dict[str, str]) -> Dict[str, Any]:
    """The report from a fact file and the writer's prose, checked: {"report", "held", "errors", "warns", "stats", "status"}. Pure (no database)."""
    node = tree.by_id().get(doc_id) or {}
    reg = handles.Registry(facts)
    level = (facts.get("group") or {}).get("level") or node.get("level")
    rep = sections.skeleton(facts, reg, doc_id=doc_id, level=level if level in sections.WORD else None, title=node.get("name"),
                            path=node.get("slug") or facts.get("path"))
    briefs = {b["id"]: b for b in brief.doc_brief(rep, reg, facts)["slots"]}
    report, held = sections.assemble(rep, reg, prose, check=brief.server_check(briefs))
    key = next((s for s in report["sections"] if s["key"] == "key"), None)
    report["sub"] = html.unescape(re.sub(r"<[^>]+>", "", key["lead"])) if key and key.get("lead") else ""
    errors, warns, stats = audit_mod.run_doc(report, facts)
    if queue.redirected(doc_id):                     # a single-child sub whose page redirects: never published, the industry's report is
        held["redirect"] = [f"its page redirects to its industry ({queue.redirected(doc_id)}); the industry's report is written instead"]
    qmin = quick_minutes(doc_id, report)
    if not QUICK_MINUTES[0] <= qmin <= QUICK_MINUTES[1]:
        held["quickview"] = [f"the Quick view reads in {qmin} minutes, not {QUICK_MINUTES[0]} to {QUICK_MINUTES[1]}"]
    stats.update(slots=len(rep.slots()), held=len(held), quick_minutes=qmin)
    return {"report": report, "held": held, "errors": errors, "warns": warns, "stats": stats,
            "status": "written" if not held and not errors else "held"}


async def switch_on(conn) -> bool:
    try:
        return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
    except Exception:          # noqa: BLE001 - no table (a fresh test database): off
        return False


async def receive(conn, doc_id: str, facts: Dict[str, Any], prose: Dict[str, str], mode: str, model: Optional[str] = None,
                  prompt_version: Optional[str] = None, run_id: Optional[str] = None) -> Dict[str, Any]:
    if mode not in MODES:
        raise ValueError(f"mode {mode!r}")
    got = build(doc_id, facts, prose or {})
    publish = got["status"] == "written" and mode != "shadow" and await switch_on(conn)
    async with conn.transaction():
        version = int(await conn.fetchval("SELECT COALESCE(max(version), 0) + 1 FROM deep_auto_doc WHERE doc_id = $1", doc_id))
        status = "published" if publish else got["status"]
        if publish:
            await conn.execute("UPDATE deep_auto_doc SET status = 'superseded' WHERE doc_id = $1 AND status = 'published'", doc_id)
        audit = {"errors": got["errors"][:200], "warns": got["warns"][:100], "stats": got["stats"]}
        await conn.execute(
            """INSERT INTO deep_auto_doc (doc_id, version, mode, status, facts, prose, report, held, audit, scores, facts_as_of, model,
                                          prompt_version, run_id, sha256, published_at)
               VALUES ($1, $2, $3, $4, $5::jsonb, $6::jsonb, $7::jsonb, $8::jsonb, $9::jsonb, $10::jsonb, $11::date, $12, $13, $14, $15,
                       CASE WHEN $4 = 'published' THEN now() END)""",
            doc_id, version, mode, status, _j(facts), _j(prose or {}), _j(got["report"]), _j(got["held"]),
            _j(audit), _j(scores_of(got)), _day(facts.get("as_of")), model, prompt_version, run_id, _sha(got["report"]))
    log.info("deep-auto %s v%d: %s (%d held, %d audit errors)", doc_id, version, status, len(got["held"]), len(got["errors"]))
    return {"doc_id": doc_id, "version": version, "status": status, "held": len(got["held"]), "errors": len(got["errors"])}


def _j(obj: Any) -> str:
    return jsonx.dumps(obj).decode()


def _day(v: Any) -> Any:
    from datetime import date
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def scores_of(got: Dict[str, Any]) -> Dict[str, Any]:
    """The shadow scores of one version (point 8): the audit passes, untraced figures (must be 0), aspects covered, words, slots held."""
    st = got["stats"]
    return {"audit_pass": not got["errors"], "audit_errors": len(got["errors"]), "untraced": st.get("untraced", 0),
            "aspects": f"{st.get('aspects_covered')} of {st.get('aspects_applicable')}", "coverage_pct": st.get("coverage_pct"),
            "prose_words": st.get("prose_words"), "tables": st.get("tables"), "slots": st.get("slots"), "held": st.get("held")}


async def published(conn) -> Dict[str, Dict[str, Any]]:
    """{doc_id: report} of every published version (the nightly learn-docs run lays them over the repo seed)."""
    try:
        rows = await conn.fetch("SELECT doc_id, report FROM deep_auto_doc WHERE status = 'published'")
    except Exception:          # noqa: BLE001 - before migration 322: nothing published
        return {}
    return {r["doc_id"]: jsonx.loads(r["report"]) if isinstance(r["report"], (str, bytes)) else r["report"] for r in rows}


async def summary(conn, limit: int = 40) -> Dict[str, Any]:
    """What Console > FinLit AI shows: the switch, the queue (first `limit`), each doc's latest version, and the shadow scores."""
    rows = await conn.fetch(
        """SELECT DISTINCT ON (doc_id) doc_id, version, mode, status, held, scores, model, written_at, published_at
           FROM deep_auto_doc ORDER BY doc_id, version DESC""")
    docs = []
    for r in rows:
        held = jsonx.loads(r["held"]) if isinstance(r["held"], (str, bytes)) else (r["held"] or {})
        scores = jsonx.loads(r["scores"]) if isinstance(r["scores"], (str, bytes)) else (r["scores"] or {})
        docs.append({"docId": r["doc_id"], "version": r["version"], "mode": r["mode"], "status": r["status"], "scores": scores,
                     "held": [{"slot": k, "why": v[:3]} for k, v in list(held.items())[:12]], "model": r["model"],
                     "writtenAt": r["written_at"].isoformat() if r["written_at"] else None,
                     "publishedAt": r["published_at"].isoformat() if r["published_at"] else None})
    pub = [d["docId"] for d in docs if d["status"] == "published"]
    q = queue.queue(published=pub)
    shadow = [d for d in docs if d["mode"] == "shadow"]
    n = len(shadow)
    shadow_scores = {"docs": n, "audit_pass": sum(1 for d in shadow if d["scores"].get("audit_pass")),
                     "untraced": sum(int(d["scores"].get("untraced") or 0) for d in shadow),
                     "held_slots": sum(int(d["scores"].get("held") or 0) for d in shadow),
                     "slots": sum(int(d["scores"].get("slots") or 0) for d in shadow)}
    due = await due_rewrites(conn)
    from datetime import date
    from .. import pack
    seed_late = []                       # a session's report on main past MAX_DAYS: its session rewrites it (the pipeline never does)
    for d in pack.deep_ids():
        if d in pack.OVERLAY:
            continue
        a = _day((pack.doc(d, "full") or {}).get("as_of"))
        if a and (date.today() - a).days > MAX_DAYS:
            seed_late.append({"doc_id": d, "as_of": a.isoformat(), "age_days": (date.today() - a).days})
    return {"switch": await switch_on(conn), "queue": {"total": len(q), "next": q[:limit], "sessionRanks": dict(queue.SESSION_RANKS),
                      "sessionHolds": [{"session": w, "queue": qu, "first": lo, "last": hi, "left": list(left)} for w, qu, lo, hi, left in queue.SESSION_HOLDS]},
            "rewrites": {"due": due, "late": [d for d in due if d["late"]], "rewriteDays": REWRITE_DAYS, "maxDays": MAX_DAYS,
                         "sessionReportsLate": seed_late},
            "docs": sorted(docs, key=lambda d: (d["status"] != "held", d["docId"])), "shadow": shadow_scores,
            "counts": {s: sum(1 for d in docs if d["status"] == s) for s in ("written", "held", "published", "superseded")},
            "coverage": _coverage()}


def _coverage() -> Any:
    """Step f's measure on the panel (learn/autowrite/coverage.py): questions answered over every deep report Learn serves, and the gaps."""
    try:
        from . import coverage
        return coverage.summary()
    except Exception as exc:                 # noqa: BLE001 - the panel still shows the queue and the docs; the reason is shown instead
        return {"error": type(exc).__name__}


async def due_rewrites(conn, today: Optional[Any] = None) -> List[Dict[str, Any]]:
    """The published pipeline reports the weekly pass rewrites now (written REWRITE_DAYS or more days ago), oldest first, each with its age;
    `late` marks one already past MAX_DAYS (it should never happen; the Console panel shows it)."""
    from datetime import date
    today = today or date.today()
    rows = await conn.fetch("SELECT doc_id, written_at FROM deep_auto_doc WHERE status = 'published' ORDER BY written_at")
    out = []
    for r in rows:
        age = (today - r["written_at"].date()).days
        if age >= REWRITE_DAYS:
            out.append({"doc_id": r["doc_id"], "why": "rewrite", "age_days": age, "late": age > MAX_DAYS})
    return out

