"""Task #862 (FinLit AI plan A3-auto, c2; docs/finlit-ai/A3-AUTO.md): the server side of the offloaded task deep-writer.

The export names the docs the runner writes this week, each with its mode: the queue's next docs (A3-RANKING order, never a session's rank),
the published pipeline reports due for their rewrite (the 90-day guard: at 75 days), and, while the shadow run lasts, the session reports on main
to write beside (mode shadow). Nothing else: no key, no member data. The runner (world/offload/deep_writer.run) builds each doc's fact file from
FinLit's public routes exactly as the A3 sessions do (scripts/deep_report_facts.py), fills the code part, writes the prose with our own open model
and checks it, then posts back each doc's fact file and prose.

On the server (write): the fact file is cross-checked with C1's nightly facts from the database (learn/nightfacts.py, doc_facts: the company count
and the latest quarter's combined revenue), then learn/autowrite/store.receive rebuilds the report from that fact file, checks every slot again,
runs the whole deep report audit and keeps a version: held with its reasons unless everything passes; published only while the switch
deep_auto_publish is on and the mode is not shadow. Measured 20 Dec 2026: 0.3 s and 75 MB per report.
"""
from __future__ import annotations

import gzip
import json
import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import deep_writer as D
from . import tasks as T
from .tasks import Rejected

MAX_DOCS = 12                      # a week's batch: about 2 hours a report on a CPU runner, faster on Kaggle's GPU (A3-AUTO.md)
SHADOW_PER_RUN = 3
MAX_FACTS_BYTES = 3_000_000
MAX_PROSE = 60_000
_DOC = re.compile(r"^[A-Za-z0-9-]{3,160}$")
REVENUE_TOLERANCE = 0.01           # the fact file's latest combined revenue against doc_facts': within 1%


async def plan(conn: Any, limit: int = MAX_DOCS) -> List[Dict[str, str]]:
    """This week's docs: rewrites due first (never past 90 days), then the queue, then a few shadow docs."""
    from ...learn import pack
    from ...learn.autowrite import queue, store
    out: List[Dict[str, str]] = [{"doc_id": d["doc_id"], "mode": "rewrite"} for d in await store.due_rewrites(conn)]
    published = list(await store.published(conn))
    recent = [r["doc_id"] for r in await conn.fetch("SELECT DISTINCT doc_id FROM deep_auto_doc WHERE written_at > now() - interval '6 days'")]
    out += [{"doc_id": r["doc_id"], "mode": "new"} for r in queue.queue(published=published, recent=recent)]
    shadowed = {r["doc_id"] for r in await conn.fetch("SELECT DISTINCT doc_id FROM deep_auto_doc WHERE mode = 'shadow'")}
    shadow = [d for d in queue.shadow_ids([x for x in pack.deep_ids() if x not in pack.OVERLAY]) if d not in shadowed][:SHADOW_PER_RUN]
    seen, plan_ = set(), []
    for d in out[:max(0, limit - len(shadow))] + [{"doc_id": x, "mode": "shadow"} for x in shadow]:
        if d["doc_id"] not in seen:
            seen.add(d["doc_id"])
            plan_.append(d)
    return plan_


async def export_deep_writer(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The week's docs as one gzip JSON file. `limit` (the server's reduced run) asks for none: no model runs on the server, so the fallback
    writes nothing and the docs wait for the next run (facts-plus-held: the published reports stay as they are)."""
    docs = [] if limit is not None else await plan(conn)
    body = {"task": D.TASK, "asOf": date.today().isoformat(), "mode": "model" if limit is None else "none", "promptVersion": D.PROMPT_VERSION,
            "docs": docs, "symbols": len(docs), **(meta or {})}
    if limit is None and not docs:
        # nothing to write this week (every rank a session's or deep, no rewrite due, every shadow doc written): the runner records the run as
        # skipped (client.run, #1943) before it loads the model, never an empty "ok" that would read as the week's results
        body["nothing"] = "no doc to write this week: the queue is empty, no rewrite is due and every shadow doc is written"
    return gzip.compress(json.dumps(body, ensure_ascii=False).encode(), compresslevel=6, mtime=0), {"symbols": len(docs), "days": 1}


def validate_deep_writer(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    """The shape only (the checks of each doc need the database: write_deep_writer). Rows: (doc_id, mode, facts, prose, seconds, tokens)."""
    docs = p.get("docs")
    if not isinstance(docs, list) or len(docs) > MAX_DOCS + SHADOW_PER_RUN:
        raise Rejected(f"docs must be a list of at most {MAX_DOCS + SHADOW_PER_RUN}")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if docs and (p.get("promptVersion") != D.PROMPT_VERSION):
        raise Rejected("results from another prompt version than deep_writer.PROMPT_VERSION")
    out, seen = [], set()
    for i, d in enumerate(docs):
        if not isinstance(d, dict):
            raise Rejected(f"doc {i}: not an object")
        doc_id, mode, facts, prose = d.get("doc_id"), d.get("mode"), d.get("facts"), d.get("slots")
        if not isinstance(doc_id, str) or not _DOC.fullmatch(doc_id) or doc_id in seen:
            raise Rejected(f"doc {i}: doc_id missing, malformed or repeated")
        if mode not in ("shadow", "new", "rewrite"):
            raise Rejected(f"doc {i}: mode")
        if not isinstance(facts, dict) or facts.get("doc_id") != doc_id or len(json.dumps(facts)) > MAX_FACTS_BYTES:
            raise Rejected(f"doc {i}: the fact file is missing, of another doc or too large")
        if not isinstance(prose, dict) or any(not isinstance(k, str) or not isinstance(v, str) or len(v) > 8000 for k, v in prose.items()) \
                or sum(len(v) for v in prose.values()) > MAX_PROSE:
            raise Rejected(f"doc {i}: slots must map slot ids to text")
        sec, tok = d.get("seconds"), d.get("tokens")
        if not isinstance(sec, (int, float)) or isinstance(sec, bool) or not 0 <= sec < 6 * 3600 or not isinstance(tok, int) or not 0 <= tok < 10 ** 6:
            raise Rejected(f"doc {i}: seconds or tokens out of range")
        seen.add(doc_id)
        out.append((doc_id, mode, facts, prose, float(sec), int(tok)))
    return out, as_of, "full"


def cross_check(facts: Dict[str, Any], night: Optional[Dict[str, Any]]) -> List[str]:
    """The runner's fact file against C1's nightly facts from the database (doc_facts.facts): the company count, and the latest quarter's
    combined revenue within 1% when both hold the same quarter. Empty when they agree, or when the night has no row yet (said in the reasons
    of the version kept, never silently). Pure: tested."""
    if not night:
        return []
    out = []
    a = (facts.get("aggregate") or {}).get("companies")
    b = (night.get("aggregate") or {}).get("companies")
    if isinstance(a, int) and isinstance(b, int) and a != b:
        out.append(f"companies: the fact file counts {a}, the night's facts {b}")
    qa = (facts.get("aggregate") or {}).get("quarter_sums") or {}
    qb = night.get("quarter_sums") or (night.get("aggregate") or {}).get("quarter_sums") or {}
    if (qa.get("quarters") or [None])[-1] and (qa.get("quarters") or [None])[-1] == (qb.get("quarters") or [None])[-1]:
        ra, rb = (qa.get("revenue") or [None])[-1], (qb.get("revenue") or [None])[-1]
        if isinstance(ra, (int, float)) and isinstance(rb, (int, float)) and rb and abs(ra - rb) / abs(rb) > REVENUE_TOLERANCE:
            out.append(f"the latest quarter's combined revenue: the fact file {ra:,.0f}, the night's facts {rb:,.0f}")
    return out


async def write_deep_writer(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Inside the results transaction: each doc cross-checked, rebuilt, checked and kept as a version (store.receive)."""
    from ...learn.autowrite import store
    n = 0
    for doc_id, mode, facts, prose, _sec, _tok in rows:
        night = await conn.fetchval("SELECT facts FROM doc_facts WHERE doc_id = $1", doc_id)
        night = json.loads(night) if isinstance(night, str) else night
        bad = cross_check(facts, night)
        if bad:          # the fact file disagrees with the database: kept held with the reason, never published
            prose = {}
        r = await store.receive(conn, doc_id, facts, prose, mode, model=D.MODEL_NAME, prompt_version=D.PROMPT_VERSION, run_id=run_id)
        if bad:
            await conn.execute("UPDATE deep_auto_doc SET held = held || $3::jsonb WHERE doc_id = $1 AND version = $2", doc_id, r["version"],
                               json.dumps({"facts": bad}))
        n += 1
    return n


async def summary_deep_writer(conn: Any) -> Dict[str, Any]:
    from ...learn.autowrite import store
    s = await store.summary(conn, limit=10)
    last = await conn.fetchrow("SELECT max(written_at) AS at FROM deep_auto_doc")
    return {"rows": sum(s["counts"].values()), "asOf": None, "computedAt": last["at"].isoformat() if last and last["at"] else None,
            "counts": s["counts"], "switch": s["switch"], "queue": (s["queue"] or {}).get("total"), "shadow": s["shadow"],
            "model": D.MODEL_NAME, "licence": "Apache-2.0",
            "note": "Deep reports written by FinLit's own open model on free machines; every figure is filled by code from the fact file, the "
                    "prose is checked here again and the whole audit runs before a version is kept. Nothing is published while the switch "
                    "deep_auto_publish is off."}


T.register(T.OffloadTask(
    name=D.TASK, title="FinLit Learn deep reports written by the pipeline (A3-auto)",
    what="the deep reports' prose written by our own open model (Qwen3 4B, Apache-2.0) on a free machine around figures code fills from each "
         "fact file; checked again here, audited, and kept as versions (held, written or, with the switch on, published)",
    runner="github", workflow="offload-deep-writer.yml",
    export=export_deep_writer, validate=validate_deep_writer, write=write_deep_writer, summary=summary_deep_writer,
    compute=D.facts_only, deadline_min=360, fresh_h=8 * 24.0, stale_h=15 * 24.0, fallback_limit=0,
    fallback_text="nothing: no model runs on the server; the docs wait for the next week's run and the published reports stay as they are",
    part=24, job="deep-auto", min_coverage=0.0, sla_h=8 * 24.0,
    every_h=6 * 24.0,
    when="Sent on Saturday night (23:00 IST to 01:00 on Sunday) by the deep-auto job, once a week; the reports come back for Sunday"))
