"""Task #754 (deep sector reports, pilot): the fact file a deep report is written from.

    python scripts/deep_report_facts.py <doc_id> [--base https://finlitventures.com] [--top 25] [--out ../docs/learn-deep/facts]

For one industry doc of FinLit Learn it collects, from FinLit's own public data (no other site):
  - every company FinLit classifies in that NSE industry (/api/screener/universe): size, valuation, returns, ratios;
  - the quarterly results of the largest `--top` companies (/api/stocks/<symbol>/financials): the last five quarters and five years;
  - the sums, medians, shares and growth rates a report quotes, worked out here so the writer copies a figure instead of computing it;
  - the text of the doc's current Quick view and Full report (the team's analyst-written pack v44: dated official figures and company statements).
Each figure carries the period it belongs to. A deep report may quote a number only if it appears in this file (scripts/deep_report_audit.py
checks it). Read-only: GET requests to the public site, one a second.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

UA = "FinLit-deep-report-facts/1.0"


def get(base: str, path: str, tries: int = 3) -> Any:
    for i in range(tries):
        try:
            req = urllib.request.Request(base + path, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:   # noqa: BLE001
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))
    return None


def inr(v: Optional[float], dec: int = 0) -> Optional[str]:
    """Indian grouping: 1,33,940 (crore figures), 2 decimals at most."""
    if v is None:
        return None
    neg = v < 0
    s = f"{abs(v):.{dec}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = head + "," + tail
    return ("−" if neg else "") + whole + ("." + frac if frac else "")


def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0 or (b < 0):
        return None
    return round((a / b - 1) * 100, 1)


def med(xs: List[Optional[float]]) -> Optional[float]:
    v = [x for x in xs if isinstance(x, (int, float))]
    return round(statistics.median(v), 1) if v else None


def plain(h: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", h or ""))
    return re.sub(r"\s+", " ", t).strip()


def pack_text(doc_id: str) -> Dict[str, Any]:
    from finlit.learn import pack
    out = {}
    for view in ("quick", "full"):
        d = pack.doc(doc_id, view)
        if not d:
            continue
        out[view] = {"as_of": d.get("as_of"), "sections": [{"key": s["key"], "title": s["title"], "lead": plain(s.get("lead") or ""),
                                                             "text": plain(s.get("body_html") or "")} for s in d["sections"]]}
    return out


def build(doc_id: str, base: str, top: int) -> Dict[str, Any]:
    from finlit.learn import tree
    d = tree.by_id().get(doc_id)
    if not d:
        raise SystemExit(f"no Learn doc {doc_id}")
    industry = d.get("industry") or d["name"]
    uni = get(base, "/api/screener/universe")
    rows = [r for r in uni["rows"] if (r.get("cls_industry") or r.get("nse_industry")) == industry]
    rows.sort(key=lambda r: -(r.get("market_cap") or 0))
    cols = ("symbol", "name", "market_cap", "pe", "pb", "roe", "roce", "dividend_yield", "debt_to_equity", "sales_cagr", "profit_cagr",
            "operating_margin", "return_1y", "ret_3m", "ret_6m", "pct_from_high", "sector")
    companies = []
    for r in rows:
        c = {k: r.get(k) for k in cols}
        c["market_cap_text"] = inr(r.get("market_cap"))
        companies.append(c)
    total = sum(c["market_cap"] or 0 for c in companies)
    for c in companies:
        c["share_of_value_pct"] = round(100 * (c["market_cap"] or 0) / total, 1) if total else None
    big = [c for c in companies if (c["market_cap"] or 0) >= 100]
    agg = {"companies": len(companies), "companies_100cr_plus": len(big), "total_value_cr": round(total), "total_value_text": inr(total),
           "top5_share_pct": round(100 * sum(c["market_cap"] or 0 for c in companies[:5]) / total, 1) if total else None,
           "top10_share_pct": round(100 * sum(c["market_cap"] or 0 for c in companies[:10]) / total, 1) if total else None}
    for k in ("pe", "pb", "roe", "roce", "operating_margin", "sales_cagr", "profit_cagr", "return_1y", "dividend_yield", "debt_to_equity"):
        agg[f"median_{k}"] = med([c[k] for c in big])
    r1 = [c["return_1y"] for c in big if isinstance(c["return_1y"], (int, float))]
    agg["rose_1y"], agg["fell_1y"] = sum(1 for x in r1 if x > 0), sum(1 for x in r1 if x <= 0)
    # what the medians and the rose/fell counts cover (task #754 review): companies worth ₹100 Cr or more, each median over those with the figure
    # (a P/E only where the company made a profit), the counts over those with a one-year price record
    agg["scope"] = "Medians and rose/fell counts: companies worth ₹100 Cr or more; each median over those with the figure (P/E: those with a profit)."
    agg["with_return_1y"] = len(r1)
    agg["with_pe"] = sum(1 for c in big if isinstance(c["pe"], (int, float)))

    results = []
    for c in companies[:top]:
        time.sleep(1.0)
        try:
            f = get(base, f"/api/stocks/{c['symbol']}/financials")
        except Exception as exc:   # noqa: BLE001
            results.append({"symbol": c["symbol"], "error": type(exc).__name__})
            continue
        q = ((f.get("quarterly") or {}).get("pl") or {})
        per, qr = q.get("periods") or [], q.get("rows") or {}
        y = ((f.get("yearly") or {}).get("pl") or {})
        yper, yr = y.get("periods") or [], y.get("rows") or {}

        def last(rows_, key, n):
            v = rows_.get(key) or []
            return v[-n:] if v else []
        qp = per[-5:]
        rev, op, npf = last(qr, "revenue", 5), last(qr, "operating_profit", 5), last(qr, "net_profit", 5)
        item = {"symbol": c["symbol"], "name": c["name"], "unit": "₹ Cr", "quarters": qp,
                "revenue": [round(x, 1) if x is not None else None for x in rev],
                "operating_profit": [round(x, 1) if x is not None else None for x in op],
                "net_profit": [round(x, 1) if x is not None else None for x in npf]}
        if len(rev) == 5:
            item["latest_quarter"] = qp[-1]
            item["revenue_yoy_pct"] = pct(rev[-1], rev[0])
            item["revenue_qoq_pct"] = pct(rev[-1], rev[-2])
            item["net_profit_yoy_pct"] = pct(npf[-1], npf[0]) if len(npf) == 5 else None
            item["op_margin_pct"] = [round(100 * o / r, 1) if (o is not None and r) else None for o, r in zip(op, rev)] if len(op) == 5 else None
            item["revenue_text"] = [inr(x) for x in rev]
            item["net_profit_text"] = [inr(x) for x in npf]
        yp = yper[-5:]
        yrev, ynp = last(yr, "revenue", 5), last(yr, "net_profit", 5)
        item["years"] = yp
        item["revenue_yearly"] = [round(x) if x is not None else None for x in yrev]
        item["net_profit_yearly"] = [round(x) if x is not None else None for x in ynp]
        if len(yrev) == 5 and yrev[0] and yrev[-1] and yrev[0] > 0:
            item["revenue_cagr_4y_pct"] = round(((yrev[-1] / yrev[0]) ** (1 / 4) - 1) * 100, 1)
        results.append(item)

    full = [r for r in results if len(r.get("revenue") or []) == 5 and all(x is not None for x in r["revenue"] + r["net_profit"])]
    if full:
        qp = full[0]["quarters"]
        same = [r for r in full if r["quarters"] == qp]
        sums = {k: [round(sum(r[k][i] for r in same), 1) for i in range(5)] for k in ("revenue", "net_profit")}
        ops = [r for r in same if all(x is not None for x in r["operating_profit"])]
        agg["quarter_sums"] = {"quarters": qp, "companies": len(same), "revenue": sums["revenue"], "net_profit": sums["net_profit"],
                               "revenue_text": [inr(x) for x in sums["revenue"]], "net_profit_text": [inr(x) for x in sums["net_profit"]],
                               "revenue_yoy_pct": pct(sums["revenue"][-1], sums["revenue"][0]),
                               "revenue_qoq_pct": pct(sums["revenue"][-1], sums["revenue"][-2]),
                               "net_profit_yoy_pct": pct(sums["net_profit"][-1], sums["net_profit"][0]),
                               "net_profit_qoq_pct": pct(sums["net_profit"][-1], sums["net_profit"][-2]),
                               "op_margin_pct": [round(100 * sum(r["operating_profit"][i] for r in ops) / sum(r["revenue"][i] for r in ops), 1)
                                                 for i in range(5)] if ops else None}
        yoy = [r.get("net_profit_yoy_pct") for r in same if r.get("net_profit_yoy_pct") is not None]
        agg["quarter_profit_grew"] = sum(1 for x in yoy if x > 0)
        agg["quarter_profit_fell"] = sum(1 for x in yoy if x <= 0)
        agg["quarter_in_loss"] = sum(1 for r in same if (r["net_profit"][-1] or 0) < 0)
    return {"doc_id": doc_id, "industry": industry, "path": d.get("path"), "as_of": uni.get("as_of"),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": base,
            "rules": "Every number a deep report quotes must appear here (figures, display texts or the pack text). Quarter labels name the quarter's "
                     "last month (Sep 2026 = Jul-Sep 2026). market_cap and all ₹ figures are ₹ crore. FinLit describes, never advises.",
            "aggregate": agg, "companies": companies, "results_top": results, "pack": pack_text(doc_id)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("doc_id")
    ap.add_argument("--base", default="https://finlitventures.com")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    facts = build(a.doc_id, a.base.rstrip("/"), a.top)
    p = out / f"{a.doc_id}.json"
    p.write_text(json.dumps(facts, ensure_ascii=False, indent=1), encoding="utf-8")
    print(p, len(facts["companies"]), "companies,", len(facts["results_top"]), "with results")


if __name__ == "__main__":
    main()
