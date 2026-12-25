"""22 Dec 2026 (for #899, B6 in docs/finlit-ai/FINEDGE-AFTER-26-DEC.md): once FinEdge's access ends (FINEDGE_ENDS, 22 Jan 2027 23:59 IST),
refresh-calendars would record a failure every day ("the provider sent no rows", or the provider's error), against the rule that jobs complete
every day. After the end, an empty answer or a provider error means the source has ended: the part is recorded as skipped with that reason,
never an error, and the calendar keeps what it holds. Before the end, nothing changes: an empty answer is still an error."""
from datetime import datetime

import pytest

from finlit import calendars as C
from finlit.jobs.registry import FINEDGE_ENDS


class Empty:
    async def get(self, path, params=None, timeout=None):
        return {"data": []}


class Down:
    async def get(self, path, params=None, timeout=None):
        raise RuntimeError("connection refused")


AFTER = datetime.fromisoformat("2027-01-23T00:05:00+05:30")             # just after FINEDGE_ENDS
BEFORE = datetime.fromisoformat("2026-12-27T15:00:00+05:30")             # past the earlier end (26 Dec), inside the renewal
assert BEFORE < datetime.fromisoformat(FINEDGE_ENDS) < AFTER


@pytest.mark.parametrize("client", [Empty(), Down()])
async def test_after_finedge_ends_an_empty_or_failed_answer_is_a_skip_with_its_reason(monkeypatch, client):
    monkeypatch.setattr(C, "now_ist", lambda: AFTER)
    rep: dict = {}
    counts = await C.refresh_calendars(client, store=None, report=rep)
    assert counts == {"results": 0, "ipos": 0}
    assert not rep["errors"]                                                       # no failure recorded
    assert set(rep["skipped"]) == {"results", "ipos"}
    assert all("source ended" in why and "22 Jan 2027" in why for why in rep["skipped"].values())


@pytest.mark.parametrize("client", [Empty(), Down()])
async def test_before_the_end_an_empty_or_failed_answer_is_still_an_error(monkeypatch, client):
    monkeypatch.setattr(C, "now_ist", lambda: BEFORE)
    rep: dict = {}
    await C.refresh_calendars(client, store=None, report=rep)
    assert "results" in rep["errors"] and not rep.get("skipped")


def test_the_job_records_a_skip_not_a_failure():
    assert C.run_status({"errors": {}, "skipped": {"results": "source ended"}}) == "skipped"
    assert C.run_status({"errors": {"results": "x"}, "skipped": {"ipos": "source ended"}}) == "failed"
    assert C.run_status({"errors": {}}) == "ok"
