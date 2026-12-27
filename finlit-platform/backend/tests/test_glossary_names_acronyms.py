"""Glossary names and acronyms (the coordinator's list and OWN-AI's, 26-27 Dec 2026): ten new entries, the two Loan-to-value entries merged into
one, the averaging line and the tracking-error entry. A new entry's short form never takes a short form another entry already answers for: the card
lookup's first entry wins a shared key, so "EV" stays Enterprise value, "CFO" Operating cash flow, "PCR" Put-call ratio and so on, measured on
every key. Pure over the data files."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from finlit.ask import cards

ROOT = Path(__file__).resolve().parents[2]
COPIES = ("backend/finlit/normalize/glossary_data.json", "frontend/src/content/glossary.json", "extension/data/glossary.json")
NEW = {"alpha-jensen-s-alpha": "Alpha (Jensen's alpha)", "sovereign-gold-bond-sgb": "Sovereign Gold Bond (SGB)", "cup-and-handle": "Cup and handle",
       "electric-vehicle-ev": "Electric vehicle (EV)", "commercial-vehicle-cv": "Commercial vehicle (CV)",
       "passenger-vehicle-pv": "Passenger vehicle (PV)", "chartered-accountant-ca": "Chartered accountant (CA)",
       "chief-financial-officer-cfo": "Chief financial officer (CFO)", "initial-margin-im": "Initial margin (IM)",
       "annual-maintenance-contract-amc": "Annual maintenance contract (AMC)", "portfolio-turnover-ratio": "Portfolio turnover ratio"}
ADVICE = re.compile(r"\b(buy|sell|hold|target|best|should|recommend|multibagger|undervalued|overvalued|cheap|expensive)\b", re.I)


def _terms(p: str) -> dict:
    d = json.loads((ROOT / p).read_text(encoding="utf-8"))
    return {t["id"]: t for t in (d["terms"] if isinstance(d, dict) else d)}


def test_every_copy_has_the_new_entries_and_one_loan_to_value_entry():
    for p in COPIES:
        t = _terms(p)
        assert {i: t[i]["term"] for i in NEW} == NEW, p
        assert "loan-to-value-ratio-ltv" not in t, p
        assert t["loan-to-value-ltv"]["aliases"] == ["LTV", "Loan-to-value", "LTV ratio", "Loan-to-value ratio", "Loan-to-value ratio (LTV)"], p


@pytest.mark.parametrize("q,tid", [
    ("What is alpha?", "alpha-jensen-s-alpha"), ("What is Jensen's alpha?", "alpha-jensen-s-alpha"),
    ("What is an SGB?", "sovereign-gold-bond-sgb"), ("What are sovereign gold bonds?", "sovereign-gold-bond-sgb"),
    ("What is a cup and handle pattern?", "cup-and-handle"), ("What is an electric vehicle?", "electric-vehicle-ev"),
    ("What is a commercial vehicle?", "commercial-vehicle-cv"), ("What are passenger vehicles?", "passenger-vehicle-pv"),
    ("What is a chartered accountant?", "chartered-accountant-ca"), ("What is a chief financial officer?", "chief-financial-officer-cfo"),
    ("What is initial margin?", "initial-margin-im"), ("What is an annual maintenance contract?", "annual-maintenance-contract-amc"),
    ("What does NII mean?", "net-interest-income-and-nim"), ("What is the LTV ratio?", "loan-to-value-ltv"),
    ("What is the loan-to-value ratio?", "loan-to-value-ltv"), ("What is LTV?", "loan-to-value-ltv"),
    ("What is turnover in a mutual fund?", "portfolio-turnover-ratio"), ("What is portfolio turnover?", "portfolio-turnover-ratio"),
    ("What is fund turnover?", "portfolio-turnover-ratio"), ("What is the portfolio turnover ratio, and why does it matter?", "portfolio-turnover-ratio"),
    ("What is turnover?", "revenue-sales"), ("What is a banking and PSU fund?", "debt-fund"),
])
def test_the_full_names_open_the_new_entries(q, tid):
    assert (cards.define_term(q) or {}).get("id") == tid, q


@pytest.mark.parametrize("short,tid", [
    ("EV", "enterprise-value-ev"), ("CFO", "operating-cash-flow-cfo"), ("CV", "coefficient-of-variation"), ("PV", "discount-rate-and-present-value"),
    ("CA", "current-account"), ("IM", "investment-memorandum"), ("AMC", "fund-house-amc"), ("PCR", "put-call-ratio-pcr"), ("GP", "general-partner-gp"),
    ("OI", "open-interest-oi"), ("TB", "trial-balance"), ("AP", "authorized-participant"), ("IC", "investment-committee"),
    ("CAS", "cas-consolidated-account-statement"),
])
def test_no_short_form_moves_to_another_entry(short, tid):
    assert (cards.term_of(short) or {}).get("id") == tid, short


def test_the_new_entries_describe_and_do_not_advise():
    t = _terms(COPIES[0])
    for i in NEW:
        for k in ("meaning", "why", "how"):
            assert not ADVICE.search(t[i][k]), (i, k, ADVICE.search(t[i][k]).group(0))
    assert "does not forecast what the price does next" in t["cup-and-handle"]["how"]
    # Jensen's formula as NISM's mutual fund FAQs give it; FinLit's fund comparison says why it shows the excess over the category average
    assert t["alpha-jensen-s-alpha"]["formula"] == "Alpha = (Fund return − Risk-free rate) − Beta × (Benchmark return − Risk-free rate)"
    assert "category average" in t["alpha-jensen-s-alpha"]["how"]


def test_the_held_sources_figures():
    t = _terms(COPIES[0])
    sgb = t["sovereign-gold-bond-sgb"]["how"]          # Ministry of Finance, Sovereign Gold Bond Scheme 2022-23 (PIB, 16 Jun 2022), items 5, 12, 14
    for words in ("the terms of the 2022-23 scheme", "FinLit has not read whether new bonds are being issued now", "(16 Jun 2022)", "eight years", "after the fifth year", "2.50% a year twice yearly", "999 gold over the three working days"):
        assert words in sgb, words
    assert "99% value at risk over one day" in t["initial-margin-im"]["how"]       # SEBI master circular, chapter 4, 1.2.3.2(a)
    assert "certificate of practice" in t["chartered-accountant-ca"]["how"]        # Companies Act, 2013, s.2(17) and s.141(1)
    assert "key managerial personnel" in t["chief-financial-officer-cfo"]["meaning"]   # s.2(19) and s.2(51)
    # scheme information documents filed with SEBI: "the lower of sales or purchases divided by the average corpus"
    assert t["portfolio-turnover-ratio"]["formula"] == "Portfolio turnover ratio = Lower of (Purchases, Sales) ÷ Average assets over the period × 100"
    # SEBI Master Circular for Mutual Funds, 20 Mar 2026, para 3.8.2, row 13: Banking and PSU Debt Funds are set by who issued the bonds
    debt = t["debt-fund"]
    assert "banking and PSU: banks, public sector undertakings and public financial institutions, and municipal bonds: at least 80%" in debt["meaning"]
    assert "credit quality (corporate bond, credit risk), by who issued" in debt["meaning"] and "17 debt categories" in debt["meaning"]
    assert "Master Circular for Mutual Funds of 20 Mar 2026 (para 3.8.2)" in debt["how"] and not debt["how"].startswith("Match")


def test_averaging_and_tracking_error_lines():
    t = _terms(COPIES[0])
    assert t["dollar-cost-averaging"]["how"].startswith("The average cost per unit ends up at or below the simple average of the prices paid: "
                                                        "equal only when the price never changes.")
    # 10,000 a month at NAVs of 50 and 40: 200 + 250 units for 20,000 is about 44.4 a unit, against a simple average of 45
    assert round(20000 / (10000 / 50 + 10000 / 40), 1) == 44.4 and (50 + 40) / 2 == 45
    te = t["tracking-error"]
    assert te["meaning"].startswith("How much the gap between an index fund or ETF's daily returns and its index's daily returns moves about")
    assert "tracking difference" in te["why"] and "Standard deviation" in te["formula"]
