"""Task #935, part B (26 Dec 2026): share counts settled by hand from a company's own filing, for the few companies whose market value from the
provider contradicts it. The ONE place that changes such a figure; every other company's market value is untouched.

Found on 26 Dec 2026: Evonile Pharma at Rs 6,372 Cr, which needs 4.32 crore shares at its price; its filing of 4 Dec 2026 says 2,46,90,797 fully paid
and 1,02,87,832 partly paid. Nothing is corrected automatically: of 16 large differences found that day most were right at the provider and old
in FinLit's accounts (a QIP, a bonus). A person reads the filing and adds a row here, with its date and link.

A row does one of two things:
  settled   market value = the FULLY PAID shares x the price, with words saying what is left out. Partly paid shares trade apart, at their own price,
            which FinLit does not hold, so they are never valued at the full share's price;
  checking  no share count could be settled: "not available, being checked", and every figure built on the market value is blank with that reason.
A settled row turns into "checking" by itself, never back into the provider's figure:
  - after its `until` day (a first and final call makes partly paid shares fully paid: somebody has to look again);
  - when the price is far from the price it was settled at (PRICE_LOW to PRICE_HIGH times): a split or bonus since then changes the count.
The provider's own P/B, P/S, P/E and P/FCF of such a company rest on its share count too, so they are not shown; FinLit works them out.
To end a row, delete it: the provider's figure is used again from the next quote.

Task #948 (27 Dec 2026): a rights entitlement (NATCO-RE) is no company and has no market value. The provider multiplies the company's share count or
sends one all the same (Rs 16,491 Cr beside NATCO-RE), so every such listing is answered here too: no market value, with the words that say so.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from .screener.trading import is_entitlement

IST = timezone(timedelta(hours=5, minutes=30))
PRICE_LOW, PRICE_HIGH = 0.6, 1.7      # a 1:1 bonus halves the price; a real move of this size is worth a look as well
REWORK = "Being worked out again on the share count from the company's filing."
CHECKING = "Not available, being checked: the share count behind this company's market value could not be settled from its filings yet."
NO_COMPANY = "A rights entitlement has no market value of its own: it is a temporary right to buy shares, not a company."
MULTIPLES = ("pe", "pb", "ps", "pfcf", "ev_ebitda")


@dataclass(frozen=True)
class Settled:
    full: Optional[int]             # fully paid shares; None: not settled ("checking")
    day: date                       # the filing's date
    link: str                       # where the filing was read
    until: date                     # the last day this row is used
    price: Optional[float] = None   # the share price when it was settled
    partly: int = 0                 # partly paid shares, named and left out


ROWS: Dict[str, Settled] = {
    # Outcome of the Rights Issue Committee meeting of 4 Dec 2026 (Regulation 30, to BSE; from the company's own site): "2,46,90,797 fully paid-up equity
    # shares of Rs 5 each and 1,02,87,832 partly paid-up equity shares of Rs 5 each (with Rs 3.75 paid-up)"; Rs 215 a share is still to be called
    "EVONILE": Settled(full=24690797, partly=10287832, day=date(2026, 12, 4), until=date(2027, 3, 31), price=1473.8,
                       link="https://evonilepharma.com/pdfs/investors/ri/Outcome%20of%20the%20Rights%20Issue%20Committee%20Meeting%2004.12.2026.pdf"),
}


def _lakh(n: int) -> str:
    s = str(n)
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return f"{head},{tail}" if head else tail


def covers(symbol: Any) -> bool:
    return str(symbol or "").upper() in ROWS or is_entitlement(symbol)


def value(symbol: Any, price: Any, today: Optional[date] = None) -> Optional[Tuple[Optional[float], str, str]]:
    """(market value in Rs crore or None, "filing" | "checking" | "entitlement", the words beside it) for a company with a row and a rights entitlement, else None. Pure."""
    if is_entitlement(symbol):
        return None, "entitlement", NO_COMPANY
    r = ROWS.get(str(symbol or "").upper())
    if r is None:
        return None
    today = today or datetime.now(IST).date()
    p = float(price) if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0 else None
    if r.full is None or today > r.until or p is None or (r.price and not PRICE_LOW <= p / r.price <= PRICE_HIGH):
        return None, "checking", CHECKING
    words = f"{_lakh(r.full)} fully paid shares x the price (filing of {r.day.day} {r.day.strftime('%b %Y')})"
    return round(p * r.full / 1e7, 2), "filing", words + (f"; without {_lakh(r.partly)} partly paid rights shares." if r.partly else ".")


def built(profile: Any, symbol: Any) -> bool:
    """Was this stored report BUILT on the row's count (snapshot.build notes it in the profile)? A report whose price alone was refreshed since was not:
    every multiple in it, the provider's and FinLit's own, still rests on the count that was set aside. Pure."""
    r = ROWS.get(str(symbol or "").upper())
    return bool(r and r.full and isinstance(profile, dict) and profile.get("marketCapShares") == r.full)


def on_quote(quote: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """The quote with its settled market value (None while it is being checked); the same object for every other company. Pure."""
    if not quote or not covers(symbol):
        return quote
    return {**quote, "marketCapCr": value(symbol, quote.get("price"), today)[0]}     # type: ignore[index]


def on_summary(summary: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> bool:
    """A stored summary's market values and their words follow the row: the quote, the profile card and the "Today" key metric. True when the company
    has a row; nothing is touched for any other company."""
    q = summary.get("quote")
    if not covers(symbol) or not isinstance(q, dict):
        return False
    cap, source, words = value(symbol, q.get("price"), today)      # type: ignore[misc]
    q["marketCapCr"] = cap
    if isinstance(summary.get("profile"), dict):
        summary["profile"].update(marketCapCr=cap, marketCapSource=source, marketCapNote=words)
    for m in summary.get("keyMetrics") or []:
        if isinstance(m, dict) and m.get("key") == "market_cap":
            m["value"] = cap
    return True


def on_ratios(view: Dict[str, Any], symbol: Any, price: Any, today: Optional[date] = None) -> None:
    """The ratio view of a company with a row: the words on its market value; while it is being checked every multiple is blank with that reason."""
    got = value(symbol, price, today)
    if got is None:
        return
    cap, _, words = got
    latest, blanks = view.setdefault("latest", {}), view.setdefault("blanks", {})
    if cap is not None:
        if isinstance(latest.get("market_cap"), dict):
            latest["market_cap"].update(rule="filing", note=words)
        for k in MULTIPLES:       # the build's own words for a figure FinLit works out say the provider sent none; here it was left out on purpose
            e = latest.get(k)
            if isinstance(e, dict) and str(e.get("note") or "").startswith("FinEdge sent no"):
                e["note"] = "Worked out by FinLit on the share count above: " + e["note"].split("worked out by FinLit as ", 1)[-1]
        return
    for k in ("market_cap", *MULTIPLES):
        latest.pop(k, None)
        blanks[k] = words


def guard_body(section: str, body: bytes, etag: str, symbol: Any, summary: Optional[bytes] = None, today: Optional[date] = None) -> Tuple[bytes, str]:
    """A stored summary or ratios section as served (store.get_section): a report stored before the row, or before the row turned into "checking", follows
    it at once, not only at the next price change or rebuild. The stored row stays as it is; the etag changes only when the body did. Every multiple in a
    report not built on the settled count (built) is blank with REWORK until the rebuild. `summary`: the stored summary, for the price. Pure."""
    if not covers(symbol) or section not in ("summary", "ratios"):
        return body, etag
    old = json.loads(bytes(body))
    new = json.loads(bytes(body))
    if section == "summary":
        on_summary(new, symbol, today)
        checking = (new.get("profile") or {}).get("marketCapSource") in ("checking", "entitlement")
        for m in new.get("keyMetrics") or []:
            if isinstance(m, dict) and m.get("key") in MULTIPLES and (checking or not built(old.get("profile"), symbol)):
                m["value"] = None
    else:
        summ = json.loads(bytes(summary)) if summary else {}
        price = (summ.get("quote") or {}).get("price")
        latest = new.setdefault("latest", {})
        cap, source, words = value(symbol, price, today)        # type: ignore[misc]
        if source == "filing" and not built(summ.get("profile"), symbol):
            for k in MULTIPLES:
                if latest.pop(k, None) is not None:
                    new.setdefault("blanks", {})[k] = REWORK
            if isinstance(latest.get("market_cap"), dict):
                latest["market_cap"].update(value=cap, rule="filing", note=words)
        elif source != "filing":
            on_ratios(new, symbol, price, today)
    if new == old:
        return body, etag
    out = json.dumps(new, ensure_ascii=False, separators=(",", ":")).encode()
    return out, f"{etag}-{hashlib.sha1(out).hexdigest()[:8]}"      # nosec B324 - cache validator, not security
