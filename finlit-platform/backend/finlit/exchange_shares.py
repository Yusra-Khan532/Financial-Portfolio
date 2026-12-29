"""Task #955: ordinary NSE shares that FinLit's company list lacks, taken from the exchanges' instrument list FinLit already loads (dhan_instruments).

The company list had one source, the data provider's /stock-symbols. It holds Jain Irrigation once, under its DVR's symbol, so the ordinary share JISLJALEQS
had no page (28 Dec 2026), and it lacks a few others. After the provider ends (finedge_end.py) it would not learn a newly listed company at all.

Every run of the listing refresh (worker.refresh_universe), after the provider's own list:
  * adds NSE's ordinary shares that no company row has. Ordinary: a share series (dhan.EQUITY_SERIES), Dhan's type ES, and an ISIN of the exchange's kind 01 with
    a right check digit. So no fund, bond, warrant, rights entitlement or partly paid share.
  * never adds a company twice: not by symbol, by NSE code, by ISIN (NSE's or BSE's of any row), nor when NSE's list of symbol changes says the symbol is a new
    name of a company FinLit has (renames.py leads the old page on once the new row is there);
  * adds at most CAP in a run. More is a broken list, not a market: none is added and the log says so;
  * marks each added row (companies.provider_codes): the provider's list has no quote for it, so its price is the exchange's own (the rule of task #936). The mark
    goes by itself when the provider's list names the symbol;
  * meets the provider's (or the FinLit Data platform's) row for a share added here when it comes later: under the NSE symbol it is the same row; under the
    BSE code, or any other key, it is told by the BSE code or the ISIN and left out, so there is never a second page (`meet`);
  * counts what is still missing, NSE and BSE apart, and names it in the log;
  * names every company with two ordinary share classes on NSE that share_classes.ROWS does not have: its multiples and EPS would rest on one class (task #956).
No request is made. A failure is logged and never stops the listing refresh.

    python -m finlit.exchange_shares        a dry run: what would be added, and what is only counted; nothing is written"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import date
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .isin import valid
from .share_classes import is_dvr, learned

log = logging.getLogger("finlit.exchange_shares")

CAP = 20
# BSE's file also names NSE shares that are only permitted to trade there (series NS and NT, codes from 200001: Laxmi Cotspin is 202410). They are not listed on
# BSE, so that code is never a company's BSE code, nor is such a line a share FinLit lacks
PERMITTED = ("NS", "NT")
KIND = re.compile(r"IN[E9][0-9A-Z]{4}01[0-9]{3}")       # a company's ordinary share, with (E) or without (9) full voting rights; 20 is a rights entitlement
# The provider keeps one row for a company with two shares, under the other share's symbol: whose statements are asked for (never the prices)
PROVIDER_KEY = {"JISLJALEQS": "JISLDVREQS", "FELDVR": "FEL"}
# What the provider answers about the SHARE, not the company: for a share it keeps under another symbol these can be the other share's, so they are not asked for
SHARE_PARTS = ("quote", "daily_quotes", "daily_price_ratios", "annual_price_ratios")


def provider_key(symbol: str) -> str:
    """The symbol the data provider knows this share's company by (share_classes.learned: the one it last answered for)."""
    s = symbol.strip().upper()
    return (learned(s) or PROVIDER_KEY[s]) if s in PROVIDER_KEY else symbol


# Task #955: a share added here is not offered to search engines while FinLit holds no statements of its company: its page would be a price and a name. The row
# keeps its page (a visitor who asks for it gets it), without a sitemap entry and with noindex, until the first report with statements. `c`: companies
NO_STATEMENTS = ("(coalesce(c.provider_codes ? 'added', false) AND NOT EXISTS (SELECT 1 FROM seo_facts k WHERE k.symbol = c.symbol "
                 "AND (k.facts ->> 'fundamentalsAsOf' IS NOT NULL OR k.facts ? 'quarter')))")


def page_name(name: str) -> str:
    """A company's name as FinLit's list has it, from the exchanges' short one: "Laxmi Cotspin" -> "Laxmi Cotspin Ltd" (a listed company is a limited one). A DVR
    keeps the exchange's name as it is: "Future Enterprises DVR" (task #956). Pure."""
    if is_dvr(name.strip()):
        return name.strip()
    n = re.sub(r"\s+(limited|ltd\.?)$", "", name.strip(), flags=re.I)
    return f"{n} Ltd"


SHARES_SQL = """
SELECT i.exch, i.security_id, upper(i.symbol) AS symbol, i.isin, i.name, i.series,
       (SELECT min(b.security_id) FROM dhan_instruments b WHERE i.exch = 'NSE' AND b.exch = 'BSE' AND b.isin = i.isin AND b.inst_type = 'ES'
          AND coalesce(b.series, '') <> ALL($2::text[])) AS bse_code
FROM dhan_instruments i
WHERE i.inst_type = 'ES' AND i.isin <> '' AND (i.series = ANY($1::text[]) OR (i.exch = 'BSE' AND coalesce(i.series, '') <> ALL($2::text[])))
  AND NOT EXISTS (SELECT 1 FROM companies c WHERE c.symbol = upper(i.symbol) OR upper(c.nse_code) = upper(i.symbol) OR (i.exch = 'BSE' AND (c.symbol = i.security_id OR c.bse_code = i.security_id)))
ORDER BY i.exch DESC, i.symbol
"""
# Which of these ISINs a company row already has: NSE's of its symbol or code, BSE's of its code, or the fund files' for its symbol
HELD_SQL = """
SELECT i.isin, min(c.symbol) AS symbol FROM dhan_instruments i
JOIN companies c ON (i.exch = 'NSE' AND (i.symbol = c.symbol OR i.symbol = c.nse_code)) OR (i.exch = 'BSE' AND i.security_id = c.bse_code)
WHERE i.isin = ANY($1::text[]) GROUP BY i.isin
UNION ALL SELECT d.isin, min(d.symbol) FROM disclosure_isin d JOIN companies c ON c.symbol = d.symbol WHERE d.isin = ANY($1::text[]) GROUP BY d.isin
"""


# NSE's ordinary shares of one issuer (characters 4 to 7 of the ISIN) under more than one ISIN
CLASSES_SQL = """
SELECT array_agg(DISTINCT upper(symbol) || ' ' || isin) AS shares FROM dhan_instruments
WHERE exch = 'NSE' AND inst_type = 'ES' AND series = ANY($1::text[]) AND isin ~ '^IN[E9][0-9A-Z]{4}01[0-9]{3}$' GROUP BY substr(isin, 4, 4) HAVING count(DISTINCT isin) > 1
"""


async def two_classes(conn: Any) -> List[str]:
    """The symbols of companies with two share classes that have no row in share_classes. Reads only."""
    from .dhan import EQUITY_SERIES
    from .share_classes import covers
    out = []
    for r in await conn.fetch(CLASSES_SQL, list(EQUITY_SERIES)):
        one = {i: s for s, i in (x.rsplit(" ", 1) for x in r["shares"]) if valid(i)}
        if len(one) > 1 and not all(covers(s) for s in one.values()):
            out.append(" and ".join(sorted(one.values())))
    return sorted(out)


def sort_out(shares: Iterable[Mapping[str, Any]], held: Mapping[str, str], renamed: Mapping[str, str]) -> Dict[str, List[Dict[str, Any]]]:
    """{"add": NSE shares to add, "under": NSE shares FinLit has under another symbol, "bse": BSE-only shares it lacks}. `held`: {ISIN: our symbol}; `renamed`:
    {new symbol: an old one FinLit has}. Pure."""
    out: Dict[str, List[Dict[str, Any]]] = {"add": [], "under": [], "bse": []}
    nse = set()
    rows = [dict(r) for r in shares if KIND.fullmatch(r["isin"] or "") and valid(r["isin"])]
    for r in sorted(rows, key=lambda r: (r["exch"] != "NSE", r["symbol"])):
        at = held.get(r["isin"]) or (renamed.get(r["symbol"]) if r["exch"] == "NSE" else None)
        if r["exch"] == "NSE":
            if r["isin"] in nse:
                continue                                  # the same share in a second series
            nse.add(r["isin"])
            out["under" if at else "add"].append({**r, **({"at": at} if at else {})})
        elif not at and r["isin"] not in nse:
            out["bse"].append(r)
    return out


async def look(conn: Any) -> Dict[str, List[Dict[str, Any]]]:
    """What the list lacks today. Reads only."""
    from .dhan import EQUITY_SERIES
    shares = [dict(r) for r in await conn.fetch(SHARES_SQL, list(EQUITY_SERIES), list(PERMITTED))]
    held = {r["isin"]: r["symbol"] for r in await conn.fetch(HELD_SQL, sorted({r["isin"] for r in shares}))}
    raw = await conn.fetchval("SELECT value FROM world_meta WHERE key = 'nse_symbol_changes'")
    changes = json.loads(raw) if isinstance(raw, str) else raw or []
    news = {str(c.get("new") or "").upper(): str(c.get("old") or "").upper() for c in changes if isinstance(c, dict)}
    asked = sorted({news[r["symbol"]] for r in shares if r["symbol"] in news})
    ours = {r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies WHERE symbol = ANY($1::text[])", asked)}
    return sort_out(shares, held, {n: o for n, o in news.items() if o in ours})


MEET_SQL = """
SELECT x.symbol, min(a.symbol) AS ours FROM unnest($1::text[], $2::text[], $3::text[]) AS x(symbol, nse, bse)
JOIN companies a ON a.provider_codes ? 'added' AND a.symbol <> x.symbol
WHERE NOT EXISTS (SELECT 1 FROM companies c WHERE c.symbol = x.symbol)
  AND (a.symbol = x.nse OR a.bse_code IN (x.symbol, x.bse)
       OR EXISTS (SELECT 1 FROM dhan_instruments i JOIN dhan_instruments o ON o.isin = i.isin AND o.exch = 'NSE' AND o.symbol = a.symbol
                  WHERE i.isin <> '' AND ((i.exch = 'BSE' AND i.security_id IN (x.symbol, x.bse)) OR (i.exch = 'NSE' AND i.symbol IN (x.symbol, x.nse)))))
GROUP BY x.symbol
"""


async def meet(store: Any, rows: List[dict]) -> List[dict]:
    """The provider's rows without those that are, under another key, a share added here. A company already in the list keeps its row. Never raises."""
    try:
        keys = [r for r in rows if r.get("symbol")]
        async with store.pool.acquire() as conn:
            ours = {r["symbol"]: r["ours"] for r in await conn.fetch(MEET_SQL, *[[str(r.get(k) or "").upper() for r in keys] for k in ("symbol", "nse_code", "bse_code")])}
    except Exception:      # noqa: BLE001 - the list as it came
        log.exception("companies: the provider's rows could not be compared with the shares added here")
        return rows
    if ours:
        log.warning("companies: the provider has %s under another key; the row FinLit has stays the only one", ", ".join(f"{o} (as {s})" for s, o in sorted(ours.items())))
    return [r for r in rows if str(r.get("symbol") or "").upper() not in ours] if ours else rows


async def add_missing(store: Any, today: Optional[date] = None) -> Dict[str, Any]:
    """Add what is missing, and say in the log what still is. Never raises."""
    out: Dict[str, Any] = {"added": [], "under": [], "bse": 0, "refused": 0}
    try:
        async with store.pool.acquire() as conn:
            found = await look(conn)
            new = found["add"]
            if len(new) > CAP:
                out["refused"] = len(new)
                log.error("companies: %d NSE shares are not in the company list, more than %d in one run: none added, the lists need a look (%s, ...)",
                          len(new), CAP, ", ".join(r["symbol"] for r in new[:10]))
            elif new:
                day = (today or date.today()).isoformat()
                async with conn.transaction():
                    for r in new:
                        key = PROVIDER_KEY.get(r["symbol"])
                        await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code, provider_codes) VALUES ($1, $2, $1, $3, $4::jsonb) ON CONFLICT (symbol) DO NOTHING",
                                           r["symbol"], page_name(r["name"] or r["symbol"]), r["bse_code"],
                                           json.dumps({"added": day, **({"symbol": key} if key else {})}))
                out["added"] = [r["symbol"] for r in new]
                log.info("companies: %d NSE shares added that the provider's list does not have: %s", len(new), ", ".join(out["added"]))
        out["under"] = [f"{r['symbol']} (here {r['at']})" for r in found["under"]]
        out["bse"] = len(found["bse"])
        log.info("companies, still missing: NSE %d; under another symbol %d%s", out["refused"], len(out["under"]), ": " + ", ".join(out["under"][:20]) if out["under"] else "")
        log.info("companies, still missing: BSE only %d%s", out["bse"], ": " + ", ".join(f"{r['security_id']} {r['symbol']}" for r in found["bse"][:40]) if found["bse"] else "")
        async with store.pool.acquire() as conn:
            out["classes"] = await two_classes(conn)
        if out["classes"]:
            log.warning("companies with two share classes and no row in share_classes.py (multiples and EPS on one class): %s", "; ".join(out["classes"]))
        if out["added"]:
            from .dhan import bump_version
            from .store import SEARCH_KEY
            await store.redis.delete(SEARCH_KEY)
            await bump_version(store)
    except Exception:      # noqa: BLE001 - the listing refresh goes on
        log.exception("companies: the shares missing from the company list could not be added")
    return out


async def main() -> None:
    from .config import Settings
    from .store import Store
    store = await Store.connect(Settings())
    try:
        async with store.pool.acquire() as conn, conn.transaction(readonly=True):
            found = await look(conn)
        for k, words in (("add", "would be added"), ("under", "in the list under another symbol"), ("bse", "BSE only, not in the list")):
            print(f"{len(found[k])} {words}")
            for r in found[k]:
                print("  ", r["symbol"], r["series"], r["isin"], r["name"], *([f"-> {r['at']}"] if r.get("at") else []))
        if len(found["add"]) > CAP:
            print(f"more than {CAP}: a run would add none")
    finally:
        await store.close()


if __name__ == "__main__":
    asyncio.run(main())
