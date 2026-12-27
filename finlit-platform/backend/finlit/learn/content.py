"""Each published doc's stored form: {doc_id, title, eb, sub, meta, type, template, sections: [...]} per view, plus its "What changed" lines.

Doc text (task #723): the team's Learn pack v44 (pack.py), the analyst-written text of all 383 pages and both views, which replaces every earlier pack
and the six v1 samples in full. Each section is cleaned (sanitize.py), keeps the access the template gives its key (the pack's own access for the keys
a template does not list; the two never disagree, tests check it) and goes through the pre-publish checks in the loader.

A few sections are not stored as written, because what they show must be per member or per night (the rules task #640 set for its samples, now for
every doc):
  - For you (`you`) is always the live block from the member's own portfolio; the pack's placeholder is never stored (the pack's README, rule 4).
  - What changed (`changed`) is the live list of the doc's dated lines (doc_change rows, read from the pack's own lines), with "New" marks for the
    member; on the Indian economy hub it is the feed of every doc.
  - In a sector, industry or sub-industry Quick view, At a glance, Where it stands now and Sources read FinLit's nightly data (rework point 5), so the
    page, the hub and FinLit AI show one data date; Sources keeps the official sources the analyst listed. A macro map's At a glance and Sources do
    the same (the macro map block); its Where it stands now stays as written, since Sector Pulse has no macro-sector row.
  - The economic calendar's Coming up (`up`) and the economy hub's Next releases (`next`) are the live calendar, so a date that has passed never shows
    as coming.
A doc the pack has not written (none in v44) is built from its template with "being written" sections; nothing is invented in their place.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from . import pack, sanitize, templates, tree
from .tree import DATA

# Two docs the tests and the entry points name (acceptance check 8 runs with HDFC Bank and Bharat Electronics).
PSB = "A-B-financial-services--banks--private-sector-bank"
AD = "A-I-capital-goods--aerospace-defense"

# The economy directory's groups: the v44 preview's ECON list (frontend/index.html), the question each doc answers. All 41 economy docs, each once, plus the repo's concept docs (B42 onwards).
ECON_GROUPS = [
    ("RBI and rates", ["B03", "B04", "B42", "B43"]), ("Inflation", ["B05", "B06", "B48", "B63", "B69"]),
    ("Growth and activity", ["B07", "B08", "B09", "B10", "B11", "B35"]),
    ("Spending and demand", ["B19", "B21", "B22", "B20", "B23", "B64"]),
    ("Money flows", ["B24", "B25", "B41", "B31", "B32"]),
    ("Trade and the rupee", ["B12", "B33", "B13", "B14", "B51", "B65", "B66", "B87"]),
    ("Government", ["B18", "B17", "B36", "B37", "B38", "B81"]), ("Banks and jobs", ["B15", "B16", "B49"]),
    ("World", ["B28", "B53", "B54", "B55", "B56", "B57", "B26", "B40", "B39", "B27", "B50", "B73", "B74", "B75", "B80", "B83"]),
    ("Whole market", ["B01", "B02", "B29", "B30", "B34", "B59", "B61", "B67", "B68", "B70", "B72", "B76", "B77", "B78", "B79", "B85", "B88", "B89", "B90", "B92"]),
    ("Rules for investors", ["B44", "B45", "B46", "B47", "B52", "B58", "B60", "B62", "B71", "B82", "B84", "B86", "B91", "B93", "B94"]),
]
GROUP_OF = {d: g for g, ids in ECON_GROUPS for d in ids}

# Sections whose catalog block reads FinLit's own data (live_blocks/catalog.json), by template: used for a doc the pack has not written.
LIVE: Dict[str, Dict[str, str]] = {
    "T1": {"glance": "t1_glance", "changed": "changes", "cos": "companies", "now": "now", "you": "for_you", "src": "sources"},
    "T1-M": {"glance": "macro_glance", "inside": "children", "src": "sources"},
    "T1-D": {"meth": "sources"},
    "T2": {"glance": "series_glance", "changed": "changes", "hist": "series_hist", "src": "sources"},
    "T3": {"glance": "policy_glance", "changed": "changes", "hist": "policy_hist", "src": "sources"},
    "T5": {"src": "sources"},
    "T6": {"tiles": "econ_tiles", "changed": "hub_feed", "next": "calendar", "src": "sources"},
    "T7": {"up": "calendar"},
    "T8": {"glance": "market_glance", "changed": "changes", "flows": "flows_detail", "src": "sources"},
    "T11": {"src": "sources"},
    "T13": {"changed": "changes", "src": "sources"},
}
# In a written doc's Quick view, the sections that are always the live block, whatever the pack holds (see the module note).
WRITTEN_LIVE = {"you": "for_you", "changed": "changes"}
WRITTEN_LIVE_BY_TEMPLATE = {"T6": {"changed": "hub_feed", "next": "calendar"}, "T7": {"up": "calendar"}}
WRITTEN_LIVE_A = {"sector": {"glance": "t1_glance", "now": "now", "src": "sources"}, "industry": {"glance": "t1_glance", "now": "now", "src": "sources"},
                  "sub": {"glance": "t1_glance", "now": "now", "src": "sources"}, "macro": {"glance": "macro_glance", "src": "sources"}}
FINLIT_DATA_LINE = re.compile(r"<li>(?:(?!</li>)[\s\S])*?\bFinLit (?:price|company|data|screener|index|Sector Pulse|Sector Rotation|own)(?:(?!</li>)[\s\S])*?</li>")

# The hub feed (importance 1, spec 11 step 5): the preview's FEED (unchanged in v44), by doc and day; the first line of that day in the doc's What changed.
FEED = {(AD, "8 Dec"), (PSB, "8 Dec"), ("B03", "4 Dec"), ("B33", "4 Dec"), ("B33", "25 Nov"), (AD, "19 Nov"), ("B12", "13 Nov"), ("B05", "12 Nov")}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
CONTENT_YEAR = 2026          # the pack's lines are dated "8 Dec": the pack is dated 13-14 Dec 2026


def published_slugs() -> Dict[str, str]:
    """Every address a doc link may point to now (published docs), with a single-child sub-industry's own address -> its industry page."""
    return _published_slugs()


@lru_cache(maxsize=1)
def _published_slugs() -> Dict[str, str]:
    return {d["slug"]: d["canonical"] or d["slug"] for d in tree.phase1()}


def link_for(path: str) -> Optional[str]:
    return published_slugs().get((path or "").split("?")[0].rstrip("/"))


def go_for(_key: str) -> Optional[str]:
    return None                         # the v1 preview's page keys (data-go) are not used by the v44 docs, which link plainly


def clean(h: str) -> str:
    """The pack's HTML made safe (sanitize.clean), without the sentences that talk about its preview (sanitize.drop_preview, rework point 1)."""
    return sanitize.drop_preview(sanitize.clean(h or "", link_for, go_for))


def day_of(text: str) -> Optional[date]:
    m = re.match(r"^\s*(\d{1,2}) (\w{3})(?: (\d{4}))?", text or "")
    if not m or m.group(2) not in MONTHS:
        return None
    return date(int(m.group(3) or CONTENT_YEAR), MONTHS.index(m.group(2)) + 1, int(m.group(1)))


def _template(d: Dict[str, Any], view: str) -> str:
    if view == "full":
        return "T1-D"
    if d["family"] == "A" and pack.has(d["doc_id"], "quick"):
        return "T1"                     # the pack writes every tree Quick view, macro maps included, as the T1 Quick view
    return d["template"]


def change_lines_of(raw: Optional[Dict[str, Any]], doc_id: str) -> List[Dict[str, Any]]:
    """The dated lines of a written doc's What changed section (newest first, as written), each with its own source link."""
    s = next((x for x in (raw or {}).get("sections") or [] if x["key"] == "changed"), None)
    if not s:
        return []
    out = []
    seen_dates = set()
    for li in re.findall(r"<li>([\s\S]*?)</li>", s.get("body_html") or ""):
        t = re.search(r"<time>([\s\S]*?)</time>", li)
        when = day_of(sanitize.plain(re.sub(r'<span class="k[hd]-new">[\s\S]*?</span>', "", t.group(1)))) if t else None
        body = re.sub(r"<time>[\s\S]*?</time>", "", li)
        body = re.sub(r"^\s*<span>([\s\S]*)</span>\s*$", r"\1", body)
        if not when:
            continue
        label = f"{when.day} {MONTHS[when.month - 1]}"
        first_of_day = label not in seen_dates
        seen_dates.add(label)
        links = re.findall(r'href="(https?://[^"]+)"', body)
        out.append({"happened_on": when, "text_html": clean(body), "kind": "release", "importance": 1 if ((doc_id, label) in FEED and first_of_day) else 2,
                    "source": {"url": links[0]} if links else {"doc": doc_id}})
    return out


def line_key(doc_id: str, when: date, text_html: str) -> str:
    return hashlib.sha1(f"{doc_id}|{when.isoformat()}|{sanitize.plain(text_html)}".encode(), usedforsecurity=False).hexdigest()[:20]


# A dated "What changed" line found wrong and rewritten in the pack: doc_change keeps a line by a hash of its text (line_key), so the rewritten
# line is added as a new row and the old one would stay on the page and in the hub feed. Each line here is held at the next sync (loader._write),
# never deleted (the row and its text stay for the record), with why. Name a line here only with its correction already in the pack.
RETIRED_LINES: Dict[Tuple[str, str], str] = {
    # B41: "Solution-oriented schemes (children's and retirement) stopped taking new money and are to merge with similar schemes; life cycle funds
    # replace them." SEBI's Master Circular of 20 Mar 2026 (in force 1 Apr 2026, Annexure 1B, life cycle funds para 5) replaced that rule; the
    # pack's line now gives both rules with their dates (coordinator and KC-1, 24 Dec 2026)
    ("B41", "f9a855343971837eb0f2"): "replaced by the 20 Mar 2026 master circular's rule on children's and retirement funds",
    # B25: "Gold ETFs drew ... the industry overall saw a net outflow of ₹4,093 Cr." AMFI's November 2026 report prints a Grand Total of -4,178.72
    # crore; the pack's figure left out the close-ended ELSS row (net -86.01). The pack's line now says ₹4,179 Cr (data/pack_errata.json;
    # coordinator and KC-1, 24 Dec 2026)
    ("B25", "6e265f8f45d04e4407dd"): "replaced by AMFI's Grand Total for November 2026, a net outflow of Rs 4,179 Cr (the close-ended ELSS row was left out)",
    # L&T, 27 Oct: "orders Rs 1.48 lakh Cr (+28%), 60% international; ..." in the three construction pages. Its Outcome of Board Meeting of 27 Oct
    # 2026 (page 4) gives 63% for the quarter (Rs 92,375 of Rs 147,665 crore); 60% is the half-year's share. The pack's lines now say 63%
    # (data/pack_errata.json; coordinator, 27 Dec 2026, task #909)
    ("A-B-construction--construction--civil-construction", "1565345344c34c6029a4"): "replaced by L&T's quarterly international order share, 63% (60% was the half-year's)",
    ("A-I-construction--construction", "b89e3d0604466a7201dc"): "replaced by L&T's quarterly international order share, 63% (60% was the half-year's)",
    ("A-S-construction", "b95f055e2ac4b201c80e"): "replaced by L&T's quarterly international order share, 63% (60% was the half-year's)",
}


def all_changes() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for doc_id, view in every_view():
        if view != "quick":
            continue
        for c in change_lines_of(pack.doc(doc_id, "quick"), doc_id):
            rows.append({**c, "doc_id": doc_id})
    for r in rows:
        r["line_key"] = line_key(r["doc_id"], r["happened_on"], r["text_html"])
    return [r for r in rows if (r["doc_id"], r["line_key"]) not in RETIRED_LINES]


def eyebrow(d: Dict[str, Any], view: str) -> str:
    raw = head(d["doc_id"], view)
    if raw.get("eb"):
        return raw["eb"]
    lv = {"macro": "Macro-sector map", "sector": "Sector", "industry": "Industry", "sub": "Sub-industry"}.get(d["level"])
    if d["family"] == "A":
        return lv + ("" if d["level"] in ("macro", "sector") else (" · Full report" if view == "full" else " · Quick view"))
    if d["family"] == "C":
        return "Indices"
    if d["family"] == "D":
        return "Tool guide" + (f" · {d['group']}" if d.get("group") else "")
    return "Economy · " + GROUP_OF.get(d["doc_id"], "Indian economy")


@lru_cache(maxsize=1024)
def head(doc_id: str, view: str = "quick") -> Dict[str, Any]:
    """A written doc's page head (title, eyebrow, subtitle, meta line, type, as-of date, FinLit AI questions), without its sections: what each request
    needs besides the stored sections. {} for a doc the pack has not written."""
    raw = pack.doc(doc_id, view)
    if not raw:
        return {}
    d = tree.by_id().get(doc_id) or {}
    meta = clean(raw.get("meta") or "")
    return {"title": raw.get("title"), "eb": raw.get("eb"), "sub": raw.get("sub"),
            # a tree doc's own meta line dates its text to the pack's day, while its data sections read the nightly data (rework point 5): the page's
            # meta row carries that one data date instead
            "meta": None if d.get("family") == "A" or sanitize.sample_marks(meta) else (meta or None),
            "type": raw.get("type") or None, "as_of": raw.get("as_of"), "reviewed": raw.get("reviewed"),
            "questions": [q for q in raw.get("questions") or [] if isinstance(q, str)][:3], "template": _template(d, view) if d else None}


def _template_doc(d: Dict[str, Any], view: str) -> Dict[str, Any]:
    tpl = "T1-D" if view == "full" else d["template"]
    extras = ""
    if view == "full":
        extras = "banks" if (d.get("industry") == "Banks") else "order_driven" if d.get("order_driven") else ""
    secs = []
    live = LIVE.get(tpl, {})
    for s in templates.sections(tpl, order_driven=bool(d.get("order_driven")), extras=extras):
        sec = {"key": s["key"], "title": s["title"], "short": None, "access": s["access"], "layer": s["layer"], "lead": "", "body_html": "",
               "blocks": [], "lenses": [], "words": s.get("words") or 0}
        if s["key"] in live:
            sec["live"] = live[s["key"]]
        else:
            sec["writing"] = True
        secs.append(sec)
    return {"doc_id": d["doc_id"], "title": d["name"], "eb": eyebrow(d, view), "sub": None, "meta": None, "type": view if d.get("full_report") else None,
            "template": tpl, "sections": secs}


def access_of(tpl: str, key: str, given: str) -> str:
    """The template's access for a key it lists (core sections and the industry extras), else the pack's own ('free' or 'paid')."""
    t = templates.all_templates().get(tpl) or {}
    for s in t.get("sections", []) + [x for v in t.get("extras", {}).values() for x in v]:
        if s["key"] == key:
            return s["access"]
    return given if given in ("free", "paid") else "paid"       # an unknown access is never opened wider than Gold


def live_map(d: Dict[str, Any], tpl: str, view: str) -> Dict[str, str]:
    if view != "quick":
        return {}
    out = dict(WRITTEN_LIVE)
    out.update(WRITTEN_LIVE_BY_TEMPLATE.get(d["template"], {}))
    if d["family"] == "A":
        out.update(WRITTEN_LIVE_A.get(d["level"], {}))
    return out


def _written_doc(raw: Dict[str, Any], d: Dict[str, Any], view: str) -> Dict[str, Any]:
    tpl = _template(d, view)
    words = {s["key"]: s.get("words") or 0 for s in templates.all_templates()[tpl]["sections"]}
    live = live_map(d, tpl, view)
    secs = []
    for s in raw["sections"]:
        sec = {"key": s["key"], "title": s["title"], "short": s.get("short"), "access": access_of(tpl, s["key"], s.get("access")),
               "layer": s.get("layer") if s.get("layer") in ("primer", "quarterly", "live", "event") else None,
               "lead": clean(s.get("lead") or ""), "body_html": clean(s.get("body_html") or ""),
               "blocks": [{"id": b["id"], "title": b["title"], "access": b["access"], "html": clean(b.get("html") or "")} for b in s.get("blocks") or []],
               "lenses": list(s.get("lenses") or []), "words": words.get(s["key"], s.get("words") or 0)}
        kind = live.get(s["key"])
        if kind:
            sec["live"] = kind
            if s["key"] == "src":
                sec["body_html"] = FINLIT_DATA_LINE.sub("", sec["body_html"])      # official sources stay; FinLit's own data rows come from the block
            else:
                # never a placeholder or another member's data (you), never frozen lines (changed: doc_change rows), never frozen tiles or dates; the
                # one-line answer is written from the data (live.lead_for)
                sec["lead"], sec["body_html"], sec["blocks"] = "", "", []
        secs.append(sec)
    h = head(d["doc_id"], view)
    return {"doc_id": d["doc_id"], "title": raw.get("title") or d["name"], "eb": raw.get("eb") or eyebrow(d, view), "sub": raw.get("sub"),
            "meta": h.get("meta"), "type": raw.get("type") or None, "template": tpl, "sections": secs, "pack": pack.version()}


def stored(doc_id: str, view: str = "quick") -> Optional[Dict[str, Any]]:
    """The stored form of one published doc and view, before checks and live blocks (a new dict on every call: the loader marks held sections)."""
    d = tree.by_id().get(doc_id)
    if not d or d.get("phase") != 1:
        return None
    if view == "full" and not d.get("full_report"):
        return None
    raw = pack.doc(doc_id, view)
    return _written_doc(raw, d, view) if raw else _template_doc(d, view)


@lru_cache(maxsize=None)
def written(doc_id: str) -> bool:
    """Whether a doc's own text is loaded: the pack has its Quick view with written words (task #640 rework point 3 showed an unwritten doc as
    "Coming"; in v44 every page is written)."""
    d = tree.by_id().get(doc_id)
    if d and d.get("canonical"):
        d = tree.by_slug().get(d["canonical"])
    raw = pack.doc(d["doc_id"], "quick") if d else None
    return bool(raw and any(sanitize.plain(s.get("body_html") or "") for s in raw.get("sections") or []))


def every_view() -> List[Tuple[str, str]]:
    out = []
    for d in tree.phase1():
        if d.get("canonical"):
            continue                       # its page is the industry's
        out.append((d["doc_id"], "quick"))
        if d.get("full_report"):
            out.append((d["doc_id"], "full"))
    return out


def content_hash() -> str:
    """Changes when any data file changes (the pack file included): the loader then writes the docs again (a new section version)."""
    h = hashlib.sha1(usedforsecurity=False)
    for p in sorted(DATA.rglob("*")):
        if p.is_file():
            h.update(p.name.encode())
            h.update(p.read_bytes())
    h.update(b"v3")                    # v3: task #723, every doc from the Learn pack v44 (the code that shapes the stored sections changed)
    h.update(b"v4")                    # v4: a glossary term's suffix or comma stays on the word in the stored pieces (sanitize.glue), so they are written again
    h.update(b"v5")                    # v5: a piece's heading is stored as a reader sees it, "BEL's" not "BEL&#x27;s" (chunker._heading), so the pieces are written again
    h.update(pack.overlay_digest().encode())   # task #862: the published pipeline reports laid over the seed (empty: the hash is unchanged)
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ a meta line's "Next release" once it has passed
# The coordinator, 26 Dec 2026: a doc's meta line says "Next release <date>" as its text was written; once that day has passed in India the line reads
# "Release was due <date>" instead. Nothing is removed and no date is guessed: a later date is printed only when FinLit's own release calendar holds
# one for exactly the same series (live.RELEASES names each series' doc). Applied where the page is served (api.doc_payload), so the Learn page,
# the crawler copy (seo.render_learn_doc) and FinLit AI's doc reader all carry it, on the day, without a new pack or deploy.
IST_OFFSET_S = 5 * 3600 + 30 * 60
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MON = r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_NEXT = re.compile(r"<span>Next release <b>(.*?)</b>(.*?)</span>", re.S)
_DAY = re.compile(r"(?<![\w-])(\d{1,2})\s+" + _MON + r"\b\.?(?:\s+(\d{4}))?", re.I)
_PART = re.compile(r"\b(early|mid|late|end)[-\s]+" + _MON + r"\b(?:\s+(\d{4}))?", re.I)
_MONTH_YEAR = re.compile(r"(?<![\w-])" + _MON + r"\b\.?\s+(\d{4})\b", re.I)
_RELEASED = re.compile(r"released\s+(?:<b>)?(\d{1,2})\s+" + _MON + r"\b\.?\s+(\d{4})", re.I)
# "Around 21 Dec": counted as past only once its latest possible day has passed, taken as five days after the day named (a working week)
AROUND_DAYS = 5
_PART_DAY = {"early": 10, "mid": 20}


def today_ist(now: Optional["datetime"] = None) -> date:
    """Today's date in India (UTC+5:30), whatever the server's clock zone."""
    from datetime import datetime, timedelta, timezone
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return (now.astimezone(timezone.utc) + timedelta(seconds=IST_OFFSET_S)).date()


def _month(name: str) -> int:
    return _MONTHS.index(name[:3].lower()) + 1


def _last_day(y: int, m: int) -> int:
    from calendar import monthrange
    return monthrange(y, m)[1]


def release_latest_day(phrase: str, meta: str = "") -> Optional[date]:
    """The latest day a "Next release" phrase can mean: "Fri 18 Dec 2026" that day; "Around 21 Dec 2026" five days on; "mid-January 2027" the 20th,
    "early-" the 10th, "late-" or "end-" the month's last day; a month alone ("Jan 2027", the last of "Jan–Feb 2027") its last day, five days on
    after "about". A phrase without a year takes the year of the meta line's own "released <date>", or the
    next year for a month before it. None when the phrase holds no such date (a data period such as "November 2026 data" alone is not read)."""
    text = re.sub(r"<[^>]+>", " ", phrase)
    seen = _RELEASED.search(meta or "")
    base = (int(seen.group(3)), _month(seen.group(2))) if seen else None

    def year(y: Optional[str], m: int) -> Optional[int]:
        if y:
            return int(y)
        if not base:
            return None
        return base[0] + (1 if m < base[1] else 0)

    hit = _DAY.search(text)
    if hit:
        m = _month(hit.group(2))
        y = year(hit.group(3), m)
        if y is None or not 1 <= int(hit.group(1)) <= _last_day(y, m):
            return None
        day = date(y, m, int(hit.group(1)))
        if re.search(r"\b(?:around|about|approx(?:imately)?\.?)\s*$", text[:hit.start()], re.I):
            day = date.fromordinal(day.toordinal() + AROUND_DAYS)
        return day
    hit = _PART.search(text)
    if hit:
        m = _month(hit.group(2))
        y = year(hit.group(3), m)
        if y is None:
            return None
        return date(y, m, _PART_DAY.get(hit.group(1).lower()) or _last_day(y, m))
    hits = list(_MONTH_YEAR.finditer(text))
    if hits:
        hit = hits[-1]
        y, m = int(hit.group(2)), _month(hit.group(1))
        day = date(y, m, _last_day(y, m))
        if re.search(r"\b(?:around|about|approx(?:imately)?\.?)\s*$", text[:hit.start()], re.I):
            day = date.fromordinal(day.toordinal() + AROUND_DAYS)
        return day
    return None


def release_series(doc_id: str) -> Optional[str]:
    """The release series FinLit's calendar keeps for exactly this doc (live.RELEASES), else None: matched by the declared doc, never by topic."""
    from . import live
    return next((key for key, _code, _name, _pub, _day, _off, _lag, doc in live.RELEASES if doc == doc_id), None)


def dated_meta(meta: Optional[str], today: date, later: Optional[date] = None) -> Optional[str]:
    """`meta` with its "Next release" line as of `today` (India): unchanged while the release is still ahead or its date cannot be read; once its
    latest possible day has passed, "Release was due <date>", or "Next release <later>" from FinLit's release calendar when `later` (a calendar day
    for the same series, after today) is given."""
    if not meta:
        return meta

    def one(m: "re.Match") -> str:
        last = release_latest_day(m.group(1) + m.group(2), meta)
        if last is None or last >= today:
            return m.group(0)
        if later and later >= today:
            return f"<span>Next release <b>{later.strftime('%a')} {later.day} {later.strftime('%b %Y')}</b> (FinLit's release calendar)</span>"
        return f"<span>Release was due <b>{m.group(1)}</b>{m.group(2)}</span>"
    return _NEXT.sub(one, meta)


def meta_is_past(meta: Optional[str], today: date) -> bool:
    """True when the meta line's "Next release" day has passed (a calendar lookup is worth making)."""
    return bool(meta) and dated_meta(meta, today) != meta


# ------------------------------------------------------------------------------------------------ a piece's look-ahead sentence once its day has passed
# The coordinator, 26 Dec 2026: a reply saying "November CPI comes out on Monday 14 December 2026" on 27 December is simply wrong. At search time, in the
# pieces FinLit AI reads (api._pieces and /pieces), a sentence that looks ahead and names a full date (day, month and year) that has passed in India
# gets PASSED_NOTE right after that date, so "that date" is never in doubt when a sentence names two. A past-tense sentence is never touched, nor a
# date without a year, nor anything else in the piece.
PASSED_NOTE = " (written before that date; it has now passed)"
_AHEAD = re.compile(r"\b(?:comes? out|comes? on|comes? around|is due|are due|falls? due|due (?:on|around|by)|will be (?:released|published|out|announced|held)|"
                    r"next (?:release|meeting|print|bulletin|data|reading|policy decision)|scheduled for|(?:is|are) expected on|follows? on)\b|\bNext:", re.I)
# a date belongs to the look-ahead only when a cue stands before it in the same clause (no ";", "(" or ")" between) with no past-tense verb after
# the cue (nor "was due" / "were due", nor "of", "since", "after" or "from" just before the date): "results are due by 14 Feb 2027, core data
# around 21 Dec 2026" is marked; "read on 21 Dec 2026", "NTPC said on 31 Oct 2026", "the November figure was due on 14 Dec 2026" are not
_PAST = re.compile(r"\b(?:said|noted|read|released|issued|held|completed|was|were|listed|raised|announced|published|came|reported|began|started|after|since)\b", re.I)
_FULL_DAY = re.compile(r"(?<![\w-])(\d{1,2})\s+" + _MON + r"\b\.?,?\s+(\d{4})\b"
                       r"(?:(?:,\s*|\s+at\s+)(?:\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)|\d{1,2}\s+noon|noon|midnight)\b)?", re.I)
_SENTENCE = re.compile(r"[^.!?]*(?:[.!?]+(?=\s|$)|$)")


def _full_day(m: "re.Match") -> Optional[date]:
    try:
        return date(int(m.group(3)), _month(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


_NO_YEAR = re.compile(r"(?<![\w-])(\d{1,2})\s+" + _MON + r"\b(?!\.?,?\s+\d{4}\b)"
                      r"(?:(?:,\s*|\s+at\s+)(?:\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)|\d{1,2}\s+noon|noon|midnight)\b)?", re.I)
_WEEKDAY = re.compile(r"\b(Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*\.?,?\s*$", re.I)
_NEXT_COLON = re.compile(r"\bNext(?:\s+(?:release|meeting|print|bulletin|data|reading|policy decision))?\s*$", re.I)
NO_YEAR_DAYS = 60     # a date without a year is read as the first such day on or after the piece's as-of date, at most this many days later


def _clause(before: str) -> str:
    """The clause a date stands in: the text after the last ";", "(", ")" or ":" before it, where a colon straight after a "next ..." cue
    ("Next:", "Next release:", "Next meeting:") does not end the clause."""
    cut = 0
    for m in re.finditer(r"[;():]", before):
        if m.group(0) == ":" and _NEXT_COLON.search(before[:m.start()]):
            continue
        cut = m.end()
    return before[cut:]


def _no_year_day(m: "re.Match", before: str, as_of: Optional[date]) -> Optional[date]:
    """A date written without a year, placed by the piece's as-of date (the coordinator, 26 Dec 2026): the first such day on or after it, at
    most NO_YEAR_DAYS later; a weekday written before it must be that day's. None when any condition fails."""
    if as_of is None:
        return None
    mon, dd = _month(m.group(2)), int(m.group(1))
    for y in (as_of.year, as_of.year + 1):
        try:
            day = date(y, mon, dd)
        except ValueError:
            continue
        if day >= as_of:
            break
    else:
        return None
    if (day - as_of).days > NO_YEAR_DAYS:
        return None
    wd = _WEEKDAY.search(before)
    if wd and day.strftime("%a").lower() != wd.group(1)[:3].lower():
        return None
    return day


def mark_passed(text: str, today: date, as_of: Optional[date] = None) -> str:
    """`text` with a note after each date that has passed and that a look-ahead cue ("comes out", "is due", "next release" ...) governs in its own
    clause; unchanged otherwise. A full date gets PASSED_NOTE; a date without a year, placed by `as_of` (the piece's own date, _no_year_day), gets
    the note with the year it was read as. "Around <date>" passes five days on, as in the meta line."""
    if not text or not _AHEAD.search(text):
        return text
    out = []
    for s in _SENTENCE.finditer(text):
        part = s.group(0)
        if not part or not _AHEAD.search(part):
            out.append(part)
            continue
        found = [(m, _full_day(m), None) for m in _FULL_DAY.finditer(part)]
        found += [(m, _no_year_day(m, part[:m.start()], as_of), "y") for m in _NO_YEAR.finditer(part)]
        bits, at = [], 0
        for m, day, placed in sorted(found, key=lambda x: x[0].start()):
            if day is None or m.start() < at:
                continue
            shown = day
            if re.search(r"\b(?:around|about|approx(?:imately)?\.?)\s*(?:\w{3}\s+)?$", part[:m.start()], re.I):
                day = date.fromordinal(day.toordinal() + AROUND_DAYS)
            clause = _clause(part[:m.start()])
            cues = list(_AHEAD.finditer(clause))
            if not cues or _PAST.search(clause[cues[-1].end():]) or re.search(r"\b(?:was|were|had been)\s+$", clause[:cues[-1].start()], re.I):
                continue
            if re.search(r"\b(?:of|since|after|from)\s+(?:[A-Z][a-z]{2,8}\s+)?$", clause):   # "the excise duty of 1 Feb 2026": a reference date
                continue
            if re.search(r"\bbetween\b", clause) or re.search(r"\d\s*(?:and|to|–|-)\s*$", clause):      # a range ("between 20 and 22 Dec", "3–5 Feb"): left as written
                continue
            note = PASSED_NOTE if not placed else f" (written before that date, {shown.day} {shown.strftime('%b %Y')}; it has now passed)"
            if day < today and not part[m.end():].startswith(" (written before that date"):
                bits += [part[at:m.end()], note]
                at = m.end()
        out.append("".join(bits) + part[at:])
    return "".join(out)


def mark_passed_pieces(pieces: List[Dict[str, Any]], today: Optional[date] = None) -> List[Dict[str, Any]]:
    """FinLit AI's search results with mark_passed applied to each piece's text, a date without a year placed by the day the doc's text was written
    (written_on); its table rows are not sentences and are left as they are."""
    today = today or today_ist()
    for p in pieces or []:
        if isinstance(p.get("text"), str):
            p["text"] = mark_passed(p["text"], today, written_on(p.get("doc_id"), p.get("view")))
    return pieces


def written_on(doc_id: Optional[str], view: Optional[str]) -> Optional[date]:
    """The day a doc's text was written: its pack view's own as-of date. Not the piece's stored as_of, which is the nightly data date the loader
    stamps on every write (loader.stamp_of) and so moves forward each night; a date without a year is placed by the text's own day."""
    if not doc_id:
        return None
    raw = (head(doc_id, view or "quick") or {}).get("as_of")
    try:
        return date.fromisoformat(str(raw)[:10]) if raw else None
    except ValueError:
        return None
