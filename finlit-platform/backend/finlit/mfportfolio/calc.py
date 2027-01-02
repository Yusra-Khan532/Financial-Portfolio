"""Valuing the holdings. Pure code: money is Decimal and rounded half-up to the paisa, units to 4 places; ratios are rounded for display only at the end.

For one holding (its lots and its scheme's latest figures):
  invested   sum of the lots' money paid. A lot with no cost makes the holding's cost UNKNOWN (None with the reason), never 0.
  current    units x latest NAV, with the NAV's own date shown; a scheme with no NAV has no current value (reason given).
  gain       current - invested, and gain / invested in percent; only when the cost is known and above zero.
  xirr       the yearly rate that sets the dated cash flows to zero (finlit.mf.xirr: the spreadsheet's XIRR). Task #629: every buy's money out on its date,
             every sale's money in on its date (the sales first in, first out applies, in the platform(s) shown), and the value now in on the NAV date.
             Worked out on every read of the list, so it follows each add, edit or delete of a buy at once. Needs every buy and sale dated and priced, a
             NAV, no date after the NAV date, and the first buy at least MIN_XIRR_DAYS before the NAV date (a few days' move, annualised, reads as hundreds
             of percent); under a year it is still shown, with `xirrDays` so the page can say it is annualised from a short time. With one buy and no
             sale it is the compound annual growth rate (CAGR). The list's XIRR puts the cash flows of every fund that has them together.
Every figure that is missing carries its reason in a sibling `...Why` field so the page never shows a bare blank.
"""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..mf import xirr as mf_xirr
from .parse import q_money

MIN_XIRR_DAYS = 7          # task #629: was 365, so a fund bought this year never showed one; under a week no yearly rate is shown
NAV_STALE_DAYS = 7

NO_RETURNS = {
    "stopped": "This scheme has stopped publishing NAVs, so it has no recent returns.",
    "idcw": "IDCW options are not given trailing returns here; see the Growth option of the same fund.",
    "unstated": "The scheme's option is not stated, so no returns are shown.",
    "no_history": "No NAV history is stored for this scheme yet.",
    "short": "The scheme is too young for a 1, 3 or 5 year return.",
}


def dec(v: Any) -> Optional[Decimal]:
    return None if v is None else Decimal(str(v))


def num(d: Optional[Decimal], dp: int = 2) -> Optional[float]:
    return None if d is None else float(d.quantize(Decimal(1).scaleb(-dp), rounding=ROUND_HALF_UP))


def pct(numer: Decimal, denom: Decimal, dp: int = 2) -> Optional[float]:
    return None if denom <= 0 else num(numer / denom * 100, dp)


XirrLine = Tuple[str, Optional[Decimal], Optional[date]]     # (side "buy" | "sell", the amount paid or received, its date)


def xirr_of(lines: Sequence[XirrLine], current: Optional[Decimal], nav_date: Optional[date]) -> Dict[str, Any]:
    """{xirr: percent a year | None, xirrWhy, xirrKind 'cagr' | 'xirr', xirrDays: first buy to the NAV date, _flows: the dated cash flows when every one is
    known (the list's XIRR adds them up; never sent to the page)}."""
    buys = [l for l in lines if l[0] == "buy"]
    sales = [l for l in lines if l[0] != "buy"]
    out: Dict[str, Any] = {"xirr": None, "xirrWhy": None, "xirrCode": None, "xirrKind": "cagr" if len(buys) == 1 and not sales else "xirr", "xirrDays": None,
                           "_flows": None}

    def no(code: str, why: str) -> Dict[str, Any]:
        out.update(xirrCode=code, xirrWhy=why)
        return out
    if not buys:
        return no("no_buy", "No buy is recorded for this fund, so no XIRR can be worked out.")
    if current is None or nav_date is None:
        return no("no_nav", "This fund has no value now (no NAV), so no XIRR can be worked out.")
    if any(l[2] is None for l in lines):
        return no("no_date", "Add the date of this buy to see the XIRR." if len(lines) == 1 else
                  "Add the date of every buy" + (" and sale" if sales else "") + " to see the XIRR.")
    if any(l[1] is None for l in lines):
        return no("no_price", "Add the buy NAV of this buy to see the XIRR." if len(lines) == 1 else
                  "Add the buy NAV of every buy" + (" and the NAV of every sale" if sales else "") + " to see the XIRR.")
    if any(l[2] > nav_date for l in lines):
        return no("future", "A buy or sale is dated after the latest NAV date, so no XIRR can be worked out yet.")
    paid = sum((l[1] for l in buys), Decimal(0))
    if paid <= 0:
        return no("nothing_paid", "Nothing was paid for these units, so no XIRR can be worked out.")
    first = min(l[2] for l in buys)
    out["xirrDays"] = (nav_date - first).days
    out["_flows"] = ([(l[2].toordinal(), -float(l[1])) for l in buys if l[1] > 0] + [(l[2].toordinal(), float(l[1])) for l in sales if l[1] > 0]
                     + [(nav_date.toordinal(), float(current))])
    x, code, why = _rate(out["_flows"], out["xirrDays"])
    out.update(xirr=x, xirrCode=code, xirrWhy=why)
    return out


def _rate(flows: List[Tuple[int, float]], days: int) -> Tuple[Optional[float], Optional[str], Optional[str]]:
    """The yearly rate of dated cash flows, in percent to two places, or None with a short code and the reason."""
    if days < MIN_XIRR_DAYS:
        return None, "short", "The first buy is under a week before the latest NAV: too short a time for a yearly rate."
    r = mf_xirr(flows)
    if r is None or r <= -1:
        return None, "no_fit", "No yearly rate fits these buys and the value now."
    return round(r * 100, 2), None, None


def _followed(h: Dict[str, Any], s: Optional[Dict[str, Any]], data_date: Optional[date]) -> Dict[str, Any]:
    """A fund that is only followed (no units, cost or date given): its own facts show, every money figure says why it is blank, and it is never valued as zero."""
    nav = dec(s["nav"]) if s and s["nav"] is not None else None
    nav_date: Optional[date] = s["nav_date"] if s else None
    why = "No units were added for this fund, so its value is not worked out."
    stale = bool(s) and nav_date is not None and (not s["active"] or (data_date is not None and (data_date - nav_date).days > NAV_STALE_DAYS))
    return {
        "id": h["id"], "code": h["code"], "folio": h["folio"], "units": None, "lots": [], "followed": True,
        "invested": None, "investedWhy": why, "current": None, "currentWhy": why,
        "nav": num(nav, 4) if nav is not None else None, "navDate": nav_date.isoformat() if nav_date else None, "navStale": stale,
        "navNote": ("This NAV is older than the other funds' (from " + nav_date.strftime("%d %b %Y") + ").") if stale and nav_date else None,
        "gain": None, "gainPct": None, "gainWhy": why, "xirr": None, "xirrWhy": why, "xirrCode": "no_units", "xirrKind": "cagr", "xirrDays": None,
    }



def value_holding(h: Dict[str, Any], s: Optional[Dict[str, Any]], data_date: Optional[date]) -> Dict[str, Any]:
    """One holding's row for the page. `h` = {id, code, folio, lots: [{id, units, invested, bought_on}]}, `s` = the scheme's row (None if it vanished)."""
    lots = [(l["units"], l["invested"], l["bought_on"]) for l in h["lots"]]
    if not lots:
        return _followed(h, s, data_date)
    units = sum((l[0] for l in lots), Decimal(0))
    cost_known = all(l[1] is not None for l in lots)
    invested = q_money(sum((l[1] for l in lots), Decimal(0))) if cost_known else None
    nav = dec(s["nav"]) if s and s["nav"] is not None else None
    nav_date: Optional[date] = s["nav_date"] if s else None
    current = q_money(units * nav) if nav is not None and nav > 0 else None
    out: Dict[str, Any] = {
        "id": h["id"], "code": h["code"], "folio": h["folio"], "units": num(units, 4),
        "lots": [{"id": l["id"], "units": num(l["units"], 4), "invested": num(l["invested"]), "boughtOn": l["bought_on"].isoformat() if l["bought_on"] else None} for l in h["lots"]],
        "invested": num(invested), "investedWhy": None if cost_known else "The amount paid is not known" + (" for every purchase." if len(lots) > 1 else ". Add it to see the gain."),
        "current": num(current), "currentWhy": None if current is not None else ("The scheme is no longer in the fund list." if s is None else "This scheme has no NAV yet, so it cannot be valued."),
        "nav": num(nav, 4) if nav is not None else None, "navDate": nav_date.isoformat() if nav_date else None,
    }
    stale = bool(s) and nav_date is not None and (not s["active"] or (data_date is not None and (data_date - nav_date).days > NAV_STALE_DAYS))
    out["navStale"] = stale
    out["navNote"] = (("This scheme has stopped publishing NAVs; the value uses its last NAV, from " if s and not s["active"] else "This NAV is older than the other funds' (from ")
                      + nav_date.strftime("%d %b %Y") + (")." if not (s and not s["active"]) else ".")) if stale and nav_date else None
    if current is not None and invested is not None and invested > 0:
        gain = current - invested
        out.update(gain=num(gain), gainPct=pct(gain, invested), gainWhy=None)
    else:
        out.update(gain=None, gainPct=None, gainWhy=(out["currentWhy"] if current is None else out["investedWhy"] if not cost_known else "Nothing was paid for these units, so a percentage gain is not meaningful."))
    # task #629: the buys and sales in the platform(s) shown (api.holdings_of, book.cash_lines); without them (a direct call) what is left of each buy
    flows = h.get("flows")
    lines = ([("sell" if (l.get("side") or "buy") == "sell" else "buy", l["invested"], l["bought_on"]) for l in flows] if flows is not None
             else [("buy", l[1], l[2]) for l in lots])
    out.update(xirr_of(lines, current, nav_date))
    return out


def summarize(rows: List[Dict[str, Any]], score_locked: bool) -> Dict[str, Any]:
    """Totals over the holdings' rows (as `value_holding` made them, plus the scheme facts). Sums use Decimal; the gain covers only the funds whose cost AND
    value are both known, and says how many that is. `score` is `list_score`: the funds with units and a score, by value."""
    n = len(rows)
    valued = [r for r in rows if r["current"] is not None]
    both = [r for r in valued if r["invested"] is not None]
    cur_all = sum((dec(r["current"]) for r in valued), Decimal(0))
    inv = sum((dec(r["invested"]) for r in both), Decimal(0))
    cur_both = sum((dec(r["current"]) for r in both), Decimal(0))
    gain = cur_both - inv
    dates = [r["navDate"] for r in valued if r["navDate"]]
    out: Dict[str, Any] = {
        "funds": n, "valued": len(valued), "withCost": len(both),
        "invested": num(inv) if both else None, "current": num(cur_all) if valued else None,
        "gain": num(gain) if both else None, "gainPct": pct(gain, inv) if both else None,
        "gainFunds": len(both),
        "navFrom": min(dates) if dates else None, "navTo": max(dates) if dates else None,
    }
    notes = []
    followed = sum(1 for r in rows if r.get("followed"))
    if n and len(valued) < n - followed:
        notes.append(f"{n - followed - len(valued)} of {n - followed} funds could not be valued (no NAV), so they are left out of the totals.")
    if valued and len(both) < len(valued):
        notes.append(f"The gain covers {len(both)} of {len(valued)} valued funds: the others have no amount paid.")
    out["notes"] = notes
    # task #629: the list's XIRR puts together the cash flows of every fund that has all of them (each buy and sale dated and priced, a NAV), whether or not
    # that fund alone is old enough for its own; it says how many of the funds with units that is (xirrOf)
    flows: List[Tuple[int, float]] = []
    used = 0
    for r in rows:
        if r.get("_flows"):
            used += 1
            flows += r["_flows"]
    out["xirrFunds"], out["xirrOf"] = used, n - followed
    out["xirrDays"] = (max(d for d, a in flows if a > 0) - min(d for d, a in flows if a < 0)) if used else None
    if used:
        out["xirr"], out["xirrCode"], out["xirrWhy"] = _rate(flows, out["xirrDays"])
    elif not n:
        out["xirr"], out["xirrCode"], out["xirrWhy"] = None, None, None
    elif not out["xirrOf"]:
        out["xirr"], out["xirrCode"], out["xirrWhy"] = None, "no_units", "Add units, a buy NAV and a date to see the XIRR."
    else:
        codes = {r.get("xirrCode") for r in rows if not r.get("followed")}
        one = next(iter(codes)) if len(codes) == 1 else None      # every fund misses the same thing: say that thing
        out["xirr"], out["xirrCode"] = None, one or "mixed"
        out["xirrWhy"] = {"no_date": "Add the date of each buy to see the XIRR.", "no_price": "Add the buy NAV of each buy to see the XIRR.",
                          "no_nav": "Your funds have no NAV yet, so no XIRR can be worked out.",
                          "future": "A buy or sale is dated after the latest NAV date, so no XIRR can be worked out yet."}.get(
                              one or "", "No fund has every buy dated and priced, with a NAV, yet: add the dates and buy NAVs to see the XIRR.")
    out["score"] = {"locked": True, "value": None, "label": None, "why": None} if score_locked else list_score(
        [{"key": r.get("code"), "value": r["current"], "followed": bool(r.get("followed")), "score": (r.get("score") or {}).get("final"),
          "parts": (r.get("score") or {}).get("parts")} for r in rows])
    return out


SCORE_PARTS = ("performance", "risk", "cost", "quality")


def list_score(funds: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The Mutual Fund Score of a list of funds (task #929, change 7): the one function behind the MF portfolio and All my investments, so both pages show
    the same figure. It counts the funds that have units (a value) AND a score, by value; when no fund has a value, every fund with a score counts the same.
    `funds`: [{key, value (rupees or None), followed, score, parts}]. The answer says how many it counts (`funds`), which (`counted`), how many funds with
    units have no score (`noScore`), how many without units it leaves out (`leftOut`), and the share of the valued money it covers (`covers`, %)."""
    valued = [f for f in funds if f.get("value") is not None and float(f["value"]) > 0]
    pool = valued or funds
    left = len([f for f in funds if f not in valued and f.get("followed")]) if valued else 0
    use = [(f, dec(f["value"]) if valued else Decimal(1)) for f in pool if f.get("score") is not None]
    none = len(pool) - len(use)
    out: Dict[str, Any] = {"locked": False, "value": None, "label": None, "why": None, "funds": len(use), "leftOut": left, "noScore": none,
                           "counted": [f.get("key") for f, _ in use], "parts": None, "byValue": bool(valued), "covers": None}
    if not use:
        if pool:
            out["why"] = f"None of your {len(pool)} funds has a score yet." if len(pool) > 1 else "Your fund has no score yet."
        return out
    tot = sum(w for _, w in use)
    val = round(float(sum(Decimal(str(f["score"])) * w for f, w in use) / tot), 1)
    parts: Dict[str, Optional[float]] = {}
    for k in SCORE_PARTS:
        have = [(Decimal(str(f["parts"][k])), w) for f, w in use if (f.get("parts") or {}).get(k) is not None]
        parts[k] = round(float(sum(v * w for v, w in have) / sum(w for _, w in have)), 1) if have else None
    every = sum(dec(f["value"]) for f in valued) if valued else Decimal(len(pool))
    out.update(value=val, label=label_of(val), parts=parts, covers=round(float(tot / every * 100), 1))
    return out


def label_of(score: float) -> str:
    from ..mfscore.engine import label_of as lab
    return lab(score) or ""


def _share(parts: Dict[str, Decimal], total: Decimal, keep: int = 8) -> List[Dict[str, Any]]:
    items = sorted(parts.items(), key=lambda kv: (-kv[1], kv[0]))
    top, rest = items[:keep], items[keep:]
    out = [{"label": k, "value": num(v), "pct": pct(v, total, 1)} for k, v in top]
    if rest:
        rv = sum((v for _, v in rest), Decimal(0))
        out.append({"label": f"{len(rest)} others", "value": num(rv), "pct": pct(rv, total, 1)})
    return out


def allocation(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Share of the current value by category and by fund house (valued funds only)."""
    valued = [r for r in rows if r["current"] is not None]
    total = sum((dec(r["current"]) for r in valued), Decimal(0))
    cat: Dict[str, Decimal] = {}
    amc: Dict[str, Decimal] = {}
    for r in valued:
        v = dec(r["current"])
        cat[r["categoryLabel"] or "Other"] = cat.get(r["categoryLabel"] or "Other", Decimal(0)) + v
        amc[r["amc"] or "Other"] = amc.get(r["amc"] or "Other", Decimal(0)) + v
    return {"byCategory": _share(cat, total) if total > 0 else [], "byAmc": _share(amc, total) if total > 0 else []}


def concentration(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A plain-words look at how the value is spread. Descriptive only: it says what is, never what to do."""
    valued = sorted((r for r in rows if r["current"] is not None), key=lambda r: -r["current"])
    total = sum((dec(r["current"]) for r in valued), Decimal(0))
    if not valued or total <= 0:
        return {"level": None, "text": "Add funds with a NAV to see how your money is spread.", "top1Pct": None, "top3Pct": None}
    top1 = pct(dec(valued[0]["current"]), total, 1)
    top3 = pct(sum((dec(r["current"]) for r in valued[:3]), Decimal(0)), total, 1)
    amcs: Dict[str, Decimal] = {}
    for r in valued:
        amcs[r["amc"]] = amcs.get(r["amc"], Decimal(0)) + dec(r["current"])
    amc_name, amc_val = max(amcs.items(), key=lambda kv: (kv[1], kv[0]))
    amc_pct = pct(amc_val, total, 1)
    n = len(valued)
    level = "concentrated" if (top1 or 0) >= 35 or (top3 or 0) >= 70 and n > 3 else "moderate" if (top1 or 0) >= 20 or (top3 or 0) >= 55 else "spread"
    if n == 1:
        text = f"All of the value is in one fund ({valued[0]['name']})."
        level = "concentrated"
    else:
        text = f"Your largest fund, {valued[0]['name']}, is {top1:g}% of the current value" + (f"; the three largest together are {top3:g}%." if n > 3 else ".")
        if len(amcs) < n and (amc_pct or 0) >= 40:
            text += f" {amc_pct:g}% sits with one fund house ({amc_name})."
        text += {"concentrated": " The value rests on very few funds.", "moderate": " The value is fairly spread, with a few larger funds.", "spread": " The value is spread across many funds."}[level]
    text += " Different funds can hold the same shares; this counts funds, not what is inside them."
    return {"level": level, "text": text, "top1Pct": top1, "top3Pct": top3, "topFund": valued[0]["name"], "topAmc": amc_name, "topAmcPct": amc_pct}
