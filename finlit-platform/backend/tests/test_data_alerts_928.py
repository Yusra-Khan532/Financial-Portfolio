"""Task #928 (the owner, 24 Dec 2026: "We have to also make it alert on admin and everywhere because data is not updated ... It should not happen
again"): a stale dataset alerts at once, a job waiting more than a day for its turn alerts (also one with no time promise), and one digest mail a
day goes to each admin while anything is open."""
from datetime import datetime, timedelta, timezone

from finlit.jobs.alerts import DIGEST_FROM_IST_HOUR, IST, Notifier, digest_text
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from finlit.jobs.supervisor import STARVED_ALERT_H
from jobs_fakes import FakeNotifier
from test_jobs_supervisor import NOON, bulk, make


async def test_a_job_waiting_more_than_a_day_for_its_turn_alerts():
    notifier = FakeNotifier()
    j = bulk("mf-swot", 10, sla=Sla("hours", 100000), catchup=False)
    sup, clock = make([j], notifier=notifier)
    last = NOON - timedelta(hours=STARVED_ALERT_H + 6)
    await sup.state.save(JobState(job="mf-swot", first_seen_at=NOON - timedelta(days=30), last_success_at=last, last_attempt_at=last))
    plan = await sup.plan()
    plan.starved = ["mf-swot"]                                       # due and waiting (memory, the lane): the plan's fair-turn list
    sent = await sup.check_alerts(plan, clock.now())
    assert "starved:mf-swot" in sent
    key, subject, body = [x for x in notifier.sent if x[0] == "starved:mf-swot"][0]
    assert subject == "FinLit job has not run for a day: mf-swot" and "30.0 hours" in body


async def test_a_job_waiting_less_than_a_day_does_not_alert():
    notifier = FakeNotifier()
    j = bulk("mf-swot", 10, sla=Sla("hours", 100000), catchup=False)
    sup, clock = make([j], notifier=notifier)
    last = NOON - timedelta(hours=10)
    await sup.state.save(JobState(job="mf-swot", first_seen_at=NOON - timedelta(days=30), last_success_at=last, last_attempt_at=last))
    plan = await sup.plan()
    plan.starved = ["mf-swot"]
    assert "starved:mf-swot" not in await sup.check_alerts(plan, clock.now())


async def test_a_stale_dataset_with_no_job_says_so():
    notifier = FakeNotifier()

    async def fresh(now):
        return {"datasets": [{"key": "fund_portfolios", "label": "Fund portfolios", "status": "stale", "jobs": [], "expected": "Nov 2026", "actual": "35 of 44", "detail": ""}]}
    sup, clock = make([bulk("x", 10)], notifier=notifier, freshness=fresh)
    await sup.check_freshness(clock.now())
    await sup.check_alerts(await sup.plan(), clock.now())
    body = [b for k, _, b in notifier.sent if k == "stale:fund_portfolios"][0]
    assert "no job is set to refresh it automatically" in body


class _Conn:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, sql, *a):
        return self.rows if "admin_alerts" in sql else [{"id": 1, "email": "owner@example.test"}, {"id": 2, "email": "team@example.test"}]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, rows):
        self.rows = rows

    def acquire(self):
        return _Conn(self.rows)


class _Redis:
    def __init__(self):
        self.keys = set()

    async def set(self, key, value, nx=False, ex=None):
        if nx and key in self.keys:
            return None
        self.keys.add(key)
        return True


class _Mailer:
    def __init__(self):
        self.sent = []

    async def send(self, to, subject, body, headers=None):
        self.sent.append((to, subject, body))


OPEN = [{"subject": "FinLit job has not run for a day: mf-swot", "body": "mf-swot has waited 30.0 hours", "opened_at": datetime(2026, 12, 24, 2, 0, tzinfo=timezone.utc)},
        {"subject": "FinLit data is stale: Fund portfolios", "body": "Fund portfolios is stale", "opened_at": datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)}]


async def test_one_digest_a_day_to_each_admin_while_a_problem_is_open():
    mailer, redis = _Mailer(), _Redis()
    n = Notifier(_Pool(OPEN), mailer, redis)
    morning = datetime(2026, 12, 24, DIGEST_FROM_IST_HOUR, 5, tzinfo=IST)
    assert not await n.daily_digest(morning - timedelta(hours=1))          # before 08:00 IST: nothing
    assert await n.daily_digest(morning)
    assert [t for t, _, _ in mailer.sent] == ["owner@example.test", "team@example.test"]
    assert mailer.sent[0][1] == "FinLit data health, 24 Dec 2026: 2 open problems"
    assert not await n.daily_digest(morning + timedelta(hours=5))          # the same day: not again
    assert await n.daily_digest(morning + timedelta(days=1))               # the next day, still open: again
    assert len(mailer.sent) == 4


async def test_no_digest_when_nothing_is_open_or_there_is_no_mailer():
    morning = datetime(2026, 12, 24, 9, 0, tzinfo=IST)
    mailer = _Mailer()
    assert not await Notifier(_Pool([]), mailer, _Redis()).daily_digest(morning)
    assert not await Notifier(_Pool(OPEN), None, _Redis()).daily_digest(morning)
    assert mailer.sent == []


def test_the_digest_lists_every_open_problem_with_when_it_started():
    subject, body = digest_text(OPEN, datetime(2026, 12, 24, 9, 0, tzinfo=IST))
    assert subject == "FinLit data health, 24 Dec 2026: 2 open problems"
    assert "1. FinLit job has not run for a day: mf-swot (open since 24 Dec 07:30 IST)" in body
    assert "2. FinLit data is stale: Fund portfolios (open since 24 Dec 08:30 IST)" in body
    assert "console?tab=data" in body
    for word in ("buy", "sell", "hold"):
        assert f" {word} " not in body.lower()
