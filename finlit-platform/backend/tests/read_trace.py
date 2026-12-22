"""What the backend test suite reads (CI speed, 22 Dec 2026): with PYTEST_READ_FILES=<path>, every repository file a test opens, every repository
directory it lists and every program it starts are recorded (Python audit hooks: "open", "os.listdir", "os.scandir", "subprocess.Popen"),
together with the files of every imported module, and written to that path as JSON when the session ends.

CI's backend shards write it on every run. It is the measured read-set behind finlit-platform/backend/tests/ci_backend_inputs.json, the
committed list of the backend tests' inputs that decides when a pull request may skip the backend shards (.github/scripts/backend_scope.py),
and the drift guard (backend_scope.py check) fails a shard whose tests read a file that list does not declare.
Without PYTEST_READ_FILES nothing is installed.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_OUT = os.environ.get("PYTEST_READ_FILES")
_files: set = set()
_dirs: set = set()
_programs: set = set()


def _rel(p):
    try:
        path = Path(os.fsdecode(p))
        if not path.is_absolute():
            path = Path.cwd() / path
        r = path.resolve().relative_to(ROOT)
    except (TypeError, ValueError, OSError):
        return None
    s = r.as_posix()
    if s.startswith(".git/") or "__pycache__" in s or s.endswith((".pyc", ".pyo")):
        return None
    return s


def _hook(event, args):
    try:
        if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
            mode = args[1] if len(args) > 1 and isinstance(args[1], str) else "r"
            if "r" in mode or "+" in mode or not mode:
                r = _rel(args[0])
                if r:
                    _files.add(r)
        elif event in ("os.listdir", "os.scandir") and args:
            r = _rel(args[0] if args[0] is not None else ".")
            if r is not None:
                _dirs.add(r or ".")
        elif event == "subprocess.Popen" and len(args) > 1:
            argv = args[1]
            argv = [argv] if isinstance(argv, (str, bytes)) else list(argv or [])
            _programs.add(" ".join(os.fsdecode(a) if isinstance(a, (str, bytes)) else str(a) for a in argv)[:300])
    except Exception:   # nosec B110 - recording must never change what a test does
        pass


def install():
    if _OUT:
        sys.addaudithook(_hook)


def write():
    if not _OUT:
        return
    mods = set()
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        r = _rel(f) if f else None
        if r:
            mods.add(r)
    Path(_OUT).write_text(json.dumps({"files": sorted(_files | mods), "dirs": sorted(_dirs), "programs": sorted(_programs)}, indent=1))
