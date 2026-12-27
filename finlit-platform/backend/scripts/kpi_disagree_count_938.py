import asyncio, json, os, re
from collections import Counter
from datetime import date, timedelta

import asyncpg
import redis.asyncio as aioredis

from finlit.jobs.deploy_gate import LONG_CLASSES
from finlit.jobs.registry import build_jobs
from finlit.jobs.signals import BEAT_KEY
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

# PR #2822 (task #938), A13's point 4: how many live KPI cells would go blank under "two documents more than 1% apart on the shown figure's
# basis show neither" (service.settle at the PR's head, which the server does not have yet, so its rule and pick are copied here). Read only: the live table's own values
# (service._values on main, after its withdrawals), five quarters, every industry; counts by industry, and up to 3 examples each with both
# documents, so a restated year-earlier column can be told from a misread. Nothing is written.
PAIR_GAP = 0.01


def basis_key(b):
    b = (b or "").lower()
    scope = "consolidated" if b.startswith("consolidated") else "standalone" if b.startswith("standalone") else ""
    return scope, "gross" if "gross sales" in b else "net" if "net sales" in b else ""


def decimals(x):
    t = f"{x:.4f}".rstrip("0")
    return len(t.split(".")[1]) if "." in t else 0


FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def printed_decimals(v):
    """A figure's decimals as printed in its quote ("2.0" has one), else as stored (a converted unit)."""
    x = float(v["value"])
    shown = [t for t in FIGURE.findall(str(v.get("quote") or "")) if abs(float(t.replace(",", "")) - x) < 1e-9]
    if shown:
        return max(len(t.split(".")[1]) if "." in t else 0 for t in shown)
    return decimals(x)


def apart(rows):
    nums = [float(v["value"]) for v in rows]
    hi, lo = max(nums), min(nums)
    top = max(abs(hi), abs(lo))
    if not top or (hi - lo) / top <= PAIR_GAP:
        return False
    d = min(printed_decimals(v) for v in rows)
    return len({round(x, d) for x in nums}) > 1


def own_quarter(v):
    filed, end = v.get("filed"), v.get("period_end")
    return not (hasattr(filed, "toordinal") and hasattr(end, "toordinal")) or S.reports_on(filed) <= end


def pick(values):
    """The PR's pick: as main's, with the quarter's own documents before a later filing's year-earlier column."""
    out = {}

    def rank(v):
        return (1 if v["source"] == "derived" else 0, 0 if own_quarter(v) else 1, S.KIND_RANK.get(v.get("kind") or "", 9),
                0 if v["source"] == "rules" else 1, -(v["filed"].toordinal() if v.get("filed") else 0))
    for v in values:
        k = (v["symbol"], v["kpi"], v["period_end"])
        if k not in out or rank(v) < rank(out[k]):
            out[k] = v
    return out


def settle(values, chosen):
    """The PR's service.settle: on the shown figure's basis only, a later filing's figure stands (restatement or confirmation); otherwise two
    of the quarter's own documents apart blank the cell. Returns (blanked {key: own docs}, later figures that stand {key: row}, the keys with a
    dispute or restatement on another basis only, which change nothing)."""
    groups = {}
    for v in values:
        if v.get("source") == "derived" or v.get("value") is None:
            continue
        groups.setdefault((v["symbol"], v["kpi"], v["period_end"], *basis_key(v.get("basis"))), []).append(v)
    split, newer, other = {}, {}, set()
    for g, vs in groups.items():                  # the coordinator: a dispute or restatement on ANOTHER basis than the shown figure's, counted apart
        k = g[:3]
        if k in chosen and g[3:] != basis_key(chosen[k].get("basis")):
            own = [v for v in vs if own_quarter(v)]
            later = [v for v in vs if not own_quarter(v)]
            if (len({v.get("link") for v in own}) >= 2 and apart(own)) or (own and later and apart([max(later, key=lambda v: v["filed"])] + own)):
                other.add(k)
    for k, shown in chosen.items():
        vs = groups.get((*k, *basis_key(shown.get("basis"))), [])
        own = [v for v in vs if own_quarter(v)]
        later = [v for v in vs if not own_quarter(v)]
        dispute = len({v.get("link") for v in own}) >= 2 and apart(own)
        if later and own:
            last = max(later, key=lambda v: v["filed"])
            if dispute or apart([last] + own):
                newer[k] = last
                continue
        if dispute:
            split[k] = own
    return split, newer, other


async def long_jobs():
    r = aioredis.from_url(os.environ["REDIS_URL"])
    try:
        raw = await r.get(BEAT_KEY)
    finally:
        await r.aclose()
    if not raw:
        return None
    beat = json.loads(raw)
    cls = {j.name: j.cls for j in build_jobs(os.environ)}
    return [n for n in list(beat.get("running") or []) if cls.get(n) in LONG_CLASSES or n in (beat.get("alone") or [])]


async def m():
    busy = await long_jobs()
    if busy:
        print("not started: a long job is running:", ", ".join(busy))
        return
    c = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "300000"})
    today = date.today()
    since = today - timedelta(days=S.QUARTERS * 92 + 200)
    total_filled = total_blank = total_restated = total_other = 0
    kinds, by_kpi, examples = Counter(), Counter(), []
    try:
        for ind in R.INDUSTRIES:
            seen, filled, blank, ex = set(), 0, 0, []
            for level, nse in ind.levels:
                comps = await S._companies(c, level, nse)
                syms = [x["symbol"] for x in comps if x["symbol"] not in seen]
                seen.update(syms)
                if not syms:
                    continue
                vals = await S._values(c, ind, syms, since)
                qs = S.quarters(today, max([v["period_end"] for v in vals], default=None))
                chosen = pick(vals)
                live = {k for k in chosen if k[2] in qs}
                split, newer, other = settle(vals, chosen)
                total_restated += sum(1 for k in newer if k in live)
                total_other += sum(1 for k in other if k in live)
                filled += len(live)
                hit = [k for k in split if k in live]
                blank += len(hit)
                for k in hit:
                    kinds[" vs ".join(sorted({str(v.get("kind")) for v in split[k]}))] += 1
                    by_kpi[f"{ind.key}:{k[1]}"] += 1
                    if len(examples) < 10:
                        examples.append((k[0], k[1], str(k[2]), [(v["value"], v.get("kind"), str(v.get("filed")), v.get("page"),
                                                                  (v.get("quote") or "")[:80], (v.get("link") or "")[-60:]) for v in split[k]]))
            total_filled += filled
            total_blank += blank
            if blank:
                print(f"{ind.key}: {blank} of {filled} filled cells would go blank")
    finally:
        await c.close()
    print(f"ALL: {total_blank} of {total_filled} filled cells would go blank; in {total_restated} a later filing's figure would stand "
          "(a restatement, or the confirmation of a disagreement)")
    print(f"apart: {total_other} filled cells have a dispute or restatement on another basis than the figure shown; they change nothing")
    print("by measure:", dict(by_kpi.most_common()))
    print("by document kinds:", dict(kinds.most_common()))
    print("ten examples (symbol, measure, quarter end, [value, kind, filed, page, quote, link]):")
    for e in examples:
        print("  ", e)


asyncio.run(m())
