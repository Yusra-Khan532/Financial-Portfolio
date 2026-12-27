import asyncio, base64, gzip, json, os
from datetime import date

import asyncpg
import redis.asyncio as aioredis

from finlit.jobs.deploy_gate import LONG_CLASSES
from finlit.jobs.registry import build_jobs
from finlit.jobs.signals import BEAT_KEY

# PR #2847 (task #938), the coordinator's review: the ten sample answers again "with the stored articles and promise rows as fixtures". For each
# company below: its newest checked call article (as pagecards.last_call reads it: link, filed day, page count, the article) and its promise rows (as
# promises.for_symbol reads them, newest 40). Read only, 5-minute statement limit, refuses while a long job runs; nothing is written and no site is asked.
# Prints one plain line per company, then the rows as one gzip+base64 blob between BEGIN and END (the pages are not printed: the sample run reads
# them through the document route by the link printed here). The output holds filing text: it is a fixture for the samples, never for the repository.
SYMS = ("RELIANCE", "BHARTIARTL", "HINDUNILVR", "HDFCBANK", "BAJFINANCE", "VOLTAS", "INFY", "SUNPHARMA", "MARICO", "JAIBALAJI", "TEMBO", "ASTRAL")
LAST_CALL = ("SELECT a.link, a.filed, a.article, jsonb_array_length(d.pages::jsonb) AS n FROM doc_articles a JOIN document_pages d ON d.link = a.link "
             "WHERE a.symbol = $1 AND a.kind = 'Call transcript' AND a.status = 'ok' AND a.filed IS NOT NULL ORDER BY a.filed DESC LIMIT 1")
CLAIMS = ("SELECT filed, page, point, quote, section, metric, low, high, period, verdict, actual, actual_period, detail, link FROM promise_claims "
          "WHERE symbol = $1 ORDER BY filed DESC, verdict = 'not measured', page LIMIT 40")


def js(v, empty):
    return v if isinstance(v, (dict, list)) else json.loads(v or json.dumps(empty))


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
    out = {}
    try:
        for sym in SYMS:
            r = await c.fetchrow(LAST_CALL, sym)
            claims = [{**{k: (str(v) if k in ("low", "high", "actual") and v is not None else v) for k, v in dict(x).items() if k not in ("filed", "actual_period")},
                       "filed": x["filed"].isoformat() if x["filed"] else None, "actualPeriod": x["actual_period"]} for x in await c.fetch(CLAIMS, sym)]
            art = js(r["article"], {}) if r else {}
            secs = (art.get("sections") or {}) if isinstance(art, dict) else {}
            out[sym] = {"link": r["link"] if r else None, "filed": r["filed"].isoformat() if r else None, "pages": r["n"] if r else 0, "article": art, "claims": claims}
            print(f"{sym}: call {out[sym]['filed']} pages {out[sym]['pages']} link {out[sym]['link']}; article points "
                  + ", ".join(f"{k} {len(v)}" for k, v in secs.items() if isinstance(v, list)) + f"; promise rows {len(claims)}")
    finally:
        await c.close()
    blob = base64.b64encode(gzip.compress(json.dumps(out, default=str, separators=(",", ":")).encode())).decode()
    print(f"date {date.today()}; blob {len(blob)} characters")
    print("BEGIN")
    for i in range(0, len(blob), 100):
        print(blob[i:i + 100])
    print("END")


asyncio.run(m())
