"""Task #866 (never a dead end, answers that are about the question): with no model, a question that names one industry with a FinLit Learn doc
and no company reads that doc's own pieces first (the Learn search narrowed to the doc), so "Which fertilizer companies grew fastest?" is answered
from the Fertilizers & Agrochemicals doc, never from the NBFC, Healthcare and Retail pieces the open search ranked first (the launch smoke set's
probe, 22 Dec 2026). With nothing in that doc, or a company named, the open search is used as before."""
import json

import pytest

from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401

from finlit.ask import ladder


class GW:
    def __init__(self, by_id=None, open_=None):
        self.calls, self.by_id, self.open_ = [], by_id or [], open_ or []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        return {"pieces": self.by_id if (params or {}).get("id") else self.open_}


FERT = [{"doc": "Fertilizers & Agrochemicals", "heading": "Key highlights", "text": "Fertilizer makers' revenue rose 12.0% in Jul–Sep 2026.",
         "cite": "FinLit Learn: Fertilizers & Agrochemicals › Key highlights · 21 Dec 2026"}]
NBFC = [{"doc": "Non Banking Financial Company (NBFC)", "heading": "Who grew fastest", "text": "Bajaj Finance grew loans 26%.",
         "cite": "FinLit Learn: NBFC › Who grew fastest · 21 Dec 2026"}]


def _learn(reads):
    [(name, args, text)] = [r for r in reads if r[0] == "search_documents"]
    return json.loads(text)["data"]["learn"]


async def test_a_question_naming_one_industry_reads_that_doc_first():
    gw = GW(by_id=FERT, open_=NBFC)
    reads = await ladder._quick_reads(gw, "Which fertilizer companies grew fastest?", [], until=__import__("time").monotonic() + 5)
    assert [p["doc"] for p in _learn(reads)] == ["Fertilizers & Agrochemicals"]
    assert gw.calls[0][1]["id"] == "/learn/sectors/chemicals/fertilizers-agrochemicals"


async def test_with_nothing_in_that_doc_or_a_company_named_the_open_search_is_used():
    gw = GW(by_id=[], open_=NBFC)
    reads = await ladder._quick_reads(gw, "Which fertilizer companies grew fastest?", [], until=__import__("time").monotonic() + 5)
    assert [p["doc"] for p in _learn(reads)] == ["Non Banking Financial Company (NBFC)"]          # the doc had nothing: the open search
    named = GW(by_id=FERT, open_=NBFC)
    await ladder._quick_reads(named, "How did Chambal Fertilisers do in the fertilizer industry?", ["CHAMBLFERT"],
                              until=__import__("time").monotonic() + 5)
    assert all("id" not in p for path, p in named.calls if path == "/api/learn/pieces")          # a company named: its pieces, as before


@pytest.mark.parametrize("q", ["What is P/E?", "How are banks and insurers doing?"])            # no industry, or two: as before
async def test_no_industry_or_two_keeps_the_open_search(q):
    gw = GW(by_id=FERT, open_=NBFC)
    await ladder._quick_reads(gw, q, [], until=__import__("time").monotonic() + 5)
    assert all("id" not in p for path, p in gw.calls if path == "/api/learn/pieces")


class Open:
    async def hit(self, *a, **k):
        return True, 0


@pytest.mark.integration
async def test_the_fertilizer_question_is_answered_from_the_fertilizers_doc_end_to_end(app, monkeypatch):
    from finlit.ask import check, smoke
    from test_auth import make_admin
    await make_admin(app, "industry-doc-866@example.com")
    monkeypatch.setattr(smoke, "rows", lambda: [{"id": "F", "question": "Which fertilizer companies grew fastest?", "wants": "any",
                                                 "mentions": ["fertili"]}])
    seen = []
    real = check.read_stream

    async def keep(resp):
        g = await real(resp)
        seen.append(g)
        return g
    monkeypatch.setattr(check, "read_stream", keep)
    res = await smoke.run(app.state.settings, app.state.store, limiter=Open())
    docs = [x.split("(FinLit Learn: ")[1].split(" ›")[0] for x in seen[0]["text"].splitlines() if "(FinLit Learn: " in x]
    assert res["passed"] == 1 and docs and set(docs) == {"Fertilizers & Agrochemicals"}, (res, docs)


@pytest.mark.parametrize("q", [
    "What is the neutral interest rate, and where do central banks think it is?",      # h2h CBK-10: a central bank is not the Banks industry
    "What did the Reserve Bank of India say?", "When does the Bank of England meet?", "What does the World Bank expect for India?",
    "How does a Fed rate cut affect the rupee?", "What did the ECB decide?", "What is the People's Bank of China doing?",
])
def test_a_central_bank_is_not_the_banks_industry(q):
    assert ladder.industry_doc(q) is None


def test_a_question_on_banks_beside_a_central_bank_still_reads_the_banks_doc():
    assert ladder.industry_doc("How does the RBI rate hike affect bank margins?") == "/learn/sectors/financial-services/banks"
    assert ladder.industry_doc("How do central bank rate cuts affect banks' net interest margins?") == "/learn/sectors/financial-services/banks"
