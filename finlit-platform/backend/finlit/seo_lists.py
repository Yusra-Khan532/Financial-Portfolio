"""Task #921 (internal links, PR A): the lists a hub page shows people, in its server HTML too, so every page of the list is linked from its hub.

Measured 22 Dec 2026: /etfs, /superinvestors and /learn drew their lists only in the browser, so no page's HTML linked to any ETF or tracked investor,
nor to 370 of the 372 Learn docs. Each list here is the one on the page, under the same names and in the same groups:
  /etfs             every ETF of the page's table, under the table's Category (etf/List.tsx)
  /superinvestors   the investors FinLit's editors track, A to Z (superinvestors/TrackedNames.tsx)
  /glossary         its topics, each with its first terms (pages/Glossary.tsx); a term's page links the next terms of its topic (task #913)
  /learn/fno-academy   the lessons by module, and the practice tools (pages/FnoAcademy.tsx)
  /discover         its themes, A to Z, each to its own page (only the ones that may be indexed: seo.theme_indexed)
  /learn            the economy docs by the question they answer, the industries, the indices and the tool guides (learn/LearnHub.tsx)
A to Z inside a group, never by size or return: a list is not a ranking. A list that is not at hand is left out, and the page is served without it.
"""
from __future__ import annotations

import html
import logging
import time
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote

log = logging.getLogger(__name__)

KEEP_S = 600.0            # a finished list is kept this long in the process
PAGES = ("etfs", "superinvestors", "learn", "learn/fno-academy", "glossary", "discover")
TOPIC_TERMS = 5           # terms linked under each glossary topic: the hub stays short, and each term leads to the rest of its topic
UNCLASSIFIED = "Not classified"                                        # the word the ETF filter uses for a name that does not say its category
TRACKED_HEADING = "Tracked investors, A to Z"                         # the same words as superinvestors/trackedNames.ts (tests/test_internal_links_921.py)
TRACKED_LINE = "The investors FinLit's editors track. Each name opens the investor's page; the stocks and the year's changes on it are part of Gold."


def _e(s: Any) -> str:
    return html.escape(str(s), quote=True)


def _ul(items: Iterable[Tuple[str, str]], note: str = "") -> str:
    return "<ul>" + "".join(f'<li><a href="{_e(to)}">{_e(name)}</a>{note}</li>' for name, to in items) + "</ul>"


def etfs_html(rows: List[Dict[str, Any]]) -> str:
    """Every ETF under its category, as the page's table names them."""
    from . import etf
    by: Dict[str, List[Tuple[str, str]]] = {}
    for r in rows:
        sym = str(r.get("symbol") or "").upper()
        if sym:
            label = etf.CATEGORIES.get(r.get("category") or "", {}).get("label") or UNCLASSIFIED
            name = str(r.get("display_name") or sym)
            by.setdefault(label, []).append((name if name.upper() == sym else f"{name} ({sym})", f"/etfs/{quote(sym, safe='')}"))
    if not by:
        return ""
    labels = sorted(by, key=lambda x: (x == UNCLASSIFIED, x.lower()))
    return "<h2>ETFs listed, by category</h2>" + "".join(f"<h3>{_e(k)}</h3>" + _ul(sorted(by[k], key=lambda x: x[0].lower())) for k in labels)


def investors_html() -> str:
    from . import seo
    who = sorted(((i["name"], f"/superinvestors/{i['key']}") for i in seo._data_file("tracked_investors.json").get("investors", []) if i.get("key")),
                 key=lambda x: x[0].lower())
    return f"<h2>{_e(TRACKED_HEADING)}</h2><p>{_e(TRACKED_LINE)}</p>" + _ul(who) if who else ""


def learn_html() -> str:
    """The hub's docs from the doc list itself (no database): only a doc the hub links, at the address it links."""
    from .learn import content, tree
    from .learn.api import _hub_to
    docs = tree.doc_list()

    def link(d: Dict[str, Any]) -> str:
        to = _hub_to(d)
        return f'<a href="{_e(to)}">{_e(d["name"])}</a>' if to else _e(d["name"])

    def under(level: str, parent: str) -> List[Dict[str, Any]]:
        return [x for x in docs if x["level"] == level and x["parent_id"] == parent]

    out = ["<h2>Economy docs, by the question they answer</h2>"]
    for group, ids in content.ECON_GROUPS:
        out.append(f"<h3>{_e(group)}</h3><ul>" + "".join(f"<li>{link(tree.by_id()[i])}</li>" for i in ids) + "</ul>")
    out.append("<h2>Industries</h2>")
    for m in (x for x in docs if x["level"] == "macro"):
        out.append(f"<h3>{link(m)}</h3><ul>")
        for s in under("sector", m["doc_id"]):
            out.append(f"<li>{link(s)}<ul>")
            for i in under("industry", s["doc_id"]):
                subs = [b for b in under("sub", i["doc_id"]) if _hub_to(b) and _hub_to(b) != _hub_to(i)]     # a single-child sub-industry is its industry's doc
                out.append(f"<li>{link(i)}" + ("<ul>" + "".join(f"<li>{link(b)}</li>" for b in subs) + "</ul>" if subs else "") + "</li>")
            out.append("</ul></li>")
        out.append("</ul>")
    out.append("<h2>Market indices</h2>" + _ul((x["name"], _hub_to(x)) for x in docs if x["family"] == "C" and _hub_to(x)))
    areas: Dict[str, List[Tuple[str, str]]] = {}
    for x in docs:
        if x["family"] == "D" and _hub_to(x):
            areas.setdefault(x.get("group") or "Tools", []).append((x["name"], _hub_to(x)))    # type: ignore[arg-type]
    out.append("<h2>Tool guides</h2>" + "".join(f"<h3>{_e(g)}</h3>" + _ul(v) for g, v in areas.items()))
    return "".join(out)


def fno_html() -> str:
    """The Academy's modules with their lessons, numbered as on the page, then its practice tools."""
    from . import seo
    a, base = seo._data_file("fno_academy.json"), "/learn/fno-academy/"
    out = ["<h2>All lessons, by module</h2>"]
    for m in a.get("modules") or []:
        out.append(f"<h3>{_e(m['n'])}. {_e(m['title'])}</h3>" + _ul((f"{m['n']}.{i + 1} {x['title']}", base + x["id"]) for i, x in enumerate(m["lessons"])))
    return "".join(out) + "<h2>All practice tools</h2>" + _ul((t["title"], base + t["id"]) for t in a.get("tools") or [])


def glossary_html() -> str:
    from . import seo
    topics: Dict[str, List[Tuple[str, str]]] = {}
    for tid, t in seo.TERMS.items():
        if t.get("topic") and f"glossary/{tid}" not in seo.REDIRECTS:
            topics.setdefault(t["topic"], []).append((t["term"], f"/glossary/{tid}"))
    return "<h2>Topics</h2>" + "".join(f"<h3>{_e(k)} ({len(topics[k])} terms)</h3>" + _ul(sorted(topics[k], key=lambda x: x[0].lower())[:TOPIC_TERMS])
                                       for k in sorted(topics, key=str.lower))


def themes_html(pages: Dict[str, Dict[str, Any]]) -> str:
    """Discover's themes, A to Z, with how many companies have each as their main theme."""
    from . import seo
    mine = sorted(((t["label"], slug, t["n"]) for slug, t in pages.items() if seo.theme_indexed(t)), key=lambda x: x[0].lower())
    return "<h2>Themes, A to Z</h2><ul>" + "".join(f'<li><a href="/discover/themes/{_e(s)}">{_e(name)}</a> ({n} companies)</li>' for name, s, n in mine) + "</ul>" if mine else ""


async def of(app: Any, page: str) -> str:
    """The list of a hub page as HTML; "" for any other page, or when the list is not at hand. Never raises, never builds anything, and never asks the
    database for a list: the ETFs come from the copy the ETF pages hold (etf.held_rows)."""
    page = next((x for x in PAGES if x == page), "")      # this module's own word from here on, never the visitor's address (it is logged below)
    if not page:
        return ""
    kept: Dict[str, Tuple[float, str]] = getattr(app.state, "seo_lists", None) or {}
    at, text = kept.get(page, (float("-inf"), ""))
    if time.monotonic() - at < KEEP_S:
        return text
    try:
        if page == "etfs":
            from . import etf
            text = etfs_html(await etf.held_rows(app) or [])
        elif page == "superinvestors":
            text = investors_html()
        elif page == "discover":
            from .discovery.api import theme_pages
            text = themes_html(await theme_pages(app, build=False) or {})
        elif page == "glossary":
            text = glossary_html()
        elif page == "learn/fno-academy":
            text = fno_html()
        else:
            from . import p2a_flags
            from .learn.site import FLAG
            text = learn_html() if await p2a_flags.public_now(app.state.store, FLAG) else ""      # the switch off: each doc answers 404, so none is listed
    except Exception:
        log.warning("the list of /%s is not at hand; the page is served without it", page, exc_info=True)
        return ""
    if text:                                                           # an empty one is asked again: the copy may be there the next time
        app.state.seo_lists = {**kept, page: (time.monotonic(), text)}
    return text
