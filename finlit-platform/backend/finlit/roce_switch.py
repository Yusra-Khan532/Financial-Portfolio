"""The switch of FinLit's own ROCE (27 Dec 2026, coordinator): feature_flags row "roce_finlit".

Off (and while the row does not exist): every served ROCE is the provider's, as before; FinLit's own is worked out at each build and stored
beside it (snapshot.finlit_roce "roceFinlit"), never served. On: the page, the screener column, presets, SWOT and FinLit AI serve FinLit's own.
The row is read at most every 20 seconds, like the other feature switches; a failure to read it reads as off.
"""
from __future__ import annotations

import time
from typing import Any, Dict

NAME = "roce_finlit"
_cache: Dict[str, Any] = {"at": 0.0, "on": False}


def reset() -> None:
    _cache["at"] = 0.0


async def is_on(pool: Any) -> bool:
    if time.monotonic() - _cache["at"] > 20:
        try:
            if hasattr(pool, "acquire"):
                async with pool.acquire() as conn:
                    _cache["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", NAME))
            else:   # a connection already held (seofacts.company_facts)
                _cache["on"] = bool(await pool.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", NAME))
        except Exception:   # the table could not be read: off, as before the change-over
            _cache["on"] = False
        _cache["at"] = time.monotonic()
    return bool(_cache["on"])


# ---- the flip at read time (switch PR, migration 350) ----------------------------------------------------------------------------------------
# A report built while the switch was off holds the provider's ROCE as its served figure and FinLit's own beside it ("roceFinlit"). Once the
# switch is on, every answer of such a report swaps FinLit's in as it is served, for all companies at once (no rebuild wave, no mixed day); the
# next rebuild then stores it served (snapshot.finlit_roce serve=True). A report that holds no FinLit figure yet (built before FinLit's own
# was worked out) is served with ROCE blank and the reason, never with the provider's figure. Off again: the stored reports were never changed,
# so the provider's is served as before; a report rebuilt while on keeps the provider's beside it ("roceProvider") and is swapped back.

ROCE_PENDING = "No ROCE yet: FinLit's own figure for this company is worked out at its next refresh."


def served() -> bool:
    """The switch as last read (is_on refreshes it at most every 20 seconds); the read-time swap uses this, so it never waits on the database."""
    return bool(_cache["on"])


def serve_ratios(view: Dict[str, Any], mine: Any, reason: str = ROCE_PENDING) -> None:
    """Put FinLit's ROCE in the served places of a ratios view, in place: the latest entry, the history row and the blank reason, and the
    groups' keys. `mine` is the stored {"latest", "blank", "history"} (snapshot.finlit_roce), or None when none is stored: ROCE is then
    blank with `reason`. The provider's figure is kept beside as "roceProvider" (never served), so OFF can swap it back."""
    mine = mine if isinstance(mine, dict) else {"latest": None, "blank": reason, "history": None}
    latest, hist = view.setdefault("latest", {}), view.setdefault("history", {})
    hrows, blanks = hist.setdefault("rows", {}), view.setdefault("blanks", {})
    old, old_row = latest.get("roce"), hrows.get("roce")
    view["roceProvider"] = {"value": (old or {}).get("value") if isinstance(old, dict) else None,
                            "period": (old or {}).get("period") if isinstance(old, dict) else None, "history": list(old_row or [])}
    if mine.get("latest"):
        latest["roce"] = mine["latest"]
        blanks.pop("roce", None)
    else:
        latest.pop("roce", None)
        blanks["roce"] = mine.get("blank") or reason
    if mine.get("history"):
        hrows["roce"] = mine["history"]
    else:
        hrows.pop("roce", None)
    groups = view.setdefault("groups", [])
    for g in groups:   # a group never lists a ratio the page has no figure for
        g["keys"] = [k for k in g.get("keys") or [] if k != "roce" or mine.get("latest")]
    if mine.get("latest") and not any("roce" in (g.get("keys") or []) for g in groups):
        g = next((g for g in groups if g.get("id") == "returns"), None)
        if g is not None:
            g.setdefault("keys", []).append("roce")


def metric_of(entry: Any) -> Any:
    """A ratios latest entry as the summary's key metric (snapshot.build's key_metrics), or None."""
    if not isinstance(entry, dict) or entry.get("value") is None:
        return None
    return {"key": "roce", "value": entry["value"], "unit": entry.get("unit"), "label": entry.get("label"), "period": entry.get("period"),
            **({"basis": entry["basis"]} if entry.get("basis") else {})}


def swap(section: str, data: Any) -> Any:
    """The read-time flip of one stored section while the switch is on, in place (entitlements.strip_retired_score calls it for every plan
    before the kept figures are dropped). A section stored with FinLit's figure already served is left as it is."""
    if not isinstance(data, dict):
        return data
    if section == "ratios" and "roceProvider" not in data:
        serve_ratios(data, data.get("roceFinlit"))
        one = data.get("oneOff")
        if isinstance(one, dict):
            # its ROCE entry was worked out for the provider's figure. FinLit's own is EBIT-based too, so one-off items found there ("some",
            # "most" or "unproven") may sit inside it: not rated, with the reason, until the next rebuild checks FinLit's own figure. Nothing
            # found ("unknown" or none) stays as it is; with no FinLit figure served, the entry goes with the ratio.
            e = one.get("roce")
            if not (data.get("latest") or {}).get("roce"):
                one["roce"] = None
            elif isinstance(e, dict) and e.get("level") in ("some", "most", "unproven"):
                from .oneoff import UNPROVEN_LINE
                one["roce"] = {"kind": e.get("kind"), "level": "unproven", "line": UNPROVEN_LINE}
            if "items" in one:   # the list under the meters, made again so it never names the provider's ROCE (every plan; Gold included)
                from .oneoff import period_items
                one["items"] = period_items(one, data.get("latest") or {})
    elif section == "summary" and (data.get("roceKeep") or {}).get("served") != "finlit":
        km = metric_of(((data.get("roceKeep") or {}).get("finlit")))
        metrics = [m for m in data.get("keyMetrics") or [] if not (isinstance(m, dict) and m.get("key") == "roce")]
        if km is not None:
            at = next((i for i, m in enumerate(data.get("keyMetrics") or []) if isinstance(m, dict) and m.get("key") == "roce"), None)
            metrics.insert(at if at is not None else len(metrics), km)
        data["keyMetrics"] = metrics
        for k in ("strengths", "watchouts"):   # a note on the provider's ROCE goes; the next rebuild writes FinLit's
            if isinstance(data.get(k), list):
                data[k] = [n for n in data[k] if not (isinstance(n, dict) and n.get("key") == "roce")]
    return data


def etag_part() -> str:
    """Folded into a served section's validator, so a cached answer of the other basis is never reused."""
    return "|roce-finlit" if served() else ""


# ---- the score rows (scores.roce, which alerts, presets and the crawler facts read) ---------------------------------------------------------
# Turned on: each row's ROCE becomes FinLit's (scores.metrics roce_finlit_value, written by every build since FinLit's own is worked out; none
# held: blank, never the provider's), with its basis word (metrics roce_basis "finlit-C" / "finlit-B", which the alerts' basis memory reads),
# and the value it held is kept beside it in the same row (metrics "roce_kept"), so nothing is lost. A row rebuilt while on is already FinLit's.
# Turned off: a row the job changed gets its kept value back; a row rebuilt while on gets the provider's figure stored with it
# (metrics roce_provider); both lose the basis word. A row built before FinLit's own existed and never changed is left as it is. Both run
# in the same transaction as the switch row, so the switch and the score rows never disagree; running either twice changes nothing more (the kept value is written only once).

SCORES_ON_SQL = ("UPDATE scores SET roce = NULLIF(metrics ->> 'roce_finlit_value', '')::float8, "
                 "metrics = COALESCE(metrics, '{}'::jsonb) || jsonb_build_object('roce_kept', roce) "
                 "|| CASE WHEN metrics ->> 'roce_finlit_value' IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('roce_basis', "
                 "CASE WHEN COALESCE((metrics ->> 'roce_c')::float8, 0) = 1 THEN 'finlit-C' ELSE 'finlit-B' END) END "
                 "WHERE NOT (COALESCE(metrics, '{}'::jsonb) ? 'roce_kept') AND COALESCE(metrics ->> 'roce_basis', '') = ''")
SCORES_OFF_SQL = ("UPDATE scores SET roce = CASE WHEN metrics ? 'roce_kept' THEN NULLIF(metrics ->> 'roce_kept', '')::float8 "
                  "ELSE NULLIF(metrics ->> 'roce_provider', '')::float8 END, metrics = metrics - 'roce_kept' - 'roce_basis' "
                  "WHERE metrics ? 'roce_kept' OR COALESCE(metrics ->> 'roce_basis', '') <> ''")
ALERTS_BASIS_SQL = ("SELECT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
                    "AND table_name = 'alerts' AND column_name = 'basis')")


async def set_scores(conn: Any, on: bool) -> int:
    """The one-time rewrite of scores.roce for the switch (see above), on a connection inside the caller's transaction. Returns rows changed."""
    done = await conn.execute(SCORES_ON_SQL if on else SCORES_OFF_SQL)
    try:
        return int(str(done).split()[-1])
    except (ValueError, IndexError):
        return 0


def shares(table: Any) -> Dict[str, Any]:
    """How far the screener rows are (screener/data.py Table._roce_one_basis): the switch may be turned on once 95% of companies above
    ₹1,000 Cr carry FinLit's figure (those where ROCE doesn't apply for a stated reason left out) and 80% of those are on rule C."""
    from .screener import data as sd
    share, c_share = float(getattr(table, "roce_share", 0.0) or 0.0), float(getattr(table, "roce_c_share", 0.0) or 0.0)
    return {"share": share, "cShare": c_share, "out": int(getattr(table, "roce_out", 0) or 0), "needShare": sd.ROCE_SWITCH_SHARE,
            "needCShare": sd.ROCE_SWITCH_C_SHARE, "aboveCr": sd.ROCE_SWITCH_CAP}


def refusal(got: Dict[str, Any], alerts_basis: bool) -> str:
    """Why the switch may not be turned on yet, in plain words; "" when it may."""
    why = []
    if got["share"] < got["needShare"]:
        why.append(f"FinLit's ROCE is held for {got['share'] * 100:.1f}% of companies above ₹{got['aboveCr']:,} Cr; {got['needShare'] * 100:.0f}% are needed.")
    if got["cShare"] < got["needCShare"]:
        why.append(f"{got['cShare'] * 100:.1f}% of those are on the last four quarters over the newest balance sheet; "
                   f"{got['needCShare'] * 100:.0f}% are needed.")
    if not alerts_basis:
        why.append("The alerts do not remember the basis of a value yet, so a changed ROCE basis would set alerts off.")
    return " ".join(why)


async def check(store: Any) -> Dict[str, Any]:
    """The guard of PUT /api/admin/features/roce_finlit: the shares from the screener table (loaded if need be) and the alerts' basis column."""
    from .screener import data as sd
    got = shares(await sd.get_table(store))
    try:
        async with store.pool.acquire() as conn:
            alerts_basis = bool(await conn.fetchval(ALERTS_BASIS_SQL))
    except Exception:
        alerts_basis = False
    reason = refusal(got, alerts_basis)
    return {**got, "alertsBasis": alerts_basis, "allowed": not reason, "reason": reason or None}


async def status(store: Any) -> Dict[str, Any]:
    """GET /api/jobs/status "roceSwitch": on or off and how far the rows are, from the screener table this process already holds (never loads
    it: the status page must stay cheap); "counted": false when none is loaded here."""
    from .screener import data as sd
    on = await is_on(store.pool)
    table = sd._table
    if table is None:
        return {"on": on, "counted": False}
    try:
        async with store.pool.acquire() as conn:
            alerts_basis = bool(await conn.fetchval(ALERTS_BASIS_SQL))
    except Exception:
        alerts_basis = False
    got = shares(table)
    reason = refusal(got, alerts_basis)
    return {"on": on, "counted": True, **got, "alertsBasis": alerts_basis, "allowed": not reason, "reason": reason or None}
