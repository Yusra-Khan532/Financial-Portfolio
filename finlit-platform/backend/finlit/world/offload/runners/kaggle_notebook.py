"""Kaggle runner (docs/WORLD.md, Part 24): paste this file into one code cell of a Kaggle notebook, or upload it as a script kernel.

It runs the SAME client as GitHub Actions (finlit/world/offload/client.py: signed export in, compute, signed results out), so a task moves between
runners without any change on the server. Its first real use is the yearly annual-report pass (Part 13b, about 10,000 pre-extracted pages on the
free GPU); until that task exists it runs world-betas, which proves the notebook, the secret and the route end to end.

Set up once in the notebook (Kaggle, not the repository):
  * Add-ons > Secrets: OFFLOAD_SECRET, the same value as in the server's /opt/finlit/.env.aws and the repository's Actions secrets;
  * Settings > Internet: on (the notebook clones the public repository and calls https://finlitventures.com).
Nothing else is needed: no pip install, no database, no key in the notebook's text. The notebook's own output shows counts only.
"""
import os
import subprocess  # nosec B404 - fixed commands, no shell
import sys

TASK = os.environ.get("OFFLOAD_TASK", "world-betas")
REPO = "https://github.com/Yusra-Khan532/Financial-Portfolio.git"
WORK = "/kaggle/working/finlit"


def secret() -> str:
    try:
        from kaggle_secrets import UserSecretsClient     # present inside Kaggle notebooks only
        return UserSecretsClient().get_secret("OFFLOAD_SECRET")
    except Exception:   # noqa: BLE001 - outside Kaggle, the environment variable is used
        return os.environ.get("OFFLOAD_SECRET", "")


def main() -> int:
    if not os.path.isdir(WORK):
        subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse", "--quiet", REPO, WORK], check=True)  # nosec B603 B607
        subprocess.run(["git", "-C", WORK, "sparse-checkout", "set", "finlit-platform/backend/finlit/world/offload"], check=True)  # nosec B603 B607
    env = {**os.environ, "OFFLOAD_SECRET": secret()}
    backend = os.path.join(WORK, "finlit-platform", "backend")
    return subprocess.run([sys.executable, "-m", "finlit.world.offload.client", TASK, "--runner", "kaggle"], cwd=backend, env=env).returncode  # nosec B603


if __name__ == "__main__":
    sys.exit(main())
