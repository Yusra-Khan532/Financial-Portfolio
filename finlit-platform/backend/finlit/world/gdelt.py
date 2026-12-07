"""GDELT 2.0's 15-minute bulk files, read one way for the whole Global Desk (docs/WORLD.md, Part 5; Part 2's entities job and Part 5's coverage
job share it, and Part 4's news lane is meant to).

GDELT publishes every 15 minutes a Global Knowledge Graph (GKG) file of the online news it saw: one tab-separated row per article with its outlet
(web domain), address, themes, places, organisations and tone, and in a closing XML field the page title. Two lanes:
  en  the English file, named in lastupdate.txt (about 2.5 MB zipped, 500 to 1,500 articles);
  tl  the translingual file, machine-translated from 65 languages, named in lastupdate-translation.txt (4 to 8 MB zipped, about 2,000 articles).
No article text is in them. Seen on 7 Dec 2026: the translation manifest names its newest file before the file is up (404 for some time), and
older files stay downloadable for days, so a file that answers 404 is simply asked again on a later run.

Memory stays low: a zip is streamed to a temporary file (download), then its one member is read line by line (rows); nothing holds a whole file.
"""
from __future__ import annotations

import html
import io
import tempfile
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import IO, Dict, Iterable, Iterator, List, Optional, Tuple

from .adapters.http import Http

BASE = "https://data.gdeltproject.org/gdeltv2/"
MANIFEST = {"en": BASE + "lastupdate.txt", "tl": BASE + "lastupdate-translation.txt"}
SUFFIX = {"en": ".gkg.csv.zip", "tl": ".translation.gkg.csv.zip"}
SOURCE_ID = {"en": "gdelt-gkg-en", "tl": "gdelt-gkg-translingual"}     # their register rows (world/register_data.py)
MAX_BYTES = {"en": 20_000_000, "tl": 40_000_000}                       # about 8x the largest seen: a file this big is not GDELT's usual
STEP = timedelta(minutes=15)
SPOOL = 1_000_000            # a download stays in memory up to 1 MB, then goes to a temporary file
IST = timezone(timedelta(hours=5, minutes=30))

# GKG 2.1 columns (http://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook-V2.1.pdf)
C_ID, C_DATE, C_DOMAIN, C_URL = 0, 1, 3, 4
C_THEMES, C_THEMES2, C_LOCS, C_LOCS2, C_ORGS, C_TONE, C_TRANS, C_EXTRAS = 7, 8, 9, 10, 13, 15, 25, 26
MIN_COLS = C_TONE + 1


@dataclass
class Latest:
    lane: str
    at: datetime
    url: str
    size: Optional[int]


@dataclass
class Row:
    """One article as the desk uses it."""
    at: datetime
    domain: str
    url: str
    title: str
    lang: str                                               # "en", or the source language GDELT translated from ("kan", "zho" ...)
    tone: Optional[float]
    themes: Counter = field(default_factory=Counter)         # theme -> mentions in the article
    countries: Counter = field(default_factory=Counter)      # FIPS country code -> place mentions
    where: frozenset = frozenset()                          # every FIPS country code among its places (V1Locations)
    orgs: Tuple[str, ...] = ()                              # organisation names, lower case as GDELT writes them


def stamp(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")


def parse_stamp(s: str) -> Optional[datetime]:
    try:
        return datetime.strptime(s[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def slice_url(lane: str, at: datetime) -> str:
    return BASE + stamp(at) + SUFFIX[lane]


def floor_step(t: datetime) -> datetime:
    t = t.astimezone(timezone.utc)
    return t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)


def ist_day(at: datetime):
    return at.astimezone(IST).date()


def parse_manifest(text: str, lane: str) -> Optional[Latest]:
    """lastupdate*.txt: lines of "size md5 address"; the lane's GKG line names the newest file. Its http:// address is asked over https."""
    for ln in (text or "").splitlines():
        parts = ln.split()
        if len(parts) != 3 or not parts[2].endswith(SUFFIX[lane]):
            continue
        name = parts[2].rsplit("/", 1)[-1]
        if lane == "en" and name.endswith(SUFFIX["tl"]):
            continue
        at = parse_stamp(name)
        if at is None:
            continue
        return Latest(lane, at, slice_url(lane, at), int(parts[0]) if parts[0].isdigit() else None)
    return None


async def latest(http: Http, lane: str) -> Optional[Latest]:
    return parse_manifest((await http.get(MANIFEST[lane], conditional=False)).text, lane)


async def download(http: Http, lane: str, at: datetime) -> Tuple[IO[bytes], int]:
    """The lane's file for slice `at`, streamed into a temporary file (the caller closes it). NoAnswer (with .status 404 when GDELT has not put it
    up yet) or BadAnswer pass through."""
    sink = tempfile.SpooledTemporaryFile(max_size=SPOOL)
    try:
        n = await http.download(slice_url(lane, at), sink, MAX_BYTES[lane])
    except BaseException:
        sink.close()
        raise
    sink.seek(0)
    return sink, n


def lines(fileobj: IO[bytes]) -> Iterator[str]:
    """The text lines of a GKG zip's one member, read as a stream (a bad zip raises zipfile.BadZipFile)."""
    with zipfile.ZipFile(fileobj) as z:
        names = z.namelist()
        if not names:
            return
        with z.open(names[0]) as raw:
            for line in io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="\n"):
                yield line.rstrip("\r\n")


def _title(extras: str) -> str:
    a = extras.find("<PAGE_TITLE>")
    if a < 0:
        return ""
    b = extras.find("</PAGE_TITLE>", a)
    t = extras[a + 12:b if b > 0 else None]
    return " ".join(html.unescape(t).split())[:300]


def _tone(s: str) -> Optional[float]:
    head = s.split(",", 1)[0]
    try:
        v = float(head)
    except ValueError:
        return None
    return v if -100.0 <= v <= 100.0 else None


def _themes(v2: str, v1: str) -> Counter:
    c: Counter = Counter()
    if v2:
        for p in v2.split(";"):
            name = p.split(",", 1)[0]
            if name:
                c[name] += 1
    elif v1:
        c.update(t for t in v1.split(";") if t)
    return c


def _countries(v2: str, v1: str) -> Counter:
    """Place mentions per country (V2EnhancedLocations has one entry per mention; V1 one per place)."""
    c: Counter = Counter()
    for p in (v2 or v1).split(";"):
        bits = p.split("#")
        if len(bits) > 2 and bits[2]:
            c[bits[2]] += 1
    return c


def _lang(trans: str) -> str:
    for p in trans.split(";"):
        if p.startswith("srclc:"):
            return p[6:] or "en"
    return "en"


def parse_row(line: str) -> Optional[Row]:
    cols = line.split("\t")
    if len(cols) < MIN_COLS:
        return None
    at = parse_stamp(cols[C_DATE])
    url = cols[C_URL].strip()
    if at is None or not url.startswith(("https://", "http://")):
        return None
    where = frozenset(p.split("#")[2] for p in cols[C_LOCS].split(";") if p.count("#") >= 2)
    return Row(at=at, domain=(cols[C_DOMAIN].strip().lower() or "")[:120], url=url[:600],
               title=_title(cols[C_EXTRAS]) if len(cols) > C_EXTRAS else "",
               lang=_lang(cols[C_TRANS]) if len(cols) > C_TRANS else "en", tone=_tone(cols[C_TONE]),
               themes=_themes(cols[C_THEMES2], cols[C_THEMES]), countries=_countries(cols[C_LOCS2], cols[C_LOCS]), where=where,
               orgs=tuple(dict.fromkeys(o.strip() for o in cols[C_ORGS].split(";") if o.strip())))


def rows(fileobj: IO[bytes]) -> Iterator[Row]:
    for line in lines(fileobj):
        r = parse_row(line)
        if r is not None:
            yield r


# ------------------------------------------------------------------------------------------------ India organisation names (Part 2)
def count_orgs(items: Iterable[Row], about: Tuple[str, ...] = ("IN",), into: Optional[Dict[str, list]] = None) -> Dict[str, list]:
    """Organisation names of articles placed in a country of `about` (GDELT's FIPS codes; India "IN"), counted: {name: [articles, an example
    address]}. Part 2's alias candidates and unresolved log read these (entities.gdelt_org_mentions)."""
    out: Dict[str, list] = into if into is not None else {}
    want = set(about)
    for r in items:
        if want and not (r.where & want):
            continue
        for o in r.orgs:
            e = out.get(o)
            if e is None:
                out[o] = [1, r.url]
            else:
                e[0] += 1
    return out


def trim(counts: Dict[str, list], keep: int) -> Dict[str, list]:
    if len(counts) <= keep:
        return counts
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1][0], kv[0]))[:keep])


def pending(newest: datetime, done: Iterable[datetime], window_h: float, now: datetime) -> List[datetime]:
    """The slices from `newest` back over the last `window_h` hours that are not counted yet, newest first (never one later than the manifest
    names, never one that has not finished: GDELT's own pace)."""
    have = {d.astimezone(timezone.utc) for d in done}
    out, t = [], floor_step(newest)
    stop = floor_step(now) - timedelta(hours=window_h)
    while t > stop:
        if t not in have:
            out.append(t)
        t -= STEP
    return out
