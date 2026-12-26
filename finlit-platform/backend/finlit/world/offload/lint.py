"""The public-logs lint (docs/WORLD.md, Part 24): workflow logs in a public repository are public, so an offloaded job may print counts and
timings only. This fails any `.github/workflows/offload-*.yml` that could print rows, bodies or keys, and the client if it prints other than
through say(). Standard library only (no YAML package): it reads the files as text.

    python -m finlit.world.offload.lint            exit 0 when every offload workflow passes, 1 with one line per problem

Run by the offload workflows themselves (their first step) and by the backend tests in CI (tests/test_world_offload.py).

Rules for each offload workflow:
  * every `run:` command is one of ALLOWED (the client, this lint, a pip install): no echo, cat, printf, tee, curl, wget, jq, env, printenv,
    set -x, python -c or a shell script, so nothing but the client's counts reaches the log;
  * no artifact upload and no step debug; permissions are `contents: read` only;
  * a secret is only ever handed to the client step, through `env:`, never written into a command line;
  * workflow inputs reach a command only through `env:` (never `${{ inputs.* }}` inside `run:`), so an input cannot inject a command.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import List, Optional

_TASK = re.compile(r"[a-z][a-z0-9-]+")
_FLAG = re.compile(r"--[a-z][a-z-]*")
_VALUE = re.compile(r"[A-Za-z0-9_.\"$][A-Za-z0-9_.\"$-]*")       # never starts with "-", so a value can never be read as a flag


def _client_command(cmd: str) -> bool:
    """`python[3] -m finlit.world.offload.client <task> [--flag [value]]...`, checked token by token (single spaces): each token is matched on
    its own with an anchored pattern that has no nested repetition, so no input can make the check backtrack (an earlier single regex,
    `( --[a-z-]+( [...-]+)?)*`, could read "---" as a flag or a value and took exponential time on a long run of them)."""
    tok = cmd.split(" ")
    if len(tok) < 4 or tok[0] not in ("python", "python3") or tok[1:3] != ["-m", "finlit.world.offload.client"] or not _TASK.fullmatch(tok[3]):
        return False
    after_flag = False
    for t in tok[4:]:
        if _FLAG.fullmatch(t):
            after_flag = True
        elif after_flag and _VALUE.fullmatch(t):
            after_flag = False                                      # one value per flag
        else:
            return False
    return True


ALLOWED = (
    _client_command,
    re.compile(r"^python3? -m finlit\.world\.offload\.lint$").match,
    re.compile(r"^(python3? -m )?pip install( -q)?( --quiet)? -r [A-Za-z0-9_./-]+$").match,
)
BANNED = (
    (re.compile(r"upload-artifact"), "uploads an artifact (no data artifacts)"),
    (re.compile(r"ACTIONS_(STEP|RUNNER)_DEBUG"), "turns on step debug logging"),
    (re.compile(r"\bset -x\b|\bset -o xtrace\b"), "traces shell commands"),
)
CLIENT_FILES = ("client.py",)
QUIET_FILES = ("writer.py",         # task #814 (F6): the writer's own module prints nothing at all (no prompt, fact or answer can reach a log)
               "sentiment_runner.py",   # task #899: nor does the sentiment runner (no headline, filing or score can reach a log)
               "embed_runner.py")   # task #899: nor does the embedding runner (no Learn text or vector can reach a log)


def _run_commands(text: str) -> List[tuple]:
    """(line number, command) for every command inside a `run:` (one-line or block form)."""
    out, lines = [], text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)(-\s+)?run:\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        indent = len(m.group(1)) + len(m.group(2) or "")
        rest = m.group(3).strip()
        if not rest or rest[0] not in "|>":
            if rest:                    # run: <command>; an empty rest is a mapping (defaults: run: working-directory), not a command
                out.append((i + 1, rest.strip("'\"")))
            i += 1
            continue
        i += 1
        while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
            if lines[i].strip() and not lines[i].strip().startswith("#"):
                out.append((i + 1, lines[i].strip()))
            i += 1
    return out


def check_workflow(path: Path, text: Optional[str] = None) -> List[str]:
    text = path.read_text() if text is None else text
    name, out = path.name, []
    for n, cmd in _run_commands(text):
        if not any(ok(cmd) for ok in ALLOWED):
            out.append(f"{name}:{n}: `{cmd[:80]}` is not an allowed command (an offload workflow runs only the client, the lint and pip install)")
        if "${{" in cmd:
            out.append(f"{name}:{n}: an expression inside a command line (pass it through env:)")
    for n, line in enumerate(text.splitlines(), 1):
        for pat, why in BANNED:
            if pat.search(line):
                out.append(f"{name}:{n}: {why}")
        if "secrets." in line and not re.match(r"^\s*[A-Z][A-Z0-9_]*:\s*\$\{\{\s*secrets\.[A-Z0-9_]+\s*\}\}\s*(#.*)?$", line):
            out.append(f"{name}:{n}: a secret used other than as one env: entry")
    perms = re.search(r"^permissions:\s*(.*)$", text, re.M)
    if not perms:
        out.append(f"{name}: no top-level permissions (offload workflows use contents: read only)")
    else:
        block = perms.group(1).strip()
        if not block:
            following = text[perms.end():].splitlines()[1:]
            body = []
            for line in following:
                if line.startswith((" ", "\t")) and line.strip():
                    body.append(line.strip())
                else:
                    break
            block = ", ".join(body)
        if re.sub(r"[{}\s]", "", block) != "contents:read":
            out.append(f"{name}: permissions must be contents: read only (found {block!r})")
    return out


def check_client(path: Path) -> List[str]:
    """The client prints only through say(): one sys.stdout.write inside say, no print() and no other write."""
    out, text = [], path.read_text()
    if re.search(r"(?<![\w.])print\(", text):
        out.append(f"{path.name}: print() used; every line must go through say()")
    if text.count("sys.stdout.write(") != 1 or text.count("sys.stderr") != 0:
        out.append(f"{path.name}: output written other than in say()")
    return out


def check_quiet(path: Path) -> List[str]:
    """A module the client runs that must print nothing of its own: no print(), no write to stdout or stderr, no logging."""
    text = path.read_text()
    if re.search(r"(?<![\w.])print\(|sys\.std(out|err)|\bimport logging\b|\blogging\.", text):
        return [f"{path.name}: prints or logs on its own (only the client's counts may reach a log)"]
    return []


def repo_root(start: Optional[Path] = None) -> Optional[Path]:
    p = (start or Path(__file__)).resolve()
    for d in [p, *p.parents]:
        if (d / ".github" / "workflows").is_dir():
            return d
    return None


def check_all(root: Optional[Path] = None) -> List[str]:
    root = root or repo_root()
    problems: List[str] = []
    if root is None:
        return ["no .github/workflows folder found above this file"]
    flows = sorted((root / ".github" / "workflows").glob("offload-*.yml"))
    for f in flows:
        problems += check_workflow(f)
    here = Path(__file__).parent
    for c in CLIENT_FILES:
        problems += check_client(here / c)
    for c in QUIET_FILES:
        problems += check_quiet(here / c)
    for r in sorted((here / "runners").glob("*")):     # the Kaggle and Oracle runners print nothing of their own: only the client's counts
        text = r.read_text()
        if re.search(r"(?<![\w.])print\(|\becho\b|\bcat\b|\bset -x\b", text):
            problems.append(f"runners/{r.name}: prints output of its own (only the client's counts may reach a log)")
    return problems


def main() -> int:
    problems = check_all()
    for p in problems:
        sys.stdout.write(p + "\n")
    sys.stdout.write(f"offload lint: {len(problems)} problem(s)\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
