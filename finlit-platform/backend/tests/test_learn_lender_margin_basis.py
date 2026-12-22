"""The coordinator's lender scan of 22 Dec 2026 (#2179, task #899): a non-bank lender's operating profit is struck after interest (#1845),
so its operating margin is a fraction of the old before-interest figure (67-97% for Shriram Finance, Cholamandalam, REC, LIC Housing Finance,
Bajaj Housing Finance and the rest). Seven live deep reports printed the old basis; none may print a lender's operating margin above 50%
again, in a sentence about margins or in a table column headed as a margin.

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
    """Each lender's short name, and the old-basis margins above 50% its fact file holds (the figures that must not come back)."""
    facts = json.loads((FACTS / f"{doc_id}.json").read_text(encoding="utf-8"))
    tops = {r.get("symbol"): r for r in facts.get("results_top") or []}
    out = {}
    for c in facts.get("companies") or []:
        if LENDER.search(c.get("basic_industry") or ""):
            name = re.sub(r"\s+(?:Ltd|Limited)\.?$", "", c.get("name") or "", flags=re.I)
            r = tops.get(c["symbol"]) or {}
            old = [v for v in (r.get("op_margin_pct") or []) + (r.get("op_margin_yearly_pct") or []) + [c.get("operating_margin")]
                   if isinstance(v, (int, float)) and v > 50]
            out[c["symbol"]] = (" ".join(name.split()[:2]), {f"{v:.1f}" for v in old})
    return out


def _over_50(t: str):
    return [float(m.group(1)) for m in re.finditer(r"(?<![\d.])(\d{2,3}(?:\.\d+)?)\s*%", t) if 50 < float(m.group(1)) <= 100]


def _hits(doc_id: str):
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
                cols = [i for i, c in enumerate(cells[0]) if MARGIN.search(c) and not re.search(r"net margin|profit margin after tax", c, re.I)]
                for row in cells[1:]:
                    first = row[0] if row else ""
                    if any(k.lower() in first.lower() for k, _ in lenders.values()):
                        for i in cols:
                            if i < len(row) and _over_50(row[i]):
                                hits.append((s["key"], first, row[i]))
            prose = _text(re.sub(r"<table[\s\S]*?</table>", " ", h))
            for sent in re.split(r"(?<=[.;!?])\s", prose):
                for k, old in lenders.values():
                    if k.lower() not in sent.lower():
                        continue
                    if any(re.search(r"(?<![\d.])" + re.escape(v) + r"\s*%", sent) for v in old):   # its own old-basis figure, whatever the words
                        hits.append((s["key"], k, sent[:120]))
                        continue
                    if not re.search(r"margin|operating profit", sent, re.I):
                        continue
                    for m in re.finditer(re.escape(k), sent, re.I):       # a margin figure near the lender's name
                        near = sent[m.start():m.end() + 120]
                        if _over_50(near):
                            hits.append((s["key"], k, near[:120]))
                            break
    return hits


@pytest.mark.parametrize("doc_id", DOCS)
def test_no_lender_prints_an_operating_margin_above_50_percent(doc_id):
    assert _hits(doc_id) == []


def test_the_check_catches_the_old_basis_and_leaves_a_bank_alone(tmp_path, monkeypatch):
    facts = {"companies": [{"symbol": "SHRIRAMFIN", "name": "Shriram Finance Ltd", "basic_industry": "Non Banking Financial Company (NBFC)"},
                           {"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "basic_industry": "Private Sector Bank"}]}
    doc = {"sections": [{"key": "money", "lead": "", "body_html":
                         "<p>Shriram Finance's operating margin was 73.0%. HDFC Bank's operating margin was 62.0%.</p>"
                         "<table><tr><th>Company</th><th>Operating margin</th></tr><tr><td>Shriram Finance</td><td>73.0%</td></tr>"
                         "<tr><td>HDFC Bank</td><td>62.0%</td></tr></table>"}]}
    (tmp_path / "deep").mkdir()
    (tmp_path / "facts").mkdir()
    (tmp_path / "deep" / "X.json").write_text(json.dumps(doc))
    (tmp_path / "facts" / "X.json").write_text(json.dumps(facts))
    monkeypatch.setattr(__import__(__name__), "DEEP", tmp_path / "deep")
    monkeypatch.setattr(__import__(__name__), "FACTS", tmp_path / "facts")
    got = _hits("X")
    assert len(got) == 2 and all("Shriram" in g[1] for g in got)
