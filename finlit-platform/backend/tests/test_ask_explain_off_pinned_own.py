"""The coordinator's condition for the answer train (24 Dec 2026): with ASK_EXPLAIN off, what a member sees is byte-identical to main. Three
no-model replies captured from main 965d898ba (tests/fixtures/explain_off_golden.json): a have reply on a figure question, a have reply on
a meaning question (the two #2611 changes), and a Learn data answer from a doc that has drivers and watch sections (the #2613 read). With the
switch off each is the same text, to the byte, and the doc is never read for its blocks."""
import json
from pathlib import Path

import pytest

from finlit.ask import explain, ladder

# the "data" case lost its no-model intro line on 27 Dec 2026 by the coordinator's ruling (the owner's 35 answers); nothing else moved
GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "explain_off_golden.json").read_text(encoding="utf-8"))["cases"]
CEMENT = "/learn/sectors/construction-materials/cement-cement-products"
PIECE = {"doc": "Cement & Cement Products", "heading": "Key highlights", "section": "Key highlights", "as_of": "2026-12-18",
         "text": "41 listed cement companies are worth ₹4,21,000 Cr; cement demand grew 6% in the quarter.",
         "cite": "FinLit Learn: Cement & Cement Products › Key highlights · 18 Dec 2026", "link": CEMENT + "?view=full#key"}


class GW:
    def __init__(self, pieces):
        self.pieces, self.calls = pieces, []

    async def json(self, path, params=None, **k):
        self.calls.append(path)
        if path == "/api/learn/pieces":
            return {"pieces": self.pieces}
        if path == "/api/learn/ai":
            return {"found": True, "doc": "Cement & Cement Products", "as_of": "2026-12-18", "sections": [
                {"key": "drivers", "section": "What moves the industry", "answer_line": "Housing and road building drive demand.", "link": CEMENT + "#drivers"},
                {"key": "watch", "section": "What to watch next", "answer_line": "The core sector data on 31 Dec 2026.", "link": CEMENT + "#watch"}]}
        return {}


@pytest.mark.parametrize("name", sorted(GOLDEN))
async def test_switch_off_the_reply_is_byte_identical_to_main(name, monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    case = GOLDEN[name]
    gw = GW([PIECE] if name == "data" else [])
    got = await ladder.no_model(gw, case["q"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == case["rung"] and got["text"] == case["text"]
    assert gw.calls.count("/api/learn/ai") <= 1                                   # main's own section read only: no read for the blocks


async def test_switch_off_a_bare_company_card_reply_is_byte_identical_to_main(monkeypatch):
    # B7's one-company default (OWN-AI's review, 26 Dec 2026): the reply that would be one company's card alone, captured from main before the
    # hook; with the switch off the hook reads nothing and the reply is the same text, to the byte
    from finlit.ask import explainswitch
    from test_ask_771 import CARD
    monkeypatch.delenv(explain.ENV, raising=False)
    explainswitch._request.set(False)
    case = json.loads((Path(__file__).parent / "fixtures" / "explain_off_golden.json").read_text(encoding="utf-8"))["bare_card"]
    got = await ladder.no_model(None, case["q"], named=["TCS"], reads=[("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))],
                                read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    explainswitch._request.set(None)
    assert got["rung"] == case["rung"] and got["text"] == case["text"] and "level" not in got
