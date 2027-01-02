"""Console > Storage (finlit/storage.py): the disk, the database by table, the backups, the daily readings and the growth worked out from them."""
import base64
import hashlib
import importlib.util
import io
import json
import os
import threading
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from finlit import storage as st
from finlit.auth import crypto
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

GB = 1024 ** 3


def test_tables_go_into_plain_word_groups():
    assert st.group_of("price_daily") == "Prices and charts" and st.group_of("daily_candles") == "Prices and charts"
    assert st.group_of("mf_history") == "Mutual funds and ETFs" and st.group_of("disclosure_portfolios") == "Mutual funds and ETFs"
    assert st.group_of("disclosure_runs") == "Background job logs" and st.group_of("macro_run_log") == "Background job logs" and st.group_of("job_runs") == "Background job logs"
    assert st.group_of("snapshots") == "Company reports and scores" and st.group_of("prism_reports") == "Company reports and scores"
    assert st.group_of("document_pages") == "News, filings and documents" and st.group_of("feed_items") == "News, filings and documents"
    assert st.group_of("users") == "Members and the site" and st.group_of("something_new") == "Other"


def test_growth_needs_two_days_then_gives_days_to_the_alert_and_to_full():
    assert st.growth([], 10 * GB, 40 * GB)["known"] is False
    one = [{"day": date(2026, 11, 20), "disk_used": 20 * GB, "db_bytes": 2 * GB}]
    assert "two different days" in st.growth(one, 20 * GB, 40 * GB)["why"]
    rows = [{"day": date(2026, 11, 20), "disk_used": 20 * GB, "db_bytes": 2 * GB}, {"day": date(2026, 11, 30), "disk_used": 21 * GB, "db_bytes": 2.5 * GB}]
    g = st.growth(rows, 21 * GB, 40 * GB, alert_pct=85)
    assert g["known"] and g["days"] == 10 and g["diskPerDay"] == round(GB / 10) and g["dbPerDay"] == round(0.05 * GB)
    assert g["daysToAlert"] == int((34 * GB - 21 * GB) / (GB / 10)) == 130 and g["daysToFull"] == 190
    flat = st.growth([{"day": date(2026, 11, 20), "disk_used": 21 * GB}, {"day": date(2026, 11, 25), "disk_used": 20 * GB}], 20 * GB, 40 * GB)
    assert flat["daysToAlert"] is None and flat["steady"] is True


def test_backups_are_listed_newest_first_and_a_missing_folder_says_why(tmp_path):
    assert st.backups(str(tmp_path / "nope"))["available"] is False and "read-only" in st.backups(str(tmp_path / "nope"))["why"]
    for name, size in (("finlit-2026-11-24_203000.dump", 300), ("finlit-2026-11-25_203000.dump", 500), ("other.txt", 999)):
        (tmp_path / name).write_bytes(b"x" * size)
    b = st.backups(str(tmp_path))
    assert b["available"] and b["count"] == 2 and b["bytes"] == 800 and [f["name"] for f in b["files"]] == ["finlit-2026-11-25_203000.dump", "finlit-2026-11-24_203000.dump"]


def test_backup_safety_reads_the_restore_tests_newest_first_and_the_last_upload(tmp_path):
    """Task #667: the two result files the server's scripts keep beside the dumps; none yet, or a damaged line, never breaks the page."""
    assert st.safety(str(tmp_path)) == {"tests": [], "region": None}
    tests = [{"at": f"2026-{m:02d}-22T16:20:00Z", "ok": m != 3, "why": "x"} for m in range(1, 13)] + [{"at": "2027-01-22T16:25:00Z", "ok": None, "why": "not run"}]
    (tmp_path / "restore-tests.jsonl").write_text("\n".join(json.dumps(t) for t in tests) + '\n{"at": "cut o')
    (tmp_path / "region-copy.json").write_text(json.dumps({"ok": True, "at": "2026-12-22T21:10:00Z", "dump": "finlit-2026-12-22_203002.dump", "bytes": 5, "region": "ap-south-1", "sent": 1}))
    s = st.safety(str(tmp_path))
    assert len(s["tests"]) == 12 and s["tests"][0]["ok"] is None and s["tests"][1]["at"].startswith("2026-12") and s["region"]["region"] == "ap-south-1"
    assert [f["name"] for f in st.backups(str(tmp_path))["files"]] == []      # the result files are not listed as backups


def _s3_put():
    p = Path(__file__).resolve().parents[2] / "deploy/aws/s3_put.py"
    if not p.exists():
        pytest.skip("deploy/ is not beside the backend here")
    spec = importlib.util.spec_from_file_location("s3_put", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_upload_signs_as_aws_does():
    """The PUT example AWS publishes for Signature Version 4 on S3, with AWS's own example key (not a real one)."""
    m = _s3_put()
    got = m.sign("PUT", "examplebucket.s3.amazonaws.com", "/test%24file.text", "us-east-1",
                 {"date": "Fri, 24 May 2013 00:00:00 GMT", "x-amz-date": "20130524T000000Z", "x-amz-storage-class": "REDUCED_REDUNDANCY",
                  "x-amz-content-sha256": hashlib.sha256(b"Welcome to Amazon S3.").hexdigest()},
                 hashlib.sha256(b"Welcome to Amazon S3.").hexdigest(), "AKIA" + "IOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG" + "/bPxRfiCYEXAMPLEKEY", datetime(2013, 5, 24))
    assert got.endswith("Signature=98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd")


@pytest.mark.parametrize("status,echo,rc,says", [(200, True, 0, "SHA-256 confirmed"), (200, False, 1, "did not confirm"), (412, False, 3, "already"), (403, False, 1, "403 AccessDenied")])
def test_the_upload_counts_only_with_s3s_own_checksum_and_says_why_it_was_refused(status, echo, rc, says):
    m, data = _s3_put(), os.urandom(3_000_000)
    seen = {}

    class S3(BaseHTTPRequestHandler):
        def do_PUT(self):
            seen.update({k.lower(): v for k, v in self.headers.items()})
            body = b"<Error><Code>AccessDenied</Code></Error>" if status == 403 else b""
            if status == 200:
                want = base64.b64encode(hashlib.sha256(self.rfile.read(int(self.headers["Content-Length"]))).digest()).decode()
            else:
                self.rfile.read(int(self.headers["Content-Length"]))
            self.send_response(status)
            if echo:
                self.send_header("x-amz-checksum-sha256", want)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), S3)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        got = m.put(io.BytesIO(data), "example-bucket", "ap-south-1", "db/x.dump", len(data), hashlib.sha256(data).hexdigest(), "k", "topsecret", mbps=900, endpoint=f"http://127.0.0.1:{srv.server_port}", compat=False)
    finally:
        srv.shutdown()
        srv.server_close()
    assert got[0] == rc and says in got[1] and "topsecret" not in got[1]
    assert seen["if-none-match"] == "*" and seen["x-amz-storage-class"] == "STANDARD_IA" and "topsecret" not in str(seen)


def test_another_provider_gets_only_the_headers_such_services_share(monkeypatch):
    """Task #667: BACKUP_S3_ENDPOINT. AWS's newer headers are refused or not documented elsewhere; "only if it is not there" goes to R2, which documents it."""
    m, sent = _s3_put(), {}

    class Conn:
        def __init__(self, host, timeout):
            sent["host"] = host

        def request(self, method, path, body, headers):
            sent.update({"path": path, "body": b"".join(body), "h": {k.lower() for k in headers}})

        def getresponse(self):
            return type("R", (), {"status": sent["status"], "read": lambda s, n: sent["answer"], "getheader": lambda s, n: sent["etag"] if n == "ETag" else None})()

        def close(self):
            pass

    monkeypatch.setattr(m.http.client, "HTTPSConnection", Conn)
    data, sent["status"], sent["answer"] = b"a dump", 200, b""
    md5, sent["etag"] = hashlib.md5(data).hexdigest(), f'"{hashlib.md5(data).hexdigest()}"'

    def go(host, **k):
        return m.put(io.BytesIO(data), "b", "auto", "db/x.dump", len(data), hashlib.sha256(data).hexdigest(), "k", "s", storage="", mbps=900, endpoint=f"https://{host}", **k)
    common = {"authorization", "content-length", "content-md5", "x-amz-content-sha256", "x-amz-date"}
    assert go("s3.example.com", md5_hex=md5)[0] == 0 and sent["h"] == common and sent["path"] == "/b/db/x.dump" and sent["body"] == data
    assert go("abc.r2.cloudflarestorage.com", md5_hex=md5)[0] == 0 and sent["h"] == common | {"if-none-match"}
    assert go("s3.example.com")[0] == 1                                    # never without the checksum
    sent["etag"] = "0" * 32
    assert go("s3.example.com", md5_hex=md5) == (1, "the provider's checksum differs")
    sent["etag"] = '"not-an-md5"'
    assert go("s3.example.com", md5_hex=md5)[0] == 0 and "none to compare" in go("s3.example.com", md5_hex=md5)[1]
    sent["status"], sent["answer"] = 409, b"<Error><Code>ObjectLockedByBucketPolicy</Code></Error>"
    assert go("abc.r2.cloudflarestorage.com", md5_hex=md5)[0] == 3


def test_folder_bytes_counts_files_and_a_missing_folder_is_none(tmp_path):
    (tmp_path / "a").mkdir(); (tmp_path / "a" / "f").write_bytes(b"x" * 1000); (tmp_path / "g").write_bytes(b"y" * 24)
    assert st.folder_bytes(str(tmp_path)) == 1024 and st.folder_bytes(str(tmp_path / "missing")) is None


def test_the_disk_reading_matches_df(monkeypatch):
    # One statvfs snapshot for both sides: on a shared CI runner the free space changes between two separate readings, so comparing
    # st.disk() with a second os.statvfs() call failed now and then. The arithmetic (df's "Avail" = f_bavail, used = total - avail) is
    # checked exactly against that same snapshot, taken from the real disk.
    snap = os.statvfs("/")
    monkeypatch.setattr(st.os, "statvfs", lambda path: snap)
    d = st.disk()
    assert d and d["total"] == snap.f_blocks * snap.f_frsize and d["free"] == snap.f_bavail * snap.f_frsize and d["used"] + d["free"] == d["total"]
    assert d["used"] == (snap.f_blocks - snap.f_bavail) * snap.f_frsize


@pytest.mark.integration
async def test_one_reading_a_day_at_most_hourly_and_old_ones_go(app):  # noqa: F811
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        await conn.execute("TRUNCATE storage_daily")
        await conn.execute("INSERT INTO storage_daily (day, disk_used) VALUES ($1, 1)", date(2026, 11, 25) - timedelta(days=500))
    await st.record(pool, today=date(2026, 11, 25))
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT day, disk_used, db_bytes FROM storage_daily ORDER BY day")
        assert [r["day"] for r in rows] == [date(2026, 11, 25)] and rows[0]["db_bytes"] > 0 and rows[0]["disk_used"] > 1
        await conn.execute("UPDATE storage_daily SET disk_used = 7")
    await st.record(pool, today=date(2026, 11, 25))   # within the hour: kept as it is
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT disk_used FROM storage_daily") == 7
        await conn.execute("UPDATE storage_daily SET at = now() - interval '2 hours'")
    await st.record(pool, today=date(2026, 11, 25))   # an hour later: the newer reading wins
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT disk_used FROM storage_daily") > 7


@pytest.mark.integration
async def test_the_console_report_is_for_administrators_only_and_measures_everything(app, anon):  # noqa: F811
    # starts from no readings: an earlier test leaves one dated 2026-11-25, and from 18:30 UTC "today" in IST is the next day, so the report's own
    # reading made two days and the growth became "known" (this test failed every evening from midnight IST to midnight UTC)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM storage_daily")
    assert (await anon.get("/api/admin/storage")).status_code == 401
    member = await signed_in(app, "storage-member@example.com")
    assert (await member.get("/api/admin/storage")).status_code == 403
    boss = await make_admin(app, "storage-boss@example.com")
    secret = (await boss.post("/api/me/mfa/setup")).json()["secret"]
    await boss.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})
    r = await boss.get("/api/admin/storage")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("no-store")
    b = r.json()
    assert b["disk"]["total"] > 0 and b["alertPct"] == 82.0
    db = b["database"]
    assert db["bytes"] > 0 and db["tableCount"] > 100 and db["tables"][0]["total"] >= db["tables"][-1]["total"]
    assert {"name", "group", "total", "data", "indexes", "largeValues", "live", "dead"} <= set(db["tables"][0])
    assert sum(g["tables"] for g in db["groups"]) == db["tableCount"]
    names = [p["name"] for p in b["parts"]]
    assert names[0] == "Database" and names[-1] == "System, Docker images, swap file and logs"
    assert b["backups"]["available"] is False and b["backups"]["why"]          # no /backups in the test container: said, not guessed
    assert b["history"] and b["growth"]["known"] is False                       # one reading so far


# 13 Dec 2026: on the busy server the table sizes passed the website's 10 s statement limit, the connection closed and the whole Storage tab
# showed "The storage figures could not be read". Each catalog read now has its own connection and a longer limit; a part that still fails
# is said on the page and the disk figures still show.
class _Conn:
    def __init__(self, fail_tables=False, fail_hyper=False):
        self.fail_tables, self.fail_hyper, self.timeouts = fail_tables, fail_hyper, []

    async def fetchval(self, sql, *a, timeout=None):
        self.timeouts.append(timeout)
        return 5 * GB if "database_size" in sql else 100

    async def fetch(self, sql, *a, timeout=None):
        self.timeouts.append(timeout)
        if "pg_class" in sql:
            if self.fail_tables:
                raise TimeoutError()
            return [{"name": "price_daily", "total": 10, "data": 5, "indexes": 2, "live": 1, "dead": 0},
                    {"name": "users", "total": 3 * GB, "data": GB, "indexes": GB, "live": 9, "dead": 1}]
        if "hypertable_detailed_size" in sql:
            if self.fail_hyper:
                raise TimeoutError()
            return [{"name": "price_daily", "table_bytes": GB, "index_bytes": GB, "toast_bytes": 0, "total_bytes": 2 * GB}]
        if "timescaledb_information.chunks" in sql:
            return [{"name": "price_daily", "chunks": 300, "compressed": 280}]
        return []

    async def execute(self, *a, **k):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *e):
                return False
        return _Ctx()


async def test_the_catalog_reads_get_the_longer_limit_and_hypertables_count_chunks_once():
    conn = _Conn()
    r = await st.report(_Pool(conn))
    db = r["database"]
    assert "why" not in db and db["tableCount"] == 2 and db["hypertables"] == [{"name": "price_daily", "chunks": 300, "compressed": 280}]
    assert db["tables"][0]["name"] == "users" and db["tables"][1]["total"] == 2 * GB
    assert st.CATALOG_TIMEOUT_S > 10 and all(t == st.CATALOG_TIMEOUT_S for t in conn.timeouts)


async def test_slow_table_sizes_leave_the_disk_and_say_why_instead_of_blanking_the_page():
    r = await st.report(_Pool(_Conn(fail_tables=True)))
    assert r["disk"]["total"] > 0 and r["database"]["why"] and r["database"]["tables"] == [] and r["database"]["bytes"] is None
    assert [p["name"] for p in r["parts"]][-1] != "System, Docker images, swap file and logs"   # no "rest" worked out from a missing figure


async def test_slow_hypertable_sizes_keep_the_table_list():
    r = await st.report(_Pool(_Conn(fail_hyper=True)))
    assert "why" not in r["database"] and r["database"]["tableCount"] == 2 and r["database"]["hypertables"] == []


async def test_an_unexpected_failure_returns_a_reason_not_a_bare_500(monkeypatch):
    async def boom(pool):
        raise RuntimeError("x")
    monkeypatch.setattr(st, "report", boom)

    class _Req:
        class app:
            class state:
                class store:
                    pool = None
    res = await st.storage(_Req(), ctx=None)
    assert res.status_code == 503 and b"could not be read just now" in res.body
