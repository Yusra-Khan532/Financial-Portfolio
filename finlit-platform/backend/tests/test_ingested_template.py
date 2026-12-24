"""The ingested template (tests/test_integration.py, CI speed 23 Dec 2026) gives a test exactly what a fresh `ingested` gave it.

A test that asks for `ingested` gets a copy of a template database made by the very steps `store` and `ingested` take, and Redis holding every key
that ingest left. These tests prove the copy equals a fresh ingest: the same RELIANCE report and scores (every section, row for row; only the
times the ingest itself writes may differ, by the template's age), the same universe, and the same Redis keys of the same types. They also pin
the switches (TEST_INGEST_TEMPLATE=0, verify mode on CI's shard 0, @pytest.mark.fresh_ingest) and the five-minute age limit."""
import json
import re
from datetime import datetime, timedelta, timezone

import asyncpg
import pytest

import test_integration as ti
from finlit.store import Store
from test_integration import ingested, make_settings, store  # noqa: F401

pg = pytest.mark.integration
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?([+-]\d{2}:?\d{2}|Z)?$")


def _recent(v) -> bool:
    try:
        t = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return False
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return abs(datetime.now(timezone.utc) - t) < timedelta(days=1)


def _mask(o):
    """Only the times the ingest writes at its own moment (within the last day) are set aside; every other value is compared as it is."""
    if isinstance(o, dict):
        return {k: _mask(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_mask(v) for v in o]
    if isinstance(o, str) and _ISO.match(o) and _recent(o):
        return "<ingest time>"
    return o


async def _state(pool):
    async with pool.acquire() as conn:
        snaps = await conn.fetch("SELECT statement, section, body FROM snapshots WHERE symbol = 'RELIANCE' ORDER BY statement, section")
        scores = await conn.fetch("SELECT statement, model, metrics FROM scores WHERE symbol = 'RELIANCE' ORDER BY statement, model")
        cov = await conn.fetch("SELECT statement, state, mismatches FROM data_coverage WHERE symbol = 'RELIANCE' ORDER BY statement")
        companies = await conn.fetchval("SELECT count(*) FROM companies")
        runs = await conn.fetch("SELECT symbol, statement, status, calls, errors FROM ingest_runs ORDER BY symbol, statement")
    load = lambda v: json.loads(v) if isinstance(v, str) else v   # noqa: E731
    return {"snapshots": [(r["statement"], r["section"], _mask(load(r["body"]))) for r in snaps],
            "scores": [(r["statement"], r["model"], _mask(load(r["metrics"]))) for r in scores],
            "coverage": [(r["statement"], r["state"], load(r["mismatches"])) for r in cov],
            "companies": companies, "runs": [(r["symbol"], r["statement"], r["status"], r["calls"], _mask(load(r["errors"]))) for r in runs]}


async def _redis_kinds():
    r = ti._raw_redis()
    try:
        return sorted([(k, await r.type(k)) async for k in r.scan_iter(count=1000)])
    finally:
        await r.aclose()


@pg
@pytest.mark.fresh_ingest
async def test_the_template_equals_a_fresh_ingest_report_scores_universe_and_redis_keys(ingested):  # noqa: F811
    assert not getattr(ingested, "from_ingested_template", False)          # this test's own ingest, made at its start
    fresh, fresh_keys = await _state(ingested.pool), await _redis_kinds()
    assert fresh["snapshots"] and fresh["companies"] > 5000
    await ti._build_ingested_template()                                      # the template, made now by the same steps
    db, _, ing, _ = ti._db_names()
    check = f"{db}_ingcheck"
    admin = await asyncpg.connect(ti._db_url("postgres"))
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{check}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{check}" TEMPLATE "{ing}"')
    finally:
        await admin.close()
    s = await Store.connect(make_settings(database_url=ti._db_url(check)))
    try:
        copied = await _state(s.pool)
    finally:
        await s.close()
        admin = await asyncpg.connect(ti._db_url("postgres"))
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{check}" WITH (FORCE)')
        finally:
            await admin.close()
    for part in fresh:
        assert copied[part] == fresh[part], part
    kept = sorted((k, kind) for k, _ttl, _data, kind in ti._INGEST_TEMPLATE["redis"])
    assert kept == fresh_keys                                                # the same Redis keys, of the same types


@pg
async def test_a_test_that_asks_for_ingested_gets_the_copy_with_its_redis_keys_or_in_the_old_way_its_own_ingest(ingested):  # noqa: F811
    if ti._ingest_template_mode():
        assert ingested.from_ingested_template is True
        assert await _redis_kinds() == sorted((k, kind) for k, _ttl, _data, kind in ti._INGEST_TEMPLATE["redis"])
    else:                                                                    # TEST_INGEST_TEMPLATE=0 or verify mode: its own ingest
        assert not getattr(ingested, "from_ingested_template", False)
    async with ingested.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM companies") > 5000
        assert await conn.fetchval("SELECT count(*) FROM snapshots WHERE symbol = 'RELIANCE'") > 0


@pg
async def test_a_template_older_than_five_minutes_is_made_again(ingested, monkeypatch):  # noqa: F811
    assert ti.INGEST_TEMPLATE_MAX_AGE_S == 300
    made = []
    real = ti._build_ingested_template

    async def counting():
        made.append(1)
        await real()
    monkeypatch.setattr(ti, "_build_ingested_template", counting)
    await ti._clone_ingested_template()                                      # in the old way the first call makes it (no template yet)
    made.clear()
    await ti._clone_ingested_template()
    assert made == []                                                        # a fresh template is copied as it is
    ti._INGEST_TEMPLATE["built"] -= ti.INGEST_TEMPLATE_MAX_AGE_S + 1
    await ti._clone_ingested_template()
    assert made == [1]                                                       # an old one is made again first


def test_the_switches(monkeypatch):
    monkeypatch.delenv("TEST_INGEST_TEMPLATE", raising=False)
    monkeypatch.delenv("LEARN_MEMO_VERIFY", raising=False)
    monkeypatch.delenv("TEST_DB_TEMPLATE", raising=False)
    assert ti._ingest_template_mode() is True
    monkeypatch.setenv("TEST_INGEST_TEMPLATE", "0")
    assert ti._ingest_template_mode() is False                              # the old way, one variable away
    monkeypatch.delenv("TEST_INGEST_TEMPLATE")
    monkeypatch.setenv("LEARN_MEMO_VERIFY", "all")
    assert ti._ingest_template_mode() is False                              # verify mode (CI's shard 0) proves the old way on every run
    monkeypatch.delenv("LEARN_MEMO_VERIFY")
    monkeypatch.setenv("TEST_DB_TEMPLATE", "0")
    assert ti._ingest_template_mode() is False                              # no database templates at all: nothing to copy


def test_the_fresh_ingest_marker_is_registered():
    from pathlib import Path
    assert "fresh_ingest:" in (Path(__file__).resolve().parents[1] / "pytest.ini").read_text()
