"""S2's EXACT prompt (B7 found it, 23 Dec 2026): "... cost of funds and any other drivers, in basis points." With one company named, the bare word
"other" in kpicards.CROSS read as a cross-company ask, so the not-ranked card answered one bank's own NIM over time. "Other" now brings in other
companies only as "other banks / companies / lenders / NBFCs" (or peers, rivals, competitors, the industry ...). The prompt is read from
iris_h2h.json, so this pins the exact words the answer check asks."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from finlit.ask import kpicards as KC

H2H = json.loads((Path(__file__).resolve().parents[1] / "finlit" / "ask" / "iris_h2h.json").read_text(encoding="utf-8"))
S2 = next(r["prompt"] for v in H2H.values() if isinstance(v, list) for r in v if isinstance(r, dict) and r.get("id") == "S2")


def test_s2_exact_prompt_is_one_banks_own_nim_never_a_ranking():
    assert "any other drivers" in S2
    assert not KC.asks_ranking(S2, 1)
    assert KC.not_ranked_card(S2, 1) is None


@pytest.mark.parametrize("q", ["How does HDFC Bank's NIM compare with other banks?", "HDFC Bank NIM vs peers", "Is HDFC Bank's NIM the highest among banks?",
                               "HDFC Bank's net interest margin against other lenders", "HDFC Bank NIM against the industry"])
def test_one_company_against_others_still_gets_the_card(q):
    assert KC.asks_ranking(q, 1) and KC.not_ranked_card(q, 1)["kind"] == "kpi_not_ranked", q


@pytest.mark.parametrize("q", ["What drove HDFC Bank's NIM, and what other factors mattered?", "HDFC Bank's NIM and other ratios last quarter"])
def test_other_on_its_own_is_not_another_company(q):
    assert not KC.asks_ranking(q, 1), q
