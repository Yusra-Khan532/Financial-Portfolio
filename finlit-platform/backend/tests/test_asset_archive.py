"""Task #682: old build files stay reachable for a while after a deploy (finlit/asset_archive.py, finlit/web.py).

Search Console (the founder's prompt P1, 13 Dec 2026) showed old chunks such as /assets/Funds-wnyM98NB.js answering 404 to Googlebot after deploys."""
import os
from collections import namedtuple

import httpx
from fastapi import FastAPI

from finlit import asset_archive as aa
from finlit.web import mount_frontend

DAY = 86400
Usage = namedtuple("Usage", "total used free")
PLENTY = lambda _p: Usage(100 << 30, 0, 50 << 30)   # noqa: E731


def build(root, names, text="x"):
    """A website build folder with these /assets files."""
    (root / "assets").mkdir(parents=True, exist_ok=True)
    for old in (root / "assets").iterdir():
        old.unlink()
    for n in names:
        (root / "assets" / n).write_text(f"{text}:{n}")
    (root / "index.html").write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    return root


def client(dist, archive):
    app = FastAPI()
    assert mount_frontend(app, dist, archive)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_a_file_of_the_build_before_a_deploy_still_answers_after_it(tmp_path):
    archive = tmp_path / "archive"
    first = build(tmp_path / "v1", ["index-aaa111.js", "Funds-wnyM98NB.js", "app-aaa.css"])
    await client(first, archive).aclose()                     # the website starts on build 1: its files go to the archive
    second = build(tmp_path / "v2", ["index-bbb222.js", "Funds-Q1w2e3r4.js", "app-aaa.css"])
    site = client(second, archive)                            # the deploy: build 2 is live, build 1's chunk is not in it
    old = await site.get("/assets/Funds-wnyM98NB.js")
    assert old.status_code == 200 and old.text == "x:Funds-wnyM98NB.js"
    assert old.headers["cache-control"] == "public, max-age=31536000, immutable" and old.headers["x-content-type-options"] == "nosniff"
    assert "javascript" in old.headers["content-type"]
    live = await site.get("/assets/Funds-Q1w2e3r4.js")
    assert live.status_code == 200 and live.text == "x:Funds-Q1w2e3r4.js"
    for missing in ("/assets/Made-up-zzz.js", "/assets/Funds-wnyM98NB.js.map", "/assets/..%2F..%2Fsecret.txt", "/assets/.live-build", "/assets/sub/x.js"):
        r = await site.get(missing)
        assert r.status_code == 404 and r.headers["cache-control"] == "no-store", missing


async def test_without_an_archive_the_website_answers_as_before(tmp_path):
    site = client(build(tmp_path / "v1", ["index-aaa111.js"]), None)
    assert (await site.get("/assets/index-aaa111.js")).status_code == 200
    assert (await site.get("/assets/Funds-wnyM98NB.js")).status_code == 404


def test_files_are_kept_seven_days_after_they_left_the_live_build_then_removed(tmp_path):
    archive, t0 = tmp_path / "archive", 1_800_000_000.0
    v1 = build(tmp_path / "v1", ["a-1.js", "shared-0.js"])
    aa.archive_build(v1 / "assets", archive, now=t0, disk_usage=PLENTY)
    # build 1 stays live for 30 days; then build 2 arrives: build 1's files left the live build NOW, so they are kept, not removed at once
    v2 = build(tmp_path / "v2", ["a-2.js", "shared-0.js"])
    out = aa.archive_build(v2 / "assets", archive, now=t0 + 30 * DAY, disk_usage=PLENTY)
    assert out["removed"] == 0 and (archive / "a-1.js").is_file()
    # 6 days later (build 3): still kept; build 2's file is now the newest to have left
    v3 = build(tmp_path / "v3", ["a-3.js", "shared-0.js"])
    aa.archive_build(v3 / "assets", archive, now=t0 + 36 * DAY, disk_usage=PLENTY)
    assert (archive / "a-1.js").is_file() and (archive / "a-2.js").is_file()
    # 8 days after build 1's files left: they go; build 2's (left 2 days ago) stay; the live build's files and the shared file are never removed
    out = aa.archive_build(v3 / "assets", archive, now=t0 + 38 * DAY, disk_usage=PLENTY)
    assert not (archive / "a-1.js").exists() and (archive / "a-2.js").is_file() and (archive / "a-3.js").is_file() and (archive / "shared-0.js").is_file()
    assert out["removed"] == 1


def test_the_archive_never_grows_past_its_cap_and_the_live_build_is_never_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(aa, "MAX_BYTES", 35)          # each file is 11 bytes ("1234:c-0.js"): room for three
    archive, t0 = tmp_path / "archive", 1_800_000_000.0
    for i in range(5):                                         # five deploys, an hour apart, each with one 11-byte file
        aa.archive_build(build(tmp_path / f"v{i}", [f"c-{i}.js"], text="1234") / "assets", archive, now=t0 + i * 3600, disk_usage=PLENTY)
    kept = sorted(p.name for p in archive.iterdir() if not p.name.startswith("."))
    assert "c-4.js" in kept and len(kept) == 3 and kept == ["c-2.js", "c-3.js", "c-4.js"]   # the oldest went first


def test_nothing_is_copied_when_the_disk_would_run_low(tmp_path):
    archive = tmp_path / "archive"
    low = lambda _p: Usage(10 << 30, 0, aa.MIN_FREE_BYTES + 3)   # noqa: E731
    out = aa.archive_build(build(tmp_path / "v1", ["big-1.js"], text="0123456789") / "assets", archive, disk_usage=low)
    assert out["copied"] == 0 and out["skipped_disk"] == 1 and not (archive / "big-1.js").exists()


def test_an_archive_that_cannot_be_written_never_stops_the_website(tmp_path):
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("a file where the archive folder should be")
    out = aa.archive_build(build(tmp_path / "v1", ["a-1.js"]) / "assets", blocker / "archive", disk_usage=PLENTY)
    assert out["copied"] == 0
    app = FastAPI()
    assert mount_frontend(app, tmp_path / "v1", blocker / "archive")


def test_a_copy_cut_off_by_a_crash_is_cleared_after_an_hour_and_never_served(tmp_path):
    archive, t0 = tmp_path / "archive", 1_800_000_000.0
    archive.mkdir()
    stale = archive / ".a-1.js.99.tmp"
    stale.write_text("half")
    os.utime(stale, (t0 - 7200, t0 - 7200))
    aa.archive_build(build(tmp_path / "v1", ["a-1.js"]) / "assets", archive, now=t0, disk_usage=PLENTY)
    assert not stale.exists() and (archive / aa.LIVE).is_file() and aa.find(archive, ".a-1.js.99.tmp") is None and aa.find(archive, aa.LIVE) is None
    assert aa.find(archive, "a-1.js") is not None and aa.find(archive, "../a-1.js") is None and aa.find(None, "a-1.js") is None


def test_the_brotli_copies_are_not_archived(tmp_path):
    """S6 (task #666): the build's .br copies (finlit/web.py precompressed) stay out of the archive; an old page's file is sent from its plain copy."""
    dist = build(tmp_path / "v1", ["index-aaa111.js", "index-aaa111.js.br"])
    aa.archive_build(dist / "assets", tmp_path / "archive", disk_usage=PLENTY)
    assert (tmp_path / "archive" / "index-aaa111.js").is_file() and not (tmp_path / "archive" / "index-aaa111.js.br").exists()
