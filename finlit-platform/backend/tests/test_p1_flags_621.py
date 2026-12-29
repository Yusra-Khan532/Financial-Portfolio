"""Task #621 (phase 1 packs): GET /api/features answers each pack's switch; off shows the part to administrators only; the switch list is fixed."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

from finlit import jsonx
from finlit import p1_flags as P


class _Conn:
    def __init__(self, rows): self.rows, self.calls = rows, 0
    async def fetch(self, sql, names):
        self.calls += 1
        assert "feature_flags" in sql and sorted(names) == sorted(P.P1_FLAGS)
        return [{"name": n, "enabled": e} for n, e in self.rows.items()]


class _Acq:
    def __init__(self, conn): self.conn = conn
    async def __aenter__(self): return self.conn
    async def __aexit__(self, *a): return False


def _req(rows):
    conn = _Conn(rows)
    pool = SimpleNamespace(acquire=lambda: _Acq(conn))
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(pool=pool)))), conn


def _answer(monkeypatch, rows, role):
    async def cur(_r): return SimpleNamespace(role=role)
    monkeypatch.setattr(P, "current", cur)
    P.reset()
    req, conn = _req(rows)
    res = asyncio.run(P.features(req))
    return jsonx.loads(res.body)["flags"], res, conn


def test_a_switch_that_is_on_shows_its_part_to_everyone_and_off_to_no_visitor(monkeypatch):
    flags, res, _ = _answer(monkeypatch, {"p1_hide": True, "p1_gloss": False}, "investor")
    assert flags["p1_hide"] is True and flags["p1_gloss"] is False
    assert set(flags) == set(P.P1_FLAGS) and not any(flags[n] for n in P.P1_FLAGS if n != "p1_hide")   # a row that is missing reads as off
    assert res.headers["cache-control"] == "private, max-age=60"


def test_an_administrator_sees_every_part_while_its_switch_is_off(monkeypatch):
    flags, _, _ = _answer(monkeypatch, {"p1_hide": True}, "admin")
    assert all(flags.values())


def test_the_table_is_read_at_most_every_20_seconds_and_the_switch_clears_that(monkeypatch):
    async def cur(_r): return SimpleNamespace(role="investor")
    monkeypatch.setattr(P, "current", cur)
    P.reset()
    req, conn = _req({"p1_hide": True})
    asyncio.run(P.features(req)); asyncio.run(P.features(req))
    assert conn.calls == 1
    P.reset(); asyncio.run(P.features(req))
    assert conn.calls == 2


def test_made_up_switches_are_remembered_only_inside_their_own_test(monkeypatch):
    """The next test reads its own database's switches (conftest _fresh_p1_switches): this one leaves only p1_hide on in the 20-second memory ..."""
    _answer(monkeypatch, {"p1_hide": True}, "investor")
    assert P._cache["at"] > 0 and P._cache["on"] == {"p1_hide": True}


def test_and_the_test_after_it_starts_without_that_memory():
    assert P._cache["at"] == 0.0


def test_the_migration_adds_all_eight_switches_and_only_hide_amounts_on():
    sql = (Path(__file__).parents[1] / "finlit/migrations/198_p1_flags.sql").read_text()
    for n in P.P1_FLAGS:
        assert f"('{n}', {'true' if n == 'p1_hide' else 'false'})" in sql
    assert "ON CONFLICT (name) DO NOTHING" in sql


def test_the_administrators_switch_accepts_the_phase_1_names():
    src = (Path(__file__).parents[1] / "finlit/leadership_api.py").read_text()
    assert '+ P1_FLAGS' in src and "p1_reset()" in src
