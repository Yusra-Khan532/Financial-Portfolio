"""Task #862 (A3-auto, step b): the writer's brief for each prose slot, trimmed to what the slot needs and to the model's context.

A small model reads a few thousand tokens at most (F6's writer: a 4,096-token context), and a macro sector's full handle list runs to more than
20,000 handles. So each slot is offered only its own figures:
  - the group's figures, the quarter's sums and the split (short lists);
  - for a company's paragraph, that company's figures only;
  - for the tables' readings, the largest companies' main figures (PEERS of them);
  - from the team's pack, only the sections the slot draws on (PACK_FOR), and for a company's paragraph only the pack figures whose sentence
    names the company;
and the whole list is cut to MAX_CHARS characters, the most useful first.

    slot_brief(reg, slot, facts) -> {"id", "brief", "words", "aspects", "handles": [{"id", "text", "means"}]}
    doc_brief(rep, reg, facts)   -> {"doc_id", "level", "title", "as_of", "rules", "slots": [...]}   (what the runner gets, one doc)
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

from .handles import Registry, short_name
from .sections import Report, Slot, full_results, leaders

MAX_CHARS = 6000          # about 1,500 tokens of handles, so the brief, the rules and the answer fit the 4,096-token context
MEANS_CHARS = 150         # a pack figure's sentence, cut to this around the figure
PEERS = 10
RESULTS = 8
# the team's pack sections each slot draws on (the fact file's pack text: quick and full views)
PACK_FOR: Dict[str, Tuple[str, ...]] = {
    "overview": ("quick.what", "quick.inside", "quick.now", "quick.glance", "full.size", "full.scale", "full.key"),
    "demand": ("quick.demand", "quick.glance", "full.outlook"),
    "money": ("quick.money", "quick.read"),
    "quarter": ("quick.res", "quick.q", "quick.changed", "full.num", "full.guide", "full.prof"),
    "profit": ("full.prof", "full.guide", "full.num"),
    "bs": ("full.bs",),
    "drivers": ("full.drivers", "full.outlook", "quick.changed"),
    "policy": ("quick.pol",),
    "val": ("full.val", "full.own", "quick.buy", "quick.flows", "full.px"),
    "risk": ("full.risk", "quick.risk"),
    "watch": ("full.cal", "quick.ind"),
    "cos": ("quick.cos", "full.prof", "full.peer", "full.scale"),
    "faq": ("quick.faq", "full.faq"),
    "key": ("full.key", "quick.glance"),
    "peer": ("full.peer", "full.scale"),
}
COMPANY_FIELDS = ("name", "value", "share", "pe", "pb", "roe", "roce", "op_margin", "sales_5y", "ret_1y", "debt_equity")
RESULT_FIELDS = ("quarter", "revenue", "revenue_yoy", "op_margin", "op_margin_yago", "net_profit", "net_profit_yoy")
RULES = ("Write plain text only: no markup, no headings unless the brief asks for a title line, no lists. Never type a digit: every figure, "
         "date, count and year is a handle written exactly as {{id}} from the list, optionally with one filter: |signed (a change with its "
         "sign), |rose |up |grew |higher |widened |gain |above |rise (the word that follows a change's sign), |fixed (as of the data's day). "
         "Write numbers you need only through handles; write small counts in words (two, three). Describe, never advise: never buy, sell, "
         "hold, invest, add, reduce, avoid, accumulate, target, best, cheap, expensive, attractive, undervalued, overvalued. Never name "
         "another website. Use only what the handles and the brief say; never add a fact from memory.")


def _section(slot_id: str) -> str:
    return slot_id.split(".")[0]


def _pack(reg: Registry, sec: str, company: str = "") -> List[Tuple[str, str, str]]:
    keys = PACK_FOR.get(sec, ())
    out = []
    for vk in keys:
        view, key = vk.split(".")
        for hid, text, means in reg.catalogue([f"p.{view}.{key}."]):
            if company and company.lower() not in means.lower():
                continue
            out.append((hid, text, _cut(means, text)))
    return out


def _cut(means: str, text: str) -> str:
    """The pack figure's sentence around the figure, at most MEANS_CHARS characters."""
    body = means.split("…", 1)[1].rsplit("…", 1)[0] if means.count("…") >= 2 else means
    i = body.find(text)
    if i < 0 or len(body) <= MEANS_CHARS:
        return body[:MEANS_CHARS]
    a = max(0, i - MEANS_CHARS // 2)
    return "…" + body[a:a + MEANS_CHARS] + "…"


def slot_handles(reg: Registry, slot: Slot, facts: Dict[str, Any]) -> List[Tuple[str, str, str]]:
    """The handles one slot is offered, most useful first, cut to MAX_CHARS."""
    sec = _section(slot.id)
    want: List[Tuple[str, str, str]] = []

    def add(prefixes: Sequence[str]) -> None:
        want.extend(reg.catalogue(prefixes))

    add(["g."])
    if sec in ("quarter", "profit", "key", "money", "faq", "overview", "drivers", "watch"):
        add(["q."])
    if sec in ("overview", "key"):
        add(["s."])
    if slot.id == "bs.kpis":                       # the companies' own KPIs (task #887): each with its company's name
        k = facts.get("kpis") or {}
        for co in (k.get("companies") or []) + (k.get("table") or []):      # every company of the table named, so a figure is kept with its own
            add([f"c.{co.get('symbol')}.name", f"k.{co.get('symbol')}."])
    if sec == "cos" and slot.id.count(".") >= 1 and slot.id != "cos.lead":
        sym = slot.id.split(".", 1)[1]
        add([f"c.{sym}.", f"r.{sym}."])
        nm = short_name(next((c.get("name") or "" for c in facts.get("companies") or [] if c.get("symbol") == sym), sym))
        want.extend(_pack(reg, "cos", nm.split()[0] if nm else sym))
    else:
        if sec in ("peer", "val", "bs", "risk", "overview", "key", "cos", "faq", "drivers"):
            for c in leaders(facts)[:PEERS]:
                add([f"c.{c['symbol']}.{f}" for f in COMPANY_FIELDS])
        if sec in ("quarter", "profit", "money", "drivers", "risk", "faq"):
            for r in full_results(facts)[:RESULTS]:
                add([f"c.{r['symbol']}.name"] + [f"r.{r['symbol']}.{f}" for f in RESULT_FIELDS])
        want.extend(_pack(reg, sec))
    seen, out, size = set(), [], 0
    for hid, text, means in want:
        if hid in seen:
            continue
        line = len(hid) + len(text) + len(means) + 12
        if size + line > MAX_CHARS:
            continue
        seen.add(hid)
        out.append((hid, text, means))
        size += line
    return out


def _entry(reg: Registry, hid: str, text: str, means: str) -> Dict[str, Any]:
    """One handle as the runner gets it; a change carries its sign (its text is written without one) so the runner can check the words
    around it (rose against fell)."""
    h = reg.handles[hid]
    e: Dict[str, Any] = {"id": hid, "text": text, "means": means}
    if h.kind == "change" and h.value:
        e["sign"] = "+" if h.value > 0 else "−"
    if h.alone:
        e["alone"] = True            # printed on the company's own basis: read against its own past, never compared across companies
    return e


def slot_brief(reg: Registry, slot: Slot, facts: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": slot.id, "section": slot.id.split(".")[0], "brief": slot.brief, "words": list(slot.words), "aspects": list(slot.aspects),
            "handles": [_entry(reg, i, t, m) for i, t, m in slot_handles(reg, slot, facts)]}


def doc_brief(rep: Report, reg: Registry, facts: Dict[str, Any]) -> Dict[str, Any]:
    return {"doc_id": rep.doc_id, "level": rep.level, "title": rep.title, "as_of": rep.as_of, "rules": RULES,
            "slots": [slot_brief(reg, s, facts) for s in rep.slots()]}


def size_of(b: Dict[str, Any]) -> int:
    """The characters of one slot's brief as the runner sends it (a check on the context budget)."""
    return len(b["brief"]) + sum(len(h["id"]) + len(h["text"]) + len(h["means"]) + 12 for h in b["handles"]) + len(RULES)


def server_check(briefs: Dict[str, Dict[str, Any]]):
    """The server's second check of each slot, beyond Registry.check: only the slot's own handles, each company's figure in a sentence about that
    company, a group figure named as the group's, and the words before a change agreeing with its sign (world/offload/deep_writer, the same
    code the runner ran). For sections.assemble(check=...)."""
    from ...world.offload import deep_writer

    def check(slot_id: str, text: str) -> List[str]:
        b = briefs.get(slot_id)
        if b is None:
            return ["no brief for this slot"]
        allowed = {h["id"] for h in b["handles"]}
        stray = sorted({m.group(1) for m in deep_writer.HANDLE.finditer(text or "")} - allowed)
        return ([f"{{{{{h}}}}} was not offered to this slot" for h in stray] + deep_writer.attribution(text, b)
                + deep_writer.superlatives(text, b) + deep_writer.comparisons(text, b) + deep_writer.own_basis(text, b))
    return check

