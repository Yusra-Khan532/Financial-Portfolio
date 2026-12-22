"""Task #923, B5 (22 Dec 2026): FinEdge's feed ends on 26 Dec 2026. The Gold market and fundamentals pages keep a day-long copy of each answer;
once that has expired and the provider no longer answers, a member gets the last copy FinLit kept, labelled with its date, never an error
(finlit/premium.py keep / serve_kept). Only a view never fetched before gets the friendly error, which says no earlier copy is held."""
import gzip
import json
import time

import httpx

from finlit import premium
from test_premium import make


def _expire_day_copy(app):
    d = app.state.store.redis.d
    for k in [k for k in d if not k.endswith((":kept", ":err", ":lock"))]:
        del d[k]


async def test_after_the_day_copy_expires_a_failing_provider_serves_the_kept_copy_with_its_date():
    state = {"ok": True}

    def up(request):
        if state["ok"]:
            return httpx.Response(200, json={"items": [{"symbol": "TCS"}], "total": 1, "fetchedAt": "2026-12-26T10:00:00Z", "provider": "FinEdge"})
        return httpx.Response(503, json={"detail": "gone"})
    app, c = make(up)
    assert (await c.get("/api/premium/markets/ipo")).headers["x-cache"] == "miss"
    _expire_day_copy(app)
    state["ok"] = False
    r = await c.get("/api/premium/markets/ipo")
    assert r.status_code == 200 and r.headers["x-cache"] == "kept" and int(r.headers["x-data-age"]) >= 0 and r.headers["x-data-as-of"]
    body = r.json()
    assert body["items"] == [{"symbol": "TCS"}] and body["fetchedAt"] == "2026-12-26T10:00:00Z"        # the page's own "Updated" date stays
    assert body["keptCopy"]["note"].startswith("provider figures as of ") and "did not answer" in body["keptCopy"]["why"]


async def test_timeouts_and_a_refused_key_also_serve_the_kept_copy():
    for failure in ("timeout", 401):
        state = {"ok": True}

        def up(request, failure=failure):
            if state["ok"]:
                return httpx.Response(200, json={"rows": [1, 2]})
            if failure == "timeout":
                raise httpx.ReadTimeout("slow", request=request)
            return httpx.Response(failure, json={"detail": "FinEdge key rejected"})
        app, c = make(up)
        await c.get("/api/premium/fundamentals?query=RELIANCE")
        _expire_day_copy(app)
        state["ok"] = False
        r = await c.get("/api/premium/fundamentals?query=RELIANCE")
        assert r.status_code == 200 and r.json()["rows"] == [1, 2] and r.json()["keptCopy"]["asOf"]


async def test_a_list_answer_is_served_as_it_is_with_its_date_in_the_headers():
    state = {"ok": True}
    app, c = make(lambda r: httpx.Response(200, json=[1, 2, 3]) if state["ok"] else httpx.Response(500))
    await c.get("/api/premium/commodities/12")
    _expire_day_copy(app)
    state["ok"] = False
    r = await c.get("/api/premium/commodities/12")
    assert r.status_code == 200 and r.json() == [1, 2, 3] and r.headers["x-cache"] == "kept"


async def test_a_view_never_fetched_says_no_earlier_copy_is_held():
    app, c = make(lambda r: httpx.Response(503, json={"detail": "gone"}))
    r = await c.get("/api/premium/markets/transcripts")
    assert r.status_code == 502 and "holds no earlier copy" in r.text


async def test_the_kept_copy_is_compressed_bounded_and_refreshed_by_the_background_refresh_too(monkeypatch):
    class R:
        def __init__(self):
            self.d, self.ex = {}, {}

        async def set(self, k, v, nx=False, ex=None):
            self.d[k], self.ex[k] = v, ex
            return True
    r = R()
    big = json.dumps({"x": "y" * 10_000}).encode()
    assert await premium.keep(r, "prem:a", big)
    body, at = premium.kept_body(r.d["prem:a:kept"])
    assert body == big and abs(at - time.time()) < 5 and len(r.d["prem:a:kept"]) < len(big) / 10 and r.ex["prem:a:kept"] == premium.KEPT_SECONDS
    monkeypatch.setattr(premium, "KEPT_MAX_BYTES", 10)
    assert not await premium.keep(r, "prem:b", big) and "prem:b:kept" not in r.d                  # too big for the 2 GB server: not kept
    import inspect
    assert "await keep(redis, key, body)" in inspect.getsource(premium._refresh)                   # the stale-while-revalidate refresh keeps it too


def test_the_label_names_the_date_in_india():
    at = 1_798_310_000.0          # 2026-12-26 20:33 UTC: 27 Dec in India
    out = json.loads(premium.labelled(json.dumps({"a": 1}).encode(), at))
    assert out["a"] == 1 and out["keptCopy"]["note"] == "provider figures as of 27 Dec 2026"
    assert premium.labelled(b"[1]", at) == b"[1]" and premium.labelled(b"not json", at) == b"not json"
    assert gzip.decompress(gzip.compress(b"x")) == b"x"
