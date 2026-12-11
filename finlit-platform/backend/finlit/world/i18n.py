"""Hindi for FinLit's own words on the Global Desk (Global Desk Part 21, docs/WORLD.md D128-D130, task #650).

What is translated: only text the FinLit team wrote. The world drivers' names and one-line descriptions (world/entity_data.py DRIVERS), Part 9's
channels, mechanisms, levels, effects, link strengths and driver families (world/channel_data.py, world/channels.py), the fixed lines of Part 10's
impact card (world/impact_api.py: its title, "No India link found" and why, the companies note, the caveats, the match labels) and the desk's own
labels (DESK below; the frontend's copy is lib/worldI18n.ts EN, equal character for character, tests/test_world_i18n_650.py).

What is never translated: headlines and every other third party's words, source and outlet names, company names, plan names, codes and every number.
A Hindi line keeps the digits of its English line exactly, in the same order, and the codes it carries (RBI, SEBI, GDP, LME ...).

Where the Hindi lives: the table `world_i18n` (migration 232), one row per key and language, seeded by hand by the FinLit team. `english()` is the
source of the keys; a key with no row in a language falls back to its English line, so a new driver or label shows in English until it is written.

The route (GET /api/world/i18n?lang=hi) is gated like the driver library (Part 9): the world_desk switch for members and visitors, administrators
always; 403 desk_closed otherwise, and the desk then stays in English. One Redis copy per language for 10 minutes.

Describes; never advises. Information only, not investment advice."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional

from fastapi import APIRouter, Request, Response

from .. import jsonx
from . import channel_data as CD
from . import channels as C
from . import entity_data as ED
from . import impact_api as IA

router = APIRouter(prefix="/api/world")

LANGS = ("en", "hi")
LANG_NAME = {"en": "English", "hi": "हिन्दी"}
CACHE_KEY = "world:i18n:v1:"
CACHE_S = 600
TABLE = "world_i18n"

# The desk's own labels (the workspace, its panels, the phone hub, the keys list). lib/worldI18n.ts EN is the same, character for character.
DESK: Dict[str, str] = {
    "desk.workspace": "Workspace",
    "desk.toolbar": "Workspace settings",
    "desk.density": "Density",
    "desk.comfortable": "Comfortable",
    "desk.compact": "Compact",
    "desk.language": "Language",
    "desk.langGroup": "Language of FinLit's own words",
    "desk.english": "English",
    "desk.hindi": "हिन्दी",
    "desk.theme": "Theme",
    "desk.dark": "Dark",
    "desk.light": "Light",
    "desk.keys": "Keyboard shortcuts",
    "desk.reset": "Reset the panel sizes",
    "desk.close": "Close",
    "desk.resize": "Drag, or use the arrow keys, to resize",
    "desk.langNote": ("Hindi covers FinLit's own words: driver names and descriptions, the impact card's fixed lines and the desk's labels. "
                      "Headlines, source names and numbers stay as published."),
    "panel.desk": "Desk",
    "panel.feed": "Stories",
    "panel.pane": "Reading pane",
    "panel.markets": "Markets",
    "panel.calendar": "Calendar",
    "panel.heat": "Sector heat",
    "panel.tone": "Coverage and tone",
    "panel.brief": "Brief",
    "panel.drivers": "Drivers",
    "panel.full": "Open the full page",
    "panel.loading": "Loading",
    "panel.error": "This panel could not be loaded. Please try again shortly.",
    "panel.closed": "Opens with the rest of the Global Desk.",
    "panel.signin": "Sign in to see this panel.",
    "panel.plan": "Part of the Gold and Platinum plans.",
    "panel.sections": "World hub sections",
    "feed.time": "Time (IST)",
    "feed.story": "Story",
    "feed.outlets": "Outlets",
    "feed.driver": "Driver",
    "feed.importance": "Importance",
    "feed.filters": "Filters",
    "feed.search": "Search stories",
    "feed.hint": "Choose a story to read it here: FinLit's one-line summary, every outlet's report with its link, and the story's timeline.",
    "keys.title": "Keyboard shortcuts",
    "keys.move": "Next and previous story",
    "keys.open": "Open the story",
    "keys.search": "Search the stories",
    "keys.markets": "Go to the markets",
    "keys.calendar": "Go to the calendar",
    "keys.desk": "Go to the stories",
    "keys.brief": "Go to the brief",
    "keys.filters": "Show or hide the filters",
    "keys.help": "Show this list",
    "keys.close": "Close the story or this list",
    "keys.typing": "Keys do nothing while the cursor is in a search or form box.",
    "keys.then": "then",
    "keys.or": "or",
    "cal.next": "Next releases (IST)",
    "cal.none": "No release rated medium or high for India in the next 7 days.",
    "heat.line": "Exposure map, not a forecast",
    "heat.none": "No driver reached an Indian sector in this window.",
    "heat.sectors": "sectors",
    "heat.stories": "stories",
    "tone.line": "Articles a day that GDELT counted, last 30 days",
    "brief.none": "No brief is stored yet.",
    "drivers.line": "The world drivers FinLit follows, and how each reaches India.",
    "markets.none": "No figures yet.",
}

# Hindi words that read as a call to act (Part 0's advice words in Hindi): an imperative to buy, sell, hold, avoid or accumulate, a target, "best",
# "should". A Hindi line FinLit writes never carries one (tests/test_world_i18n_650.py; the English lines run Part 16's checker).
HINDI_ADVICE = re.compile(r"खरीदें|ख़रीदें|बेचें|होल्ड करें|बने रहें|बचें|जमा करें|निवेश करें|लक्ष्य मूल्य|टारगेट|सर्वश्रेष्ठ|सबसे अच्छ|चाहिए|मल्टीबैगर|टॉप पिक")
# Codes kept as written in every language (institutions, series, exchanges, data sources).
CODES = re.compile(r"\b(?:RBI|SEBI|MoSPI|GDP|GVA|CPI|IMD|FPI|LNG|LME|MCX|OPEC\+?|USFDA|EU|CBAM|API|AI|IT|NSE|GDELT|IST|WTI|US|Fed)\b")
LOOSE = {"US", "EU", "Fed", "AI", "IT", "API"}   # may be written out in Hindi ("अमेरिकी", "यूरोपीय संघ")
DIGITS = re.compile(r"\d+(?:[.,]\d+)*")


def english() -> Dict[str, str]:
    """Every translatable key with its English line, from the modules that own the words (so the English can never drift from what is shown)."""
    out: Dict[str, str] = {}
    for d in ED.DRIVERS:
        out[f"driver.{d['code']}.name"] = d["name"]
        out[f"driver.{d['code']}.what"] = d["what"]
    for c in CD.CHANNELS:
        out[f"channel.{c['code']}.name"] = c["name"]
        out[f"channel.{c['code']}.line"] = c["line"]
    for code, name, _line in CD.MECHANISMS:
        out[f"mechanism.{code}"] = name
    for k, v in C.LEVEL_LABEL.items():
        out[f"level.{k}"] = v
    for k, v in C.EFFECT_LABEL.items():
        out[f"effect.{k}"] = v
    for k, v in C.EFFECT_LINE.items():
        out[f"effectLine.{k}"] = v
    for k, v in C.STRENGTH_LABEL.items():
        out[f"strength.{k}"] = v
    for k, v in C.FAMILY_LABEL.items():
        out[f"family.{k}"] = v
    for k, v in IA.STRENGTH.items():
        out[f"match.{k}"] = v
    out.update({
        "impact.title": IA.TITLE, "impact.noLink": IA.NO_LINK, "impact.noLinkWhy": IA.NO_LINK_WHY, "impact.pendingWhy": IA.PENDING_WHY,
        "impact.signIn": IA.SIGN_IN_NOTE, "impact.companies": IA.COMPANIES_NOTE, "impact.matched": "Matched because", "impact.why": "Why",
    })
    for i, c in enumerate(IA.CAVEATS):
        out[f"impact.caveat.{i + 1}"] = c
    out.update(DESK)
    return out


def norm_lang(lang: Optional[str]) -> str:
    v = (lang or "").strip().lower()
    return v if v in LANGS else "en"


def problems(key: str, en: str, text: str) -> List[str]:
    """What is wrong with one translated line: advice words, a number that differs from the English, a code that was translated."""
    out: List[str] = []
    m = HINDI_ADVICE.search(text)
    if m:
        out.append(f"reads as advice: {m.group(0)}")
    if DIGITS.findall(en) != DIGITS.findall(text):
        out.append("its numbers differ from the English line")
    if re.search(r"[०-९]", text):
        out.append("Devanagari digits: numbers are kept as written")
    missing = sorted(set(CODES.findall(en)) - set(CODES.findall(text)) - LOOSE)
    if missing:
        out.append(f"codes left out: {', '.join(missing)}")
    if not text.strip():
        out.append("empty")
    return out


def view(lang: str, rows: Mapping[str, str]) -> Dict[str, Any]:
    """The labels for one language: every key, translated where a row exists and its English line otherwise (named in `fallback`)."""
    en = english()
    lang = norm_lang(lang)
    labels: Dict[str, str] = {}
    fallback: List[str] = []
    for k, v in en.items():
        t = rows.get(k) if lang != "en" else None
        if t and t.strip():
            labels[k] = t
        else:
            labels[k] = v
            if lang != "en":
                fallback.append(k)
    return {"lang": lang, "name": LANG_NAME[lang], "labels": labels, "english": en, "fallback": fallback,
            "counts": {"keys": len(en), "translated": len(en) - len(fallback) if lang != "en" else len(en)},
            "note": DESK["desk.langNote"]}


async def rows_for(store, lang: str) -> Dict[str, str]:
    """The stored lines of one language (key -> text); an empty dict when the table is missing or unreadable (English then stands in)."""
    if norm_lang(lang) == "en":
        return {}
    try:
        async with store.pool.acquire() as conn:
            got = await conn.fetch(f"SELECT key, text FROM {TABLE} WHERE lang = $1", norm_lang(lang))   # nosec B608 - fixed table name
    except Exception:
        return {}
    return {r["key"]: r["text"] for r in got}


def t(labels: Mapping[str, str], key: str, default: str = "") -> str:
    """One label with its fallback (for server-side text built in a language)."""
    return labels.get(key) or english().get(key) or default


def check_all(lang_rows: Mapping[str, str], keys: Optional[Iterable[str]] = None) -> Dict[str, List[str]]:
    """Every stored line's problems, by key (an unknown key is a problem too)."""
    en = english()
    out: Dict[str, List[str]] = {}
    for k, v in lang_rows.items():
        if keys is not None and k not in keys:
            continue
        if k not in en:
            out[k] = ["no such key"]
            continue
        p = problems(k, en[k], v)
        if p:
            out[k] = p
    return out


@router.get("/i18n")
async def labels_route(request: Request, lang: str = "hi") -> Response:
    from .channels_api import _gate
    await _gate(request)
    lang = norm_lang(lang)
    store = request.app.state.store
    key = CACHE_KEY + lang
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        body = jsonx.dumps(view(lang, await rows_for(store, lang)))
        try:
            await store.redis.set(key, body, ex=CACHE_S)
        except Exception:   # nosec B110 - the copy is a convenience
            pass
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "private, max-age=600", "Vary": "Cookie"})
