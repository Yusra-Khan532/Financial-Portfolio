"""The one guard of the full Learn measure stays full (CI speed, 23 Dec 2026).

tests/conftest.py's `learn_measure_sample` fixture lets tests that never read the Learn part of ask/passages.evaluate measure it on a sample.
test_learn_pieces_844.py is the ONE place that runs the measure on the full question set and asserts what it finds, so it must never get that
fixture: not by name in the file, not through a module or test mark, not as a test argument, and the fixture itself must never be autouse."""

import ast
import inspect
from pathlib import Path

HERE = Path(__file__).parent
GUARD = HERE / "test_learn_pieces_844.py"


def test_the_full_learn_measure_file_never_opts_into_the_sample():
    src = GUARD.read_text()
    assert "learn_measure_sample" not in src
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert "learn_measure_sample" not in [a.arg for a in node.args.args], node.name


def test_the_guard_file_still_measures_the_full_set():
    src = GUARD.read_text()
    assert "evaluate.measure(" in src and "DP.evaluate(" in src     # the measure itself, and evaluate's Learn part, are both run there


def test_the_sample_fixture_is_opt_in_only():
    import conftest
    fn = conftest.learn_measure_sample
    marker = getattr(fn, "_pytestfixturefunction", None) or getattr(fn, "_fixture_function_marker", None)
    assert marker is not None, "learn_measure_sample is no longer a fixture"
    assert not marker.autouse
    assert "async def sample" in inspect.getsource(fn)


def test_only_files_that_never_read_the_learn_part_use_the_sample():
    users = {p.name for p in HERE.glob("test_*.py") if p.name != Path(__file__).name and "learn_measure_sample" in p.read_text()}
    assert users == {"test_ask_622.py", "test_ask_623.py", "test_ownrank_800.py", "test_ownvec_759.py"}, \
        "a file that uses learn_measure_sample must never read evaluate's 'learn' answer; add it here only after checking that"
