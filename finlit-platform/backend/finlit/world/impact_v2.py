"""The impact engine v2, part two: the evidenced cards of the stories that pass the importance gate (Global Desk Part 15, docs/WORLD.md, task
#643; D100 to D103). Event typing and the gate: world/classify.py. The reader's route: world/impact_api.py; the review queue:
world/impact_v2_api.py.

For a gated story, FinLit gathers the evidence first, every item with an id the answer must cite:
  R<n>  a channel rule of Part 9's library for a driver Part 10 tagged on the story (the rule's own line, why, strength and caveat)
  S<n>  a statistic from Part 14 for the rule's sector: the sector's co-movement with the driver's series (250 sessions), the sector's analog
        episodes for the move's direction (5 sessions), or its event-study figure for the event's kind; each line written from SQL by Part 14's
        own describe functions
  X<n>  a disclosed company fact of Part 13 (company_exposure, status verified: the quote was found on the page and an administrator accepted
        it), for a company the story names or one of the largest in a rule's sector with a fact of the kind the driver reaches
Then the AI router (task `impact_card`) is asked for one plain sentence a rule and a company fact, each citing the evidence ids it rests on, and
echoing the rule's effect for the direction of this move (worked out from the factor's measured move, else the headline's words, else the move
the rule is written for). FinLit's checks, in order:
  1. the router's own: the strict schema; no figure at all in the model's text (every number on the card is filled from SQL); the advice-word
     linter (a failure retries once on the next provider, then the facts-only floor, which writes an "insufficient evidence" card);
  2. citations: an id that was not offered is removed; a line that does not cite its own rule (or a company line its fact and a rule) is dropped
     as uncited; no claim survives without a citation;
  3. the sign: a line whose effect differs from the rule's for this move fails the whole card ("insufficient evidence"): the model may not turn a
     headwind into a tailwind;
  4. causal and forecast words (will, likely, cause, rally, ...): the line is dropped (no causal claim beyond the rule's mechanism);
  5. the linter again on every string of the built card; a slip makes the card lint_failed, never shown.
Status: published ("AI-assisted · not reviewed"), review (top-tier events wait for an administrator; readers see the v1 card meanwhile), approved
("AI-assisted · reviewed"), rejected (with the reason), insufficient, lint_failed. Every card is kept in impact_cards (migration 216) with the engine
version, provider, prompt hash, evidence ids and evidence, the answer, the card, the lint result, the status and the reviewer.

Confidence tiers (D101), per sector line, from explicit criteria; the card's tier is its lowest line's:
  High    a direct or clear rule (strength strong) AND the sector's co-movement with the driver's series has |t| >= 2, the sign the rule names, and
          that sign held in at least 4 of 5 blocks
  Medium  the rule AND one agreeing statistic (co-movement |t| >= 2 with the rule's sign, or N >= 8 analog episodes with a median in the rule's
          direction) or a disclosed fact of a company in the sector
  Low     the rule alone
Describes; never advises: no buy, sell, hold, target, "best" or direction call. Information only, not investment advice.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import jsonx
from .. import taxonomy as tx
from ..ai import validators
from ..ai.clients import Prompt
from . import wording as W
from . import classify_data as CD
from . import entity_data as ED

log = logging.getLogger("finlit.world.impact_v2")

ENGINE = CD.VERSION
TASK = "impact_card"
GEN_KEY = "world:impact:v2gen"
MAX_RULES = 6
MAX_FACTS = 6
FACTS_PER_TARGET = 2
CARD_REFRESH_H = 12                 # a new card for a story at most this often, unless its event type changed
T_MIN = 2.0                         # |t| of a co-movement that counts as agreeing (D101)
STABLE_MIN = 0.8                    # the sign held in at least 4 of 5 blocks
ANALOG_N_MIN = 8                    # Part 14's own N floor
LABEL_NOT_REVIEWED = W.LABEL_AI_NOT_REVIEWED   # D5, from the one wording module (Part 16)
LABEL_REVIEWED = W.LABEL_AI_REVIEWED
TITLE = "Impact card"
INSUFFICIENT = "Insufficient evidence"
INSUFFICIENT_WHY = ("FinLit could not write an evidenced card for this story: no statement passed every check (each must cite FinLit's evidence, "
                    "keep the rule's direction and use no figures of its own). The rule-based card below is complete.")
TIER_LABEL = {"high": "High confidence", "medium": "Medium confidence", "low": "Low confidence"}
TIER_RANK = {"low": 0, "medium": 1, "high": 2}
CRITERIA = (
    ("high", "High: a direct link in FinLit's channel rules, and the sector moved with the driver's series in the rule's direction over the last "
             "250 sessions (t of at least 2), with that sign holding in at least 4 of 5 blocks."),
    ("medium", "Medium: the rule plus one agreeing figure: that co-movement (t of at least 2, the rule's sign), at least 8 past episodes with a "
               "median in the rule's direction, or a disclosed fact of a company in the sector."),
    ("low", "Low: the rule alone, with no agreeing figure yet."),
)
CAVEATS = (
    "Written with the AI router from FinLit's evidence only: each statement cites the rule, figure or filing it rests on, and figures are FinLit's own.",
    "The figures describe the past; they are not a forecast and do not say the event will move any price.",
    "A company's own exposure decides how it is affected: its costs, prices, hedges and debt.",
)
DISCLAIMER = ("Describes how this kind of event has tended to reach Indian sectors, from FinLit's rules, statistics and company filings; not a "
              "recommendation. Information only, not investment advice.")
KIND_LABEL = {"rule": "Channel rule", "beta": "Co-movement", "analog": "Past episodes", "event": "Event study", "exposure": "Company filing"}
NOVELTY_LABEL = {"new": "New", "follow-up": "Follow-up", "preview": "Preview"}
LEVEL_LABEL = {"large": "Large move", "notable": "Notable move", "small": "Ordinary move"}
FLIP = {"tailwind": "headwind", "headwind": "tailwind", "mixed": "mixed"}
EFFECT_LABEL = {"tailwind": "Tailwind", "headwind": "Headwind", "mixed": "Mixed"}

# The exposure kinds each driver reaches (Part 13's types)
DRIVER_EXPOSURE: Dict[str, Tuple[str, ...]] = {
    "crude-oil": ("input_import_share", "pricing_regime"), "opec": ("input_import_share", "pricing_regime"),
    "rupee": ("export_share", "debt_fx", "fx_hedge", "revenue_geo"), "broad-dollar": ("debt_fx", "export_share", "fx_hedge"),
    "us-tariffs": ("revenue_geo", "export_share"), "it-peers": ("revenue_geo", "customer_concentration"), "usfda": ("usfda_sites",),
    "china-api": ("input_import_share",), "china-steel": ("input_import_share", "pricing_regime"), "gas-lng": ("input_import_share", "pricing_regime"),
    "us-fed": ("debt_fx",), "us-yields": ("debt_fx",), "palm-oil": ("input_import_share",), "base-metals": ("input_import_share", "pricing_regime"),
    "eu-cbam": ("revenue_geo", "export_share"), "shipping-chokepoints": ("export_share", "input_import_share"),
}

# Causal and forecast words a model's sentence may not use (D100: no causal claim beyond the rule's mechanism, no direction call). Part 16
# (D105) moved the list to world/wording.py (MODEL_CAUSAL), word for word.
CAUSAL = W.MODEL_CAUSAL


def wording_problems(text: str) -> List[str]:
    """The desk's wording rules (Part 0's advice words, opening calls and forecasts, ranking words) on a string of the card (Part 16)."""
    return W.check(text, "desk")
FIGURE = re.compile(r"\d")

CARD_SCHEMA: Dict[str, Any] = {
    "type": "object", "required": ["sectors", "companies"], "additionalProperties": False,
    "properties": {
        "sectors": {"type": "array", "maxItems": MAX_RULES, "items": {
            "type": "object", "required": ["rule", "effect", "text", "cites"], "additionalProperties": False,
            "properties": {"rule": {"type": "string", "maxLength": 8}, "effect": {"type": "string", "enum": ["tailwind", "headwind", "mixed"]},
                           "text": {"type": "string", "minLength": 20, "maxLength": 260},
                           "cites": {"type": "array", "maxItems": 8, "items": {"type": "string", "maxLength": 8}}}}},
        "companies": {"type": "array", "maxItems": MAX_FACTS, "items": {
            "type": "object", "required": ["fact", "rule", "text", "cites"], "additionalProperties": False,
            "properties": {"fact": {"type": "string", "maxLength": 8}, "rule": {"type": "string", "maxLength": 8},
                           "text": {"type": "string", "minLength": 20, "maxLength": 260},
                           "cites": {"type": "array", "maxItems": 8, "items": {"type": "string", "maxLength": 8}}}}},
    },
}

SYSTEM = (
    "You write short, plain statements for FinLit's impact card about a news event, using ONLY the evidence given, each item with an id (R: a "
    "channel rule written by FinLit's team; S: a statistic computed by FinLit; X: a fact a company disclosed in its filing). For each rule R "
    "given, one sentence (at most 40 words) on how this event reaches that sector through the rule's channel, as the rule describes it; give "
    "the rule's effect exactly as stated for this move; cite the rule's id and any S ids for that sector you rely on. For each company fact X "
    "given, one sentence on what that fact means for the rule's channel, citing the X id and its rule id. Rules: no figures or digits at all "
    "(FinLit shows the figures); no forecast and no cause beyond the rule's mechanism (never will, likely, expected, cause, rally, crash); "
    "describe, never advise (never buy, sell, hold, target, best, opportunity); cite only the ids given. Answer with JSON only: "
    "{\"sectors\": [{\"rule\", \"effect\", \"text\", \"cites\"}], \"companies\": [{\"fact\", \"rule\", \"text\", \"cites\"}]}.")


# ------------------------------------------------------------------------------------------------ evidence
@dataclass
class Evidence:
    items: List[Dict[str, Any]] = field(default_factory=list)        # [{id, kind, ref, line, ...}]
    rules: Dict[str, Dict[str, Any]] = field(default_factory=dict)   # R id -> {rule, driver, expected, sectorCode, stats: [S ids], ...}
    facts: Dict[str, Dict[str, Any]] = field(default_factory=dict)   # X id -> {symbol, name, fact, rules: [R ids], ...}

    def ids(self) -> List[str]:
        return [i["id"] for i in self.items]

    def add(self, kind: str, ref: str, line: str, **extra: Any) -> str:
        prefix = {"rule": "R", "exposure": "X"}.get(kind, "S")
        n = sum(1 for i in self.items if i["id"][0] == prefix) + 1
        eid = f"{prefix}{n}"
        self.items.append({"id": eid, "kind": kind, "kindLabel": KIND_LABEL[kind], "ref": ref, "line": line, **extra})
        return eid

    def as_json(self) -> Dict[str, Any]:
        return {"items": self.items, "rules": self.rules, "facts": self.facts}

    @classmethod
    def from_json(cls, d: Mapping[str, Any]) -> "Evidence":
        return cls(list(d.get("items") or []), dict(d.get("rules") or {}), dict(d.get("facts") or {}))


def expected_effect(effect: str, sign: int) -> str:
    """The rule's effect for this move: as written when the move is the rule's own (or cannot be told), flipped when it is the other way."""
    return FLIP[effect] if sign < 0 else effect


def tier_of(rule: Mapping[str, Any], stats: Sequence[Mapping[str, Any]], has_fact: bool, expected: str) -> Tuple[str, List[str]]:
    """A sector line's tier and the criteria it met (D101). stats: the S items for the line's sector, each with its kind and figures."""
    want = 1 if expected == "tailwind" else -1 if expected == "headwind" else 0
    why: List[str] = [f"Channel rule: {str(rule.get('strengthLabel') or rule.get('strength') or '').lower() or 'linked'}"]
    beta_ok = stable = analog_ok = False
    for s in stats:
        if s["kind"] == "beta" and s.get("status") == "ok" and want:
            agrees = (s.get("beta") or 0) * want > 0 and abs(s.get("t") or 0) >= T_MIN
            if agrees:
                beta_ok = True
                stable = stable or (s.get("signStability") or 0) >= STABLE_MIN
        elif s["kind"] in ("analog", "event") and s.get("status") == "ok" and want:
            if (s.get("n") or 0) >= ANALOG_N_MIN and (s.get("median") or 0) * want > 0:
                analog_ok = True
    if beta_ok:
        why.append("co-movement with the driver's series agrees (t of at least 2)" + (", sign held in at least 4 of 5 blocks" if stable else ""))
    if analog_ok:
        why.append(f"at least {ANALOG_N_MIN} past episodes with a median in the rule's direction")
    if has_fact:
        why.append("a disclosed fact of a company in the sector")
    if rule.get("strength") == "strong" and beta_ok and stable:
        return "high", why
    if beta_ok or analog_ok or has_fact:
        return "medium", why
    if not want:
        why.append("a mixed rule: no figure can agree with it")
    return "low", why


# ------------------------------------------------------------------------------------------------ the prompt
def prompt_for(headline: str, event: Mapping[str, Any], ev: Evidence, move_line: str) -> Prompt:
    lines = [f"Headline: {headline}", f"Event type: {event.get('name') or event.get('type')}", f"Move: {move_line}", "", "Evidence:"]
    for it in ev.items:
        extra = ""
        if it["kind"] == "rule":
            r = ev.rules[it["id"]]
            extra = f" [sector: {r['target']}; effect for this move: {r['expected']}; statistics: {', '.join(r['stats']) or 'none'}]"
        elif it["kind"] == "exposure":
            f = ev.facts[it["id"]]
            extra = f" [company: {f['name']}; rules: {', '.join(f['rules'])}]"
        lines.append(f"{it['id']} ({it['kindLabel']}): {it['line']}{extra}")
    return Prompt(system=SYSTEM, user="\n".join(lines), max_tokens=1400, json=True, temperature=0.1)


def prompt_hash(p: Prompt) -> str:
    return hashlib.sha256((p.system + "\x00" + p.user).encode()).hexdigest()[:16]


def names_of(ev: Optional["Evidence"]) -> List[str]:
    """The sector and company names on offer: the only place a digit may appear in a model's sentence ("2/3 Wheelers")."""
    if ev is None:
        return []
    return sorted({str(r["target"]) for r in ev.rules.values()} | {str(f["name"]) for f in ev.facts.values()}, key=len, reverse=True)


def names_from_card(card: Mapping[str, Any]) -> List[str]:
    """The same names, from a built card (the nightly audit re-lints stored cards)."""
    return sorted({str(s.get("target") or "") for s in card.get("sectors") or ()} | {str(c.get("name") or "") for c in card.get("companies") or ()}
                  - {""}, key=len, reverse=True)


def has_figure(text: str, names: Sequence[str]) -> bool:
    t = text
    for n in names:
        t = t.replace(n, " ")
    return FIGURE.search(t) is not None


def spec(ev: Optional["Evidence"] = None) -> validators.Spec:
    """The router's check: the strict schema, no figure in any text but those in an offered sector or company name, the wording linter. The ids
    and effect codes are not prose: they are skipped by the text checks."""
    return validators.Spec(schema=CARD_SCHEMA, facts={"names": names_of(ev)}, entity_keys=("rule", "fact", "cites", "effect"), wording=True)


# ------------------------------------------------------------------------------------------------ checking the answer
@dataclass
class Checked:
    sectors: List[Dict[str, Any]]
    companies: List[Dict[str, Any]]
    counts: Dict[str, int]
    sign: List[str]
    notes: List[str]


def check_answer(data: Mapping[str, Any], ev: Evidence) -> Checked:
    """FinLit's own checks on an answer that passed the router's (steps 2 to 4 above)."""
    offered = set(ev.ids())
    counts = {"lines": 0, "kept": 0, "uncited": 0, "unknownIds": 0, "causal": 0, "figures": 0, "wording": 0, "sign": 0, "duplicate": 0}
    sectors: List[Dict[str, Any]] = []
    companies: List[Dict[str, Any]] = []
    sign: List[str] = []
    notes: List[str] = []
    seen_rules: set = set()
    names = names_of(ev)
    for row in data.get("sectors") or ():
        counts["lines"] += 1
        cites = [c for c in dict.fromkeys(row.get("cites") or ()) if c in offered]
        counts["unknownIds"] += len(set(row.get("cites") or ()) - offered)
        rid = row.get("rule")
        text = " ".join(str(row.get("text") or "").split())
        if rid not in ev.rules or rid not in cites:
            counts["uncited"] += 1
            notes.append(f"a statement for {rid!r} did not cite its rule: dropped")
            continue
        if rid in seen_rules:
            counts["duplicate"] += 1
            continue
        if row.get("effect") != ev.rules[rid]["expected"]:
            counts["sign"] += 1
            sign.append(f"{rid}: {row.get('effect')} against the rule's {ev.rules[rid]['expected']} for this move")
            continue
        if has_figure(text, names):
            counts["figures"] += 1
            notes.append(f"{rid}: a figure in the model's text: dropped")
            continue
        if CAUSAL.search(text):
            counts["causal"] += 1
            notes.append(f"{rid}: a causal or forecast word ({CAUSAL.search(text).group(0)!r}): dropped")
            continue
        if wording_problems(text):
            counts["wording"] += 1
            notes.append(f"{rid}: advice wording: dropped")
            continue
        seen_rules.add(rid)
        counts["kept"] += 1
        sectors.append({"rule": rid, "effect": row["effect"], "text": text,
                        "cites": [c for c in cites if c == rid or c in ev.rules[rid]["stats"] or c[0] == "X"]})
    seen_facts: set = set()
    for row in data.get("companies") or ():
        counts["lines"] += 1
        cites = [c for c in dict.fromkeys(row.get("cites") or ()) if c in offered]
        counts["unknownIds"] += len(set(row.get("cites") or ()) - offered)
        xid, rid = row.get("fact"), row.get("rule")
        text = " ".join(str(row.get("text") or "").split())
        if xid not in ev.facts or xid not in cites or rid not in ev.facts[xid]["rules"] or rid not in cites:
            counts["uncited"] += 1
            notes.append(f"a company statement for {xid!r} did not cite its fact and rule: dropped")
            continue
        if xid in seen_facts or rid not in seen_rules:
            counts["duplicate" if xid in seen_facts else "uncited"] += 1
            continue
        if has_figure(text, names):
            counts["figures"] += 1
            continue
        if CAUSAL.search(text):
            counts["causal"] += 1
            continue
        if wording_problems(text):
            counts["wording"] += 1
            continue
        seen_facts.add(xid)
        counts["kept"] += 1
        companies.append({"fact": xid, "rule": rid, "text": text, "cites": [xid, rid]})
    return Checked(sectors, companies, counts, sign, notes)


# ------------------------------------------------------------------------------------------------ building the card
def strings(v: Any, skip: Tuple[str, ...] = ("id", "cites", "rule", "fact", "ref", "href", "url", "symbol", "code", "type", "effect", "tier",
                                              "kind", "level", "driver", "channel", "status", "sectorCode", "family", "novelty", "date")) -> List[str]:
    out: List[str] = []
    if isinstance(v, str):
        out.append(v)
    elif isinstance(v, dict):
        for k, x in v.items():
            if k not in skip:
                out += strings(x, skip)
    elif isinstance(v, list):
        for x in v:
            out += strings(x, skip)
    return out


def lint(card: Mapping[str, Any], ai_texts: Sequence[str], names: Sequence[str] = ()) -> Dict[str, Any]:
    """The desk's wording linter (world/wording.py: advice, opening calls and forecasts, ranking) on every string of the card, and the causal and figure checks on the model's own sentences (D100)."""
    texts = strings(card)
    probs: List[Dict[str, str]] = []
    for t in texts:
        for p in wording_problems(t):
            probs.append({"text": t[:120], "problem": p})
    for t in ai_texts:
        m = CAUSAL.search(t)
        if m:
            probs.append({"text": t[:120], "problem": f"causal or forecast word: {m.group(0).lower()}"})
        if has_figure(t, names):
            probs.append({"text": t[:120], "problem": "a figure in AI text"})
    return {"checked": len(texts), "aiTexts": len(ai_texts), "problems": probs, "ok": not probs}


def event_block(event: Mapping[str, Any]) -> Dict[str, Any]:
    t = event.get("event_type") or event.get("type") or "none"
    meta = next((e for e in ED.EVENT_TYPES if e["code"] == t), None)
    mag = event.get("magnitude") or {}
    if isinstance(mag, (str, bytes)):
        mag = jsonx.loads(mag)
    f = mag.get("factor") or None
    nov = event.get("novelty") or "new"
    return {"type": t, "name": meta["name"] if meta else "No event type", "family": meta["family"] if meta else "",
            "priority": bool(meta and meta.get("priority")), "scheduled": bool(event.get("scheduled")),
            "scheduledLabel": "Scheduled release or meeting" if event.get("scheduled") else "Unscheduled",
            "novelty": nov, "noveltyLabel": NOVELTY_LABEL.get(nov, nov), "figure": mag.get("figure"),
            "magnitude": f, "magnitudeLabel": LEVEL_LABEL.get((f or {}).get("level"), "Not measured") if f else "Not measured"}


def build(story: Mapping[str, Any], event: Mapping[str, Any], ev: Evidence, checked: Checked, move: Mapping[str, Any]) -> Dict[str, Any]:
    """The card from FinLit's evidence and the checked sentences. Every figure comes from the evidence lines (SQL), never from the model."""
    by_id = {i["id"]: i for i in ev.items}
    sectors = []
    for s in checked.sectors:
        r = ev.rules[s["rule"]]
        stats = [by_id[x] for x in r["stats"] if x in by_id]
        has_fact = any(s["rule"] in f["rules"] for f in ev.facts.values())
        tier, why = tier_of(r, stats, has_fact, r["expected"])
        sectors.append({"id": s["rule"], "ruleId": r["ruleId"], "driver": r["driver"], "driverName": r["driverName"], "channel": r["channel"],
                        "channelName": r["channelName"], "target": r["target"], "level": r["level"], "levelLabel": r["levelLabel"],
                        "sector": r.get("sector") or r["target"], "effect": s["effect"], "effectLabel": EFFECT_LABEL[s["effect"]],
                        "ruleLine": r["line"], "why": r["why"], "caveat": r.get("caveat") or "", "text": s["text"], "tier": tier,
                        "tierLabel": TIER_LABEL[tier], "tierWhy": why, "cites": s["cites"],
                        "stats": [{"id": x["id"], "kindLabel": x["kindLabel"], "line": x["line"]} for x in stats], "pulse": r.get("pulse")})
    companies = []
    for c in checked.companies:
        f = ev.facts[c["fact"]]
        companies.append({"id": c["fact"], "symbol": f["symbol"], "name": f["name"], "href": f"/stocks/{f['symbol']}", "rule": c["rule"],
                          "target": ev.rules[c["rule"]]["target"], "fact": f["fact"], "text": c["text"], "cites": c["cites"]})
    tier = min((s["tier"] for s in sectors), key=lambda t: TIER_RANK[t]) if sectors else "low"
    used = {x for s in sectors for x in s["cites"]} | {x for c in companies for x in c["cites"]}
    return {"engine": ENGINE, "title": TITLE, "state": "card", "storyId": int(story["id"]), "event": event_block(event), "move": dict(move),
            "sectors": sectors, "companies": companies,
            "evidence": [{"id": i["id"], "kind": i["kind"], "kindLabel": i["kindLabel"], "line": i["line"], **({"source": i["source"]} if i.get("source") else {})}
                         for i in ev.items if i["id"] in used],
            "tier": tier, "tierLabel": TIER_LABEL[tier], "criteria": [c for _, c in CRITERIA], "caveats": list(CAVEATS), "disclaimer": DISCLAIMER}


def insufficient(story: Mapping[str, Any], event: Mapping[str, Any], reason: str) -> Dict[str, Any]:
    return {"engine": ENGINE, "title": INSUFFICIENT, "state": "insufficient", "storyId": int(story["id"]), "event": event_block(event),
            "why": INSUFFICIENT_WHY, "reason": reason, "disclaimer": DISCLAIMER}


@dataclass
class Outcome:
    status: str
    output: Dict[str, Any]
    lint: Dict[str, Any]
    reason: str
    answer: Any
    counts: Dict[str, int]


def decide(story: Mapping[str, Any], event: Mapping[str, Any], ev: Evidence, res: Any, move: Mapping[str, Any], top: bool) -> Outcome:
    """From the router's result to the card and its status (no database: the fixtures and the job share it)."""
    if not getattr(res, "ok", False):
        out = insufficient(story, event, "no answer passed the AI router's checks (facts only)")
        return Outcome("insufficient", out, lint(out, []), "facts only: " + "; ".join((getattr(res, "problems", None) or [])[:3])[:300], None, {})
    checked = check_answer(res.data or {}, ev)
    if checked.sign:
        out = insufficient(story, event, "the direction of a statement differs from FinLit's rule for this move")
        return Outcome("insufficient", out, lint(out, []), "sign: " + "; ".join(checked.sign)[:300], res.data, checked.counts)
    if not checked.sectors:
        out = insufficient(story, event, "no statement cited its evidence")
        return Outcome("insufficient", out, lint(out, []), "uncited: " + "; ".join(checked.notes)[:300], res.data, checked.counts)
    card = build(story, event, ev, checked, move)
    lt = lint(card, [s["text"] for s in card["sectors"]] + [c["text"] for c in card["companies"]], names_of(ev))
    if not lt["ok"]:
        return Outcome("lint_failed", card, lt, "the linter found: " + "; ".join(p["problem"] for p in lt["problems"])[:300], res.data, checked.counts)
    return Outcome("review" if top else "published", card, lt, "; ".join(checked.notes)[:300], res.data, checked.counts)


# ------------------------------------------------------------------------------------------------ gathering from the database
_NSE_COL = {"sector": "c.sector", "industry": "c.industry", "basic_industry": "c.basic_industry"}
_SECTOR_OF = """
SELECT sm.sector_code, max(sm.name) AS name, count(*) AS n, sum(count(*)) OVER () AS total
FROM company_classification c
JOIN company_sector_mapping csm ON csm.symbol = c.symbol AND csm.is_primary AND csm.effective_to IS NULL
JOIN sector_master sm ON sm.id = csm.sector_id
WHERE regexp_replace(replace(lower(CASE $1::text WHEN 'sector' THEN c.sector WHEN 'industry' THEN c.industry ELSE c.basic_industry END), ' and ', ' & '),
                     '[^a-z0-9&]', '', 'g') = $2
GROUP BY sm.sector_code ORDER BY n DESC, sm.sector_code LIMIT 1
"""
_TARGET_FACTS = """
SELECT e.*, COALESCE(co.name, e.symbol) AS company
FROM company_exposure e
JOIN company_classification c ON c.symbol = e.symbol
LEFT JOIN companies co ON co.symbol = e.symbol
LEFT JOIN listing_quotes q ON q.symbol = e.symbol
WHERE e.status = 'verified' AND e.type = ANY($3::text[])
  AND regexp_replace(replace(lower(CASE $1::text WHEN 'sector' THEN c.sector WHEN 'industry' THEN c.industry ELSE c.basic_industry END), ' and ', ' & '),
                     '[^a-z0-9&]', '', 'g') = $2
ORDER BY q.market_cap DESC NULLS LAST, e.symbol, e.fy DESC, e.id
LIMIT $4
"""
_NAMED_FACTS = """
SELECT e.*, COALESCE(co.name, e.symbol) AS company FROM company_exposure e LEFT JOIN companies co ON co.symbol = e.symbol
WHERE e.status = 'verified' AND e.symbol = ANY($1::text[]) AND e.type = ANY($2::text[]) ORDER BY e.symbol, e.fy DESC, e.id LIMIT 12
"""


async def sector_code(conn: Any, level: str, name: str, cache: Dict[Tuple[str, str], Optional[Dict[str, Any]]]) -> Optional[Dict[str, Any]]:
    """The FinLit sector most of an NSE node's companies are mapped to (at least 3 companies and half of them), for Part 14's figures."""
    k = (level, name)
    if k not in cache:
        r = await conn.fetchrow(_SECTOR_OF, level, tx.key(name))
        cache[k] = ({"code": r["sector_code"], "name": r["name"]} if r is not None and r["n"] >= 3 and r["n"] * 2 >= r["total"] else None)
    return cache[k]


async def gather(conn: Any, story: Mapping[str, Any], event: Mapping[str, Any], drivers: Sequence[str], library: Mapping[str, Any],
                 sign: Dict[str, int], cache: Dict[Any, Any]) -> Evidence:
    """The evidence for one gated story (D100): rules of its tagged drivers (strongest first), Part 14's figures for each rule's sector, and
    disclosed company facts."""
    from . import analogs_api as AA
    from . import betas_api as BA
    from ..world.exposure import public_fact
    ev = Evidence()
    by_code = {d["code"]: d for d in library.get("drivers") or ()}
    snaps = cache.setdefault("snaps", {})
    if "beta" not in snaps:
        b = await conn.fetchrow(BA.NEWEST)
        a = await conn.fetchrow(AA.NEWEST)
        snaps["beta"], snaps["analog"] = (b["snapshot_id"] if b else None), (a["snapshot_id"] if a else None)
    picked: List[Tuple[str, Dict[str, Any], Dict[str, Any], Dict[str, Any]]] = []
    for code in drivers:
        d = by_code.get(code)
        if d is None:
            continue
        rules = [(c, r) for c in d.get("channels") or () for r in c.get("rules") or ()]
        rules.sort(key=lambda cr: (("strong", "moderate", "weak").index(cr[1]["strength"]) if cr[1]["strength"] in ("strong", "moderate", "weak") else 3,
                                   cr[1]["name"]))
        for c, r in rules[:4]:
            if len(picked) < MAX_RULES:
                picked.append((code, d, c, r))
    kind_of_event = CD.EVENT_KIND_OF.get(str(event.get("event_type") or ""))
    for code, d, c, r in picked:
        s = sign.get(code, 0)
        rid = ev.add("rule", f"rule:{r['id']}", r["line"])
        fs = await sector_code(conn, r["level"], r["name"], cache.setdefault("sectors", {}))
        stats: List[str] = []
        factor = CD.DRIVER_FACTOR.get(code)
        if fs and factor and snaps["beta"]:
            b = await conn.fetchrow("SELECT * FROM factor_betas WHERE snapshot_id = $1 AND entity_type = 'sector' AND entity = $2 AND factor = $3 "
                                    "AND win = 250", snaps["beta"], fs["code"], factor)
            if b is not None:
                b = dict(b)
                stats.append(ev.add("beta", f"beta:{snaps['beta']}:{fs['code']}:{factor}:250", BA.describe(b, fs["name"]), status=b["status"],
                                    beta=b["beta"], t=b["t_stat"], signStability=b["sign_stability"], n=b["n"], sectorCode=fs["code"]))
        trig = CD.TRIGGER_OF.get((factor or "", -1 if s < 0 else 1)) if factor else None
        if fs and trig and snaps["analog"]:
            a = await conn.fetchrow("SELECT * FROM analog_stats WHERE snapshot_id = $1 AND trigger = $2 AND entity_type = 'sector' AND entity = $3 "
                                    "AND horizon = 5", snaps["analog"], trig, fs["code"])
            if a is not None:
                a = dict(a)
                stats.append(ev.add("analog", f"analog:{snaps['analog']}:{trig}:{fs['code']}:5", AA.analog_line(a, fs["name"]), status=a["status"],
                                    n=a["n"], median=a["median"], sectorCode=fs["code"]))
        if fs and kind_of_event and snaps["analog"]:
            e = await conn.fetchrow("SELECT * FROM event_study_stats WHERE snapshot_id = $1 AND event_kind = $2 AND entity_type = 'sector' "
                                    "AND entity = $3 AND win = '0_5'", snaps["analog"], kind_of_event, fs["code"])
            if e is not None:
                e = dict(e)
                stats.append(ev.add("event", f"event:{snaps['analog']}:{kind_of_event}:{fs['code']}:0_5", AA.event_line(e, fs["name"]),
                                    status=e["status"], n=e["n"], median=e["median_car"], sectorCode=fs["code"]))
        ev.rules[rid] = {"ruleId": r["id"], "driver": code, "driverName": d["name"], "channel": c["code"], "channelName": c["name"],
                         "target": r["name"], "level": r["level"], "levelLabel": r["levelLabel"], "sector": r.get("sector"),
                         "effect": r["effect"], "expected": expected_effect(r["effect"], s), "strength": r["strength"],
                         "strengthLabel": r.get("strengthLabel"), "line": r["line"], "why": r["why"], "caveat": r.get("caveat") or "",
                         "pulse": r.get("pulse"), "sectorCode": fs["code"] if fs else None, "stats": stats}
    # disclosed company facts: the companies the story names, then the largest of each rule's sector with a fact of the driver's kinds
    named = [e.split(":", 1)[1] for e in (event.get("actors") or []) + (event.get("subjects") or []) if str(e).startswith("co:")]
    seen: set = set()

    def add_fact(row: Mapping[str, Any], rids: List[str]) -> None:
        if len(ev.facts) >= MAX_FACTS or row["id"] in seen or not rids:
            return
        seen.add(row["id"])
        pf = public_fact(dict(row))
        xid = ev.add("exposure", f"exposure:{row['id']}", f"{row['company']}: {pf['line']}",
                     source={"url": pf["source"]["url"], "title": pf["source"]["title"], "page": pf["source"]["page"]})
        ev.facts[xid] = {"symbol": row["symbol"], "name": row["company"], "fact": pf, "rules": rids}

    rule_ids = list(ev.rules)
    if named:
        kinds = sorted({k for code in drivers for k in DRIVER_EXPOSURE.get(code, ())})
        if kinds:
            for row in await conn.fetch(_NAMED_FACTS, named, kinds):
                add_fact(row, [rid for rid in rule_ids if row["type"] in DRIVER_EXPOSURE.get(ev.rules[rid]["driver"], ())])
    for rid in rule_ids:
        r = ev.rules[rid]
        kinds = list(DRIVER_EXPOSURE.get(r["driver"], ()))
        if not kinds or len(ev.facts) >= MAX_FACTS:
            continue
        for row in await conn.fetch(_TARGET_FACTS, r["level"], tx.key(r["target"]), kinds, FACTS_PER_TARGET):
            add_fact(row, [rid])
    return ev


def move_of(title: str, drivers: Sequence[str], magnitude: Mapping[str, Any]) -> Tuple[Dict[str, int], Dict[str, Any]]:
    """The direction of this move for each driver (+1 the rule's own move, -1 the other way, 0 cannot tell: the rule's own) and its line.
    The measured factor decides first (its sign on the latest session), then the headline's words."""
    from . import classify as C
    f = (magnitude or {}).get("factor") or None
    sign: Dict[str, int] = {}
    basis: Dict[str, str] = {}
    for code in drivers:
        fac = CD.DRIVER_FACTOR.get(code)
        if f and fac == f.get("key") and f.get("move"):
            up = (f["move"] > 0) == CD.FACTOR_UP_IS_MOVE.get(fac, True)
            sign[code], basis[code] = (1 if up else -1), "factor"
            continue
        s = C.direction(title, code)
        sign[code], basis[code] = s, ("headline" if s else "rule")
    first = drivers[0] if drivers else ""
    b = basis.get(first, "rule")
    line = {"factor": "Read from the driver's own series on its latest session.",
            "headline": "Read from the headline's own words.",
            "rule": "The direction could not be told: the lines read for the move each rule is written for."}[b]
    return sign, {"basis": b, "line": line, "signs": sign}


# ------------------------------------------------------------------------------------------------ writing a card
async def write(conn: Any, story: Mapping[str, Any], event: Mapping[str, Any], ev: Evidence, p: Prompt, res: Any, out: Outcome) -> Optional[int]:
    return await conn.fetchval(
        "INSERT INTO impact_cards (story_id, story_version, engine_version, provider, prompt_hash, evidence_ids, evidence, answer, output, lint, "
        "lint_ok, tier, top_tier, status, reason, calls, tokens) VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, $8::jsonb, $9::jsonb, $10::jsonb, $11, "
        "$12, $13, $14, $15, $16, $17::jsonb) ON CONFLICT (story_id, story_version, engine_version, prompt_hash) DO NOTHING RETURNING id",
        int(story["id"]), int(story["version"]), ENGINE, getattr(res, "provider", None), prompt_hash(p), ev.ids(), jsonx.dumps(ev.as_json()).decode(),
        jsonx.dumps(out.answer).decode() if out.answer is not None else None, jsonx.dumps(out.output).decode(), jsonx.dumps(out.lint).decode(),
        bool(out.lint["ok"]) or out.status == "insufficient", out.output.get("tier") if out.output.get("state") == "card" else None,
        bool(event.get("top_tier")), out.status, out.reason[:600], int((getattr(res, "tokens", None) or {}).get("calls", 0) or 0),
        jsonx.dumps(getattr(res, "tokens", None) or {}).decode())


Ask = Callable[[str, Prompt, validators.Spec], Awaitable[Any]]


@_ai_feature("world_impact")   # task #794 (F2): its outside AI calls follow this feature's mode
async def make_card(conn: Any, story: Mapping[str, Any], event: Mapping[str, Any], drivers: Sequence[str], library: Mapping[str, Any],
                    ask: Ask, spend: Any, cache: Dict[Any, Any]) -> Tuple[str, str]:
    """One gated story's card: (status, why). "no_rule" when no channel rule reaches the story's drivers (no card is written); "waiting" when
    the spend guard refused the call (tried again next run)."""
    mag = event.get("magnitude") or {}
    if isinstance(mag, (str, bytes)):
        mag = jsonx.loads(mag)
    sign, move = move_of(str(story.get("title") or ""), drivers, mag)
    ev = await gather(conn, story, event, drivers, library, sign, cache)
    if not ev.rules:
        return "no_rule", "no channel rule of Part 9 reaches this story's drivers"
    ok, why = await spend.take(TASK)
    if not ok:
        return "waiting", why
    meta = next((e for e in ED.EVENT_TYPES if e["code"] == event.get("event_type")), {})
    p = prompt_for(str(story.get("title") or ""), {"type": event.get("event_type"), "name": meta.get("name")}, ev,
                   "; ".join(f"{by}: {'the rule’s own move' if s >= 0 else 'the other way'}" for by, s in sign.items()) or "not told")
    res = await ask(TASK, p, spec(ev))
    out = decide(story, event, ev, res, move, bool(event.get("top_tier")))
    await write(conn, story, event, ev, p, res, out)
    return out.status, out.reason


# ------------------------------------------------------------------------------------------------ what readers get (D103)
def plan_level(ctx: Any) -> str:
    """free | equity | gold | admin: the parts of a v2 card a reader's plan shows (company rows from the Equity plans up, evidence detail on
    Gold and Platinum), read the way every plan check reads it (auth/entitlements.py)."""
    from ..auth import entitlements as ent
    if ctx is None or getattr(ctx, "user_id", None) is None:
        return "free"
    try:
        if ent.sees_all(ctx):
            return "admin"
    except Exception:   # nosec B110 - an unreadable context reads as the member's own plan
        pass
    key = str(getattr(ctx, "plan_key", "") or "free")
    if ent.KEY_RANK.get(key, 0) >= ent.KEY_RANK.get("gold", 2):
        return "gold"
    try:
        return "equity" if ent.in_area(ctx, "eq") else "free"
    except Exception:
        return "free"


LOCK_COMPANIES = "equity"
LOCK_EVIDENCE = "gold"


def for_plan(card: Mapping[str, Any], level: str) -> Dict[str, Any]:
    """The card as a reader of this plan level sees it: everyone the sector part, the tiers and their criteria and the label; company rows from
    the Equity plans up; the evidence detail (the figures and filings each line cites) on Gold and Platinum."""
    out = dict(card)
    if out.get("state") != "card":
        return out
    see_cos = level in ("equity", "gold", "admin")
    see_ev = level in ("gold", "admin")
    out["locked"] = {}
    if not see_cos:
        out["locked"]["companies"] = {"count": len(card.get("companies") or []), "plans": LOCK_COMPANIES}
        out["companies"] = []
    if not see_ev:
        out["locked"]["evidence"] = {"count": len(card.get("evidence") or []), "plans": LOCK_EVIDENCE}
        out["evidence"] = []
        out["sectors"] = [{**s, "stats": [], "cites": []} for s in card.get("sectors") or []]
        out["companies"] = [{**c, "cites": []} for c in out["companies"]]
    out["level"] = level
    return out


async def latest(conn: Any, story_id: int) -> Optional[Dict[str, Any]]:
    r = await conn.fetchrow("SELECT id, status, output, reviewed_at, created_at, provider FROM impact_cards WHERE story_id = $1 "
                            "ORDER BY created_at DESC, id DESC LIMIT 1", story_id)
    return dict(r) if r else None


def reader_view(row: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """The v2 part of the route for the newest card: the card (published or approved), the insufficient notice, or None (no card, a card
    waiting for review, rejected, or lint_failed: the v1 card alone, exactly as before)."""
    if row is None:
        return None
    st = row["status"]
    out = row["output"]
    out = jsonx.loads(out) if isinstance(out, (str, bytes)) else dict(out)
    if st == "insufficient":
        return out
    if st not in ("published", "approved"):
        return None
    reviewed = st == "approved"
    out["label"] = LABEL_REVIEWED if reviewed else LABEL_NOT_REVIEWED
    out["reviewed"] = reviewed
    out["cardId"] = int(row["id"])
    out["writtenAt"] = row["created_at"].astimezone(timezone.utc).isoformat() if isinstance(row.get("created_at"), datetime) else None
    out["reviewedAt"] = row["reviewed_at"].astimezone(timezone.utc).isoformat() if isinstance(row.get("reviewed_at"), datetime) else None
    return out


def due(last: Optional[Mapping[str, Any]], event_type: str, story_version: int, now: datetime) -> bool:
    """Whether a gated story needs a (new) card: none yet, an older engine, a different event type, or a newer version after CARD_REFRESH_H."""
    if last is None:
        return True
    if last["engine_version"] != ENGINE or last["event_type"] != event_type:
        return True
    return int(last["story_version"]) != int(story_version) and now - last["created_at"] >= timedelta(hours=CARD_REFRESH_H)
