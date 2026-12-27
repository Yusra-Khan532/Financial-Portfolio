"""Turn one raw FinEdge bundle into the precomputed sections the API serves.

The worker calls `build(bundle)` after fetching; the API never computes anything per request.
Each section is small enough to send on its own, so the page can paint `summary` first
(target < 20 KB) and stream the rest in parallel.

Bundle keys (raw FinEdge payloads, any may be missing):
    symbol, statement ("consolidated" | "standalone"), symbol_row,
    profile, peers, quote, pl_annual, bs_annual, cf_annual, pl_quarterly, segments,
    ratios_pr, ratios_le, ratios_li, ratios_ef, growth, basic,
    daily_quotes, daily_price_ratios, annual_price_ratios,
    shareholding, dividends, corporate_actions, announcements
"""

from __future__ import annotations

import logging
import os

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from . import candles, coverage, settled_shares
from . import quality as quality_checks
from .analytics import derived, indicators, insights, pricestats, returns, scoring
from .normalize import events, market, ownership, ratios, statements
from . import oneoff
from .normalize.common import parse_date
from .normalize import sanity   # task #789: unit slips, negative revenue, a stale newest quarter
from .normalize.glossary import describe
from .report_format import day_text

# Task #789 (#1845): a lender's operating profit is struck after its interest cost. Reports built before carry no "lenderOp"; the nightly refresh
# rebuilds those of lenders that are not banks (NBFCs, financial institutions, housing finance), in its own batches, without a SNAPSHOT_VERSION
# bump that would rebuild every company (store.pending_symbols).
LENDER_OP = 1
LENDER_RULE = 2   # 22 Dec 2026 (#899): built with the lender-by-kind rule (statements.financier); normalize/lender_basis.py keeps the same number
SNAPSHOT_VERSION = 6   # 6: weekly candles with open, high and low on 3Y, 5Y and MAX, and the 9-day and 20-day average series on every range (task 64, 12 Nov): reports built before are rebuilt when opened and by the nightly refresh. 5: FinEdge's own market cap (quote, else profile: one on the whole page), P/E, P/B, P/S and P/FCF are shown as sent; ours only as a labelled fallback. 4: since-listing return, profitability ratios filled on the provider's definitions, discontinued-operations profit kept out of P/E, ROE and margins. 3: profit and equity attributable to shareholders, lender handling, calendar return windows, one EV. Older reports are rebuilt first.
SECTIONS = ("summary", "financials", "ratios", "price", "ownership", "events", "segments", "peers", "stats")
# Chart ranges are cut at ingest time so the API only ever streams stored bytes.
# Short ranges keep daily candles; long ranges are downsampled to weekly closes.
PRICE_RANGES = {"1M": (31, "daily"), "6M": (183, "daily"), "1Y": (366, "daily"),
                "3Y": (1096, "weekly"), "5Y": (1827, "weekly"), "MAX": (None, "weekly")}
# Task #394 W1 (developer file 37): ?range=3Y&grain=daily (the chart's D button) is answered on daily candles, built per request from that one
# company's daily_candles (api.py, price_sections.daily_3y) and kept in Redis for 30 minutes; it is NOT stored (about 92 KB a report, 530 MB for
# every report). The stored weekly 3Y says whether the candles cover it (`dailyAvailable`). 5Y stays weekly only: the candles reach about three years.
PRICE_SECTIONS = tuple(f"price-{r}" for r in PRICE_RANGES)   # every stored chart section (the API's allowed names)
DAILY_3Y_DAYS = PRICE_RANGES["3Y"][0]


def daily_3y_covers(candle_days: List[str], weekly_first: Optional[str]) -> bool:
    """True when the exchange candles (oldest first, ISO days) cover as much of 3Y as the weekly 3Y does: they reach back to the start of 3Y
    (within a week), or the company is younger than that and the candles start no later than the weekly 3Y's first bar. Then D can be offered."""
    if not candle_days:
        return False
    start = date.fromisoformat(candle_days[-1]) - timedelta(days=DAILY_3Y_DAYS)
    first = date.fromisoformat(candle_days[0])
    return first <= start + timedelta(days=7) or not weekly_first or candle_days[0] <= weekly_first
EMA_WINDOWS = (50, 200, 9, 20)      # the chart's average lines; 9 and 20 days for the chart panel (task #64, CH-3)
EMA_NAMES = tuple(f"ema{n}" for n in EMA_WINDOWS)

# Shown as the headline metric strip on the summary card, in this order.
KEY_METRICS = ["market_cap", "pe", "pb", "dividend_yield", "roe", "roce", "debt_to_equity",
               "sales_cagr", "profit_cagr", "operating_margin", "ev_ebitda", "dividend_payout"]


from .screener import compute as screener_compute  # noqa: E402


def _rows(payload: Any, key: str = "financials") -> List[dict]:
    if isinstance(payload, dict):
        value = payload.get(key)
        return value if isinstance(value, list) else []
    return payload if isinstance(payload, list) else []


def _ordered_rows(rows: List[dict]) -> List[dict]:
    return sorted(rows, key=lambda r: r.get("year") or 0)


def _present(payload: Any) -> bool:
    if isinstance(payload, dict):
        return any(v not in (None, [], {}, "") for v in payload.values())
    return bool(payload)


def build(bundle: Dict[str, Any], now: Optional[datetime] = None) -> Dict[str, dict]:
    symbol = str(bundle["symbol"]).upper()
    statement = bundle.get("statement") or "consolidated"
    generated_at = (now or datetime.now(timezone.utc)).replace(microsecond=0).isoformat()

    # ---------------------------------------------------------------- statements
    pl_rows = _rows(bundle.get("pl_annual"))
    pl_q_rows = _rows(bundle.get("pl_quarterly"))
    # 22 Dec 2026 (for #899): a lender by its kind (IRFC: lease income, not "interest earned") has its rows marked, so its operating profit is
    # struck after interest like any lender's (statements.financier, lender_row)
    if statements.financier(((bundle.get("profile") or {}) if isinstance(bundle.get("profile"), dict) else {}).get("sector"), pl_rows or pl_q_rows):
        pl_rows = [{**r, "_lender": True} if isinstance(r, dict) else r for r in pl_rows]
        pl_q_rows = [{**r, "_lender": True} if isinstance(r, dict) else r for r in pl_q_rows]
    pl = statements.profit_and_loss(pl_rows, "yearly")
    bs = statements.balance_sheet(_rows(bundle.get("bs_annual")), "yearly")
    bs = sanity.guard_bs(bs, pl)[0]   # 22 Dec 2026, rule 4: a balance-sheet year in the wrong unit is withheld with its reason (normalize/sanity.py)
    pl = sanity.guard_latest_pl(pl, bs)[0]   # 23 Dec 2026, rule 4b: the latest year's profit and loss, when its balance sheet was withheld with it
    cf = statements.cash_flow(_rows(bundle.get("cf_annual")), "yearly")
    pl = sanity.guard_far_years(pl, bs)[0]   # 23 Dec 2026, rule 5: years in a far unit (Glittek's FY19-FY21, about 100,000 times) in every table
    cf = sanity.guard_far_years(cf, bs)[0]
    pl_q = statements.profit_and_loss(pl_q_rows, "quarterly")

    # ---------------------------------------------------------------- market
    prof = market.profile(bundle.get("profile"), bundle.get("symbol_row"))
    history = market.price_history(bundle.get("daily_quotes"))
    # task #923, B2: never an older price than the stored report holds, nor one older than the last official candle (market.newest_quote)
    live, quote_from = market.newest_quote(market.quote(bundle.get("quote"), symbol), bundle.get("heldQuote"), history)
    if quote_from:
        logging.getLogger("finlit.snapshot").info("%s: the quote is the %s one (the provider's was older or had no time)", symbol, "stored report's" if quote_from == "held" else "last candle's")
    # task #935: a share count settled from the company's filing replaces the provider's, in the held quote too; the profile's figure rests on the same count
    settled = settled_shares.covers(symbol)
    if settled:
        live, prof["marketCapCr"] = settled_shares.on_quote(live, symbol), None
    price = live.get("price") or market.latest_close(history)
    live_day = parse_date(live.get("asOf"))
    if live_day and live_day.year < 1990:  # FinEdge sends 0001-01-01 for quotes it has no date for
        live_day = None
    as_of: Optional[date] = live_day or (parse_date(history["t"][-1]) if history["t"] else None)
    # The stored chart sections (price-<range>) are built from the official daily candles only (task #394, developer file 37, F2): a report built
    # during market hours used to keep the live quote as a part-day candle in its chart until the next rebuild (Abbott India 23 Nov at 10:38).
    official = {k: (list(v) if isinstance(v, list) else v) for k, v in history.items()}
    # The live quote is newer than the last daily bar (end-of-day files land after the close). Add it as
    # a provisional bar so the header price, chart, returns and technicals all agree with each other.
    provisional = _append_live_bar(history, live, as_of)
    last_day = parse_date(history["t"][-1]) if history["t"] else None
    actions = events.corporate_actions(bundle.get("dividends"), bundle.get("corporate_actions"))
    # task #812 follow-up: no average, RSI or 52-week figure across a one-day break nothing explains (blank with its reason, as returns)
    technical = indicators.technical_snapshot(history["c"], history["t"], actions)
    dividend_yield = returns.dividend_yield_ttm(actions, price, as_of)
    trailing = returns.trailing_returns(history, actions)
    holding = ownership.shareholding(bundle.get("shareholding"))

    # ---------------------------------------------------------------- ratios & derived metrics
    family_payloads = {
        "pr": bundle.get("ratios_pr"), "le": bundle.get("ratios_le"), "li": bundle.get("ratios_li"),
        "ef": bundle.get("ratios_ef"), "basic": bundle.get("basic"), "gr": bundle.get("growth"),
    }
    fy_month = statements.fiscal_year_end_month(pl)   # March for most companies; December and others keep their own yearly ratio rows
    year_labels = statements.year_label_map(pl)      # task #789: a company that moved its year end: ratio years named as its statements name them
    first_pass = ratios.build_ratios(family_payloads, fy_month=fy_month, year_labels=year_labels)
    # ONE market cap for the whole page: FinEdge's live quote figure (price x shares, "Today") when it sends one, else the profile's. The profile
    # figure is a stale daily file (RELIANCE: 16.79 lakh Cr against 16.02 lakh Cr at the quote's price), and the company's own older site shows the
    # quote's figure too. Profile card, quote, ratio strip, score inputs and screener metrics all read this one number.
    # 0 is not a market cap (task #542, M70): FinEdge's profile sends 0.0 when it has none (SWARAJ), and stored as 0 it left the company with no size
    market_cap = live.get("marketCapCr") or prof.get("marketCapCr") or None
    cap_source = "quote" if live.get("marketCapCr") else ("profile" if prof.get("marketCapCr") else None)
    if market_cap:
        prof["marketCapCr"] = live["marketCapCr"] = market_cap
        prof["marketCapSource"] = cap_source
    if settled:
        _, prof["marketCapSource"], prof["marketCapNote"] = settled_shares.value(symbol, live.get("price"))
        prof["marketCapShares"] = settled_shares.ROWS[symbol.upper()].full      # this report is built on that count (settled_shares.built)
    lender = statements.is_bank(pl_rows)
    computed = derived.compute(statements.calc_view(pl), bs, cf, first_pass["latest"], bundle.get("basic"), market_cap, dividend_yield, lender, statements.calc_view(pl_q))
    growth_from_quarter = computed.pop("growth_basis", None) == "quarter"
    # FinEdge's own P/E, P/B, P/S and P/FCF (its daily price-ratio file, as sent) win; ours are only a labelled fallback for a ratio it sent none for.
    provider_val = ratios.price_ratio_latest(bundle.get("daily_price_ratios"))
    provider_asof = parse_date(provider_val.pop("asOf", None))
    if settled:                       # the provider's own multiples rest on the share count that was set aside: FinLit works them out
        provider_val = {k: None for k in provider_val}
    fallback_val, fallback_notes = _fallback_valuation(market_cap, pl, pl_q, bs, cf, {k for k, v in provider_val.items() if v is not None})
    computed.update({k: v for k, v in fallback_val.items() if v is not None})
    dividends_fy = events.dividends_by_fiscal_year(actions)
    # task #907: "the latest year" is the newest year that is not blanked as a copy of an earlier one (FY26 equal to FY25 -> FY25), so a margin
    # worked out from FY25's figures is never labelled FY26
    fy = statements.last_filled_period(pl) or (pl.get("periods") or [None])[-1]
    computed["dividend_payout"] = _payout(dividends_fy, pl, fy)
    years = computed.get("sales_cagr_years")
    derived_periods = {
        **fallback_periods(fallback_val, pl, pl_q, bs, cf),
        "dividend_yield": "TTM", "ev_ebitda": "TTM",
        **{k: fy for k in ("opm", "npm", "cfo_to_pat", "fcf_to_pat", "sales_growth_latest", "profit_growth_latest",
                           "dividend_payout") if fy},
        "liabilities_to_assets": (bs.get("periods") or [None])[-1],
        "revenue_cagr_3y": "3Y", "revenue_cagr_5y": "5Y",
        "sales_cagr": f"{years}Y" if years else None, "profit_cagr": f"{computed.get('profit_cagr_years')}Y" if computed.get("profit_cagr_years") else None,
    }
    if growth_from_quarter:   # growth measured over one quarter says so, instead of passing for a full-year figure
        derived_periods.update({"sales_growth_latest": "Latest quarter vs year ago", "profit_growth_latest": "Latest quarter vs year ago"})
    as_of_text = f"As of {day_text(provider_asof)}" if provider_asof else "Latest"   # task #542: "As of 4 Dec 2026", not "As of 04 Dec 2026"
    provider_periods = {k: as_of_text for k in provider_val} | {"market_cap": "Today" if cap_source == "quote" else "Company profile"}
    notes_for = dict(fallback_notes)
    if computed.get("dividend_yield") is not None:   # FinEdge sends no yield for a company: it is worked out from FinEdge's own dividend history
        notes_for["dividend_yield"] = ("FinEdge sends no dividend yield; worked out by FinLit as the dividends FinEdge lists for the last 12 months divided by the price."
                                       if computed["dividend_yield"] else "FinEdge lists no dividend paid in the last 12 months, so the yield is 0.")
    if computed.get("ev_ebitda") is not None:
        notes_for["ev_ebitda"] = "FinEdge sends no EV/EBITDA; worked out by FinLit as (market cap + borrowings - cash) divided by FinEdge's trailing-twelve-month EBITDA."
    ratio_view = ratios.build_ratios(family_payloads, computed, {k: v for k, v in derived_periods.items() if v}, fy_month=fy_month, year_labels=year_labels,
                                     provider={**provider_val, "market_cap": market_cap}, provider_periods=provider_periods, fallback_notes=notes_for)
    _fill_profitability(ratio_view, pl, bs, lender)
    payout_history(ratio_view, events.dividends_by_fiscal_year(actions, years=PAYOUT_HISTORY_YEARS), pl)   # #899: one value a year, one definition
    _roe_sign(ratio_view, pl, bs)
    _adjust_for_discontinued(ratio_view, pl, pl_q, bs, market_cap)
    _pe_basis(ratio_view, pl_q, statement, pl)
    _apply_applicability(ratio_view, lender, statements.latest(bs, "total_equity"))
    ratio_view["blanks"] = _valuation_blanks(ratio_view, provider_val, market_cap, lender, statements.latest(bs, "total_equity"))
    finlit_roce(ratio_view, pl, pl_q, bs, lender, symbol, (now or datetime.now(timezone.utc)).date(),   # 27 Dec 2026: FinLit's own ROCE, one basis
                bundle.get("bs_newest_filed"), serve=bool(bundle.get("roce_finlit_on")))       # served only once the switch is on
    settled_shares.on_ratios(ratio_view, symbol, live.get("price"))     # task #935
    if settled and not market_cap:
        computed.update({k: None for k in settled_shares.MULTIPLES})
    _de_checks(ratio_view, bs, symbol, pl_q)   # 22 Dec 2026: debt / equity against the company's own balance sheet (insurers, negative equity, a later balance sheet)
    _days_bound(ratio_view)   # 22 Dec 2026: a days figure over ten years (receivables of 1,620 Cr on revenue of 12 Cr) is not shown, with its reason
    ratio_view.pop("_pe_loss", None)
    ratio_view.pop("_pe_loss_year", None)
    sanity.blank_ratio_view(ratio_view, pl)   # task #789: margins and revenue growth of a negative-revenue year: "not meaningful with negative revenue"
    _history_ends(ratio_view, pl)              # #899: each ratio year's end date, so the page shows "year to Sep 2026" beside a non-March year
    # 27 Dec 2026 (coordinator; ANSWER-FORMAT on Vodafone Idea): whether one-off items are inside the P/E and the ROCE shown, on their own inputs
    # (finlit/oneoff.py); the figures are never changed, the page adds one line beside each (the entry's "line", "some" and "most" only)
    ratio_view["oneOff"] = oneoff.with_lines(oneoff.one_off(pl, pl_q, bs, ratio_view.get("latest") or {}, market_cap, pl_rows, pl_q_rows,
                                                           _sheet_capital(bundle.get("bs_newest_filed"))))

    metrics: Dict[str, Optional[float]] = {k: v["value"] for k, v in ratio_view["latest"].items()}
    metrics.update({k: v for k, v in computed.items() if v is not None})
    metrics.update({k: technical.get(k) for k in ("vsEma50Pct", "vsEma200Pct", "rsi14")})

    score, notes, thesis = iq_view(metrics, holding.get("latest") or [], lender=lender, annual=len(pl.get("periods") or []),
                                   quarterly=len(pl_q.get("periods") or []), days=len(history["t"]))
    peers = events.peer_symbols(bundle.get("peers"), symbol)

    # ---------------------------------------------------------------- data quality
    expected = ("profile", "quote", "pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "daily_quotes",
                "ratios_pr", "shareholding")
    quality = {
        "missing": [k for k in expected if not _present(bundle.get(k))],
        "notes": ([bundle["_history_note"]] if bundle.get("_history_note") else []) + ratio_view.get("notes", [])
                 + ([technical["notShown"]["why"]] if technical.get("notShown") else []),     # task #812 follow-up: why an average is blank
        "provisionalLastBar": provisional,
        "removedBadTicks": history["removedBadTicks"],
        "statement": statement,
        "isBank": lender,
        "priceAsOf": history["t"][-1] if history["t"] else None,
        "fundamentalsAsOf": fy,
        # task #907: periods shown blank because their figures equal an earlier period's (normalize/duplicates.py): each with its reason
        "duplicatePeriods": [{"table": t, **b} for t, tbl in (("yearly pl", pl), ("yearly bs", bs), ("yearly cf", cf), ("quarterly pl", pl_q))
                             for b in tbl.get("blanked") or []],
        # Cross-checks of the statements against their own components (empty when everything ties out), see normalize/statements.py
        "plReconcile": statements.reconcile(pl_rows),
        "epsSignRepaired": pl.get("epsSignRepaired") or [],
        # Sections filled from the secondary data source because the main provider had none ({} = everything is from the main provider)
        "secondarySource": bundle.get("_source") or {},
        "sourceDisagreements": bundle.get("_reconcile") or [],
        # task #923: quarters read from the company's own results filings: {"filled": [period ends the provider copy lacked], "changed": ["period
        # end: fields" the filing's own column gave differently, each logged in filing_statement_changes]} ({} = none)
        "filingQuarters": bundle.get("_filing") or {},
        # and the years of the balance sheet ("bs") and cash flow ("cf") read from them: {"filled", "replaced", "borrowingsBasis", "definition",
        # "providerYears" once the provider's feed has ended} ({} = none)
        "filingYears": bundle.get("_filingYears") or {},
        # Years where consolidated and standalone revenue differ by more than 1% (the worker fetches the other basis when it can)
        "basisGaps": statements.basis_gaps(pl_rows, _rows(bundle.get("pl_annual_standalone"))) if statement == "consolidated" and bundle.get("pl_annual_standalone") else [],
        # task #789 (data faults): figures shown blank with their reason (a likely unit slip), periods noted "negative revenue as reported by the
        # company" (their ratios blank, normalize/sanity.py), and a newest stored quarter three or more quarters behind the results due (null when current)
        "withheldFigures": [{"table": t, **e} for t, tbl in (("yearly", pl), ("quarterly", pl_q)) for e in tbl.get("withheld") or []],
        "flaggedFigures": [{"table": t, **e} for t, tbl in (("yearly", pl), ("quarterly", pl_q)) for e in tbl.get("flagged") or []],
        "staleQuarters": sanity.stale_quarters(pl_q, ((now or datetime.now(timezone.utc)) + timedelta(hours=5, minutes=30)).date()),
    }
    choice = bundle.get("basisChoice")
    if choice:   # consolidated statements were out of date: every figure on the report is from the standalone ones, said in plain words
        def _mon(iso):
            d = parse_date(iso)
            return d.strftime("%b %Y") if d else None
        stops = _mon(choice.get("consolidatedLatestQuarter")) or _mon(choice.get("consolidatedLatestYear"))
        quality["basis"] = {"chosen": "standalone", "requested": "consolidated", "reason": "stale_consolidated", **{k: v for k, v in choice.items() if k not in ("chosen", "requested", "reason")}}
        quality["notes"] = [*quality["notes"], f"Consolidated statements stop at {stops}; figures shown are standalone, which are up to date." if stops else "Consolidated statements are out of date; figures shown are standalone, which are up to date."]
    if quality["plReconcile"]:
        logging.getLogger("finlit.snapshot").warning("P&L does not tie out for %s: %s", symbol, quality["plReconcile"][:6])
    if quality["basisGaps"]:
        logging.getLogger("finlit.snapshot").warning("consolidated vs standalone revenue differ >1%% for %s: %s", symbol, quality["basisGaps"])

    meta = {"symbol": symbol, "statement": statement, "generatedAt": generated_at,
            "version": SNAPSHOT_VERSION, "scoreModel": score["model"], "lenderOp": LENDER_OP, "lenderRule": LENDER_RULE,
            # task #899: built from FinLit's stored copy of FinEdge's answers: the day the oldest statement or shareholding answer in it was fetched
            **({"providerAsOf": bundle["storedAsOf"]} if bundle.get("storedAsOf") else {})}

    one_year = market.slice_since(history, f"{(last_day or date.today()).year - 1}-{(last_day or date.today()):%m-%d}")
    spark = market.weekly(one_year)
    # the quote's own 52-week range when it sends one; else the year's closes, never across a one-day break nothing explains (task #812 follow-up)
    year_cut = indicators.segment(one_year["t"], one_year["c"], actions)[2] if one_year["c"] else None
    range52 = {
        "high": live.get("high52") or (max(one_year["c"]) if one_year["c"] and not year_cut else None),
        "low": live.get("low52") or (min(one_year["c"]) if one_year["c"] and not year_cut else None),
    }

    key_metrics = []
    for key in KEY_METRICS:
        entry = ratio_view["latest"].get(key)
        if entry:
            key_metrics.append({"key": key, "value": entry["value"], "unit": entry.get("unit"),
                                "label": entry.get("label"), "period": entry.get("period"), **({"basis": entry["basis"]} if entry.get("basis") else {})})

    if pl_rows and not (pl.get("rows") or {}).get("revenue"):   # the provider has results but none of the lines we know for sales: say so, so the mapping can be added
        quality["notes"] = [*quality.get("notes", []), "Sales could not be read from this company's results format."]
        logging.getLogger("finlit.snapshot").warning("revenue not mapped for %s; fields: %s", symbol, sorted(k for k, v in _ordered_rows(pl_rows)[-1].items() if v not in (None, 0, ""))[:40])

    summary = {
        "meta": meta,
        "profile": prof,
        "quote": {**live, "price": price, "asOf": live.get("asOf") or quality["priceAsOf"]},
        "range52": range52,
        "sparkline": {"t": spark["t"], "c": spark["c"]},
        "score": {**score_block(score), "asOf": score_as_of(generated_at, quality.get("fundamentalsAsOf"), live.get("asOf") or quality["priceAsOf"], generated_at, False)},
        "thesis": thesis,
        "iqInputs": iq_inputs(metrics, lender=lender, annual=len(pl.get("periods") or []), quarterly=len(pl_q.get("periods") or [])),
        "strengths": notes["strengths"],
        "watchouts": notes["watchouts"],
        "keyMetrics": key_metrics,
        "returns": trailing,
        "dataQuality": quality,
    }

    financials = {"meta": meta, "unit": "Cr", "yearly": {"pl": pl, "bs": bs, "cf": cf}, "quarterly": {"pl": pl_q}}

    ratio_section = {
        "meta": meta,
        **ratio_view,
        "valuationHistory": ratios.valuation_history(bundle.get("annual_price_ratios")),
        "score": score,  # full pillar inputs for the "how this score is built" drawer
        "glossary": {k: describe(k) for k in {*ratio_view["latest"], *ratio_view["history"]["rows"], "rsi14", *(i["key"] for p in score["pillars"] for i in p["inputs"])}},
    }

    price_section = {"meta": meta, "daily": history, "technical": technical, "returns": trailing}

    events_section = {
        "meta": meta,
        "actions": actions,
        "dividendsByFY": dividends_fy,
        "dividendYieldTtm": dividend_yield,
        "announcements": events.announcements(bundle.get("announcements")),
    }

    # Moving averages are computed once on the full daily history, then sampled on each range's dates, so a 1M chart still shows a true
    # 200-day average. The chart sections read the official candles only (F2 above): no part-day candle, whatever the hour of the build.
    source = bundle.get("price_source")
    # The chart's own technical block reads the same official closes as its candles (the nightly price_sections job writes it the same way);
    # the report's technical view (summary, score, price section) keeps the live quote as before.
    chart_technical = indicators.technical_snapshot(official["c"], official["t"], actions) if provisional else technical
    held = [d for d in (source.get("from"), source.get("to")) if d] if isinstance(source, dict) else []   # the exchange candles held (candles.apply)
    ranges = chart_sections(official, meta, chart_technical, source.get("exchange") if isinstance(source, dict) else None, held if len(held) == 2 else None)

    sections = {
        **ranges,
        "summary": summary,
        "financials": financials,
        "ratios": ratio_section,
        "price": price_section,
        "ownership": {"meta": meta, **holding},
        "events": events_section,
        "segments": {"meta": meta, **events.segments(bundle.get("segments"))},
        "peers": {"meta": meta, "symbols": peers},
        "stats": {"meta": meta, **_stats(history, actions)},
    }
    summary["dataQuality"]["checks"] = quality_checks.run(sections, today=(now or datetime.now(timezone.utc)).date())
    quality_checks.withhold_unbelievable(summary, summary["dataQuality"]["checks"])      # a figure the checks cannot stand behind is blanked with its reason
    summary["dataQuality"]["coverage"] = coverage.assess(bundle, sections)   # what the provider sent against what this report shows
    # #899 (after FinEdge's access ends): a standing note that splits and bonuses after its last day are not in the data, and each fall in the
    # company's own closes after that date that no recorded action explains, named (candles.unadjusted_after)
    when = (now or datetime.now(timezone.utc))
    if when.astimezone(timezone.utc).date() > candles.ACTIONS_SOURCE_ENDS:
        events_section["actionsNote"] = candles.ACTIONS_NOTE
    flagged = candles.unadjusted_after(symbol, official.get("t") or [], official.get("c") or [])
    if flagged:
        events_section["unadjustedFalls"] = flagged
        summary["dataQuality"]["notes"] = [*summary["dataQuality"].get("notes", []), *(
            f"The price fell {f['fall']}% on {f['day']} and no split or bonus is on record for it: if it was one, the prices before it are not "
            "adjusted yet" for f in flagged)]
    if bundle.get("_source"):
        summary["dataQuality"]["notes"] = [*summary["dataQuality"].get("notes", []), "Some figures come from our secondary data source."]
        summary["dataQuality"]["coverage"]["reasons"].append("complete via secondary source: " + ", ".join(sorted(bundle["_source"])))
    return sections


# Ratios that mean nothing for a lender (a bank or NBFC): its "debt" is its raw material, it has no gross margin or working capital,
# and its operating cash flow moves with deposits and loans. They are neither shown nor scored for lenders. Task #789: the provider's operating
# margin is before interest for an NBFC (97% at Power Finance Corporation); a lender's operating margin is FinLit's own (opm, from its results,
# after interest).
NOT_FOR_LENDERS = ("operating_margin", "gross_margin", "ebitda_margin", "ebit_margin", "current_ratio", "quick_ratio", "asset_turnover", "debt_to_equity", "lt_debt_to_equity",
                   "debt_to_assets", "interest_coverage", "debt_to_fcf", "debtor_days", "inventory_days", "payable_days", "cash_conversion_cycle",
                   "cfo_to_pat", "fcf_to_pat", "ev_ebitda", "pfcf", "liabilities_to_assets")
# With zero or negative equity these ratios flip sign or explode and say the opposite of the truth.
NOT_FOR_NEGATIVE_EQUITY = ("roe", "debt_to_equity", "lt_debt_to_equity", "financial_leverage", "pb")


def _history_ends(ratio_view: dict, pl: dict) -> None:
    """#899 (22 Dec 2026): the ratio history's period end per year, from the statements' year of the same name (None for TTM or a year the
    statements do not hold), so a page can say "FY26, year to Sep 2026" beside a year that does not end in March, as it does for the statements."""
    hist = ratio_view.get("history")
    if not isinstance(hist, dict):
        return
    ends = dict(zip(pl.get("periods") or [], pl.get("periodEnds") or []))
    hist["periodEnds"] = [ends.get(p) for p in hist.get("periods") or []]


def _apply_applicability(ratio_view: dict, lender: bool, equity: Optional[float]) -> None:
    drop = set(NOT_FOR_LENDERS if lender else ()) | set(NOT_FOR_NEGATIVE_EQUITY if equity is not None and equity <= 0 else ())
    if not drop:
        return
    for k in drop:
        ratio_view["latest"].pop(k, None)
        ratio_view["history"]["rows"].pop(k, None)
    for g in ratio_view.get("groups", []):
        g["keys"] = [k for k in g["keys"] if k not in drop]


# ------------------------------------------------------------------------------------------------ FinLit's own ROCE (27 Dec 2026, coordinator)
# The provider's ROCE is RIGHT on its own basis: the last four quarters' profit before tax + finance costs over total assets less current
# liabilities at the newest half-year balance sheet (30 Sep 2026). Read from four companies' own Q2 FY27 filings stored by FinLit, it reproduces
# to the hundredth: IKS 12.17, CPPLUS 21.42, VEDL 51.73, GABRIEL 9.94 (tests/test_finlit_roce.py FOUR). Each had bought, raised or split off
# capital since March, which is why no basis on FinLit's 31 Mar balance sheet gives it. Its file will not be refreshed once the provider stops
# (22 Jan 2027 in the code, provisional), so FinLit works out its own on the same basis wherever it holds the half-year sheet:
#   latest  - rule C: the last four quarters' PBT + finance costs over the capital of the newest sheet held (RESULTS-READER's filed half-year
#             sheet, resultsread/statements.newest_sheet), only when that sheet is dated on or after the quarters' last half-year end; rule B
#             otherwise: the latest full year, profit and capital of one date, labelled "FY26 · year to Mar 2026" (also where capital moved by
#             more than a third between the year end and the half-year sheet, or where four quarters aren't held); never four quarters over an
#             older capital
#   history - whole years only: each year's PBT + finance costs over that year's end capital (the latest figure is never drawn as one more year)
#   blank, with the reason - banks and other lenders, insurers, capital zero or negative, statements over 18 months old, the quarters FinLit
#             holds incomplete; a loss stands negative.
# Nothing a member sees changes until the switch (feature_flags "roce_finlit", finlit/roce_switch.py): until then the provider's figure is served
# everywhere and FinLit's is stored beside it, unserved ("roceFinlit"). FINLIT_ROCE_BASIS=provider stops working out FinLit's at all.
ROCE_BASIS = os.getenv("FINLIT_ROCE_BASIS", "finlit")
ROCE_STALE_DAYS = 548                 # 18 months
ROCE_LENDER = "ROCE is not shown for banks and other lenders: their borrowings are their raw material, so capital employed has no meaning."
ROCE_INSURER = "ROCE is not shown for insurers: their liabilities are mostly policyholders' money, not capital employed."
ROCE_NO_CAPITAL = "No ROCE: total assets less current liabilities at {at} is zero or negative (₹{cap} crore), so there is no capital to measure against."
ROCE_STALE = "No ROCE: the newest statements FinLit holds end on {at}, more than 18 months ago."
ROCE_NO_INPUTS = "No ROCE: FinLit does not hold the profit, finance costs and balance sheet it is worked out from."
ROCE_INCOMPLETE = "No ROCE: the quarters FinLit holds are incomplete, so the last twelve months can't be added up."
ROCE_ENTRY = {"label": "ROCE", "unit": "%", "better": "higher", "group": "returns"}


def _sheet_capital(sheet: Optional[dict]) -> Optional[float]:
    """Total assets less current liabilities of a filed balance sheet (resultsread/statements.newest_sheet), in crore, or None."""
    try:
        return round((float(sheet["assets"]) - float(sheet["currentLiabilities"])) / 1e7, 2) if sheet else None
    except (KeyError, TypeError, ValueError):
        return None


def _end_date(table: dict, i: int = -1) -> Optional[date]:
    ends = table.get("periodEnds") or []
    try:
        return parse_date(ends[i]) if ends else None
    except IndexError:
        return None


def _half_year_end(d: date) -> date:
    """The half-year end (31 Mar or 30 Sep) on or before a date: the balance sheet the four quarters to that date are measured on."""
    if (d.month, d.day) >= (9, 30):
        return date(d.year, 9, 30)
    if (d.month, d.day) >= (3, 31):
        return date(d.year, 3, 31)
    return date(d.year - 1, 9, 30)


def _twelve_months(pl_q: dict) -> int:
    """How many of the newest periods make up the last twelve months: 4 when the last four quarter ends are consecutive (about three months
    apart), 2 when the table holds half-years only (every end about six months apart, a half-yearly filer), else 0 (a missing quarter between
    held ones never makes a year of 15 or 24 months)."""
    ends = [parse_date(e) if e else None for e in (pl_q.get("periodEnds") or [])]
    if len(ends) >= 4 and None not in ends[-4:] and all(80 <= (ends[i] - ends[i - 1]).days <= 100 for i in range(len(ends) - 3, len(ends))):
        return 4
    known = [e for e in ends if e]
    if len(known) >= 2 and len(known) == len(ends) and all(170 <= (known[i] - known[i - 1]).days <= 195 for i in range(1, len(known))):
        return 2
    return 0


def _quarters_incomplete(pl_q: dict) -> bool:
    """A gap of ours in the quarterly table (27 Dec 2026, coordinator): quarters held without a profit-before-tax row, a quarter missing between
    held ones, or a blank quarter among the newest four. Not a gap: no quarters at all, or fewer than four consecutive ones (a new listing), or
    half-years only."""
    ends = [parse_date(e) if e else None for e in (pl_q.get("periodEnds") or [])]
    if not ends:
        return False
    pbt = (pl_q.get("rows") or {}).get("profit_before_tax")
    if not pbt:
        return True
    if _twelve_months(pl_q) == 2:
        return False
    newest = [e for e in ends if e][-4:]                       # only the newest quarters matter: an old gap doesn't stop the last twelve months
    if any((newest[i] - newest[i - 1]).days > 100 for i in range(1, len(newest))):
        return True
    return None in pbt[-4:]


def finlit_roce(ratio_view: dict, pl: dict, pl_q: dict, bs: dict, lender: bool, symbol: str, today: date,
                newest_sheet: Optional[dict] = None, serve: bool = False) -> None:
    """FinLit's own ROCE, worked out at every build and stored beside the served one as ratio_view["roceFinlit"] = {"latest": entry or None,
    "blank": reason or None, "history": row or None}. Nothing served changes (27 Dec 2026, coordinator: merging changes nothing for a member)
    until the switch (feature_flags "roce_finlit", passed in as `serve`): then the latest entry, the history row and the blank reason are
    FinLit's, and the provider's figure is kept beside as ratio_view["roceProvider"] (never served). Pure on its inputs."""
    if ROCE_BASIS == "provider":
        return
    old = (ratio_view.get("latest") or {}).get("roce")
    old_row = ((ratio_view.get("history") or {}).get("rows") or {}).get("roce")
    work = {"latest": {"roce": dict(old)} if isinstance(old, dict) else {},
            "history": {"periods": list((ratio_view.get("history") or {}).get("periods") or []), "rows": {"roce": list(old_row)} if old_row else {}},
            "blanks": {}, "groups": [{"id": "returns", "keys": ["roce"]}]}
    _finlit_roce_work(work, pl, pl_q, bs, lender, symbol, today, newest_sheet)
    mine = {"latest": work["latest"].get("roce"), "blank": work["blanks"].get("roce"), "history": work["history"]["rows"].get("roce")}
    ratio_view["roceFinlit"] = mine
    if not serve:
        return
    latest, hrows = ratio_view.setdefault("latest", {}), ratio_view.setdefault("history", {}).setdefault("rows", {})
    blanks = ratio_view.setdefault("blanks", {})
    ratio_view["roceProvider"] = {"value": (old or {}).get("value"), "period": (old or {}).get("period"), "history": list(old_row or [])}
    if mine["latest"]:
        latest["roce"] = mine["latest"]
        blanks.pop("roce", None)
    else:
        latest.pop("roce", None)
        if mine["blank"]:
            blanks["roce"] = mine["blank"]
    if mine["history"]:
        hrows["roce"] = mine["history"]
    else:
        hrows.pop("roce", None)
    groups = ratio_view.setdefault("groups", [])
    for g in groups:   # a group never lists a ratio the page has no figure for
        g["keys"] = [k for k in g.get("keys") or [] if k != "roce" or mine["latest"]]
    if mine["latest"] and not any("roce" in (g.get("keys") or []) for g in groups):
        g = next((g for g in groups if g.get("id") == "returns"), None)
        if g is not None:
            g.setdefault("keys", []).append("roce")


def _finlit_roce_work(ratio_view: dict, pl: dict, pl_q: dict, bs: dict, lender: bool, symbol: str, today: date,
                      newest_sheet: Optional[dict] = None) -> None:
    """The working of finlit_roce on a scratch copy (latest, history row, blank reason)."""
    latest, hist = ratio_view.setdefault("latest", {}), ratio_view.setdefault("history", {})
    hrows, periods = hist.setdefault("rows", {}), hist.get("periods") or []
    blanks = ratio_view.setdefault("blanks", {})
    old = latest.get("roce") or {}
    # the provider's figure is kept beside FinLit's (never shown; entitlements drops it from every answer) so that the screener, medians,
    # presets and scores can stay on one basis until most rows carry FinLit's (screener/data.py ROCE_SWITCH_SHARE)
    ratio_view["roceProvider"] = {"value": old.get("value"), "period": old.get("period"), "history": list(hrows.get("roce") or [])}

    def drop(reason: str) -> None:
        latest.pop("roce", None)
        hrows.pop("roce", None)
        blanks["roce"] = reason
        for g in ratio_view.get("groups") or []:   # a group never lists a ratio the page has no figure for
            g["keys"] = [k for k in g.get("keys") or [] if k != "roce"]
    try:
        from . import taxonomy
        insurer = taxonomy.classify(symbol).get("industry") == "Insurance" and symbol.upper() not in NOT_UNDERWRITERS
    except Exception:
        insurer = False
    if lender or insurer:
        return drop(ROCE_LENDER if lender else ROCE_INSURER)

    def col(table: dict, key: str) -> Dict[str, Optional[float]]:
        return dict(zip(table.get("periods") or [], (table.get("rows") or {}).get(key) or []))
    pbt, fin = col(pl, "profit_before_tax"), col(pl, "finance_costs")
    ta, cl = col(bs, "total_assets"), col(bs, "current_liabilities")

    def year(p: str) -> Optional[float]:
        if pbt.get(p) is None or ta.get(p) is None or cl.get(p) is None or ta[p] - cl[p] <= 0:
            return None
        return round((pbt[p] + (fin.get(p) or 0)) / (ta[p] - cl[p]) * 100, 2)
    # history: whole years, each over its own year-end capital
    row = [year(p) for p in periods]
    if any(v is not None for v in row):
        hrows["roce"] = row
    else:
        hrows.pop("roce", None)

    bs_periods = bs.get("periods") or []
    cap_p = next((p for p in reversed(bs_periods) if ta.get(p) is not None and cl.get(p) is not None), None)
    if cap_p is None:
        return drop(ROCE_NO_INPUTS)
    cap_end = _end_date(bs, bs_periods.index(cap_p))
    cap_at = day_text(cap_end) if cap_end else cap_p
    capital = ta[cap_p] - cl[cap_p]
    ann_capital, ann_at = capital, cap_at
    sheet_capital = None
    # the newest balance sheet a results filing printed (the half-year statement of assets and liabilities, read by RESULTS-READER:
    # resultsread/statements.newest_sheet), when newer than the yearly one: the capital moves to it, with its date
    sheet_end = parse_date((newest_sheet or {}).get("period_end"))
    if sheet_end and (not cap_end or sheet_end > cap_end) and (newest_sheet or {}).get("assets") is not None and newest_sheet.get("currentLiabilities") is not None:
        capital = sheet_capital = round((float(newest_sheet["assets"]) - float(newest_sheet["currentLiabilities"])) / 1e7, 2)
        cap_end, cap_at = sheet_end, day_text(sheet_end)
    qrows = pl_q.get("rows") or {}
    q_end = _end_date(pl_q)
    n_twelve = _twelve_months(pl_q)        # 4 consecutive quarters, or 2 consecutive half-years (a half-yearly filer), else 0
    qp = (qrows.get("profit_before_tax") or [])[-n_twelve:] if n_twelve else []
    qe = (qrows.get("finance_costs") or [])[-n_twelve:] if n_twelve else []
    newest = max([d for d in (cap_end, q_end) if d] or [None]) if (cap_end or q_end) else None
    if newest and (today - newest).days > ROCE_STALE_DAYS:
        return drop(ROCE_STALE.format(at=day_text(newest)))
    if capital <= 0:
        return drop(ROCE_NO_CAPITAL.format(at=cap_at, cap=f"{capital:,.2f}"))
    twelve = bool(n_twelve and len(qp) == n_twelve and None not in qp and q_end and (today - q_end).days <= ROCE_STALE_DAYS)
    half_end = _half_year_end(q_end) if q_end else None
    why_year = None
    if twelve and half_end and (not cap_end or cap_end < half_end):
        # rule C needs the capital of the four quarters' last half-year end; without that sheet, the full year, profit and capital of one date
        why_year = f"FinLit holds no balance sheet for {day_text(half_end)}, so the latest full year is shown, profit and capital of the same date."
    elif twelve and sheet_capital is not None and ann_capital > 0 and abs(sheet_capital - ann_capital) > ann_capital / 3:
        # bought, raised or split off since the year end: four quarters' profit earned on one capital over another misleads either way
        why_year = (f"Capital changed by more than a third between {ann_at} and {cap_at} (₹{ann_capital:,.2f} crore to ₹{sheet_capital:,.2f} "
                    "crore), so the latest full year is shown, profit and capital of the same date.")
    if twelve and not why_year:
        ebit = sum(qp) + sum(x or 0 for x in qe)
        to = (pl_q.get("periods") or [""])[-1]
        span = "four quarters" if n_twelve == 4 else "two half-years"
        value, period, code = round(ebit / capital * 100, 2), "TTM", "C"
        note = (f"FinLit's ROCE: profit before tax plus finance costs for the {span} to {to} (₹{ebit:,.2f} crore), over total assets "
                f"less current liabilities at {cap_at} (₹{capital:,.2f} crore).")
        basis = f"{span.capitalize()} to {to} · capital at {cap_at}"
    elif not twelve and _quarters_incomplete(pl_q):
        return drop(ROCE_INCOMPLETE)
    else:
        # the latest full year on the same formula (the history row's last cell), labelled: where no current sheet is held, where capital
        # moved by more than a third, or where four quarters aren't held (a new listing, a half-yearly filer without half-years)
        yp = next((p for p in reversed(pl.get("periods") or []) if year(p) is not None), None)
        if yp is None:
            return drop(ROCE_NO_INPUTS)
        y_end = _end_date(pl, (pl.get("periods") or []).index(yp))
        if y_end and (today - y_end).days > ROCE_STALE_DAYS:
            return drop(ROCE_STALE.format(at=day_text(y_end)))
        value, period, code = year(yp), yp, "B"
        y_at = day_text(y_end) if y_end else yp
        note = (f"FinLit's ROCE: profit before tax plus finance costs for the year to {y_at} (₹{pbt[yp] + (fin.get(yp) or 0):,.2f} crore), over "
                f"total assets less current liabilities at {y_at} (₹{ta[yp] - cl[yp]:,.2f} crore). "
                + (why_year or "FinLit holds fewer than four quarters, so the latest full year is shown."))
        basis = f"{yp} · year to {y_end.strftime('%b %Y')}" if y_end else yp      # "FY26 · year to Mar 2026", wherever the number stands
    latest["roce"] = {**ROCE_ENTRY, **{k: old[k] for k in ("label", "unit", "better", "group") if old.get(k)}, "value": value, "period": period,
                      "rule": "finlit", "note": note, "basis": basis, "roceBasis": code}
    blanks.pop("roce", None)
    groups = ratio_view.setdefault("groups", [])
    if not any("roce" in (g.get("keys") or []) for g in groups):
        g = next((g for g in groups if g.get("id") == "returns"), None)
        if g is not None:
            g.setdefault("keys", []).append("roce")


PROFIT_FILL_CELLS = ("roe",)   # same definition as the provider's (profit over closing equity), so single missing years can be filled safely


def _fill_profitability(ratio_view: dict, pl: dict, bs: dict, lender: bool) -> None:
    """The provider leaves some margin and return ratios out for some companies (and some single years). Where our own statements hold the
    figures, work them out, so the profitability table is as complete as the company's statements allow. A row the provider supplies is never
    replaced: its blank years are filled only for ratios defined the same way (return on equity); an absent row is filled whole."""
    hist = ratio_view.get("history") or {}
    periods, rows = hist.get("periods") or [], hist.setdefault("rows", {})
    if not periods:
        return
    def series(table: dict, key: str) -> Dict[str, Optional[float]]:
        return dict(zip(table.get("periods") or [], (table.get("rows") or {}).get(key) or []))
    rev, tot, oth = series(pl, "revenue"), series(pl, "total_income"), series(pl, "other_income")
    # The provider measures margins against TOTAL INCOME (sales plus other income): checked on hundreds of company-years, net and pre-tax
    # margin match 99%, operating margin is (operating profit - depreciation + other income) over total income. Same definitions here, so a
    # filled year sits on the same scale as the provider's other years.
    inc = {p: tot.get(p) or ((rev.get(p) or 0) + (oth.get(p) or 0) or None) for p in periods}
    op, dep, pbt, fin, tax, np_ = series(pl, "operating_profit"), series(pl, "depreciation"), series(pl, "profit_before_tax"), series(pl, "finance_costs"), series(pl, "tax"), series(pl, "net_profit")
    eq, assets, cl = series(bs, "total_equity"), series(bs, "total_assets"), series(bs, "current_liabilities")

    def pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
        return round(a / b * 100, 2) if a is not None and b else None

    def ebit(p: str) -> Optional[float]:
        return pbt[p] + fin[p] if pbt.get(p) is not None and fin.get(p) is not None else None
    calc = {
        "net_margin": lambda p: pct(np_.get(p), inc[p]),
        "pretax_margin": lambda p: pct(pbt.get(p), inc[p]),
        "operating_margin": lambda p: pct(op[p] - dep[p] + (oth.get(p) or 0), inc[p]) if op.get(p) is not None and dep.get(p) is not None else None,
        "effective_tax_rate": lambda p: pct(tax.get(p), pbt.get(p)) if (pbt.get(p) or 0) > 0 and tax.get(p) is not None else None,
        "ebit_margin": lambda p: pct(ebit(p), inc[p]) if not lender else None,
        "ebitda_margin": lambda p: pct(ebit(p) + dep[p], inc[p]) if not lender and ebit(p) is not None and dep.get(p) is not None else None,
        "roe": lambda p: pct(np_.get(p), eq.get(p)) if (eq.get(p) or 0) > 0 else None,
        "roa": lambda p: pct(np_.get(p), assets.get(p)),
        "roce": lambda p: pct(ebit(p), assets[p] - cl[p]) if not lender and ebit(p) is not None and assets.get(p) is not None and cl.get(p) is not None and assets[p] - cl[p] > 0 else None,
    }
    filled: List[str] = []
    for key, fn in calc.items():
        have = rows.get(key)
        if have and any(v is not None for v in have):
            if key not in PROFIT_FILL_CELLS:
                continue
            new = [v if v is not None else fn(p) for v, p in zip(have, periods)]
        else:
            new = [fn(p) for p in periods]
        if any(v is not None for v in new) and new != (have or []):
            rows[key] = new
            filled.append(key)
    if filled:
        ratio_view.setdefault("notes", []).append("Some profitability ratios were worked out by FinLit from the company's own statements because the data provider did not send them: " + ", ".join(k.replace("_", " ") for k in filled) + ".")


def _adjust_for_discontinued(ratio_view: dict, pl: dict, pl_q: dict, bs: dict, market_cap: Optional[float]) -> None:
    """When profit from discontinued operations is material (a demerger gain, a sold business), the provider's P/E, return on equity, return on
    assets and net margin are inflated by profit that will not come back (Tata Motors FY26: a P/E of 1.3 and ROE of 71% on a loss-making
    continuing business). Replace those years with the continuing-operations figure and say so.
    The P/E is judged on the last four quarters alone (27 Dec 2026, coordinator): it used to run only when a year of the ratio history also had
    material discontinued profit, so a company with it in its quarters only (DBOL, 524516) kept a P/E inflated by it."""
    rows = pl.get("rows") or {}
    cont = rows.get("net_profit_continuing")
    hist = ratio_view.get("history") or {}
    periods, hrows = hist.get("periods") or [], hist.setdefault("rows", {})
    ppl = pl.get("periods") or []
    np_c = dict(zip(ppl, cont or [])); np_r = dict(zip(ppl, rows.get("net_profit") or []))
    changed: List[str] = []
    for p in (periods if cont else []):
        if p not in np_c or np_c[p] == np_r.get(p):
            continue
        for key, base in (("roe", dict(zip(bs.get("periods") or [], (bs.get("rows") or {}).get("total_equity") or []))),
                          ("roa", dict(zip(bs.get("periods") or [], (bs.get("rows") or {}).get("total_assets") or [])))):
            if key in hrows and base.get(p):
                hrows[key][periods.index(p)] = round(np_c[p] / base[p] * 100, 2) if (key != "roe" or base[p] > 0) else None
        inc = dict(zip(ppl, (rows.get("total_income") or rows.get("revenue") or [])))
        if "net_margin" in hrows and inc.get(p):
            hrows["net_margin"][periods.index(p)] = round(np_c[p] / inc[p] * 100, 2)
        changed.append(p)
    latest = ratio_view.get("latest") or {}
    if changed:
        for key in ("roe", "roa", "net_margin"):
            if key in latest and key in hrows and periods and periods[-1] in changed:
                v = hrows[key][-1]
                if v is None:
                    latest.pop(key, None)
                else:
                    latest[key]["value"] = v
    # P/E on the last four quarters' continuing profit (a loss means no P/E at all), whenever their discontinued profit is material
    qrows = pl_q.get("rows") or {}
    qn, qd = (qrows.get("net_profit") or [])[-4:], (qrows.get("discontinued_profit") or [])[-4:]
    qp = (pl_q.get("periods") or [])[-4:]
    pe_note = None
    if "pe" in latest and market_cap and len(qn) == 4 and None not in qn:
        d = sum(x or 0 for x in qd)
        ttm = sum(qn) - d
        if d and abs(d) >= MATERIAL_DISCONTINUED_PE * abs(sum(qn)):
            what = (f"{'profit' if d > 0 else 'a loss'} from a business it has sold or closed ({oneoff.crore_text(d)} in the four quarters to "
                    f"{qp[-1] if qp else 'the latest quarter'})")
            if ttm > 0:
                latest["pe"].update(value=round(market_cap / ttm, 2), period="TTM", rule="override",
                                    note=f"FinLit used profit from continuing operations only: {what} is left out.")
            else:
                latest.pop("pe", None)
                pe_note = f"No P/E: without {what}, the last four quarters' profit is a loss of {oneoff.crore_text(ttm)}."
    if changed:
        ratio_view.setdefault("notes", []).append(
            f"Profit from discontinued operations is excluded from return on equity, return on assets, net margin and P/E for {', '.join(changed)} "
            "(a one-off such as a demerger gain does not repeat). The reported net profit is unchanged in the statements.")
    if pe_note:
        ratio_view.setdefault("notes", []).append(pe_note)


MATERIAL_DISCONTINUED_PE = 0.15


def iq_view(metrics: Dict[str, Optional[float]], holding_latest: list, *, lender: bool, annual: int, quarterly: int, days: int) -> Tuple[dict, dict, Optional[str]]:
    """The FinLit IQ of one company from its metrics: (score, notes, thesis). The ONE place the score is worked out, used by the full build and by the
    live-price recompute (scorelive.py), so a number computed at any time is the number the nightly batch computes for the same inputs."""
    score = scoring.score(metrics)
    _explain_gaps(score, lender=lender, annual=annual, quarterly=quarterly, days=days)
    return score, insights.notes(metrics, holding_latest or []), insights.thesis(score, metrics)


# What notes() reads beside the score's own inputs (analytics/insights.py): kept with the summary so the live-price recompute works from the very numbers the build used
# (the ratio table shows them rounded, the build uses them unrounded: a rounded value can sit on the other side of a score threshold).
NOTE_KEYS = ("roe", "cfo_to_pat", "debt_to_equity", "interest_coverage", "exceptional_share", "sales_cagr", "sales_cagr_years", "profit_cagr", "npm", "pe", "sector_pe",
             "dividend_yield", "current_ratio")
PRICE_KEYS = tuple(i[0] for i in scoring.PILLARS["technical"]["inputs"])


def iq_inputs(metrics: Dict[str, Optional[float]], *, lender: bool, annual: int, quarterly: int) -> dict:
    """Everything the FinLit IQ needs besides the price history: the non-price metrics exactly as the build used them, and the three facts the score's gap
    explanations use. A price move changes only the Technical pillar (price against its 50 and 200 day averages, RSI): scorelive.py works from this."""
    keys = {i[0] for key, spec in scoring.PILLARS.items() if key != "technical" for i in spec["inputs"]} | set(NOTE_KEYS)
    return {"metrics": {k: metrics[k] for k in sorted(keys) if metrics.get(k) is not None}, "lender": bool(lender), "annual": annual, "quarterly": quarterly}


def score_block(score: dict) -> dict:
    """The score as the summary stores it (overall, band, model and the pillars)."""
    return {"overall": score["overall"], "band": score["band"], "model": score["model"],
            "pillars": [{k: p[k] for k in ("key", "label", "score", "band", "coverage", "reason") if k in p} for p in score["pillars"]]}


def score_as_of(fundamentals_checked_at: Optional[str], fundamentals_period: Optional[str], price_as_of: Optional[str], computed_at: str, live: bool) -> dict:
    """When the score is as of, in the three clocks it depends on: the filings (the report's own build time and its latest annual period), the price
    (the trade time of the quote the technical pillar used) and the moment it was worked out. `live` is true when only the price part was refreshed since the build."""
    return {"fundamentalsCheckedAt": fundamentals_checked_at, "fundamentalsPeriod": fundamentals_period, "priceAsOf": price_as_of, "computedAt": computed_at, "live": live}


def _explain_gaps(score: dict, lender: bool, annual: int, quarterly: int, days: int) -> None:
    """Say why a pillar has no score, in plain words, instead of a bare "insufficient data"."""
    for p in score["pillars"]:
        if p["score"] is not None:
            continue
        if p["key"] == "balance" and lender:
            why = "Not scored for banks and lenders: deposits and loans are their business, not debt, so debt and cash-flow tests do not apply."
        elif p["key"] == "technical":
            why = (f"Listed only {days} trading days ago: the trend indicators need about three months of prices." if days < 60 else "The price history is too short for the trend indicators.")
        elif annual == 0 and quarterly == 0:
            why = "No results have been filed yet. This company was listed recently."
        elif p["key"] == "growth" and annual < 2 and quarterly < 5:
            why = "Growth needs two years of results (or five quarters); this company has filed " + ("one year so far." if annual == 1 else "less than that so far.")
        else:
            names = ", ".join(i["label"] for i in p["inputs"])
            why = f"The data provider has not reported any of the figures this pillar needs ({names})."
        p["reason"] = why
    if score["overall"] is None:
        score["band"] = {"key": "insufficient", "label": "Not scored yet"}


def _r(value: Optional[float]) -> Optional[float]:
    return round(value, 2) if value is not None else None


def range_start(label: str, last_day: Optional[date], first_day: Optional[date]) -> Optional[date]:
    days = (PRICE_RANGES.get(label) or (None, None))[0]
    return last_day - timedelta(days=days) if days and last_day else first_day


def _stats(history: dict, actions: List[dict]) -> dict:
    """The price statistics (CAGR, monthly returns, drawdown, volatility, the day histogram, the yearly box) on the closes after the last one-day
    break nothing explains, explained splits and bonuses taken out of the earlier prices (task #812 follow-up: a 10-to-1 fall read as a 90% drawdown
    and a -90% day); `since` and `why` say so when a break cut the history."""
    start, adj, cut = indicators.segment(history.get("t") or [], history.get("c") or [], actions)
    out = pricestats.build({**history, "t": (history.get("t") or [])[start:], "c": adj[start:]})
    if cut:
        out["since"] = cut["date"].isoformat()
        out["why"] = (f"From {cut['date'].strftime('%d %b %Y').lstrip('0')} only: the price history jumps from Rs {cut['before']:,.2f} to "
                      f"Rs {cut['after']:,.2f} that day, and no split or bonus on record matches it.")
    return out


def ema_lines(history: dict) -> Dict[str, Dict[str, Optional[float]]]:
    """{"ema50": {day: value}, ...}: each average worked out once on the whole daily history, read on any range's dates."""
    closes = history.get("c") or []
    return {f"ema{n}": (dict(zip(history["t"], indicators.ema_segments(closes, n, history["t"]))) if closes else {}) for n in EMA_WINDOWS}


def chart_body(series: dict, emas: Dict[str, Dict[str, Optional[float]]]) -> dict:
    out = {k: series[k] for k in ("t", "o", "h", "l", "c", "v") if k in series}
    for name in EMA_NAMES:
        out[name] = [_r(emas[name].get(t)) for t in series["t"]]
    return out


def chart_section(history: dict, emas: Dict[str, Dict[str, Optional[float]]], label: str, grain: str, meta: dict, technical: dict,
                  source: Optional[str]) -> dict:
    """One chart section (the stored price-1M ... price-MAX, or the 3Y on daily candles served on demand) from a daily history of OFFICIAL
    candles, oldest first."""
    first_day = parse_date(history["t"][0]) if history["t"] else None
    last_day = parse_date(history["t"][-1]) if history["t"] else None
    start = range_start(label, last_day, first_day)
    days = PRICE_RANGES[label][0]
    cut = market.slice_since(history, start.isoformat()) if days and last_day else history
    series = cut if grain == "daily" else market.weekly(cut)
    return {
        "meta": meta, "range": label, "grain": grain, "technical": technical, "series": chart_body(series, emas),
        # False when history does not reach back to the start of the range (e.g. 5Y on a 2-year listing).
        "complete": bool(first_day and start and first_day <= start + timedelta(days=7)) or label == "MAX",
        "startsAt": series["t"][0] if series["t"] else None,
        "provisionalLastBar": False,                          # official candles only (task #394 F2): never a part of a day
        "priceAsOf": history["t"][-1] if history["t"] else None,   # the last official candle the chart holds
        "source": source,                                     # the exchange of the candles (NSE or BSE); None for the provider's own series
    }


def chart_sections(history: dict, meta: dict, technical: dict, source: Optional[str], candle_days: Optional[List[str]] = None) -> Dict[str, dict]:
    """Every stored chart section, price-1M ... price-MAX, from a daily history of OFFICIAL candles (never the live quote: task #394 F2).
    snapshot.build writes these; the nightly price_sections job writes the same bodies from daily_candles. `candle_days` (oldest first; the first
    and last are enough) are the exchange candles held for the company: the weekly 3Y says whether they cover it, so the chart can offer D on 3Y
    (answered on demand from those candles, W1)."""
    emas = ema_lines(history)
    out = {f"price-{label}": chart_section(history, emas, label, grain, meta, technical, source) for label, (_, grain) in PRICE_RANGES.items()}
    weekly = out["price-3Y"]["series"]["t"]
    out["price-3Y"]["dailyAvailable"] = daily_3y_covers(list(candle_days or []), weekly[0] if weekly else None)
    return out


def _append_live_bar(history: dict, live: dict, as_of: Optional[date]) -> bool:
    price = live.get("price")
    if not price or not as_of or not history["t"] or as_of <= parse_date(history["t"][-1]):
        return False
    history["t"].append(as_of.isoformat())
    history["o"].append(live.get("open") or price)
    history["h"].append(max(v for v in (live.get("high"), price) if v is not None))
    history["l"].append(min(v for v in (live.get("low"), price) if v is not None))
    history["c"].append(price)
    history["v"].append(live.get("volume"))
    return True


VALUATION_KEYS = ("market_cap", "pe", "pb", "ps", "pfcf", "ev_ebitda", "dividend_yield")


def _ttm(table: dict, key: str):
    """-> (value, label, how): the last four quarters added up, else the latest full year."""
    q = [v for v in ((table or {}).get("rows") or {}).get(key) or []]
    if len(q) >= 4 and None not in q[-4:]:
        return sum(q[-4:]), "TTM", "the last four quarters"
    return None, None, None


def fallback_periods(values: Dict[str, Optional[float]], pl: dict, pl_q: dict, bs: dict, cf: dict) -> Dict[str, str]:
    fy = (pl.get("periods") or [None])[-1]
    out = {}
    for key in values:
        if values[key] is None:
            continue
        if key in ("pe", "ps"):
            out[key] = "TTM" if _ttm(pl_q, "net_profit" if key == "pe" else "revenue")[0] is not None else (fy or "Latest")
        elif key == "pb":
            out[key] = (bs.get("periods") or [None])[-1] or "Latest"
        else:
            out[key] = (cf.get("periods") or [None])[-1] or "Latest"
    return out


def _pe_basis(ratio_view: dict, pl_q: dict, statement: str, pl: Optional[dict] = None) -> None:
    """Task #874: every P/E says its basis beside it. FinLit's own (rule fallback or override): "<Consolidated|Standalone>, last 4 quarters,
    attributable profit" (continuing operations where the override took a one-off out). A four-quarter loss means no P/E at all, never the
    provider's figure of another date; the provider's figure is kept only where FinLit holds no four quarters, and says so."""
    latest = ratio_view.get("latest") or {}
    e = latest.get("pe")
    ttm, _, _ = _ttm(pl_q, "net_profit")
    if ttm is not None and ttm <= 0:
        ratio_view["_pe_loss"] = ttm                    # read by _valuation_blanks: the blank says why
        if e is not None and e.get("rule") == ratios.RULE_PROVIDER:
            latest.pop("pe", None)                      # a loss over the last four quarters: no P/E, never the provider's of another date
        return
    if ttm is None and e is not None and e.get("rule") == ratios.RULE_PROVIDER and (e.get("value") or 0) > 0:
        # 22 Dec 2026 (A3-odd-2: Lloyds Luxuries, P/E 186 with every stored year a loss, FY26 -34.37 Cr, and no stored quarter): with no four
        # quarters to judge by, the provider's positive P/E is shown only when the company's own latest full year is a profit; a loss there means
        # the multiple contradicts every figure FinLit holds, so there is no P/E, with the reason (_valuation_blanks)
        year, np_ = _latest_year(pl or {}, "net_profit")
        if np_ is not None and np_ < 0:
            ratio_view["_pe_loss_year"] = (year, np_)
            latest.pop("pe", None)
            return
    if e is None:
        return
    word = "Consolidated" if statement == "consolidated" else "Standalone"
    if e.get("rule") == ratios.RULE_PROVIDER:
        e["basis"] = f"Data provider's figure, {e.get('period') or 'latest'}"
    elif e.get("period") == "TTM":
        e["basis"] = f"{word}, last 4 quarters, attributable profit" + (", continuing operations" if "continuing operations" in (e.get("note") or "") else "")
    else:
        e["basis"] = f"{word}, latest full year's profit"


def _latest_year(table: dict, key: str):
    """(the latest full year's label, its value of `key`) from a yearly table; (None, None) when it has none."""
    periods, vals = table.get("periods") or [], ((table.get("rows") or {}).get(key) or [])
    for p, v in reversed(list(zip(periods, vals))):
        if v is not None:
            return p, v
    return None, None


ROE_SIGN_NOTE = ("FinLit worked out return on equity from the company's own statements (net profit over equity): the data provider's figure "
                 "for {years} was positive while the company reported a loss.")


def _roe_sign(ratio_view: dict, pl: dict, bs: dict) -> None:
    """22 Dec 2026 (A3-odd-2: Lloyds Luxuries, ROE 2.13% with every stored year a loss; a read of every stored report on 21 Dec found six more,
    NDTV +2,110% on a 322.6 Cr loss among them): return on equity carries the sign of the profit it is earned on, as EPS does (eps_checked). A
    provider ROE above zero in a year the company's own net profit is a loss is replaced by FinLit's own (net profit over that year's equity, the
    provider's definition; no figure when equity is zero or below), and the note says so. A year whose profit and ROE agree is never touched."""
    np_ = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("net_profit") or []))
    eq = dict(zip(bs.get("periods") or [], (bs.get("rows") or {}).get("total_equity") or []))

    def own(p):
        return round(np_[p] / eq[p] * 100, 2) if np_.get(p) is not None and (eq.get(p) or 0) > 0 else None
    hist = ratio_view.get("history") or {}
    periods, rows = hist.get("periods") or [], hist.get("rows") or {}
    changed: List[str] = []
    if rows.get("roe"):
        new = list(rows["roe"])
        for i, p in enumerate(periods):
            if i < len(new) and new[i] is not None and new[i] > 0 and (np_.get(p) or 0) < 0:
                new[i] = own(p)
                changed.append(p)
        rows["roe"] = new
    latest = ratio_view.get("latest") or {}
    e = latest.get("roe")
    if e is not None and e.get("rule") == ratios.RULE_PROVIDER and (e.get("value") or 0) > 0:
        year, last_np = _latest_year(pl, "net_profit")
        if last_np is not None and last_np < 0:
            v = own(year)
            if v is None:
                latest.pop("roe", None)
            else:
                e.update(value=v, period=year, rule=ratios.RULE_OVERRIDE)
            if year not in changed:
                changed.append(year)
    if changed:
        note = ROE_SIGN_NOTE.format(years=", ".join(changed))
        if e is not None and "roe" in latest:
            latest["roe"]["note"] = note
        ratio_view.setdefault("notes", []).append(note)


# 22 Dec 2026 (A3-odd's depth pass: Tega Industries' debt / equity 3.59 beside a March 2026 balance sheet with cash 1,163.89 Cr against borrowings
# 317.61 Cr; NDTV's -19.27 beside equity of 128.26 Cr). The provider's figure is its trailing one, on the latest balance sheet it holds, which can
# be later than the March year in the tables (Tega: after a large debt-funded purchase), so it is never replaced. A read of every stored report on
# 22 Dec 2026 found 66 companies where it and the latest year's own figure (borrowings over equity) differ by more than DE_GAP and DE_TIMES times;
# those carry a note naming both. Below zero, it is the provider's equity that is below zero: not shown (NOT_FOR_NEGATIVE_EQUITY's reason), the
# note naming the March figure when that is positive. Insurers (our taxonomy's Insurance industry, underwriters only: NOT_UNDERWRITERS): not
# shown at all, their liabilities are policyholders' money.
DE_KEYS = ("debt_to_equity", "lt_debt_to_equity")
DE_GAP = 0.5
DE_TIMES = 2.0
DE_NOTE = ("Debt / equity {v} is from the latest balance sheet the data provider holds (after {month}); the {year} balance sheet in the tables "
           "gives {own} (borrowings {b} against equity {e}).")
DE_NEGATIVE = ("Debt / equity is not shown: the latest balance sheet the data provider holds (after {month}) has shareholders' equity below zero, "
               "where the ratio says the opposite of the truth.")
DE_NEGATIVE_OWN = " The {year} balance sheet in the tables gives {own} (borrowings {b} against equity {e})."
# 23 Dec 2026 (for #899; A3-odd-2's check, then a read of every stored report): below zero, the provider's figure means ITS equity is below zero.
# NDTV's is explained by its own results (losses of 144.91 Cr since March against March equity of 128.26 Cr), and the note says so; where the
# results since do not explain it (Ajwa Fun World made money; a company with no quarter held since March), the note no longer claims it. A year
# whose borrowings are below zero (Krishanveer Forge -1.81 Cr, as the provider sends them) gives no debt / equity at all.
DE_LOSSES = " Losses since then (Rs {loss} Cr in the {n} quarter{s} to {last}) are more than that equity."
DE_NEGATIVE_UNEXPLAINED = ("Debt / equity is not shown: the data provider's figure ({v}) is below zero, which only equity below zero gives, but the "
                           "{year} balance sheet in the tables has equity of {e} and the results since do not explain a fall below zero.")
DE_BORROWINGS_NEGATIVE = ("Debt / equity is not shown: the {year} balance sheet as the data provider sends it has borrowings below zero ({b}), "
                          "which no balance sheet can have.")
DE_INSURER = "Debt / equity is not shown for insurers: their liabilities are mostly policyholders' money, not borrowing."
# The taxonomy's Insurance industry holds companies that underwrite no policy; their debt / equity means what it means for any company (the
# coordinator, 22 Dec 2026: blank only life, general and reinsurance underwriters). Each one here, with the reason, is listed in the PR.
NOT_UNDERWRITERS = {"MEDIASSIST": "a third-party administrator of health insurance claims, not an underwriter"}


def _cr(v: float) -> str:
    return f"Rs {v:,.2f} Cr"


def _latest_equity(bs: dict) -> Optional[Tuple[int, str, Optional[str], float]]:
    """(index, year, its end, equity) of the latest year with an equity figure in the tables, or None."""
    periods, ends = bs.get("periods") or [], bs.get("periodEnds") or []
    eq = (bs.get("rows") or {}).get("total_equity") or []
    for i in range(len(periods) - 1, -1, -1):
        e = eq[i] if i < len(eq) else None
        if e is not None:
            return i, periods[i], (ends[i] if i < len(ends) else None), e
    return None


def _own_de(bs: dict) -> Optional[Tuple[str, Optional[str], float, float, float]]:
    """(year, its end, own debt / equity, borrowings, equity) for the latest year with an equity figure in the tables, or None when that equity
    is not above zero, or (23 Dec 2026) the year has no borrowings line: unknown is not "borrowings Rs 0.00 Cr"."""
    got = _latest_equity(bs)
    if got is None or got[3] <= 0:
        return None
    i, year, end, e = got
    br = (bs.get("rows") or {}).get("borrowings") or []
    b = br[i] if i < len(br) else None
    if b is None:
        return None
    return year, end, round(b / e, 2), b, e


def _losses_since(pl_q: Optional[dict], end: Optional[str]) -> Tuple[float, int, Optional[str]]:
    """(net profit of the quarters after `end`, how many, the last one's name) from the quarterly table; (0.0, 0, None) when none is held."""
    if not isinstance(pl_q, dict) or not end:
        return 0.0, 0, None
    total, n, last = 0.0, 0, None
    rows = (pl_q.get("rows") or {}).get("net_profit") or []
    for k, (p, qe) in enumerate(zip(pl_q.get("periods") or [], pl_q.get("periodEnds") or [])):
        x = rows[k] if k < len(rows) else None
        if qe and str(qe) > str(end) and x is not None:
            total, n, last = total + x, n + 1, p
    return round(total, 2), n, last


def _de_checks(ratio_view: dict, bs: dict, symbol: str, pl_q: Optional[dict] = None) -> None:
    latest = ratio_view.get("latest") or {}
    blanks = ratio_view.setdefault("blanks", {})
    try:
        from . import taxonomy
        insurer = taxonomy.classify(symbol).get("industry") == "Insurance" and symbol.upper() not in NOT_UNDERWRITERS
    except Exception:   # the classification could not be read: the figure stays as it is
        insurer = False
    if insurer:
        for k in DE_KEYS:
            latest.pop(k, None)
            (ratio_view.get("history") or {}).get("rows", {}).pop(k, None)
        for g in ratio_view.get("groups", []):
            g["keys"] = [k for k in g.get("keys", []) if k not in DE_KEYS]
        blanks["debt_to_equity"] = DE_INSURER
        return
    e = latest.get("debt_to_equity")
    if not e or e.get("rule") != ratios.RULE_PROVIDER or e.get("value") is None:
        return
    v = float(e["value"])
    own = _own_de(bs)
    eq = _latest_equity(bs)
    if own and own[3] < 0:
        latest.pop("debt_to_equity", None)
        blanks["debt_to_equity"] = DE_BORROWINGS_NEGATIVE.format(year=own[0], b=_cr(own[3]))
        return
    month = ""
    if own and own[1]:
        d = parse_date(own[1])
        month = d.strftime("%b %Y") if d else own[0]
    if v < 0:
        latest.pop("debt_to_equity", None)
        own_part = DE_NEGATIVE_OWN.format(year=own[0], own=f"{own[2]:,.2f}", b=_cr(own[3]), e=_cr(own[4])) if own else ""
        if eq is None or eq[3] <= 0:   # its own latest equity is not above zero either: the provider's is believed
            blanks["debt_to_equity"] = DE_NEGATIVE.format(month=month or "the latest year in the tables") + own_part
            return
        loss, n, last = _losses_since(pl_q, eq[2])
        if eq[3] + loss < 0:
            if not month:
                d = parse_date(eq[2]) if eq[2] else None
                month = d.strftime("%b %Y") if d else eq[1]
            blanks["debt_to_equity"] = (DE_NEGATIVE.format(month=month) + own_part
                                        + DE_LOSSES.format(loss=f"{-loss:,.2f}", n=n, s="" if n == 1 else "s", last=last))
        else:
            blanks["debt_to_equity"] = DE_NEGATIVE_UNEXPLAINED.format(v=f"{v:,.2f}", year=eq[1], e=_cr(eq[3])) + own_part
        return
    if own is None:
        return
    gap, lo, hi = abs(v - own[2]), min(v, own[2]), max(v, own[2])
    if gap > DE_GAP and (lo <= 0 or hi > DE_TIMES * lo):
        e["note"] = DE_NOTE.format(v=f"{v:,.2f}", month=month or own[0], year=own[0], own=f"{own[2]:,.2f}", b=_cr(own[3]), e=_cr(own[4]))


# 22 Dec 2026 (A3-odd's depth pass: Nk Industries' receivable days 47,512 on revenue of 12.45 Cr; Globus Constructors' 86,688 on 0.04 Cr). A
# days figure is a count of days of revenue (or of costs); over DAYS_MAX (ten years) it describes no business cycle and is not shown, with its
# reason, in the latest figure and in every year of its history. A read of every stored report on 22 Dec 2026 found 466 such company-years
# among 175 companies, 345 of them on revenue under 1 Cr.
DAYS_KEYS = ("debtor_days", "inventory_days", "payable_days", "cash_conversion_cycle")
DAYS_MAX = 3650
DAYS_REASON = "{label} is not shown: over ten years ({v:,.0f} days), it describes no business cycle (revenue is very small against the balance sheet)."


def _days_bound(ratio_view: dict) -> None:
    latest = ratio_view.get("latest") or {}
    blanks = ratio_view.setdefault("blanks", {})
    for k in DAYS_KEYS:
        e = latest.get(k)
        if e and e.get("value") is not None and abs(float(e["value"])) > DAYS_MAX:
            blanks[k] = DAYS_REASON.format(label=e.get("label") or GLOSSARY_LABELS.get(k, k), v=float(e["value"]))
            latest.pop(k, None)
    rows = (ratio_view.get("history") or {}).get("rows") or {}
    periods = (ratio_view.get("history") or {}).get("periods") or []
    for k in DAYS_KEYS:
        cells = rows.get(k)
        if not isinstance(cells, list):
            continue
        over = [i for i, v in enumerate(cells) if v is not None and abs(float(v)) > DAYS_MAX]
        if over:
            rows[k] = [None if i in over else v for i, v in enumerate(cells)]
            ratio_view.setdefault("notMeaningful", {})[k] = {"periods": [periods[i] for i in over if i < len(periods)],
                                                            "reason": f"over ten years ({DAYS_MAX:,} days): describes no business cycle"}


def _fallback_valuation(market_cap: Optional[float], pl: dict, pl_q: dict, bs: dict, cf: dict, supplied: set):
    """Our own P/E, P/B, P/S and P/FCF, ONLY for the ratios FinEdge did not send (its file holds 0 or nothing). Returns (values, plain-words notes).
    A loss, or no equity, gives no ratio at all (never a negative one)."""
    values: Dict[str, Optional[float]] = {}
    notes: Dict[str, str] = {}
    if not market_cap:
        return values, notes

    def money(v):
        return f"Rs {v:,.0f} Cr"
    ttm_profit, _, _ = _ttm(pl_q, "net_profit")
    if ttm_profit is not None:
        # task #874 (the owner's run of 20 Dec 2026: HDFC Bank's 16.85x matched neither filed basis): one P/E basis everywhere, FinLit's own, the
        # one its deep reports and screener use: market value over the last four quarters' net profit attributable to shareholders; FinEdge's
        # P/E of its own date is no longer shown beside it
        if ttm_profit > 0:
            values["pe"] = round(market_cap / ttm_profit, 2)
            notes["pe"] = (f"FinLit's P/E: market cap {money(market_cap)} divided by the last four quarters' net profit attributable to shareholders "
                           f"({money(ttm_profit)}), the same basis as FinLit's industry reports and screener.")
    elif "pe" not in supplied:
        profit = statements.latest(pl, "net_profit")
        how = f"the latest full year ({(pl.get('periods') or ['?'])[-1]})"
        if profit and profit > 0:
            values["pe"] = round(market_cap / profit, 2)
            notes["pe"] = f"FinEdge sent no P/E; worked out by FinLit as market cap {money(market_cap)} divided by net profit of {how} ({money(profit)})."
    if "pb" not in supplied:
        equity = statements.latest(bs, "total_equity")
        if equity and equity > 0:
            values["pb"] = round(market_cap / equity, 2)
            notes["pb"] = f"FinEdge sent no P/B; worked out by FinLit as market cap {money(market_cap)} divided by shareholders' equity at {(bs.get('periods') or ['?'])[-1]} ({money(equity)})."
    if "ps" not in supplied:
        sales, label, how = _ttm(pl_q, "revenue")
        if sales is None:
            sales = statements.latest(pl, "revenue")
            how = f"the latest full year ({(pl.get('periods') or ['?'])[-1]})"
        if sales and sales > 0:
            values["ps"] = round(market_cap / sales, 2)
            notes["ps"] = f"FinEdge sent no P/S; worked out by FinLit as market cap {money(market_cap)} divided by sales of {how} ({money(sales)})."
    if "pfcf" not in supplied:
        fcf = statements.latest(cf, "free_cash_flow")
        if fcf and fcf > 0:
            values["pfcf"] = round(market_cap / fcf, 2)
            notes["pfcf"] = f"FinEdge sent no price to free cash flow; worked out by FinLit as market cap {money(market_cap)} divided by free cash flow of {(cf.get('periods') or ['?'])[-1]} ({money(fcf)})."
    return values, notes


def _valuation_blanks(ratio_view: dict, provider_val: dict, market_cap: Optional[float], lender: bool, equity: Optional[float]) -> Dict[str, str]:
    """A plain-words reason for every valuation figure that ends up without a number."""
    latest = ratio_view.get("latest") or {}
    out: Dict[str, str] = {}
    for key in VALUATION_KEYS:
        if key in latest:
            continue
        label = GLOSSARY_LABELS.get(key, key)
        if key in NOT_FOR_LENDERS and lender:
            out[key] = f"{label} is not shown for banks and lenders: their debt is their raw material."
        elif key in NOT_FOR_NEGATIVE_EQUITY and equity is not None and equity <= 0:
            out[key] = f"{label} is not shown because shareholders' equity is zero or negative."
        elif key == "market_cap":
            out[key] = "FinEdge sent no market cap for this company (neither in its live quote nor its profile)."
        elif not market_cap:
            out[key] = f"{label} needs the market cap, which FinEdge did not send."
        elif key == "pe" and ratio_view.get("_pe_loss") is not None:
            out[key] = (f"No P/E: the last four quarters' net profit attributable to shareholders is a loss (Rs {ratio_view['_pe_loss']:,.0f} Cr), "
                        "so earnings give no multiple.")
        elif key == "pe" and ratio_view.get("_pe_loss_year") is not None:
            year, np_ = ratio_view["_pe_loss_year"]
            out[key] = (f"No P/E: FinLit holds no four quarters for this company and its latest full year ({year}) is a loss (Rs {np_:,.0f} Cr), "
                        "so the data provider's positive P/E is not shown.")
        elif key in ("pe", "ps", "pfcf", "pb", "ev_ebitda"):
            out[key] = f"FinEdge sent no {label} and it cannot be worked out: the profit, equity, sales, free cash flow or EBITDA it needs is zero, negative or missing."
        else:
            out[key] = f"No {label}: FinEdge sent none and there is no dividend in the last 12 months to work it out from."
    return out


GLOSSARY_LABELS = {"market_cap": "Market cap", "pe": "P/E", "pb": "P/B", "ps": "P/S", "pfcf": "Price to free cash flow",
                   "ev_ebitda": "EV/EBITDA", "dividend_yield": "Dividend yield"}


PAYOUT_HISTORY_YEARS = 12   # the declared dividends read for the history row (the row shows at most ten years)
PAYOUT_NOTE = ("Dividend payout is the dividend declared for each year (including the final dividend recommended after the year end) divided "
               "by that year's EPS, in the latest figure and in every year of the history; a year with no declared dividend on record is blank.")


def payout_history(ratio_view: dict, dividends_fy: dict, pl: dict) -> None:
    """22 Dec 2026 (for #899, B3): the history row of dividend payout by FinLit's own definition, the one the latest figure and the glossary
    use (_payout: dividend declared for the year over the same year's EPS). FinEdge's row was the dividend paid IN the year, a year behind
    (RELIANCE FY26: 16.98% beside the latest 18.52%), so it is replaced in full: a year with no declared dividend on record is blank, never the
    provider's figure. No row is added when there is nothing to show. Pure: tested."""
    hist = ratio_view.get("history") or {}
    periods, rows = hist.get("periods") or [], hist.get("rows")
    if rows is None:
        return
    values = [_payout(dividends_fy, pl, p) for p in periods]
    if all(v is None for v in values):
        if "dividend_payout" in rows:
            rows["dividend_payout"] = values
            ratio_view.setdefault("notes", []).append(PAYOUT_NOTE)
        return
    rows["dividend_payout"] = values
    ratio_view.setdefault("notes", []).append(PAYOUT_NOTE)


def _payout(dividends_fy: dict, pl: dict, fy: Optional[str]) -> Optional[float]:
    """Dividend declared for the year ÷ EPS for the same year (RELIANCE FY26: ₹6 ÷ ₹32.40 = 18.5%)."""
    if not fy or fy not in dividends_fy.get("periods", []):
        return None
    dps = dividends_fy["dps"][dividends_fy["periods"].index(fy)]
    eps_row = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("eps") or []))
    eps = eps_row.get(fy)
    return round(dps / eps * 100, 2) if dps and eps and eps > 0 else None


def score_row(sections: Dict[str, dict]) -> dict:
    """Flat row for the `scores` table (screener filters read this, not the JSON)."""
    s = sections["summary"]
    metrics = {m["key"]: m["value"] for m in s["keyMetrics"]}
    pillars = {p["key"]: p["score"] for p in s["score"]["pillars"]}
    returns = {r["period"]: r.get("price") for r in s.get("returns", [])}
    return {
        "symbol": s["meta"]["symbol"],
        "statement": s["meta"]["statement"],
        "model": s["score"]["model"],
        "overall": s["score"]["overall"],
        "band": s["score"]["band"]["key"],
        **{f"pillar_{k}": v for k, v in pillars.items()},
        "price": s["quote"].get("price"),
        "market_cap": metrics.get("market_cap"),
        "pe": metrics.get("pe"),
        "roe": metrics.get("roe"),
        "dividend_yield": metrics.get("dividend_yield"),
        "sector": s["profile"].get("sector"),
        "name": s["profile"].get("name"),
        "pb": metrics.get("pb"),
        "roce": metrics.get("roce"),
        "debt_to_equity": metrics.get("debt_to_equity"),
        "sales_cagr": metrics.get("sales_cagr"),
        "profit_cagr": metrics.get("profit_cagr"),
        "operating_margin": metrics.get("operating_margin"),
        "change_pct": s["quote"].get("changePct"),
        "return_1m": returns.get("1M"),
        "return_1y": returns.get("1Y"),
        "industry": s["profile"].get("industry"),
        "macro_sector": s["profile"].get("macroSector"),
        "metrics": screener_compute.compute(sections),
    }
