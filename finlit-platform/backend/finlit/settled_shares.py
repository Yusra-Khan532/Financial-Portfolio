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

PER SHARE (27 Dec 2026, the FinLit AI coordinator's question). After the row, Bosch's market value is right and its accounts still say Rs 940 a share, on
the 2.95 crore shares of before. For a row with a record date (`ex`), as long as the newest share count in the company's stored accounts is not the row's
own (`per_share_old`): earnings per share stay as reported, with words beside them (`perShareNote`); the dividend yield, the Graham value, the screener's
other figures per share are left out with that reason. Nothing is divided by us: the provider restates the accounts by itself later (it did for Tech
Mahindra), and then all of this ends by itself. The 52-week high is left out only when it does not fit the year's prices on today's shares (`top`,
`high_fits`): Bosch's did not, those of Choice, SBCL, Kapston, VGL and Sobhagya did.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

IST = timezone(timedelta(hours=5, minutes=30))
PRICE_LOW, PRICE_HIGH = 0.6, 1.7      # a 1:1 bonus halves the price; a real move of this size is worth a look as well
REWORK = "Being worked out again on the share count from the company's filing."
CHECKING = "Not available, being checked: the share count behind this company's market value could not be settled from its filings yet."
MULTIPLES = ("pe", "pb", "ps", "pfcf", "ev_ebitda")


@dataclass(frozen=True)
class Settled:
    full: Optional[int]             # fully paid shares; None: not settled ("checking")
    day: date                       # the filing's date
    link: str                       # where the filing was read
    until: date                     # the last day this row is used
    price: Optional[float] = None   # the share price when it was settled
    top: Optional[float] = None     # the highest close of the last year on TODAY's shares, from the price history: what a provider's 52-week high must fit
    partly: int = 0                 # partly paid shares, named and left out
    ex: Optional[date] = None       # the record date of the bonus or split the count is of; the figures per share of accounts from before it are per old share
    what: str = ""                  # "bonus", "split", "split and bonus"


ROWS: Dict[str, Settled] = {
    # Outcome of the Rights Issue Committee meeting of 4 Dec 2026 (Regulation 30, to BSE; from the company's own site): "2,46,90,797 fully paid-up equity
    # shares of Rs 5 each and 1,02,87,832 partly paid-up equity shares of Rs 5 each (with Rs 3.75 paid-up)"; Rs 215 a share is still to be called
    "EVONILE": Settled(full=24690797, partly=10287832, day=date(2026, 12, 4), until=date(2027, 3, 31), price=1473.8,
                       link="https://evonilepharma.com/pdfs/investors/ri/Outcome%20of%20the%20Rights%20Issue%20Committee%20Meeting%2004.12.2026.pdf"),
    # 27 Dec 2026: bonuses and splits whose new shares the provider's count did not have days later. Each count is the one after the action, in the
    # company's own filing to NSE; the price the page showed that day had already changed, so the market value was too low by the same factor
    # "Paid-up Equity share capital (Post-bonus issue) 589,922,000", Rs 2 each: split Rs 10 to Rs 2, then 3:1 bonus, record date 23 Dec. Shown: 8,583 Cr on 2.95 crore
    "BOSCHLTD": Settled(top=3270.0, full=589922000, ex=date(2026, 12, 23), what="split and bonus", day=date(2026, 12, 24), until=date(2027, 3, 31), price=2910.0,
                        link="https://nsearchives.nseindia.com/corporate/BOSCHLTD2024_24122026083757_Letter2SEintimationofallotment.pdf"),
    # "Post Allotment ... divided into 44,65,67,624 Equity Shares of Rs. 10/- each": 1:1 bonus, record date 18 Dec, allotted 21 Dec. Shown: 8,144 Cr on 22.28 crore
    "CHOICEIN": Settled(top=425.15, full=446567624, ex=date(2026, 12, 18), what="bonus", day=date(2026, 12, 21), until=date(2027, 3, 31), price=365.55,
                        link="https://nsearchives.nseindia.com/corporate/CHOICE_21122026125232_upload.pdf"),
    # "Post-Bonus paid-up share capital will be Rs. 34,56,25,200/- divided into 17,28,12,600 equity shares of Rs. 2/- each": 2:1 bonus, record date 24 Dec (the
    # price is ex-bonus since that day; the allotment itself was not filed yet when this row was written). Shown: 2,259 Cr on 5.76 crore
    "SBCL": Settled(top=421.06, full=172812600, ex=date(2026, 12, 24), what="bonus", day=date(2026, 11, 4), until=date(2027, 3, 31), price=392.1,
                    link="https://nsearchives.nseindia.com/corporate/SBCL_04112026143830_Outcome_04112026.pdf"),
    # "Issued, paid-up and subscribed Share Capital Rs.15,21,60,915 divided into 15,21,60,915 Equity Shares of face value of Rs. 1/-": split Rs 5 to Re 1, record
    # date 10 Dec, new ISIN active that day (filing of 8 Dec). Shown: 365 Cr on 3.04 crore
    "KAPSTON": Settled(top=152.15, full=152160915, ex=date(2026, 12, 10), what="split", day=date(2026, 10, 20), until=date(2027, 3, 31), price=120.1,
                       link="https://nsearchives.nseindia.com/corporate/KAPSTON_20102026181029_KSLOUTCOME.pdf"),
    # "Paid up capital ... Post Sub-division/Split 12,88,21,695", Rs 2 each: split Rs 5 to Rs 2, record date 27 Nov. Shown: 111 Cr on 5.15 crore
    "VGL": Settled(top=31.07, full=128821695, ex=date(2026, 11, 27), what="split", day=date(2026, 12, 2), until=date(2027, 3, 31), price=21.56,
                   link="https://nsearchives.nseindia.com/corporate/AARVEEDEN_02122026160830_Letter_of_Confirmation_signed.pdf"),
    # "the allotment of 96840000 Equity Shares ... 5 new for every 1 existing": 1,93,68,000 before, 11,62,08,000 after; bonus, record date 8 Dec. The filing
    # names the new shares only, the total is theirs and the ones they were given on. Shown in the lists: 408 Cr at 45.15
    "CKKRETAIL": Settled(top=52.27, full=116208000, ex=date(2026, 12, 8), what="bonus", day=date(2026, 12, 9), until=date(2027, 3, 31), price=45.15,
                         link="https://nsearchives.nseindia.com/corporate/CKKRETAIL_09122026125048_Outcome.pdf"),
    # Sobhagya Mercantile (BSE only): "has approved the allotment of 10,39,90,000 Equity Shares ... 10 for every 1 existing", record date 18 Dec: 1,03,99,000
    # before, 11,43,89,000 after. Read in a broker's copy of the filing of 21 Dec, not in the filing itself: BSE does not answer from here. Shown: 235 Cr
    "512014": Settled(top=226.35, full=114389000, ex=date(2026, 12, 18), what="bonus", day=date(2026, 12, 21), until=date(2027, 3, 31), price=226.35,
                      link="https://www.jmfinancialservices.in/market-news-and-insights/1755135"),
    # Mitsu Chem Plast (moved to NSE on 25 Nov 2026): NumberOfFullyPaidUpEquityShares 13577956 in its shareholding pattern of 24 Nov, filed 1 Dec; no bonus or
    # split. The provider's market value for the new symbol is an earlier day's (this count x 201.88, the price of early December). Shown: 274 Cr at 169.99
    "MITSU": Settled(full=13577956, day=date(2026, 11, 24), until=date(2027, 3, 31), price=169.99,
                     link="https://nsearchives.nseindia.com/corporate/xbrl/SHP_1762520_01122026120322_WEB.xml"),
    # Not settled, so nothing is shown. Mittal Life Style: 10 shares of Re 1 into 1 of Rs 10, record date 15 Dec, not traded since the 14th; its filing gives
    # the count after it once as 4,40,00,000 and, by the capital in the same line, as 4,44,00,000. Shown: 395 Cr, about ten times too much
    "MITTAL": Settled(full=None, day=date(2026, 7, 28), until=date(2027, 3, 31), link="https://nsearchives.nseindia.com/corporate/MITTAL_28072026170444_R_30_Outcome_Consolidation_signed.pdf"),
    # JOJO (BSE only): split Rs 5 to Re 1, record date 11 Dec, after a 1:1 bonus in October; no notice with the count after both found. Shown in the lists: 716 Cr
    "JOJO": Settled(full=None, day=date(2026, 11, 30), until=date(2027, 3, 31), link="https://www.bseindia.com/stockinfo/AnnPdfOpen.aspx?Pname=42f4409b-2024-4837-814f-887abb8e3ef8.pdf"),
}


# new shares for each old one, of a company whose accounts are still per share of before its bonus or split (the filings above); every other row: 1
NEW_PER_OLD: Dict[str, float] = {"BOSCHLTD": 20, "CHOICEIN": 2, "SBCL": 3, "KAPSTON": 5, "VGL": 2.5, "CKKRETAIL": 6, "512014": 11}


def _lakh(n: int) -> str:
    s = str(n)
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        head, tail = head[:-2], head[-2:] + "," + tail
    return f"{head},{tail}" if head else tail


def covers(symbol: Any) -> bool:
    return str(symbol or "").upper() in ROWS


def value(symbol: Any, price: Any, today: Optional[date] = None) -> Optional[Tuple[Optional[float], str, str]]:
    """(market value in Rs crore or None, "filing" | "checking", the words beside it) for a company with a row, else None. Pure."""
    r = ROWS.get(str(symbol or "").upper())
    if r is None:
        return None
    today = today or datetime.now(IST).date()
    p = float(price) if isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0 else None
    if r.full is None or today > r.until or p is None or (r.price and not PRICE_LOW <= p / r.price <= PRICE_HIGH):
        return None, "checking", CHECKING
    words = f"{_lakh(r.full)} fully paid shares x the price (filing of {r.day.day} {r.day.strftime('%b %Y')})"
    return round(p * r.full / 1e7, 2), "filing", words + (f"; without {_lakh(r.partly)} partly paid rights shares." if r.partly else ".")


def count(symbol: Any, price: Any, today: Optional[date] = None) -> Optional[Tuple[Optional[float], str]]:
    """(crore shares, the words beside them) for a company with a row, (None, why) while it is being checked, None for every other company. The ONE
    count to use beside the settled market value: the accounts' own (diluted) count is the one before the bonus or split. Pure."""
    got = value(symbol, price, today)
    if got is None:
        return None
    r = ROWS.get(str(symbol).upper())      # value() may answer for a listing without a row: no count then, only its words
    return (r.full / 1e7 if r and r.full and got[1] == "filing" else None), got[2]


def share_basis(symbol: Any, price: Any, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """What the Prism calculation is told (prism._report_body): the settled count in crore and the new shares per old one, or why there is none; None for
    every other company. `mark` is kept in the report, so a stored one made on another count is found (prism._pending). `price` None: not known now, the
    row's own price stands in, so a missing list price never turns a settled count into "checking". Pure."""
    r = ROWS.get(str(symbol or "").upper())
    if r is None:
        return None
    got = count(symbol, r.price if price is None else price, today)
    if got is None or got[0] is None:
        return {"checking": CHECKING, "mark": "checking"}
    return {"sharesCr": got[0], "newPerOld": float(NEW_PER_OLD.get(str(symbol).upper(), 1)), "mark": str(r.full)}


def marks(symbol: Any) -> Tuple[str, ...]:
    """The marks a stored Prism report of this company may carry (share_basis): "" for a company without a row. Pure."""
    r = ROWS.get(str(symbol or "").upper())
    return ("",) if r is None else (("checking",) if r.full is None else (str(r.full), "checking"))


NEW_COUNT = 0.03         # the accounts' count within 3% of the row's: they are on the new shares


def accounts_count(financials: Any) -> Optional[float]:
    """The newest share count (crore) of a report's accounts, the quarters first when they are as new. Pure."""
    from .sharecheck import newest_of
    got = [c for c in (newest_of(((t.get("rows") or {}).get("diluted_shares_cr")), t.get("periodEnds"))
                       for t in ((((financials or {}).get(k) or {}).get("pl") or {}) for k in ("quarterly", "yearly"))) if c]
    return max(got, key=lambda c: c[1])[0] if got else None


def per_share_old(symbol: Any, count: Optional[float]) -> Optional[str]:
    """"split and bonus of 23 Dec 2026" for a company whose stored accounts (their newest `count`, crore; None when they state none) are still per share
    of before it, or None: no row, no record date, or the accounts carry the new count. Pure."""
    r = ROWS.get(str(symbol or "").upper())
    if r is None or r.ex is None or r.full is None or (count and abs(count * 1e7 / r.full - 1) <= NEW_COUNT):
        return None
    return f"{r.what} of {r.ex.day} {r.ex.strftime('%b %Y')}"


# the reason of each figure, true for that figure; `{}` is per_share_old's answer
EPS_WORDS = "Earnings per share are on the shares before the {}; the new shares are not counted yet."
EPS_OUT = "Earnings per share are not shown here: they are on the shares before the {}."
HIGH_OUT = "The 52-week high is not shown: it is from before the {}."
HIGH_UNSURE = "The 52-week high is not shown: it may be from before the {}."
HIGH_ROOM = 1.25         # a day's high lies above its close; a high further above the row's `top` (or the price now) is one on the old shares


def high_fits(symbol: Any, high: Any, price: Any = None) -> bool:
    """Is this 52-week high one on today's shares? True for every company without a bonus or split here. A provider adjusts some and not others: on
    28 Dec 2026 Choice's 430.00 was right (highest close 425.15), Bosch's 8,998.47 had the split taken off and the bonus not (3,270). Pure."""
    r = ROWS.get(str(symbol or "").upper())
    if r is None or r.ex is None or not high:
        return True
    return bool(r.top and high <= HIGH_ROOM * max(r.top, price or 0))


def high_words(symbol: Any, act: str) -> str:
    r = ROWS.get(str(symbol or "").upper())
    return (HIGH_OUT if r and r.top else HIGH_UNSURE).format(act)
YIELD_OUT = "The dividend yield is not shown: the dividends were paid on the shares before the {}."


def no_dividend(entry: Any) -> bool:
    """A yield of exactly 0: no dividend in the last 12 months, true on any share count, so it stays (28 Dec 2026: four companies that paid none said
    their dividends "were paid on the shares before" the bonus). `entry`: the figure, or a ratio view's {"value": ...}. Pure."""
    v = entry.get("value") if isinstance(entry, dict) else entry
    return v is not None and v == 0


def on_financials(fin: Dict[str, Any], symbol: Any) -> None:
    """The words beside earnings per share, on the accounts of a company they concern, and `perShareOld`, which is what a reader asks (never the words)."""
    act = per_share_old(symbol, accounts_count(fin))
    for k in ("perShareNote", "perShareOld"):
        fin.pop(k, None)
    if act:
        fin["perShareNote"], fin["perShareOld"] = EPS_WORDS.format(act), True


def built(profile: Any, symbol: Any) -> bool:
    """Was this stored report BUILT on the row's count (snapshot.build notes it in the profile)? A report whose price alone was refreshed since was not:
    every multiple in it, the provider's and FinLit's own, still rests on the count that was set aside. Pure."""
    r = ROWS.get(str(symbol or "").upper())
    return bool(r and r.full and isinstance(profile, dict) and profile.get("marketCapShares") == r.full)


def on_quote(quote: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """The quote with its settled market value (None while it is being checked); the same object for every other company. Pure."""
    if not quote or not covers(symbol):
        return quote
    out = {**{k: v for k, v in quote.items() if k != "capHold"}, "marketCapCr": value(symbol, quote.get("price"), today)[0]}     # type: ignore[index]
    if not high_fits(symbol, out.get("high52"), out.get("price")):
        out["high52"] = None
    return out


def on_summary(summary: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> bool:
    """A stored summary's market values and their words follow the row: the quote, the profile card and the "Today" key metric. True when the company
    has a row; nothing is touched for any other company."""
    q = summary.get("quote")
    if not covers(symbol) or not isinstance(q, dict):
        return False
    cap, source, words = value(symbol, q.get("price"), today)      # type: ignore[misc]
    q["marketCapCr"] = cap
    q.pop("capHold", None)      # a bonus day's hold (capmove): the row is the later word
    if isinstance(summary.get("profile"), dict):
        summary["profile"].update(marketCapCr=cap, marketCapSource=source, marketCapNote=words)
    for m in summary.get("keyMetrics") or []:
        if isinstance(m, dict) and m.get("key") == "market_cap":
            m["value"] = cap
    prof = summary.get("profile") if isinstance(summary.get("profile"), dict) else {}
    words = per_share_old(symbol, prof.get("accountsShares"))
    taken = bool(prof.pop("perShareNote", None))        # the build took a high off (snapshot.build), or it happens here; never said when there was none
    if not high_fits(symbol, q.get("high52"), q.get("price")):
        q["high52"], taken = None, True
    year = summary.get("range52") if isinstance(summary.get("range52"), dict) else None
    if year and not high_fits(symbol, year.get("high"), q.get("price")):
        year["high"], taken = None, True
    if words:
        if taken and not (year or q).get("high" if year else "high52"):
            prof["perShareNote"] = high_words(symbol, words)
        for m in summary.get("keyMetrics") or []:
            if isinstance(m, dict) and m.get("key") == "dividend_yield" and not no_dividend(m):
                m["value"] = None
    return True


def on_ratios(view: Dict[str, Any], symbol: Any, price: Any, today: Optional[date] = None, count: Optional[float] = None) -> None:
    """The ratio view of a company with a row: the words on its market value; while it is being checked every multiple is blank with that reason. The
    dividend yield is blank while the accounts (`count`) are per old share: its dividends were paid on those."""
    got = value(symbol, price, today)
    if got is None:
        return
    words_ = per_share_old(symbol, count)
    if words_ and not no_dividend((view.get("latest") or {}).get("dividend_yield")):
        view.setdefault("latest", {}).pop("dividend_yield", None)
        view.setdefault("blanks", {})["dividend_yield"] = YIELD_OUT.format(words_)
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


def on_parts(profile: Dict[str, Any], quote: Dict[str, Any], ratios: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> Optional[str]:
    """The same guard for a reader that takes its own pick of the stored sections past store.get_section (portfolio_overview): the market value, the
    multiples of a report not built on the settled count, the dividend yield. `ratios`: {"latest", "blanks"}. Returns per_share_old's answer. Changes
    what it is given; nothing for a company with no row."""
    if not covers(symbol):
        return None
    on_summary({"profile": profile, "quote": quote}, symbol, today)
    latest, blanks = {k: v for k, v in (ratios.get("latest") or {}).items()}, dict(ratios.get("blanks") or {})
    if profile.get("marketCapSource") == "checking":
        for k in MULTIPLES:
            latest[k], blanks[k] = None, CHECKING
    elif not built(profile, symbol):
        for k in MULTIPLES:
            if latest.get(k) is not None:
                latest[k], blanks[k] = None, REWORK
    act = per_share_old(symbol, profile.get("accountsShares"))
    if act and not no_dividend(latest.get("dividend_yield")):
        latest["dividend_yield"], blanks["dividend_yield"] = None, YIELD_OUT.format(act)
    ratios.update(latest=latest, blanks=blanks)
    return act


def on_facts(facts: Dict[str, Any], symbol: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """The search engines' text of a company with NO stored report (its kept record, or its score row): nothing says on which count those figures rest, so
    the multiples, the dividend yield and the 52-week range are left out and the market value is the row's."""
    if not covers(symbol):
        return facts
    cap = (value(symbol, facts.get("price"), today) or (None,))[0]
    metrics = {k: v for k, v in (facts.get("metrics") or {}).items() if k not in (*MULTIPLES, "dividend_yield", "market_cap")}
    if cap:
        metrics["market_cap"] = {"v": cap, "p": "Today"}
    return {**{k: v for k, v in facts.items() if k not in ("high52", "low52")}, "metrics": metrics}


def guard_body(section: str, body: bytes, etag: str, symbol: Any, summary: Optional[bytes] = None, today: Optional[date] = None) -> Tuple[bytes, str]:
    """A stored summary or ratios section as served (store.get_section): a report stored before the row, or before the row turned into "checking", follows
    it at once, not only at the next price change or rebuild. The stored row stays as it is; the etag changes only when the body did. Every multiple in a
    report not built on the settled count (built) is blank with REWORK until the rebuild. `summary`: the stored summary, for the price. Pure."""
    if not covers(symbol) or section not in ("summary", "ratios", "financials"):
        return body, etag
    old = json.loads(bytes(body))
    new = json.loads(bytes(body))
    if section == "financials":
        on_financials(new, symbol)
    elif section == "summary":
        on_summary(new, symbol, today)
        checking = (new.get("profile") or {}).get("marketCapSource") == "checking"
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
        elif source == "checking":
            on_ratios(new, symbol, price, today)
        words_ = per_share_old(symbol, (summ.get("profile") or {}).get("accountsShares"))
        if words_ and not no_dividend(latest.get("dividend_yield")):
            latest.pop("dividend_yield", None)
            new.setdefault("blanks", {})["dividend_yield"] = YIELD_OUT.format(words_)
    if new == old:
        return body, etag
    out = json.dumps(new, ensure_ascii=False, separators=(",", ":")).encode()
    return out, f"{etag}-{hashlib.sha1(out).hexdigest()[:8]}"      # nosec B324 - cache validator, not security
