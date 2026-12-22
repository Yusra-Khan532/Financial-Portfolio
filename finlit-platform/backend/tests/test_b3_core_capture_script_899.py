"""The read-only B3 script (scripts/b3_core_capture.py) names the same core parts as the loader and runs end to end on a database."""
import importlib.util
from pathlib import Path

import pytest
from test_integration import store  # noqa: F401

from finlit import worker

SPEC = importlib.util.spec_from_file_location("b3_core_capture", Path(__file__).resolve().parents[1] / "scripts" / "b3_core_capture.py")
b3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b3)


def test_its_core_parts_are_the_loaders():
    assert set(b3.CORE) == set(worker.CORE_PARTS)
    assert "READ ONLY" in Path(SPEC.origin).read_text()


@pytest.mark.integration
async def test_it_runs_read_only_on_a_database(store, capsys):  # noqa: F811
    import os
    await b3.main(os.environ.get("TEST_DATABASE_URL", ""))
    out = capsys.readouterr().out
    assert out.startswith("top 2,500 ") and "cited by a live deep report" in out
