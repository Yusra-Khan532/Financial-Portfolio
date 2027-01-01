"""The names an alert can be about: a share, an ETF, an index or a mutual fund, each by its kind and FinLit's own code, with its ISIN, name and last price."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from .. import livequote
from ..filingalerts import _parse, lists_of
from ..indices import DHAN_INDEX
from ..isin import SYMBOL_ISIN_SQL
from . import text

Key = Tuple[str, str]            # (kind, code)
INDEX = {c: v[2] for c, v in DHAN_INDEX.items()}
ISIN_SQL = SYMBOL_ISIN_SQL.replace("ORDER BY c.symbol", "WHERE c.symbol = ANY($1::text[]) ORDER BY c.symbol", 1)     # the one way FinLit finds a share's ISIN
LINK = {"stock": "/stocks/{}", "etf": "/etfs/{}", "fund": "/funds/{}", "index": "/markets"}            # an index has no page of its own


def link(kind: str, code: str) -> str:
    return LINK[kind].format(code)


def _of(keys: Iterable[Key], kind: str) -> List[str]:
    return sorted({c for k, c in keys if k == kind})


def _codes(keys: Iterable[Key]) -> List[int]:
    return [int(c) for c in _of(keys, "fund") if c.isdigit() and len(c) < 10]


async def find(conn: Any, keys: Iterable[Key], isins: bool = False) -> Dict[Key, Dict[str, Any]]:
    """{(kind, code): {"name", "isin"}} for the names that exist; a name that is not in the answer is not one FinLit knows. A share's ISIN is looked up
    only when asked for (it is kept with the alert; not every share has one in our lists)."""
    keys = list(keys)
    out: Dict[Key, Dict[str, Any]] = {}
    syms, etfs, funds = _of(keys, "stock"), _of(keys, "etf"), _codes(keys)
    if syms:
        for r in await conn.fetch("SELECT s.symbol, coalesce(c.name, (SELECT x.name FROM scores x WHERE x.symbol = s.symbol AND x.name IS NOT NULL LIMIT 1)) AS name "
                                  "FROM unnest($1::text[]) AS s(symbol) LEFT JOIN companies c ON c.symbol = s.symbol "
                                  "WHERE c.symbol IS NOT NULL OR EXISTS (SELECT 1 FROM scores x WHERE x.symbol = s.symbol)", syms):
            out[("stock", r["symbol"])] = {"name": text.company(r["name"], r["symbol"]), "isin": None}
        if isins:
            for r in await conn.fetch(ISIN_SQL, syms):
                if ("stock", r["symbol"]) in out:
                    out[("stock", r["symbol"])]["isin"] = r["isin"]
    if etfs:
        for r in await conn.fetch("SELECT symbol, display_name, isin FROM etf_funds WHERE symbol = ANY($1::text[])", etfs):
            out[("etf", r["symbol"])] = {"name": r["display_name"] or r["symbol"], "isin": r["isin"]}
    if funds:
        for r in await conn.fetch("SELECT code, name, isin FROM mf_schemes WHERE code = ANY($1::int[])", funds):
            out[("fund", str(r["code"]))] = {"name": r["name"], "isin": r["isin"]}
    for c in _of(keys, "index"):
        if c in INDEX:
            out[("index", c)] = {"name": INDEX[c], "isin": None}
    return out


async def last_prices(conn: Any, redis: Any, keys: Iterable[Key]) -> Dict[Key, float]:
    """The last price FinLit holds of each name, for the form: the shared live quote first, then the stored one. A fund's is its NAV."""
    keys = list(keys)
    out: Dict[Key, float] = {}
    syms, etfs, funds, idx = _of(keys, "stock"), _of(keys, "etf"), _codes(keys), [c for c in _of(keys, "index") if c in INDEX]
    if syms:
        for r in await conn.fetch("SELECT DISTINCT ON (symbol) symbol, price FROM scores WHERE symbol = ANY($1::text[]) AND price IS NOT NULL ORDER BY symbol, updated_at DESC", syms):
            out[("stock", r["symbol"])] = float(r["price"])
        for s, q in (await livequote.read(redis, syms)).items():
            if q.get("price"):
                out[("stock", s)] = float(q["price"])
    if etfs:
        for r in await conn.fetch("SELECT symbol, price FROM etf_funds WHERE symbol = ANY($1::text[]) AND price IS NOT NULL", etfs):
            out[("etf", r["symbol"])] = float(r["price"])
    if funds:
        for r in await conn.fetch("SELECT code, nav FROM mf_schemes WHERE code = ANY($1::int[]) AND nav IS NOT NULL", funds):
            out[("fund", str(r["code"]))] = float(r["nav"])
    if idx:
        for r in await conn.fetch("SELECT DISTINCT ON (code) code, c FROM index_levels WHERE code = ANY($1::text[]) AND c IS NOT NULL ORDER BY code, d DESC", idx):
            out[("index", r["code"])] = float(r["c"])
    return {k: v for k, v in out.items() if v > 0}


async def search(conn: Any, q: str, kinds: List[str], most: int = 12) -> List[Dict[str, Any]]:
    """"Pick one": names that start with the words typed come first. Plain LIKE with the special signs escaped."""
    q = " ".join(q.split())[:60]
    if len(q) < 2:
        return []
    like = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    any_, start = f"%{like}%", f"{like}%"
    out: List[Dict[str, Any]] = []
    if "stock" in kinds:
        rows = await conn.fetch("SELECT symbol, name FROM companies WHERE symbol ILIKE $2 OR name ILIKE $1 "
                                "ORDER BY (upper(symbol) = upper($3)) DESC, (name ILIKE $2) DESC, (symbol ILIKE $2) DESC, length(name), symbol LIMIT $4", any_, start, q, most)
        out += [{"kind": "stock", "code": r["symbol"], "name": text.company(r["name"], r["symbol"])} for r in rows]
    if "index" in kinds:
        out += [{"kind": "index", "code": c, "name": n} for c, n in INDEX.items() if q.lower() in n.lower()][:4]
    if "etf" in kinds:
        rows = await conn.fetch("SELECT symbol, display_name FROM etf_funds WHERE active AND (symbol ILIKE $2 OR display_name ILIKE $1) "
                                "ORDER BY (symbol ILIKE $2) DESC, length(display_name) LIMIT 6", any_, start)
        out += [{"kind": "etf", "code": r["symbol"], "name": r["display_name"] or r["symbol"]} for r in rows]
    if "fund" in kinds:
        words = [f"%{w}%" for w in like.split()][:6]
        rows = await conn.fetch("SELECT code, name FROM mf_schemes WHERE active AND NOT (isin IS NOT NULL AND isin IN (SELECT isin FROM etf_funds)) AND name ILIKE ALL($1::text[]) "
                                "ORDER BY (name ILIKE $2) DESC, (plan = 'direct' AND option_class = 'growth') DESC, length(name) LIMIT 8", words, start)
        out += [{"kind": "fund", "code": str(r["code"]), "name": r["name"]} for r in rows]
    return out


# ------------------------------------------------------------------------------------------------------------------ what the member holds and watches

class Mine:
    """One member's names: shares held, shares watched, ETFs and funds held."""
    __slots__ = ("held", "watched", "etfs", "funds")

    def __init__(self, held: List[str], watched: List[str], etfs: List[str], funds: List[str]):
        self.held, self.watched, self.etfs, self.funds = held, watched, etfs, funds

    @property
    def stocks(self) -> List[str]:
        """Held or watched, each once."""
        return list(dict.fromkeys(self.held + self.watched))

    @property
    def any_held(self) -> bool:
        return bool(self.held or self.etfs or self.funds)


async def mine(conn: Any, users: List[Any]) -> Dict[str, Mine]:
    """{member id: Mine}, read for all members at once."""
    out: Dict[str, Mine] = {str(u): Mine([], [], [], []) for u in users}
    if not users:
        return out
    for r in await conn.fetch("SELECT user_id, watchlist, portfolio FROM user_state WHERE user_id = ANY($1::uuid[])", users):
        m, by = out[str(r["user_id"])], {x["ref"]: x["symbols"] for x in lists_of(r["watchlist"], r["portfolio"])}
        m.held, m.watched = by.get("equity", []), by.get("watch", [])
    for r in await conn.fetch("SELECT DISTINCT user_id, symbol FROM etf_holdings WHERE user_id = ANY($1::uuid[]) ORDER BY symbol", users):
        out[str(r["user_id"])].etfs.append(r["symbol"])
    for r in await conn.fetch("SELECT DISTINCT user_id, code FROM mf_holdings WHERE user_id = ANY($1::uuid[]) ORDER BY code", users):
        out[str(r["user_id"])].funds.append(str(r["code"]))
    return out


def portfolio_rows(portfolio: Any) -> List[Dict[str, Any]]:
    return [h for h in (_parse(portfolio).get("holdings") or []) if isinstance(h, dict) and h.get("symbol")]
