"""Platform CI's backend shards (scripts/ci_shards.py): every test file runs in exactly one shard, the plan is the same on every run, a new file
without a measured time still runs, and the committed timings keep the longest shard close to the average."""
import importlib.util
import json
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("ci_shards", BACKEND / "scripts" / "ci_shards.py")
ci_shards = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci_shards)


def test_every_test_file_runs_in_exactly_one_shard():
    files = ci_shards.test_files()
    assert "tests/test_ci_shards.py" in files
    shards = ci_shards.plan(files, ci_shards.load_timings(), 4)
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == files
    assert len(flat) == len(set(flat))
    assert all(shards)


def test_the_list_command_gives_the_same_files_as_the_plan(capsys):
    files = ci_shards.test_files()
    shards = ci_shards.plan(files, ci_shards.load_timings(), 4)
    listed = []
    for i in range(4):
        assert ci_shards.main(["list", "--shard", str(i)]) == 0
        listed.append(capsys.readouterr().out.split())
    assert listed == shards


def test_the_plan_is_deterministic_and_packs_longest_first():
    files = [f"tests/test_{c}.py" for c in "abcdefg"]
    timings = {"tests/test_a.py": 50, "tests/test_b.py": 40, "tests/test_c.py": 30, "tests/test_d.py": 20, "tests/test_e.py": 10}
    first = ci_shards.plan(files, timings, 2)
    assert first == ci_shards.plan(list(reversed(files)), dict(reversed(list(timings.items()))), 2)
    loads = [sum(timings.get(f, 30) for f in shard) for shard in first]  # f and g are new: they count as the median (30 s)
    assert max(loads) - min(loads) <= 30
    assert sorted(f for shard in first for f in shard) == files


def test_a_new_file_counts_as_the_median_file():
    files = ["tests/test_old1.py", "tests/test_old2.py", "tests/test_old3.py", "tests/test_new.py"]
    timings = {"tests/test_old1.py": 10, "tests/test_old2.py": 20, "tests/test_old3.py": 300}
    shards = ci_shards.plan(files, timings, 2)
    assert ["tests/test_old3.py"] in shards
    assert ["tests/test_new.py", "tests/test_old1.py", "tests/test_old2.py"] in shards


def test_the_committed_timings_balance_the_shards():
    timings = ci_shards.load_timings()
    files = ci_shards.test_files()
    assert timings, "tests/ci_timings.json is missing"
    # A test file deleted or renamed by another PR may still be named in the timings until the next refresh (21 Dec 2026: #1976 removed
    # test_mcp_crawler_page_665.py after the timings were taken, and this check turned every PR red). The plan reads only the files that exist,
    # so such a name is ignored rather than failed on (test_every_test_file_runs_in_exactly_one_shard checks what runs); `merge` drops it at the
    # next refresh.
    loads = ci_shards.shard_seconds(ci_shards.plan(files, timings, 4), timings)      # shard 0 at its verify-mode speed
    assert max(loads) <= 1.05 * sum(loads) / 4


def test_merge_averages_with_the_kept_time_keeps_unmeasured_ones_and_drops_removed_files(tmp_path):
    fresh = tmp_path / "timings-1.json"                     # a shard other than 0 (shard 0's times are scaled: the test below)
    fresh.write_text(json.dumps({"tests/test_a.py": 12.0, "tests/test_new.py": 7.04}))
    merged = ci_shards.merge([str(fresh)], ["tests/test_a.py", "tests/test_b.py", "tests/test_new.py"],
                             {"tests/test_a.py": 2.0, "tests/test_b.py": 2.0, "tests/test_gone.py": 3.0})
    assert merged == {"tests/test_a.py": 7.0, "tests/test_b.py": 2.0, "tests/test_new.py": 7.0}


def test_shard_0_gets_less_work_because_it_runs_in_verify_mode():
    files = [f"tests/test_{i:03d}.py" for i in range(400)]
    timings = {f: 10.0 + (i % 7) for i, f in enumerate(files)}
    shards = ci_shards.plan(files, timings, 4)
    raw = [ci_shards.planned_seconds(s, timings) for s in shards]
    assert raw[0] < min(raw[1:])                                                       # less work on shard 0 ...
    weighted = ci_shards.shard_seconds(shards, timings)
    assert max(weighted) - min(weighted) <= 2 * 17 * ci_shards.SHARD0_SLOWER             # ... the same time once it is counted slower
    assert sorted(f for s in shards for f in s) == files
    assert ci_shards.plan(files, timings, 4, slow0=1.0) != shards                       # the factor changes the plan


def test_merge_keeps_shard_0_times_at_the_other_shards_speed(tmp_path):
    (tmp_path / "timings-0.json").write_text(json.dumps({"tests/test_a.py": 120.0}))
    (tmp_path / "timings-1.json").write_text(json.dumps({"tests/test_b.py": 100.0}))
    merged = ci_shards.merge([str(tmp_path / "timings-0.json"), str(tmp_path / "timings-1.json")], ["tests/test_a.py", "tests/test_b.py"], {})
    assert merged == {"tests/test_a.py": round(120.0 / ci_shards.SHARD0_SLOWER, 1), "tests/test_b.py": 100.0}


def test_a_file_that_uses_ingested_counts_more_on_shard_0():
    """Since #2536, shard 0 (verify mode) gives every `ingested` test a fresh ingest while shards 1 to 3 copy the ingested template."""
    assert ci_shards.uses_ingested("tests/test_auth.py") and not ci_shards.uses_ingested("tests/test_ci_shards.py")
    assert ci_shards.shard0_factor("tests/test_auth.py") == ci_shards.SHARD0_SLOWER_INGESTED > ci_shards.SHARD0_SLOWER
    assert ci_shards.shard0_factor("tests/test_ci_shards.py") == ci_shards.SHARD0_SLOWER
    assert ci_shards.shard0_factor("tests/test_auth.py", slow0=1.0) == 1.0
    files = ["tests/test_auth.py", "tests/test_ci_shards.py"]
    timings = {f: 100.0 for f in files}
    s0 = ci_shards.shard_seconds([files, []], timings)[0]
    assert s0 == 100.0 * ci_shards.SHARD0_SLOWER_INGESTED + 100.0 * ci_shards.SHARD0_SLOWER
