"""Task #887 (the owner's member run of 25 Dec, M9 Q2: HDFC Bank's blank ratios): a KPI the regulator's format requires said "FinLit could not
read the line by rules" for a results filing that only the older model reader had read, never the rule reader. Such a filing now answers
"not read yet"; "could not read by rules" is said only once the rule reader has read it. Made-up documents; no company's."""
from __future__ import annotations

from datetime import date

from finlit.kpireg import registry as R
from finlit.kpireg import service as S

DOC = {"link": "https://x/zzbank-q2.pdf", "kind": R.RESULTS, "filed": date(2026, 10, 17), "title": "Q2 results"}
GNPA = next(k for k in R.BANKS.kpis if k.id == "gnpa")


def test_a_filing_only_the_model_read_is_not_read_yet_for_a_required_kpi():
    r = S.reason(GNPA, "ZZ Bank", date(2026, 9, 30), date(2026, 12, 26), [DOC], {DOC["link"]: "model"})
    assert r["reason"] == "not_read" and "not read" in r["why"] and "could not read" not in r["why"]


def test_once_the_rule_reader_read_it_the_figure_is_said_to_be_in_the_filing():
    r = S.reason(GNPA, "ZZ Bank", date(2026, 9, 30), date(2026, 12, 26), [DOC], {DOC["link"]: "rules"})
    assert r["reason"] == "not_printed" and "could not read the line by rules" in r["why"]


def test_a_kpi_the_format_does_not_require_still_counts_the_model_read():
    casa = next(k for k in R.BANKS.kpis if k.id == "casa")
    deck = dict(DOC, kind=R.DECK, link="https://x/zzbank-deck.pdf")
    r = S.reason(casa, "ZZ Bank", date(2026, 9, 30), date(2026, 12, 26), [deck], {deck["link"]: "model"})
    assert r["reason"] == "not_printed"
