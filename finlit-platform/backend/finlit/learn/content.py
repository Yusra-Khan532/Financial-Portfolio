"""Each Phase 1 doc's stored form: {doc_id, title, eb, sub, meta, type, sections: [...]} per view, plus its "What changed" lines.

Doc text: the pack's six sample docs are used as given (data/samples/*.stored.json, cleaned by sanitize.py). Every other Phase 1 doc takes its
structure from its template (data/templates.json). A section whose catalog block reads FinLit's own data is filled when the page is asked for
(live.py, marked `live`); a section with no text yet is `writing`: the page says it is being written, and nothing is invented in its place.
"""
from __future__ import annotations

import hashlib
import re
from datetime import date
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from .. import jsonx
from . import sanitize, templates, tree
from .tree import DATA

# The sample docs and where they live (their own ids, A-IN050102002 / A-IN070201, were the NSE codes; FinLit's ids come from the address).
PSB = "A-B-financial-services--banks--private-sector-bank"
AD = "A-I-capital-goods--aerospace-defense"
SAMPLES: Dict[str, Tuple[str, str]] = {"bank": (PSB, "quick"), "bankf": (PSB, "full"), "cpi": ("B05", "quick"), "ad": (AD, "quick"),
                                       "adf": (AD, "full"), "trade": ("B33", "quick")}

# The economy directory's groups (the hub preview's ECON list, the team's words): the question each doc answers.
ECON_GROUPS = [
    ("RBI and rates", ["B03", "B04"]), ("Inflation", ["B05", "B06"]),
    ("Growth and activity", ["B07", "B08", "B09", "B10", "B11", "B35"]),
    ("Spending and demand", ["B19", "B21", "B22", "B20", "B23"]),
    ("Money flows", ["B24", "B25", "B31", "B32"]),
    ("Trade and the rupee", ["B12", "B33", "B13", "B14"]),
    ("Government", ["B18", "B17"]), ("Banks and jobs", ["B15", "B16"]),
    ("World", ["B28", "B26", "B27"]),
    ("Whole market", ["B01", "B02", "B29", "B30", "B34"]),
]
GROUP_OF = {d: g for g, ids in ECON_GROUPS for d in ids}

# Sections whose catalog block reads FinLit's own data (live_blocks/catalog.json), by template: filled per request by live.py.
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
# In the sample docs, these sections are always the live block, whatever the sample holds: For you shows the member's own data (spec 6.9, never a
# sample), What changed is the doc_change rows with "New" marks (spec 6.8).
SAMPLE_LIVE = {"you": "for_you", "changed": "changes"}
# Task #640 rework (point 5): in a sector-family sample (T1), the sections that show FinLit's own nightly data read it on every request, like any other
# T1 doc, so their figures and dates move with the nightly data instead of staying at the day the sample was written (its tiles said "9 Dec close"
# while the page said 8 Dec and the hub 11 Dec). At a glance and Where it stands now are the live blocks alone (the sample's frozen tiles and its
# Platinum sample blocks are not kept); Sources and dates keeps the official sources the analyst listed and takes FinLit's own data rows, with their
# nightly date, from the live block (the sample's own "FinLit price ... data, 9 Dec 2026 close" line is dropped).
SAMPLE_LIVE_T1 = {"glance": "t1_glance", "now": "now", "src": "sources"}
FINLIT_DATA_LINE = re.compile(r"<li>(?:(?!</li>)[\s\S])*?\bFinLit (?:price|company pages)(?:(?!</li>)[\s\S])*?</li>")

# The hub feed (importance 1, spec 11 step 5): the preview's FEED, by sample doc and date; and two lines for docs that have no sample, in the
# preview's own words with the official source the samples give for the same fact.
FEED = {("ad", "8 Dec"), ("bank", "8 Dec"), ("trade", "4 Dec"), ("trade", "25 Nov"), ("ad", "19 Nov"), ("cpi", "12 Nov")}
EXTRA_CHANGES = [
    ("B03", "2026-12-04", 'Repo rate raised by 0.50 point to <b>6.00%</b>, by a 5–1 vote. <a class="kd-lk2" href="https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116">RBI resolution</a>',
     "policy", 1, {"publisher": "RBI", "url": "https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=64116"}),
    ("B12", "2026-11-13", 'Goods exports hit a record <b>$49.47 bn</b> in October; the goods deficit was $39.88 bn. <a class="kd-lk2" href="https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2335914">Ministry of Commerce</a>',
     "release", 1, {"publisher": "Ministry of Commerce", "url": "https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2335914"}),
]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
CONTENT_YEAR = 2026          # the samples' lines are dated "8 Dec": the pack is dated 11 Dec 2026


@lru_cache(maxsize=None)
def sample(key: str) -> Dict[str, Any]:
    return jsonx.loads((DATA / "samples" / f"{key}.stored.json").read_text(encoding="utf-8"))


def published_slugs() -> Dict[str, str]:
    """Every address a doc link may point to now (Phase 1 docs), with a single-child sub-industry's own address -> its industry page."""
    out = {}
    for d in tree.phase1():
        out[d["slug"]] = d["canonical"] or d["slug"]
    return out


def link_for(path: str) -> Optional[str]:
    return published_slugs().get((path or "").split("?")[0].rstrip("/"))


def go_for(key: str) -> Optional[str]:
    if key not in SAMPLES:
        return None
    doc_id, view = SAMPLES[key]
    d = tree.by_id()[doc_id]
    return d["slug"] + ("?view=full" if view == "full" else "")


def clean(h: str) -> str:
    """The pack's HTML made safe (sanitize.clean), without the sentences that talk about its preview (sanitize.drop_preview, rework point 1)."""
    return sanitize.drop_preview(sanitize.clean(h or "", link_for, go_for))


def day_of(text: str) -> Optional[date]:
    m = re.match(r"^\s*(\d{1,2}) (\w{3})(?: (\d{4}))?", text or "")
    if not m or m.group(2) not in MONTHS:
        return None
    return date(int(m.group(3) or CONTENT_YEAR), MONTHS.index(m.group(2)) + 1, int(m.group(1)))


def change_lines(key: str) -> List[Dict[str, Any]]:
    """The dated lines of a sample's What changed section (newest first, as written), each with its own source link."""
    s = next((x for x in sample(key)["sections"] if x["key"] == "changed"), None)
    if not s:
        return []
    out = []
    seen_dates = set()
    for li in re.findall(r"<li>([\s\S]*?)</li>", s.get("body_html") or ""):
        t = re.search(r"<time>([\s\S]*?)</time>", li)
        when = day_of(sanitize.plain(re.sub(r'<span class="kh-new">[\s\S]*?</span>', "", t.group(1)))) if t else None
        body = re.sub(r"<time>[\s\S]*?</time>", "", li)
        body = re.sub(r"^\s*<span>([\s\S]*)</span>\s*$", r"\1", body)
        if not when:
            continue
        label = f"{when.day} {MONTHS[when.month - 1]}"
        first_of_day = label not in seen_dates
        seen_dates.add(label)
        links = re.findall(r'href="(https?://[^"]+)"', body)
        out.append({"happened_on": when, "text_html": clean(body), "kind": "release", "importance": 1 if ((key, label) in FEED and first_of_day) else 2,
                    "source": {"url": links[0]} if links else {"doc": key}})
    return out


def line_key(doc_id: str, when: date, text_html: str) -> str:
    return hashlib.sha1(f"{doc_id}|{when.isoformat()}|{sanitize.plain(text_html)}".encode(), usedforsecurity=False).hexdigest()[:20]


def all_changes() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for key, (doc_id, view) in SAMPLES.items():
        if view != "quick":
            continue
        for c in change_lines(key):
            rows.append({**c, "doc_id": doc_id})
    for doc_id, day, text, kind, imp, src in EXTRA_CHANGES:
        rows.append({"doc_id": doc_id, "happened_on": date.fromisoformat(day), "text_html": clean(text), "kind": kind, "importance": imp, "source": src})
    for r in rows:
        r["line_key"] = line_key(r["doc_id"], r["happened_on"], r["text_html"])
    return rows


def eyebrow(d: Dict[str, Any], view: str) -> str:
    lv = {"macro": "Macro-sector map", "sector": "Sector", "industry": "Industry", "sub": "Sub-industry"}.get(d["level"])
    if d["family"] == "A":
        return lv + ("" if d["level"] in ("macro", "sector") else (" · Full report" if view == "full" else " · Quick view"))
    return "Economy · " + GROUP_OF.get(d["doc_id"], "Indian economy")


def _template_doc(d: Dict[str, Any], view: str) -> Dict[str, Any]:
    tpl = "T1-D" if view == "full" else d["template"]
    extras = ""
    if view == "full":
        extras = "banks" if (d.get("industry") == "Banks") else "order_driven" if d.get("order_driven") else ""
    secs = []
    live = LIVE.get(tpl, {})
    for s in templates.sections(tpl, order_driven=bool(d.get("order_driven")), extras=extras):
        title = s["title"]
        sec = {"key": s["key"], "title": title, "short": None, "access": s["access"], "layer": s["layer"], "lead": "", "body_html": "",
               "blocks": [], "lenses": [], "words": s.get("words") or 0}
        if s["key"] in live:
            sec["live"] = live[s["key"]]
        else:
            sec["writing"] = True
        secs.append(sec)
    return {"doc_id": d["doc_id"], "title": d["name"], "eb": eyebrow(d, view), "sub": None, "meta": None, "type": view if d.get("full_report") else None,
            "template": tpl, "sections": secs}


def _sample_doc(key: str, d: Dict[str, Any], view: str) -> Dict[str, Any]:
    raw = sample(key)
    tpl = "T1-D" if view == "full" else d["template"]
    words = {s["key"]: s.get("words") or 0 for s in templates.all_templates()[tpl]["sections"]}
    secs = []
    for s in raw["sections"]:
        sec = {"key": s["key"], "title": s["title"], "short": s.get("short"), "access": s["access"], "layer": None,
               "lead": clean(s.get("lead") or ""), "body_html": clean(s.get("body_html") or ""),
               "blocks": [{"id": b["id"], "title": b["title"], "access": b["access"], "html": clean(b.get("html") or "")} for b in s.get("blocks") or []],
               "lenses": list(s.get("lenses") or []), "words": words.get(s["key"], 0)}
        if view == "quick" and s["key"] in SAMPLE_LIVE:
            sec["live"] = SAMPLE_LIVE[s["key"]]
            if s["key"] == "you":
                sec["lead"], sec["body_html"], sec["blocks"] = "", "", []     # never a sample or another member's data
            else:
                sec["body_html"] = ""          # the lines are doc_change rows, with "New" marks for this member (the sample's marks were a preview)
        elif view == "quick" and tpl == "T1" and s["key"] in SAMPLE_LIVE_T1:
            sec["live"] = SAMPLE_LIVE_T1[s["key"]]
            if s["key"] == "src":
                sec["body_html"] = FINLIT_DATA_LINE.sub("", sec["body_html"])
            else:
                sec["lead"], sec["body_html"], sec["blocks"] = "", "", []     # the one-line answer is written from the nightly data (live.lead_for)
        secs.append(sec)
    meta = clean(raw.get("meta") or "")
    return {"doc_id": d["doc_id"], "title": raw.get("title") or d["name"], "eb": raw.get("eb") or eyebrow(d, view), "sub": raw.get("sub"),
            "meta": None if sanitize.sample_marks(meta) else meta, "type": raw.get("type") or None, "template": tpl, "sections": secs,
            "sample": key}


def stored(doc_id: str, view: str = "quick") -> Optional[Dict[str, Any]]:
    """The stored form of one Phase 1 doc and view, before checks and live blocks."""
    d = tree.by_id().get(doc_id)
    if not d or d.get("phase") != 1:
        return None
    if view == "full" and not d.get("full_report"):
        return None
    for key, (sid, sview) in SAMPLES.items():
        if sid == doc_id and sview == view:
            return _sample_doc(key, d, view)
    return _template_doc(d, view)


@lru_cache(maxsize=None)
def written(doc_id: str) -> bool:
    """Whether a doc's own text is loaded (rework point 3): at least one section of its Quick view holds written words, not only FinLit's live data
    and "being written" places. Only the six sample docs have text in this package, so of the 29 sector-family pages only Private Sector Bank and
    Aerospace & Defense are written; the others show on the hub as "Coming" until their text is loaded."""
    d = tree.by_id().get(doc_id)
    if d and d.get("canonical"):
        d = tree.by_slug().get(d["canonical"])
    built = stored(d["doc_id"], "quick") if d else None
    if not built:
        return False
    return any(not s.get("writing") and not s.get("live") and sanitize.plain(s.get("body_html") or "") for s in built["sections"])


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
    """Changes when any data file changes: the loader then writes the docs again (a new section version)."""
    h = hashlib.sha1(usedforsecurity=False)
    for p in sorted(DATA.rglob("*")):
        if p.is_file():
            h.update(p.name.encode())
            h.update(p.read_bytes())
    h.update(jsonx.dumps(tree.PILOT))
    h.update(jsonx.dumps(tree.PHASE1_ECONOMY))
    h.update(jsonx.dumps(EXTRA_CHANGES, default=str))
    h.update(b"v2")                    # v2: the rework of 11 Dec (preview sentences dropped, the sample's data sections read the nightly data)
    return h.hexdigest()[:16]
