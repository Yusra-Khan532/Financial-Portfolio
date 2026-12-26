"""The explained answer shape's one release switch (ask/explainswitch.py): a feature_flags row turned on in the Console, never a secrets file;
off as it ships; read once per question; ASK_EXPLAIN=on stays the override for tests and bank runs."""
import pytest

from finlit.ask import explain, explainswitch
from test_auth import app  # noqa: F401
from test_crawlers_678 import admin_with_mfa
from test_integration import ingested, make_settings, store  # noqa: F401


class Pool:
    def __init__(self, value=None, fail=False):
        self.value, self.fail, self.reads = value, fail, 0

    def acquire(self):
        pool = self

        class C:
            async def __aenter__(self):
                if pool.fail:
                    raise OSError("db down")
                return self

            async def __aexit__(self, *a):
                return False

            async def fetchval(self, sql, name):
                pool.reads += 1
                assert name == "ask_explain"
                return pool.value
        return C()


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    explainswitch.reset()
    explainswitch._request.set(None)
    yield
    explainswitch.reset()


def test_off_outside_a_request_and_without_the_override():
    assert explainswitch.on() is False and explain.on() is False


def test_the_environment_override_still_turns_it_on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert explainswitch.on() is True and explain.on() is True


async def test_the_flag_is_read_for_the_request_and_kept_for_it():
    p = Pool(True)
    assert await explainswitch.enter(p) is True and explain.on() is True
    p.value = False                                     # moved while the answer is written: this answer keeps what it read
    assert explain.on() is True
    assert await explainswitch.enter(p) is True and p.reads == 1          # read at most every 20 seconds
    explainswitch.reset()
    assert await explainswitch.enter(p) is False and explain.on() is False and p.reads == 2


@pytest.mark.parametrize("pool", [Pool(None), Pool(False), Pool(fail=True)])
async def test_no_row_off_or_a_database_error_reads_as_off(pool):
    assert await explainswitch.enter(pool) is False and explain.on() is False


@pytest.mark.integration
async def test_the_console_switch_ships_off_and_moves_at_once(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'ask_explain'") is False      # migration 344, off
    admin = await admin_with_mfa(app, "switch@example.com")
    try:
        assert await explainswitch.enter(app.state.store.pool) is False
        assert (await admin.put("/api/admin/features/ask_explain", json={"enabled": True})).status_code == 200
        assert await explainswitch.enter(app.state.store.pool) is True and explain.on() is True    # no 20-second wait: the switch reset it
    finally:
        assert (await admin.put("/api/admin/features/ask_explain", json={"enabled": False})).status_code == 200
    assert await explainswitch.enter(app.state.store.pool) is False
    await admin.aclose()


# B3's two points (24 Dec 2026): one switch for the cards and the composer
def test_the_kept_card_version_follows_the_questions_switch():
    from finlit.ask import answershape, cards
    explainswitch._request.set(True)
    assert answershape.enabled() is True and cards.version() == cards.VERSION + "s"       # this question's shaped cards keep their own key
    explainswitch._request.set(False)
    assert answershape.enabled() is False and cards.version() == cards.VERSION            # a question with the switch off: today's key, never mixed


def test_outside_a_question_the_nightly_precompute_keeps_todays_cards(monkeypatch):
    from finlit.ask import answershape, cards
    explainswitch._request.set(None)                            # no question: the night's run
    assert answershape.enabled() is False and cards.version() == cards.VERSION
    monkeypatch.setenv("ASK_EXPLAIN", "on")                      # only the test and bank override turns it on there
    assert answershape.enabled() is True and cards.version() == cards.VERSION + "s"
