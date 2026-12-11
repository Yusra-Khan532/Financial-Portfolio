"""The Global Desk's media lane (docs/WORLD.md, Part 4, task #587; D53, D54): what the press reports, beside the official wire, in the same
news_items table with kind 'media'. Only what a reader of each list sees is kept: the headline, the address, the time and the outlet; never an
article's text.

Where the items come from (D53):
  * publisher feeds: the register's news-india-media and news-global-media groups (The Economic Times, Mint, The Hindu, BusinessLine, NDTV
    Profit, the BBC, the FT, Bloomberg, the South China Morning Post, Al Jazeera), each read at its own pace (wire.due);
  * Google News search feeds (google-news-rss, D16): the searches in world/media_data.SEARCHES, India edition and US edition, every 30 minutes;
    each item names its outlet;
  * Currents (currents-api), when CURRENTS_API_KEY is set on the server;
  * GDELT's Knowledge Graph, English and translingual: Part 5's world-gdelt job already streams every 15-minute file (world/coverage.py), so it
    hands this lane the rows worth keeping (GkgPicker) and store_gkg writes them once the file is counted. No file is downloaded twice. A GDELT
    row is kept only from an outlet in media_data.OUTLETS, with a page title, naming a company, central bank, public body, commodity, index or
    currency, or one of Part 2's drivers; at most GKG_CAP a file (the most strongly linked first).

How an item is stored (`store_media`):
  1. Its address made canonical (`canonical`: lower-case host without www., m. or amp., no fragment, no tracking parameters, the AMP page's
     address mapped to the article's, query sorted, no trailing slash) is the key; an address seen before is one row (dedup_hash).
  2. The outlet: Google's own <source> name, the outlet list's name for the address's domain, or the register's credit line for a publisher's
     own feed; outlet_domain is the registrable domain the outlet list knows (economictimes.indiatimes.com, not indiatimes.com). The same
     headline from the same outlet within MAX_AGE_H (a Google link and the publisher's own link to one article) is one row.
  3. Items older than MAX_AGE_H are not stored (a feed that reaches back three weeks fills nothing).
  4. The advice filter (world/advice.py, D54): a tip or brokerage-call headline is stored with tip_flag, its reason and its rule, never shown.
  5. The language: the source's own (GDELT names the language it translated from) or the headline's script; a GDELT translingual item is
     marked translated, and the page says which language and that GDELT's machine translation found it (`mt_label`).

The world-news job (`run`, every 10 minutes): due media sources read one at a time, new items linked to Part 2's entities (wire.link_pending,
extractor "media"), each media group's world_groups row written, the wire's Redis generation moved on, and once a day media items older than
KEEP_DAYS that neither lead nor anchor a story deleted. A source failing makes the run partial; only the database failing fails it.
Describes; never advises.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .. import jsonx
from . import advice, register, wire
from .adapters import SourceError, adapter_for
from .adapters.base import Item
from .adapters.http import Http
from .media_data import OUTLETS
from .resolver import _failed, _ist, _succeeded

MAX_AGE_H = 72                  # an item older than this is not stored (the clusterer's window)
KEEP_DAYS = 30                  # media items are kept this long, unless they lead or anchor a story
PRUNE_KEY = "world:media:pruned"
PRUNE_BATCH = 5000
GKG_CAP = {"en": 60, "tl": 30}   # GDELT rows kept a file, the most strongly linked first
GKG_MIN_TITLE = 20
GKG_SOURCE = {"en": "gdelt-gkg-en", "tl": "gdelt-gkg-translingual"}
STRONG_KINDS = frozenset(("company", "central_bank", "body", "commodity", "index", "currency"))
COUNTRY_REGION = {"GB": "UK"}    # the register writes the United Kingdom as UK

TRACKING = re.compile(
    r"^(?:utm_[a-z_]+|fbclid|gclid|dclid|msclkid|mc_cid|mc_eid|ref|ref_src|cmpid|at_medium|at_campaign|at_custom\d|ocid|oc|syn-[0-9a-f]+"
    r"|traffic_source|smid|guccounter|igshid|_ga|ito|cmp|rss|from|feed|partner|via)$", re.I)
_HOST_PREFIX = ("www.", "m.", "amp.", "mobile.")
_SECOND_LEVEL = frozenset(("co", "com", "net", "org", "gov", "ac", "edu", "or", "ne", "go", "nic", "res"))

# GDELT's source-language codes (ISO 639-2/3) -> ISO 639-1, and the names the page prints
LANG3 = {"eng": "en", "hin": "hi", "ben": "bn", "tam": "ta", "tel": "te", "kan": "kn", "mal": "ml", "mar": "mr", "guj": "gu", "pan": "pa",
         "urd": "ur", "ori": "or", "asm": "as", "nep": "ne", "sin": "si", "zho": "zh", "jpn": "ja", "kor": "ko", "ara": "ar", "fas": "fa",
         "heb": "he", "rus": "ru", "ukr": "uk", "deu": "de", "fra": "fr", "spa": "es", "por": "pt", "ita": "it", "nld": "nl", "pol": "pl",
         "tur": "tr", "ind": "id", "msa": "ms", "vie": "vi", "tha": "th", "ell": "el", "ces": "cs", "ron": "ro", "hun": "hu", "swe": "sv",
         "nor": "no", "dan": "da", "fin": "fi", "bul": "bg", "hrv": "hr", "srp": "sr", "slk": "sk", "slv": "sl", "est": "et", "lav": "lv",
         "lit": "lt", "cat": "ca", "aze": "az", "kaz": "kk", "uzb": "uz", "swa": "sw", "amh": "am", "som": "so", "hau": "ha", "afr": "af",
         "tgl": "tl", "khm": "km", "mya": "my", "lao": "lo", "mon": "mn", "kat": "ka", "hye": "hy", "bos": "bs", "mkd": "mk", "alb": "sq",
         "sqi": "sq", "pus": "ps", "kur": "ku", "glg": "gl", "eus": "eu", "isl": "is", "mlt": "mt", "bel": "be", "tgk": "tg", "tuk": "tk"}
LANG_NAMES = {"en": "English", "hi": "Hindi", "bn": "Bengali", "ta": "Tamil", "te": "Telugu", "kn": "Kannada", "ml": "Malayalam", "mr": "Marathi",
              "gu": "Gujarati", "pa": "Punjabi", "ur": "Urdu", "or": "Odia", "as": "Assamese", "ne": "Nepali", "si": "Sinhala", "zh": "Chinese",
              "ja": "Japanese", "ko": "Korean", "ar": "Arabic", "fa": "Persian", "he": "Hebrew", "ru": "Russian", "uk": "Ukrainian",
              "de": "German", "fr": "French", "es": "Spanish", "pt": "Portuguese", "it": "Italian", "nl": "Dutch", "pl": "Polish",
              "tr": "Turkish", "id": "Indonesian", "ms": "Malay", "vi": "Vietnamese", "th": "Thai", "el": "Greek", "cs": "Czech",
              "ro": "Romanian", "hu": "Hungarian", "sv": "Swedish", "no": "Norwegian", "da": "Danish", "fi": "Finnish", "bg": "Bulgarian",
              "hr": "Croatian", "sr": "Serbian", "sk": "Slovak", "sl": "Slovenian", "et": "Estonian", "lv": "Latvian", "lt": "Lithuanian",
              "ca": "Catalan", "az": "Azerbaijani", "kk": "Kazakh", "uz": "Uzbek", "sw": "Swahili", "am": "Amharic", "so": "Somali",
              "ha": "Hausa", "af": "Afrikaans", "tl": "Tagalog", "km": "Khmer", "my": "Burmese", "lo": "Lao", "mn": "Mongolian",
              "ka": "Georgian", "hy": "Armenian", "bs": "Bosnian", "mk": "Macedonian", "sq": "Albanian", "ps": "Pashto", "ku": "Kurdish",
              "gl": "Galician", "eu": "Basque", "is": "Icelandic", "mt": "Maltese", "be": "Belarusian", "tg": "Tajik", "tk": "Turkmen"}
# A script and the language its headlines most often are (the source's own language wins where it names one).
SCRIPTS: Tuple[Tuple[int, int, str], ...] = (
    (0x0900, 0x097F, "hi"), (0x0980, 0x09FF, "bn"), (0x0A00, 0x0A7F, "pa"), (0x0A80, 0x0AFF, "gu"), (0x0B00, 0x0B7F, "or"),
    (0x0B80, 0x0BFF, "ta"), (0x0C00, 0x0C7F, "te"), (0x0C80, 0x0CFF, "kn"), (0x0D00, 0x0D7F, "ml"), (0x0D80, 0x0DFF, "si"),
    (0x0E00, 0x0E7F, "th"), (0x3040, 0x30FF, "ja"), (0xAC00, 0xD7AF, "ko"), (0x1100, 0x11FF, "ko"), (0x4E00, 0x9FFF, "zh"),
    (0x0600, 0x06FF, "ar"), (0x0590, 0x05FF, "he"), (0x0400, 0x04FF, "ru"), (0x0370, 0x03FF, "el"),
)


# ------------------------------------------------------------------------------------------------ addresses and outlets
def canonical(url: str) -> str:
    """The address one article has however it was linked (D53): https, the host in lower case without www., m., amp. or mobile., no fragment,
    no tracking parameters, the query sorted, the AMP page's address mapped to the article's, no trailing slash."""
    p = urlsplit((url or "").strip())
    host = (p.hostname or "").lower().rstrip(".")
    for pre in _HOST_PREFIX:
        if host.startswith(pre) and host.count(".") >= 2:
            host = host[len(pre):]
            break
    path = p.path or "/"
    path = path.replace("/amp_articleshow/", "/articleshow/")
    if path.lower().endswith("/amp") or path.lower().endswith("/amp/"):
        path = path[: path.lower().rfind("/amp")] or "/"
    elif path.lower().endswith(".amp"):
        path = path[:-4]
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    q = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k))
    return urlunsplit(("https", host + (f":{p.port}" if p.port and p.port not in (80, 443) else ""), path, urlencode(q), ""))


def host_of(url: str) -> str:
    try:
        return (urlsplit((url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def registrable(host: str) -> str:
    """The domain an outlet is counted by: the longest suffix of the host in the outlet list, else the host's registrable part (the last two
    labels, three under a country's second level such as co.uk or com.au)."""
    host = (host or "").lower().rstrip(".")
    labels = host.split(".")
    for i in range(len(labels) - 1):
        cand = ".".join(labels[i:])
        if cand in OUTLETS:
            return cand
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def _credit_name(row: Dict[str, Any]) -> str:
    att = str(row.get("attribution") or "")
    if att.startswith("Source: ") and "[outlet]" not in att:
        return att[8:].split(",")[0].rstrip(". ").strip()
    return str(row.get("name") or row.get("id") or "")


def outlet_for(row: Dict[str, Any], url: str, name: str = "", outlet_url: str = "") -> Tuple[str, str, Optional[str]]:
    """(outlet name, outlet domain, its country) for one item. An aggregator's item is the outlet it names (Google's <source>, or the
    address's own domain); a publisher's own feed is the publisher."""
    host = host_of(outlet_url) or host_of(url)
    if host == "news.google.com" and not outlet_url:
        host = ""
    dom = registrable(host) if host else ""
    known = OUTLETS.get(dom)
    if row.get("kind") == "media" and "[outlet]" not in str(row.get("attribution") or ""):
        out_name = _credit_name(row)
    else:
        out_name = name or (known[0] if known else dom)
    country = known[1] if known else (str(row.get("region") or "").upper() if row.get("kind") == "media" else None)
    return (out_name or dom or "unknown outlet")[:120], dom[:120], country if country and len(country) == 2 else None


def region_of(country: Optional[str]) -> Optional[str]:
    if not country:
        return None
    return COUNTRY_REGION.get(country, country)


# ------------------------------------------------------------------------------------------------ language and the translation label
def script_language(text: str) -> Optional[str]:
    """The language a headline's script points to, or None for Latin script (English and many others; the source then decides)."""
    counts: Dict[str, int] = {}
    for ch in text or "":
        o = ord(ch)
        if o < 0x0370:
            continue
        for lo, hi, lang in SCRIPTS:
            if lo <= o <= hi:
                counts[lang] = counts.get(lang, 0) + 1
                break
    if not counts:
        return None
    if counts.get("ja") and counts.get("zh"):
        return "ja"         # Japanese mixes kana with Chinese characters
    return max(counts.items(), key=lambda kv: kv[1])[0]


def detect_language(text: str, hint: str = "") -> str:
    """ISO 639-1 code of a headline: the source's own language when it names one (GDELT's three-letter code is mapped), else the headline's
    script, else English."""
    h = (hint or "").strip().lower()
    h = LANG3.get(h, h)
    if h and h != "en" and len(h) == 2:
        return h
    return script_language(text) or "en"


def mt_label(language: str) -> str:
    """The page's line for a translingual item: its headline is the publisher's own, in its own language."""
    name = LANG_NAMES.get(language, language)
    return f"In {name}, found through GDELT's machine translation"


_WORD = re.compile(r"\w+", re.U)


def norm_title(title: str) -> str:
    """The headline's words, lower case, as the de-duplication and the clusterer compare them."""
    return " ".join(_WORD.findall((title or "").lower()))[:600]


# ------------------------------------------------------------------------------------------------ storing
_INSERT = """
INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, time_precision, fetched_at, language, country,
                        region, kind, extra, tip_flag, tip_reason, outlet, outlet_domain, translated, title_norm, linked_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, 'media', $13::jsonb, $14::text IS NOT NULL, $14::text, $15, $16, $17, $18, $19)
ON CONFLICT (dedup_hash) DO NOTHING
RETURNING id
"""


async def _same_story(conn, domain: str, tnorm: str, since: datetime) -> bool:
    if not domain or not tnorm:
        return False
    return bool(await conn.fetchval("SELECT 1 FROM news_items WHERE kind = 'media' AND outlet_domain = $1 AND title_norm = $2 AND published_at >= $3 "
                                    "LIMIT 1", domain, tnorm, since))


async def store_one(conn, row: Dict[str, Any], *, url: str, title: str, at: datetime, now: datetime, outlet: str = "", outlet_url: str = "",
                    hint_lang: str = "", translated: bool = False, extra: Optional[Dict[str, Any]] = None, linked: bool = False,
                    day: bool = False) -> Tuple[str, Optional[int]]:
    """Stores one media item; (what happened, its id): "new", "tip" (stored, flagged), "duplicate", "old" or "bad"."""
    title = " ".join((title or "").split())[:600]
    if not (title and url.startswith(("http://", "https://"))):
        return "bad", None
    at = min(at, now)
    if at < now - timedelta(hours=MAX_AGE_H):
        return "old", None
    key = canonical(url)
    name, dom, country = outlet_for(row, url, outlet, outlet_url)
    tnorm = norm_title(title)
    if await _same_story(conn, dom, tnorm, at - timedelta(hours=MAX_AGE_H)):
        return "duplicate", None
    reason, rule = advice.check(title)
    ex = dict(extra or {})
    if rule:
        ex["tip_rule"] = rule
    lang = detect_language(title, hint_lang)
    r = await conn.fetchrow(_INSERT, row["id"], wire.digest(key), key, url[:2000], title, wire.simhash(title), at, "day" if day else "minute", now,
                            lang, country, region_of(country), jsonx.dumps(ex).decode(), reason, name, dom or None, translated, tnorm,
                            now if linked else None)
    if r is None:
        return "duplicate", None
    return ("tip" if reason else "new"), int(r["id"])


async def store_media(conn, row: Dict[str, Any], items: Iterable[Item], now: datetime) -> Dict[str, int]:
    """Writes one media source's items; counts of new, tip (stored, never shown), duplicate and old."""
    got = {"new": 0, "tip": 0, "duplicate": 0, "old": 0, "bad": 0}
    for it in items:
        ex = {k: v for k, v in (it.extra or {}).items() if k not in ("day", "outlet", "outlet_url", "language")}
        what, _ = await store_one(conn, row, url=it.url or it.key, title=it.title, at=it.as_of, now=now, outlet=str((it.extra or {}).get("outlet") or ""),
                                  outlet_url=str((it.extra or {}).get("outlet_url") or ""), hint_lang=str((it.extra or {}).get("language") or ""),
                                  extra=ex, day=bool((it.extra or {}).get("day")))
        got[what] += 1
    got["retitled"] = 0
    got["new"] += got["tip"]
    return got


# ------------------------------------------------------------------------------------------------ reading one source
async def read_source(store, http: Http, row: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    sid = row["id"]
    ad = adapter_for(row)
    try:
        items = await ad.collect(http, row, row.get("newest_item_at"))
    except Exception as e:
        why = str(e) if isinstance(e, SourceError) else f"the adapter failed ({type(e).__name__})"
        async with store.pool.acquire() as conn:
            await _failed(conn, sid, now, why)
        return {"id": sid, "outcome": "failed", "detail": why, "new": 0, "tips": 0}
    newest = min(max(i.as_of for i in items), now)
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await _succeeded(conn, sid, now, newest, len(items))
            got = await store_media(conn, row, items, now)
    fresh = register.is_fresh(row, newest, now)
    detail = (f"{len(items)} item(s), {got['new']} new ({got['tip']} held back by the no-advice rule), {got['duplicate']} seen before, "
              f"{got['old']} older than {MAX_AGE_H} h; newest {_ist(newest)}") + ("" if fresh else f"; older than {row['max_age_h']} h")
    return {"id": sid, "outcome": "ok" if fresh else "stale", "new": got["new"], "tips": got["tip"], "detail": detail}


# ------------------------------------------------------------------------------------------------ GDELT rows handed over by world-gdelt (Part 5)
class GkgPicker:
    """Collects, while world/coverage.py streams a GKG file, the rows the media lane keeps (see the module note). It holds at most a few times
    its cap, so a file of 1,500 rows never costs more than a few hundred small objects."""

    def __init__(self, kinds: Dict[str, str], lane: str, cap: Optional[int] = None):
        self.kinds = kinds
        self.lane = lane
        self.cap = cap if cap is not None else GKG_CAP.get(lane, 30)
        self.rows: List[Tuple[int, Any, Set[str], Set[str]]] = []
        self.seen: Set[str] = set()
        self.offered = 0

    def offer(self, r: Any, ents: Set[str], drivers: Set[str]) -> None:
        self.offered += 1
        if len(r.title or "") < GKG_MIN_TITLE:
            return
        dom = registrable(host_of(r.url) or r.domain)
        if dom not in OUTLETS:
            return
        strong = [e for e in ents if self.kinds.get(e) in STRONG_KINDS]
        if not (strong or drivers):
            return
        key = canonical(r.url)
        if key in self.seen:
            return
        self.seen.add(key)
        self.rows.append((2 * len(drivers) + len(strong), r, set(ents), set(drivers)))
        if len(self.rows) > self.cap * 4:
            self.rows = self.picked()

    def picked(self) -> List[Tuple[int, Any, Set[str], Set[str]]]:
        return sorted(self.rows, key=lambda x: (-x[0], -x[1].at.timestamp(), x[1].url))[: self.cap]


def gkg_tags(r: Any) -> Dict[str, Any]:
    """What Part 10's tagger (world/impact.py, D74) reads from a GDELT article: its theme mentions among the themes the drivers' rules name
    (world/coverage.py DRIVER_RULES; a few dozen codes, so the item stays small) and the FIPS codes of its places (at most 12)."""
    from .coverage import DRIVER_RULES      # coverage imports this module: read at call time
    wanted = {t for rule in DRIVER_RULES.values() for t in rule["themes"]}
    themes = {t: int(n) for t, n in (getattr(r, "themes", None) or {}).items() if t in wanted and n}
    out: Dict[str, Any] = {}
    if themes:
        out["themes"] = dict(sorted(themes.items()))
    where = sorted(getattr(r, "where", None) or ())[:12]
    if where:
        out["where"] = where
    return out


async def store_gkg(pool, picker: GkgPicker, now: datetime) -> Dict[str, int]:
    """Writes the picked GDELT rows as media items of the lane's register row, already linked (the coverage linker's entities, method
    'normalised'), so the clusterer can use them at once."""
    sid = GKG_SOURCE.get(picker.lane, "gdelt-gkg-en")
    got = {"new": 0, "tip": 0, "duplicate": 0, "old": 0, "bad": 0}
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT id, kind, region, attribution, name FROM world_sources WHERE id = $1", sid)
        if row is None:
            return got
        row = dict(row)
        known = {r["id"] for r in await conn.fetch("SELECT id FROM entities WHERE id = ANY($1::text[])",
                                                    list({e for _, _, ents, _ in picker.rows for e in ents}))}
        for _, r, ents, drivers in picker.picked():
            async with conn.transaction():
                what, iid = await store_one(conn, row, url=r.url, title=r.title, at=r.at, now=now, hint_lang=r.lang, translated=picker.lane == "tl",
                                            extra={"via": "gdelt", "drivers": sorted(drivers)[:8], "tone": r.tone, **gkg_tags(r)}, linked=True)
                got[what] += 1
                if iid is not None:
                    ids = [e for e in ents if e in known]
                    if ids:
                        await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'normalised', 0.8) "
                                               "ON CONFLICT DO NOTHING", [(iid, e) for e in ids])
    got["new"] += got["tip"]
    return got


async def gkg_picker(pool, linker: Any, lane: str) -> GkgPicker:
    kinds = {eid: str(e.get("kind") or "") for eid, e in getattr(linker.d, "entities", {}).items()}
    return GkgPicker(kinds, lane)


# ------------------------------------------------------------------------------------------------ retention
async def prune(store, now: datetime, force: bool = False) -> int:
    """Once a day: media items older than KEEP_DAYS that neither lead nor anchor a story (in batches)."""
    try:
        if not force and await store.redis.get(PRUNE_KEY):
            return 0
    except Exception:
        pass
    async with store.pool.acquire() as conn:
        n = await conn.fetchval(
            "WITH old AS (SELECT id FROM news_items i WHERE kind = 'media' AND published_at < $1 AND NOT EXISTS (SELECT 1 FROM news_stories s "
            "WHERE s.lead_item = i.id OR s.anchor_item = i.id) LIMIT $2), gone AS (DELETE FROM news_items WHERE id IN (SELECT id FROM old) RETURNING 1) "
            "SELECT count(*) FROM gone", now - timedelta(days=KEEP_DAYS), PRUNE_BATCH)
    try:
        await store.redis.set(PRUNE_KEY, now.isoformat(), ex=86400 if int(n or 0) < PRUNE_BATCH else 600)
    except Exception:
        pass
    return int(n or 0)


# ------------------------------------------------------------------------------------------------ the job
async def media_rows(store) -> List[Dict[str, Any]]:
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status = 'active' ORDER BY grp, priority, id")]
    return [r for r in rows if register.is_media(r)]


async def run(store, max_minutes: float = 3.0, http: Optional[Http] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The world-news job."""
    started = time.monotonic()
    now = now or datetime.now(timezone.utc)
    rows = await media_rows(store)
    todo, skipped = [], {}
    for r in rows:
        ok, outcome, _ = wire.readable(r)
        if not ok:
            skipped[r["id"]] = outcome
        elif wire.due(r, now):
            todo.append(r)
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None))
    groups: Dict[str, List[Dict[str, Any]]] = {}
    left: List[str] = []
    new = tips = 0
    try:
        for row in todo:
            if time.monotonic() - started > max_minutes * 60:
                left.append(row["id"])
                continue
            res = await read_source(store, http, row, now)
            new += res["new"]
            tips += res.get("tips", 0)
            groups.setdefault(row["grp"], []).append({"id": res["id"], "outcome": res["outcome"], "detail": res["detail"]})
    finally:
        if own:
            await http.close()
    linked = await wire.link_pending(store, now=now, extractor="media", media=True)
    await wire.write_groups(store, groups, now, label="media lane")
    if new or linked["linked"]:
        await wire.new_generation(store)
    pruned = await prune(store, now)
    failed = [t["id"] for ts in groups.values() for t in ts if t["outcome"] == "failed"]
    async with store.pool.acquire() as conn:
        last24 = await conn.fetchrow("SELECT count(*) AS items, count(*) FILTER (WHERE tip_flag) AS tips, count(DISTINCT outlet_domain) AS outlets "
                                     "FROM news_items WHERE kind = 'media' AND fetched_at >= $1", now - timedelta(hours=24))
    return {"status": "ok" if not failed and not left else "partial", "sources": len(rows), "read": len(todo) - len(left), "new": new,
            "heldBack": tips, "failed": failed, "notReached": left, "notRead": skipped, "linked": linked, "pruned": pruned,
            "last24h": {"items": int(last24["items"] or 0), "heldBack": int(last24["tips"] or 0), "outlets": int(last24["outlets"] or 0)},
            "requests": http.calls, "seconds": round(time.monotonic() - started, 1)}


async def check_group(store, http: Http, grp: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The Console's "Check now" for a media group: every source of the group in use is asked now (a resting one too; a switched-off one never)."""
    now = now or datetime.now(timezone.utc)
    rows = [r for r in await media_rows(store) if r["grp"] == grp]
    tried = []
    for r in rows:
        ok, outcome, detail = wire.readable(r)
        if not ok:
            tried.append({"id": r["id"], "outcome": outcome, "detail": detail})
            continue
        res = await read_source(store, http, r, now)
        tried.append({"id": res["id"], "outcome": res["outcome"], "detail": res["detail"]})
    await wire.link_pending(store, now=now, extractor="media", media=True)
    await wire.write_groups(store, {grp: tried}, now, label="media lane")
    await wire.new_generation(store)
    async with store.pool.acquire() as conn:
        g = await conn.fetchrow("SELECT serving, note FROM world_groups WHERE grp = $1", grp)
    answered = any(t["outcome"] in ("ok", "stale") for t in tried)
    return {"group": grp, "serving": g["serving"] if g else None, "answered": answered, "switched": False, "tried": tried,
            "note": g["note"] if g else ""}
