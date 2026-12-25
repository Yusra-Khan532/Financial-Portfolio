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


# a sentence that also gives another ratio (a net interest margin, a return, an NPA, a growth rate) lists those beside the name, not margins
OTHER = re.compile(r"net interest margin|\bNIM\b|return on|\bRO[AE]\b|\bNPA|credit cost|loan book|\bgr[eo]w|growth|\brose\b|\bfell\b|\bup\b|\bdown\b", re.I)


def _margin_pcts(near: str, start: int, listed: bool):
    """The percentages in the text after a lender's name that are its operating margin: one that follows the word margin (not a net
    interest margin) within 40 characters, or, in a sentence about operating margins that gives no other ratio, one written straight
    after the name (a list such as "Shriram Finance 37.0%, Cholamandalam 24.2%")."""
    out = []
    for m in re.finditer(r"(?<![\d.])([−-]?\d{1,3}(?:\.\d+)?)\s*%", near):
        before = near[max(0, m.start() - 40):m.start()]
        follows = re.search(r"margin", before, re.I) and not re.search(r"interest margin|\bNIM\b", before, re.I)
        straight = listed and re.fullmatch(r"[\s'’s:(),]*(?:of|at|was|is)?[\s:]*", near[start:m.start()] or "")
        if follows or straight:
            out.append(float(m.group(1).replace("−", "-")))
    return out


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
                    at = {k: first.lower().find(k.lower()) for k, _v, _r in lenders.values() if k.lower() in first.lower()}
                    for k, vals, _r in lenders.values():
                        if k in at and at[k] == min(at.values()):     # the row's company: "Capri Global Capital" is Capri's, not "Global Capital"'s
                            for i in cols:
                                if i < len(row) and _off(_pcts(row[i]), vals):
                                    hits.append((s["key"], first, row[i]))
            prose = _text(re.sub(r"<table[\s\S]*?</table>", " ", h))
            for sent in re.split(r"(?<=[.;!?])\s", prose):
                if not re.search(r"operating margin|operating profit|\bmargin", sent, re.I) or re.search(r"net (?:profit )?margin", sent, re.I):
                    continue
                listed = bool(re.search(r"operating margin", sent, re.I)) and not OTHER.search(sent)
                found = [(m, k, vals) for k, vals, _r in lenders.values()
                         for m in re.finditer(r"(?<![\w&])" + re.escape(k) + r"(?![\w&])", sent, re.I)]    # a whole name: "REC" is not in "depreciation"
                for k, vals, _r in lenders.values():
                    for m in [f[0] for f in found if f[1] == k
                              and not any(o[1] != k and o[0].start() < f[0].start() < o[0].end() for o in found)]:   # "Global Capital" inside "Capri Global Capital" is Capri's
                        near = sent[m.start():m.end() + 90]
                        near = re.split(r"(?<=\))\s*,|;|\band\s+(?=[A-Z])", near)[0]     # stop at the next company
                        bad = _off(_margin_pcts(near, len(m.group(0)), listed), vals)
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


def test_a_lender_with_no_stored_other_income_does_not_stop_the_group_build(monkeypatch):
    """22 Dec 2026: BSE 523465's stored other income is an empty list; the housing finance and NBFC builds stopped on it (IndexError).
    A company with no stored other income adds nothing to the group's sum, as a null does; every other sum is unchanged."""
    import importlib.util
    import sys

    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_lender_empty", p)
    facts = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = facts
    spec.loader.exec_module(facts)
    facts.PACE_S = 0.0
    fix = Path(__file__).resolve().parent / "fixtures" / "lender_flag" / "housing.json"
    fin = json.loads(fix.read_text(encoding="utf-8"))["items"]
    fin["PNBHOUSING"]["quarterly"]["pl"]["rows"]["other_income"] = []
    rows = [{"symbol": s, "name": n, "market_cap": mc, "cls_macro": "Financial Services", "cls_sector": "Financial Services",
             "cls_industry": "Finance", "nse_industry": "Finance"} for s, n, mc in (("LICHSGFIN", "LIC Housing Finance", 30000.0),
                                                                                     ("PNBHOUSING", "PNB Housing Finance", 22000.0))]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {r["symbol"]: {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Finance",
                                                "basic_industry": "Housing Finance Company"} for r in rows}}
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all", lambda base, syms, prep, sleep=None: (fin, {}, {}))
    out = facts.build("A-B-financial-services--finance--housing-finance-company", "https://x", 25)
    qs = out["aggregate"]["quarter_sums"]
    lic = fin["LICHSGFIN"]["quarterly"]["pl"]["rows"]
    assert qs["other_income"] == [round(round(x, 1), 1) for x in lic["other_income"][-5:]]
    assert qs["total_income"] == [round(sum(round(fin[s]["quarterly"]["pl"]["rows"]["total_income"][-5:][i], 1) for s in fin), 1)
                                 for i in range(5)]
