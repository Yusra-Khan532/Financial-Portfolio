"""The upgrade plan's target "0 wrong or mixed-basis figures" (task #762 B4 with task #867 point 5): every profit and EPS figure of an answer names
its statement basis (standalone or consolidated) and every P/E figure its period; the figure check counts the lines that do not, and with the
switch on, one line says the basis when everything FinLit read was one basis (ask/figcheck.basis_gaps, read_basis, say_basis)."""
import json

from finlit.ask import api as ask_api, figcheck


# ------------------------------------------------------------------------------------------------------------------ the check (pure)
def test_a_profit_or_eps_line_needs_its_basis_and_a_pe_line_its_period():
    text = ("HDFC Bank's latest quarter:\n"
            "- Net profit was ₹19,510 Cr in Jul–Sep 2026\n"                     # line 1: no basis
            "- Consolidated net profit was ₹20,700 Cr\n"                       # line 2: said
            "- P/E 18.4x\n"                                                    # line 3: no period
            "- P/E 18.4x (TTM)\n"                                              # line 4: said
            "- EPS ₹25.6 on a standalone basis\n"                              # line 5: said
            "- Deposits grew 15.1%")                                           # line 6: neither measure
    assert figcheck.basis_gaps(text) == {"profit": [1], "pe": [3]}


def test_a_table_header_a_heading_or_one_line_for_all_says_the_basis():
    table = "| Bank | Net profit (₹ Cr, consolidated) | P/E (TTM) |\n|---|---|---|\n| HDFC Bank | 20,700 | 18.4x |\n| ICICI Bank | 12,768 | 19.0x |"
    assert figcheck.basis_gaps(table) == {"profit": [], "pe": []}
    head = "**Standalone results, Q2 FY27**\n- Net profit ₹19,510 Cr\n- EPS ₹25.6"
    assert figcheck.basis_gaps(head) == {"profit": [], "pe": []}
    every = "- Net profit ₹19,510 Cr\n- EPS ₹25.6\n\nAll figures above are standalone."
    assert figcheck.basis_gaps(every)["profit"] == []
    assert figcheck.basis_gaps("Profit was strong this year.") == {"profit": [], "pe": []}       # no figure, nothing to say
    assert figcheck.basis_gaps("- Pharma companies with a PE fund stake: 4") == {"profit": [], "pe": []}  # "PE fund" is no P/E figure


def test_the_basis_read_is_known_only_when_everything_read_was_one_basis():
    cons = ("get_financials", {"symbol": "HDFCBANK"}, json.dumps({"tool": "get_financials", "data": {"statementBasis": "consolidated"}}))
    std = ("get_financials", {"symbol": "TCS"}, json.dumps({"data": {"statementBasis": "standalone"}}))
    both = ("get_financials", {"symbol": "HDFCBANK"}, json.dumps({"data": {"statementBasis": "consolidated", "otherBasis": {"statementBasis": "standalone"}}}))
    card = ("get_company_card", {"symbol": "HDFCBANK"}, json.dumps({"data": {"statement": "consolidated"}}))
    assert figcheck.read_basis([cons]) == "consolidated" and figcheck.read_basis([cons, card]) == "consolidated"
    assert figcheck.read_basis([cons, std]) is None and figcheck.read_basis([both]) is None and figcheck.read_basis([]) is None


def test_the_line_saying_the_basis_is_added_only_when_it_is_known_and_needed():
    text = "- Net profit was ₹19,510 Cr in Jul–Sep 2026"
    gaps = figcheck.basis_gaps(text)
    assert figcheck.say_basis(text, gaps, "standalone") == (text + "\n\n" + figcheck.BASIS_SAID.format(basis="standalone"), True)
    assert figcheck.say_basis(text, gaps, None) == (text, False)                                # both bases read: never guessed
    assert figcheck.say_basis("- P/E 18.4x", figcheck.basis_gaps("- P/E 18.4x"), "consolidated") == ("- P/E 18.4x", False)   # a P/E is counted only


# ------------------------------------------------------------------------------------------------------------------ in the answer
class _Redis:
    def __init__(self):
        self.h = {}

    def pipeline(self, transaction=False):
        r = self

        class P:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            def hincrby(self, k, f, v):
                r.h[f] = r.h.get(f, 0) + v

            def expire(self, *a):
                pass

            async def execute(self):
                pass
        return P()


class _Store:
    def __init__(self):
        self.pool, self.redis = object(), _Redis()


async def _check(monkeypatch, on: bool, text: str, reads):
    async def switch(pool):
        return on
    monkeypatch.setattr(figcheck, "hold_on", switch)
    monkeypatch.setattr(ask_api.memory, "tool_results_of", lambda *a: reads)
    st, result = _Store(), {"text": text, "stop": "end_turn"}
    fc = await ask_api.figure_check(st, result, {"messages": [], "cards": []}, False)
    return result, fc, st.redis.h


async def test_with_the_switch_on_the_answer_says_the_one_basis_it_read_and_it_is_counted(monkeypatch):
    """The basis is always named. Since #2062, a profit figure found in a read is labelled inline ("(standalone)") whatever the switch, so the
    one-basis line is not added a second time; noBasis still counts the model's own words (1), switch on or off."""
    reads = [("get_financials", {"symbol": "HDFCBANK"}, json.dumps({"data": {"statementBasis": "standalone", "pl": {"Net profit": [19510]}}}))]
    text = "HDFC Bank's latest quarter.\n- Net profit was ₹19,510 Cr in Jul–Sep 2026"
    for on in (True, False):
        result, fc, counts = await _check(monkeypatch, on, text, reads)
        assert "standalone" in result["text"].split("\n")[1] and fc["noBasis"] == 1 and counts["noBasis"] == 1, (on, result["text"])
        assert figcheck.BASIS_SAID.format(basis="standalone") not in result["text"] and not fc.get("basisSaid")   # the inline label suffices
    said = "HDFC Bank's latest quarter.\n- Standalone net profit was ₹19,510 Cr in Jul–Sep 2026"
    r3, fc3, counts3 = await _check(monkeypatch, True, said, reads)
    assert r3["text"] == said and "noBasis" not in fc3 and "noBasis" not in counts3                             # said already: nothing added


async def test_with_no_inline_label_possible_the_one_basis_line_is_still_said(monkeypatch):
    """What the inline labeller cannot close gets the one line, with the switch on only: an EPS line (the labeller reads profit figures), and a
    profit figure found only in a read that names no basis while everything else read is one basis."""
    reads = [("get_financials", {"symbol": "HDFCBANK"}, json.dumps({"data": {"statementBasis": "standalone", "pl": {"Net profit": [19510], "EPS": [25.6]}}})),
             ("get_company_card", {"symbol": "HDFCBANK"}, json.dumps({"data": {"keyFigures": {"profitTTM": 70012}}}))]
    line = figcheck.BASIS_SAID.format(basis="standalone")
    for text in ("HDFC Bank's latest quarter.\n- EPS was ₹25.6 in Jul–Sep 2026",
                 "HDFC Bank's last year.\n- Net profit was ₹70,012 Cr over the last twelve months"):
        on, fc, counts = await _check(monkeypatch, True, text, reads)
        assert on["text"].endswith(line) and fc["basisSaid"] and fc["noBasis"] == 1 and counts["basisSaid"] == 1, on["text"]
        off, fc2, _ = await _check(monkeypatch, False, text, reads)
        assert not off["text"].endswith(line) and fc2["noBasis"] == 1 and not fc2.get("basisSaid")


def test_the_two_profit_patterns_stay_distinct():
    """#2062's PROFIT (the inline labeller) and this check's PROFIT_EPS are two names, never one redefined by the other at a merge."""
    assert figcheck.PROFIT is not figcheck.PROFIT_EPS
    assert figcheck.PROFIT.search("profits rose") and figcheck.PROFIT.search("earnings fell") and not figcheck.PROFIT.search("EPS ₹25.6")
    assert figcheck.PROFIT_EPS.search("EPS ₹25.6") and figcheck.PROFIT_EPS.search("net profit ₹1 Cr")
    assert not figcheck.PROFIT_EPS.search("profits rose") and not figcheck.PROFIT_EPS.search("earnings fell")
