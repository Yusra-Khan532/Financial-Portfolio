"""Task #655: the `refresh-mf-flags` worker command. Once a night, after the fund screener (registry job "mf-flags", docs/JOBS.md), it reads only tables
FinLit already holds, works out every fund's red flags in memory (engine.py) and writes them in ONE transaction:

  * mf_red_flags      one row per scheme family: the triggered flags and the rules the fund is too young for;
  * mf_flag_history   a value FinLit did not keep before (direct TER, benchmark, managers, category, large / mid / small mix), one row each time it is
                      first seen or changes (insert-only: nothing recorded is ever changed or removed);
  * mf_meta           "mfflags:run" (counts per category of the latest run) and "mfflags:backtest" (the 5-year check of the NAV rules).

Cadence (the rulebook's): the NAV and TER flags move every night with the NAVs and TERs; the portfolio, AUM and folio flags move only when a new
month's portfolio or AUM arrives (the run re-reads the same month until then). A failed run leaves the last night's rows as they were; running it twice
gives the same rows. Nothing is fetched from the network, and the Mutual Fund Score is not read or changed."""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .. import mf
from ..mfscreen import calc as SC
from . import calc as C, caplist, catalog, config, engine, exitload

log = logging.getLogger("finlit.mfflags")

PORTS_KEPT = 3
HISTORY_KINDS = ("ter_direct", "benchmark", "managers", "category", engine.MIX_KIND)


# ====================================================================================== pure parts

def pick_codes(schemes: Sequence[dict]) -> Dict[str, dict]:
    """{family: the scheme whose figures stand for the fund}: the active direct-plan growth option, else the active regular-plan growth option."""
    best: Dict[str, Tuple[int, dict]] = {}
    for s in schemes:
        if not (s["active"] and s["option_class"] == "Growth" and s["family"]):
            continue
        rank = 0 if s["plan"] == "Direct" else 1
        cur = best.get(s["family"])
        if cur is None or (rank, s["code"]) < (cur[0], cur[1]["code"]):
            best[s["family"]] = (rank, s)
    return {k: v for k, (_, v) in best.items()}


def scheme_kind(t: Optional[str]) -> str:
    """AMFI's "Open Ended" / "Close Ended" / "Closed Ended" / "Interval Fund" as the engine's Open / Closed / Interval (C6 reads open-ended schemes only)."""
    t = (t or "Open Ended").strip().lower()
    return "Open" if t.startswith("open") else "Interval" if t.startswith("interval") else "Closed"


def anchor_month(funds: Sequence[engine.Fund], run: date) -> Optional[int]:
    """The latest complete month-end the stored NAVs cover: at most last month, and a month only when at least half the funds that had a NAV the month
    before also have one there (the month-end NAVs of the 1st of a month load that night)."""
    top = SC.month_key(run) - 1
    for a in range(top, top - 3, -1):
        before = sum(1 for f in funds if (a - 1) in f.by_month)
        now = sum(1 for f in funds if a in f.by_month)
        if before and now * 2 >= before:
            return a
    have = [max(f.by_month) for f in funds if f.by_month]
    return min(max(have), top) if have else None


def build_universe(data: dict, T: config.Thresholds, run: date) -> engine.Universe:
    """The engine's input from what _load read. Plain data in, plain data out, so tests can build it without a database."""
    schemes = data["schemes"]
    chosen = pick_codes(schemes)
    fam_codes: Dict[str, List[dict]] = defaultdict(list)
    isin_fkey: Dict[str, str] = {}
    for s in schemes:
        if s["family"]:
            fam_codes[s["family"]].append(s)
            for k in ("isin", "isin_reinvest"):
                if s.get(k):
                    isin_fkey.setdefault(s[k], s["family"])
    funds: Dict[str, engine.Fund] = {}
    for fk, s in chosen.items():
        tab, ckey, _ = mf.classify(s["category"])
        series = data["monthly"].get(s["code"])
        by = SC.by_month(*series) if series else {}
        ter = data["ters"].get(s["code"])
        if ter is None:
            ter = next((data["ters"][c["code"]] for c in fam_codes[fk] if c["code"] in data["ters"]), None)
        reg, dirr, tday = ter if ter else (None, None, None)
        if dirr is None and reg is not None and not any(c["plan"] == "Direct" for c in fam_codes[fk]):
            dirr = reg                                   # a scheme with one plan (most ETFs): its one TER is the figure the rules read
        ex_pct, ex_days = exitload.figures(data["exits"].get(fk))
        aum_m = {SC.month_key(m): v for m, v in data["aum_m"].get(fk, {}).items()}
        now_lakh = max((c["aum_lakh"] for c in fam_codes[fk] if c.get("aum_lakh")), default=None)
        now_day = max((c["aum_asof"] for c in fam_codes[fk] if c.get("aum_lakh") and c.get("aum_asof")), default=None)
        ports = [{"mk": SC.month_key(p["as_of"]), "as_of": p["as_of"].isoformat(), "holdings": p["holdings"] or []} for p in data["ports"].get(fk, [])][:PORTS_KEPT]
        bench = data["bench"].get(fk) or next((p["benchmark"] for p in data["ports"].get(fk, []) if p.get("benchmark")), None)
        isins = tuple(sorted({c[k] for c in fam_codes[fk] for k in ("isin", "isin_reinvest") if c.get(k)}))
        traded_isin = next((i for i in isins if data["etf"].get(i) is not None), None)
        traded = data["etf"][traded_isin] if traded_isin else None
        dates = data.get("dates") or {}                  # the as-of date of each figure read, so every flag carries its data date
        funds[fk] = engine.Fund(
            fkey=fk, code=s["code"], name=s["name"], amc=s["amc"] or "", ckey=ckey, tab=tab, scheme_type=scheme_kind(s.get("scheme_type")),
            launch=data["launch"].get(s["code"]), by_month=by, nav=s["nav"], prev_nav=s["prev_nav"], nav_date=s["nav_date"],
            ter_direct=dirr, ter_regular=reg, ter_date=tday, exit_pct=ex_pct, exit_days=ex_days, aum_m=aum_m,
            aum_now=now_lakh / 100.0 if now_lakh else None, aum_now_mk=SC.month_key(now_day) if now_day else None,
            ports=ports, benchmark=bench, managers=list(data["managers"].get(fk) or []), etf_traded=traded, isins=isins,
            etf_traded_date=(dates.get("etf") or {}).get(traded_isin), managers_date=(dates.get("managers") or {}).get(fk),
            exit_date=(dates.get("exitload") or {}).get(fk))
    a = anchor_month(list(funds.values()), run)
    return engine.Universe(funds=funds, T=T, run=run, anchor=a if a is not None else SC.month_key(run) - 1, cap_lists=data["cap_lists"],
                           loss=data["loss"], prism=data["prism"], isin_fkey=isin_fkey, history=data["history"])


def current_values(U: engine.Universe, categories: Dict[str, str]) -> Dict[str, Dict[str, Tuple[date, Any]]]:
    """{fkey: {kind: (day, value)}} of the values this run sees, for the history (mix: one per portfolio month, dated the portfolio's month-end)."""
    out: Dict[str, Dict[str, Tuple[date, Any]]] = {}
    for f in U.funds.values():
        v: Dict[str, Tuple[date, Any]] = {}
        if f.ter_direct is not None:
            v["ter_direct"] = (f.ter_date or U.run, round(float(f.ter_direct), 4))
        if f.benchmark:
            v["benchmark"] = (U.run, f.benchmark)
        if f.managers:
            v["managers"] = (U.run, list(f.managers))
        if categories.get(f.fkey):
            v["category"] = (U.run, categories[f.fkey])
        out[f.fkey] = v
    return out


def _same(kind: str, a: Any, b: Any) -> bool:
    if kind == "ter_direct":
        return a is not None and b is not None and abs(float(a) - float(b)) < 1e-6
    if kind == "benchmark":
        return engine.norm_bench(str(a)) == engine.norm_bench(str(b))
    if kind == "managers":
        return [engine.norm_name(x) for x in (a or [])] == [engine.norm_name(x) for x in (b or [])]
    return a == b


def new_history(U: engine.Universe, categories: Dict[str, str]) -> List[Tuple[str, str, date, str]]:
    """The mf_flag_history rows to add: a value first seen, or different from the last one recorded; and each equity portfolio month's size mix not yet
    recorded. The rows are also added to U.history, so tonight's rules read them."""
    rows: List[Tuple[str, str, date, str]] = []
    cur = current_values(U, categories)
    for fk, kinds in cur.items():
        H = U.history.setdefault(fk, {})
        for kind, (day, val) in kinds.items():
            have = H.setdefault(kind, [])
            if have and (_same(kind, have[-1][1], val) or day <= have[-1][0]):
                continue
            have.append((day, val))
            rows.append((fk, kind, day, json.dumps(val)))
    for f in U.funds.values():
        if f.tab != "equity" or f.passive:
            continue
        H = U.history.setdefault(f.fkey, {}).setdefault(engine.MIX_KIND, [])
        seen = {d for d, _ in H}
        for p in reversed(f.ports):                       # oldest first
            day = date.fromisoformat(p["as_of"])
            if day in seen or not p["holdings"]:
                continue
            m = next(iter(engine.size_mixes(U, p["holdings"], p["mk"])), None)
            if not m or m["known"] / m["equity"] * 100 < (U.T.get("E1", "param", "min_known", f.classes()) or 90):
                continue
            share = {k: round(m[k] / m["equity"] * 100, 2) for k in ("large", "mid", "small")}
            H.append((day, share))
            H.sort(key=lambda x: x[0])
            rows.append((f.fkey, engine.MIX_KIND, day, json.dumps(share)))
    return rows


def summary(U: engine.Universe, res: Dict[str, dict]) -> dict:
    """Counts of the latest run, per category and per rule: funds, funds whose worst flag is Amber, funds with a Red, with a Critical."""
    cats: Dict[str, Dict[str, int]] = {}
    rules: Dict[str, Dict[str, int]] = {}
    for fk, r in res.items():
        f = U.funds[fk]
        c = cats.setdefault(f.ckey, {"funds": 0, "amber": 0, "red": 0, "watch": 0, "critical": 0})
        c["funds"] += 1
        if r["flags"]:
            c[r["flags"][0]["level"]] += 1                # flags come worst first
        c["critical"] += any(x["critical"] for x in r["flags"])
        for x in r["flags"]:
            rules.setdefault(x["id"], {"amber": 0, "red": 0, "watch": 0})[x["level"]] += 1
    tot = {k: sum(c[k] for c in cats.values()) for k in ("funds", "amber", "red", "watch", "critical")}

    def pct(n: int, d: int) -> Optional[float]:
        return round(n / d * 100, 1) if d else None
    return {"anchor": C.month_last(U.anchor).isoformat(), "funds": tot["funds"],
            "overall": {**tot, "amberPct": pct(tot["amber"], tot["funds"]), "redPct": pct(tot["red"], tot["funds"])},
            "categories": {k: {**c, "amberPct": pct(c["amber"], c["funds"]), "redPct": pct(c["red"], c["funds"])} for k, c in sorted(cats.items())},
            "rules": rules}


def by_category(summ: dict, bt: dict) -> Dict[str, dict]:
    """Per category, for the run record (/api/mf/status): funds and the Amber / Red shares of the latest run (all rules), and the same shares over the
    5-year back-test (NAV rules). Counts only: no threshold is in it."""
    out: Dict[str, dict] = {}
    for k in sorted(set(summ["categories"]) | set(bt["categories"])):
        a, b = summ["categories"].get(k) or {}, bt["categories"].get(k) or {}
        out[k] = {"funds": a.get("funds"), "amberPct": a.get("amberPct"), "redPct": a.get("redPct"), "criticalFunds": a.get("critical"),
                  "backtestAmberPct": b.get("amberPct"), "backtestRedPct": b.get("redPct")}
    return out


def counts(flags: Sequence[dict]) -> Tuple[int, int, int, int]:
    return (sum(1 for x in flags if x["level"] == "red"), sum(1 for x in flags if x["level"] == "amber"),
            sum(1 for x in flags if x["level"] == "watch"), sum(1 for x in flags if x["critical"]))


# ====================================================================================== database parts

SCHEME_SQL = """SELECT code, name, amc, category, plan, option_class, family, isin, isin_reinvest, nav, nav_date, prev_nav, active, aum_lakh, aum_asof, scheme_type
                FROM mf_schemes"""


def _j(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else v


async def _load(conn) -> dict:
    schemes = [dict(r) for r in await conn.fetch(SCHEME_SQL)]
    chosen = pick_codes(schemes)
    want = [s["code"] for s in chosen.values()]
    monthly: Dict[int, Tuple[Sequence[date], Sequence[float]]] = {}
    async with conn.transaction():
        async for r in conn.cursor("SELECT code, days, navs FROM mf_monthly WHERE code = ANY($1::int[])", want, prefetch=200):
            monthly[r["code"]] = (r["days"], r["navs"])
    launch = {r["code"]: r["launch_date"] for r in await conn.fetch(
        "SELECT s.code, COALESCE(f.launch_date, (ld.value->>'date')::date) AS launch_date FROM mf_schemes s LEFT JOIN mf_facts f ON f.code = s.code "
        "LEFT JOIN disclosure_facts ld ON ld.fkey = s.family AND ld.kind = 'launch_details' WHERE s.code = ANY($1::int[])", want)}
    ters: Dict[int, Tuple[Optional[float], Optional[float], Optional[date]]] = {
        r["code"]: (r["ter_regular"], r["ter_direct"], r["ter_date"]) for r in await conn.fetch(
            "SELECT f.code, t.ter_regular, t.ter_direct, t.ter_date FROM mf_facts f JOIN mf_ter t ON t.name_key = f.name_key")}
    for r in await conn.fetch("SELECT s.code, (h.value->>'regular')::float8 AS reg, (h.value->>'direct')::float8 AS dir, h.as_of FROM mf_schemes s "
                              "JOIN disclosure_facts h ON h.fkey = s.family AND h.kind = 'ter'"):
        ters.setdefault(r["code"], (r["reg"], r["dir"], r["as_of"]))
    exits: Dict[str, Optional[str]] = {}
    bench: Dict[str, str] = {}
    managers: Dict[str, List[str]] = {}
    dates: Dict[str, Dict[str, date]] = {"etf": {}, "managers": {}, "exitload": {}}
    for r in await conn.fetch("SELECT fkey, kind, value, COALESCE(as_of, updated_at::date) AS day FROM disclosure_facts "
                              "WHERE kind IN ('exitload', 'benchmark', 'managers')"):
        v = _j(r["value"]) or {}
        if r["kind"] in dates and r["day"]:
            dates[r["kind"]][r["fkey"]] = r["day"]
        if r["kind"] == "exitload":
            exits[r["fkey"]] = v.get("text")
        elif r["kind"] == "benchmark" and v.get("name"):
            bench[r["fkey"]] = str(v["name"])
        elif r["kind"] == "managers" and v.get("names"):
            managers[r["fkey"]] = [str(x) for x in v["names"] if x]
    aum_m: Dict[str, Dict[date, float]] = defaultdict(dict)
    for r in await conn.fetch("SELECT fkey, month, aum_crore FROM mf_aum_month"):
        aum_m[r["fkey"]][r["month"]] = float(r["aum_crore"])
    ports: Dict[str, List[dict]] = defaultdict(list)
    async with conn.transaction():
        async for r in conn.cursor("SELECT fkey, as_of, benchmark, holdings FROM (SELECT fkey, as_of, benchmark, holdings, "
                                   "row_number() OVER (PARTITION BY fkey ORDER BY as_of DESC) AS n FROM disclosure_portfolios) x WHERE n <= $1 "
                                   "ORDER BY fkey, as_of DESC", PORTS_KEPT, prefetch=50):
            ports[r["fkey"]].append({"as_of": r["as_of"], "benchmark": r["benchmark"], "holdings": _j(r["holdings"]) or []})
    etf: Dict[str, float] = {}
    for r in await conn.fetch("SELECT isin, avg_turnover, price_date FROM etf_funds WHERE isin IS NOT NULL"):
        etf[r["isin"]] = r["avg_turnover"]
        if r["price_date"]:
            dates["etf"][r["isin"]] = r["price_date"]
    caps = await conn.fetch(
        "SELECT c.isin, (s.metrics->>'ttm_net_profit')::float8 AS ttm FROM company_classification c "
        "JOIN LATERAL (SELECT metrics FROM scores WHERE symbol = c.symbol ORDER BY (statement = 'consolidated') DESC, updated_at DESC LIMIT 1) s ON true "
        "WHERE c.isin IS NOT NULL")
    cap_lists = await caplist.load(conn)
    loss = {r["isin"]: r["ttm"] < 0 for r in caps if r["ttm"] is not None}
    prism = {r["isin"]: float(r["final"]) for r in await conn.fetch(
        "SELECT DISTINCT ON (c.isin) c.isin, p.final FROM prism_reports p JOIN company_classification c ON c.symbol = p.symbol "
        "WHERE p.final IS NOT NULL AND c.isin IS NOT NULL ORDER BY c.isin, (p.statement = 'consolidated') DESC, p.generated_at DESC")}
    history: Dict[str, Dict[str, List[Tuple[date, Any]]]] = defaultdict(lambda: defaultdict(list))
    for r in await conn.fetch("SELECT fkey, kind, day, value FROM mf_flag_history ORDER BY fkey, kind, day"):
        history[r["fkey"]][r["kind"]].append((r["day"], _j(r["value"])))
    return {"schemes": schemes, "monthly": monthly, "launch": launch, "ters": ters, "exits": exits, "bench": bench, "managers": managers, "dates": dates,
            "aum_m": dict(aum_m), "ports": dict(ports), "etf": etf, "cap_lists": cap_lists, "loss": loss, "prism": prism,
            "history": {k: dict(v) for k, v in history.items()}}


async def run(store, settings=None) -> dict:
    t0 = time.perf_counter()
    async with store.pool.acquire() as conn:
        T = await config.load(conn)
        data = await _load(conn)
    if not data["schemes"]:
        return {"status": "skipped", "reason": "no schemes loaded"}
    run_day = datetime.now(timezone.utc).date()
    U = build_universe(data, T, run_day)
    if not U.funds:
        return {"status": "skipped", "reason": "no active growth schemes"}
    by_code = {s["code"]: s["category"] for s in data["schemes"]}
    cats = {fk: by_code[f.code] for fk, f in U.funds.items()}
    hist_rows = new_history(U, cats)
    res = engine.evaluate(U)
    summ = summary(U, res)
    t_eval = time.perf_counter()
    bt = engine.backtest(U)
    bt["seconds"] = round(time.perf_counter() - t_eval, 1)
    rows = []
    for fk, r in res.items():
        f = U.funds[fk]
        nr, na, nw, nc = counts(r["flags"])
        rows.append((fk, f.code, f.ckey, json.dumps(r["flags"]), json.dumps(r["notEnough"]), nr, na, nw, nc))
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            if hist_rows:
                await conn.executemany("INSERT INTO mf_flag_history (fkey, kind, day, value) VALUES ($1, $2, $3, $4::jsonb) ON CONFLICT DO NOTHING", hist_rows)
            await conn.executemany(
                "INSERT INTO mf_red_flags (fkey, code, ckey, flags, not_enough, n_red, n_amber, n_watch, n_critical, computed_at) "
                "VALUES ($1, $2, $3, $4::jsonb, $5::jsonb, $6, $7, $8, $9, now()) ON CONFLICT (fkey) DO UPDATE SET code = EXCLUDED.code, ckey = EXCLUDED.ckey, "
                "flags = EXCLUDED.flags, not_enough = EXCLUDED.not_enough, n_red = EXCLUDED.n_red, n_amber = EXCLUDED.n_amber, n_watch = EXCLUDED.n_watch, "
                "n_critical = EXCLUDED.n_critical, computed_at = now()", rows)
            # a family no longer active has no flags tonight: its row goes (the table only ever holds the latest run)
            await conn.execute("DELETE FROM mf_red_flags WHERE fkey <> ALL($1::text[])", list(res))
            await mf._set_meta(conn, "mfflags:run", {**summ, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
            await mf._set_meta(conn, "mfflags:backtest", {**bt, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    await mf._bump(store, run_day)
    return {"status": "ok", "funds": len(rows), "history": len(hist_rows), "anchor": summ["anchor"], "amberPct": summ["overall"]["amberPct"],
            "redPct": summ["overall"]["redPct"], "backtestAmberPct": bt["overall"]["amberPct"], "backtestRedPct": bt["overall"]["redPct"],
            "rules": len(catalog.RULES), "byCategory": by_category(summ, bt), "seconds": round(time.perf_counter() - t0, 1)}
