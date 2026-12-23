"""The sector job finishes inside its 90-minute limit, and a slow run says where its time went (12 Dec 2026).

From 10 Dec 2026 the `sectors` job was stopped by its 90-minute limit four times in a row and nothing said which step took the time. Measured on a
synthetic NSE folder of the real size (2,800 stocks, 2,701 sessions): the build's score stages spent most of their time in `canonical()`, which scanned
every peer list (about 1,300 symbols) once per market-cap entry (about 2,500) for every stock, twice: about 400 million calls a night. It is now one
dictionary lookup. The NSE download (step 1) gets only the time the build leaves, and every stage is recorded while it runs.
"""
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import sector_fakes as fakes
from finlit import sector_data as sd
from finlit import sector_job as sj
from finlit_technicals import api as A
from finlit_technicals import peers as PR

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 10, 29, 19, 34, tzinfo=IST)


class Store:
    redis = None


@pytest.fixture(autouse=True)
def small_sets(monkeypatch):
    monkeypatch.setattr(sj, "MIN_STOCK_FILES", 1)
    sd.clear_cache()
    yield
    sd.clear_cache()


@pytest.fixture
def records(monkeypatch):
    """Every run record the job writes (record_run, shown at /api/mf/status), in order."""
    from finlit import mf
    seen = []

    async def record_run(store, cmd, info):
        seen.append((cmd, dict(info)))
    monkeypatch.setattr(mf, "record_run", record_run)
    return seen


def make_nse(root: Path, marker: str = "a") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name in ("bhav_2026.csv.gz", "idx_2026.csv.gz"):
        (root / name).write_bytes(marker.encode())
    return root


def env_for(tmp_path, **extra):
    return {"SECTOR_NSE_DIR": str(tmp_path / "nse"), "SECTOR_OUT_DIR": str(tmp_path / "out"), "SECTORS_ENABLED": "1", **extra}


async def fetch_ok(nse, timeout):
    return {"status": "ok", "message": "up to date"}


async def feed_none(store, nse, expected):
    return {"status": "nothing-new", "message": "no session after the folder's newest yet", "days": []}


def old_canonical(symbol, db):
    """The scan that canonical() replaced, kept here as the reference its answers must equal."""
    s = symbol.strip().upper().split(":")[-1]
    key = PR.norm_symbol(s)
    for _, _, lst in db.entries:
        for x in lst:
            if PR.norm_symbol(x) == key:
                return x.upper()
    return s


# ------------------------------------------------------------------------------------------------ the root cause: canonical() was a scan
def test_canonical_gives_exactly_the_answers_of_the_scan_it_replaced():
    db = A.peer_db()
    listed = sorted({x for _, _, lst in db.entries for x in lst})
    asked = listed + [x.lower() for x in listed] + [x.replace("_", "-") for x in listed] + [x.replace("&", "_") for x in listed]
    asked += ["NSE:" + x for x in listed[:200]] + [" m_m ", "nse:bajaj-auto", "NOT-LISTED", "zzz&q", ""]
    assert len(listed) > 500
    for s in asked:
        assert A.canonical(s, db) == old_canonical(s, db), s
    # a symbol spelt two ways in the lists: the first spelling in list order wins, as in the scan
    two = PR.PeerDB([("I", "a", ["M_M", "TCS"]), ("S", "b", ["M&M", "tcs"])])
    assert A.canonical("m&m", two) == "M_M" == old_canonical("m&m", two) and A.canonical("Tcs", two) == "TCS"
    two.entries = [("I", "c", ["M&M"])]                    # new lists: the index follows them
    assert A.canonical("M_M", two) == "M&M"


def test_stage_timing_guard_the_peer_share_lookup_costs_one_lookup_per_market_value(monkeypatch):
    """The score stage's lookup per stock (api._peer_result: every market-cap entry spelt as the peer lists spell it). Before: ~1,300 symbol
    normalisations per entry (about 3.3 million per stock, ~0.6 s of the ~0.9 s a stock took on one core); now one per entry. Two guards: a count that
    cannot depend on the machine, and a time with a wide margin (the old scan took about 5 s for this loop on the machine it was measured on)."""
    db = A.peer_db()
    listed = [x for _, _, lst in db.entries for x in lst]
    caps = {f"{x}": 1000.0 for x in listed} | {f"NEW{i}": 10.0 for i in range(1200)}         # about 2,500 entries, as on the server
    A.canonical("TCS", db)                                                                      # the index is built once per list file
    calls = [0]
    real = A.norm_symbol

    def counting(s):
        calls[0] += 1
        return real(s)
    monkeypatch.setattr(A, "norm_symbol", counting)
    monkeypatch.setattr(PR, "norm_symbol", counting)
    t = time.thread_time()              # (was time.perf_counter(): another clock than the end's, so `took` was negative and never failed)
    for _stock in range(2):                                                                     # score() and peer_label() each do it once
        for s in caps:
            A.canonical(s, db)
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    took = time.thread_time() - t
    assert calls[0] <= 2 * len(caps), calls[0]
    assert took < 0.5, f"{took:.2f} s for {2 * len(caps)} lookups"


# ------------------------------------------------------------------------------------------------ every stage is recorded while it runs
async def test_each_stage_is_recorded_while_it_runs_and_the_result_lists_every_stage_with_its_seconds(tmp_path, records, monkeypatch):
    make_nse(tmp_path / "nse")

    class Runner:
        @staticmethod
        def run_staged(nse, building, symbols, progress, resume=False, on_stage=None):
            for name in ("panel", "prepare", "score 1 of 2", "score 2 of 2", "merge"):
                on_stage(name)
            fakes.make_release(Path(building), date="2026-10-29", stocks=3)
            return [{"symbol": f"S{i}"} for i in range(3)]
    monkeypatch.setattr(sj, "staged_runner", lambda: Runner)
    res = await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch_ok, feed_fn=feed_none, now=NOW)
    assert res["status"] == "ok"
    names = [s["stage"] for s in res["stages"]]
    assert names[0].startswith("feed") and names[1].startswith("fetch: NSE's archive (at most ")
    assert names[2:] == ["build", "build: panel", "build: prepare", "build: score 1 of 2", "build: score 2 of 2", "build: merge", "check and publish"]
    assert all(isinstance(s["seconds"], float) and s["seconds"] >= 0 for s in res["stages"])
    running = [info for cmd, info in records if cmd == sj.RUN_NAME and info.get("status") == "running"]
    assert [r["stage"] for r in running] == names                                     # one note per stage, in order
    assert running[3]["stages"] == res["stages"][:3]                                  # each note carries the stages finished before it
    assert records[-1][1]["status"] == "ok" and records[-1][1]["stages"] == res["stages"]   # the result is written last and replaces the notes


async def test_a_run_stopped_in_a_stage_leaves_that_stage_as_its_record(tmp_path, records, monkeypatch):
    """The supervisor's kill at the limit ends the process: no result is written, so the last note is what /api/mf/status shows. A failure inside a
    stage also names it in the reason."""
    make_nse(tmp_path / "nse")

    class Runner:
        @staticmethod
        def run_staged(nse, building, symbols, progress, resume=False, on_stage=None):
            on_stage("panel")
            on_stage("score 3 of 4")
            raise RuntimeError("the 'score' step was killed (most likely out of memory)")
    monkeypatch.setattr(sj, "staged_runner", lambda: Runner)
    res = await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch_ok, feed_fn=feed_none, now=NOW)
    assert res["status"] == "error" and "(in the stage: build: score 3 of 4)" in res["reason"]
    notes = [info["stage"] for cmd, info in records if info.get("status") == "running"]
    assert notes[-1] == "build: score 3 of 4"
    assert res["stages"][-1]["stage"] == "build: score 3 of 4"


async def test_a_rerun_keeps_the_stages_already_done(tmp_path, records, monkeypatch):
    """Resume: a run stopped part-way keeps its finished score parts; the next run on the same price files continues in the same build folder and runs
    only what is left (the kept parts are not run again: finlit_technicals/tests/test_staged_equals_single_run.py proves the files are the same)."""
    make_nse(tmp_path / "nse")
    told = []

    class Runner:
        @staticmethod
        def run_staged(nse, building, symbols, progress, resume=False, on_stage=None):
            assert resume is True
            work = Path(building).parent / f"{Path(building).name}.work"
            work.mkdir(parents=True, exist_ok=True)
            on_stage("panel")
            for k in range(3):
                if (work / f"part-{k}.pkl").is_file():
                    continue                                    # kept from the run that was stopped
                on_stage(f"score {k + 1} of 3")
                told.append(k)
                if k == 1 and not (work / "stopped-once").exists():
                    (work / "stopped-once").write_text("x")
                    raise TimeoutError("stopped by the time limit")
                (work / f"part-{k}.pkl").write_text("done")
            on_stage("merge")
            fakes.make_release(Path(building), date="2026-10-29", stocks=3)
            return [{"symbol": f"S{i}"} for i in range(3)]
    monkeypatch.setattr(sj, "staged_runner", lambda: Runner)
    first = await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch_ok, feed_fn=feed_none, now=NOW)
    assert first["status"] == "error" and told == [0, 1]
    second = await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch_ok, feed_fn=feed_none, now=NOW + timedelta(minutes=32))
    assert second["status"] == "ok" and told == [0, 1, 1, 2]                          # part 1 (score 1 of 3) is not run again
    assert [s["stage"] for s in second["stages"] if s["stage"].startswith("build: score")] == ["build: score 2 of 3", "build: score 3 of 3"]


# ------------------------------------------------------------------------------------------------ the NSE download gets only the time the build leaves
def test_the_download_gets_only_the_time_the_build_leaves_under_the_limit():
    assert sj.fetch_budget_min({}, {}, 0) == 35.0                       # 90 - 10 spare - 45 (no measured build yet), under the 40-minute cap
    assert sj.fetch_budget_min({}, {"batch_seconds": 600}, 0) == 40.0   # a 10-minute build leaves the whole cap
    assert sj.fetch_budget_min({}, {"batch_seconds": 3600}, 60) == 4.0  # an hour's build: 90 - 10 - 1 - 75
    assert sj.fetch_budget_min({}, {"batch_seconds": 9000}, 0) == sj.FETCH_FLOOR_MIN
    assert sj.fetch_budget_min({"SECTOR_FETCH_MAX_MIN": "12"}, {"batch_seconds": 600}, 0) == 12.0


async def test_the_download_is_given_that_budget(tmp_path, monkeypatch):
    make_nse(tmp_path / "nse")
    asked = []

    async def fetch(nse, timeout):
        asked.append(timeout)
        return {"status": "ok", "message": "up to date"}

    def batch(nse, building, symbols, progress):
        fakes.make_release(Path(building), date="2026-10-29", stocks=3)
        return [{"symbol": f"S{i}"} for i in range(3)]
    await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch, feed_fn=feed_none, batch_fn=batch, now=NOW)
    meta = sd.sector_meta(sd.live_release(tmp_path / "out"))
    assert isinstance(meta["batch_seconds"], int) and asked == [35.0]   # no build measured before the first one
    make_nse(tmp_path / "nse", marker="next")
    await sj.refresh(Store(), env=env_for(tmp_path), fetch_fn=fetch, feed_fn=feed_none, batch_fn=batch, now=NOW + timedelta(hours=1))
    assert asked[1] == sj.fetch_budget_min({}, meta, 0) or abs(asked[1] - sj.fetch_budget_min({}, meta, 0)) <= 0.2


def test_the_job_limit_the_budget_uses_is_the_registry_limit():
    from finlit.jobs.registry import by_name
    job = by_name({})["sectors"]
    assert job.max_runtime_min == sj.JOB_LIMIT_MIN and job.resumable


# ------------------------------------------------------------------------------------------------ AMFI's lists are parsed once, not in every stage
def test_amfi_lists_are_parsed_once_and_read_back_the_same(tmp_path, monkeypatch):
    """Every stage of the build (prepare, each score part, merge) and the breadth and rotation-sets jobs opened the 21 AMFI workbooks again: about 13 s
    each on one core. The parsed frame is kept in the panel's cache folder (never inside amfi/, which the job's signature counts) until a list changes."""
    import sys
    sys.path.insert(0, str(Path(sj.BACKEND_DIR) / "finlit_technicals" / "tests"))
    from big_fixture import write_big_folder
    from finlit_technicals import universe as U
    nse = tmp_path / "nse"
    write_big_folder(nse, n_stocks=40, start="2025-01-01", end="2026-01-30", log=lambda *a: None)
    files_before = sorted(p.name for p in (nse / "amfi").iterdir())
    sig_before = sj.signature(nse)
    first = U.load_amfi(str(nse / "amfi"))
    assert len(first) > 0 and (nse / ".finlit_cache" / "amfi-lists.pkl").is_file()
    assert sorted(p.name for p in (nse / "amfi").iterdir()) == files_before and sj.signature(nse) == sig_before

    def no_parse(files):
        raise AssertionError("parsed again")
    monkeypatch.setattr(U, "_parse_amfi", no_parse)
    again = U.load_amfi(str(nse / "amfi"))
    assert again.equals(first) and list(again.dtypes) == list(first.dtypes)
    monkeypatch.undo()
    newest = sorted((nse / "amfi").glob("*.xlsx"))[-1]
    os.utime(newest, (newest.stat().st_atime, newest.stat().st_mtime + 100))      # a list that changed is parsed again
    parsed = []
    real = U._parse_amfi
    monkeypatch.setattr(U, "_parse_amfi", lambda files: parsed.append(1) or real(files))
    assert U.load_amfi(str(nse / "amfi")).equals(first) and parsed == [1]


# ------------------------------------------------------------------------------------------------ an unchanged NSE list is not written again
def test_an_unchanged_reference_list_keeps_its_file_so_the_next_run_sees_the_same_data(tmp_path, monkeypatch):
    """fetch-nse wrote NSE's reference lists (symbol changes, the equity list) on every run, so their modification time changed every time: the sector
    job's signature (which counts it) never matched the live set's, and a run after a finished one built everything again; the panel cache, keyed on
    the same times, was rebuilt too. An unchanged list is now left as it is; a changed one is written."""
    from finlit_technicals import fetch
    monkeypatch.setattr(fetch, "HERE", tmp_path)
    monkeypatch.setattr(fetch, "LOG", None, raising=False)
    monkeypatch.setattr(fetch, "log", lambda *a, **k: None)
    bodies = {url: f"SYMBOL,NAME\nA{k},x\n".encode() for k, url in enumerate(fetch.REF.values())}

    class F:
        def get(self, url, referer=None):
            return 200, bodies[url]
    fetch.fetch_refs(F())
    (tmp_path / "bhav_2026.csv.gz").write_bytes(b"x")
    (tmp_path / "idx_2026.csv.gz").write_bytes(b"x")
    for p in (tmp_path / "ref").iterdir():
        os.utime(p, ns=(p.stat().st_atime_ns, p.stat().st_mtime_ns - 10**10))           # written ten seconds ago
    stamps = {p.name: p.stat().st_mtime_ns for p in (tmp_path / "ref").iterdir()}
    sig = sj.signature(tmp_path)
    fetch.fetch_refs(F())
    assert {p.name: p.stat().st_mtime_ns for p in (tmp_path / "ref").iterdir()} == stamps and sj.signature(tmp_path) == sig
    first = next(iter(fetch.REF.values()))
    bodies[first] = b"SYMBOL,NAME\nCHANGED,y\n"
    fetch.fetch_refs(F())
    assert (tmp_path / "ref" / next(iter(fetch.REF))).read_bytes() == b"SYMBOL,NAME\nCHANGED,y\n" and sj.signature(tmp_path) != sig
