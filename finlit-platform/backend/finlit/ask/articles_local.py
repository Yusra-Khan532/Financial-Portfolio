"""Filing articles without an outside model (FinLit AI plan F3, "a local mode for every feature that has none"; the owner, 18 Dec 2026: FinLit
must not depend on outside AI). The article writer of task #620 (ask/articles.py) asks Claude Haiku for a page-cited article per kept document;
this writes the same article shape from the document's own sentences, by rules:

  - each section of the article's kind (articles.SECTIONS: a results filing's figures, segments, one-offs, auditor, board decisions; a call
    transcript's guidance, demand, margins, capex, questions, risks; ...) has cue words (CUES);
  - every sentence of every page is scored for each section: its cue words, the figures it prints, its length; boilerplate (regulation
    references, "kindly take the same on record", addresses) scores nothing;
  - the best sentences of each section become its points, each point the sentence itself and its quote the same words on the same page;
  - the article then goes through articles.check(), the same check the model's article passes: a quote not on its page, a figure not printed
    there or an advice word drops the point.
So nothing in a local article is written by anyone: every point is a sentence the company filed, on the page cited.

Stored apart from the model's articles (doc_articles_local, migration 288), with how it compares to the model's article of the same document
where one exists (sections both have, the model's figures the local article also states, pages both cite), so the switch to local mode is
decided on measured numbers (plan F2). FinLit AI reads a local article only for a document that has no checked model article
(articles.articles_for)."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .articles import MAX_POINTS, SECTIONS, _figures, check

RULES = "local-1"
PER_SECTION = 3                     # points a section keeps at most (the model keeps up to MAX_POINTS)
MIN_WORDS, MAX_CHARS = 7, 380       # a point is one sentence of at least this many words, cut at this length
MARKET_LIMIT = 40                   # documents a run at most in market hours

_R = lambda p: re.compile(p, re.I)  # noqa: E731
CUES: Dict[str, re.Pattern] = {
    "overview": _R(r"\b(quarter|year|period|highlights?|performance|delivered|reported|recorded|grew|growth|declined)\b"),
    "figures": _R(r"\b(revenue|total income|income from operations|turnover|ebitda|operating profit|profit (?:before|after) tax|\bpat\b|net profit|eps|earnings per share)\b"),
    "segments": _R(r"\bsegments?\b|\bdivision\b|\bbusiness(?:es)? (?:of|segment)|\bvertical\b"),
    "one_offs": _R(r"\bexceptional\b|\bother income\b|\bone-?(?:off|time)\b|\bdiscontinued\b|\bdeferred tax\b|\bimpairment\b|\bwrite-?(?:off|back)\b"),
    "balance_sheet": _R(r"\b(net debt|borrowings|cash and cash equivalents|cash flow|net worth|total assets|working capital)\b"),
    "auditor": _R(r"\b(auditors?|limited review|review report|qualified opinion|emphasis of matter|unmodified|true and fair)\b"),
    "board": _R(r"\b(dividend|record date|board (?:has |have )?(?:approved|considered|recommended)|allotment|appointment|raise|fund raising|buy-?back)\b"),
    "guidance": _R(r"\b(guidance|outlook|expect(?:s|ed|ing)?|target(?:s|ing)?|going forward|next (?:year|quarter)|aim(?:s|ing)? to|we see|visibility)\b"),
    "demand": _R(r"\b(demand|pricing|prices?|realisation|realization|volumes?|orders? book|order inflow|consumption|offtake)\b"),
    "margins": _R(r"\b(margins?|costs?|raw material|input cost|operating leverage|ebitda per|gross margin)\b"),
    "capex": _R(r"\b(capex|capital expenditure|capacity|plant|expansion|commission(?:ed|ing)?|new (?:products?|markets?|launch))\b"),
    "questions": _R(r"\?\s*$|^(?:q|question)\b|\bcould you\b|\bcan you\b"),
    "risks": _R(r"\b(risks?|challeng\w+|headwinds?|uncertain\w*|pressure|slowdown|competition|regulatory)\b"),
    "kpis": _R(r"\b(customers?|stores?|users?|subscribers?|branches|casa|gnpa|nnpa|nim|aum|occupancy|utili[sz]ation|attrition|headcount|volumes?)\b"),
    "strategy": _R(r"\b(strategy|strategic|initiatives?|focus(?:ing)? on|transformation|digital|expansion|acquisition|partnership)\b"),
    "business": _R(r"\b(we (?:are|operate|manufacture|offer)|the company (?:is|operates|manufactures)|business(?:es)? of|products? portfolio)\b"),
    "related_parties": _R(r"\brelated part(?:y|ies)\b"),
    "contingent": _R(r"\bcontingent liabilit|\bguarantees?\b|\blitigation\b|\bclaims? not acknowledged\b"),
    "governance": _R(r"\b(board of directors|independent directors?|remuneration|shareholding|promoter|kmp|key managerial)\b"),
}
BOILER = _R(r"regulation \d+|listing obligations|kindly take|take the same on record|yours (?:faithfully|truly|sincerely)|dear sir|"
            r"thanking you|registered office|\bcin\b|www\.|@|\bfax\b|\btel\b|disclaimer|forward-looking statements?|safe harbo(?:u)?r|"
            r"this (?:presentation|document) (?:has been|is) prepared|not an offer")
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(₹])|\n{1,}")
FIG = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:%|crore|cr\b|lakh|mn\b|million|bn\b|billion|bps|x\b)?", re.I)


BULLET = re.compile(r"^\s*(?:[-•·*\u2022\u27a2\u25aa\u25cf►▪●➢]|\d{1,2}[.)]\s)")


def unwrap(page: str) -> str:
    """The page's lines joined where the PDF only wrapped a sentence; a bullet, a table row (three figures or more) or a line after a sentence end
    starts a new unit."""
    units: List[str] = []
    for line in (page or "").split("\n"):
        t = line.strip()
        if not t:
            continue
        row = len(FIG.findall(t)) >= 3
        if units and not row and not BULLET.match(t) and not re.search(r"[.!?:;]$", units[-1]) and len(FIG.findall(units[-1])) < 3:
            units[-1] = f"{units[-1]} {t}"
        else:
            units.append(t)
    return "\n".join(units)


def sentences(page: str) -> List[str]:
    out = []
    for s in SENT.split(unwrap(page or "")):
        s = " ".join(s.split()).strip(" -•·*\u2022")
        if len(s.split()) >= MIN_WORDS and not BOILER.search(s):
            out.append(s[:MAX_CHARS])
    return out


def score(section: str, s: str) -> float:
    cue = CUES.get(section)
    hits = len(cue.findall(s)) if cue else 0
    if not hits:
        return 0.0
    figs = len(FIG.findall(s))
    return hits * 2.0 + min(figs, 4) * 1.0 + (0.5 if 12 <= len(s.split()) <= 45 else 0.0)


def write(kind: str, pages: Sequence[Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The local article of one document: (checked article, check report). Pure: tested."""
    secs = SECTIONS.get(kind, SECTIONS["Investor presentation"])
    cands: List[Tuple[int, str]] = [(i + 1, s) for i, p in enumerate(pages) for s in sentences(str(p or ""))]
    used: set = set()
    art: Dict[str, List[Dict[str, Any]]] = {}
    for key, _label in secs:
        ranked = sorted(((score(key, s), -pg, pg, s) for pg, s in cands if s not in used), reverse=True)
        pts = []
        for sc, _neg, pg, s in ranked:
            if sc < 3.0 or len(pts) >= min(PER_SECTION, MAX_POINTS):
                break
            if key in ("figures", "overview", "segments", "kpis") and not _figures(s):
                continue                      # a figures-type point prints a figure
            pts.append({"point": s, "page": pg, "quote": s})
            used.add(s)
        if pts:
            art[key] = pts
    return check({"sections": art}, pages, kind)


def compare(local: Dict[str, Any], model: Dict[str, Any]) -> Dict[str, Any]:
    """How the local article stands against the model's article of the same document: the model's sections the local one also has, the model's
    figures it also states, the pages both cite. Pure: tested."""
    ls, ms = local.get("sections") or {}, model.get("sections") or {}
    mf = {f for pts in ms.values() for p in pts for f in _figures(p.get("point", ""))}
    lf = {f for pts in ls.values() for p in pts for f in _figures(p.get("point", ""))}
    mp = {p.get("page") for pts in ms.values() for p in pts}
    lp = {p.get("page") for pts in ls.values() for p in pts}
    pct = lambda a, b: round(100.0 * a / b, 1) if b else None  # noqa: E731
    return {"modelSections": len(ms), "bothSections": len(set(ms) & set(ls)), "sectionsPct": pct(len(set(ms) & set(ls)), len(ms)),
            "modelFigures": len(mf), "bothFigures": len(mf & lf), "figuresPct": pct(len(mf & lf), len(mf)),
            "modelPages": len(mp), "bothPages": len(mp & lp), "pagesPct": pct(len(mp & lp), len(mp)),
            "localPoints": sum(len(v) for v in ls.values()), "modelPoints": sum(len(v) for v in ms.values())}


# ---------------------------------------------------------------------------------------------------- the job
def market_hours(now: Optional[Any] = None) -> bool:
    """Monday to Friday 09:15 to 15:30 IST."""
    from datetime import datetime, timedelta, timezone
    t = (now or datetime.now(timezone.utc)).astimezone(timezone(timedelta(hours=5, minutes=30)))
    return t.weekday() < 5 and (9, 15) <= (t.hour, t.minute) < (15, 30)
TODO = ("SELECT d.link, d.symbol, d.kind, d.filed, d.pages, a.article AS model FROM document_pages d "
        "LEFT JOIN doc_articles_local l ON l.link = d.link LEFT JOIN doc_articles a ON a.link = d.link AND a.status = 'ok' "
        "WHERE jsonb_array_length(d.pages) > 0 AND (l.link IS NULL OR l.rules IS DISTINCT FROM $1 OR (a.link IS NOT NULL AND l.compare IS NULL)) "
        "ORDER BY d.filed DESC NULLS LAST, d.link LIMIT $2")


async def run(store: Any, max_minutes: float = 15.0, limit: int = 400) -> Dict[str, Any]:
    """`doc-articles-local`: the newest kept documents without a local article (or by older rules, or with a model article to compare since),
    one at a time; database and regular expressions only (no outside host is called: a test checks it). Resumable."""
    started = time.monotonic()
    rep: Dict[str, Any] = {"written": 0, "empty": 0, "compared": 0, "points": 0, "rules": RULES}
    if market_hours():
        limit = min(limit, MARKET_LIMIT)      # the backlog moves outside market hours
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(TODO, RULES, limit)
    sums: Dict[str, float] = {"sectionsPct": 0.0, "figuresPct": 0.0, "pagesPct": 0.0}
    counts: Dict[str, int] = {"sectionsPct": 0, "figuresPct": 0, "pagesPct": 0}
    for r in rows:
        if time.monotonic() - started > max_minutes * 60:
            rep["stopped"] = "time"
            break
        pages = r["pages"] if isinstance(r["pages"], list) else json.loads(r["pages"] or "[]")
        art, chk = write(r["kind"], pages)
        model = r["model"] if isinstance(r["model"], dict) else (json.loads(r["model"]) if r["model"] else None)
        cmp_ = compare(art, model) if model else None
        if cmp_:
            rep["compared"] += 1
            for k in sums:
                if cmp_.get(k) is not None:
                    sums[k] += cmp_[k]
                    counts[k] += 1
        async with store.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO doc_articles_local (link, symbol, kind, filed, article, checks, rules, compare, made_at) "
                "VALUES ($1,$2,$3,$4,$5::jsonb,$6::jsonb,$7,$8::jsonb, now()) ON CONFLICT (link) DO UPDATE SET article = EXCLUDED.article, "
                "checks = EXCLUDED.checks, rules = EXCLUDED.rules, compare = EXCLUDED.compare, made_at = now()",
                r["link"], r["symbol"], r["kind"], r["filed"], json.dumps(art), json.dumps(chk), RULES, json.dumps(cmp_) if cmp_ else None)
        n = int(chk.get("kept", 0) or 0)
        rep["points"] += n
        rep["written" if n else "empty"] += 1
    rep["againstModel"] = {k: round(sums[k] / counts[k], 1) if counts[k] else None for k in sums}
    rep["seconds"] = round(time.monotonic() - started, 1)
    return rep


async def has_work(store: Any) -> Optional[bool]:
    try:
        async with store.pool.acquire() as conn:
            return bool(await conn.fetch(TODO, RULES, 1))
    except Exception:
        return None


async def summary(conn: Any) -> Dict[str, Any]:
    """The whole comparison so far (for the scorecard and the F2 switch): documents with a local article, with points, and the average share of
    the model's sections, figures and pages the local articles also have."""
    r = await conn.fetchrow(
        "SELECT count(*) AS n, count(*) FILTER (WHERE (checks->>'kept')::int > 0) AS with_points, count(compare) AS compared, "
        "avg((compare->>'sectionsPct')::float) AS s, avg((compare->>'figuresPct')::float) AS f, avg((compare->>'pagesPct')::float) AS p "
        "FROM doc_articles_local WHERE rules = $1", RULES)
    rnd = lambda v: round(float(v), 1) if v is not None else None  # noqa: E731
    return {"documents": int(r["n"]), "withPoints": int(r["with_points"]), "compared": int(r["compared"]),
            "sectionsPct": rnd(r["s"]), "figuresPct": rnd(r["f"]), "pagesPct": rnd(r["p"]), "rules": RULES}
