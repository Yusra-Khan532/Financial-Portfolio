"""Kaggle runner (docs/WORLD.md, Part 24): paste this file into one code cell of a Kaggle notebook, or upload it as a script kernel.

It runs the SAME client as GitHub Actions (finlit/world/offload/client.py: signed export in, compute, signed results out), so a task moves between
runners without any change on the server. Its first real use is the yearly annual-report pass (Part 13b, about 10,000 pre-extracted pages on the
free GPU); until that task exists it runs world-betas, which proves the notebook, the secret and the route end to end.

Set up once in the notebook (Kaggle, not the repository):
  * Add-ons > Secrets: OFFLOAD_SECRET, the same value as in the server's /opt/finlit/.env.aws and the repository's Actions secrets;
  * Settings > Internet: on (the notebook clones the public repository and calls https://finlitventures.com).
Nothing else is needed: no database, no key in the notebook's text. The notebook's own output shows counts only.

FinLit AI's own writer (task #814, plan F6): set OFFLOAD_TASK=own-writer (Add-ons > Secrets, or the environment) and this notebook is the second
free route for the nightly precomputed answers: it installs the model runner (runners/writer-requirements.txt, quietly) and the client writes
with the same pinned open model as on GitHub Actions (CPU; Kaggle's GPU is not needed for a 1.7B model). Its output still shows counts only.

FinLit AI's deep reports (task #862, A3-auto; docs/finlit-ai/A3-AUTO.md): set OFFLOAD_TASK=deep-writer and this notebook is the main writing route
(Kaggle's free GPU; GitHub Actions' CPU is the fallback, about 2 reports a run). The runner builds each fact file from FinLit's public routes
with the fact script and fills the code part from finlit/learn, so the checkout takes the backend's finlit and scripts folders (the Actions
workflow takes the same); with a GPU (nvidia-smi present) the model runner is built for CUDA and every layer goes on the GPU
(OFFLOAD_GPU_LAYERS=-1); without one it runs on the CPU as on Actions. Settings > Accelerator: a GPU; Internet on; OFFLOAD_SECRET as above.
"""
import os
import shutil
import subprocess  # nosec B404 - fixed commands, no shell
import sys
from typing import Dict, List, Tuple

TASK = os.environ.get("OFFLOAD_TASK", "world-betas")
REPO = "https://github.com/Yusra-Khan532/Financial-Portfolio.git"
WORK = "/kaggle/working/finlit"


def secret() -> str:
    try:
        from kaggle_secrets import UserSecretsClient     # present inside Kaggle notebooks only
        return UserSecretsClient().get_secret("OFFLOAD_SECRET")
    except Exception:   # noqa: BLE001 - outside Kaggle, the environment variable is used
        return os.environ.get("OFFLOAD_SECRET", "")


OFFLOAD_ONLY = ["finlit-platform/backend/finlit/world/offload"]
DEEP = ["finlit-platform/backend/finlit", "finlit-platform/backend/scripts"]    # the fact script and finlit/learn, as offload-deep-writer.yml


def plan(task: str, gpu: bool) -> Tuple[List[str], Dict[str, str], Dict[str, str]]:
    """(the folders to check out, the environment for the model runner's install, the environment added for the client). Pure: tested."""
    paths = DEEP if task == "deep-writer" else OFFLOAD_ONLY
    build: Dict[str, str] = {}
    run: Dict[str, str] = {}
    if task == "deep-writer" and gpu:
        build["CMAKE_ARGS"] = "-DGGML_CUDA=on"              # llama-cpp-python built for Kaggle's GPU (from source, as on Actions)
        run["OFFLOAD_GPU_LAYERS"] = os.environ.get("OFFLOAD_GPU_LAYERS") or "-1"
    return paths, build, run


def main() -> int:
    gpu = shutil.which("nvidia-smi") is not None
    paths, build, run = plan(TASK, gpu)
    if not os.path.isdir(WORK):
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", "--quiet", REPO, WORK], check=True)  # nosec B603 B607
    subprocess.run(["git", "-C", WORK, "sparse-checkout", "set", *paths], check=True)  # nosec B603 B607 - every run: a notebook reused for another task
    env = {**os.environ, "OFFLOAD_SECRET": secret(), **run}
    backend = os.path.join(WORK, "finlit-platform", "backend")
    if TASK == "own-writer" or TASK == "deep-writer":
        req = os.path.join(backend, "finlit", "world", "offload", "runners", "writer-requirements.txt")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", req], check=True, stdout=subprocess.DEVNULL,  # nosec B603
                       env={**os.environ, **build})
    return subprocess.run([sys.executable, "-m", "finlit.world.offload.client", TASK, "--runner", "kaggle"], cwd=backend, env=env).returncode  # nosec B603


if __name__ == "__main__":
    sys.exit(main())
