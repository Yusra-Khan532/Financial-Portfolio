"""Platform CI's backend shards (scripts/ci_shards.py): every test file runs in exactly one shard, the plan is the same on every run, a new file
without a measured time still runs, and the committed timings keep the longest shard close to the average."""
import importlib.util
import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("ci_shards", BACKEND / "scripts" / "ci_shards.py")
ci_shards = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci_shards)


def test_every_test_file_runs_in_exactly_one_shard():
    files = ci_shards.test_files()
    assert "tests/test_ci_shards.py" in files
    shards = ci_shards.plan(files, ci_shards.load_timings(), ci_shards.SHARDS)
    flat = [f for shard in shards for f in shard]
    assert sorted(flat) == files
    assert len(flat) == len(set(flat))
    assert all(shards)


def test_the_list_command_gives_the_same_files_as_the_plan(capsys):
    files = ci_shards.test_files()
    shards = ci_shards.plan(files, ci_shards.load_timings(), ci_shards.SHARDS)
    listed = []
    for i in range(ci_shards.SHARDS):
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
    loads = [ci_shards.planned_seconds(shard, timings) for shard in ci_shards.plan(files, timings, ci_shards.SHARDS)]
    assert max(loads) <= 1.05 * sum(loads) / ci_shards.SHARDS


def test_merge_averages_with_the_kept_time_keeps_unmeasured_ones_and_drops_removed_files(tmp_path):
    fresh = tmp_path / "timings-0.json"
    fresh.write_text(json.dumps({"tests/test_a.py": 12.0, "tests/test_new.py": 7.04}))
    merged = ci_shards.merge([str(fresh)], ["tests/test_a.py", "tests/test_b.py", "tests/test_new.py"],
                             {"tests/test_a.py": 2.0, "tests/test_b.py": 2.0, "tests/test_gone.py": 3.0})
    assert merged == {"tests/test_a.py": 7.0, "tests/test_b.py": 2.0, "tests/test_new.py": 7.0}


def test_the_workflow_runs_every_planned_shard():
    """A file is planned into one of SHARDS shards; if the workflow's matrix listed fewer, that shard's files would never run on CI (and with more,
    a shard would get no files and fail). The matrix must be exactly 0 to SHARDS - 1."""
    wf = (BACKEND.parent.parent / ".github" / "workflows" / "platform-ci.yml").read_text()
    m = re.search(r"\n  backend-shard:\n.*?\n        shard: \[([0-9, ]+)\]", wf, re.S)
    assert m, "backend-shard's matrix not found in platform-ci.yml"
    assert [int(x) for x in m.group(1).split(",")] == list(range(ci_shards.SHARDS))
