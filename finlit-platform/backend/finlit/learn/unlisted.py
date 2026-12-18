"""Task #792 (FinLit AI plan A12a; the owner, 18 Dec 2026: "In the deep documents there should be also unlisted companies, not only listed
companies"): the checked, source-cited file of an industry's unlisted players, `docs/learn-deep/unlisted/<doc_id>.json`.

The shape is the A12b data pipeline's seed shape (task #791: its loader reads these files without a translation step), one row per figure:

    {"doc_id", "checked_on": "YYYY-MM-DD",
     "companies": [{"key", "name", "cin"|null, "basic_industry", "ownership": [...], "parent"|null, "what", "aliases": [...], "site"|null}],
     "figures":   [{"company": <key>, "measure", "label", "period", "period_end", "value", "unit", "source_kind", "link", "page"|null, "quote"}],
     "totals":    [{"measure", "label", "period", "value", "unit", "source_kind", "link", "page"|null, "quote"}]}   (optional: official industry
                  counts and totals, the base of a "listed + unlisted" count or a market share)

`site` (optional) is the company's own domain: its annual report there is a source for its own figures. Every figure must carry its value,
unit, period, source kind, link and the exact quote from the source, and its link must be on an official host (finlit/learn/checks.OFFICIAL),
the company's own site, or, for a rating rationale, a SEBI-registered rating agency (checks.REGULATED_DISCLOSURE). Never an unlisted-share
dealer, a paid database, a news estimate or another research site. An unlisted company has no share price: no market value, P/E, P/B or
return is ever given for it, and its figures are never live (they change only when its source publishes again).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .checks import OFFICIAL, REGULATED_DISCLOSURE

DIR = Path(__file__).resolve().parents[3] / "docs" / "learn-deep" / "unlisted"
OWNERSHIP = ("private", "foreign_owned", "government", "cooperative", "subsidiary_of_listed_group", "ipo_candidate")
SOURCE_KINDS = ("annual_report", "listed_debt_results", "offer_document", "regulator_table", "industry_body", "rating_rationale", "mca_master")
PRICE_MEASURES = re.compile(r"market[_ ]?(cap|value)|\bp/?e\b|\bp/?b\b|price|return|valuation", re.I)


def path_of(doc_id: str) -> Path:
    return DIR / f"{doc_id}.json"


def load(doc_id: str) -> Optional[Dict[str, Any]]:
    p = path_of(doc_id)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _host(url: str) -> str:
    url = url or ""
    h = urlparse(url if "//" in url else "https://" + url).hostname or ""      # a bare domain ("kia.com") reads as its host
    return h[4:] if h.startswith("www.") else h


def _on(host: str, bases) -> bool:
    return any(host == b or host.endswith("." + b) for b in bases)


def validate(data: Dict[str, Any]) -> List[str]:
    """Errors in one unlisted file: a company without its fields, a figure without value, unit, period, source kind, link or quote, a link on a
    host that may not source it, a price figure, or a figure of a company the file does not name."""
    errors: List[str] = []
    cos = {c.get("key"): c for c in data.get("companies") or []}
    for k, c in cos.items():
        if not k or not c.get("name") or not c.get("what"):
            errors.append(f"unlisted: company {k!r} needs its key, name and one plain sentence of what it does")
        if not set(c.get("ownership") or []) <= set(OWNERSHIP) or not c.get("ownership"):
            errors.append(f"unlisted: company {k!r} ownership must be one or more of {', '.join(OWNERSHIP)}")
    for i, f in enumerate(data.get("figures") or []):
        where = f"unlisted figure {i + 1} ({f.get('company')}, {f.get('measure')})"
        co = cos.get(f.get("company"))
        if co is None:
            errors.append(f"{where}: its company is not in the file's companies")
            continue
        for k in ("measure", "label", "period", "unit", "source_kind", "link", "quote"):
            if not str(f.get(k) or "").strip():
                errors.append(f"{where}: no {k}")
        if not isinstance(f.get("value"), (int, float)):
            errors.append(f"{where}: its value is not a number")
        if f.get("source_kind") and f["source_kind"] not in SOURCE_KINDS:
            errors.append(f"{where}: source kind {f['source_kind']!r} is not one of {', '.join(SOURCE_KINDS)}")
        if PRICE_MEASURES.search(f"{f.get('measure', '')} {f.get('label', '')}"):
            errors.append(f"{where}: an unlisted company has no share price: no market value, P/E, P/B or return")
        host = _host(f.get("link") or "")
        own = _host(co.get("site") or "") if co.get("site") else ""
        if f.get("source_kind") == "rating_rationale":
            ok = _on(host, REGULATED_DISCLOSURE)
        else:
            ok = _on(host, OFFICIAL) or (own and _on(host, (own,)))
        if not ok:
            errors.append(f"{where}: its link host {host or '(none)'} is not official, the company's own site or (for a rating rationale) a "
                          f"SEBI-registered rating agency")
        q = str(f.get("quote") or "")
        if q and isinstance(f.get("value"), (int, float)) and not _quote_has(q, f["value"]):
            errors.append(f"{where}: its quote does not contain its value {f['value']}")
    for i, t in enumerate(data.get("totals") or []):
        # task #792: an official count or total of the whole industry (listed and unlisted), e.g. the RBI's count of commercial banks: the base of
        # a "listed + unlisted" count or a market share. Sourced like a figure, from an official host only.
        where = f"unlisted total {i + 1} ({t.get('measure')})"
        for k in ("measure", "label", "period", "unit", "source_kind", "link", "quote"):
            if not str(t.get(k) or "").strip():
                errors.append(f"{where}: no {k}")
        if not isinstance(t.get("value"), (int, float)):
            errors.append(f"{where}: its value is not a number")
        elif t.get("quote") and not _quote_has(str(t["quote"]), t["value"]):
            errors.append(f"{where}: its quote does not contain its value {t['value']}")
        if not _on(_host(t.get("link") or ""), OFFICIAL):
            errors.append(f"{where}: an industry total comes from an official host only (a regulator or industry body)")
    return errors


def _quote_has(quote: str, value: float) -> bool:
    """Does the exact quote show the figure (in any of its usual written forms: 1,234.5 / 1234.5 / 12,34,567)?"""
    digits = re.sub(r"(?<=\d),(?=\d)", "", quote)        # Indian or Western grouping removed; spaces kept, so table cells stay apart
    v = float(value)
    # every number as written ("Rs.1953", "152.180", "2,43,124"), compared by value: never part of a longer number
    return any(abs(float(n) - v) < 1e-9 for n in re.findall(r"(?<![\d.])-?\d+(?:\.\d+)?(?![\d])|(?<=[A-Za-z]\.)\d+(?:\.\d+)?(?![\d])",
                                                         digits.replace("\u2212", "-")))


def names(data: Optional[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for c in (data or {}).get("companies") or []:
        out += [c.get("name") or ""] + list(c.get("aliases") or [])
    return [n for n in out if len(n) >= 4]
