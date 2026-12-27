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

# PR #2822 (task #938), A13's point 4: how many live KPI cells would go blank under "two documents more than 1% apart on one basis show
# neither" (service.disagree, which the server does not have yet, so its rule is copied here). Read only: the live table's own values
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


def apart(nums):
    hi, lo = max(nums), min(nums)
    top = max(abs(hi), abs(lo))
    if not top or (hi - lo) / top <= PAIR_GAP:
        return False
    d = min(decimals(x) for x in nums)
    return len({round(x, d) for x in nums}) > 1


def own_quarter(v):
    filed, end = v.get("filed"), v.get("period_end")
    return not (hasattr(filed, "toordinal") and hasattr(end, "toordinal")) or S.reports_on(filed) <= end


def disagree(values):
    """Two of the quarter's own documents more than 1% apart on one basis; a later filing's year-earlier column is a restatement instead."""
    groups = {}
    for v in values:
        if v.get("source") == "derived" or v.get("value") is None:
            continue
        groups.setdefault((v["symbol"], v["kpi"], v["period_end"], *basis_key(v.get("basis"))), []).append(v)
    out, restated = {}, 0
    for k, vs in groups.items():
        own = [v for v in vs if own_quarter(v)]
        later = [v for v in vs if not own_quarter(v)]
        if len({v.get("link") for v in own}) >= 2 and apart([float(v["value"]) for v in own]):
            out[k[:3]] = own
        if own and later and apart([float(max(later, key=lambda v: v["filed"])["value"])] + [float(v["value"]) for v in own]):
            restated += 1
    return out, restated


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
    total_filled = total_blank = total_restated = 0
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
                chosen = S.pick(vals)
                live = {k for k in chosen if k[2] in qs}
                split, rs = disagree(vals)
                total_restated += rs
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
    print(f"ALL: {total_blank} of {total_filled} filled cells would go blank; {total_restated} quarters restated by a later filing (newest stands)")
    print("by measure:", dict(by_kpi.most_common()))
    print("by document kinds:", dict(kinds.most_common()))
    print("ten examples (symbol, measure, quarter end, [value, kind, filed, page, quote, link]):")
    for e in examples:
        print("  ", e)


asyncio.run(m())
