"""Task #956: companies with two listed share classes (an ordinary share and a DVR). Profit, sales, equity and cash flow belong to ALL shares of both
classes, but the data provider divides them by the shares of the one class it is asked for. On 28 Dec 2026 JISLDVREQS, 3% of Jain Irrigation's shares, stood at
P/B 0.01 and an FY23 EPS of Rs 429 beside a price of Rs 16; GATECHDVR at P/E 0.91.

The rule, for these companies only:
  * the market value stays this class's own (its price x its own shares);
  * P/E, P/B, P/S and P/FCF are per share: this share's price x all shares of both classes, over the company's figure. The provider's own are not used;
  * earnings per share and the share count beside them are on all shares of both classes at the period's end, by NSE's own counts. A period for which no count is
    held, or from before a bonus or split, is blank with the reason, and so is growth of EPS and book value per share over five years;
  * enterprise value needs the market value of both classes, so the other share's price, which a report does not have: EV figures are left out with the reason;
  * P/B is left out while the count today differs from the one on the balance sheet's day: the money of the new shares is not in that equity yet (GACM placed
    49.5 crore shares in August 2026; its newest balance sheet is of March);
  * both shares rest on ONE set of company figures. The provider holds two (on 28 Dec 2026 GATECHDVR's quarters ended in March 2026, GATECH's in September), so
    the company's parts are asked for under one symbol (`COMPANY_KEY`) and FinLit's readings of its filings are taken under either;
  * dividend yield needs no share count: it stays, on this share's own price.
  * the share with other voting rights carries the exchange's own name of it, "GACM Technologies DVR", in the company list, so its page's title and heading, the
    search and the lists are not the ordinary share's (`exchange_names`); the company's legal name stays beside it (profile `legalName`).
The counts are "Issue Size" in NSE's daily market value file (mcapDDMMYYYY.csv in PRDDMMYY.zip). A row turns itself off, and the multiples go blank ("being
checked"), after its `until` day or when this share's own market value no longer fits its count (a bonus, split or new shares): somebody reads the file again.
A report stored before this is put right when it is read (`guard_body`): EPS at once, multiples blank until its next build."""
from __future__ import annotations

import hashlib
import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Mapping, Optional, Tuple

IST = timezone(timedelta(hours=5, minutes=30))
FIT = 0.03                  # a market value within 3% of price x count rests on that count
MULTIPLES = ("pe", "pb", "ps", "pfcf")
EV = ("ev_ebitda",)
PER_SHARE = ("eps_cagr_5y", "book_value_cagr_5y")
NSE_FILE = "https://nsearchives.nseindia.com/archives/equities/bhavcopy/pr/PR281226.zip"


@dataclass(frozen=True)
class Classes:
    name: str
    shares: Mapping[str, int]                       # {symbol: its shares}, both classes
    day: date                                       # the day of NSE's file
    until: date                                     # the last day this row is used
    ends: Mapping[str, int] = field(default_factory=dict)      # {period end: all shares of both classes then}, only on today's footing (no bonus or split since)

    @property
    def total(self) -> int:
        return sum(self.shares.values())


_JAIN_25 = 714609991 + 19294304
_GACM_25 = 1102742236 + 189665894
ROWS: Tuple[Classes, ...] = (
    # Rs 2 a share, both classes. The ordinary count grew by conversions of warrants, no bonus or split in these years
    Classes("Jain Irrigation Systems", {"JISLJALEQS": 714609991, "JISLDVREQS": 19294304}, date(2026, 12, 28), date(2027, 3, 31), {
        "2024-03-31": 667467561 + 19294304, "2024-06-30": 667467561 + 19294304, "2024-09-30": 667467561 + 19294304, "2024-12-31": 670056961 + 19294304,
        "2025-03-31": 671823561 + 19294304, "2025-06-30": 671823561 + 19294304, **dict.fromkeys(("2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"), _JAIN_25)}),
    # Re 1 a share, both classes. Both counts doubled between June and September 2024 and rose by more than half again by June 2025, so earlier periods are left blank
    Classes("GACM Technologies", {"GATECH": 1597742236, "GATECHDVR": 189665894}, date(2026, 12, 28), date(2027, 3, 31), {
        **dict.fromkeys(("2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"), _GACM_25), "2026-09-30": 1597742236 + 189665894}),
    # Rs 2 a share, both classes. In insolvency, newest accounts of FY22: no count of those days is held, so its EPS is blank
    Classes("Future Enterprises", {"FEL": 454930401, "FELDVR": 39374679}, date(2026, 12, 28), date(2027, 3, 31)),
)
_OF: Dict[str, Classes] = {s: r for r in ROWS for s in r.shares}

# Whose set of the company's figures both shares use, where the provider's sets differ: the newer one
COMPANY_KEY = {"GATECHDVR": "GATECH"}
# What the provider answers about the company, not the share. Everything else (price, candles, dividends, bonuses, notices) stays the share's own
COMPANY_PARTS = ("pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "segments", "ratios_pr", "ratios_le", "ratios_li", "ratios_ef", "growth", "basic", "shareholding")
# Task #955: a share the provider does not have at all (it keeps the company under the other class), so nobody else gives its count: {symbol: the price when read}
COUNTED = {"JISLJALEQS": 23.94, "FELDVR": 1.75}
PRICE_LOW, PRICE_HIGH = 0.6, 1.7      # a price this far from it is a bonus or split since: the count is read again

EPS_WHY = ("Earnings per share here are the company's profit over all shares of both share classes at the period's end (NSE's counts). Periods without such a count, "
           "or from before a bonus or split, are blank.")
EV_WHY = "Not shown: enterprise value needs the market value of both share classes of this company, and this page holds this share's price only."
GROWTH_WHY = "Not shown: the data provider worked it out on the shares of one share class only."
CHECKING = "Not available, being checked: the share counts of this company's two share classes have to be read again."
PB_WHY = ("Not shown: the company has issued new shares since its newest balance sheet, so that equity does not hold their money yet and the price over it would "
          "not compare like with like.")
REWORK = "Being worked out again on all shares of both share classes."


def _lakh(n: int) -> str:
    from .settled_shares import _lakh as words
    return words(n)


def covers(symbol: Any) -> bool:
    return str(symbol or "").upper() in _OF


# Task #955: the key a provider really answered with statements for, when it was not the expected one: {company: symbol}, learned in this process (`learn`).
# The FinLit Data platform answers after 22 Jan 2027, and whether it files a company under the same class as today's provider is not known.
_ANSWERS: Dict[str, str] = {}
TRYING: ContextVar[Optional[str]] = ContextVar("share_class_key", default=None)      # the key one load is trying out ("": the expected one); no other load sees it


def learned(symbol: Any) -> Optional[str]:
    r, trying = _OF.get(str(symbol or "").strip().upper()), TRYING.get()
    return None if r is None else _ANSWERS.get(r.name) if trying is None else trying or None


def learn(symbol: Any, key: Optional[str]) -> None:
    """Both shares of the company ask under `key` from now on (None: as expected again), so they never rest on two sets."""
    r = _OF.get(str(symbol or "").strip().upper())
    if r and key:
        _ANSWERS[r.name] = key
    elif r:
        _ANSWERS.pop(r.name, None)


def company_key(symbol: str) -> str:
    """The symbol the company's own figures are asked for by."""
    return learned(symbol) or COMPANY_KEY.get(str(symbol).strip().upper(), symbol)


def same_company(symbol: str) -> Tuple[str, ...]:
    """The symbols FinLit's readings of this company's filings can stand under, in one order for both shares. Pure."""
    r = _OF.get(str(symbol or "").upper())
    return tuple(sorted(r.shares, key=lambda s: -r.shares[s])) if r else (symbol,)


def equity_fits(symbol: Any, balance_day: Any) -> bool:
    """Were the shares on the balance sheet's day the shares of today (within 3%)? True for every company without a row here. Pure."""
    r = _OF.get(str(symbol or "").upper())
    n = r.ends.get(str(balance_day or "")[:10]) if r else None
    return r is None or bool(n and abs(n / r.total - 1) <= FIT)


def is_dvr(name: Any) -> bool:
    """Is this the exchange's name of a share with differential voting rights? Pure."""
    return str(name or "").upper().endswith(" DVR")


async def exchange_names(conn: Any, symbols: Any) -> Dict[str, str]:
    """{symbol: the exchange's own name} of the DVR shares among these symbols, from the instrument list FinLit keeps."""
    rows = await conn.fetch("SELECT DISTINCT ON (upper(symbol)) upper(symbol) AS symbol, name FROM dhan_instruments WHERE exch = 'NSE' AND inst_type = 'ES' "
                            "AND name ILIKE '% DVR' AND upper(symbol) = ANY($1::text[]) ORDER BY upper(symbol), name", list(symbols))
    return {r["symbol"]: r["name"].strip() for r in rows}


def words(symbol: Any) -> str:
    """What the page says beside the multiples. Pure."""
    r = _OF[str(symbol).upper()]
    each = " and ".join(f"{_lakh(n)} {s}" for s, n in r.shares.items())
    return (f"Per share of the whole company: this share's price x all {_lakh(r.total)} shares of both share classes ({each}; NSE, {r.day.day} {r.day.strftime('%b %Y')}).")


def own_count(symbol: Any, held: Dict[str, Any]) -> Dict[str, Any]:
    """For the check of share counts (sharecheck): the count this class's market value is held against is its own row's. Pure."""
    r = _OF.get(str(symbol or "").upper())
    return {**held, "cr": r.shares[str(symbol).upper()] / 1e7} if r else held


def counted(symbol: Any) -> bool:
    return str(symbol or "").upper() in COUNTED


def own_value(symbol: Any, price: Any, today: Optional[date] = None) -> Optional[float]:
    """The market value (Rs crore) of a share in COUNTED: its price x its own shares by NSE. None when the row has run out, or the price speaks of new shares. Pure."""
    s = str(symbol or "").upper()
    if s not in COUNTED or not isinstance(price, (int, float)) or isinstance(price, bool) or (today or datetime.now(IST).date()) > _OF[s].until \
            or not PRICE_LOW <= price / COUNTED[s] <= PRICE_HIGH:
        return None
    return round(price * _OF[s].shares[s] / 1e7, 2)


def whole_value(symbol: Any, price: Any, own_value: Any, today: Optional[date] = None) -> Optional[float]:
    """This share's price x all shares of both classes, in Rs crore: what the multiples are worked out from. None for every other company, without a price,
    after the row's last day, and when this share's own market value does not fit its count any more. Pure."""
    r = _OF.get(str(symbol or "").upper())
    if r is None or not isinstance(price, (int, float)) or isinstance(price, bool) or price <= 0 or (today or datetime.now(IST).date()) > r.until:
        return None
    if not own_value or abs(own_value * 1e7 / price / r.shares[str(symbol).upper()] - 1) > FIT:
        return None
    return round(price * r.total / 1e7, 4)


def on_table(table: Optional[Dict[str, Any]], symbol: Any) -> None:
    """A profit and loss table's EPS and share count, on all shares of both classes. Changes what it is given; safe to run again. Pure otherwise."""
    r = _OF.get(str(symbol or "").upper())
    rows = (table or {}).get("rows") if isinstance(table, dict) else None
    if r is None or not isinstance(rows, dict):
        return
    ends, profit = [str(e or "")[:10] for e in table.get("periodEnds") or []], rows.get("net_profit") or []      # type: ignore[union-attr]
    counts = [r.ends.get(e) for e in ends]
    for key in ("eps", "diluted_shares_cr"):
        if key in rows:
            rows[key] = [None if n is None else round(n / 1e7, 2) if key != "eps" else round(p * 1e7 / n, 2) if p is not None else None
                         for n, p in zip(counts, [*profit, *[None] * len(counts)])]


def on_financials(fin: Dict[str, Any], symbol: Any) -> None:
    """A financials section: the EPS of both tables, and the words on what it is per share of (`epsBasis`, `perShareNote`)."""
    if not covers(symbol):
        return
    for part in ("yearly", "quarterly"):
        on_table((fin.get(part) or {}).get("pl"), symbol)
    fin["perShareNote"] = EPS_WHY
    if isinstance(fin.get("epsBasis"), dict):
        fin["epsBasis"] = {**fin["epsBasis"], "provider": EPS_WHY, "providerKind": "all_classes", "shareCountsCr": {
            p: v for p, v in zip(((fin.get("yearly") or {}).get("pl") or {}).get("periods") or [], (((fin.get("yearly") or {}).get("pl") or {}).get("rows") or {}).get("diluted_shares_cr") or []) if v}}


def on_ratios(view: Dict[str, Any], symbol: Any, whole: Optional[float], balance_day: Any = None) -> None:
    """The ratio view of a report built with `whole_value` (None: the counts have to be read again): the words beside each multiple, EV and the per-share
    growth left out with the reason, and the provider's yearly multiples, which rest on one class, gone."""
    if not covers(symbol):
        return
    latest, blanks = view.setdefault("latest", {}), view.setdefault("blanks", {})
    for k in EV:
        latest.pop(k, None)
        blanks[k] = EV_WHY
    for k in PER_SHARE:
        if latest.pop(k, None) is not None:
            blanks[k] = GROWTH_WHY
    if whole is None:
        for k in MULTIPLES:
            latest.pop(k, None)
            blanks[k] = CHECKING
    if whole is not None and not equity_fits(symbol, balance_day):
        latest.pop("pb", None)
        blanks["pb"] = PB_WHY
    for k in MULTIPLES:
        if isinstance(latest.get(k), dict):
            latest[k].update(rule="classes", note=words(symbol))
    view["valuationHistory"] = {"periods": [], "rows": {}}
    view["shareClasses"] = True


def guard_body(section: str, body: bytes, etag: str, symbol: Any) -> Tuple[bytes, str]:
    """A stored section as served: a report built before this module (it lacks `shareClasses`) follows it at once. The stored row stays as it is. Pure."""
    if not covers(symbol) or section not in ("summary", "ratios", "financials"):
        return body, etag
    doc = json.loads(bytes(body))
    before = json.dumps(doc, sort_keys=True)
    restate(section, doc, symbol)
    if json.dumps(doc, sort_keys=True) == before:
        return body, etag
    out = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
    return out, f"{etag}-{hashlib.sha1(out).hexdigest()[:8]}"      # nosec B324 - cache validator, not security


def restate(section: str, doc: Dict[str, Any], symbol: Any) -> None:
    """One stored section put right in place; nothing for a report built with the rule, nor for any other company."""
    if not covers(symbol) or not isinstance(doc, dict):
        return
    if section == "financials":
        on_financials(doc, symbol)
    elif section == "ratios" and not doc.get("shareClasses"):
        on_ratios(doc, symbol, None)
        for k in MULTIPLES:
            doc["blanks"][k] = REWORK
        doc.pop("shareClasses")                # still the old report: the next build marks it
    elif section == "summary" and not (doc.get("profile") or {}).get("shareClasses"):
        for m in doc.get("keyMetrics") or []:
            if isinstance(m, dict) and m.get("key") in (*MULTIPLES, *EV):
                m["value"] = None


def on_parts(profile: Dict[str, Any], ratios: Dict[str, Any], fin: Dict[str, Any], symbol: Any) -> None:
    """The same for a reader that takes its own pick of the stored sections (portfolio_overview: `ratios` {"latest": {key: value}, "blanks"}, `fin` with the tables'
    `rows`): a report not built with the rule has no multiples and no EPS until its next build. Changes what it is given."""
    if not covers(symbol) or profile.get("shareClasses"):
        return
    ratios.update(latest={k: None if k in MULTIPLES else v for k, v in (ratios.get("latest") or {}).items()},
                  blanks={**(ratios.get("blanks") or {}), **dict.fromkeys(MULTIPLES, REWORK)})
    for part in ("yearly", "quarterly"):
        rows = (fin.get(part) or {}).get("rows")
        if isinstance(rows, dict) and rows.get("eps"):
            fin[part] = {**fin[part], "rows": {**rows, "eps": [None] * len(rows["eps"])}}


def on_facts(facts: Dict[str, Any], symbol: Any) -> Dict[str, Any]:
    """The search engines' text of a company with NO stored report (its kept record or score row): the multiples may rest on one class, so they are left out. Pure."""
    if not covers(symbol) or not facts:
        return facts
    return {**facts, "metrics": {k: v for k, v in (facts.get("metrics") or {}).items() if k not in (*MULTIPLES, *EV)}}


def restate_sections(sections: Dict[str, Any], symbol: Any) -> Dict[str, Any]:
    """The stored sections for a reader that takes them past store.get_section (screener/compute). The same object for every other company."""
    if not covers(symbol):
        return sections
    out = {k: json.loads(json.dumps(v, default=str)) if k in ("summary", "ratios", "financials") and v else v for k, v in sections.items()}
    for k in ("summary", "ratios", "financials"):
        restate(k, out.get(k) or {}, symbol)
    return out
