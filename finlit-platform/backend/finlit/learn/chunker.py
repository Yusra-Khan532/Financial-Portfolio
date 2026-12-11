"""FinLit AI: section chunks and question routing (spec section 10; the pack's reference/chunker.py, ported).

chunks(doc, as_of) -> one chunk per section with doc_id, section, access, as_of, sources, the one-line answer, prose without tables and table rows as
"label · value · date" lines, so the AI reads only the sections it needs and can cite them. route(question) -> (doc slugs, section keys) from the
synonyms, the company -> doc map and the question words.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

TABLE_ROW_LIMIT = 40


def _text(html: str) -> Tuple[str, List[str]]:
    """Prose without tables, plus tables as 'cell · cell · cell' lines, so numbers stay with their labels."""
    html = html or ""
    rows: List[str] = []
    for tbl in re.findall(r"<table[\s\S]*?</table>", html):
        head = [re.sub(r"<[^>]+>", " ", c).strip() for c in re.findall(r"<th[^>]*>([\s\S]*?)</th>", tbl)]
        if head:
            rows.append(" · ".join(" ".join(h.split()) for h in head))
        for tr in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", tbl)[:TABLE_ROW_LIMIT]:
            cells = [" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", tr)]
            if any(cells):
                rows.append(" · ".join(c for c in cells if c))
    prose = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", html)
    prose = " ".join(re.sub(r"<[^>]+>", " ", prose).split())
    return prose, rows


def chunks(doc: Dict[str, Any], as_of: str, sources_by_section: Optional[Dict[str, list]] = None) -> List[Dict[str, Any]]:
    out = []
    for i, s in enumerate(doc["sections"], 1):
        if s.get("held") or s.get("writing"):
            continue                                   # FinLit AI reads only what the page shows
        prose, rows = _text(s.get("body_html") or "")
        lead = " ".join(re.sub(r"<[^>]+>", " ", s.get("lead") or "").split())
        out.append({
            "chunk_id": f"{doc['doc_id']}#{s['key']}",
            "doc_id": doc["doc_id"], "doc_title": doc["title"], "section_no": i, "section_key": s["key"], "section_title": s["title"],
            "access": s["access"], "as_of": as_of, "sources": (sources_by_section or {}).get(s["key"], []),
            "answer_line": lead, "text": prose, "table_rows": rows,
            "tokens_est": (len(lead.split()) + len(prose.split()) + sum(len(r.split()) for r in rows)) * 4 // 3,
        })
    return out


# Plain words -> doc slugs (spec 7: "retail inflation" to CPI, "factory output" to IIP, "tariffs" to Trade policy). doc.synonyms (the pack's
# doc_list_non_tree.csv) are added by the loader; these are the reference's own.
SYNONYMS = {
    "/learn/economy/cpi-inflation": ["retail inflation", "cpi", "food inflation", "core inflation", "inflation"],
    "/learn/economy/rbi-monetary-policy": ["repo", "rbi", "mpc", "rate hike", "rate cut", "policy rate"],
    "/learn/economy/iip": ["factory output", "industrial production", "iip"],
    "/learn/economy/gdp-and-gva": ["gdp", "growth rate", "gva"],
    "/learn/economy/trade-policy-and-tariffs": ["tariff", "tariffs", "section 301", "trade deal", "fta", "anti-dumping", "safeguard duty"],
    "/learn/economy/trade": ["exports", "imports", "trade deficit"],
    "/learn/economy/fpi-and-dii-flows": ["fii", "fpi", "dii", "foreign investors", "foreign selling"],
    "/learn/economy/rupee-and-forex-reserves": ["rupee", "usd inr", "forex reserves"],
    "/learn/economy/union-budget": ["budget"],
}
SECTION_HINTS = [
    (r"\b(what changed|latest|this month|this week|now)\b", ["changed", "glance", "now"]),
    (r"\b(which compan|who (are|is) the|largest|biggest)\b", ["cos", "peer"]),
    (r"\b(valuation|expensive|cheap|p/?e|p/?b)\b", ["val", "glance"]),
    (r"\b(risk|shock|what could go wrong)\b", ["risk"]),
    (r"\b(results?|quarter|q[1-4])\b", ["res", "num", "key"]),
    (r"\b(fii|dii|institution|superinvestor|who is buying|who\'s buying)\b", ["buy", "who", "own"]),
    (r"\b(order book|orders)\b", ["ob"]),
    (r"\b(next release|when is|next)\b", ["next", "cal", "glance"]),
    (r"\b(indicator|indicators)\b", ["ind"]),
    (r"\b(my |i hold|i own|portfolio)\b", ["you"]),
]


def route(question: str, company_to_doc: Optional[Dict[str, str]] = None, synonyms: Optional[Dict[str, List[str]]] = None) -> Tuple[List[str], List[str]]:
    q = (question or "").lower()
    docs: List[str] = []
    for doc, words in (synonyms or SYNONYMS).items():
        if any(re.search(r"\b" + re.escape(w.lower()) + r"\b", q) for w in words):
            docs.append(doc)
    for name, doc in (company_to_doc or {}).items():
        if name and re.search(r"\b" + re.escape(name.lower()) + r"\b", q) and doc not in docs:
            docs.append(doc)
    secs: List[str] = []
    for pat, keys in SECTION_HINTS:
        if re.search(pat, q):
            secs += [k for k in keys if k not in secs]
    return docs, (secs or ["glance", "changed"])
