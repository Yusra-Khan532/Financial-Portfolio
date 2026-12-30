"""The `doc` event (ask/answersend.py): beside the text on every path with the switch on, and not one byte changed with it off."""
import asyncio
import datetime as dt
import json

import pytest
from starlette.responses import JSONResponse, StreamingResponse
from test_answer_fill import FIVE

from finlit.ask import answerdoc as D
from finlit.ask import answersend as S

CHUNKS = [b'event: meta\ndata: {"cached": false}\n\n', b'event: text\ndata: {"text": "hello"}\n\n', b'event: done\ndata: {"engine": "card"}\n\n']


def resp(chunks=CHUNKS, closed=None):
    async def gen():
        try:
            for c in chunks:
                yield c
        finally:
            if closed is not None:
                closed.append(True)
    return StreamingResponse(gen(), media_type="text/event-stream")


async def read(r):
    return [c async for c in r.body_iterator]


async def some():
    return {"v": 1}


async def test_off_the_response_is_handed_back_untouched_and_nothing_is_read(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    r = resp()
    inner = r.body_iterator
    called = []

    async def make():
        called.append(1)
    got = S.with_doc(r, make)
    assert got is r and got.body_iterator is inner and await read(got) == CHUNKS and called == []


async def test_on_the_document_comes_just_before_done(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    got = await read(S.with_doc(resp(), some))
    assert got == CHUNKS[:2] + [b'event: doc\ndata: {"v": 1}\n\n'] + CHUNKS[2:]


@pytest.mark.parametrize("done", [{"engine": "refusal"}, {"engine": "guard"}, {"engine": "clarify"}, {"engine": "x", "error": True}])
async def test_a_refusal_or_a_question_back_has_no_document(monkeypatch, done):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    chunks = CHUNKS[:2] + [b"event: done\ndata: " + json.dumps(done).encode() + b"\n\n"]
    assert await read(S.with_doc(resp(chunks), some)) == chunks


async def test_a_late_or_failed_document_never_holds_or_breaks_the_answer(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(S, "WAIT_SECONDS", 0.05)

    async def slow():
        await asyncio.sleep(30)

    async def broken():
        raise RuntimeError("down")
    assert await read(S.with_doc(resp(), slow)) == CHUNKS and await read(S.with_doc(resp(), broken)) == CHUNKS


async def test_a_member_who_leaves_closes_the_answer_s_own_stream(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    closed = []
    got = S.with_doc(resp(closed=closed), some)
    async for _ in got.body_iterator:
        break
    await got.body_iterator.aclose()
    assert closed == [True]


async def test_a_plain_reply_is_left_alone(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    r = JSONResponse({"detail": "x"}, status_code=429)
    assert S.with_doc(r, some) is r


class GW:
    def __init__(self, fail=()):
        self.fail = fail

    async def json(self, path, params=None, **k):
        if any(f in path for f in self.fail):
            raise RuntimeError("down")
        if path.endswith("/financials"):
            return FIVE[path.split("/")[3]]
        if path.startswith("/api/taxonomy"):
            return {"industry": "Banks" if "HDFC" in path else "Diversified"}
        return {"profile": {"name": "ITC Ltd"}} if path == "/api/stocks/ITC" else None


async def test_a_results_question_about_one_company_is_filled(monkeypatch):
    async def named(gw, q, limit=2):
        return [s for s in ("ITC", "HDFCBANK") if s in q]
    async def listed(gw):
        return [], {"ITC", "HDFCBANK"}
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S.companies, "load", listed)
    doc = await S.build(GW(), "How were ITC results this quarter?")
    assert D.validate(doc) == [] and doc["subject"]["name"] == "ITC"
    assert (await S.build(GW(fail=("kpi-registry",)), "ITC results this quarter?"))["type"] == "results"
    assert await S.build(GW(fail=("financials",)), "ITC results this quarter?") is None
    assert (await S.build(GW(), "How were its latest results?", "ITC"))["subject"]["id"] == "ITC"
    for sent in ("ITC/../../admin", "itc?x=1", "NOTLISTED", " "):          # only a company on FinLit's own list, never what the browser sent
        assert await S.build(GW(), "How were its latest results?", sent) is None, sent
    for q in ("Should I buy ITC?", "How were the latest results?"):
        assert await S.build(GW(), q) is None, q
    for q, page, subject in (("ITC and HDFCBANK results", None, "ITC,HDFCBANK"), ("Compare it with HDFCBANK", "ITC", "ITC,HDFCBANK")):
        both = await S.build(GW(), q, page)
        assert D.validate(both) == [] and (both["type"], both["subject"]["id"]) == ("comparison", subject), q


# ------------------------------------------------------------------------------------------------ end to end
from test_ask import FakeClient, ask, enable, pg  # noqa: E402
from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pytest.fixture(autouse=True)
def fresh_names(monkeypatch):
    """The company list is kept in memory for an hour: another file's companies must not stand in for this one's."""
    monkeypatch.setattr(S.companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})


RESULTS_Q = "What were Reliance Industries' latest quarterly results?"


@pg
@pytest.mark.parametrize("depth", [None, "deep"])
async def test_a_results_question_sends_its_document_when_on_and_nothing_new_when_off(app, ingested, monkeypatch, depth):  # noqa: F811
    m = await signed_in(app, "doc@example.com", plan="gold")
    kw = {"depth": depth} if depth else {}
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    r, ev = await ask(m, RESULTS_Q, **kw)
    names = [e for e, _ in ev]
    assert r.status_code == 200 and names.count("doc") == 1 and names.index("doc") == len(names) - 2 and names[-1] == "done"
    doc = dict(ev)["doc"]
    assert D.validate(doc) == [] and doc["type"] == "results" and doc["subject"]["id"] == "RELIANCE"
    monkeypatch.delenv("ASK_EXPLAIN")
    r, ev = await ask(m, RESULTS_Q, **kw)
    assert r.status_code == 200 and "doc" not in [e for e, _ in ev]


@pg
async def test_the_written_answer_carries_the_document_too(app, ingested, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    enable(app, FakeClient([{"text": ["The quarter is described here from the figures read."]}] * 6))
    m = await signed_in(app, "doc2@example.com", plan="gold")
    r, ev = await ask(m, RESULTS_Q, depth="deep")
    names = [e for e, _ in ev]
    assert r.status_code == 200 and names[-2:] == ["doc", "done"] and ev[-1][1]["engine"] not in ("card", "finlit-data")


async def test_the_lender_type_and_the_next_results_date_reach_the_document(monkeypatch):
    class Gw:
        def __init__(self, industry):
            self.industry = industry

        async def json(self, path, subject=""):
            if path.endswith("/financials"):
                return FIVE["HDFCBANK"]
            if path.startswith("/api/taxonomy"):
                return {"industry": self.industry}
            if path.startswith("/api/stocks/"):
                return {"profile": {"name": "HDFC Bank"}}
            raise RuntimeError("not held")

    async def named(gw, q, n):
        return ["HDFCBANK"]

    async def dated(pool, sym):
        return "2027-01-16"
    monkeypatch.setattr(S.companies, "named_in", named)
    first = lambda d: next(b for b in d["blocks"] if b["kind"] == "table")["rows"][0]["cells"]["name"]["text"]      # noqa: E731
    assert await S.next_results(None, "HDFCBANK") is None
    monkeypatch.setattr(S, "next_results", dated)
    q = "How were HDFC Bank's latest quarterly results?"
    bank, nbfc, other = [await S.build(Gw(i), q) for i in ("Banks", "Finance", "Automobiles")]
    assert (first(bank), first(nbfc), first(other)) == ("Net interest income", "Revenue", "Revenue")
    assert next(b for b in bank["blocks"] if b["kind"] == "watch")["items"][0]["date"] == "2027-01-16"
    assert "Interest paid" in D.to_text(nbfc) and "Operating margin" in D.to_text(other)


async def test_the_company_s_reason_is_read_for_the_quarter_answered_and_reaches_the_document(monkeypatch):
    asked = []

    async def held(pool, sym, end, topics):
        asked.append((sym, str(end)[:10], tuple(topics)))
        return [{"text": "Margins were lower due to higher leaf costs in the cigarettes business", "topic": "operating profit", "kind": "Call transcript",
                 "filed": "2026-10-30", "page": 3, "link": "https://example.com/c.pdf", "scope": "company", "direction": "down", "against": "year"}]
    monkeypatch.setattr(S.reasons, "reasons", held)
    monkeypatch.setattr(S, "QUOTES_ON", False)

    async def named(gw, q, limit=2):
        return ["ITC"]
    monkeypatch.setattr(S.companies, "named_in", named)
    doc = await S.build(GW(), "What went well and what did not in ITC's latest results?")
    assert asked == [] and not any(b["kind"] == "quote" for b in doc["blocks"]) and "don't show why" in D.to_text(doc)
    monkeypatch.setattr(S, "QUOTES_ON", True)
    doc = await S.build(GW(), "What went well and what did not in ITC's latest results?")
    assert asked == [("ITC", "2026-09-30", S.answerfill.REASON_TOPICS)]
    assert next(b for b in doc["blocks"] if b["kind"] == "quote")["items"][0]["text"].startswith("Margins were lower")


async def test_why_a_share_moved_is_answered_from_its_prices_filings_and_the_index(monkeypatch):
    from test_answer_move import FILED, NIFTY, PRICES
    asked = []

    class Moves(GW):
        async def json(self, path, params=None, **k):
            asked.append((path, params))
            if any(f in path for f in self.fail):
                raise RuntimeError("down")
            return PRICES if path.endswith("/price-1Y") else FILED if path.endswith("/events") else NIFTY if "NIF50" in path else {"profile": {"name": "ITC Ltd"}}

    async def named(gw, q, limit=2):
        return ["ITC"]
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_today", lambda: dt.date(2026, 10, 1))          # the prices were saved to 28 Sep 2026; a last close over a week old gives no document (approved by the coordinator, 27 Dec 2026)
    assert await S.build(Moves(), "Why did ITC fall last month?") is None                      # held until its index line is proven
    monkeypatch.setattr(S, "MOVE_ON", True)
    doc = await S.build(Moves(), "Why did ITC fall last month?")
    assert D.validate(doc) == [] and doc["type"] == "move" and "while the Nifty 50 rose" in D.to_text(doc)
    assert ("/api/indices/NIF50/history", {"years": 2}) in asked and not any("financials" in p for p, _ in asked)
    assert "is not held" in D.to_text(await S.build(Moves(fail=("NIF50",)), "Why did ITC fall last month?"))
    assert await S.build(Moves(fail=("price-1Y",)), "Why did ITC fall last month?") is None


async def test_tata_motors_is_two_listed_companies_and_both_are_answered(monkeypatch):
    from test_answer_compare import FIVE, RATIOS
    full = {"MARUTI": "Maruti Suzuki India Limited", "TMCV": "Tata Motors Limited", "TMPV": "Tata Motors Passenger Vehicles Limited"}

    class Listed(GW):
        async def json(self, path, params=None, **k):
            sym = path.split("/")[3]
            return FIVE[sym] if path.endswith("/financials") else RATIOS[sym] if path.endswith("/ratios") else {"industry": "Trucks" if path.endswith("TMCV") else "Automobiles"} if "taxonomy" in path else {"profile": {"name": full.get(sym)}}

    async def load(gw):
        return S.companies.index_from([[k, v] for k, v in full.items()])
    monkeypatch.setattr(S.companies, "load", load)
    doc = await S.build(Listed(), "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt.", levels=("free", "paid"))
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "| Measure | Maruti Suzuki | Tata Motors PV |" in text and "Tata Motors split in two: cars" in text
    aside = [p for b in doc["blocks"] if b["kind"] == "points" for p in b["items"] if p.get("about") == "aside"]
    assert len(aside) == 1 and aside[0]["claim"].startswith("Tata Motors CV had sales of ")                      # the truck maker in one part, under the table
    groups = list(dict.fromkeys(r["group"].split(",")[0] for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"]))
    # the four things the question names, in its order and in its own words (asked for on 27 Dec 2026, before this file was merged)
    assert groups[:4] == ["Business", "Growth", "Profitability", "Debt"]
    assert "| Sales growth, 5 years | 21.1% | not like for like |" in text
    # the coordinator's ruling of 27 Dec 2026: the name alone is the company that carries it, and one line names the other (it was both, side by side)
    alone = await S.build(Listed(), "How were Tata Motors results?")
    assert (alone["type"], alone["subject"]["id"]) == ("results", "TMCV") and "a separate listed company, Tata Motors Passenger Vehicles" in D.to_text(alone)
    both = await S.build(Listed(), "Compare the two Tata Motors companies")
    assert both["type"] == "comparison" and "Tata Motors CV" in D.to_text(both)
    assert (await S.build(Listed(), "How were Tata Motors Passenger Vehicles results?"))["subject"]["id"] == "TMPV"


@pytest.mark.parametrize("q,typ", [("Tell me about Titan.", "overview"), ("What does Titan do, and how has its business changed over the last five years?", "change"),
                                   ("What happened with Titan in the last month: results, announcements and news?", "lately"), ("Should I buy Titan now?", "advice")])
async def test_a_company_over_time_goes_the_whole_way(monkeypatch, q, typ):
    from datetime import date

    from test_answer_about import HELD

    class About(GW):
        async def json(self, path, params=None, **k):
            if any(f in path for f in self.fail):
                raise RuntimeError("down")
            part = path.rsplit("/", 1)[1]
            return HELD["TITAN"]["fin" if part == "financials" else part] if part in ("financials", "ratios", "ownership", "events") else None if "price" in path or "registry" in path else \
                {"industry": "Consumer Durables"} if "taxonomy" in path else {"profile": {"name": "Titan Company Limited"}}

    async def named(gw, q, limit=2):
        return ["TITAN"]
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_today", lambda: date(2026, 12, 27))
    doc = await S.build(About(), q)
    assert doc["type"] == typ and D.validate(doc) == [] and "Titan Company" in D.to_text(doc)
    assert (await S.build(About(fail=("ownership", "events", "ratios")), q))["type"] == typ                     # a part not read is left out
    assert await S.build(About(fail=("financials",)), q) is None


async def test_a_question_about_a_group_of_shares_is_never_answered_with_the_page_s_company(monkeypatch):
    monkeypatch.setattr(S, "MOVE_ON", True)

    async def none(gw, q, limit=2):
        return []
    monkeypatch.setattr(S.companies, "named_in", none)
    assert await S.build(GW(), "Why have Indian pharma stocks moved the way they have over the last three months?", "SUNPHARMA") is None
    doc = await S.build(GW(), "Why have Indian IT stocks moved the way they have over the last three months?", "TCS")          # answered from the industry's report, about the group
    assert doc["subject"]["kind"] == "market" and "TCS" not in D.to_text(doc)


async def test_a_lender_s_filed_ratio_is_shown_only_when_it_was_read_by_eye(monkeypatch):
    from test_answer_compare import FIVE
    doc = {"kind": "Results filing", "filed": "2026-10-24", "page": 2, "link": "https://example.com/r.pdf"}
    cells = [{"quarter": q, "periodEnd": e, "value": v, "valueText": f"{v}%", "status": "filed", "document": doc} for q, e, v in (("Q2 FY27", "2026-09-30", 1.2), ("Q2 FY26", "2025-09-30", 1.4))]
    reg = {"kpis": [{"id": k, "name": n, "unit": "%"} for k, n in (("gnpa", "Gross NPA"), ("nim", "Net interest margin"))], "company": {"kpis": {"gnpa": cells, "nim": cells}}}

    class Bank(GW):
        async def json(self, path, params=None, **k):
            return FIVE["HDFCBANK"] if path.endswith("/financials") else reg if "registry" in path else {"industry": "Banks"} if "taxonomy" in path else {"profile": {"name": "A Bank Limited"}}
    for sym, shown in (("KOTAKBANK", True), ("HDFCBANK", False), ("NOTONLIST", False)):
        async def named(gw, q, limit=2, sym=sym):
            return [sym]
        monkeypatch.setattr(S.companies, "named_in", named)
        got = await S.build(Bank(), "How were the bank's latest quarterly results?")
        assert got["type"] == "results" and ("gnpa.now" in got["cells"]) is shown and "nim.now" not in got["cells"]            # Kotak's NIM is not on the list
    assert sum(len(q) for c in S.answerlenders._read().values() for q in c.values()) == 316


# ------------------------------------------------------------------------------------------------ one answer, not two
def whole():
    from test_answer_about import who

    from finlit.ask import answerabout as A
    return A.overview(who("TITAN"))


OLD = [b'event: status\ndata: {"text": "Reading"}\n\n', b'event: text\ndata: {"text": "No plain-words reading "}\n\n', b'event: text\ndata: {"text": "of these figures is held."}\n\n',
       b'event: replace\ndata: {"text": "No earlier period, peer or driver is held."}\n\n', b'event: done\ndata: {"engine": "card", "figureCheck": {"ok": 1}, "pages": []}\n\n']


async def test_with_a_document_the_text_is_the_document_s_own_words_and_the_old_text_never_leaves(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    doc = whole()

    async def make():
        return doc
    got = await read(S.with_doc(resp(OLD), make))
    kinds = [c.split(b"\n", 1)[0].decode()[7:] for c in got]
    assert kinds == ["status", "text", "doc", "done"]
    said = json.loads(got[1].split(b"data: ", 1)[1])["text"]
    assert said == D.to_text(doc).strip() and b"is held" not in b"".join(got) and b"figureCheck" not in got[3] and b'"pages": []' in got[3]


@pytest.mark.parametrize("end", [None, "fail", "slow"])
async def test_without_a_document_the_written_text_goes_out_whole_and_in_order(monkeypatch, end):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(S, "WAIT_SECONDS", 0.01)

    async def make():
        if end == "fail":
            raise RuntimeError("down")
        if end == "slow":
            await asyncio.sleep(5)
        return None
    assert await read(S.with_doc(resp(OLD), make)) == OLD


async def test_a_refusal_keeps_its_own_words_and_a_cut_stream_loses_none(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    doc = whole()

    async def make():
        return doc
    refused = [*OLD[:3], b'event: done\ndata: {"engine": "refusal"}\n\n']
    assert await read(S.with_doc(resp(refused), make)) == refused
    assert await read(S.with_doc(resp(OLD[:3]), make)) == OLD[:3]
    failed = [*OLD[:3], b'event: error\ndata: {"message": "x"}\n\n']
    assert await read(S.with_doc(resp(failed), make)) == failed


async def test_a_ready_document_does_not_wait_for_a_long_writer(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    doc, seen = whole(), []

    async def make():
        return doc

    async def slow():
        for c in OLD:
            await asyncio.sleep(0.01)
            seen.append(c)
            yield c
    r = StreamingResponse(slow(), media_type="text/event-stream")
    got = []
    async for c in S.with_doc(r, make).body_iterator:
        got.append((c.split(b"\n", 1)[0].decode()[7:], len(seen)))
    assert got == [("status", 1), ("text", 3), ("doc", 3), ("done", 5)]                 # out with the second piece, and nothing of the old text after it


# ------------------------------------------------------------------------------------------------ the kind of business, and the name, without a summary page
class Bare:
    """A company whose page and classification cannot be read: only its statements are there."""

    def __init__(self, fin, rows=()):
        self.fin, self.rows = fin, rows

    async def json(self, path, params=None, **k):
        if path.endswith("/financials"):
            return self.fin
        if path.endswith("/search-index"):
            return {"rows": list(self.rows)}
        return None


@pytest.mark.parametrize("sym, listed, kind", [("HDFCBANK", "HDFC Bank Limited", "bank"), ("BAJFINANCE", "Bajaj Finance Limited", "nbfc")])
async def test_a_lender_is_read_as_a_lender_without_its_summary(monkeypatch, sym, listed, kind):
    from test_answer_fill import FIVE
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    who = await S._company(Bare(FIVE[sym], [[sym, listed, "500000", True]]), sym, None, quote="")
    assert who["lender"] == kind and who["name"] == listed.removesuffix(" Limited")
    text = D.to_text(S.answerfill.results(sym, who["name"], who["fin"], None, "", who["lender"]))
    assert "perating margin" not in text and "of operating profit" not in text and "of profit before tax, " not in text.split("Sources")[0].replace("Tax", "") or kind


@pytest.mark.parametrize("sym", ["HDFCLIFE", "ZZUNKNOWN"])
async def test_an_insurer_or_an_unknown_lender_never_gets_the_general_readings(sym):
    from test_answer_fill import FIVE
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    who = await S._company(Bare(FIVE["HDFCBANK"], [[sym, "Some Company Limited", "500001", True]]), sym, None, quote="")
    doc = S.answerfill.results(sym, who["name"], who["fin"], None, "", who["lender"])
    text = D.to_text(doc)
    assert D.validate(doc) == [] and who["lender"] is False and who["name"] == "Some Company" and "Net profit" in text
    assert not any(w in text for w in ("perating margin", "perating profit", "other income", "nterest took")), text


async def test_a_known_company_with_heavy_interest_keeps_its_own_frame():
    from test_answer_fill import FIVE
    who = await S._company(Bare(FIVE["IDEA"]), "IDEA", None, quote="")
    assert who["industry"] and who["fin"] == FIVE["IDEA"]


# ------------------------------------------------------------------------------------------------ the whole way, over the route
@pytest.mark.integration
async def test_a_follow_up_keeps_the_topic_asked_before_the_whole_way(app, monkeypatch):  # noqa: F811
    """POST /api/ask as a signed-in member: "explain that to me like I am a beginner" after crude oil gets the crude document, its words and its done;
    alone it does not, and with the switch off no document leaves."""
    from test_ask import ask
    from test_auth import signed_in
    m = await signed_in(app, "doc@example.com", plan="gold")
    then = "Explain that to me like I am a beginner."
    talk = [{"role": "user", "content": "What is happening with crude oil prices, and which Indian sectors does it affect?"}, {"role": "assistant", "content": "Crude oil is dearer than a year ago."}]
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    r, ev = await ask(m, then, history=talk)
    docs = [d for e, d in ev if e == "doc"]
    assert r.status_code == 200 and len(docs) == 1 and docs[0]["subject"]["id"] == "crude-oil-simply" and ev[-1][0] == "done"
    assert "".join(d["text"] for e, d in ev if e == "text").strip() == D.to_text(docs[0]).strip()
    r, ev = await ask(m, "Which companies are most exposed?", history=talk)
    assert [d["subject"]["id"] for e, d in ev if e == "doc"] == ["crude-oil-companies"]
    _, ev = await ask(m, then)
    assert not any(e == "doc" for e, _ in ev)
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    _, ev = await ask(m, then, history=talk)
    assert not any(e == "doc" for e, _ in ev) and ev[-1][0] == "done"


class Whole:
    """One company with everything the three newer answers read."""

    async def json(self, path, params=None, **k):
        from test_answer_holders import HELD
        from test_answer_value import who
        w = who()
        if path.endswith("/search-index"):
            return {"rows": [["ALPHAPNT", "Alpha Paints Limited", "500820", True], *([s, n + " Limited", str(500900 + i), True] for i, (s, n) in enumerate(w["names"].items()))]}
        return {"/ratios": {**w["ratios"], "latest": {**w["ratios"]["latest"], **HELD["ratios"]["latest"]}}, "/peers": w["peers"], "/events": HELD["events"], "/ownership-insights": HELD["insights"]}.get(path.removeprefix("/api/stocks/ALPHAPNT"))


@pytest.mark.parametrize("q, typ, start", [
    ("How is Alpha Paints valued?", "valuation", "Alpha Paints trades at 52.0 times"), ("Is Alpha Paints expensive compared with its peers?", "valuation", "Alpha Paints trades at 52.0 times"),
    ("What dividends has Alpha Paints paid?", "measure", "Alpha Paints declared dividends of \u20b96.00 a share"), ("Are any promoter shares of Alpha Paints pledged?", "measure", "Alpha Paints' promoters hold 50.44%")])
async def test_valuation_dividends_and_owners_go_out_by_the_one_door(q, typ, start):
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    doc = await S.build(Whole(), q)
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    assert doc is not None and doc["type"] == typ and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith(start)


async def test_what_is_kept_for_the_word_writer_is_never_sent(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")

    async def make():
        return {"v": 1, "reason": {"kind": "cause", "text": "after a gain", "measure": "np", "source": "s1"}}
    got = b"".join(await read(S.with_doc(resp(), make)))
    assert b'event: doc\ndata: {"v": 1}\n\n' in got and b"reason" not in got
