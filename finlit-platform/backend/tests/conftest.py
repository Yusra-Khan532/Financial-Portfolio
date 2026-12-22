import gzip
import os
import json
from pathlib import Path

import pytest

# Task #767: answer cards (finlit/ask/cards.py) answer a plain first question ("What is P/E?") without the model. The older FinLit AI tests use such
# questions to drive the written answer through a fake model, so the suite runs with cards off; tests/test_ask_cards_767.py switches them on.
os.environ.setdefault("ASK_CARDS", "off")

FIXTURES = Path(__file__).parent / "fixtures" / "finedge"

# fixture file -> bundle key used by finlit.snapshot.build
BUNDLE_FILES = {
    "profile": "company_profile_reliance.json",
    "peers": "peers_reliance_group_sector.json",
    "quote": "quote.json",
    "pl_annual": "financials_reliance_period_annual_statement_code_pl.json",
    "bs_annual": "financials_reliance_period_annual_statement_code_bs.json",
    "cf_annual": "financials_reliance_period_annual_statement_code_cf.json",
    "pl_quarterly": "financials_reliance_period_quarterly_statement_code_pl.json",
    "segments": "segment_revenue_reliance_period_annual_statement_code_pl.json",
    "ratios_pr": "ratios_reliance_ratio_type_pr.json",
    "ratios_le": "ratios_reliance_ratio_type_le.json",
    "ratios_li": "ratios_reliance_ratio_type_li.json",
    "ratios_ef": "ratios_reliance_ratio_type_ef.json",
    "growth": "financial_metrics_reliance_ratio_type_gr.json",
    "basic": "basic_financials_reliance_statement_code_pl.json",
    "daily_quotes": "daily_quotes_reliance.json",
    "daily_price_ratios": "daily_price_ratios_reliance.json",
    "annual_price_ratios": "annual_price_ratios_reliance.json",
    "shareholding": "shareholdings_pattern_reliance_period_quarterly.json",
    "dividends": "dividend_reliance.json",
    "corporate_actions": "corporate_actions_all.json",
    "announcements": "corp_announcements.json",
}


def load(name):
    path = FIXTURES / name
    if name.endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return json.load(fh)
    return json.loads(path.read_text())


@pytest.fixture(scope="session")
def reliance_bundle():
    bundle = {key: load(name) for key, name in BUNDLE_FILES.items()}
    bundle.update(symbol="RELIANCE", statement="standalone")
    return bundle


@pytest.fixture(scope="session")
def reliance_sections(reliance_bundle):
    from finlit.snapshot import build
    return build(reliance_bundle)


@pytest.fixture(autouse=True)
def _mf_clock(monkeypatch):
    """The recorded AMFI files are dated late October 2026; the future-date guard in finlit.mf compares with the real clock. Tests see a fixed
    'today' after every recorded date, so they do not depend on the day they run (the guard itself is tested with an explicit date)."""
    from datetime import date
    try:
        from finlit import mf
    except Exception:
        return
    monkeypatch.setattr(mf, "india_today", lambda: date(2099, 1, 1))


@pytest.fixture(autouse=True)
def _no_instant_fill(monkeypatch):
    """Adding a fund starts a background fill of its returns from the public mirror; no test may reach the network."""
    try:
        from finlit import mf_fill
    except Exception:
        return
    monkeypatch.setattr(mf_fill, "BACKGROUND", False)


@pytest.fixture(autouse=True, scope="session")
def _learn_clean_once():
    """CI speed (21 Dec 2026): every Learn loader run (learn/loader.py sync) cleans the same ~19,600 pack HTML strings through content.clean (HTML
    sanitizing and the preview-sentence regexes); about 27 s of CPU each time, repeated in dozens of tests. content.clean's answer depends only on the
    text and on the published addresses, which content._published_slugs keeps for the whole process (lru_cache), so the suite keeps each answer for
    the session, keyed by the text, and forgets them all whenever that address map is made again: changed text or a new map is cleaned afresh.
    The live site is unchanged (this is the test suite only), and the tests of sanitize.clean itself call it directly."""
    try:
        from finlit.learn import content
    except Exception:
        yield
        return
    original, kept, made_with = content.clean, {}, [None]

    def clean(h: str) -> str:
        addresses = content.published_slugs()
        if addresses is not made_with[0]:          # the address map was made again: nothing kept from the old one is used
            kept.clear()
            made_with[0] = addresses
        if h not in kept:
            kept[h] = original(h)
        return kept[h]

    content.clean = clean
    yield
    content.clean = original


class rows_set_aside:
    """async with rows_set_aside(pool, "company_classification"): the table's rows are copied, the table is emptied for the block, and afterwards
    it holds exactly the copied rows again (whatever the block wrote is gone). For a test whose answer depends on a whole table that other tests
    write to (22 Dec 2026: test_taxonomy's classify_all() left 5,745 classifications, and test_isin's industry list then started with
    "Industrial Products"), and for a test that writes a whole table and must leave it as it found it."""

    def __init__(self, pool, table: str):
        assert table.replace("_", "").isalnum(), table
        self.pool, self.table, self.rows = pool, table, []

    async def __aenter__(self):
        async with self.pool.acquire() as conn:
            self.rows = await conn.fetch(f"SELECT * FROM {self.table}")   # nosec B608 - a table name checked above
            await conn.execute(f"DELETE FROM {self.table}")                 # nosec B608
        return self

    async def __aexit__(self, *exc):
        async with self.pool.acquire() as conn, conn.transaction():
            await conn.execute(f"DELETE FROM {self.table}")                 # nosec B608
            if self.rows:
                await conn.copy_records_to_table(self.table, records=[tuple(r.values()) for r in self.rows], columns=list(self.rows[0].keys()))
        return False


@pytest.fixture(autouse=True)
def _fresh_hot_cache():
    """The website's short-lived answer cache (finlit/hotcache.py) lives in the process: each test starts with it empty, so a list one test read is never
    the answer another test (another database) gets."""
    from finlit.hotcache import CACHE
    CACHE.clear()
    yield
    CACHE.clear()


# 11 Dec 2026 (website-wide stalls): a known heavy builder that runs on the event loop fails the test that reached it (finlit/looplag.py off_loop).
os.environ.setdefault("LOOP_GUARD", "strict")


@pytest.fixture(autouse=True)
def _fresh_preset_frame():
    """The on-demand screens share one frame for two minutes (presets/service.py shared_frame): each test starts without one, so a frame built on
    another test's database is never reused."""
    try:
        from finlit.presets import service
    except Exception:
        yield
        return
    service.reset_frame()
    yield
    service.reset_frame()


@pytest.fixture(autouse=True)
def _fresh_preset_menu():
    """Task #659 (fault 15): the menu of screens is kept ready-made for two minutes (presets/api.py _menu): each test starts without one, so a menu built on
    another test's database is never served."""
    try:
        from finlit.presets import api
    except Exception:
        yield
        return
    api.forget_menu()
    yield
    api.forget_menu()


# CI shard balance (scripts/ci_shards.py): with PYTEST_FILE_TIMINGS=<path>, the run writes the wall seconds each test file took (setup, call and
# teardown of its tests, module fixtures included) to that JSON file. Platform CI uploads it per shard; `ci_shards.py merge` folds the files into
# tests/ci_timings.json. Without the variable nothing is measured or written.
_FILE_SECONDS: dict = {}
_TEST_STARTED: dict = {}


def pytest_runtest_logstart(nodeid, location):
    if os.environ.get("PYTEST_FILE_TIMINGS"):
        import time
        _TEST_STARTED[nodeid] = time.monotonic()


def pytest_runtest_logfinish(nodeid, location):
    started = _TEST_STARTED.pop(nodeid, None)
    if started is not None:
        import time
        path = nodeid.split("::", 1)[0]
        _FILE_SECONDS[path] = _FILE_SECONDS.get(path, 0.0) + time.monotonic() - started


def pytest_sessionfinish(session, exitstatus):
    out = os.environ.get("PYTEST_FILE_TIMINGS")
    if out:
        Path(out).write_text(json.dumps({k: round(v, 2) for k, v in sorted(_FILE_SECONDS.items())}, indent=0) + "\n")
