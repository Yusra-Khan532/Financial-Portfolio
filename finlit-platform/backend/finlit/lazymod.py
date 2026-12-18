"""A module that loads on its first use, not when the file naming it is imported (18 Dec 2026, the server's RAM).

The website process imported the AI SDKs (anthropic, openai: about 80 MB) and numpy (about 20 MB) at start, through FinLit AI's modules, before
anyone asked a question. On a 2 GB server that swaps, every MB a new website container needs at start counts twice during a deploy (the old and
the new container run together). `anthropic = lazy("anthropic")` gives the same module object the import would: the first attribute read loads
it in full (Python's own importlib.util.LazyLoader, thread-safe since 3.12), so `anthropic.AsyncAnthropic(...)`, `except anthropic.APIError`
and tests that patch it work unchanged. Only a module-level use (a tuple of its exception classes, say) would load it at once; keep such uses
in functions."""
from __future__ import annotations

import importlib.util
import sys
import threading
from types import ModuleType

_lock = threading.Lock()


def lazy(name: str) -> ModuleType:
    """The module `name`, loaded on its first attribute read. Already imported: that module itself."""
    with _lock:
        mod = sys.modules.get(name)
        if mod is not None:
            return mod
        spec = importlib.util.find_spec(name)
        if spec is None or spec.loader is None:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        loader = importlib.util.LazyLoader(spec.loader)
        spec.loader = loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        loader.exec_module(mod)
        return mod
