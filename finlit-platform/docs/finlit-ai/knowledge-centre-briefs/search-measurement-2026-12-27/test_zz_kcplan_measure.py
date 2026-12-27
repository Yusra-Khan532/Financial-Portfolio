"""KC-PLAN's measurement for the coordinator (not committed): places per guard question, written to a JSON file named by KCPLAN_OUT.
It first asserts what it loaded: the K documents in data/knowledge against the K documents in ai_piece (the coordinator's guard)."""
import html, json, os, time
import pytest
from finlit.learn import knowledge, search
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed
from test_learn_concepts import ASKED, FEWER_PLACES
from test_learn_pieces_gold_873 import FOUR


@pytest.mark.integration
async def test_measure(store):  # noqa: F811
    await _seed(store)
    out = {"concepts": [], "gold": []}
    async with store.pool.acquire() as conn:
        want = sorted(knowledge.files())
        got = [r["doc_id"] for r in await conn.fetch("SELECT DISTINCT doc_id FROM ai_piece WHERE doc_id ~ '^K[0-9]' ORDER BY 1")]
        kp = await conn.fetchval("SELECT count(*) FROM ai_piece WHERE doc_id ~ '^K[0-9]'")
        out["loaded"] = (f"K documents expected {len(want)}, loaded {len(got)}; K pieces {kp}; "
                         f"all pieces {await conn.fetchval('SELECT count(*) FROM ai_piece')}; variant {os.environ.get('KC_VARIANT', 'V0')}, "
                         f"title-once {os.environ.get('KC_TITLE1', '-')}")
        assert got == want and (kp > 0) == bool(want), out["loaded"]
        t0, n = time.perf_counter(), 0
        for doc_id, asked in ASKED.items():
            for q in asked.values():
                top = await search.search(conn, q.replace("TCS", "tcs") if doc_id == "B47" else q, "free", limit=6); n += 1
                own3 = any(p["doc_id"] == doc_id and html.unescape(p["heading"]) == q for p in top[:3])
                out["concepts"].append({"doc": doc_id, "q": q, "need": FEWER_PLACES.get(q, 4), "own_in_top3": own3,
                                        "places": sum(p["doc_id"] == doc_id for p in top), "top6": [p["doc_id"] for p in top],
                                        "refs": [p["piece"] for p in top]})
        for qid, (q, want_) in FOUR.items():
            for plan in ("out", "gold"):
                got_ = [p["cite"] for p in await search.search(conn, q, plan, limit=6)]; n += 1
                ok = all(any(w in c for c in got_[:len(want_) + 1]) for w in want_)
                out["gold"].append({"qid": qid, "plan": plan, "ok": ok, "top6": [c.split(" › ")[0] for c in got_]})
        out["ms_per_search"] = round(1000 * (time.perf_counter() - t0) / max(n, 1), 1)
    json.dump(out, open(os.environ["KCPLAN_OUT"], "w"), indent=1, ensure_ascii=False)
