"""The careful fetch of an offer document (task #927, point 24). Used by the job and by the reader's file address.

Only https, only the approved sites (rules.allowed), asked again at every redirect; only public addresses: netguard.PinnedTransport opens the socket to
the address it checked. A site that refuses our server (401, 403, a bot check) is taken at its word: nothing here tries another way in. Nothing is
written to a disk, a database or a cache: bytes are streamed on, or held in memory while a first page is read.
"""
from __future__ import annotations

import asyncio
import io
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Callable, Any, AsyncIterator, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from .. import netguard
from . import rules

UA = "FinLit/1.0 (+https://finlitventures.com; offer documents)"
PART = 65536                        # a part, as the reader page counts them (the block size PDF.js reads a file in)
STEP = 4                            # parts this job fetches in one request: a first page's needs mostly lie together
MAX_BYTES = 200 * 1024 * 1024       # no offer document is larger; a larger file is not served
WHOLE_MAX = 30 * 1024 * 1024        # a file from a site that cannot send parts is read whole, in memory, only up to this size
MAX_REDIRECTS = 4
TIMEOUT = httpx.Timeout(connect=8.0, read=20.0, write=10.0, pool=8.0)


class Refused(Exception):
    """The site refuses our server, or the address is not one we may ask."""


class NotThere(Exception):
    """The site answered, and there is no PDF at this address."""


class NoAnswer(Exception):
    """No answer in time, a broken connection or a 5xx: it may work the next time."""


def client(transport: Optional[httpx.AsyncBaseTransport] = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=transport or netguard.PinnedTransport(), timeout=TIMEOUT, follow_redirects=False,
                             headers={"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "identity"})


@asynccontextmanager
async def ask(http: httpx.AsyncClient, url: str, company_site: Optional[str] = None, byte_range: Optional[str] = None) -> AsyncIterator[httpx.Response]:
    """One GET, its body not read yet. Raises Refused, NotThere or NoAnswer; the redirects are followed here, each checked again."""
    for _ in range(MAX_REDIRECTS + 1):
        if not rules.allowed(url, company_site):
            raise Refused(f"{rules.host_of(url) or 'the address'} is not on the list of approved sites")
        req = http.build_request("GET", url, headers={"Range": byte_range} if byte_range else None)
        try:
            r = await http.send(req, stream=True)
        except httpx.TimeoutException as e:
            raise NoAnswer(f"{rules.host_of(url)} did not answer in time") from e
        except (httpx.HTTPError, httpx.InvalidURL, OSError) as e:
            raise NoAnswer(f"{rules.host_of(url)} could not be reached ({type(e).__name__})") from e
        try:
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            if r.status_code in (401, 403, 406, 451):
                raise Refused(f"{rules.host_of(url)} refused our server (HTTP {r.status_code})")
            if r.status_code == 429 or r.status_code >= 500:
                raise NoAnswer(f"{rules.host_of(url)} answered HTTP {r.status_code}")
            if r.status_code >= 400:
                raise NotThere(f"{rules.host_of(url)} answered HTTP {r.status_code}")
            yield r
            return
        finally:
            await r.aclose()
    raise NotThere("the address redirects again and again")


_CR = re.compile(r"bytes\s+(\d+)-(\d+)/(\d+)")


def total(r: httpx.Response) -> Optional[int]:
    """The size of the whole file, from Content-Range for a part, else Content-Length."""
    m = _CR.match(r.headers.get("content-range", ""))
    if m:
        return int(m.group(3))
    n = r.headers.get("content-length", "")
    return int(n) if r.status_code == 200 and n.isdigit() else None


async def take(r: httpx.Response, cap: int) -> bytes:
    """At most `cap` bytes of the body, in memory."""
    out = bytearray()
    try:
        async for chunk in r.aiter_raw(65536):
            out += chunk
            if len(out) >= cap:
                break
    except (httpx.HTTPError, OSError) as e:
        raise NoAnswer(f"the connection broke ({type(e).__name__})") from e
    return bytes(out[:cap])


async def page(http: httpx.AsyncClient, url: str, company_site: Optional[str] = None, cap: int = 600_000) -> str:
    """A web page's text (at most `cap` bytes)."""
    async with ask(http, url, company_site) as r:
        return (await take(r, cap)).decode("utf-8", "replace")


@dataclass
class Looked:
    """What one careful look at a PDF found."""
    bytes: int
    ranges: bool
    pages: int
    first_parts: List[int]
    text: List[str]                 # the words of the first pages, each page on its own: up to four, until one carries a title, a date and a name


class _Parts(io.RawIOBase):
    """A file PDFium reads from a worker thread: each part is fetched from the source only when it is needed, and kept in memory for this one look."""

    def __init__(self, size: int, held: Dict[int, bytes], fetch: Callable[[int], Dict[int, bytes]]):
        self.size, self.held, self.fetch, self.pos = size, held, fetch, 0
        self.used: List[int] = []
        self.trouble: Optional[BaseException] = None

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, off: int, whence: int = 0) -> int:
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def readinto(self, buf: Any) -> int:
        n = 0
        try:
            while n < len(buf) and self.pos < self.size:
                i = self.pos // PART
                if i not in self.held:
                    self.held.update(self.fetch(i))
                if i not in self.used:
                    self.used.append(i)
                at = self.pos - i * PART
                got = self.held[i][at:at + len(buf) - n]
                if not got:
                    break
                buf[n:n + len(got)] = got
                n += len(got)
                self.pos += len(got)
        except BaseException as e:          # PDFium swallows what its reader raises: kept here, so a slow site is never taken for a bad file
            self.trouble = e
            return 0
        return n


ASKS_MAX = 40                       # a first page never needs more; a file that does is not read further


def _first_page(f: _Parts) -> tuple:
    """(pages, text of the first pages, parts used for opening and drawing page one). Runs in a worker thread."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(f)
    try:
        n = len(doc)
        text: List[str] = []
        for i in range(min(4, n)):
            pg = doc[i]
            text.append(pg.get_textpage().get_text_bounded())
            if i == 0:
                pg.render(scale=0.25)       # the pictures of page one (the QR code, the logo) are part of what the reader's first view needs
                used = list(f.used)
            pg.close()
            cover = rules.read_cover(text[-1])
            if cover.not_full or cover.doc_type and cover.dated and rules.names_on(text[-1]):
                break
        return n, text, used
    finally:
        doc.close()


async def look(http: httpx.AsyncClient, url: str, company_site: Optional[str] = None) -> Looked:
    """Reads a PDF's size, whether the site sends parts, its number of pages and the words of its first page, asking for as few parts as possible."""
    async with ask(http, url, company_site, f"bytes=0-{STEP * PART - 1}") as r:
        ranges, size = r.status_code == 206, total(r)
        head = await take(r, STEP * PART if ranges else WHOLE_MAX + 1)
    if b"%PDF-" not in head[:1024]:
        kind = "a zip archive" if head[:2] == b"PK" else "a web page" if b"<html" in head[:2000].lower() or b"<!doctype" in head[:200].lower() else "another kind of file"
        raise NotThere(f"{rules.host_of(url)} sent {kind}, not a PDF")
    if not ranges and len(head) > WHOLE_MAX:
        raise NotThere("the site cannot send parts of a file, and this one is too large to read whole")
    size = size if ranges and size else len(head)
    if size > MAX_BYTES:
        raise NotThere(f"the file is larger than {MAX_BYTES // 1024 // 1024} MB")
    loop = asyncio.get_running_loop()
    asked = 0

    def split(at: int, data: bytes) -> Dict[int, bytes]:
        return {at + k: data[k * PART:(k + 1) * PART] for k in range((len(data) + PART - 1) // PART)}

    async def group(i: int) -> Dict[int, bytes]:
        at = i - i % STEP
        async with ask(http, url, company_site, f"bytes={at * PART}-{min(size, (at + STEP) * PART) - 1}") as x:
            if x.status_code != 206:
                raise NoAnswer("the site stopped sending parts")
            got = await take(x, STEP * PART)
        if len(got) < min(size, (at + STEP) * PART) - at * PART:
            raise NoAnswer("the site sent less than it was asked for")
        return split(at, got)

    def fetch(i: int) -> Dict[int, bytes]:
        nonlocal asked
        asked += 1
        if asked > ASKS_MAX:
            raise NotThere("its first page is spread over too much of the file to read")
        return asyncio.run_coroutine_threadsafe(group(i), loop).result(60)

    held = split(0, head)
    f = _Parts(size, held, fetch)
    try:
        pages, text, used = await asyncio.to_thread(_first_page, f)
    except Exception as e:
        t = f.trouble
        if isinstance(t, (Refused, NotThere, NoAnswer)):
            raise t from e
        if t is not None:
            raise NoAnswer(f"the file could not be read to its first page ({type(t).__name__})") from e
        raise NotThere(f"the file is not a PDF that can be opened ({type(e).__name__})") from e
    return Looked(size, ranges, pages, sorted(used), text)
