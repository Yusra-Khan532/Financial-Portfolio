"""Task #659, fault 3 (the team's check of 17 Dec 2026): Rating upgrades compares scores of the same scoring version only."""
from datetime import date, timedelta

import pytest

from finlit.presets import service as svc
from test_integration import make_settings, store  # noqa: F401  (fixtures)


def test_rise_fields_reads_two_scores_of_one_version():
    assert svc.rise_fields(79.7, 79.7) == {"prism_rise_30d": 0.0, "prism_band_up": 0}
    assert svc.rise_fields(66.0, 60.0) == {"prism_rise_30d": 6.0, "prism_band_up": 1}
    assert svc.rise_fields(None, 60.0) == {} and svc.rise_fields(60.0, None) == {}


@pytest.mark.integration
async def test_a_new_scoring_version_is_not_read_as_an_upgrade(store):  # noqa: F811
    """TAJGVK read +26.2 on Rating upgrades: 53.5 under the old version on 20 Nov, 79.7 under the new one from 28 Nov to today. Only the new version's rows
    count, so the change is 0 and it is not upgraded. A company that rose under one version keeps its rise."""
    today = date(2026, 12, 17)
    pool = store.pool
    await pool.execute("DELETE FROM prism_history WHERE symbol IN ('TAJGVK', 'RISECO')")
    rows = [("TAJGVK", today - timedelta(days=27), "3.6.10", 53.5), ("TAJGVK", today - timedelta(days=19), "3.6.11", 79.7), ("TAJGVK", today, "3.6.11", 79.7),
            ("RISECO", today - timedelta(days=20), "3.6.11", 60.0), ("RISECO", today, "3.6.11", 66.0)]
    for sym, day, ver, final in rows:
        await pool.execute("INSERT INTO prism_history (symbol, statement, day, model_version, final, status) VALUES ($1, 'consolidated', $2, $3, $4, 'RATED')",
                           sym, day, ver, final)
    prism = {"TAJGVK": {"prism_final": 79.7}, "RISECO": {"prism_final": 66.0}}
    span = await svc._rating_changes(store, prism, today)
    assert prism["TAJGVK"]["prism_rise_30d"] == 0.0 and prism["TAJGVK"]["prism_band_up"] == 0
    assert prism["RISECO"]["prism_rise_30d"] == 6.0 and prism["RISECO"]["prism_band_up"] == 1
    assert span >= 19
    await pool.execute("DELETE FROM prism_history WHERE symbol IN ('TAJGVK', 'RISECO')")
