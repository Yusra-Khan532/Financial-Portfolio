"""FAQ rows, batch 17: each row's own question, and one other everyday wording, reach the row through FinLit AI itself (POST /api/ask with
the explained answer shape on, ASK_EXPLAIN=on, no model key: the answer from FinLit's own data). "Reach" means the answer opens with the row's
first words. BGD-04's other wordings are sent to the banks sector's figures instead (a routing case for WRITER, listed in the texts file); its
own question reaches the row."""
import json
from pathlib import Path

import pytest

from test_ask import ask, events_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import TEST_REDIS, ingested, store  # noqa: F401

pg = pytest.mark.integration
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch17.json").read_text(encoding="utf-8"))
OTHER_WORDING_ROUTED_ELSEWHERE = {"BGD-04"}


def _text(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pg
async def test_each_question_and_one_other_wording_reach_the_row_through_finlit_ai(app, monkeypatch):  # noqa: F811
    import redis as _redis
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "faq17@example.com", plan="gold")
    limiter = _redis.Redis.from_url(TEST_REDIS)
    missed = []
    for r in SPEC["rows"]:
        for q in [r["q"]] + ([] if r["id"] in OTHER_WORDING_ROUTED_ELSEWHERE else r["alt"][:1]):
            for k in limiter.scan_iter("*ask:min*"):   # the 6-a-minute limit for one member; 49 questions here
                limiter.delete(k)
            resp, ev = await ask(m, q)
            if resp.status_code != 200 or r["first"][:60] not in _text(ev):
                missed.append((r["id"], q, _text(ev)[:120]))
    assert not missed, missed
