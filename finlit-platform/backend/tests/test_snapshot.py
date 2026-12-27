import json

from finlit.snapshot import PRICE_RANGES, SECTIONS, build, score_row


def test_all_sections_present(reliance_sections):
    assert set(SECTIONS) <= set(reliance_sections)
    assert {f"price-{r}" for r in PRICE_RANGES} <= set(reliance_sections)
    for name, section in reliance_sections.items():
        assert section["meta"]["symbol"] == "RELIANCE", name


def test_summary_is_small_and_complete(reliance_sections):
    summary = reliance_sections["summary"]
    assert len(json.dumps(summary, separators=(",", ":"))) < 20_000
    assert summary["quote"]["price"] > 0
    assert summary["score"]["overall"] is not None
    assert summary["thesis"]
    assert summary["dataQuality"]["missing"] == []
    keys = {m["key"] for m in summary["keyMetrics"]}
    assert {"market_cap", "pe", "roe"} <= keys
    assert all(m["label"] != m["key"] for m in summary["keyMetrics"])  # every metric has a glossary label


def test_dividend_metrics_are_sane(reliance_sections):
    summary = reliance_sections["summary"]
    dy = next(m["value"] for m in summary["keyMetrics"] if m["key"] == "dividend_yield")
    assert 0 < dy < 5
    for r in summary["returns"]:
        assert r["dividend"] is None or r["dividend"] < 5  # the old site showed 89.14%


def test_missing_payloads_degrade(reliance_bundle):
    sections = build({"symbol": "RELIANCE", "profile": reliance_bundle["profile"]})
    summary = sections["summary"]
    assert "pl_annual" in summary["dataQuality"]["missing"]
    assert summary["score"]["band"]["key"] == "insufficient"
    assert sections["price"]["daily"]["t"] == []


def test_score_row(reliance_sections):
    row = score_row(reliance_sections)
    assert row["symbol"] == "RELIANCE" and row["band"] in {"strong", "healthy", "mixed", "watch"}
    assert row["name"] == "Reliance Industries Ltd" and row["pb"] and row["roce"] and row["debt_to_equity"] is not None
    assert row["return_1y"] is not None and row["change_pct"] is not None


def test_price_ranges(reliance_sections):
    one_month = reliance_sections["price-1M"]["series"]
    assert 15 <= len(one_month["t"]) <= 24 and "o" in one_month
    weekly = reliance_sections["price-MAX"]["series"]
    assert len(weekly["t"]) < len(reliance_sections["price"]["daily"]["t"]) / 4
    assert reliance_sections["price-MAX"]["grain"] == "weekly"


def test_corrections_from_page_audit(reliance_sections):
    s = reliance_sections
    metrics = {m["key"]: m for m in s["summary"]["keyMetrics"]}
    # 1. P/E is FinLit's own (task #874): market cap Rs 1,602,253 Cr over the last four quarters' attributable profit Rs 39,219 Cr = 40.85x, the
    # basis of the industry reports and screener (FinEdge's own 41.36x of 28 Sep was shown until 20 Dec 2026), and the tile names that basis
    assert metrics["pe"]["value"] == 40.85 == round(1602252.58 / 39219, 2) and metrics["pe"]["period"] == "TTM"
    assert metrics["pe"]["basis"] == "Standalone, last 4 quarters, attributable profit"
    # 2. FinEdge's TTM ROCE duplicated TTM ROE, so the page showed FY26 ROCE. Since 27 Dec 2026 the ROCE is FinLit's own, from the statements
    #    shown: the four quarters to Jun 2026 (PBT + finance costs Rs 57,918 Cr) over total assets less current liabilities at 31 Mar 2026
    #    (Rs 8,36,029 Cr) = 6.93%, which happens to equal the TTM ROE of 6.93% at two decimals (6.928 against the ROE's own figure)
    assert metrics["roce"]["value"] == round(57918 / 836029 * 100, 2) == 6.93 and metrics["roce"]["period"] == "TTM"
    assert metrics["roce"]["basis"] == "Four quarters to Jun 2026 · capital at 31 Mar 2026"           # both dates beside the figure at the head
    roce = s["ratios"]["latest"]["roce"]
    assert roce["rule"] == "finlit" and "four quarters to Jun 2026" in roce["note"] and "at 31 Mar 2026" in roce["note"]
    assert s["summary"]["dataQuality"]["notes"]
    # 3. One price series: the header price, returns and technicals read the daily series with the live quote as its provisional last bar; the
    # stored chart is that same series without the part-day bar (task #394 F2, developer file 37): it ends on the last official close
    one_year = s["price-1Y"]["series"]
    daily = s["price"]["daily"]
    assert s["summary"]["dataQuality"]["provisionalLastBar"] and daily["c"][-1] == s["summary"]["quote"]["price"]
    assert one_year["t"][-1] == daily["t"][-2] and one_year["c"][-1] == daily["c"][-2] and s["price-1Y"]["provisionalLastBar"] is False
    # 4. Dividends belong to the year they were declared for, and payout uses the same figures
    dps = s["events"]["dividendsByFY"]
    assert dps["periods"][-1] == "FY26" and dps["dps"][-1] == 6.0
    assert metrics["dividend_payout"]["value"] == 18.52
    # 5. No duplicate announcements
    ann = [(a["date"], a["category"], a["description"]) for a in s["events"]["announcements"]]
    assert len(ann) == len(set(ann))
    # 6. Ranges longer than the price history are marked incomplete
    assert s["price-1Y"]["complete"] and not s["price-5Y"]["complete"]
    assert len(s["price-1Y"]["series"]["ema200"]) == len(one_year["t"])
    # 9. Tiny segments are folded into Others
    assert all((seg["sharePct"] or 0) >= 0.5 for seg in s["segments"]["latest"])


def test_score_upsert_matches_columns():
    """The upsert SQL is a literal (for the security scanner), so keep it in step with SCORE_COLUMNS."""
    import re
    from finlit.store import SCORE_COLUMNS, SCORE_UPSERT
    head = SCORE_UPSERT.split("VALUES")[0]
    assert [c.strip() for c in head.split("(", 1)[1].rsplit(")", 1)[0].split(",")][:-1] == list(SCORE_COLUMNS)
    assert len(set(re.findall(r"\$(\d+)", SCORE_UPSERT))) == len(SCORE_COLUMNS)
    for c in SCORE_COLUMNS[3:]:
        assert f"{c} = EXCLUDED.{c}" in SCORE_UPSERT, c
