"""OWN-AI (docs/finlit-ai/NO-KEY-READINESS.md): FinLit AI with every outside key off, over the WHOLE question bank. DEVELOPMENT ONLY: it
writes a test user to the database it is pointed at, and refuses a production configuration.

Asks every bank question through the site's own POST /api/ask in this process (ask/irisjob.private_app; every outside key empty, ai_outside
forced off, the network guard on) as (a) the drill's administrator with the Answer check flag, or (b) a Gold or Platinum member (the member's
own path), and records per question: the path that served it, the status, the seconds, the process's peak memory while answering, the bank's
code-check score and the on-topic test (drill.on_topic). --burst N asks N questions at once instead and prints the wall time and peak memory.
The per-minute limiter of /api/ask is bypassed (pace is measured, not the limiter); set RATE_LIMIT_PER_MINUTE high for the site-wide one.

    DATABASE_URL=... REDIS_URL=... RATE_LIMIT_PER_MINUTE=100000 python scripts/nokey_readiness.py --who admin|gold|platinum [--limit N]
        [--out FILE] [--burst 20] [--only ID,ID]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

for k in list(os.environ):
    if any(s in k.upper() for s in ("ANTHROPIC", "OPENAI", "PERPLEXITY", "GEMINI", "GROQ")):
        os.environ.pop(k)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

PAGE = os.sysconf("SC_PAGE_SIZE")


def rss_mb() -> float:
    with open("/proc/self/statm") as f:
        return int(f.read().split()[1]) * PAGE / 1048576


class Sampler:
    def __init__(self):
        self.peak = 0.0
        self._t = None

    async def _run(self):
        while True:
            self.peak = max(self.peak, rss_mb())
            await asyncio.sleep(0.02)

    def start(self):
        self.peak = rss_mb()
        self._t = asyncio.create_task(self._run())

    async def stop(self) -> float:
        self._t.cancel()
        try:
            await self._t
        except asyncio.CancelledError:
            pass
        return max(self.peak, rss_mb())


def path_of(got, status):
    from finlit.ask import notes
    done = got.get("done")
    text = str(got.get("text") or "")
    if status != 200:
        return f"http_{status}"
    if got.get("error"):
        return "error:" + str(got["error"])[:40]
    if not isinstance(done, dict):
        return "no_done"
    if not text.strip():
        return "blank"
    if notes.only_note(text):
        return "note_only"
    return f"{done.get('fallback') or '-'}|{done.get('engine') or '-'}"


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--who", default="admin")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="drill.json")
    ap.add_argument("--burst", type=int, default=0)
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    from finlit.config import get_settings
    from finlit.store import Store
    from finlit.ask import drill, irisjob, qbank, bankcheck, api as ask_api
    from finlit.ask.check import read_stream
    from finlit.auth.service import Ctx, cookie_name
    from finlit import ai_modes

    settings = drill.engines_off(get_settings())
    if settings.is_production:
        raise SystemExit("Refusing to run against a production configuration.")
    store = await Store.connect(settings)

    async def nolimit(*_a, **_k):
        return None
    ask_api.limit = nolimit                       # the 6-a-minute limiter only (measuring pace, not the limiter)

    async with store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = 'own-ai-drill@example.invalid'")
        if not uid:
            uid = await conn.fetchval("INSERT INTO users (email, name, password_hash, role, plan, email_verified_at) VALUES "
                                      "('own-ai-drill@example.invalid', 'drill', 'x', $1, $2, now()) RETURNING id",
                                      "admin" if a.who == "admin" else "investor", "gold" if a.who != "platinum" else "platinum")
        await conn.execute("UPDATE users SET role = $2, plan = $3 WHERE id = $1", uid, "admin" if a.who == "admin" else "investor",
                           "gold" if a.who in ("admin", "gold") else "platinum")
        await conn.execute("DELETE FROM ask_usage WHERE user_id = $1", uid) if await conn.fetchval(
            "SELECT to_regclass('ask_usage') IS NOT NULL") else None
    role = "admin" if a.who == "admin" else "investor"
    plan_key = "gold" if a.who in ("admin", "gold") else "platinum"
    ctx = Ctx(user_id=str(uid), email="own-ai-drill@example.invalid", name="drill", role=role, plan="gold", plan_key=plan_key,
              verified=True, mfa_ok=True, totp=True, csrf="own-ai-drill")
    ai_modes.install()
    ai_modes.force_local()
    app = irisjob.private_app(settings, store, ctx)
    host = irisjob._host(settings)
    rows = [r for r in qbank.bank()["questions"] if str(r.get("question") or "").strip()]
    if a.only:
        keep = set(a.only.split(","))
        rows = [r for r in rows if r["id"] in keep]
    if a.limit:
        rows = rows[: a.limit]
    check = a.who == "admin"
    transport = httpx.ASGITransport(app=app, client=("own-ai-drill", 0))
    out = []
    baseline = rss_mb()

    async def ask(http, r):
        t0 = time.monotonic()
        status, got = 0, {"text": "", "done": None, "error": None}
        try:
            async with http.stream("POST", "/api/ask", json={"question": str(r["question"])[:1000], "check": check, "fresh": True}) as resp:
                status = resp.status_code
                if status == 200:
                    got = await read_stream(resp)
                else:
                    got = {"text": (await resp.aread()).decode()[:300], "done": None, "error": None}
        except Exception as e:
            got = {"text": "", "done": None, "error": f"exc:{type(e).__name__}:{e}"[:120]}
        sec = time.monotonic() - t0
        return status, got, sec

    async with httpx.AsyncClient(transport=transport, base_url=f"http://{host}", cookies={cookie_name(settings): "own-ai-drill"},
                                 headers={"origin": settings.public_site_url, "x-csrf-token": "own-ai-drill", "accept": "text/event-stream"},
                                 timeout=60) as http:
        if a.burst:
            sam = Sampler(); sam.start()
            t0 = time.monotonic()
            sel = rows[: a.burst]
            res = await asyncio.gather(*[ask(http, r) for r in sel])
            peak = await sam.stop()
            secs = sorted(s for _, _, s in res)
            print(json.dumps({"burst": a.burst, "wall": round(time.monotonic() - t0, 2), "baselineMb": round(baseline, 1), "peakMb": round(peak, 1),
                              "p50": round(secs[len(secs) // 2], 2), "max": round(secs[-1], 2),
                              "paths": [path_of(g, s) for s, g, _ in res]}))
            await store.close()
            return
        for i, r in enumerate(rows):
            sam = Sampler(); sam.start()
            status, got, sec = await ask(http, r)
            peak = await sam.stop()
            text = str(got.get("text") or "") if status == 200 else ""
            try:
                score = float(bankcheck.fixed(text, None if text.strip() else "no answer", r)["score"])
            except Exception:
                score = None
            done = got.get("done") if isinstance(got.get("done"), dict) else {}
            out.append({"id": r["id"], "intent": r.get("intent"), "bucket": r.get("bucket"), "q": r["question"], "status": status,
                        "path": path_of(got, status), "sec": round(sec, 3), "peakMb": round(peak, 1), "score": score,
                        "chars": len(text), "onTopic": drill.on_topic(r["question"], text) if text else None, "text": text[:1500], "err": got.get("error") or (got.get("text") if status != 200 else None),
                        "done": {k: done.get(k) for k in ("engine", "fallback", "card", "figcheck", "figures_ok", "sources", "check") if k in done},
                        "doneKeys": sorted(done.keys())})
            if (i + 1) % 25 == 0:
                print(f"{i + 1}/{len(rows)}", flush=True)
    Path(a.out).write_text(json.dumps({"who": a.who, "baselineMb": round(baseline, 1), "rows": out}, indent=1, default=str))
    await store.close()


asyncio.run(main())
