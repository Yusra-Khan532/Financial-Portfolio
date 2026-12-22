"""A finished test's app must leave memory. When it does not, a long run slows down until tests that measure time fail by chance (22 Dec 2026)."""
import gc
import weakref

from fastapi import FastAPI

from tests.conftest import _forget_route_functions


def _built_app():
    app = FastAPI()

    @app.get("/x")
    async def x():
        return {"app": app.title}

    return weakref.ref(app)


def test_an_app_leaves_memory_once_its_test_is_over():
    ref = _built_app()
    _forget_route_functions()
    gc.collect()
    assert ref() is None
