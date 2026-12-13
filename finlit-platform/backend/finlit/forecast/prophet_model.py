"""An optional adapter for the Prophet curve-fitting library (MIT licence), for quarterly series only.

Prophet is imported inside the function, so this module loads without it. When Prophet is not installed the function returns a Forecast with no values
and a reason. Settings: yearly pattern with 2 Fourier terms (a smooth shape over the year, enough for four quarters), no weekly or daily pattern,
default trend with change points, no uncertainty sampling (ranges come from measured errors, not from Prophet's own band), logging kept quiet.
Positive series are fitted on the logarithm of the values; a series with a zero or a loss is fitted on the values themselves.
"""

from __future__ import annotations

import calendar
import logging
from datetime import date
from typing import List, Optional, Sequence

from .models import LOG_NOTE, SIGNED_NOTE, Forecast, check, positive

MIN_QUARTERS = 8
FOURIER_TERMS = 2


def _quiet() -> None:
    """The library logs every fit at INFO level and a warning about an optional plotting package at import: keep both out of the logs."""
    for name in ("prophet", "prophet.plot", "cmdstanpy"):
        logging.getLogger(name).disabled = True


def quarter_ends_after(last: date, h: int) -> List[date]:
    """The next h quarter-end dates after `last` (each the last day of the month three months later)."""
    out, y, mth = [], last.year, last.month
    for _ in range(h):
        mth += 3
        if mth > 12:
            y, mth = y + 1, mth - 12
        out.append(date(y, mth, calendar.monthrange(y, mth)[1]))
    return out


def prophet_forecast(y: Sequence[float], ends: Sequence[str], h: int) -> Forecast:
    """Estimates for the h quarters after the last one. `ends`: the period-end date of each value (YYYY-MM-DD), oldest first."""
    x, why = check(y, h, MIN_QUARTERS, "prophet")
    if why:
        return Forecast("prophet", None, why)
    if ends is None or len(ends) != len(x):
        return Forecast("prophet", None, "Each quarter needs its period-end date.")
    try:
        ds = [date.fromisoformat(str(e)[:10]) for e in ends]
    except ValueError:
        return Forecast("prophet", None, "A period-end date could not be read.")
    _quiet()
    try:
        import numpy as np
        import pandas as pd
        from prophet import Prophet  # imported here: an optional package
    except ImportError:
        return Forecast("prophet", None, "The Prophet package is not installed on this server, so this model was not run.")
    logged = positive(x)
    series = np.log(x) if logged else x
    df = pd.DataFrame({"ds": pd.to_datetime(ds), "y": series})
    model = Prophet(yearly_seasonality=FOURIER_TERMS, weekly_seasonality=False, daily_seasonality=False, uncertainty_samples=0)
    try:
        model.fit(df)
    except Exception as e:  # noqa: BLE001 - the fitting library can fail in many ways on short series; report it, never crash the caller
        return Forecast("prophet", None, f"The Prophet fit did not finish ({type(e).__name__}).")
    fut = pd.DataFrame({"ds": pd.to_datetime(quarter_ends_after(ds[-1], h))})
    yhat = model.predict(fut)["yhat"].to_numpy(dtype=float)
    vals = np.exp(yhat) if logged else yhat
    if not all(np.isfinite(vals)):
        return Forecast("prophet", None, "The calculation did not give a finite number, so no estimate is shown.")
    note = (LOG_NOTE if logged else SIGNED_NOTE) + f" Prophet: trend with change points and a yearly pattern of {FOURIER_TERMS} Fourier terms."
    return Forecast("prophet", tuple(float(v) for v in vals), None, note)


def available() -> Optional[str]:
    """None when Prophet can be imported, else the reason."""
    _quiet()
    try:
        import prophet  # noqa: F401
    except ImportError:
        return "The Prophet package is not installed on this server."
    return None
