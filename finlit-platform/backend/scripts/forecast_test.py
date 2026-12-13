"""Walk-forward test of the forecast models (finlit/forecast) on saved /api/stocks/{SYMBOL}/financials responses. Prints Markdown tables.

    cd backend && python scripts/forecast_test.py DATA_DIR [--index search-index.json] [--limit N] [--json out.json]
    cd backend && python scripts/forecast_test.py DATA_DIR --prophet [--limit N] [--workers 4]     (needs the prophet package)

DATA_DIR holds one JSON file per company (the /financials payload; the file name is the symbol, with unsafe characters written as %XX). The optional
search index (/api/stocks/search-index) gives each company's market value rank (size bucket: Large = top 100, Mid = 101-250, Small = the rest, as
SEBI does), sector and industry. The files are read as data only. Results and how to read them: docs/forecast/TEST.md.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from finlit.forecast import backtest as BT  # noqa: E402
from finlit.forecast import calibrate as CAL  # noqa: E402

CORE_ANNUAL = ["naive", "drift", "damped_trend", "theta", "combination"]
CORE_QUARTERLY = ["naive", "seasonal_naive_plain", "seasonal_naive", "drift", "damped_trend", "damped_trend_nsa", "theta", "theta_nsa", "combination"]
WITH_EXISTING = ["naive", "drift", "damped_trend", "theta", "combination", "card_cagr", "finlit"]
LABEL = {"naive": "Naive (last value)", "drift": "Drift (past CAGR, full window)", "damped_trend": "Damped trend", "theta": "Theta",
         "combination": "Combination (median)", "seasonal_naive": "Seasonal naive x growth", "seasonal_naive_plain": "Seasonal naive (plain)",
         "damped_trend_nsa": "Damped trend, no quarterly pattern", "theta_nsa": "Theta, no quarterly pattern", "card_cagr": "Company card CAGR",
         "finlit": "FinLit Outlook model", "prophet": "Prophet"}


def size_of(rank: int) -> str:
    return "Large" if rank <= 100 else "Mid" if rank <= 250 else "Small"


def read_index(path: Optional[str]) -> Dict[str, dict]:
    if not path:
        return {}
    d = json.loads(Path(path).read_text())
    rows, mc = d.get("rows") or [], d.get("mc") or []
    order = sorted(range(len(rows)), key=lambda i: -(mc[i] or 0) if i < len(mc) else 0)
    sectors, industries = d.get("sectors") or [], d.get("industries") or []
    out = {}
    for rank, i in enumerate(order, start=1):
        sym = rows[i][0]
        si = d["sec"][i] if i < len(d.get("sec") or []) else None
        ii = d["ind"][i] if i < len(d.get("ind") or []) else None
        sec = sectors[si].strip() if isinstance(si, int) and 0 <= si < len(sectors) else None
        ind = industries[ii].strip() if isinstance(ii, int) and 0 <= ii < len(industries) else None
        out[sym] = {"rank": rank, "size": size_of(rank), "sector": sec, "industry": ind}
    return out


def load(data_dir: str, index: Dict[str, dict], limit: Optional[int]) -> List[BT.CompanyData]:
    files = sorted(Path(data_dir).glob("*.json"))
    out = []
    for f in files:
        sym = re.sub(r"%([0-9A-F]{2})", lambda m: chr(int(m.group(1), 16)), f.stem)
        try:
            fin = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        meta = index.get(sym, {})
        out.append((meta.get("rank", 10 ** 9), BT.from_financials(sym, fin, meta.get("size", "Unknown"), meta.get("sector"), meta.get("industry"))))
    out.sort(key=lambda t: t[0])
    comps = [c for _, c in out]
    return comps[:limit] if limit else comps


def fmt(v, d=1, pct=False) -> str:
    if v is None:
        return "-"
    return f"{v:.{d}f}"


def md(head: Sequence[str], rows: Sequence[Sequence]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|"]
    lines += ["| " + " | ".join(str(v) for v in r) + " |" for r in rows]
    return "\n".join(lines)


METRIC_HEAD = ["h", "Model", "n", "loss outcomes", "MAPE %", "MdAPE %", "sMAPE %", "MASE", "MdASE", "Bias %", "Beats naive %"]


def metric_row(h, model, m) -> list:
    return [h, LABEL.get(model, model), m["n"], m.get("n_loss", 0), fmt(m.get("mape")), fmt(m.get("mdape")), fmt(m.get("smape")),
            fmt(m.get("mase"), 2), fmt(m.get("mdase"), 2), fmt(m.get("bias")), fmt(m.get("beat_naive"))]


def data_summary(comps: List[BT.CompanyData], rows: List[BT.Row]) -> str:
    years = [len([v for v in c.annual["revenue"].values if v is not None]) for c in comps]
    qs = [len([v for v in c.quarterly["revenue"].values if v is not None]) for c in comps]
    fy = sorted({lab for c in comps for lab in c.annual["revenue"].labels if lab.startswith("FY")}, key=lambda s: int(s[2:]))
    qe = sorted({e for c in comps for e in c.quarterly["revenue"].ends if e})
    used = defaultdict(set)
    for r in rows:
        used[(r.kind, r.freq)].add(r.symbol)
    lender = sum(1 for c in comps if c.annual["revenue"].source.startswith("total income"))
    sizes = defaultdict(int)
    for c in comps:
        sizes[c.size] += 1
    out = [f"- Companies loaded: {len(comps)} ({', '.join(f'{k} {v}' for k, v in sorted(sizes.items()))}); {lender} use total income as revenue.",
           f"- Financial years seen: {fy[0] if fy else '-'} to {fy[-1] if fy else '-'}; reported years per company: median {sorted(years)[len(years) // 2] if years else 0}, max {max(years) if years else 0}.",
           f"- Quarters seen: {qe[0] if qe else '-'} to {qe[-1] if qe else '-'}; reported quarters per company: median {sorted(qs)[len(qs) // 2] if qs else 0}, max {max(qs) if qs else 0}.",
           "- Companies with at least one scored forecast: " + ", ".join(f"{k} {f} {len(v)}" for (k, f), v in sorted(used.items()))]
    return "\n".join(out)


def present(rows: Sequence[BT.Row], names: Sequence[str]) -> List[str]:
    """The models of `names` that have at least one estimate in `rows` (the card has none 5 years ahead: see TEST.md)."""
    have = {r.model for r in rows}
    return [m for m in names if m in have]


def tables(rows: List[BT.Row], refusals: Dict[tuple, Dict[str, int]]) -> dict:
    """All the printed tables, and the numbers behind them for the JSON file."""
    res: dict = {"sections": [], "numbers": {}}
    sec = res["sections"]
    for freq, core in (("annual", CORE_ANNUAL), ("quarterly", CORE_QUARTERLY)):
        for kind in BT.KINDS:
            rs = [r for r in rows if r.freq == freq and r.kind == kind]
            cm = BT.common(rs, core)
            s = BT.summarise(cm, ("h", "model"))
            body = [metric_row(h, m, v) for (h, m), v in sorted(s.items(), key=lambda kv: (kv[0][0], core.index(kv[0][1])))]
            sec.append((f"{kind.title()}, {freq}: all statistical models on the same forecasts", md(METRIC_HEAD, body)))
            res["numbers"][f"{kind}/{freq}/common"] = {f"{h}/{m}": v for (h, m), v in s.items()}
            own = BT.summarise(rs, ("h", "model"))
            res["numbers"][f"{kind}/{freq}/own"] = {f"{h}/{m}": v for (h, m), v in own.items()}
            ref = refusals.get((kind, freq), {})
            if ref:
                sec.append((f"{kind.title()}, {freq}: origins where a model gave no estimate",
                            md(["Model", "Origins refused"], [[LABEL.get(k, k), v] for k, v in sorted(ref.items())])))
    loss = []
    for freq, core in (("annual", CORE_ANNUAL + ["finlit"]), ("quarterly", CORE_QUARTERLY)):
        for h in (1, BT.MAX_H[freq]):
            rs = [r for r in rows if r.freq == freq and r.kind == "profit" and r.h == h and r.actual <= 0]
            for m in core:
                mr = [r for r in rs if r.model == m]
                if mr:
                    hit = sum(r.estimate <= 0 for r in mr) / len(mr) * 100
                    sm = BT.metrics(mr)["smape"]
                    loss.append([freq, h, LABEL.get(m, m), len(mr), fmt(hit), fmt(sm)])
    sec.append(("Profit: forecasts whose reported figure was a loss (left out of MAPE, shown here)",
                md(["Freq", "h", "Model", "Loss outcomes", "Estimate was also a loss %", "sMAPE %"], loss)))
    for kind in BT.KINDS:
        rs = [r for r in rows if r.freq == "annual" and r.kind == kind and r.h in BT.CARD_SPANS]
        out = []
        for h in BT.CARD_SPANS:
            hr = [r for r in rs if r.h == h]
            cm = BT.common(hr, present(hr, WITH_EXISTING))
            s = BT.summarise(cm, ("model",))
            out += [metric_row(h, m, s[(m,)]) for m in WITH_EXISTING if (m,) in s]
            res["numbers"][f"{kind}/annual/existing/{h}"] = {m: s[(m,)] for m in WITH_EXISTING if (m,) in s}
        sec.append((f"{kind.title()}, annual: against the existing FinLit model and the company card (same forecasts, horizons 1, 3, 5)", md(METRIC_HEAD, out)))
        own = []
        for h in BT.CARD_SPANS:
            s = BT.summarise([r for r in rs if r.h == h and r.model in ("naive", "combination", "card_cagr", "finlit")], ("model",))
            own += [metric_row(h, m, s[(m,)]) for m in ("naive", "combination", "card_cagr", "finlit") if (m,) in s]
        sec.append((f"{kind.title()}, annual: each model on every forecast it could make (counts differ)", md(METRIC_HEAD, own)))
    return res


def range_tables(rows: List[BT.Row], models: Sequence[str]) -> dict:
    """Ranges and held-out coverage for every model; the printed table shows `models` only."""
    res: dict = {"sections": [], "numbers": {}}
    bands = CAL.fit(rows)
    ho = CAL.held_out(rows)
    ho_pool = CAL.held_out(rows, by_size=False)
    body = []
    for (kind, freq, model, h), v in sorted(ho.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2], kv[0][3])):
        b = bands.get((kind, freq, model, h, "All"))
        p = ho_pool.get((kind, freq, model, h), {})
        lo = f"{(pow(2.718281828, b.q_low) - 1) * 100:+.0f}%" if b else "-"
        hi = f"{(pow(2.718281828, b.q_high) - 1) * 100:+.0f}%" if b else "-"
        res["numbers"][f"{kind}/{freq}/{model}/{h}"] = {"q10": b.q_low if b else None, "q90": b.q_high if b else None, "n": b.n if b else 0,
                                                         "held_out": v, "held_out_pooled": p}
        if model not in models:
            continue
        body.append([freq, kind, LABEL.get(model, model), h, b.n if b else 0, lo, hi,
                     v.get("cutoff", "-"), v.get("n_fit", "-"), v.get("n", "-"), fmt(v.get("coverage")) if v.get("testable") else "not testable",
                     fmt(p.get("coverage")) if p.get("testable") else "-", v.get("loss_outside", "-"), v.get("no_range", "-")])
    res["sections"].append(("80% ranges from the walk-forward errors, and their coverage on later origins", md(
        ["Freq", "Kind", "Model", "h", "Log-ratios", "Low end", "High end", "Fit on origins up to", "Rows fitted", "Later rows",
         "Coverage % (by size)", "Coverage % (pooled)", "Later losses (outside)", "No range"], body)))
    sz = []
    for (kind, freq, model, h, size), b in sorted(bands.items()):
        if size == "All" or model != "combination":
            continue
        sz.append([freq, kind, h, size, b.n, f"{(pow(2.718281828, b.q_low) - 1) * 100:+.0f}%", f"{(pow(2.718281828, b.q_high) - 1) * 100:+.0f}%",
                   "pooled (few rows)" if b.pooled else ""])
        res["numbers"][f"size/{kind}/{freq}/{model}/{h}/{size}"] = {"q10": b.q_low, "q90": b.q_high, "n": b.n, "pooled": b.pooled}
    wide_models = ("naive", "combination", "theta_nsa", "finlit")
    pairs = ((0.10, 0.90), (0.075, 0.925), (0.05, 0.95))
    wide = [CAL.held_out([r for r in rows if r.model in wide_models], low=lo, high=hi) for lo, hi in pairs]
    wb = []
    for g in sorted(wide[0], key=lambda k: (k[1], k[0], k[2], k[3])):
        kind, freq, model, h = g
        cells = [fmt(w[g]["coverage"]) if w.get(g, {}).get("testable") else "not testable" for w in wide]
        wb.append([freq, kind, LABEL.get(model, model), h, wide[0][g].get("n", "-")] + cells)
        res["numbers"][f"wide/{kind}/{freq}/{model}/{h}"] = [w.get(g, {}).get("coverage") if w.get(g, {}).get("testable") else None for w in wide]
    res["sections"].append(("Held-out coverage with wider percentile pairs (does the 80% range need a margin?)", md(
        ["Freq", "Kind", "Model", "h", "Later rows", "10th-90th %", "7.5th-92.5th %", "5th-95th %"], wb)))
    res["sections"].append(("Combination: 80% range by size bucket (all origins)", md(["Freq", "Kind", "h", "Size", "Log-ratios", "Low end", "High end", ""], sz)))
    return res


def _apes_by_company(rows: Sequence[BT.Row]) -> Dict[str, Dict[str, List[float]]]:
    out: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r.actual > 0:
            out[r.symbol][r.model].append(abs(r.estimate - r.actual) / r.actual * 100)
    return out


def gap_interval(by_co: Dict[str, Dict[str, List[float]]], a: str, b: str, draws: int = 300, seed: int = 7):
    """MdAPE(a) - MdAPE(b) and its 90% interval from resampling companies (the forecasts of one company stay together)."""
    syms = [s for s, d in by_co.items() if a in d and b in d]
    if not syms:
        return None
    rng = np.random.default_rng(seed)
    A = [np.asarray(by_co[s][a]) for s in syms]
    B = [np.asarray(by_co[s][b]) for s in syms]
    point = float(np.median(np.concatenate(A)) - np.median(np.concatenate(B)))
    diffs = []
    for _ in range(draws):
        pick = rng.integers(0, len(syms), len(syms))
        diffs.append(np.median(np.concatenate([A[i] for i in pick])) - np.median(np.concatenate([B[i] for i in pick])))
    lo, hi = np.quantile(diffs, [0.05, 0.95])
    return point, float(lo), float(hi)


def key_numbers(rows: List[BT.Row], ranges: dict) -> tuple:
    """One row per kind, frequency and horizon: the engine model with the lowest median APE on the common forecasts, naive, the FinLit model and the
    card (annual 1, 3, 5), the gap to naive and to FinLit with a 90% company-bootstrap interval, and the held-out coverage of the winner's range."""
    body, nums = [], {}
    for freq, core in (("annual", CORE_ANNUAL), ("quarterly", CORE_QUARTERLY)):
        for kind in BT.KINDS:
            for h in range(1, BT.MAX_H[freq] + 1):
                existing = freq == "annual" and h in BT.CARD_SPANS
                hr = [r for r in rows if r.freq == freq and r.kind == kind and r.h == h]
                names = present(hr, WITH_EXISTING) if existing else core
                rs = BT.common(hr, names)
                s = {m[0]: v for m, v in BT.summarise(rs, ("model",)).items()}
                if not s:
                    continue
                engine = [m for m in names if m in s and m not in ("card_cagr", "finlit") and s[m].get("mdape") is not None]
                lead = min(engine, key=lambda m: (s[m]["mdape"], s[m]["mase"] or 0))
                by_co = _apes_by_company(rs)
                g_naive = gap_interval(by_co, lead, "naive") if lead != "naive" else None
                g_fin = gap_interval(by_co, lead, "finlit") if "finlit" in s else None
                rg = ranges.get(f"{kind}/{freq}/{lead}/{h}", {})
                ho = rg.get("held_out", {})
                cov = f"{ho['coverage']:.1f}" if ho.get("testable") else "not testable"
                band = (f"{(np.exp(rg['q10']) - 1) * 100:+.0f}% .. {(np.exp(rg['q90']) - 1) * 100:+.0f}%") if rg.get("q10") is not None else "-"
                pair = lambda m: f"{s[m]['mdape']:.1f} / {s[m]['mase']:.2f}" if m in s and s[m].get("mdape") is not None else "-"  # noqa: E731
                gap = lambda g: f"{g[0]:+.1f} ({g[1]:+.1f} .. {g[2]:+.1f})" if g else "-"  # noqa: E731
                body.append([kind, freq, h, s[lead]["n"], LABEL[lead], pair(lead), pair("naive"), gap(g_naive), pair("finlit"),
                             gap(g_fin), pair("card_cagr"), band, cov])
                nums[f"{kind}/{freq}/{h}"] = {"lead": lead, "n": s[lead]["n"], "metrics": {m: s[m] for m in s}, "gap_naive": g_naive, "gap_finlit": g_fin,
                                              "range": [rg.get("q10"), rg.get("q90")], "coverage": ho.get("coverage") if ho.get("testable") else None}
    head = ["Kind", "Freq", "h", "n", "Lowest median APE (engine)", "MdAPE % / MASE", "Naive", "Gap to naive, pts (90% interval)", "FinLit model",
            "Gap to FinLit, pts (90% interval)", "Card CAGR", "80% range", "Held-out coverage %"]
    return md(head, body), nums


RECOMMENDED = {("revenue", "annual"): "combination", ("profit", "annual"): "naive", ("revenue", "quarterly"): "combination",
               ("profit", "quarterly"): "theta_nsa"}


def recommended_table(rows: List[BT.Row], ranges: dict) -> tuple:
    """The models TEST.md recommends, per horizon, on the same forecasts as naive (and the FinLit model where it has a figure)."""
    body, nums = [], {}
    for (kind, freq), model in RECOMMENDED.items():
        for h in range(1, BT.MAX_H[freq] + 1):
            hr = [r for r in rows if r.freq == freq and r.kind == kind and r.h == h]
            names = sorted({model, "naive"} | ({"finlit"} if any(r.model == "finlit" for r in hr) else set()))
            rs = BT.common(hr, names)
            s = {m[0]: v for m, v in BT.summarise(rs, ("model",)).items()}
            if model not in s:
                continue
            by_co = _apes_by_company(rs)
            gn = gap_interval(by_co, model, "naive") if model != "naive" else None
            gf = gap_interval(by_co, model, "finlit") if "finlit" in s else None
            rg = ranges.get(f"{kind}/{freq}/{model}/{h}", {})
            ho = rg.get("held_out", {})
            pair = lambda m: f"{s[m]['mdape']:.1f} / {s[m]['mase']:.2f}" if m in s and s[m].get("mdape") is not None else "-"  # noqa: E731
            gap = lambda g: f"{g[0]:+.1f} ({g[1]:+.1f} .. {g[2]:+.1f})" if g else "-"  # noqa: E731
            body.append([kind, freq, h, LABEL[model], s[model]["n"], pair(model), pair("naive"), gap(gn), pair("finlit"), gap(gf),
                         fmt(s[model].get("beat_naive")), fmt(s[model].get("bias")),
                         f"{ho['coverage']:.1f}" if ho.get("testable") else "not testable"])
            nums[f"{kind}/{freq}/{h}"] = {"model": model, "metrics": s, "gap_naive": gn, "gap_finlit": gf}
    head = ["Kind", "Freq", "h", "Model", "n", "MdAPE % / MASE", "Naive", "Gap to naive (90%)", "FinLit model", "Gap to FinLit (90%)",
            "Beats naive %", "Bias %", "Held-out coverage %"]
    return md(head, body), nums


def run_main(comps: List[BT.CompanyData]):
    book = BT.SectorBook(comps)
    annual = {**BT.core_models("annual"), "card_cagr": BT.card_model, "finlit": BT.finlit_model(book)}
    quarterly = BT.core_models("quarterly")
    rows: List[BT.Row] = []
    refusals: Dict[tuple, Dict[str, int]] = defaultdict(dict)
    for c in comps:
        for kind in BT.KINDS:
            rows += BT.walk_forward(c, "annual", kind, annual, refusals=refusals[(kind, "annual")])
            rows += BT.walk_forward(c, "quarterly", kind, quarterly, refusals=refusals[(kind, "quarterly")])
    return rows, refusals


def _prophet_one(c: BT.CompanyData):
    from finlit.forecast.prophet_model import prophet_forecast
    spent = [0.0]

    def pm(y, h, ctx):
        t = time.perf_counter()
        f = prophet_forecast(y, ctx["ends"], h)
        spent[0] += time.perf_counter() - t
        return f
    models = {**{k: v for k, v in BT.core_models("quarterly").items() if k in ("naive", "seasonal_naive", "seasonal_naive_plain", "damped_trend", "theta")},
              "prophet": pm}
    rows: List[BT.Row] = []
    for kind in BT.KINDS:
        rows += BT.walk_forward(c, "quarterly", kind, models)
    fits = len({(r.kind, r.origin) for r in rows if r.model == "prophet"})
    return rows, spent[0], fits


def run_prophet(comps: List[BT.CompanyData], workers: int) -> str:
    from finlit.forecast.prophet_model import available
    why = available()
    if why:
        return f"Prophet experiment not run: {why}"
    t0 = time.perf_counter()
    if workers > 1:
        from multiprocessing import Pool
        with Pool(workers) as p:
            got = p.map(_prophet_one, comps, chunksize=4)
    else:
        got = [_prophet_one(c) for c in comps]
    wall = time.perf_counter() - t0
    rows = [r for g in got for r in g[0]]
    secs = sum(g[1] for g in got)
    fits = sum(g[2] for g in got)
    used = len({r.symbol for r in rows if r.model == "prophet"})
    order = ["naive", "seasonal_naive_plain", "seasonal_naive", "damped_trend", "theta", "combination", "prophet"]
    parts = [f"Companies with a quarterly test: {used}. Prophet fits: {fits}, fitting time {secs:.0f} s in total, {secs / max(fits, 1):.2f} s a fit, "
             f"{secs / max(used, 1):.2f} s a company (each company has up to 4 origins x 2 kinds). Wall time with {workers} worker(s): {wall:.0f} s."]
    nums = {}
    for kind in BT.KINDS:
        cm = BT.common([r for r in rows if r.kind == kind], order)
        s = BT.summarise(cm, ("h", "model"))
        body = [metric_row(h, m, v) for (h, m), v in sorted(s.items(), key=lambda kv: (kv[0][0], order.index(kv[0][1])))]
        parts.append(f"\n### {kind.title()}, quarterly, with Prophet (same forecasts)\n\n" + md(METRIC_HEAD, body))
        nums[kind] = {f"{h}/{m}": v for (h, m), v in s.items()}
        # Prophet alone against seasonal naive, per company-origin, as a paired share
        pair = defaultdict(dict)
        for r in cm:
            pair[(r.symbol, r.origin, r.outcome)][r.model] = abs(r.estimate - r.actual)
        wins = [d["prophet"] < d["seasonal_naive"] for d in pair.values() if "prophet" in d and "seasonal_naive" in d]
        wins_c = [d["prophet"] < d["combination"] for d in pair.values() if "prophet" in d and "combination" in d]
        parts.append(f"\nProphet's error was smaller than seasonal naive x growth in {100 * sum(wins) / max(len(wins), 1):.1f}% of {len(wins)} paired "
                     f"forecasts, and smaller than the combination in {100 * sum(wins_c) / max(len(wins_c), 1):.1f}%.")
    print(json.dumps({"prophet": nums, "seconds": secs, "fits": fits, "companies": used, "wall": wall}), file=sys.stderr)
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--index")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--json")
    ap.add_argument("--prophet", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args()
    comps = load(a.data_dir, read_index(a.index), a.limit)
    if a.prophet:
        print("## Prophet experiment (quarterly)\n")
        print(run_prophet(comps, a.workers))
        return
    t0 = time.perf_counter()
    rows, refusals = run_main(comps)
    took = time.perf_counter() - t0
    print(f"# Forecast walk-forward test\n\n{len(rows)} scored estimates in {took:.0f} s.\n")
    print(data_summary(comps, rows) + "\n")
    t = tables(rows, refusals)
    rt = range_tables(rows, ["naive", "drift", "damped_trend", "theta", "combination", "seasonal_naive", "theta_nsa", "finlit", "card_cagr"])
    kt, kn = key_numbers(rows, rt["numbers"])
    rtab, rn = recommended_table(rows, rt["numbers"])
    print(f"## Key numbers\n\n{kt}\n")
    print(f"## The recommended models against naive and the FinLit model\n\n{rtab}\n")
    for title, body in t["sections"] + rt["sections"]:
        print(f"## {title}\n\n{body}\n")
    if a.json:
        Path(a.json).write_text(json.dumps({"key": kn, "recommended": rn, "tables": t["numbers"], "ranges": rt["numbers"]}, indent=1, default=str))


if __name__ == "__main__":
    main()
