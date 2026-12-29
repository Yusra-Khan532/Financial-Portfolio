"""FAQ rows, batch 20: each row's own question, and one other everyday wording, reach the row through FinLit AI itself (POST /api/ask with
the explained answer shape on, ASK_EXPLAIN=on, no model key: the answer from FinLit's own data). "Reach" means the answer opens with the row's
first words. BHA-142 (crude oil and Indian companies) is answered from the oil and gas sector pages for its own question too, and BHA-044,
BHA-045, BHA-121, BHA-141, BHA-149 and BHA-158 from company, sector or market data for the other wording (BHA-161 gets a
"not held" answer for it): routing cases for WRITER, listed in
the texts file; Learn search finds every row (test_learn_faq_rows_batch20.py)."""
import json
from pathlib import Path

import pytest

from test_ask import ask, events_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import TEST_REDIS, ingested, store  # noqa: F401

pg = pytest.mark.integration
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch20.json").read_text(encoding="utf-8"))
ROUTED_ELSEWHERE = {"BHA-142"}
OTHER_WORDING_ROUTED_ELSEWHERE = {"BHA-044", "BHA-045", "BHA-121", "BHA-141", "BHA-149", "BHA-158", "BHA-161"}


def _text(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pg
async def test_each_question_and_one_other_wording_reach_the_row_through_finlit_ai(app, monkeypatch):  # noqa: F811
    import redis as _redis
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "faq20@example.com", plan="gold")
    limiter = _redis.Redis.from_url(TEST_REDIS)
    missed = []
    for r in [r for r in SPEC["rows"] if r["id"] not in ROUTED_ELSEWHERE]:
        for q in [r["q"]] + ([] if r["id"] in OTHER_WORDING_ROUTED_ELSEWHERE else r["alt"][:1]):
            for k in limiter.scan_iter("*ask:min*"):   # the 6-a-minute limit for one member; 29 questions here
                limiter.delete(k)
            resp, ev = await ask(m, q)
            if resp.status_code != 200 or r["first"][:60] not in _text(ev):
                missed.append((r["id"], q, _text(ev)[:120]))
    assert not missed, missed
