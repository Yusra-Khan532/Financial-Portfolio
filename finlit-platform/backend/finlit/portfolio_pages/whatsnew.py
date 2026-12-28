"""New for you (task #929, change 5): what changed around the member's own list. GET and POST /api/me/whats-new.

One item = what kind, what happened, what it means for the list, how much of the money it touches, one link:
  Industry    an industry of the list changed its state this week (Sector Pulse; Gold and Platinum, as every sector reading)
  Companies   companies of the list filed something in the past week (Discover's filings feed; for ETFs and funds: the companies inside them)
  Your money  the share that moved the list most on the last trading day (quantity x price)
  Market      large against small companies, when a fund or ETF of the list follows the smaller ones
  World       the US or Hong Kong market, when an ETF of the list follows it
  Coming up   the next results day of a company of the list

The builders are pure: they take figures already read, and an item whose figures are missing is not made. Nothing is written to fill the list. The ids
name the public fact and its date, so "Got it" on a phone is "Got it" on a laptop; only the ids the member opened are stored (whats_new_read,
migration 350), never a quantity or a price. Describes; never advice."""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

WEEK = 7
ID = re.compile(r"^(?:ind|news|money|soon|size|world)-[A-Za-z0-9&_.\-]{1,110}$")
SOON_DAYS = 30
MAX_ITEMS = 12
MINUS = "\u2212"
KEEP_DAYS = 120
KIND_ORDER = ("Industry", "Companies", "World", "Market", "Your money", "Coming up")
CHANGE = {("Losing steam", "Below trend"): "slipped below its long-term trend", ("Bouncing back", "Losing steam"): "stopped bouncing back and is losing steam",
          ("Rising together", "Below trend"): "went from rising together to below trend", ("Rising together", "Losing steam"): "was rising together and is now losing steam",
          ("Below trend", "Bouncing back"): "started bouncing back"}
EVENT_WORD = {"order": "An order or a contract", "capacity": "New capacity", "partnership": "A partnership", "mna": "An acquisition or a merger", "fundraise": "Raising funds",
              "rating": "A credit rating", "management": "A change in management", "legal": "A legal or regulatory matter"}
_LTD = re.compile(r"\s+(?:ltd|limited)\.?$", re.I)


# ------------------------------------------------------------------------------------------------------------ words
def short(name: Optional[str]) -> str:
    return _LTD.sub("", str(name or "").strip())


def and_list(xs: Sequence[str]) -> str:
    xs = [x for x in xs if x]
    return "".join(xs) if len(xs) < 2 else ", ".join(xs[:-1]) + " and " + xs[-1]


def day(d: Any, year: bool = False) -> str:
    x = d if isinstance(d, date) else date.fromisoformat(str(d)[:10])
    return f"{x.day} {x:%b}" + (f" {x.year}" if year else "")


def part(p: float) -> str:
    """Part of the money: "under 0.1%", "0.4%", "17%"."""
    return ("under 0.1%" if p < 0.1 else f"{p:.1f}%") if p < 1 else f"{round(p)}%"


def pct(v: float, dp: int = 1, sign: bool = True) -> str:
    s = f"{abs(v):.{dp}f}%"
    return s if not sign else ("+" if v > 0 else MINUS if v < 0 else "") + s


def rupees(v: float) -> str:
    from ..swot.words import indian
    return "₹" + indian(round(abs(v)))


def _share(rows: Sequence[Dict[str, Any]], total: Optional[float]) -> Optional[float]:
    """The rows' part of the money, in %: None unless every one of them has a value and the total is known."""
    if not rows or not total or any(r.get("value") is None for r in rows):
        return None
    return sum(r["value"] for r in rows) / total * 100


def _move(rows: Sequence[Dict[str, Any]]) -> Optional[float]:
    """How the rows moved together on the last trading day, in %: by value when all have one, else the plain average."""
    have = [r for r in rows if r.get("chg") is not None]
    if not have or len(have) < len(rows):
        return None
    if all(r.get("value") for r in have):
        before = sum(r["value"] / (1 + r["chg"] / 100) for r in have if r["chg"] > -100)
        return (sum(r["value"] for r in have) / before - 1) * 100 if before else None
    return sum(r["chg"] for r in have) / len(have)


def _item(id_: str, kind: str, on: str, head: str, more: str, you: str, stat: Optional[List[str]], link: Dict[str, Any], sh: Optional[List[str]] = None,
          li: Optional[List[Dict[str, Any]]] = None, part_: float = 0.0) -> Dict[str, Any]:
    return {"id": id_, "k": kind, "on": on, "h": head, "m": more, "y": you, "st": stat, "a": link, "sh": sh or [], "li": li, "p": round(part_, 2)}


# ------------------------------------------------------------------------------------------------------------ the items (pure)
def industry_items(groups: List[Dict[str, Any]], rows: Dict[str, Dict[str, Any]], total: Optional[float], of: str, inside: Optional[str] = None) -> List[Dict[str, Any]]:
    """groups: industries.table rows. rows: {symbol: {n, value, chg}}. `inside`: "funds" or "ETFs" when the companies sit inside them."""
    out = []
    for g in groups:
        if not g.get("pv") or not g.get("st"):
            continue
        sh = [rows[s] for s in g["sy"] if s in rows]
        if not sh:
            continue
        p = _share(sh, total)
        how = CHANGE.get((g["pv"], g["st"])) or f"went from {g['pv'].lower()} to {g['st'].lower()}"
        more = []
        if g.get("rk") == 1 and g.get("ranked"):
            more.append(f"Over 6 months it is still the strongest of {g['ranked']} industries.")
        if g.get("of") and g.get("up") is not None:
            more.append(f"{g['up']} of its {g['of']} companies are rising.")
        if g.get("us"):
            more.append(f"Spells like this usually last about {g['us']} {'week' if g['us'] == 1 else 'weeks'}.")
        n = len(sh)
        if inside:
            you = f"Your {inside} own {short(sh[0]['n'])} in it." if n == 1 else f"Your {inside} own {n} companies in it."
        else:
            you = f"{short(sh[0]['n'])} is in it." if n == 1 else f"{n} of your shares are in it."
            m = _move(sh)
            d = max((r["day"] for r in sh if r.get("day")), default=None)
            if m is not None and d:
                you += f" On {day(d)} {'it' if n == 1 else 'they'} " + (f"{'fell' if m < 0 else 'rose'} {pct(m, 1, False)}." if abs(m) >= 0.05 else "did not move.")
        out.append(_item(f"ind-{g['slug']}-{g.get('week')}", "Industry", f"to {day(g['week'])}" if g.get("week") else "this week", f"{g['n']} {how}", " ".join(more), you,
                         [part(p), of] if p is not None else None, {"t": "own" if inside else "ind"}, [r["s"] for r in sh][:12], part_=p or 0))
    return sorted(out, key=lambda x: -x["p"])


def filing_item(companies: List[Dict[str, Any]], rows: Dict[str, Dict[str, Any]], total: Optional[float], of: str, today: date, inside: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """companies: discovery/changes.changes()["companies"]. One item for every company of the list that filed in the past 7 days."""
    since = (today - timedelta(days=WEEK)).isoformat()
    got: List[Dict[str, Any]] = []
    for c in companies:
        r = rows.get(c["s"])
        if r is None:
            continue
        ev = [(k, e) for k, e in (c.get("ev") or {}).items() if str(e.get("d") or "") > since]
        if ev:
            k, e = max(ev, key=lambda x: x[1]["d"])
            got.append({"s": c["s"], "n": short(c.get("n") or r["n"]), "d": e["d"][:10], "t": e.get("t") or EVENT_WORD.get(k, k), "v": r.get("value") or 0,
                        "c": sum(sum(1 for d in x.get("dates") or [] if d > since) for _k, x in ev)})
    if not got:
        return None
    got.sort(key=lambda x: (x["d"], x["v"], x["s"]), reverse=True)
    p = _share([rows[g["s"]] for g in got], total)
    n = len(got)
    if inside:
        total_n = sum(g["c"] for g in got)
        ups = f"{total_n} {'update' if total_n == 1 else 'updates'}"
        head = f"{and_list([g['n'] for g in got[:2]])} filed {ups} in the past week" if n <= 2 else f"{n} companies inside your {inside} filed {ups} in the past week"
        small = p is not None and p < 2
        you = (f"{'It sits' if n == 1 else 'They sit'} inside your {inside}." + (f" That is {part(p)} of the money, so the effect on you is small." if small and p is not None else ""))
    else:
        head = f"{n} of your companies {'has' if n == 1 else 'have'} news from the past week"
        you = ""
    return _item(f"news-{got[0]['d']}-{got[0]['s']}-{n}", "Companies", "past week", head, "", you, [part(p), of] if p is not None else None, {"t": "changed"},
                 li=[{k: g[k] for k in ("d", "s", "n", "t")} for g in got[:5]], part_=p or 0) | {"count": n}


def money_item(rows: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The share that carried the list on the last trading day, and the one that took most away. Needs three shares with a value and a day's change, of one day."""
    have = [r for r in rows if r.get("value") and r.get("chg") is not None and r["chg"] > -100 and r.get("day")]
    if len(have) < 3:
        return None
    last = max(r["day"] for r in have)
    have = [{**r, "rs": r["value"] - r["value"] / (1 + r["chg"] / 100)} for r in have if r["day"] == last]
    if len(have) < 3:
        return None
    have.sort(key=lambda r: -r["rs"])
    up, down, total = have[0], have[-1], sum(r["rs"] for r in have)
    if up["rs"] <= 0:
        return _item(f"money-{last}", "Your money", day(last), f"{short(down['n'])} weighed most on your list on {day(last)}", f"It fell {pct(down['chg'], 1, False)} and took away {rupees(down['rs'])}.",
                     "None of your shares rose that day.", [pct(down["chg"]), "on the day"], {"t": "shares"}, [down["s"]]) if down["rs"] < 0 else None
    without = total - up["rs"]
    rest = f"Without it your list would have {'lost' if without < 0 else 'gained'} {rupees(without)}" + (f", not gained {rupees(total)}." if total > 0 else ".")
    you = f"{short(down['n'])} took away the most: {rupees(down['rs'])}, after a fall of {pct(down['chg'], 1, False)}." if down["rs"] < 0 else "None of your shares fell that day."
    return _item(f"money-{last}", "Your money", day(last), f"{short(up['n'])} carried your list on {day(last)}", f"It rose {pct(up['chg'], 1, False)} and added {rupees(up['rs'])}. {rest}", you,
                 [pct(up["chg"]), "on the day"], {"t": "shares"}, [up["s"], down["s"]])


def soon_item(results: List[Dict[str, Any]], rows: Dict[str, Dict[str, Any]], total: Optional[float], of: str) -> Optional[Dict[str, Any]]:
    """results: [{symbol, day, period}] of the coming days, soonest first."""
    for x in results:
        r = rows.get(x["symbol"])
        if r is None:
            continue
        same = [y for y in results if y["day"] == x["day"] and y["symbol"] in rows]
        p = _share([rows[y["symbol"]] for y in same], total)
        names = [short(rows[y["symbol"]]["n"]) for y in same]
        head = f"{names[0]} reports results on {day(x['day'], True)}" if len(same) == 1 else f"{len(same)} of your companies report results on {day(x['day'], True)}"
        more = (f"Figures for {x['period']}." if x.get("period") else "") if len(same) == 1 else and_list(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "") + "."
        return _item(f"soon-{x['day']}-{x['symbol']}-{len(same)}", "Coming up", day(x["day"]), head, more, "", [part(p), of] if p is not None else None,
                     {"t": "company", "s": x["symbol"]}, [y["symbol"] for y in same][:12], part_=p or 0)
    return None


def size_item(moves: Dict[str, Tuple[float, str]], rows: List[Dict[str, Any]], total: Optional[float], of: str, noun: str) -> Optional[Dict[str, Any]]:
    """moves: {"Nifty 50": (% on the day, day), ...}. rows: the funds or ETFs of the list that follow smaller companies."""
    if not rows or not all(k in moves for k in ("Nifty 50", "Nifty Smallcap 250")):
        return None
    large, small = moves["Nifty 50"], moves["Nifty Smallcap 250"]
    if large[1] != small[1] or abs(small[0] - large[0]) < 0.5:       # the same day, and a difference worth telling
        return None
    names = [k for k in ("Nifty Smallcap 250", "Nifty Midcap 150", "Nifty 50") if k in moves and moves[k][1] == large[1]]
    p = _share(rows, total)
    n = len(rows)
    who = f"{short(rows[0]['n'])} holds" if n == 1 else f"{n} of your {noun}s hold"
    better = small[0] > large[0]
    return _item(f"size-{large[1]}", "Market", day(large[1]), f"Smaller companies did {'better' if better else 'worse'} than large ones on {day(large[1])}",
                 ", ".join(f"{k} {pct(moves[k][0], 2)}" for k in names) + ".", f"{who} smaller companies.", [part(p), of] if p is not None else None, {"t": "list"}, [str(r["s"]) for r in rows], part_=p or 0)


US = ("sp500", "nasdaq", "dow")
HK = ("hangseng",)
FOLLOWS_US = re.compile(r"nasdaq|s&p 500|s&p500|nyse|fang", re.I)
FOLLOWS_HK = re.compile(r"hang seng", re.I)
FOLLOWS_SMALL = re.compile(r"small|mid ?cap|midcap|micro", re.I)


def world_item(rows: List[Dict[str, Any]], etfs: List[Dict[str, Any]], total: Optional[float], of: str, place: str) -> Optional[Dict[str, Any]]:
    """rows: global_markets rows. etfs: the list's ETFs, each with what it tracks. place: "us" or "hk"."""
    pat = FOLLOWS_US if place == "us" else FOLLOWS_HK
    own = [e for e in etfs if pat.search(f"{e.get('tracks') or ''} {e.get('n') or ''}")]
    keys = US if place == "us" else HK
    by = {r.get("key"): r for r in rows if r.get("key") in keys and r.get("d1") is not None and r.get("as_of") and not r.get("tracker")}
    if not own or not by:
        return None
    last = max(r["as_of"] for r in by.values())
    got = [by[k] for k in keys if k in by and by[k]["as_of"] == last]
    first = got[0]["d1"]
    alike = all((r["d1"] >= 0) == (first >= 0) for r in got)
    where = "US shares" if place == "us" else "Hong Kong shares"
    head = f"{where} " + (("rose" if first > 0 else "fell" if first < 0 else "did not move") if alike else "were mixed") + ": " + ", ".join(f"{r['label']} {pct(r['d1'], 2)}" for r in got[:2])
    n = len(own)
    names = and_list([short(e["n"]) for e in own[:3]]) if n <= 3 else f"{n} of your ETFs"
    you = f"{names} {'follows' if n == 1 else 'follow'} {'US' if place == 'us' else 'Hong Kong'} shares."
    p = _share(own, total)
    return _item(f"world-{place}-{last}", "World", day(last), head, f"That was the close of {day(last)}" + (", after Indian markets had shut." if place == "us" else "."), you,
                 [part(p), of] if p is not None else None, {"t": "etfs"}, [e["s"] for e in own][:12], part_=p or 0)


def order(page: str, got: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The industry change that touches most money first, then companies, then the rest (04 part 8)."""
    ind = got.get("industries") or []
    if page in ("equity", "all"):
        out = [*ind[:1], got.get("world_us") if page == "all" else None, got.get("news"), *ind[1:2], got.get("money"), *ind[2:], got.get("soon")]
    elif page == "etf":
        out = [got.get("world_us"), got.get("size"), got.get("news"), got.get("world_hk"), *ind[:1]]
    else:
        out = [got.get("size"), *ind[:1], got.get("news")]
    seen, kept = set(), []
    for x in out:
        if x and x["id"] not in seen:
            seen.add(x["id"])
            kept.append(x)
    return kept[:MAX_ITEMS]


def inside_rows(look: Optional[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """The listed companies inside funds or ETFs, from a look-through answer (its NSE-sector cells): {symbol: {s, n, value: part of the money in %}}."""
    out: Dict[str, Dict[str, Any]] = {}
    for c in ((look or {}).get("sector") or {}).values():
        for st in c.get("stocks") or []:
            if st.get("symbol") and st.get("w"):
                r = out.setdefault(st["symbol"], {"s": st["symbol"], "n": st.get("name") or st["symbol"], "value": 0.0})
                r["value"] += float(st["w"]) * 100
    return out

