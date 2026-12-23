"""AI-CONTENT (23 Dec 2026, h2h M6-14): with no model, a question that names one industry reads that industry's doc first (task #866), unless
FinLit Learn holds an answer written for this very question: a concept doc's FAQ whose heading is the member's question, word for word. The
USFDA question names pharma, and the Pharmaceuticals doc's pieces (none on warning letters) hid B65's answer; the fertilizer case of #866,
whose open search ranks an NBFC piece on other words, still reads the Fertilizers doc."""
import json
import time

from finlit.ask import ladder

Q = "Which Indian pharma companies received USFDA warning letters or import alerts in 2026?"
PHARMA = [{"doc": "Pharmaceuticals", "heading": "Key highlights", "text": "Pharma makers' revenue rose 9% in Jul-Sep 2026.",
           "cite": "FinLit Learn: Pharmaceuticals › Key highlights · 18 Dec 2026"}]
B65 = [{"doc": "USFDA warning letters and import alerts: Indian drug makers in 2026", "heading": Q,
        "text": "In 2026 the USFDA issued 19 drug-manufacturing warning letters to sites in India up to 23 November.",
        "cite": "FinLit Learn: USFDA warning letters and import alerts › Questions people ask · 23 Dec 2026"}]
NBFC = [{"doc": "Non Banking Financial Company (NBFC)", "heading": "Who grew fastest", "text": "Bajaj Finance grew loans 26%."}]
FERT = [{"doc": "Fertilizers & Agrochemicals", "heading": "Key highlights", "text": "Fertilizer makers' revenue rose 12.0% in Jul–Sep 2026."}]


class GW:
    def __init__(self, by_id, open_):
        self.calls, self.by_id, self.open_ = [], by_id, open_

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        return {"pieces": self.by_id if (params or {}).get("id") else self.open_}


def _learn(reads):
    [(name, args, text)] = [r for r in reads if r[0] == "search_documents"]
    return [p["doc"] for p in json.loads(text)["data"]["learn"]]


async def test_an_answer_written_for_the_question_comes_before_the_industry_doc():
    assert ladder.industry_doc(Q) == "/learn/sectors/healthcare/pharmaceuticals-biotechnology"
    gw = GW(PHARMA, B65)
    reads = await ladder._quick_reads(gw, Q, [], until=time.monotonic() + 5)
    assert _learn(reads) == [B65[0]["doc"]]
    assert gw.calls[0][1].get("id")                    # the industry doc is still read first


async def test_without_such_an_answer_the_industry_doc_stays_first():
    gw = GW(FERT, NBFC)
    reads = await ladder._quick_reads(gw, "Which fertilizer companies grew fastest?", [], until=time.monotonic() + 5)
    assert _learn(reads) == ["Fertilizers & Agrochemicals"]


def test_written_for_means_the_question_word_for_word():
    assert ladder.written_for({"heading": Q}, Q) and ladder.written_for({"heading": "  " + Q.upper().rstrip("?")}, Q)
    assert not ladder.written_for({"heading": "Who grew fastest"}, "Which fertilizer companies grew fastest?")
    assert not ladder.written_for({"heading": ""}, "") and not ladder.written_for("x", Q)
