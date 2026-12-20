"""Old build files stay reachable for a while after a deploy (workspace task #682).

Each deploy ships a new build inside the image, with new hashed file names under /assets/, and the old names are gone. A page Google fetched before a
deploy and draws after it, or a tab left open, then asks for files that answer 404: Search Console's crawl stats of 13 Dec 2026 (the founder's prompt
P1) showed 2% of Googlebot's requests as 404s, many of them old chunks such as /assets/Funds-wnyM98NB.js, checked live the same day.

So every website start copies its build's /assets files into a volume (only names it does not have yet; a hashed name never changes its content), and
the website answers a missing /assets file from there. A file is kept KEEP_DAYS after it left the live build, and the whole archive is capped at
MAX_BYTES (the oldest go first). Nothing is copied when the disk would keep less than MIN_FREE_BYTES free.

Measured 13 Dec 2026 before writing this: one build's /assets files are 16.7 MB (503 files, source maps excluded); a build of a day earlier had 277 files
(10.3 MB) the newer one does not. The files are the public website code, the same for everyone; nothing personal is in them.
Pruning removes only copies of build output, which the git history rebuilds; the live build's own files are never removed.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional

log = logging.getLogger(__name__)

KEEP_DAYS = 7
MAX_BYTES = 400 * 1024 * 1024
MIN_FREE_BYTES = 2 * 1024 * 1024 * 1024
# A build file's name: letters, digits, dot, dash and underscore only (no folder, no "..") and never a source map (task #79).
LIVE = ".live-build"   # the names of the build the website last started with
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,200}$")


def servable(name: str) -> bool:
    # .br: the build's Brotli copies (S6, task #666; finlit/web.py precompressed) are not archived: an old page's file is sent from its plain copy
    return bool(NAME.match(name)) and ".." not in name and not name.endswith((".map", ".br"))


def archive_build(assets: Path, archive: Path, now: Optional[float] = None,
                  disk_usage: Callable = shutil.disk_usage) -> Dict[str, int]:
    """Copy this build's /assets files into `archive`, mark them as seen now, and prune. Never raises: the website starts whatever happens here."""
    out = {"copied": 0, "kept": 0, "removed": 0, "skipped_disk": 0, "bytes": 0}
    try:
        now = time.time() if now is None else now
        archive.mkdir(parents=True, exist_ok=True)
        current = {p.name: p for p in assets.iterdir() if p.is_file() and servable(p.name)} if assets.is_dir() else {}
        new = [p for n, p in current.items() if not (archive / n).is_file()]
        need = sum(p.stat().st_size for p in new)
        if new and disk_usage(archive).free - need < MIN_FREE_BYTES:
            out["skipped_disk"] = len(new)
            log.warning("asset archive: %d new build files (%d bytes) not copied: the disk would keep under %d bytes free", len(new), need, MIN_FREE_BYTES)
            new = []
        for p in new:
            tmp = archive / f".{p.name}.{os.getpid()}.tmp"
            shutil.copyfile(p, tmp)
            os.replace(tmp, archive / p.name)      # app and app-b may start together: each copy lands whole or not at all
            out["copied"] += 1
        # A file's time in the archive is when it LEFT the live build: the names of the build that ran before this one are kept in LIVE, and those
        # this build does not have are stamped now. (Stamping only at a start would remove a long-lived build's files at once at the next deploy.)
        before = set((archive / LIVE).read_text().split()) if (archive / LIVE).is_file() else set()
        for n in (x for x in before - set(current) if servable(x)):
            try:
                os.utime(archive / n, (now, now))
            except (FileNotFoundError, ValueError):
                pass
        tmp = archive / f"{LIVE}.{os.getpid()}.tmp"
        tmp.write_text("\n".join(sorted(current)) + "\n")
        os.replace(tmp, archive / LIVE)
        old = []
        for f in archive.iterdir():
            if not f.is_file():
                continue
            st = f.stat()
            if f.name.startswith("."):              # LIVE, and copies cut off by a crash: an hour later those are only waste
                if f.name.endswith(".tmp") and now - st.st_mtime > 3600:
                    _remove(f, out)
                continue
            if f.name in current:
                out["bytes"] += st.st_size
                continue
            if now - st.st_mtime > KEEP_DAYS * 86400:
                _remove(f, out)
            else:
                old.append((st.st_mtime, st.st_size, f))
        total = out["bytes"] + sum(s for _, s, _ in old)
        for _, size, f in sorted(old, key=lambda x: x[0]):   # over the cap: the files gone from the builds longest ago go first
            if total <= MAX_BYTES:
                break
            if _remove(f, out):
                total -= size
        out["bytes"] = total
        out["kept"] = sum(1 for f in archive.iterdir() if f.is_file() and not f.name.startswith("."))
        _listing["at"] = 0.0                       # the next lookup reads the new listing
        log.info("asset archive: %s", out)
    except Exception:   # an archive that cannot be written never stops the website; the live build is served as before
        log.exception("asset archive: not updated")
    return out


def _remove(f: Path, out: Dict[str, int]) -> bool:
    try:
        f.unlink()
        out["removed"] += 1
        return True
    except FileNotFoundError:   # the other website container removed it first
        return False


# The archive's own listing, read again at most once a minute: a requested name is looked up in it, so no path is ever built from a visitor's
# address (CodeQL's path-injection rule) and a miss costs no disk access.
_listing: Dict[str, Any] = {"at": 0.0, "dir": None, "files": {}}
LISTING_TTL_S = 60.0


def find(archive: Optional[Path], name: str) -> Optional[Path]:
    """The archived copy of an old build file, or None."""
    if archive is None or not servable(name):
        return None
    now = time.monotonic()
    if _listing["dir"] != archive or now - _listing["at"] > LISTING_TTL_S:
        try:
            files = {f.name: f for f in archive.iterdir() if not f.name.startswith(".") and f.is_file()}
        except OSError:
            files = {}
        _listing.update(at=now, dir=archive, files=files)
    f = _listing["files"].get(name)
    return f if f is not None and f.is_file() else None   # removed since the listing was read: 404
