"""Task #892: the switch that shows the mutual fund series to members (env MF_HOLDINGS_SERVE, off unless set).

The nightly `mf-holdings` job stores the series from its first run whatever the switch says. Until the first quiet-gap run's figures are
compared by hand with the filings they link to, the switch stays off: GET /api/ownership/mutual-funds/{symbol}, the shareholding screen and
FinLit AI's get_shareholding say the figures are not yet checked and show DII as today, under its own name. The team turns it on in the
server's .env.aws (MF_HOLDINGS_SERVE=on) once the check is done (docs/OWNERSHIP.md)."""

from __future__ import annotations

import os

ENV = "MF_HOLDINGS_SERVE"
NOT_CHECKED = ("FinLit reads each company's mutual fund line from its shareholding patterns, but those figures are not yet checked against "
               "the filings, so they are not shown yet; the domestic institutions (DII) total, which holds mutual funds, is shown as before.")


def serving() -> bool:
    """True only when the team has turned the switch on (on, 1, true or yes); off when unset."""
    return os.getenv(ENV, "").strip().lower() in ("on", "1", "true", "yes")
