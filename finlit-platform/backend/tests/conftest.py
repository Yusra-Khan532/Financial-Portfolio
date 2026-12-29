import gzip
import hashlib
import os
import json
import random
import sys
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
def _capture_not_over(monkeypatch):
    """The FinEdge capture sends nothing from finedge_end.CAPTURE_STOPS_AT on (#899). Its tests use the real clock, so they see an end far ahead and
    still pass after that day; the stop itself is tested with an explicit instant (tests/test_finedge_plan_files_899.py)."""
    from datetime import datetime, timezone
    from finlit import finedge_capture
    monkeypatch.setattr(finedge_capture, "CAPTURE_STOPS_AT", datetime(2099, 1, 1, tzinfo=timezone.utc))
    monkeypatch.setattr(finedge_capture, "FINAL_EARLIEST", datetime(2098, 1, 1, tzinfo=timezone.utc))


@pytest.fixture(autouse=True)
def _no_instant_fill(monkeypatch):
    """Adding a fund starts a background fill of its returns from the public mirror; no test may reach the network."""
    try:
        from finlit import mf_fill
    except Exception:
        return
    monkeypatch.setattr(mf_fill, "BACKGROUND", False)


WHOLE_INDEX = 1000          # the real company list holds over 5,000; a test's own made-up list a handful


@pytest.fixture(autouse=True)
def _no_made_up_company_list_left():
    """Ask keeps the company list for an hour in the process (finlit/ask/companies.py). A test that gave it a made-up list of two companies left that
    list to every test after it, so in one CI shard "Reliance Industries" was no company (27 Dec 2026: test_results_card before
    test_writer_company_block). A made-up list goes with its test; the whole real list is kept, so it is not read again for each test."""
    yield
    companies = sys.modules.get("finlit.ask.companies")
    if companies and 0 < len(companies._cache["symbols"]) < WHOLE_INDEX:
        companies._cache.update(at=0.0, names=[], symbols=set(), codes={})


@pytest.fixture(autouse=True)
def _answer_documents_keep_to_the_rules(request, monkeypatch):
    """Every valid document an answer test builds is held to answer_rules.py, not only the samples: the rows of a short table, the source names."""
    if not request.node.path.name.startswith("test_answer_"):
        yield
        return
    from answer_rules import faults
    from finlit.ask import answerdoc
    whole, found = answerdoc.validate, []

    def watched(doc, *a, **k):
        out = whole(doc, *a, **k)
        if not out and isinstance(doc, dict):
            found.extend(faults(doc))
        return out
    monkeypatch.setattr(answerdoc, "validate", watched)
    yield
    assert not found, sorted(set(found))


# Kept clean answers carried between CI shards and runs (22 Dec 2026): LEARN_CLEAN_CACHE names a gzip JSON file {"key": ..., "entries": {sha256 of
# the text: answer}} that the shards restore before the tests and save after (actions/cache in platform-ci.yml). Its "key" is the sha256 of the code
# that makes the answer (learn/sanitize.py and learn/content.py, the only inputs besides the text: sanitize imports only the standard library and
# reads no setting), the Python version (html.parser) and the published-address map; a file whose key differs from the one computed now is never
# read. Every CLEAN_CHECK_EVERY-th answer taken from the file is also made afresh and compared: one difference throws the whole file away for the
# session (and is printed), and the fresh answer is the one used. With LEARN_CLEAN_VERIFY=all (CI's shard 0, every run) EVERY answer taken from the
# file is made afresh and compared, and a difference fails the test that met it: each run proves the file against content.clean, and shard 0 costs
# what it cost before the file. Without LEARN_CLEAN_CACHE (a run on a computer) nothing is read or written.
CLEAN_CHECK_EVERY = 25


def _clean_key(content, sanitize, addresses) -> str:
    h = hashlib.sha256()
    for mod in (sanitize, content):
        h.update(Path(mod.__file__).read_bytes())
    h.update(sys.version.encode())
    h.update(json.dumps(sorted(addresses.items())).encode())
    return h.hexdigest()


def _text_key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


def _read_clean_file(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            data = json.load(fh)
        return data["key"], dict(data["entries"])
    except Exception:
        return None, {}


def _write_clean_file(path, key, entries) -> None:
    tmp = f"{path}.tmp"
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
        json.dump({"key": key, "entries": entries}, fh)
    os.replace(tmp, path)


class CleanKeeper:
    """content.clean with its answers kept (see _learn_clean_once and the notes above): in the session's memory always, in LEARN_CLEAN_CACHE's file
    when one is named. tests/test_learn_clean_cache.py drives it with stand-ins."""

    def __init__(self, original, content, sanitize, path=None, verify_all=False):
        self.original, self.content, self.sanitize, self.path, self.verify_all = original, content, sanitize, path, verify_all
        self.kept, self.made_with = {}, None
        self.file_key, self.file_entries = _read_clean_file(path) if path and os.path.exists(path) else (None, {})
        self.key, self.entries, self.made, self.made_by_key = None, {}, {}, {}
        self.used = self.checked = 0
        self.dropped = False

    def __call__(self, h: str) -> str:
        addresses = self.content.published_slugs()
        if addresses is not self.made_with:        # the address map was made again: nothing kept from the old one is used
            self.kept.clear()
            self.made_with = addresses
            if self.path:
                key = _clean_key(self.content, self.sanitize, addresses)
                if key != self.key:
                    self.key, self.made = key, self.made_by_key.setdefault(key, {})
                    self.entries = self.file_entries if key == self.file_key and not self.dropped else {}
        if h not in self.kept:
            tk = _text_key(h) if self.path else None
            got = self.entries.get(tk) if tk else None
            if got is not None:
                self.used += 1
                if self.verify_all or self.used % CLEAN_CHECK_EVERY == 1 or random.random() < 1 / CLEAN_CHECK_EVERY:
                    self.checked += 1
                    fresh = self.original(h)
                    if fresh != got and self.verify_all:
                        raise AssertionError(f"LEARN_CLEAN_CACHE: a kept answer differs from content.clean (text {tk[:12]}): the file is wrong")
                    if fresh != got:                # the file disagrees with content.clean: none of it is used again this session
                        print(f"\nLEARN_CLEAN_CACHE: a kept answer differs from content.clean (text {tk[:12]}); the file is not used", file=sys.stderr)
                        self.entries, self.dropped = {}, True
                        got = fresh
                self.kept[h] = got
            else:
                self.kept[h] = self.original(h)
                if tk:
                    self.made[tk] = self.kept[h]
        return self.kept[h]

    def save(self) -> None:
        if not self.path or not self.made_by_key or self.dropped:
            return
        size = lambda k: len(self.made_by_key[k]) + (len(self.file_entries) if k == self.file_key else 0)
        key = max(self.made_by_key, key=size)      # the map most of the session used, not whichever a test left last
        if self.made_by_key[key] or key != self.file_key:
            try:
                _write_clean_file(self.path, key, {**(self.file_entries if key == self.file_key else {}), **self.made_by_key[key]})
            except Exception as exc:   # nosec B110 - the next run simply makes the answers again
                print(f"\nLEARN_CLEAN_CACHE: not saved ({exc})", file=sys.stderr)


@pytest.fixture(autouse=True, scope="session")
def _learn_clean_once():
    """CI speed (21 Dec 2026): every Learn loader run (learn/loader.py sync) cleans the same ~19,600 pack HTML strings through content.clean (HTML
    sanitizing and the preview-sentence regexes); about 27 s of CPU each time, repeated in dozens of tests. content.clean's answer depends only on the
    text and on the published addresses, which content._published_slugs keeps for the whole process (lru_cache), so the suite keeps each answer for
    the session, keyed by the text, and forgets them all whenever that address map is made again: changed text or a new map is cleaned afresh.
    The live site is unchanged (this is the test suite only), and the tests of sanitize.clean itself call it directly.
    22 Dec 2026: with LEARN_CLEAN_CACHE set, the answers also come from and go to that file (see the notes above CLEAN_CHECK_EVERY), so a CI shard
    no longer makes all of them again at its first load (measured: the first migrate of a fresh database 60.9 s, 35.1 s with every answer at hand)."""
    try:
        from finlit.learn import content, sanitize
    except Exception:
        yield
        return
    original = content.clean
    keeper = CleanKeeper(original, content, sanitize, os.environ.get("LEARN_CLEAN_CACHE") or None, os.environ.get("LEARN_CLEAN_VERIFY") == "all")
    content.clean = keeper
    yield
    content.clean = original
    keeper.save()


@pytest.fixture(autouse=True)
def _ai_outside_on_as_the_tests_were_written():
    """Outside AI is off by default since 22 Dec 2026 (the owner; finlit/ai_modes.py, migration 334). The tests script the outside engines and
    readers with fakes and were written with it on, so each test starts with this process's switch on, not yet read (a read follows the test
    database, which tests/test_integration.py also keeps on). The default itself is tested where it matters (test_privacy_ai_713,
    test_ai_modes_794), which call ai_modes.reset() first; local mode is tested by switching it off."""
    from finlit import ai_modes
    ai_modes.reset()
    ai_modes._state.update(outside=True)
    yield
    ai_modes.reset()


@pytest.fixture(autouse=True)
def _fresh_p1_switches():
    """The phase 1 switches (finlit/p1_flags.py) are remembered for 20 seconds in the process: each test starts without that memory. 27 Dec 2026:
    test_p1_flags_621's made-up switches answered test_track_record_621, which ran within those 20 seconds, and its page was a 404."""
    from finlit import p1_flags
    p1_flags.reset()
    yield
    p1_flags.reset()


TEST_BUDGETS = {"claude": 1000.0, "openai": 1000.0, "perplexity": 1000.0}
TEST_BUDGET = {"on": True}


@pytest.fixture(autouse=True)
def _a_daily_budget_set_as_the_live_server_will_have():
    """The daily cap fails closed since 24 Dec 2026 (ask/engine.py: an engine with no budget does not answer). The writer-path tests script the
    engines with fakes and were written before, with no budget in the switch; in each test the ask route now reads a switch with no budget as
    one with a budget set for every engine, far above anything a test spends, as the owner sets one before switching on (ANSWER-PIPELINE.md
    section 7, step 2). A switch that sets budgets keeps its own. The cap itself is tested in tests/test_writer_cap.py, which turns this off
    (TEST_BUDGET["on"] = False) to see "no budget" stop the writer."""
    from finlit.ask import engine as engines
    real = engines.setting

    async def with_budget(pool):
        v = await real(pool)
        if TEST_BUDGET["on"] and not v.get("budgets"):
            v["budgets"] = dict(TEST_BUDGETS)
        return v

    TEST_BUDGET["on"] = True
    engines.setting = with_budget            # set by hand, not with monkeypatch: some tests call monkeypatch.undo() for their own patches
    engines._spent.update(value={}, at=0.0, day="")
    try:
        yield
    finally:
        engines.setting = real
        TEST_BUDGET["on"] = True
        engines._spent.update(value={}, at=0.0, day="")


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


def _forget_route_functions():
    """FastAPI remembers up to 4,096 route functions in each of these caches, and a remembered route function keeps the whole app it belongs to."""
    from fastapi.dependencies import models
    for cached in (models._is_gen_callable_cached, models._is_async_gen_callable_cached, models._is_coroutine_callable_cached):
        cached.cache_clear()


@pytest.fixture(autouse=True)
def _let_old_apps_go():
    """The site builds one app and keeps it; the tests build a new one each time. Without this every finished test's app stayed in memory, millions of
    objects by the end of a long run, and Python's own clean-up then froze the run for seconds in the middle of tests that measure time."""
    yield
    _forget_route_functions()


# CI speed (22 Dec 2026): the Learn loader's two pure hot functions keep their answers for the session (tests/learn_memo.py).
from learn_memo import _learn_memo  # noqa: E402,F401


LEARN_MEASURE_SAMPLE = 6   # questions per kind


@pytest.fixture
def learn_measure_sample(monkeypatch):
    """CI speed (23 Dec 2026): ask/passages.evaluate (the weekly retrieval test) also measures the Learn pieces (learn/evaluate.measure): every
    question of the Learn set searched over every piece, inside a 300 s time box. Both grow with the Learn pack, so the work grows about as its
    square: after train 20a (61 Learn files) test_ask_623 took 468 s on CI against 191 s the day before. The tests that use this fixture never read
    that part of the answer; they get the same measure, through the same code, on the first LEARN_MEASURE_SAMPLE questions of each kind
    (topic, company-deep, company, item) in the set's own order. The full set, and what it must find, is tested in test_learn_pieces_844.py,
    which does not use this fixture."""
    from finlit.learn import evaluate as learn_eval
    whole = learn_eval.questions

    async def sample(conn):
        qs, per = await whole(conn), {}
        return [q for q in qs if per.setdefault(q["kind"], []).append(q) or len(per[q["kind"]]) <= LEARN_MEASURE_SAMPLE]

    monkeypatch.setattr(learn_eval, "questions", sample)
