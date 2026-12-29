"""Task #674: one mail to the team when the server is short of memory or disk, one when it is over (finlit/hostalerts.py)."""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from finlit import hostalerts as A
from finlit import hostwatch

T0 = datetime(2026, 12, 22, 8, 0, tzinfo=timezone.utc)      # 13:30 IST
GB = 10 ** 9
OK_DISK = {"total": 100 * GB, "used": 69 * GB, "free": 31 * GB}
FULL_DISK = {"total": 100 * GB, "used": 83 * GB, "free": 17 * GB}


class Redis:
    def __init__(self):
        self.kv, self.samples = {}, []

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, nx=False, ex=None):
        if nx and k in self.kv:
            return None
        self.kv[k] = v
        return True

    async def lrange(self, k, a, b):
        assert k == hostwatch.REDIS_KEY
        return self.samples[a:b + 1]


class Mailer:
    def __init__(self, fail=0):
        self.sent, self.fail = [], fail

    async def send(self, to, subject, body, headers=None):
        if self.fail:
            self.fail -= 1
            raise RuntimeError("refused")
        self.sent.append((to, subject, body))


def settings(to="a@example.test", team="team@example.test"):
    return SimpleNamespace(host_alert_email=to, feedback_notify_email=team, public_site_url="https://example.test")


def minutes(now, n, avail=300, full=1.0, skip=0):
    """n one-minute samples, newest first, ending `skip` minutes before now."""
    return [{"t": (now - timedelta(minutes=i + skip)).isoformat(), "memAvailMb": avail, "memFull": full, "swapUsedMb": 1400} for i in range(n)]


def look(r, m, now, samples=None, disk=OK_DISK, cfg=None):
    if samples is not None:
        r.samples = [json.dumps(s) for s in samples]
    r.kv.pop(A.LOCK_KEY, None)          # the lock's four minutes are over
    return asyncio.run(A.check(r, m, cfg or settings(), now=now, disk_now=lambda: disk))


def test_the_load_measured_on_22_dec_sends_nothing():
    """Swapping at 520 pages a second with 268 MB free is this server's normal day: over hostwatch.LIMITS, and no mail."""
    s = [{**x, "swapInPerS": 520.0, "ioFull": 32.0} for x in minutes(T0, 40, avail=268, full=6.5)]
    assert all(hostwatch.under_pressure(x) for x in s)
    m = Mailer()
    assert look(Redis(), m, T0, s) == {"memory": None, "disk": None} and m.sent == []


@pytest.mark.parametrize("avail,full,over", [(99, 0.0, True), (100, 19.9, False), (300, 20.0, True)])
def test_a_minute_is_short_by_free_memory_or_by_waiting(avail, full, over):
    assert (A.memory(minutes(T0, 15, avail, full), T0)[0] == "over") is over


def test_ten_of_fifteen_minutes_are_needed():
    good, bad = minutes(T0, 15), minutes(T0, 15, avail=60)
    assert A.memory(bad[:10] + good[10:], T0)[0] == "over"
    assert A.memory(bad[:9] + good[9:], T0)[0] is None


def test_old_or_missing_samples_say_nothing():
    assert A.memory([], T0) == (None, "")
    assert A.memory(minutes(T0, 15, avail=60, skip=60), T0)[0] is None
    assert A.memory(minutes(T0, 29), T0)[0] is None                       # not enough to call it over
    assert A.memory([{"t": "x", "memAvailMb": 5}, {"memAvailMb": 5}, {"t": T0.isoformat()}] * 15, T0)[0] is None


def test_between_the_two_lines_the_problem_stays_open():
    assert A.memory(minutes(T0, 30, avail=115), T0)[0] is None
    assert A.memory(minutes(T0, 30, avail=130), T0)[0] == "clear"


def test_one_mail_when_it_starts_one_when_it_is_over():
    r, m = Redis(), Mailer()
    assert look(r, m, T0, minutes(T0, 40, avail=60, full=35.0))["memory"] == "alert"
    for i in range(1, 7):
        t = T0 + timedelta(minutes=5 * i)
        assert look(r, m, t, minutes(t, 40, avail=60))["memory"] is None
    t = T0 + timedelta(hours=2)
    assert look(r, m, t, minutes(t, 40))["memory"] == "ok"
    assert look(r, m, t + timedelta(minutes=5), minutes(t + timedelta(minutes=5), 40))["memory"] is None
    assert [s for _, s, _ in m.sent] == ["FinLit server is short of memory", "FinLit server: memory is all right again"]
    alert, over = m.sent[0][2], m.sent[1][2]
    assert "Lowest free memory: 60 MB" in alert and "35% of the time" in alert and "22 Dec 2026, 13:30 IST" in alert
    assert "The problem noted at 22 Dec 2026, 13:30 IST is over" in over and "300 MB" in over


def test_a_problem_that_comes_and_goes_is_mailed_once_that_day_and_again_the_next():
    r, m = Redis(), Mailer()
    kinds = []
    for h in range(0, 9):                 # short and fine by turns, 13:30 to 21:30 IST
        t = T0 + timedelta(hours=h)
        kinds.append(look(r, m, t, minutes(t, 40, avail=60 if h % 2 == 0 else 300))["memory"])
    assert kinds == ["alert", "ok"] + [None] * 7       # a problem nobody was mailed about ends without a mail too
    t = datetime(2026, 12, 22, 18, 25, tzinfo=timezone.utc)          # 23:55 IST, still open and not mailed
    assert look(r, m, t, minutes(t, 40, avail=60))["memory"] is None
    t = datetime(2026, 12, 22, 18, 35, tzinfo=timezone.utc)          # 00:05 IST: a new day
    assert look(r, m, t, minutes(t, 40, avail=60))["memory"] == "alert"


def test_a_problem_that_stays_open_is_repeated_after_a_day_not_at_midnight():
    r, m = Redis(), Mailer()
    t = datetime(2026, 12, 22, 18, 0, tzinfo=timezone.utc)           # 23:30 IST
    assert look(r, m, t, minutes(t, 40, avail=60))["memory"] == "alert"
    for h, want in ((1, None), (23, None), (24.1, "alert"), (30, None)):
        u = t + timedelta(hours=h)
        assert look(r, m, u, minutes(u, 40, avail=60))["memory"] == want


def test_disk_needs_three_checks_and_clears_below_80():
    r, m = Redis(), Mailer()
    got = []
    disks = [FULL_DISK, FULL_DISK, OK_DISK, FULL_DISK, FULL_DISK, FULL_DISK, FULL_DISK,
             {"total": 100 * GB, "used": 81 * GB, "free": 19 * GB}, None, OK_DISK]
    for i, d in enumerate(disks):
        t = T0 + timedelta(minutes=5 * i)
        got.append(look(r, m, t, minutes(t, 40), disk=d)["disk"])
    assert got == [None] * 5 + ["alert", None, None, None, "ok"]
    assert "83.0% full, with 17.0 GB free (the line is 82%)" in m.sent[0][2] and "at 85%" in m.sent[0][2]
    assert m.sent[1][1] == "FinLit server: disk space is all right again"


def test_each_cause_has_its_own_mail():
    r, m = Redis(), Mailer()
    for i in range(3):
        t = T0 + timedelta(minutes=5 * i)
        look(r, m, t, minutes(t, 40, avail=60), disk=FULL_DISK)
    assert [s for _, s, _ in m.sent] == ["FinLit server is short of memory", "FinLit server disk is almost full"]


def test_two_website_processes_send_one_mail():
    r, m = Redis(), Mailer()
    r.samples = [json.dumps(s) for s in minutes(T0, 40, avail=60)]

    async def both():
        return await asyncio.gather(*[A.check(r, m, settings(), now=T0, disk_now=lambda: OK_DISK) for _ in range(2)])
    assert sorted(map(len, asyncio.run(both()))) == [0, 2] and len(m.sent) == 1
    assert A.LOCK_S < A.CHECK_S


def test_a_refused_mail_is_tried_again_three_times_a_day():
    r, m = Redis(), Mailer(fail=1)
    assert look(r, m, T0, minutes(T0, 40, avail=60))["memory"] is None
    t = T0 + timedelta(minutes=5)
    assert look(r, m, t, minutes(t, 40, avail=60))["memory"] == "alert"
    m.fail = 1                                                        # the all-right mail is not lost either
    for i, want in ((60, None), (65, "ok"), (70, None)):
        t = T0 + timedelta(minutes=i)
        assert look(r, m, t, minutes(t, 40))["memory"] == want
    r, m = Redis(), Mailer(fail=99)
    for i in range(8):
        t = T0 + timedelta(minutes=5 * i)
        look(r, m, t, minutes(t, 40, avail=60))
    assert 99 - m.fail == A.TRIES


def test_a_dash_switches_it_off_and_several_addresses_each_get_their_own():
    r, m = Redis(), Mailer()
    bad = minutes(T0, 40, avail=60)
    assert look(r, m, T0, bad, cfg=settings("-")) == {} and m.sent == [] and r.kv == {}
    look(r, m, T0, bad, cfg=settings("a@example.test, b@example.test"))
    assert [to for to, _, _ in m.sent] == ["a@example.test", "b@example.test"]
    assert all("@" not in s + b for _, s, b in m.sent)


def test_an_empty_setting_is_one_mail_to_the_team_mailbox():
    m = Mailer()
    look(Redis(), m, T0, minutes(T0, 40, avail=60), cfg=settings(""))
    assert [to for to, _, _ in m.sent] == ["team@example.test"]
    assert A.recipients(settings("", team="")) == []          # FEEDBACK_NOTIFY_EMAIL="-" is read as empty: nobody to mail


def test_no_address_is_written_in_the_module():
    assert "@" not in open(A.__file__, encoding="utf-8").read()


def test_an_error_never_ends_the_watch(monkeypatch):
    calls = []

    async def boom(*a, **k):
        calls.append(1)
        raise RuntimeError("redis is away")
    monkeypatch.setattr(A, "check", boom)
    app = SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(redis=None), mailer=None, settings=None))

    async def go():
        t = asyncio.create_task(A.run(app, interval=0.001))
        await asyncio.sleep(0.05)
        assert not t.done()
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t
    asyncio.run(go())
    assert len(calls) > 1


def test_the_console_data_names_what_is_open_without_addresses():
    r, m = Redis(), Mailer()
    look(r, m, T0, minutes(T0, 40, avail=60))
    st = asyncio.run(A.public_state(r))
    assert st["memory"]["open"] and st["memory"]["lastMail"].startswith("2026-12-22T08:00") and not st["disk"]["open"]
    assert "@" not in json.dumps(st)


def test_the_setting_is_read_and_the_website_starts_the_check(monkeypatch):
    from finlit.config import Settings
    monkeypatch.setenv("HOST_ALERT_EMAIL", " - ")
    assert Settings().host_alert_email == "-"
    import finlit.api as api
    assert "hostalerts.run(app)" in open(api.__file__, encoding="utf-8").read()
