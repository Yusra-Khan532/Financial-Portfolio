"""For #862 (A3-auto, 22 Dec 2026): the Kaggle notebook runs the deep writer, the main writing route on Kaggle's free GPU. Before, the notebook
checked out only world/offload (the deep writer also needs finlit/learn and the fact script), installed the model runner for own-writer only,
and never put the model on the GPU, so the team's one-time setup would have failed at the first run."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

NB = Path(__file__).resolve().parents[1] / "finlit" / "world" / "offload" / "runners" / "kaggle_notebook.py"
WF = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "offload-deep-writer.yml"


def _nb(monkeypatch, task):
    monkeypatch.setenv("OFFLOAD_TASK", task)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)    # no __pycache__ in runners/: the lint reads every file there
    spec = importlib.util.spec_from_file_location(f"kaggle_nb_{task.replace('-', '_')}", NB)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_deep_writer_checks_out_what_the_actions_workflow_does():
    wf = WF.read_text(encoding="utf-8")
    for path in ("finlit-platform/backend/finlit", "finlit-platform/backend/scripts"):
        assert path in wf                         # the Actions route takes these, so the Kaggle route takes the same


@pytest.mark.parametrize("gpu", [True, False])
def test_the_plan_for_each_task(monkeypatch, gpu):
    monkeypatch.delenv("OFFLOAD_GPU_LAYERS", raising=False)
    nb = _nb(monkeypatch, "deep-writer")
    paths, build, run = nb.plan("deep-writer", gpu)
    assert paths == ["finlit-platform/backend/finlit", "finlit-platform/backend/scripts"]
    assert (build, run) == (({"CMAKE_ARGS": "-DGGML_CUDA=on"}, {"OFFLOAD_GPU_LAYERS": "-1"}) if gpu else ({}, {}))
    for task in ("world-betas", "own-writer"):         # the other tasks keep the small checkout and the CPU
        assert nb.plan(task, gpu) == (["finlit-platform/backend/finlit/world/offload"], {}, {})


def test_a_layer_count_the_team_sets_is_kept(monkeypatch):
    monkeypatch.setenv("OFFLOAD_GPU_LAYERS", "20")
    assert _nb(monkeypatch, "deep-writer").plan("deep-writer", True)[2] == {"OFFLOAD_GPU_LAYERS": "20"}


def test_main_runs_the_deep_writer_on_the_gpu_with_the_secret_and_the_full_checkout(monkeypatch, tmp_path):
    nb = _nb(monkeypatch, "deep-writer")
    monkeypatch.delenv("OFFLOAD_GPU_LAYERS", raising=False)
    monkeypatch.setattr(nb, "WORK", str(tmp_path / "finlit"))
    monkeypatch.setattr(nb.shutil, "which", lambda name: "/usr/bin/nvidia-smi" if name == "nvidia-smi" else None)
    monkeypatch.setattr(nb, "secret", lambda: "s3cret")
    calls = []

    class Done:
        returncode = 0

    def fake_run(cmd, **kw):
        calls.append((cmd, kw))
        return Done()
    monkeypatch.setattr(nb.subprocess, "run", fake_run)
    assert nb.main() == 0
    cmds = [c for c, _ in calls]
    assert cmds[0][:2] == ["git", "clone"]
    assert cmds[1][-2:] == ["finlit-platform/backend/finlit", "finlit-platform/backend/scripts"] and "sparse-checkout" in cmds[1]
    pip, pip_kw = calls[2]
    assert pip[1:4] == ["-m", "pip", "install"] and pip[-1].endswith("writer-requirements.txt")
    assert pip_kw["env"]["CMAKE_ARGS"] == "-DGGML_CUDA=on" and "OFFLOAD_SECRET" not in pip_kw["env"] or pip_kw["env"].get("OFFLOAD_SECRET") != "s3cret"
    client, client_kw = calls[3]
    assert client[-4:] == ["finlit.world.offload.client", "deep-writer", "--runner", "kaggle"]
    assert client_kw["env"]["OFFLOAD_SECRET"] == "s3cret" and client_kw["env"]["OFFLOAD_GPU_LAYERS"] == "-1"


def test_the_runner_still_prints_nothing_of_its_own():
    from finlit.world.offload import lint
    assert not [p for p in lint.check_all(Path(__file__).resolve().parents[3]) if "kaggle" in p]
    assert "print(" not in NB.read_text(encoding="utf-8")
