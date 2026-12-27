"""The holders view over an industry's largest companies (row 21 of the owner's 35, the coordinator's decision of 27 Dec 2026: "How are mutual
funds and foreign investors positioned in Indian banks this year?" is an ordinary question). The group is named as the KPI table reads it
(kpitable.any_group); its largest companies by market value (the nightly listing quotes, their date said); for each, foreign and domestic
institutions' share in its latest shareholding pattern and the change on a year earlier, one row a company; then one sentence on the
direction (how many rose, fell). Mutual funds are part of the domestic institutions in the pattern FinLit holds, so the card says that and
shows no mutual-fund figure of its own. Describes the filings; never a view on what the holders will do."""
from __future__ import annotations

import asyncio
import re
from typing import Any, Dict, List, Optional

from . import kpitable as KT

HOLDERS = re.compile(r"\b(?:mutual funds?|mfs?|foreign (?:investors?|institutions?|portfolio investors?|funds?)|fiis?|fpis?|diis?|"
                     r"domestic (?:investors?|institutions?)|institutional (?:investors?|holding|ownership)|institutions?)\b")
# not this view: a fund list, a month's market-wide flow, a view, or anything that asks more than the holdings
NOT = re.compile(r"\b(?:which (?:mutual )?funds?|fund names?|schemes?|why|should|buy\b(?! or sell)|worth|good|bad|will|going to|forecast|predict|"
                 r"expect\w*|next|in (?:january|february|march|april|may|june|july|august|september|october|november|december)|"
                 r"(?:this|last|that) (?:month|week)|today|yesterday|flows?|net (?:buyers?|sellers?))\b")
MOST = 6


def asks_group_holders(question: str) -> bool:
    """Institutions' holding across a group of companies, with no company named. Pure: tested."""
    from . import companies as C
    q = KT.norm(question)
    if not q or len(question) > 200 or not HOLDERS.search(q) or NOT.search(q) or KT.any_group(question) is None:
        return False
    names = C._cache.get("names") or []
    return not (names and C.find(question, names, C._cache.get("symbols") or set(), limit=1))


def _pts(d: Optional[float]) -> str:
    if d is None:
        return "not held"
    return "unchanged" if abs(d) < 0.005 else f"{'up' if d > 0 else 'down'} {abs(d):.2f} pts"


JUMP = 5.0          # points in one quarter: a step this large, in foreign, domestic or "retail and others", is looked at
BACK = 3.0          # points: how close to where they were both sides must come back the next quarter for a move between heads
LABEL = {"fii": "foreign institutions", "dii": "domestic institutions", "public": "retail and others"}


def head_change(own: Any) -> Optional[Dict[str, Any]]:
    """The coordinator's read of #2784 (point 1). In each quarter of the year with a step of JUMP points or more: when the heads moving the
    other way moved by a like amount in that quarter (within a quarter of it) and both came back within BACK points the next quarter, holders
    moved between heads (the live ICICI Bank pattern of Mar 2026: retail and others +16.22 against institutions -16.16, back by 1.48 and 1.53):
    {"kind": "heads", ...}. A step in the latest quarter cannot have come back yet: {"kind": "latest", ...}, said in its row, counted. Anything
    else (a one-way block sale, a fresh issue) is a real move, and the later quarters are still looked at; none found:
    None. Pure: tested."""
    per = list((own or {}).get("periods") or [])[-5:]
    ser = {k: list(((own or {}).get("series") or {}).get(k) or [])[-5:] for k in LABEL}
    n = min([len(per)] + [len(v) for v in ser.values() if v])

    def ok(k: str, i: int) -> bool:
        return i < len(ser[k]) and isinstance(ser[k][i], (int, float)) and isinstance(ser[k][i - 1], (int, float))
    for i in range(1, n):
        steps = {k: round(float(ser[k][i]) - float(ser[k][i - 1]), 2) for k in LABEL if ok(k, i)}
        if not steps or max(abs(v) for v in steps.values()) < JUMP:
            continue
        head = max(steps, key=lambda k: abs(steps[k]))
        step = steps[head]
        if i == n - 1:
            return {"kind": "latest", "quarter": per[i], "head": LABEL[head], "step": step}
        others = [k for k, v in steps.items() if k != head and v * step < 0]
        back = round(sum(steps[k] for k in others), 2)
        like = bool(others) and abs(back + step) <= abs(step) / 4
        came = ok(head, i + 1) and all(ok(k, i + 1) for k in others) and abs(float(ser[head][i + 1]) - float(ser[head][i - 1])) <= BACK and \
            abs(sum(float(ser[k][i + 1]) - float(ser[k][i - 1]) for k in others)) <= BACK
        if like and came:
            group = "institutions" if set(others) == {"fii", "dii"} else " and ".join(LABEL[k] for k in others)
            return {"kind": "heads", "quarter": per[i], "head": LABEL[head], "step": step, "others": group, "back": back}
        # a real move (a block sale, a fresh issue): keep looking, a later quarter of the year may still hold a move between heads
        # (the coordinator's second read of #2784)
    return None


def _latest(own: Any, key: str) -> Optional[Dict[str, Any]]:
    for x in (own or {}).get("latest") or []:
        if isinstance(x, dict) and x.get("key") == key and isinstance(x.get("value"), (int, float)):
            return x
    return None


WORDS = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}


def direction(as_of: str, fii: List[float], dii: List[float], n: int, some_left_out: bool) -> str:
    """One sentence on how the holdings moved over the year, in words ("fell in all three", "rose in one and was unchanged in one"). Pure: tested."""
    def moved(vals: List[float], first: str, second: str, of: str) -> str:
        a = sum(1 for d in vals if (d <= -0.005 if first == "fell" else d >= 0.005))
        b = sum(1 for d in vals if (d >= 0.005 if first == "fell" else d <= -0.005))
        same = len(vals) - a - b
        if a == len(vals):
            return f"{first} in all {WORDS.get(a, a)}{of}"
        if b == len(vals):
            return f"{second} in all {WORDS.get(b, b)}{of}"
        parts = [f"{first} in {WORDS.get(a, a)}{' of the ' + WORDS.get(len(vals), str(len(vals))) + of if of else ''}"] if a else []
        parts += [f"{second} in {WORDS.get(b, b)}"] if b else []
        parts += [f"was unchanged in {WORDS.get(same, same)}"] if same else []
        return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + f" and {parts[-1]}"
    of = " like for like" if some_left_out else " shown"
    return (f"- Over the year to {as_of}, foreign institutions' share {moved(fii, 'fell', 'rose', of)}; domestic institutions' share "
            f"{moved(dii, 'rose', 'fell', '')}. [FinLit shareholding pattern]")


async def group_holders_card(gw: Any, conn: Any, question: str) -> Optional[Dict[str, Any]]:
    """The card, or None (not this ask, no group members with a market value, or fewer than two patterns read)."""
    if conn is None or not asks_group_holders(question):
        return None
    level, nse, label, _ = KT.any_group(question)          # type: ignore[misc]
    q = KT.norm(question)
    n = (KT.order_asked(question)[1] if KT.order_asked(question)[0] == "size" else None) or KT.top_of_group(question) or KT.DEFAULT_GROUP
    n = max(2, min(int(n), MOST))
    col = "basic_industry" if level == "basic_industry" else "industry"
    members = await conn.fetch(f"SELECT c.symbol, coalesce(co.name, c.symbol) AS name FROM company_classification c "      # nosec B608 - column from a fixed pair
                               f"LEFT JOIN companies co ON co.symbol = c.symbol WHERE c.{col} = $1", nse)
    name_of = {r["symbol"]: r["name"] for r in members}
    caps = {r["symbol"]: (float(r["market_cap"]), r.get("updated_at")) for r in await conn.fetch(
        "SELECT symbol, market_cap, updated_at FROM listing_quotes WHERE symbol = ANY($1::text[]) AND market_cap IS NOT NULL", list(name_of))}
    top = sorted(caps, key=lambda s: -caps[s][0])[:n]
    if len(top) < 2:
        return None

    async def read(sym: str) -> Any:
        try:
            return await gw.json(f"/api/stocks/{sym}/ownership", subject="The shareholding")
        except Exception:          # one pattern not read: that company is named under the table
            return None
    owns = dict(zip(top, await asyncio.gather(*(read(s) for s in top))))
    held = [s for s in top if _latest(owns[s], "fii") or _latest(owns[s], "dii")]
    if len(held) < 2:
        return None
    as_of = next((str(owns[s].get("asOf")) for s in held if owns[s].get("asOf")), "the latest quarter")
    since = next((str(owns[s].get("comparedWith")) for s in held if owns[s].get("comparedWith")), "a year earlier")
    when = max((caps[s][1] for s in top if caps[s][1] is not None), default=None)
    from .kpicards import _when
    day = _when(when.date().isoformat() if hasattr(when, "date") else when) if when else ""
    level_word = "basic industry" if level == "basic_industry" else "industry"
    lines = [f"Foreign and domestic institutions in the {len(top)} largest {label} (NSE {level_word}: {nse}) by market value (FinLit's nightly "
             f"listing quotes" + (f", {day}" if day else "") + "), from each one's shareholding pattern:",
             f"| Company | Foreign institutions, {as_of} | Change since {since} | Domestic institutions, {as_of} | Change since {since} |",
             "|---|---|---|---|---|"]
    moves: Dict[str, List[float]] = {"fii": [], "dii": []}
    changed: List[str] = []
    for s in held:
        cells = [str(name_of.get(s) or s)]
        hc = head_change(owns[s])
        heads = bool(hc) and hc["kind"] == "heads"
        for key in ("fii", "dii"):
            x = _latest(owns[s], key)
            d = x.get("change1yPts") if x and isinstance(x.get("change1yPts"), (int, float)) else None
            change = "not like for like" if heads and d is not None else _pts(d)
            if hc and hc["kind"] == "latest" and (LABEL[key] == hc["head"] or (key == "fii" and hc["head"] == LABEL["public"])):
                who = "" if LABEL[key] == hc["head"] else f"{hc['head']} "
                change += f"; a large step in the latest quarter: {who}{abs(hc['step']):.2f} points"
            cells += [f"{float(x['value']):.2f}%" if x else "not held", change]
            if d is not None and not heads:
                moves[key].append(float(d))
        if heads:
            changed.append(f"- {name_of.get(s) or s}: in {hc['quarter']} its shareholding pattern moved holders between heads for one quarter "
                           f"({hc['head']} {'up' if hc['step'] > 0 else 'down'} {abs(hc['step']):.2f} points, {hc['others']} "
                           f"{'up' if hc['back'] > 0 else 'down'} {abs(hc['back']):.2f}, both back within 3 points the next quarter), so its change "
                           f"in the year is not like for like. [FinLit shareholding pattern]")
        lines.append("| " + " | ".join(cells) + " |")
    gone = [str(name_of.get(s) or s) for s in top if s not in held]
    if gone:
        lines.append(f"Not shown: {', '.join(gone)} (its shareholding pattern was not read).")

    lines += changed
    counted = len(held) - len(changed)
    if counted >= 1:
        lines.append(direction(as_of, moves["fii"], moves["dii"], counted, bool(changed)))
    if re.search(r"\b(?:mutual funds?|mfs?)\b", q):
        lines.append("- Mutual funds are part of the domestic institutions; the shareholding pattern FinLit holds does not show them on their own. "
                     "[FinLit shareholding pattern]")
    pages = [{"to": f"/stocks/{s}", "label": f"{s} company report"} for s in held[:3]]
    slug = re.sub(r"[^a-z0-9]+", "-", nse.lower()).strip("-")
    return {"kind": "group_holders", "text": "\n".join(lines), "pages": pages, "sources": ["get_shareholding"], "shared": False,
            "subject": {"kind": "sector", "id": slug[:80]}}
