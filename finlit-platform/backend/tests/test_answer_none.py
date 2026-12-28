"""What a company question gets when FinLit doesn't hold its answer (ask/answernone.py), and when it takes the old text's place (answersend.with_doc).
The company run of 28 Dec 2026: "FinLit didn't find a figure that answers 'fiis mutual funds buying selling stock'" over a table nobody asked for."""
import asyncio
import json

import pytest
from fastapi.responses import StreamingResponse

from finlit.ask import answerdoc as D
from finlit.ask import answerholders as H
from finlit.ask import answernone as N
from finlit.ask import answersend as S
from finlit.mcp.gateway import ToolError

ASKS = [("What is the implied volatility of Infosys options before results?", {}, "This answer doesn't have the implied volatility of Titan Company's options."),          # the option chain holds it for the F&O stocks
        ("Did Titan beat or miss estimates this quarter?", {}, "FinLit doesn't hold analysts' estimates for Titan Company. So it can't say whether its results came in above or below them."),
        ("What are Titan's carbon emissions (Scope 1, 2 and 3), and are they falling?", {}, "This answer doesn't have Titan Company's carbon emissions."),          # kpireg/esg.py holds the companies read
        ("What is the promoter holding, and how much of it is pledged?", {"/api/stocks/TITAN/ownership": "none", "/api/stocks/TITAN/ownership-insights": "none"}, "FinLit doesn't hold Titan Company's promoter holding and pledge."),
        ("What is the promoter holding, and how much of it is pledged?", {"/api/stocks/TITAN/ownership": "broke"}, "FinLit couldn't read Titan Company's promoter holding and pledge just now."),
        ("Which mutual funds hold the most of this stock?", {"funds": "none"}, "FinLit doesn't hold which mutual funds hold Titan Company."),
        ("Have FIIs or mutual funds been buying or selling this stock?", {"/api/stocks/TITAN/ownership": "none"}, "FinLit doesn't hold what foreign investors and mutual funds have done with Titan Company's shares."),
        ("How volatile is the stock (beta, 52-week range) compared with the market?", {"/api/stocks/TITAN/stats": "none"}, "FinLit doesn't hold Titan Company's beta and 52-week range."),
        ("What is the bank's CASA ratio, and why does it matter?", {"kpi": "none"}, "FinLit doesn't hold Titan Company's CASA ratio."),
        ("What is the bank's CASA ratio, and why does it matter?", {"kpi": "broke"}, "FinLit couldn't read Titan Company's CASA ratio just now."),
        ("How much capital does the bank hold above the minimum (CRAR, CET1)?", {"kpi": "none"}, "FinLit doesn't hold Titan Company's capital ratios (CRAR and CET1). So it can't say how far they stand above the minimum."),
        ("What is the bank's credit cost trend?", {"kpi": "none"}, "FinLit doesn't hold Titan Company's credit cost."),
        ("What was the colour of the chairman's tie?", {}, "FinLit's data on Titan Company doesn't answer this question.")]


@pytest.mark.parametrize("q,reads,line", ASKS)
def test_the_subject_is_named_and_the_question_is_not_quoted_back(q, reads, line):
    doc = S._sent(N.nothing("TITAN", "Titan Company", q, reads), "x")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and doc["blocks"][0]["text"].startswith(line)
    assert not N.said_so(text) and q not in text and "\u20b9" not in text and not any(b["kind"] == "table" for b in doc["blocks"])
    assert not any(w in text for w in ("are they falling?", "{x"))


@pytest.mark.parametrize("q,read,what", [
    ("What are Titan's carbon emissions?", "emissions", "Titan Company's carbon emissions"), ("What does it earn on each tonne, per tonne of steel?", "kpi", "Titan Company's figures for each tonne sold"),
    ("What is its realisation?", "kpi", "Titan Company's figures for each tonne sold"), ("What is the put-call ratio?", "options", "option and futures prices for Titan Company"),
    ("What is the implied volatility?", "options", "the implied volatility of Titan Company's options"), ("What is its market share?", "share", "Titan Company's market share")])
def test_what_finlit_holds_for_some_companies_is_not_said_to_be_missing_until_looked_for(q, read, what):
    first = lambda reads: N.nothing("TITAN", "Titan Company", q, reads)["blocks"][0]["text"]          # noqa: E731
    for reads in ({}, {"documents": "none"}, {read: "held"}, {read: "none", f"{read}:realisation": "held"} if read == "kpi" else {}):
        assert first(reads).startswith(f"This answer doesn't have {what}."), reads
    assert first({read: "none"}).startswith(f"FinLit doesn't hold {what}.") and first({read: "broke"}).startswith(f"FinLit couldn't read {what} just now.")


def test_only_estimates_are_held_nowhere():
    assert {s.what for s in N.SUBJECTS if not s.reads} == {"analysts' estimates for {x}", "analysts' estimates or ratings for {x}"}


def test_not_held_is_said_only_of_what_was_looked_for():
    """A figure that is held, or was never looked for, is not said to be missing from FinLit."""
    q = "What is the bank's CASA ratio, and why does it matter?"
    for reads in ({}, {"kpi": "none", "kpi:casa": "held"}, {"/api/stocks/TITAN/events": "broke"}):
        first = N.nothing("TITAN", "Titan Company", q, reads)["blocks"][0]["text"]
        assert first == "This answer doesn't have Titan Company's CASA ratio. Its page on FinLit shows what is held."


async def test_a_kpi_block_without_the_measure_is_looked_for_and_none(monkeypatch):
    from finlit.kpireg import service as KS

    class Pool:
        def acquire(self):
            return self

        async def __aenter__(self):
            return None

        async def __aexit__(self, *a):
            return False
    held = {}

    async def table(conn, sym):
        return {"company": {"kpis": {"gnpa": [{"value": 1.2}], "casa": []}}}
    monkeypatch.setattr(KS, "company_table", table)
    token = S.READS.set(held)
    try:
        await S._kpi_block(Pool(), "HDFCBANK")
    finally:
        S.READS.reset(token)
    assert held == {"kpi": "none", "kpi:gnpa": "held"}
    assert N.nothing("HDFCBANK", "HDFC Bank", "What is the bank's CASA ratio?", held)["blocks"][0]["text"] == "FinLit doesn't hold HDFC Bank's CASA ratio."


def test_a_measure_s_meaning_comes_from_the_glossary():
    text = D.to_text(N.nothing("HDFCBANK", "HDFC Bank", "What is the bank's CASA ratio, and why does it matter?", {"kpi": "none"}))
    assert "a high CASA lowers funding costs" in text and "FinLit Glossary: CASA ratio" in text


@pytest.mark.parametrize("text,old", [("FinLit didn't find a figure that answers \"x\" for Y", True), ("FinLit does not hold a figure that answers this directly on \"x\"; nothing is guessed.", True),
                                      ("FinLit hasn't checked that claim: this answer can't check are they.", True), ("FinLit does not keep analysts' estimates for INFY", False),
                                      ("Titan's net profit rose 113.7%.", False), ("", False)])
def test_which_old_texts_it_replaces(text, old):
    assert N.said_so(text) is old


def test_the_pattern_itself_stands_in_for_the_ownership_record():
    own = {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "series": {"promoters": [52.9] * 5, "fii": [16.11, 15.55, 15.65, 15.38, 16.37], "dii": [14.16, 15.0, 15.04, 15.34, 14.42], "public": [16.8, 16.5, 16.4, 16.4, 16.3]}}
    who = {"symbol": "TITAN", "name": "Titan Company", "insights": H.from_series(own)}
    doc = S._sent(H.holders(who, "What is the promoter holding, and how much of it is pledged?"), "x")
    first = D.said(doc["blocks"][0]["text"], doc["cells"])
    assert first == "Titan Company's promoters hold 52.90% of its shares, the same as a year earlier. FinLit doesn't hold how much of that is pledged." and "16.37%" in D.to_text(doc)
    who["insights"] = H.from_series(own, broke=True)
    assert "couldn't read how much of that is pledged just now" in D.to_text(H.holders(who, "pledged?"))
    assert H.from_series(None) is None and H.from_series({"periods": [], "series": {}}) is None
    short = H.from_series({"periods": ["Jun 2026", "Sep 2026"], "series": {"promoters": [50.0, 51.0], "fii": [10.0]}})
    assert short["facts"]["compared_with"] == "" and short["table"] == [{"key": "promoters", "now": 51.0, "change_1y": None}]          # no year before; a line that does not line up is left out


# ------------------------------------------------------------------------------------------------ in the stream
OLD = "FinLit does not hold a figure that answers this directly on \"x\"; nothing is guessed."


def ev(kind, **data):
    return f"event: {kind}\ndata: {json.dumps(data)}\n\n".encode()


def resp(chunks, wait=0.0):
    async def body():
        for c in chunks:
            await asyncio.sleep(wait)                      # the document's task has ended with none before the text comes
            yield c
    return StreamingResponse(body(), media_type="text/event-stream")


async def none():
    return None


async def honest():
    return N.nothing("TITAN", "Titan Company", "What is the implied volatility of Titan options?")


async def run(chunks, wait=0.0, instead=honest):
    return [c if isinstance(c, bytes) else c.encode() async for c in S.with_doc(resp(chunks, wait), none, instead).body_iterator]


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(S.explainswitch, "on", lambda: True)


@pytest.mark.parametrize("wait", [0.0, 0.01])
async def test_the_old_text_never_reaches_the_reader(wait):
    got = b"".join(await run([ev("meta"), ev("text", text=OLD), ev("done", engine="finlit-data")], wait)).decode()
    assert "nothing is guessed" not in got and "event: doc" in got and "This answer doesn't have the implied volatility" in got and got.count("event: done") == 1


@pytest.mark.parametrize("wait", [0.0, 0.01])
async def test_a_written_answer_is_never_replaced_nor_held(wait):
    chunks = [ev("text", text="Titan's options "), ev("text", text="are priced on "), ev("text", text=OLD), ev("done", engine="written")]
    assert await run(chunks, wait) == chunks
    chunks = [ev("text", text=OLD), ev("text", text=" And more."), ev("done", engine="written")]
    assert await run(chunks, wait) == chunks


@pytest.mark.parametrize("wait", [0.0, 0.01])
async def test_every_other_reply_goes_out_as_it_was_written(wait):
    for chunks in ([ev("text", text="Titan's net profit rose 113.7%."), ev("done", engine="finlit-data")], [ev("text", text=OLD), ev("done", engine="finlit-data", refusal=True)],
                   [ev("text", text=OLD), ev("error", detail="x")], [ev("text", text=OLD)]):
        assert await run(chunks, wait) == chunks

    async def broken():
        raise RuntimeError("no")
    chunks = [ev("text", text=OLD), ev("done", engine="finlit-data")]
    assert await run(chunks, wait, broken) == chunks and await run(chunks, wait, none) == chunks and await run(chunks, wait, None) == chunks


async def test_which_questions_get_it(monkeypatch):
    async def load(gw):
        return [], {"TITAN", "ITC"}

    async def named(gw, q, limit=2):
        return [s for s in ("TITAN", "ITC") if s.title() in q or s in q][:limit]

    async def listed(gw, s):
        return {"TITAN": "Titan Company Ltd"}.get(s, s)
    monkeypatch.setattr(S.companies, "load", load)
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_listed", listed)
    first = lambda d: d and d["blocks"][0]["text"]          # noqa: E731
    assert "Titan Company's beta" in first(await S.honest(None, "How volatile is the stock (beta, 52-week range) compared with the market?", "titan", {"/api/stocks/TITAN/stats": "none"}))
    assert "Titan Company's carbon emissions" in first(await S.honest(None, "What are Titan's carbon emissions?", None))
    assert await S.honest(None, "What is inflation in India now?", "TITAN") is None          # a field question on a company's page: not the page's
    assert await S.honest(None, "Compare Titan and ITC on emissions", None) is None and await S.honest(None, "What is implied volatility?", None) is None
    assert await S.honest(None, "What is the bank's CASA ratio?", "<script>") is None


async def test_what_became_of_a_read_is_kept():
    class GW:
        async def json(self, path, params=None, **k):
            if path == "/a":
                return {"x": 1}
            raise ToolError({"/b": "That was not found in FinLit's data.", "/c": "The data service took too long to answer.", "/d": "This is part of a paid FinLit plan on the website. It is not included in this member's plan."}[path])
    held = {}
    token = S.READS.set(held)
    try:
        for p in ("/a", "/b", "/c", "/d"):
            await S._read(GW(), p, "That")
    finally:
        S.READS.reset(token)
    assert held == {"/a": "held", "/b": "none", "/c": "broke", "/d": "none"}
    assert await S._read(GW(), "/c", "That") is None          # no record is kept outside an answer
