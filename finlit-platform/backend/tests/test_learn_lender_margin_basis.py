"""The coordinator's lender scan of 22 Dec 2026 (#2179, task #899): a non-bank lender's operating profit is struck after interest (#1845),
so its operating margin is a fraction of the old before-interest figure (67-97% for Shriram Finance, Cholamandalam, REC, LIC Housing Finance,
Bajaj Housing Finance and the rest). Seven live deep reports printed the old basis; none may print a lender's operating margin above 50%
again: every margin printed for a lender is its after-interest figure for that period (within 0.1), the figure the company page and its
ratios show after #2179, or "n.m." where its quarterly revenue is under ₹1 Cr.

A lender here is a company whose NSE basic industry is a non-bank lender's (NBFC, housing finance, financial institution, microfinance),
read from each report's own fact file. Banks are not lenders in this sense: their operating profit was never struck before interest.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DEEP = ROOT / "backend" / "finlit" / "learn" / "data" / "deep"
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DOCS = ["A-M-financial-services", "A-S-financial-services", "A-I-financial-services--finance",
        "A-B-financial-services--finance--non-banking-financial-company", "A-B-financial-services--finance--financial-institution",
        "A-B-financial-services--finance--housing-finance-company", "A-B-financial-services--finance--microfinance-institutions"]
LENDER = re.compile(r"Non Banking Financial|Housing Finance|Financial Institution|Microfinance", re.I)
MARGIN = re.compile(r"operating margin|margin", re.I)


def _text(h: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split())


def _lenders(doc_id: str):
    """Each lender's short name and the after-interest margins its fact file holds (quarters, years, the screener's), as built on #2179's
    basis by the fact builder of #2183 (results_top marks the lender and puts its margin over total income)."""
    facts = json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))
    tops = {r.get("symbol"): r for r in facts.get("results_top") or []}
    out = {}
    for c in facts.get("companies") or []:
        if LENDER.search(c.get("basic_industry") or ""):
            name = re.sub(r"\s+(?:Ltd|Limited)\.?$", "", c.get("name") or "", flags=re.I)
            r = tops.get(c["symbol"]) or {}
            vals = [v for v in (r.get("op_margin_pct") or []) + (r.get("op_margin_yearly_pct") or []) + [c.get("operating_margin")]
                    if isinstance(v, (int, float))]
            out[c["symbol"]] = (" ".join(name.split()[:2]), vals, r)
    return out


def _pcts(t: str):
    return [float(m.group(1).replace("−", "-")) for m in re.finditer(r"(?<![\d.])([−-]?\d{1,3}(?:\.\d+)?)\s*%", t)]


def _off(printed, allowed):
    return [p for p in printed if not any(abs(p - a) <= 0.1 for a in allowed)]


def _hits(doc_id: str):
    """Every operating-margin figure printed for a lender, in a margin column of a table or beside its name in a sentence about margins,
    that is not one of its after-interest margins in the fact file (within 0.1). "n.m." and "–" are never figures."""
    doc = json.loads((DEEP / f"{doc_id}.json").read_text(encoding="utf-8"))
    lenders = _lenders(doc_id)
    hits = []
    for s in doc["sections"]:
        for part in ("lead", "body_html"):
            h = s.get(part) or ""
            for tbl in re.findall(r"<table[\s\S]*?</table>", h):
                trs = re.findall(r"<tr[\s\S]*?</tr>", tbl)
                cells = [[_text(c) for c in re.findall(r"<t[hd][^>]*>([\s\S]*?)</t[hd]>", tr)] for tr in trs]
                if not cells:
                    continue
                cols = [i for i, c in enumerate(cells[0]) if re.search(r"operating margin|^margin|op\. margin", c, re.I)]
                for row in cells[1:]:
                    first = row[0] if row else ""
                    for k, vals, _r in lenders.values():
                        if k.lower() in first.lower():
                            for i in cols:
                                if i < len(row) and _off(_pcts(row[i]), vals):
                                    hits.append((s["key"], first, row[i]))
            prose = _text(re.sub(r"<table[\s\S]*?</table>", " ", h))
            for sent in re.split(r"(?<=[.;!?])\s", prose):
                if not re.search(r"operating margin|operating profit|\bmargin", sent, re.I) or re.search(r"net (?:profit )?margin", sent, re.I):
                    continue
                for k, vals, _r in lenders.values():
                    for m in re.finditer(re.escape(k), sent, re.I):
                        near = sent[m.start():m.end() + 90]
                        near = re.split(r"(?<=\))\s*,|;|\band\s+(?=[A-Z])", near)[0]     # stop at the next company
                        bad = _off(_pcts(near), vals)
                        if bad:
                            hits.append((s["key"], k, near[:120]))
                            break
    return hits


def test_the_fact_files_are_on_the_after_interest_basis():
    for doc_id in DOCS:
        facts = json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))
        comp = {c["symbol"]: c for c in facts.get("companies") or []}
        lent = [r for r in facts.get("results_top") or [] if LENDER.search((comp.get(r.get("symbol")) or {}).get("basic_industry") or "")]
        assert all(r.get("lender") for r in lent if not r.get("error")), doc_id     # #2183's builder marks them; a pre-#2179 file does not


@pytest.mark.parametrize("doc_id", DOCS)
def test_every_lender_margin_printed_is_its_after_interest_figure(doc_id):
    assert _hits(doc_id) == []


def test_the_check_catches_the_old_basis_and_leaves_a_bank_alone(tmp_path, monkeypatch):
    facts = {"results_top": [{"symbol": "SHRIRAMFIN", "lender": True, "op_margin_pct": [36.1, 37.0], "op_margin_yearly_pct": [28.9]}],
             "companies": [{"symbol": "SHRIRAMFIN", "name": "Shriram Finance Ltd", "basic_industry": "Non Banking Financial Company (NBFC)"},
                           {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "basic_industry": "Private Sector Bank"}]}
    doc = {"sections": [{"key": "money", "lead": "", "body_html":
                         "<p>Shriram Finance's operating margin was 73.0%. HDFC Bank's operating margin was 62.0%. Cholamandalam's margin was n.m.</p>"
                         "<table><tr><th>Company</th><th>Operating margin</th></tr><tr><td>Shriram Finance</td><td>73.0%</td></tr>"
                         "<tr><td>HDFC Bank</td><td>62.0%</td></tr></table>"}]}
    (tmp_path / "deep").mkdir()
    (tmp_path / "facts").mkdir()
    (tmp_path / "deep" / "X.json").write_text(json.dumps(doc))
    (tmp_path / "facts" / "X.json").write_text(json.dumps(facts))
    monkeypatch.setattr(__import__(__name__), "DEEP", tmp_path / "deep")
    monkeypatch.setattr(__import__(__name__), "FACTS", tmp_path / "facts")
    got = _hits("X")
    assert len(got) == 2 and all("Shriram" in g[1] for g in got)        # the old 73.0% in prose and table; the bank and "n.m." pass
    doc["sections"][0]["body_html"] = doc["sections"][0]["body_html"].replace("73.0%", "37.0%")
    (tmp_path / "deep" / "X.json").write_text(json.dumps(doc))
    assert _hits("X") == []
