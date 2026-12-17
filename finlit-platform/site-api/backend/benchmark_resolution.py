"""Reported valuation benchmarks shared by the dashboard and premium report."""
try:
    from .financial_records import num
except ImportError:
    from financial_records import num

RATIO_KEYS = {"P/E": "pe", "P/B": "pb", "EV/EBITDA": "ev_ebitda"}


def number(value):
    return num(value.replace(",", "").strip() if isinstance(value, str) else value)


def reported_benchmarks(finedge_rows, upstox_rows, retrieved_at):
    observations = []
    for provider, rows in (("FinEdge", finedge_rows), ("Upstox", upstox_rows)):
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            key = RATIO_KEYS.get(str(row.get("name") or "").upper())
            if not key:
                continue
            # Do not relabel a provider's sector comparison as an industry median.
            fields = ("sector_value",) if provider == "Upstox" else ("industry_value", "industryValue", "peerMedian")
            value = next((number(row[field]) for field in fields if number(row.get(field)) is not None), None)
            if value is None:
                continue
            observations.append({"key": key, "value": value, "provider": provider,
                                 "scope": "sector" if provider == "Upstox" else "industry",
                                 "method": "reported benchmark", "retrievedAt": retrieved_at,
                                 "statementBasis": "unspecified", "asOf": None})
    return observations


def select_reported_benchmarks(observations):
    values, details = {}, {}
    # Explicit provider benchmarks precede calculated peer medians.
    for provider in ("FinEdge", "Upstox"):
        for item in observations:
            key, value = item.get("key"), number(item.get("value"))
            if item.get("provider") != provider or key not in RATIO_KEYS.values() or value is None or value <= 0:
                continue
            target = "industry_median_" + key  # Existing scoring slot; scope is disclosed separately.
            if target not in values:
                values[target], details[target] = value, dict(item)
    return values, details


# 3.6.22 (owner, 15 December 2026; LTM Ltd): a reported benchmark is used only when it is plausible. LTM's P/E of 25.35x was compared with an Upstox
# "sector" P/E of 1.41x (its 12 listed IT peers: median 22.8x), which made P/E vs sector 17.98x, "Very weak", and the Valuation pillar 0/100.
# Set aside: a value below the floor no sector trades at, or one more than PLAUSIBLE_FACTOR times above or below the company's own multiple.
# The next source in the order (the calculated peer median, then FinLit's own median) takes its place; the report says what was set aside and why.
PLAUSIBLE_FACTOR = 5.0
PLAUSIBLE_FLOOR = {"pe": 3.0, "pb": 0.2, "ev_ebitda": 1.0}
PLAUSIBLE_CEILING = {"pe": 500.0, "pb": 100.0, "ev_ebitda": 200.0}
NAMES = {"pe": "P/E", "pb": "P/B", "ev_ebitda": "EV/EBITDA"}


def implausible(key, value, company=None):
    """The reason a reported benchmark is set aside, or None when it is plausible."""
    value = number(value)
    if value is None or key not in PLAUSIBLE_FLOOR:
        return None
    name = NAMES[key]
    if value < PLAUSIBLE_FLOOR[key]:
        return f"a {name} of {value:.2f}x is below {PLAUSIBLE_FLOOR[key]:g}x, which no sector trades at"
    if value > PLAUSIBLE_CEILING[key]:
        return f"a {name} of {value:.2f}x is above {PLAUSIBLE_CEILING[key]:g}x"
    own = number(company)
    if own is not None and own > 0 and not own / PLAUSIBLE_FACTOR <= value <= own * PLAUSIBLE_FACTOR:
        return f"it is more than {PLAUSIBLE_FACTOR:g} times {'below' if value < own else 'above'} the company's own {name} of {own:.2f}x"
    return None


def screen_reported(values, details, company):
    """Drop implausible reported benchmarks. Returns (values, details, set_aside {target: {provider, scope, value, reason}})."""
    kept_v, kept_d, aside = {}, {}, {}
    for target, value in values.items():
        key = target.replace("industry_median_", "")
        reason = implausible(key, value, (company or {}).get(key))
        if reason:
            info = details.get(target, {})
            aside[target] = {"provider": info.get("provider"), "scope": info.get("scope"), "value": value, "reason": reason}
            continue
        kept_v[target], kept_d[target] = value, details.get(target)
    return kept_v, kept_d, aside


def merge_sector_values(company_ratios, upstox_ratios):
    """Keep FinEdge company values; fill each missing comparison independently."""
    lookup = {str(r.get("name") or "").upper(): r for r in upstox_ratios if isinstance(r, dict)}
    result = []
    for row in company_ratios:
        merged = dict(row)
        other = lookup.get(str(row.get("name") or "").upper(), {})
        if number(merged.get("sector_value")) is None and number(other.get("sector_value")) is not None:
            merged.update(sector_value=number(other["sector_value"]), sector_source="Upstox")
        result.append(merged)
    return result
