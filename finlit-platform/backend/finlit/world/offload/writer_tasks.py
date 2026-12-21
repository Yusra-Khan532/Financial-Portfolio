"""Task #814 (FinLit AI plan F6): the server side of the offloaded task own-writer: the export of tonight's packs, the schema its results must pass,
the writer that checks every answer again before keeping it, and the Console summary. The runner side is writer.py; the packs, the score and the
gate are ask/ownwriter.py.

The export holds only the packs' questions (the bank's own words, or the head-to-head set's) and their lines of FinLit's own data, read as the Free
plan sees FinLit. Never a member's data, never a key. The reads behind the lines stay on the server: the figure check reads them here.
"""
from __future__ import annotations

import gzip
import json
import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import tasks as T
from . import writer as W
from .tasks import Rejected

KEEP_DAYS = 14
MAX_ROWS = 400
_KEY = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
REASONS = ("untraced", "advice", "judges", "direction", "unsupported", "says-nothing", "short", "unknown")


async def export_own_writer(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None) -> Tuple[bytes, Dict[str, Any]]:
    """Tonight's packs as one gzip JSON file: for the model, only the packs that pass the subject check (cover >= writer.COVER); `limit` (the
    server's own reduced run) asks for the facts-only version of every pack: no model."""
    rows = await conn.fetch("SELECT key, question, facts, as_of FROM own_writer_packs WHERE $1 OR cover >= $2 "
                            "ORDER BY (source = 'asked') DESC, asked DESC, key", limit is not None, W.COVER)
    as_of = max((r["as_of"] for r in rows), default=None)
    packs = [{"key": r["key"], "question": r["question"], "facts": json.loads(r["facts"]) if isinstance(r["facts"], str) else r["facts"],
              "asOf": r["as_of"].isoformat()} for r in rows]
    body = {"task": W.TASK, "asOf": as_of.isoformat() if as_of else None, "mode": "facts" if limit is not None else "model",
            "promptVersion": W.PROMPT_VERSION, "packs": packs, "symbols": len(packs), **(meta or {})}
    if not packs:
        # nothing to write (the server's own-writer job has not read tonight's packs yet, or none passed the subject check): the runner reports
        # the run as skipped, never an empty "ok" that would read as tonight's results and make the real run skip itself (client.run)
        body["nothing"] = "no packs to write"
    return gzip.compress(json.dumps(body, ensure_ascii=False).encode(), compresslevel=6, mtime=0), {"symbols": len(packs), "days": 1}


def validate_own_writer(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    """The shape only (the checks of each answer need the packs: write_own_writer). Rows: (key, text, writer, seconds, tokens)."""
    rows = p.get("rows")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise Rejected(f"rows must be a list of at most {MAX_ROWS}")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    model = str(p.get("model") or "")
    scope = "reduced" if model == "facts" else "full"
    if p.get("scope") not in (None, scope):
        raise Rejected("scope does not match the model")
    if scope == "full" and (model != W.MODEL_ID or p.get("promptVersion") != W.PROMPT_VERSION):
        raise Rejected("results from another model or prompt version than the one pinned in writer.py")
    packs_n = p.get("packs")
    if inputs_n is not None and (isinstance(packs_n, bool) or not isinstance(packs_n, int) or packs_n != int(inputs_n)):
        raise Rejected("the packs answered are not the packs exported to this run")
    out, seen = [], set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise Rejected(f"row {i}: not an object")
        key, text, wr = r.get("key"), r.get("text"), r.get("writer")
        if not isinstance(key, str) or not _KEY.fullmatch(key) or key in seen:
            raise Rejected(f"row {i}: key missing, malformed or repeated")
        if not isinstance(text, str) or not text.strip() or len(text) > W.MAX_TEXT:
            raise Rejected(f"row {i}: text empty or longer than {W.MAX_TEXT}")
        if wr != ("facts" if scope == "reduced" else "model"):
            raise Rejected(f"row {i}: writer does not match the run")
        sec, tok = r.get("seconds"), r.get("tokens")
        if not isinstance(sec, (int, float)) or isinstance(sec, bool) or not 0 <= sec < 3600 or not isinstance(tok, int) or not 0 <= tok < 100_000:
            raise Rejected(f"row {i}: seconds or tokens out of range")
        seen.add(key)
        out.append((key, text.strip(), wr, float(sec), int(tok)))
    return out, as_of, scope


def sources_of(facts: Sequence[str]) -> List[str]:
    """The pack's own source lines, shown under an answer as on the site's data rung. Pure: tested."""
    out = [str(x).strip() for x in facts if str(x).strip().startswith("Source:")]
    if any(str(x).strip().startswith("From FinLit Learn") for x in facts):
        out.append("Source: FinLit Learn (finlitventures.com/learn).")
    return list(dict.fromkeys(out))


def shown(text: str, sources: Sequence[str]) -> str:
    """The answer as a member would see it: the text, then its sources."""
    return text.strip() + ("\n\n" + "\n".join(sources) if sources else "")


def judge(text: str, reads: Sequence[Sequence[Any]], writer: str, facts: Sequence[str] = (), question: str = "") -> Tuple[str, Dict[str, int]]:
    """'' when the answer is kept, else the first reason it is dropped. The same checks a written answer passes on the site (figure check B4,
    advice check) and the writer's own (judgement, direction, grounding: writer.unsupported). Pure: tested."""
    from ...ask import figcheck
    from ...ask.service import reads_like_advice
    fig = figcheck.check(text, [(n, a, t) for n, a, t in reads])
    counts = {"figures": int(fig["figures"]), "traced": int(fig["found"])}
    if writer == "facts":
        return "", counts
    if len(text.split()) < W.MIN_WORDS:
        return "short", counts
    if fig["notFound"]:
        return "untraced", counts
    if reads_like_advice(text):
        return "advice", counts
    if W.JUDGE.search(text):
        return "judges", counts
    if W.wrong_direction(text):
        return "direction", counts
    low, stated = W.unsupported(text, facts, question)
    if low:
        return "unsupported", counts
    if not stated:
        return "says-nothing", counts
    return "", counts


async def write_own_writer(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Inside the results transaction: every answer checked against its pack and stored kept or dropped (with the reason); 14 days kept."""
    packs = {r["key"]: r for r in await conn.fetch("SELECT key, question, facts, reads, facts_hash FROM own_writer_packs")}
    model = "facts" if scope == "reduced" else W.MODEL_ID
    out = []
    for key, text, wr, sec, tok in rows:
        p = packs.get(key)
        if p is None:
            reason, counts, question, fh, src = "unknown", {"figures": 0, "traced": 0}, "", "", []
        else:
            reads = json.loads(p["reads"]) if isinstance(p["reads"], str) else p["reads"]
            facts = json.loads(p["facts"]) if isinstance(p["facts"], str) else p["facts"]
            reason, counts = judge(text, reads, wr, facts, p["question"])
            question, fh = p["question"], p["facts_hash"]
            src = [] if wr == "facts" else sources_of(facts)
        out.append((key, question, run_id, wr, model, W.PROMPT_VERSION, text, "dropped" if reason else "kept", reason, counts["figures"],
                    counts["traced"], fh, json.dumps(src), sec, tok, as_of))
    await conn.executemany(
        "INSERT INTO own_answers (key, question, run_id, writer, model, prompt_version, text, status, reason, figures, traced, facts_hash, sources, "
        "seconds, tokens, as_of) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13::jsonb, $14, $15, $16) ON CONFLICT (run_id, key) DO NOTHING", out)
    await conn.execute("DELETE FROM own_answers WHERE written_at < now() - make_interval(days => $1)", KEEP_DAYS)
    return len(out)


async def summary_own_writer(conn: Any) -> Dict[str, Any]:
    from ...ask import ownwriter
    p = await conn.fetchrow("SELECT count(*) AS n, max(built_at) AS built, count(*) FILTER (WHERE source = 'asked') AS asked, "
                            "count(*) FILTER (WHERE cover >= $1) AS to_write, "
                            "count(*) FILTER (WHERE source = 'h2h') AS h2h, count(*) FILTER (WHERE source = 'bank') AS bank FROM own_writer_packs", W.COVER)
    last = await conn.fetchrow("SELECT run_id, written_at, as_of FROM own_answers ORDER BY written_at DESC LIMIT 1")
    run = last["run_id"] if last else None
    by: Dict[str, int] = {}
    kept = 0
    writer = None
    if run:
        for r in await conn.fetch("SELECT status, reason, writer, count(*) AS n FROM own_answers WHERE run_id = $1 GROUP BY 1, 2, 3", run):
            writer = r["writer"]
            if r["status"] == "kept":
                kept += r["n"]
            else:
                by[r["reason"]] = by.get(r["reason"], 0) + r["n"]
    score = await conn.fetchrow("SELECT * FROM own_writer_scores ORDER BY day DESC LIMIT 1")
    gate_rows = await conn.fetch("SELECT day, overlap, own, outside FROM own_writer_scores ORDER BY day DESC LIMIT $1", ownwriter.READY_DAYS)
    gate = ownwriter.ready_from([dict(r) for r in gate_rows], gate_rows[0]["day"]) if gate_rows else {"ready": False, "daysPassed": 0,
                                                                                                    "daysNeeded": ownwriter.READY_DAYS}
    return {"rows": kept + sum(by.values()), "asOf": last["as_of"].isoformat() if last else None,
            "computedAt": last["written_at"].isoformat() if last else None, "packs": p["n"], "toWrite": p["to_write"], "packsBuilt": p["built"].isoformat() if p["built"] else None,
            "bySource": {"asked": p["asked"], "h2h": p["h2h"], "bank": p["bank"]}, "lastRun": run, "writer": writer, "kept": kept, "dropped": by,
            "model": W.MODEL_ID, "licence": W.MODEL["licence"],
            "ownWriter": True,
            "score": ({"day": score["day"].isoformat(), "own": score["own"], "outside": score["outside"], "gap": score["gap"],
                       "overlap": score["overlap"]} if score else None),
            "live": gate,
            "note": "Answers written by FinLit's own small open model on free machines from FinLit's own data, each kept only when every figure "
                    "traces to that data and it passes the advice, judgement and direction checks. None is shown to members until the daily drill "
                    f"scores them at least equal to the outside model for {ownwriter.READY_DAYS} days in a row."}


# ------------------------------------------------------------------------------------------------ the task (added to tasks.TASKS)
T.register(T.OffloadTask(
    name=W.TASK, title="FinLit AI's own writer (precomputed answers)",
    what="short answers to the most-asked questions and the head-to-head set, written by a small open model (Qwen3 1.7B, Apache-2.0) on the free "
         "machine's CPU from FinLit's own data packs only, each checked again on the server (every figure traced, advice, judgement, "
         "direction and grounding checks) and kept or dropped",
    runner="github", workflow="offload-own-writer.yml",
    export=export_own_writer, validate=validate_own_writer, write=write_own_writer, summary=summary_own_writer,
    compute=W.compute, deadline_min=240, fresh_h=30.0, stale_h=54.0, fallback_limit=0,
    fallback_text="the facts-only version of each pack (no model; never counted as the own writer's answers)", part=24, job="own-writer",
    min_coverage=0.0,
    when="Sent in the NIGHT window (from 23:00 IST) by the own-writer job, after it reads tonight's packs"))
