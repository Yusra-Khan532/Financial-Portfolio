"""The backup before a deploy (deploy/aws/auto-deploy.sh, 11 Dec 2026): a deploy reuses a recent saved copy of the database only when it changes
none of DATA_PATHS, the code that changes what the database holds when the site starts (the SQL migrations and Store.migrate() with the one-time
data steps it runs). If migrate() ever runs a module that DATA_PATHS does not name, a deploy that changes that module could skip the fresh copy:
this test fails first."""
import ast
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
AUTO_DEPLOY = BACKEND.parent / "deploy" / "aws" / "auto-deploy.sh"


def _data_paths() -> list[str]:
    m = re.search(r'^DATA_PATHS="([^"]+)"', AUTO_DEPLOY.read_text(), re.M)
    assert m, "DATA_PATHS is not in auto-deploy.sh"
    return m.group(1).split()


def _covered(path: str, data_paths: list[str]) -> bool:
    return any(path == p or path.startswith(p.rstrip("/") + "/") for p in data_paths)


def _migrate_modules() -> set[str]:
    """Every finlit module Store.migrate() imports (relative imports inside the method), as repository paths."""
    tree = ast.parse((BACKEND / "finlit" / "store.py").read_text())
    store = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Store")
    migrate = next(n for n in store.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "migrate")
    out = set()
    for node in ast.walk(migrate):
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            pkg = (node.module or "").replace(".", "/")
            for alias in node.names:
                base = BACKEND / "finlit" / pkg
                mod = base / f"{alias.name}.py"
                if mod.exists():                               # from .world import register  -> finlit/world/register.py
                    out.add(str(mod.relative_to(BACKEND.parent)))
                elif (base / alias.name).is_dir():             # from . import learn         -> finlit/learn/
                    out.add(str((base / alias.name).relative_to(BACKEND.parent)) + "/")
                else:                                          # from .learn import loader   -> finlit/learn/loader.py (handled above); a name in a module
                    out.add(str(base.with_suffix(".py").relative_to(BACKEND.parent)))
    return out


def test_data_paths_cover_every_start_up_data_step():
    data_paths = _data_paths()
    modules = _migrate_modules()
    assert {"backend/finlit/iq_retire.py", "backend/finlit/learn/loader.py", "backend/finlit/world/register.py"} <= modules   # the parser sees them
    missing = sorted(m for m in modules if not _covered(m, data_paths))
    assert not missing, f"Store.migrate() runs {missing}; add them to DATA_PATHS in deploy/aws/auto-deploy.sh"


def test_data_paths_cover_the_migrations_and_store():
    data_paths = _data_paths()
    assert _covered("backend/finlit/migrations/001_init.sql", data_paths)
    assert _covered("backend/finlit/store.py", data_paths)


def test_register_data_is_covered_with_register():
    """world/register.py syncs world_sources from world/register_data.py: a change to the data file changes the database too."""
    assert _covered("backend/finlit/world/register_data.py", _data_paths())


def test_every_data_path_exists():
    root = BACKEND.parent
    gone = [p for p in _data_paths() if not (root / p).exists()]
    assert not gone, f"DATA_PATHS names paths that do not exist: {gone}"
