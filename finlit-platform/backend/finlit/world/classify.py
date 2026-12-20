"""The impact engine v2, part one: event typing, entity linking and the importance gate (Global Desk Part 15, docs/WORLD.md, task #643; D97 to
D99, D102). The rules and settings are in world/classify_data.py; the cards for the stories that pass the gate are written by world/impact_v2.py.

For every new or changed story (the job `world-classify`, every 30 minutes; a story Part 10's tagger has read):
  1. Rules first (D97). The headline's event type by FinLit's phrase rules: a sure phrase of one type decides; a preview, an explainer, a cue
     alone, two types without an order, or a headline with a listed company or a driver tag and no type goes to step 2. Entity links are Part 2's
     matcher's on the headline plus the names Part 2 linked in the story's reports, less two kinds of false link the rules know: a currency read
     from a symbol (₹, Rs, $: an amount is not about the currency) and a commodity named in a sport or a name ("gold medal").
  2. The AI router (Part 23, task `classify`, D98): the uncertain headlines in batches of BATCH, each with its candidate entity ids (only ids Part
     2's matcher offered for that story). The answer is strict JSON (CLASSIFY_SCHEMA, checked by the router, which retries once on the next
     provider and then gives up); an event type outside the taxonomy fails the schema; an entity id that was not offered for that story is
     dropped and counted (story_events.dropped), never kept. While the router cannot be asked (the kill switch, the day's call cap, no provider
     ready) the story keeps its rules-only reading and is tried again next run, at most MAX_TRIES times.
  3. The fields (all from rules and SQL, never from model text): actors (central banks, bodies, people, companies), places (countries and
     places), subjects (currencies, commodities, factors, sectors, indices); the factor series the story's drivers move (Part 14's keys) and the
     factor's last daily move in standard deviations (from the stored series); the headline's own figure; scheduled or not (by type); novelty
     (new, follow-up of a story of the same type and actor in the last 72 hours, or preview); India relevance (Part 12's test).
  4. The importance gate (D99): India relevance >= RELEVANCE_MIN AND (a factor move >= SIGMA_GATE standard deviations OR a priority event type
     OR a listed company named). Top tier (a person reviews the card before readers see it): gated AND (the desk's importance "High" OR a factor
     move >= SIGMA_TOP). Since task #646 (D109, D111) the gate also needs the desk's market gate to keep the story (a story the desk does not
     show gets no card), and "the desk's importance" is importance v2, read from the desk's own reading of the story (desk_reading).

Spend (D102): Redis counters per task per IST day (DAILY_CAP, env overrides), a per-run cap, and the kill switch; a Redis that cannot be read
stops AI calls (fail closed) and the job carries on by rules alone. Describes; never advises.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import hashlib
import logging
import math
import os
import re
import statistics
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from zoneinfo import ZoneInfo

from .. import jsonx
from ..ai import validators
from ..ai.clients import Prompt
from . import classify_data as CD
from . import entity_data as ED

log = logging.getLogger("finlit.world.classify")

IST = ZoneInfo("Asia/Kolkata")
TYPES: Dict[str, Dict[str, Any]] = {e["code"]: e for e in ED.EVENT_TYPES}
PRIORITY: frozenset = frozenset(e["code"] for e in ED.EVENT_TYPES if e.get("priority"))
NONE = "none"
TASK = "classify"
ACTOR_KINDS = ("central_bank", "body", "person", "company")
PLACE_KINDS = ("country", "place")
_SYMBOL = re.compile(r"^(₹|rs\.?|inr|us\$|\$|€|£|¥)$", re.I)
_SPORT = re.compile(r"\b(medal|cup|games|olympics?|championship|trophy|tournament|wins? gold|golden (boot|globe))\b", re.I)
_NAME_USE = {"cmd:crude": re.compile(r"\boil firm\b", re.I), "co:POWERGRID": re.compile(r"\bpower grid\b(?! corp)", re.I)}

CLASSIFY_SCHEMA: Dict[str, Any] = {
    "type": "object", "required": ["stories"], "additionalProperties": False,
    "properties": {"stories": {"type": "array", "maxItems": CD.BATCH, "items": {
        "type": "object", "required": ["id", "type", "entities", "confidence"], "additionalProperties": False,
        "properties": {"id": {"type": "string", "maxLength": 24},
                       "type": {"type": "string", "enum": [NONE] + sorted(TYPES)},
                       "entities": {"type": "array", "maxItems": 24, "items": {"type": "string", "maxLength": 48}},
                       "confidence": {"type": "string", "enum": ["high", "medium", "low"]}}}}},
}

SYSTEM = (
    "You label news headlines for FinLit's Global Desk. For each story: (1) its event type, one code from the list, or \"none\" when the "
    "headline does not report an event of a listed type: a preview, an outlook, a market report of an ordinary day, an opinion, sport or "
    "culture is \"none\"; a headline that reports the reaction to a named event (a rate decision, a tariff) takes that event's type; a market "
    "move is \"market-move\" only for a record, a many-month high or low, a marked level crossed or a sharp move with its figure. (2) entities: "
    "from the candidate ids given for that story only, the ones the headline is about; leave out a currency read from an amount, a word in its "
    "everyday sense (a gold medal, an oil firm) and a name used for something else. Never add an id that is not in that story's list. (3) "
    "confidence: high, medium or low. Answer with JSON only: {\"stories\": [{\"id\", \"type\", \"entities\", \"confidence\"}]}, one entry a story, "
    "in the order given. Do not explain, advise or predict.")


def type_list() -> str:
    return "\n".join(f"{e['code']}: {e['name']}" for e in ED.EVENT_TYPES)


# ------------------------------------------------------------------------------------------------ step 1: rules
@dataclass
class Typed:
    type: str
    confidence: str
    decided: bool               # the rules decided; else the router is asked
    why: str                    # what decided it, or why the router is asked
    preview: bool = False
    sure: Tuple[str, ...] = ()
    cue: Tuple[str, ...] = ()


def _low(title: str) -> str:
    return " ".join((title or "").replace("’", "'").replace("‘", "'").lower().split())


def rules_type(title: str, company: bool = False, driver: bool = False) -> Typed:
    """The rules' reading of one headline (D97). company: a listed company is linked; driver: Part 10 tagged a driver at or above its floor."""
    t = _low(title)
    sure: List[str] = []
    cue: List[str] = []
    for code, s, c in CD.COMPILED:
        if any(p.search(t) for p in s):
            sure.append(code)
        elif any(p.search(t) for p in c):
            cue.append(code)
    preview = bool(CD.PREVIEW.search(t))
    if "market-move" in sure and (len(sure) > 1 or not CD.MARKET_NOUN.search(t)):
        if len(sure) > 1:                 # a move with an event named: which one the story reports is the router's to read
            preview = True
        sure.remove("market-move")
        cue.append("market-move")
    if CD.NOT_MARKET.search(t):
        return Typed(NONE, "high", True, "not a market story (rules)", preview, tuple(sure), tuple(cue))
    if CD.ROUTINE.search(t) and not sure:
        return Typed(NONE, "high", True, "a routine market report (rules)", preview, (), tuple(cue))
    if sure:
        ranked = sorted(sure, key=lambda c: CD.PRECEDENCE.index(c) if c in CD.PRECEDENCE else len(CD.PRECEDENCE))
        top = ranked[0]
        clear = len(sure) == 1 or top in CD.PRECEDENCE
        if preview:
            return Typed(top, "medium", False, "a preview or explainer: the router reads it", True, tuple(sure), tuple(cue))
        if clear:
            return Typed(top, "high", True, f"phrase rule for {top}", False, tuple(sure), tuple(cue))
        return Typed(top, "medium", False, "phrases of more than one type: the router reads it", False, tuple(sure), tuple(cue))
    if cue or preview or company or driver:
        why = ("a cue phrase only" if cue else "a preview" if preview else "a listed company named" if company else "a driver tagged")
        return Typed(cue[0] if cue else NONE, "low", False, f"{why}: the router reads it", preview, (), tuple(cue))
    return Typed(NONE, "medium", True, "no event phrase, no company and no driver (rules)")


def keep_links(links: Sequence[Any], title: str) -> Tuple[List[str], List[str]]:
    """The matcher's links on the headline less the false links the rules know (a currency from a symbol, a commodity in sport or in a name).
    Returns (kept ids, dropped ids), each once, in order."""
    kept: List[str] = []
    dropped: List[str] = []
    low = _low(title)
    for lk in links:
        eid = lk.entity_id
        bad = ((lk.kind == "currency" and _SYMBOL.match((lk.text or "").strip()) is not None)
               or (lk.kind == "commodity" and eid == "cmd:gold" and (_SPORT.search(low) is not None or CD.NOT_MARKET.search(low) is not None))
               or (eid in _NAME_USE and _NAME_USE[eid].search(low) is not None)
               or (eid == "cty:IN" and "khelo india" in low))
        if bad:
            if eid not in dropped and eid not in kept:
                dropped.append(eid)
        elif eid not in kept:
            kept.append(eid)
    dropped = [d for d in dropped if d not in kept]
    return kept, dropped


# ------------------------------------------------------------------------------------------------ step 2: the router
@dataclass
class Item:
    """One story for classification: its id (the story id as text, or a gold id), headline, the matcher's result on it, the names Part 2 linked
    in its reports, whether it came from an Indian outlet, and its strongest Part 10 driver score (0 when none)."""
    id: str
    title: str
    match: Any
    extra: Tuple[str, ...] = ()
    india_outlet: bool = False
    driver_score: float = 0.0
    drivers: Tuple[str, ...] = ()


@dataclass
class Event:
    id: str
    type: str
    confidence: str
    method: str                 # rules | router | rules-only
    why: str
    entities: List[str]
    dropped: List[str] = field(default_factory=list)       # ids a model chose that were not offered (and the rules' false links)
    candidates: List[str] = field(default_factory=list)
    preview: bool = False
    provider: Optional[str] = None
    prompt_hash: Optional[str] = None


Ask = Callable[[str, Prompt, validators.Spec], Awaitable[Any]]


def candidates_of(it: Item) -> List[str]:
    out = list(getattr(it.match, "candidate_ids", []) or [])
    out += [e for e in it.extra if e not in out]
    return out


def prompt_for(batch: Sequence[Item], names: Mapping[str, str]) -> Prompt:
    lines = []
    for it in batch:
        cands = ", ".join(f"{c} ({names.get(c, c.split(':', 1)[-1])})" for c in candidates_of(it)) or "none"
        lines.append(f"id {it.id}: {it.title}\n  candidates: {cands}")
    user = "Event types:\n" + type_list() + "\n\nStories:\n" + "\n".join(lines)
    return Prompt(system=SYSTEM, user=user, max_tokens=min(1800, 120 + 70 * len(batch)), json=True, temperature=0.0)


def prompt_hash(p: Prompt) -> str:
    return hashlib.sha256((p.system + "\x00" + p.user).encode()).hexdigest()[:16]


def spec() -> validators.Spec:
    """The router's check for a classify answer: the strict schema. Entity ids are checked per story afterwards (dropped, not failed), so the
    router's own candidate check is not used; the answer holds codes and ids only, so the wording check passes over nothing."""
    return validators.Spec(schema=CLASSIFY_SCHEMA, entity_keys=("entities", "id", "type", "confidence"))


def read_answer(data: Any, batch: Sequence[Item]) -> Tuple[Dict[str, Dict[str, Any]], int]:
    """{story id: {type, entities, dropped, confidence}} from a checked answer, and how many ids were dropped. An answer for a story not in the
    batch is ignored; a story without an answer keeps its rules reading."""
    by_id = {it.id: it for it in batch}
    out: Dict[str, Dict[str, Any]] = {}
    n_dropped = 0
    for row in (data or {}).get("stories") or ():
        it = by_id.get(str(row.get("id")))
        if it is None or it.id in out:
            continue
        keep, dropped = validators.only_candidates([str(x) for x in row.get("entities") or ()], candidates_of(it))
        n_dropped += len(dropped)
        out[it.id] = {"type": row["type"], "entities": keep, "dropped": dropped, "confidence": row["confidence"]}
    return out, n_dropped


async def classify_items(items: Sequence[Item], ask: Optional[Ask], names: Mapping[str, str], spend: Any = None,
                         on_call: Optional[Callable[[Any, int], None]] = None) -> Tuple[List[Event], Dict[str, Any]]:
    """Steps 1 and 2 for a list of stories. `ask(task, prompt, spec)` is the router's call (a recorded answer in tests); `spend` decides
    whether a call may be made (None: no limit, for the gold set's replay). Returns the events in order and what happened."""
    events: List[Event] = []
    asked: List[Tuple[int, Item]] = []
    stats = {"rules": 0, "router": 0, "rulesOnly": 0, "dropped": 0, "calls": 0, "waiting": "", "tokens": {}}
    for it in items:
        kept, false_links = keep_links(getattr(it.match, "links", []) or [], it.title)
        ents = kept + [e for e in it.extra if e not in kept and e not in false_links]
        company = any(e.startswith("co:") for e in ents)
        r = rules_type(it.title, company, it.driver_score >= 0.6)
        ev = Event(it.id, r.type, r.confidence, "rules" if r.decided else "rules-only", r.why, ents, list(false_links), candidates_of(it), r.preview)
        events.append(ev)
        if not r.decided:
            asked.append((len(events) - 1, it))
    for i in range(0, len(asked), CD.BATCH):
        chunk = asked[i:i + CD.BATCH]
        batch = [it for _, it in chunk]
        if ask is None:
            stats["waiting"] = stats["waiting"] or "no router"
            continue
        if spend is not None:
            ok, why = await spend.take(TASK)
            if not ok:
                stats["waiting"] = why
                continue
        p = prompt_for(batch, names)
        res = await ask(TASK, p, spec())
        stats["calls"] += 1
        for k, v in (getattr(res, "tokens", None) or {}).items():
            stats["tokens"][k] = stats["tokens"].get(k, 0) + int(v or 0)
        if on_call is not None:
            on_call(res, len(batch))
        if not getattr(res, "ok", False):
            stats["waiting"] = stats["waiting"] or "the router gave no answer that passed its checks"
            continue
        answers, n_dropped = read_answer(res.data, batch)
        stats["dropped"] += n_dropped
        ph = prompt_hash(p)
        for idx, it in chunk:
            a = answers.get(it.id)
            if a is None:
                continue
            ev = events[idx]
            ev.type, ev.confidence, ev.method = a["type"], a["confidence"], "router"
            ev.why = f"read by the AI router ({getattr(res, 'provider', '') or 'provider'})"
            ev.entities = list(a["entities"])
            ev.dropped = list(dict.fromkeys(ev.dropped + a["dropped"]))
            ev.provider, ev.prompt_hash = getattr(res, "provider", None), ph
    for ev in events:
        stats["rules" if ev.method == "rules" else "router" if ev.method == "router" else "rulesOnly"] += 1
    return events, stats


# ------------------------------------------------------------------------------------------------ step 3: the fields
def split_entities(ids: Iterable[str], kinds: Mapping[str, str]) -> Tuple[List[str], List[str], List[str]]:
    actors, places, subjects = [], [], []
    for e in ids:
        k = kinds.get(e) or ""
        (actors if k in ACTOR_KINDS else places if k in PLACE_KINDS else subjects).append(e)
    return actors, places, subjects


def indian(eid: str, ents: Mapping[str, Mapping[str, Any]]) -> bool:
    return eid in ("cty:IN", "cur:INR") or str((ents.get(eid) or {}).get("country") or "") == "IN"


def relevance(ids: Sequence[str], ents: Mapping[str, Mapping[str, Any]], driver_score: float) -> Tuple[bool, float]:
    """India relevance (Part 12's test: a driver shown, or an Indian entity linked) and its strength for the gate (D99)."""
    from . import tag_data as T
    r = max(0.0, min(1.0, float(driver_score or 0.0)))
    names = [e for e in ids if indian(e, ents) and e not in ("cty:IN", "cur:INR")]
    if names:
        r = max(r, CD.REL_INDIA_NAME)
    if any(e in ("cty:IN", "cur:INR") for e in ids):
        r = max(r, CD.REL_INDIA_COUNTRY)
    return (driver_score >= T.SHOW_MIN or any(indian(e, ents) for e in ids)), round(r, 3)


def factors_for(drivers: Iterable[str]) -> List[str]:
    out: List[str] = []
    for d in drivers:
        f = CD.DRIVER_FACTOR.get(d)
        if f and f not in out:
            out.append(f)
    return out


def figure(title: str) -> Optional[str]:
    m = CD.FIGURE.search(title or "")
    return " ".join(m.group(0).split()) if m else None


def direction(title: str, driver: str) -> int:
    """+1 when the headline says the driver's own move ("crude rises", "the rupee falls", "RBI raises"), -1 the other way, 0 when it cannot."""
    words = CD.MOVE_WORDS.get(driver)
    if not words:
        return 0
    t = _low(title)
    up, down = bool(words[0].search(t)), bool(words[1].search(t))
    return 1 if up and not down else -1 if down and not up else 0


def sigma_move(points: Sequence[Sequence[Any]], kind: str, today: date) -> Optional[Dict[str, Any]]:
    """The factor's last daily move against the standard deviation of its previous SIGMA_WINDOW moves. None when the series is too short or
    its last move is older than SIGMA_STALE_DAYS."""
    pts = [(p[0], float(p[1])) for p in points if p[1] is not None]
    if len(pts) < CD.SIGMA_MIN_OBS + 2:
        return None
    moves: List[Tuple[Any, float]] = []
    for (d0, v0), (d1, v1) in zip(pts, pts[1:]):
        if kind == "logret":
            if v0 <= 0 or v1 <= 0:
                continue
            moves.append((d1, 100.0 * math.log(v1 / v0)))
        else:
            moves.append((d1, v1 - v0))
    if len(moves) < CD.SIGMA_MIN_OBS + 1:
        return None
    last_d, last = moves[-1]
    if isinstance(last_d, datetime):
        last_d = last_d.date()
    elif isinstance(last_d, str):     # known_series gives ISO dates ("2026-12-10"), as factors.known keeps them; the tests gave date objects
        last_d = date.fromisoformat(last_d[:10])
    if (today - last_d).days > CD.SIGMA_STALE_DAYS:
        return None
    window = [m for _, m in moves[-(CD.SIGMA_WINDOW + 1):-1]]
    sd = statistics.pstdev(window)
    if not sd or len(window) < CD.SIGMA_MIN_OBS:
        return None
    z = last / sd
    level = "large" if abs(z) >= CD.SIGMA_TOP else "notable" if abs(z) >= CD.SIGMA_GATE else "small"
    return {"date": last_d.isoformat(), "move": round(last, 4), "sigma": round(sd, 4), "z": round(z, 2), "level": level, "n": len(window)}


@dataclass
class Gate:
    gated: bool
    top: bool
    reasons: List[str]
    relevance: float
    sigma: Optional[float]

    def as_dict(self) -> Dict[str, Any]:
        return {"gated": self.gated, "top": self.top, "reasons": self.reasons, "relevance": self.relevance, "sigma": self.sigma,
                "thresholds": {"relevance": CD.RELEVANCE_MIN, "sigma": CD.SIGMA_GATE, "sigmaTop": CD.SIGMA_TOP, "importanceTop": CD.TOP_IMPORTANCE}}


def gate(event_type: str, rel: float, sigma: Optional[float], company: bool, importance: float,
         market: Optional[Mapping[str, Any]] = None) -> Gate:
    """The importance gate (D99). `importance` is the desk's importance v2 score for the story (world/desk.py, D111) and `market` the desk's
    market gate decision (world/market_gate.py, D109; task #646): a story the desk does not show (not market-moving) gets no card, so the
    two gates never disagree about a story's being important; None (the desk could not read the story) leaves this gate as it was."""
    reasons: List[str] = []
    big = sigma is not None and abs(sigma) >= CD.SIGMA_GATE
    if big:
        reasons.append(f"factor move of {abs(sigma):.1f} standard deviations")
    if event_type in PRIORITY:
        reasons.append("priority event type")
    if company:
        reasons.append("names a listed company")
    relevant = rel >= CD.RELEVANCE_MIN
    if not relevant:
        reasons.insert(0, f"India relevance {rel:.2f} under {CD.RELEVANCE_MIN:.2f}")
    shown = market is None or bool(market.get("kept"))
    if not shown:
        reasons.insert(0, f"not on the desk: {str(market.get('reasonLabel') or market.get('reason') or 'not market-moving')[:120]}")
    gated = relevant and shown and bool(big or event_type in PRIORITY or company)
    top = gated and (importance >= CD.TOP_IMPORTANCE or (sigma is not None and abs(sigma) >= CD.SIGMA_TOP))
    return Gate(gated, top, reasons, rel, sigma)


async def desk_reading(conn: Any, ids: Sequence[int], now: datetime) -> Dict[int, Tuple[float, Optional[Dict[str, Any]]]]:
    """Each story's importance v2 score and market gate decision as the desk reads them (world/stories_view.collect; task #646), so the card
    gate and the desk share one notion of important. A story the desk cannot read (or a failed read) is missing: score 0, no market check."""
    from . import desk, stories_view
    try:
        stories = await stories_view.collect(conn, now, cap=max(1, len(ids)), hours=CD.WINDOW_H, ids=list(ids))
    except Exception:   # nosec B110 - the classify job never fails for the desk's reading; the gate then works as before
        log.exception("world-classify: the desk's reading failed")
        return {}
    return {int(s["id"]): (float(desk.score(s, now)["score"]), s.get("market")) for s in stories}


# ------------------------------------------------------------------------------------------------ spend (D102)
def ist_day(now: datetime) -> str:
    return now.astimezone(IST).date().isoformat()


def caps(env: Optional[Mapping[str, str]] = None) -> Dict[str, int]:
    env = env if env is not None else os.environ
    out = {}
    for task, cap in CD.DAILY_CAP.items():
        raw = str(env.get(CD.CAP_ENV[task], "") or "").strip()
        out[task] = int(raw) if raw.isdigit() else cap
    return out


class Spend:
    """The engine's own day caps and kill switch on Redis (D102), on top of the router's per-provider quota. Fail closed: when Redis cannot be
    read or written, no call is made."""

    def __init__(self, redis: Any, now: Optional[datetime] = None, env: Optional[Mapping[str, str]] = None):
        self.redis = redis
        self.now = now or datetime.now(timezone.utc)
        self.caps = caps(env)
        self.run: Dict[str, int] = {}

    def key(self, task: str) -> str:
        return f"{CD.SPEND_PREFIX}:{task}:{ist_day(self.now)}"

    async def killed(self) -> Optional[str]:
        if self.redis is None:
            return "Redis is not available, so no AI call is made"
        try:
            v = await self.redis.get(CD.KILL_KEY)
        except Exception:
            return "Redis could not be read, so no AI call is made"
        if v:
            return "the kill switch is on (Console > Impact cards)"
        return None

    async def take(self, task: str) -> Tuple[bool, str]:
        why = await self.killed()
        if why:
            return False, why
        if self.run.get(task, 0) >= CD.RUN_CAP[task]:
            return False, f"this run's {CD.RUN_CAP[task]} {task} calls are used"
        try:
            n = int(await self.redis.incr(self.key(task)))
            if n == 1:
                await self.redis.expire(self.key(task), 3 * 86400)
            if n > self.caps[task]:
                await self.redis.decr(self.key(task))
                return False, f"today's {self.caps[task]} {task} calls are used (IST day)"
        except Exception:
            return False, "Redis could not be written, so no AI call is made"
        self.run[task] = self.run.get(task, 0) + 1
        return True, ""

    async def used(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"day": ist_day(self.now), "caps": dict(self.caps), "used": {}, "runCap": dict(CD.RUN_CAP)}
        for task in CD.DAILY_CAP:
            try:
                out["used"][task] = int(await self.redis.get(self.key(task)) or 0)
            except Exception:
                out["used"][task] = None
        out["killed"] = await self.killed()
        return out


async def set_kill(redis: Any, on: bool) -> None:
    if on:
        await redis.set(CD.KILL_KEY, "1")
    else:
        await redis.delete(CD.KILL_KEY)


# ------------------------------------------------------------------------------------------------ the gold set (Part 12's 300 stories)
GOLD_EVENTS = __import__("pathlib").Path(__file__).with_name("gold_events.txt")
RECORDED = __import__("pathlib").Path(__file__).with_name("gold_classify.json")


def gold_labels(path: Any = None) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in (path or GOLD_EVENTS).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        sid, code = line.split()[:2]
        if code != NONE and code not in TYPES:
            raise ValueError(f"{sid}: unknown event type {code!r}")
        if sid in out:
            raise ValueError(f"{sid} is labelled twice")
        out[sid] = code
    return out


def recorded(path: Any = None) -> Dict[str, Any]:
    return jsonx.loads((path or RECORDED).read_bytes())


def replay(answers: Mapping[str, Mapping[str, Any]], provider: str = "recorded") -> Ask:
    """An `ask` that answers from recorded answers (tests and the nightly gold check; no live call): the batch's answers as the model gave them,
    passed through the router's own check (validators.check with the same spec)."""
    from ..ai.router import AI_LABEL, Result, facts_only

    async def ask(task: str, prompt: Prompt, sp: validators.Spec) -> Any:
        ids = re.findall(r"^id (\S+):", prompt.user, re.M)
        text = jsonx.dumps({"stories": [{"id": i, **answers[i]} for i in ids if i in answers]}).decode()
        checked = validators.check(text, sp)
        if checked.problems:
            return facts_only(task, {}, [{"provider": provider, "outcome": "invalid", "detail": "; ".join(checked.problems)[:300]}], checked.problems)
        return Result(task=task, ok=True, facts_only=False, label=AI_LABEL, data=checked.data, text=text, provider=provider, tokens={"calls": 1})
    return ask


async def score_gold(stories: Sequence[Any], dictionary: Any, answers: Optional[Mapping[str, Mapping[str, Any]]] = None,
                     labels: Optional[Mapping[str, str]] = None, tagger: Any = None) -> Dict[str, Any]:
    """The engine on Part 12's gold set: event-type accuracy (against gold_events.txt) and entity-link precision and recall (against the gold
    set's entity labels), with the rules' own share and accuracy and the router's (recorded answers). Driver scores from Part 10's tagger when
    one is given (they decide whether a story with no type phrase goes to the router)."""
    from .impact import Report
    labels = labels if labels is not None else gold_labels()
    answers = answers if answers is not None else recorded()["answers"]
    ents = getattr(dictionary, "entities", {}) or {}
    names = {k: str(v.get("name") or k) for k, v in ents.items()}
    items = []
    for s in stories:
        m = dictionary.match(s.title)
        score = 0.0
        if tagger is not None:
            tags = tagger.tags([Report(title=s.title, india=s.india_outlet, source_id=s.source_id, entities=tuple(sorted(m.entity_ids)))], show_min=0.0)
            score = max((t[1] for t in tags), default=0.0)
        items.append(Item(s.id, s.title, m, (), s.india_outlet, score))
    events, stats = await classify_items(items, replay(answers), names)
    by = {s.id: s for s in stories}
    right = {"rules": [0, 0], "router": [0, 0], "rules-only": [0, 0]}
    tp = fp = fn = 0
    misses = []
    for ev in events:
        want = labels.get(ev.id)
        ok = want == ev.type
        right[ev.method][0] += int(ok)
        right[ev.method][1] += 1
        exp = set(by[ev.id].entities)
        got = set(ev.entities)
        tp += len(exp & got)
        fp += len(got - exp)
        fn += len(exp - got)
        if not ok or got - exp:
            misses.append({"id": ev.id, "title": by[ev.id].title, "method": ev.method, "expected": want, "got": ev.type,
                           "falseLinks": sorted(got - exp)})
    n = len(events)
    correct = sum(v[0] for v in right.values())
    return {"stories": n, "labelled": sum(1 for e in events if e.id in labels),
            "events": {"n": n, "correct": correct, "accuracy": round(correct / n, 3) if n else 0.0,
                       "byRules": {"n": right["rules"][1], "correct": right["rules"][0],
                                   "accuracy": round(right["rules"][0] / right["rules"][1], 3) if right["rules"][1] else None},
                       "byRouter": {"n": right["router"][1], "correct": right["router"][0],
                                    "accuracy": round(right["router"][0] / right["router"][1], 3) if right["router"][1] else None},
                       "rulesOnly": right["rules-only"][1]},
            "links": {"tp": tp, "fp": fp, "fn": fn, "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
                      "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0},
            "dropped": stats["dropped"], "calls": stats["calls"], "misses": misses}


# ------------------------------------------------------------------------------------------------ the job
_PENDING = """
SELECT s.id, s.version, s.title, s.entities, s.outlets, s.official, s.first_seen, s.last_seen, li.country AS lead_country, e.tries
FROM news_stories s
LEFT JOIN news_items li ON li.id = s.lead_item
LEFT JOIN story_events e ON e.story_id = s.id
WHERE s.status IN ('open', 'closed') AND s.last_seen >= $1 AND s.tagged_version = s.version AND (li.id IS NULL OR NOT li.tip_flag)
  AND (e.story_id IS NULL OR e.story_version <> s.version OR e.engine_version <> $2 OR (e.method = 'rules-only' AND e.tries < $3))
ORDER BY s.last_seen DESC, s.id DESC
LIMIT $4
"""

_CARDS_DUE = """
SELECT e.*, s.title, s.version, s.outlets, s.official, s.last_seen, c.story_version AS c_version, c.engine_version AS c_engine,
       c.created_at AS c_at, c.event_type AS c_type
FROM story_events e
JOIN news_stories s ON s.id = e.story_id
LEFT JOIN LATERAL (SELECT story_version, engine_version, created_at, output -> 'event' ->> 'type' AS event_type FROM impact_cards x
                   WHERE x.story_id = e.story_id ORDER BY x.created_at DESC, x.id DESC LIMIT 1) c ON true
WHERE e.gated AND e.engine_version = $1 AND e.story_version = s.version AND e.classified_at >= $2 AND s.status IN ('open', 'closed')
ORDER BY e.top_tier DESC, e.relevance DESC, e.classified_at DESC
LIMIT 60
"""

_UPSERT = """
INSERT INTO story_events (story_id, story_version, engine_version, method, provider, prompt_hash, event_type, family, confidence, actors, places,
                          subjects, dropped, factors, magnitude, scheduled, novelty, india, relevance, gated, top_tier, gate, tries, classified_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15::jsonb, $16, $17, $18, $19, $20, $21, $22::jsonb, $23, $24)
ON CONFLICT (story_id) DO UPDATE SET story_version = EXCLUDED.story_version, engine_version = EXCLUDED.engine_version, method = EXCLUDED.method,
  provider = EXCLUDED.provider, prompt_hash = EXCLUDED.prompt_hash, event_type = EXCLUDED.event_type, family = EXCLUDED.family,
  confidence = EXCLUDED.confidence, actors = EXCLUDED.actors, places = EXCLUDED.places, subjects = EXCLUDED.subjects, dropped = EXCLUDED.dropped,
  factors = EXCLUDED.factors, magnitude = EXCLUDED.magnitude, scheduled = EXCLUDED.scheduled, novelty = EXCLUDED.novelty, india = EXCLUDED.india,
  relevance = EXCLUDED.relevance, gated = EXCLUDED.gated, top_tier = EXCLUDED.top_tier, gate = EXCLUDED.gate, tries = EXCLUDED.tries,
  classified_at = EXCLUDED.classified_at
"""


async def _factor_moves(conn: Any, keys: Iterable[str], today: date) -> Dict[str, Dict[str, Any]]:
    from .offload import factors as F
    from .offload.tasks import known_series
    keys = [k for k in keys if k in F.FACTORS]
    if not keys:
        return {}
    # Every stored figure up to today, as sector_heat does: the gate reads the latest move, and 14a's look-ahead rule (D67) is for past as-of
    # dates. With as_of = today, a factor with a publication lag (Brent: 12 days, EIA posts weekly) lost its newest days and could never be
    # within SIGMA_STALE_DAYS; sigma_move's own staleness check is the limit.
    lag = max(f.pub_lag for f in F.FACTORS.values())
    series = await known_series(conn, today + timedelta(days=lag), today - timedelta(days=420))
    out: Dict[str, Dict[str, Any]] = {}
    for k in keys:
        s = series.get(k) or {}
        m = sigma_move(s.get("points") or [], str(s.get("kind") or "logret"), today)
        if m:
            f = F.FACTORS[k]
            unit = "%" if f.kind == "logret" else "points"
            m.update({"key": k, "label": f.label, "unit": unit, "source": s.get("source") or ""})
            m["line"] = (f"{f.label}: {m['move']:+.2f}{'%' if unit == '%' else ' points'} on {m['date']}, {abs(m['z']):.1f} standard deviations of its "
                         f"daily moves over the previous {m['n']} sessions.")
            out[k] = m
    return out


def _router_ask(store: Any) -> Tuple[Any, Ask]:
    from ..ai.router import Router
    r = Router(store)

    async def ask(task: str, p: Prompt, sp: validators.Spec) -> Any:
        return await r.call(task, p, sp)
    return r, ask


@_ai_feature("world_classify")   # task #794 (F2): its outside AI calls follow this feature's mode
async def run(store: Any, max_minutes: float = 4.0, now: Optional[datetime] = None, ask: Optional[Ask] = None, limit: int = CD.PER_RUN,
              dictionary: Any = None, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """The world-classify job: classify new and changed stories, apply the gate, write the cards that are due. Never fails for want of the AI
    router: the stories keep the rules' reading and the run says why it is waiting."""
    from . import matcher
    from . import impact_v2 as V2
    from . import tag_data as T
    t0 = time.monotonic()
    now = now or datetime.now(timezone.utc)
    deadline = t0 + max_minutes * 60
    spend = Spend(getattr(store, "redis", None), now, env)
    router = None
    if ask is None:
        router, ask = _router_ask(store)
    pool = store.pool
    out: Dict[str, Any] = {"status": "ok", "engine": CD.VERSION, "stories": 0, "rules": 0, "router": 0, "rulesOnly": 0, "dropped": 0, "gated": 0,
                           "top": 0, "cards": {}, "calls": {}, "waiting": ""}
    try:
        async with pool.acquire() as conn:
            pending = [dict(r) for r in await conn.fetch(_PENDING, now - timedelta(hours=CD.WINDOW_H), CD.VERSION, CD.MAX_TRIES, limit)]
        if pending:
            if dictionary is None:
                dictionary = await matcher.load(pool)
            ents = getattr(dictionary, "entities", {}) or {}
            names = {k: str(v.get("name") or k) for k, v in ents.items()}
            kinds = {k: str(v.get("kind") or "") for k, v in ents.items()}
            ids = [int(s["id"]) for s in pending]
            async with pool.acquire() as conn:
                drv: Dict[int, List[Tuple[str, float]]] = {}
                for r in await conn.fetch("SELECT story_id, driver, score FROM story_drivers WHERE story_id = ANY($1::bigint[]) ORDER BY score DESC", ids):
                    drv.setdefault(int(r["story_id"]), []).append((r["driver"], float(r["score"])))
            items = []
            for s in pending:
                d = drv.get(int(s["id"]), [])
                items.append(Item(str(s["id"]), str(s["title"] or ""), dictionary.match(str(s["title"] or "")), tuple(s["entities"] or ()),
                                  (s.get("lead_country") or "") == "IN", max((x[1] for x in d), default=0.0),
                                  tuple(x[0] for x in d if x[1] >= T.SHOW_MIN)))
            events, st = await classify_items(items, ask if time.monotonic() < deadline else None, names, spend)
            out.update({"stories": len(events), "rules": st["rules"], "router": st["router"], "rulesOnly": st["rulesOnly"], "dropped": st["dropped"],
                        "waiting": st["waiting"]})
            out["calls"][TASK] = st["calls"]
            today = now.astimezone(IST).date()
            async with pool.acquire() as conn:
                moves = await _factor_moves(conn, {f for it in items for f in factors_for(it.drivers)}, today)
                seen = await desk_reading(conn, ids, now)
                rows = []
                for s, it, ev in zip(pending, items, events):
                    actors, places, subjects = split_entities(ev.entities, kinds)
                    india, rel = relevance(ev.entities, ents, it.driver_score)
                    facs = factors_for(it.drivers)
                    fm = max((moves[f] for f in facs if f in moves), key=lambda m: abs(m["z"]), default=None)
                    mag = {"figure": figure(it.title), "factor": fm}
                    sigma = fm["z"] if fm else None
                    nov = "preview" if ev.preview else "new"
                    if not ev.preview and ev.type != NONE and actors:
                        prior = await conn.fetchval("SELECT 1 FROM story_events WHERE event_type = $1 AND story_id <> $2 AND classified_at >= $3 "
                                                    "AND actors && $4::text[] LIMIT 1", ev.type, int(s["id"]), now - timedelta(hours=CD.FOLLOW_UP_H), actors)
                        nov = "follow-up" if prior else "new"
                    # the desk's own reading of the story (task #646, D109 and D111): its importance v2 score and the market gate's decision
                    imp, market = seen.get(int(s["id"]), (0.0, None))
                    g = gate(ev.type, rel, sigma, any(e.startswith("co:") for e in ev.entities), imp, market)
                    gd = {**g.as_dict(), "importance": imp, "why": ev.why}
                    tries = (int(s["tries"] or 0) + 1) if ev.method == "rules-only" else 0
                    out["gated"] += int(g.gated)
                    out["top"] += int(g.top)
                    rows.append((int(s["id"]), int(s["version"]), CD.VERSION, ev.method, ev.provider, ev.prompt_hash, ev.type,
                                 str((TYPES.get(ev.type) or {}).get("family") or ""), ev.confidence, actors, places, subjects, ev.dropped[:24], facs,
                                 jsonx.dumps(mag).decode(), ev.type in CD.SCHEDULED, nov, india, rel, g.gated, g.top, jsonx.dumps(gd).decode(), tries, now))
                async with conn.transaction():
                    await conn.executemany(_UPSERT, rows)
        # the cards that are due (this run's gated stories and earlier ones still without a card)
        cards: Dict[str, int] = {}
        if time.monotonic() < deadline:
            async with pool.acquire() as conn:
                due = [dict(r) for r in await conn.fetch(_CARDS_DUE, CD.VERSION, now - timedelta(hours=24))]
                due = [r for r in due if V2.due(None if r["c_at"] is None else {"engine_version": r["c_engine"], "event_type": r["c_type"],
                                                                                   "story_version": r["c_version"], "created_at": r["c_at"]},
                                                r["event_type"], int(r["version"]), now)]
                if due:
                    from .channels import library as load_library
                    lib = await load_library(pool, now)
                    cache: Dict[Any, Any] = {}
                    made = 0
                    for r in due:
                        if made >= CD.CARDS_PER_RUN or time.monotonic() > deadline:
                            break
                        ds = [x["driver"] for x in await conn.fetch("SELECT driver FROM story_drivers WHERE story_id = $1 AND score >= $2 "
                                                                     "ORDER BY score DESC, driver LIMIT 3", int(r["story_id"]), T.SHOW_MIN)]
                        story = {"id": r["story_id"], "version": r["version"], "title": r["title"]}
                        status, why = await V2.make_card(conn, story, r, ds, lib, ask, spend, cache)
                        cards[status] = cards.get(status, 0) + 1
                        if status == "waiting":
                            out["waiting"] = out["waiting"] or why
                            break
                        if status != "no_rule":
                            made += 1
            out["calls"][V2.TASK] = spend.run.get(V2.TASK, 0)
        out["cards"] = cards
        if out["waiting"]:
            out["status"] = "waiting"
    finally:
        if router is not None:
            await router.close()
    out["ms"] = int((time.monotonic() - t0) * 1000)
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO world_classify_runs (run_at, status, waiting, engine, stories, by_rules, by_router, rules_only, dropped_ids, gated, "
                           "cards, calls, ms) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12::jsonb, $13)",
                           now, out["status"], out["waiting"][:300], CD.VERSION, out["stories"], out["rules"], out["router"], out["rulesOnly"],
                           out["dropped"], out["gated"], jsonx.dumps(out["cards"]).decode(), jsonx.dumps(out["calls"]).decode(), out["ms"])
        # the 90-day retention of these runs is enforced nightly by world/retention.py (Part 16, D108), not on every run
        await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, "
                           "updated_at = now()", CD.RUN_META, now.isoformat())
    if sum(v for k, v in out["cards"].items() if k not in ("no_rule", "waiting")):
        try:
            await store.redis.incr(V2.GEN_KEY)
        except Exception:   # nosec B110 - the reader's copy expires within a minute anyway
            pass
    return out


async def record_gold(store: Any, path: Any = None) -> Dict[str, Any]:
    """Replace the recorded classify answers with a live provider's, through the AI router (the same prompt, checks and spend guard as the job).
    Run by hand (`python -m finlit.worker world-classify-record`); the gold check then measures the live provider."""
    from . import gold, matcher
    from .impact import Report, load_tagger
    dictionary = await matcher.load(store.pool)
    async with store.pool.acquire() as conn:
        tagger = await load_tagger(conn)
    names = {k: str(v.get("name") or k) for k, v in (dictionary.entities or {}).items()}
    items = []
    for s in gold.load():
        m = dictionary.match(s.title)
        tags = tagger.tags([Report(title=s.title, india=s.india_outlet, source_id=s.source_id, entities=tuple(sorted(m.entity_ids)))], show_min=0.0)
        items.append(Item(s.id, s.title, m, (), s.india_outlet, max((t[1] for t in tags), default=0.0)))
    got: Dict[str, Dict[str, Any]] = {}
    provider: Dict[str, Optional[str]] = {"id": None}

    def keep(res: Any, n: int) -> None:
        if getattr(res, "ok", False):
            provider["id"] = res.provider
            for row in (res.data or {}).get("stories") or ():
                got[str(row["id"])] = {"type": row["type"], "entities": list(row.get("entities") or []), "confidence": row["confidence"]}
    router, ask = _router_ask(store)
    try:
        spend = Spend(store.redis)
        spend.run = {TASK: -10}            # a by-hand recording may use more than one run's calls (the day's cap still holds)
        _, st = await classify_items(items, ask, names, spend, on_call=keep)
    finally:
        await router.close()
    if not got:
        return {"status": "waiting", "why": st["waiting"] or "no answer", "recorded": 0}
    doc = {"version": gold.VERSION, "engine": CD.VERSION, "how": f"Recorded through the AI router from provider {provider['id']} on "
           f"{datetime.now(timezone.utc).date().isoformat()} (world-classify-record).", "answers": got}
    (path or RECORDED).write_text(jsonx.dumps(doc, option=jsonx.OPT_INDENT_2).decode() + "\n", encoding="utf-8")
    return {"status": "ok", "recorded": len(got), "provider": provider["id"], "calls": st["calls"]}
