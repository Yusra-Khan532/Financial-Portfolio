"""Task #623: the document search's retrieval test every week on a frozen question set (ask/passages.py evaluate; the doc-search-test job).

What must hold:
- The questions are written once and kept: the next run asks the same questions and writes none; a question whose page is gone is replaced.
- Every mode is measured (keywords, the funnel, the funnel re-ranked; keywords and meaning with the Perplexity key), first and within six, by kind.
- Each run keeps its summary with the last runs' and shows the previous one; a run cut short by its deadline says how far it got.
- The job is weekly (Sunday), catches up once when it never ran, and stops itself before its limit; without the key it is skipped, not failed."""

import re
from datetime import date
from types import SimpleNamespace

import pytest

from finlit import worker
from finlit.ask import docstore, funnel as FN, passages as DP, rerank as RR
from finlit.jobs.registry import build_jobs, limit_policy
from test_integration import ingested, store  # noqa: F401

pytestmark = pytest.mark.usefixtures("learn_measure_sample")   # the Learn part of passages.evaluate on a sample: see tests/conftest.py

pg = pytest.mark.integration

TOPICS = {"deck": ("Investor presentation", ["Deposits grew 15.1% year on year to Rs 27.1 lakh crore and the CASA ratio was 34%.",
                                              "Gross NPA was 1.24% and net NPA 0.42% at the end of the quarter, against 1.33% a year ago.",
                                              "Branches rose to 9,455 across 4,088 cities, and the bank added 2.3 million new liability customers.",
                                              "Capital adequacy stood at 19.2% with tier one capital of 17.4%, well above the regulatory minimum."]),
          "call": ("Call transcript", ["Management said loan growth would track the system over the next two years as the merger effects fade.",
                                        "The credit card business saw spends rise 22% while unsecured retail growth was moderated on purpose.",
                                        "Operating expenses rose 9% as the bank invested in technology and opened new rural branches.",
                                        "The board approved an interim dividend and the subsidiary listing timeline was reaffirmed on the call."])}


def _page(text: str) -> str:
    return (text + " ") * 6          # a page of more than 400 characters


class Writer:
    """Writes the question 'What did HDFC Bank say: <the page's first six words>?' and counts the calls."""

    def __init__(self):
        self.messages, self.calls = self, 0

    async def create(self, **kw):
        self.calls += 1
        page = kw["messages"][0]["content"].split("PAGE:\n", 1)[1]
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="What did HDFC Bank say: " + " ".join(page.split()[:6]) + "?")])


class Reader:
    def __init__(self):
        self.messages = self

    async def create(self, **kw):
        nums = re.findall(r'<excerpt n="(\d+)"', kw["messages"][0]["content"])
        return SimpleNamespace(content=[SimpleNamespace(type="text", text='{"ranked": [%s]}' % ",".join(nums[:1]))], stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=100, output_tokens=5, cache_read_input_tokens=0, cache_creation_input_tokens=0))


async def _docs(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_passages")
        await conn.execute("DELETE FROM document_pages WHERE link LIKE 'https://test623/%'")
        await conn.execute("UPDATE document_pages SET passages_at = now()")
        await conn.execute("DELETE FROM mf_meta WHERE key IN ($1, $2)", DP.TESTSET_KEY, DP.HISTORY_KEY)
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ('HDFCBANK', 'HDFC Bank Limited') ON CONFLICT (symbol) DO NOTHING")
    FN._known.update(at=0.0, map={})
    for name, (kind, pages) in TOPICS.items():
        assert await docstore.put_pages(store, f"https://test623/{name}", "HDFCBANK", kind, f"HDFCBANK {kind}", date(2026, 10, 18),
                                        ["Cover page of the document"] + [_page(t) for t in pages])


@pg
async def test_the_questions_are_written_once_and_every_mode_is_measured(store, monkeypatch):
    await _docs(store)
    monkeypatch.setattr(RR, "client_for", lambda key: Reader())
    from finlit.ask import ownvec
    monkeypatch.setattr(ownvec, "encoder", lambda: None)            # without our model in the image (task #759's own modes: tests/test_ownvec_759.py)
    w = Writer()
    first = await DP.evaluate(store, "key", "", n=4, client=w)
    assert first["status"] == "ok" and first["questions"] == 4 and first["newQuestions"] == 4 and w.calls == 4 and first["tested"] == 4
    assert set(first["summary"]) == {"keywords", "funnel", "reranked"}                       # no Perplexity key: no "both"
    assert all(v["asked"] == 4 and 0 <= v["within6Pct"] <= 100 for v in first["summary"].values())
    assert first["summary"]["keywords"]["within6Pct"] >= 75 and "previous" not in first
    assert {k.split(":")[1] for k in first["byKind"]} == {"Investor presentation", "Call transcript"}

    second = await DP.evaluate(store, "key", "", n=4, client=w)
    assert second["newQuestions"] == 0 and w.calls == 4 and second["previous"]["summary"] == first["summary"]
    async with store.pool.acquire() as conn:
        from finlit.mf import _meta
        frozen = (await _meta(conn, DP.TESTSET_KEY))["items"]
        assert len((await _meta(conn, DP.HISTORY_KEY))["runs"]) == 2
        gone = frozen[0]["link"]
        await conn.execute("DELETE FROM doc_passages WHERE link = $1", gone)              # a pruned document: its questions are replaced
    third = await DP.evaluate(store, "key", "", n=4, client=w)
    assert third["newQuestions"] >= 1 and third["questions"] <= 4
    async with store.pool.acquire() as conn:
        assert all(x["link"] != gone for x in (await _meta(conn, DP.TESTSET_KEY))["items"])


@pg
async def test_a_run_cut_short_says_how_far_it_got(store, monkeypatch):
    await _docs(store)
    monkeypatch.setattr(RR, "client_for", lambda key: Reader())
    await DP.evaluate(store, "key", "", n=4, client=Writer())
    res = await DP.evaluate(store, "key", "", n=4, client=Writer(), max_minutes=1e-9)
    assert res["tested"] == 0 and res["status"] == "partial" and res["stopped"].startswith("time: 0 of 4")


@pg
async def test_with_no_page_the_test_says_why(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_passages")
        await conn.execute("DELETE FROM mf_meta WHERE key = $1", DP.TESTSET_KEY)
    res = await DP.evaluate(store, "key", "", n=4, client=Writer())
    assert res["questions"] == 0 and "no page to test" in res["reason"]


def test_the_job_is_weekly_catches_up_once_and_stops_before_its_limit():
    j = next(x for x in build_jobs({}) if x.name == "doc-search-test")
    assert j.daily_at == (13, 10) and j.day_rule(date(2026, 12, 13)) and not j.day_rule(date(2026, 12, 14)) and j.catchup
    assert limit_policy(j).startswith("deadline") and float(j.args[j.args.index("--max-minutes") + 1]) < j.max_runtime_min
    worker.build_parser().parse_args(list(j.args))
