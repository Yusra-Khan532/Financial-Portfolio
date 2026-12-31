"""FAQ rows, batch 25: each row's own question, and one other everyday wording, reach the row through FinLit AI itself (POST /api/ask with the
explained answer shape on, ASK_EXPLAIN=on, no model key: the answer from FinLit's own data). "Reach" means the answer opens with the row's first
words. The rows answered from other FinLit data (ROUTED_ELSEWHERE for the own question, OTHER_WORDING_ROUTED_ELSEWHERE for the other wording) are
routing cases for WRITER, listed in the texts file; Learn search finds every row (test_learn_faq_rows_batch25.py)."""
import json
from pathlib import Path

import pytest

from test_ask import ask, events_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import TEST_REDIS, ingested, store  # noqa: F401

pg = pytest.mark.integration
SPEC = json.loads((Path(__file__).resolve().parent / "faq_rows_batch25.json").read_text(encoding="utf-8"))
ROUTED_ELSEWHERE = set()
OTHER_WORDING_ROUTED_ELSEWHERE = {"BCR-006", "BCR-048", "BCR-049", "BCR-054", "BCR-062"}


def _text(ev):
    return "".join(d.get("text", "") for e, d in ev if e == "text")


@pg
async def test_each_question_and_one_other_wording_reach_the_row_through_finlit_ai(app, monkeypatch):  # noqa: F811
    import redis as _redis
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "faq25@example.com", plan="gold")
    limiter = _redis.Redis.from_url(TEST_REDIS)
    missed = []
    for r in [r for r in SPEC["rows"] if r["id"] not in ROUTED_ELSEWHERE]:
        for q in [r["q"]] + ([] if r["id"] in OTHER_WORDING_ROUTED_ELSEWHERE else r["alt"][:1]):
            for k in limiter.scan_iter("*ask:min*"):   # the 6-a-minute limit for one member; 24 questions at most here
                limiter.delete(k)
            resp, ev = await ask(m, q)
            if resp.status_code != 200 or r["first"][:60] not in _text(ev):
                missed.append((r["id"], q, _text(ev)[:120]))
    assert not missed, missed
