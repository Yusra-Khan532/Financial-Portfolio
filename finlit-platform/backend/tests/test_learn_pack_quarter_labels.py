"""No base page prints a company's figures under a quarter that is not theirs (task #909, coordinator 27 Dec 2026).

The Learn pack's "Latest results season" tables and company cards are written outside this repo (the team's pack, v44 of 14 Dec 2026) and only
packed here (scripts/learn_pack_build.py). Its builder labelled each company's newest stored quarter with the season's quarter, so eight companies
whose Jul-Sep 2026 results came after its data cut (11 Dec) printed their Apr-Jun 2026 figures as Jul-Sep: corrected through data/pack_errata.json
(#2805, #2810). This guard reads every such row and card in the committed pack and fails for any whose revenue is NOT the named quarter's in
FinLit's stored quarters (revenue or total income, within rounding) but IS the quarter before it, so a new pack with the same fault cannot be
packed silently. Stored quarters come from the deep-report fact files (docs/learn-deep/facts), the freshest file holding each company."""
from __future__ import annotations

import glob
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import learn_pack_errata as errata  # noqa: E402

FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"
QUARTER = {"Jul–Sep 2026": ("Sep 2026", "Jun 2026"), "Apr–Jun 2026": ("Jun 2026", "Mar 2026")}
MONEY = re.compile(r"₹\s?([\d,]+(?:\.\d+)?)\s?Cr")


def _stored():
    best = {}
    for f in glob.glob(str(FACTS / "*.json")):
        try:
            j = json.loads(Path(f).read_text(encoding="utf-8"))
        except ValueError:
            continue
        stamp = json.dumps(j.get("refreshed"), sort_keys=True)
        for r in j.get("results_top") or []:
            q = r.get("quarters") or []
            if not q or len(r.get("revenue") or []) != len(q):
                continue
            ti = r.get("total_income") if len(r.get("total_income") or []) == len(q) else [None] * len(q)
            row = {qq: (r["revenue"][i], ti[i]) for i, qq in enumerate(q)}
            if r["symbol"] not in best or best[r["symbol"]][0] < stamp:
                best[r["symbol"]] = (stamp, row)
    return {s: v[1] for s, v in best.items()}


def _is(value: float, tol: float, pair) -> bool:
    return any(x is not None and abs(value - x) <= tol + 0.05 for x in pair)


def _rows(body: str, lead: str):
    """(symbol, quarter name, revenue, tolerance) for each results-season table row and each company card naming a quarter."""
    out = []
    per = next((p for p in QUARTER if p in lead), None)
    for t in re.findall(r"<table.*?</table>", body, re.S):
        head = re.search(r"<thead>(.*?)</thead>", t, re.S)
        if not per or not head:
            continue
        hs = [html.unescape(re.sub(r"<[^>]+>", "", h)).strip() for h in re.findall(r"<th[^>]*>(.*?)</th>", head.group(1), re.S)]
        if hs[:3] != ["Company", "Revenue", "Revenue YoY"]:
            continue
        for tr in re.findall(r"<tr>(.*?)</tr>", t.split("</thead>", 1)[1], re.S):
            sym = re.search(r'href="/stocks/([^"]+)"', tr)
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            m = MONEY.match(html.unescape(re.sub(r"<[^>]+>", "", cells[1])).strip()) if sym and len(cells) > 1 else None
            if m:
                out.append((sym.group(1), per, m.group(1)))
    for card in re.findall(r"<details.*?</details>", body, re.S):          # a company card: its own link closes it
        m = re.search(r"(Jul–Sep 2026|Apr–Jun 2026):</b> revenue ₹([\d,]+(?:\.\d+)?) Cr", card)
        sym = re.findall(r'href="/stocks/([^"]+)"', card)
        if m and len(set(sym)) == 1:
            out.append((sym[0], m.group(1), m.group(2)))
    return [(s, p, float(v.replace(",", "")), 0.5 * 10 ** -(len(v.split(".")[1]) if "." in v else 0)) for s, p, v in out]


def test_no_results_row_or_card_prints_the_quarter_before_as_the_named_one():
    stored = _stored()
    checked, wrong = 0, []
    for ln in errata.read_lines():
        key, body = ln.split("\t", 1)
        for sec in json.loads(body).get("sections") or []:
            for sym, per, value, tol in _rows(sec.get("body_html") or "", sec.get("lead") or ""):
                q = stored.get(sym)
                named, before = QUARTER[per]
                if not q or named not in q:
                    continue
                checked += 1
                if not _is(value, tol, q[named]) and before in q and _is(value, tol, q[before]):
                    wrong.append(f"{key} {sec.get('key')}: {sym} ₹{value:,} Cr under {per} is its {before} quarter (its {named}: {q[named][0]})")
    assert checked > 300, checked          # the guard reads the pack's results tables and cards, not nothing
    assert not wrong, "\n".join(wrong)


def test_the_guard_catches_an_apr_jun_row_printed_as_jul_sep():
    body = ('<table><thead><tr><th>Company</th><th>Revenue</th><th>Revenue YoY</th></tr></thead><tbody><tr><td><a href="/stocks/LANDMARK">'
            'Landmark Cars</a></td><td>₹1,302 Cr</td><td>+22.7%</td></tr></tbody></table>')
    rows = _rows(body, "Jul–Sep 2026: across the 16 companies that reported")
    assert rows == [("LANDMARK", "Jul–Sep 2026", 1302.0, 0.5)]
    q = _stored()["LANDMARK"]                 # Jul-Sep 1,451.6 and Apr-Jun 1,302.4 in the stored quarters
    assert not _is(1302.0, 0.5, q["Sep 2026"]) and _is(1302.0, 0.5, q["Jun 2026"])


def test_no_page_carries_our_bookkeeping_about_rows_that_held_another_quarter():
    """Coordinator, 27 Dec 2026: a corrected row is simply right; no member's page explains which row held which quarter."""
    for ln in errata.read_lines():
        key, body = ln.split("\t", 1)
        for words in ("row held", "not given here", "data had held"):
            assert words not in body, (key, words)
