"""22 Dec 2026 (B3, grader owner; the Iris head-to-head run of 21 Dec): nine Iris prompts say "this stock", "the company" or "the bank" with no
company named, and the answer check asked them with no page either, so no answer could be about one company (EST-03, EST-10, BNK-10, NEW-17,
COM-31 failed or partial). A member asks these on a company's page: the check now asks each with a fixed company page (irischeck.PAGE), sent as
the page symbol like the app does. A prompt with no fitting company (a fund's, a merger's) is left without one, never guessed."""
from __future__ import annotations

import re

from finlit.ask import check, irischeck

THIS = re.compile(r"\b(?:this|the) (?:stock|company|bank|share)\b", re.I)


def test_every_company_prompt_without_a_subject_gets_a_page():
    rows = irischeck.rows()
    need = [r for r in rows if THIS.search(r["question"]) and not r.get("entities")]
    assert need and all(r.get("symbol") for r in need), [r["id"] for r in need if not r.get("symbol")]
    by = {r["id"]: r for r in rows}
    assert by["BNK-10"]["symbol"] == "HDFCBANK" and by["NEW-17"]["symbol"] == "LT" and by["COM-31"]["symbol"] == "RELIANCE"
    assert by["MFD-10"].get("symbol") is None and by["DEA-10"].get("symbol") is None      # a fund's or a merger's: never guessed
    assert all(not r.get("symbol") for r in rows if r.get("entities"))                    # a prompt that names its company keeps its own


def test_the_check_sends_the_page_like_the_app_does():
    body = check.ask_body("What is the bank's credit cost trend?", "v2", "claude", {"symbol": "HDFCBANK"})
    assert body == {"question": "What is the bank's credit cost trend?", "variant": "v2", "check": True, "engine": "claude", "symbol": "HDFCBANK"}
    assert "symbol" not in check.ask_body("What is P/E?", "v2", "claude", None)
