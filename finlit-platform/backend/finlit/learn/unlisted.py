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
LOSS_MEASURE = re.compile(r"^(?:net_|operating_|pre_tax_|gross_)?loss(?:es)?(?:_after_tax|_before_tax)?$", re.I)   # task #817: signed profit instead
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


def _basic_industries() -> set:
    """The NSE basic industry names FinLit's taxonomy holds (the Learn tree's file), the names the A12b loader can place."""
    from . import tree
    rows, _ = tree.nse_rows()
    return {r["basic_industry"].strip() for r in rows}


# a rating agency's own document host for its rationales, accepted for a rating rationale only, on that path only (the coordinator, 21 Dec 2026:
# Brickwork Ratings' own site, brickworkratings.com, links every rating rationale at bcrisp.in/BLRHTML/HTMLDocument/ViewRatingRationale...,
# seen on its home page on 21 Dec 2026: 32 links, none elsewhere). Never a general host: any other bcrisp.in page is refused.
RATIONALE_DOC_HOSTS = {"bcrisp.in": ("brickworkratings.com", re.compile(r"^/+BLRHTML/HTMLDocument/ViewRatingRationale[A-Za-z]*$", re.I))}


def _rationale_doc(link: str) -> bool:
    from urllib.parse import urlsplit
    u = urlsplit(link or "")
    host = (u.hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    rule = RATIONALE_DOC_HOSTS.get(host)
    return bool(rule and u.scheme == "https" and rule[1].match(u.path or ""))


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
        if (c.get("basic_industry") or "").strip() not in _basic_industries():
            # the A12b loader places each company by its NSE basic industry (unlisted/store.place) and skips the whole file on a name the
            # taxonomy does not hold ("Foreign Bank", "Life Insurance (Insurance)"): refused here, where the file is written
            errors.append(f"unlisted: company {k!r} basic_industry {c.get('basic_industry')!r} is not an NSE basic industry "
                          "(finlit/data/nse_classification.json); a foreign, co-operative or small finance bank is 'Other Bank'")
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
        if LOSS_MEASURE.match(str(f.get("measure") or "")):
            errors.append(f"{where}: a loss is a negative profit: store it under the profit measure (net_profit -53), not {f.get('measure')!r}")
        if PRICE_MEASURES.search(f"{f.get('measure', '')} {f.get('label', '')}"):
            errors.append(f"{where}: an unlisted company has no share price: no market value, P/E, P/B or return")
        host = _host(f.get("link") or "")
        own = _host(co.get("site") or "") if co.get("site") else ""
        if f.get("source_kind") == "rating_rationale":
            ok = _on(host, REGULATED_DISCLOSURE) or _rationale_doc(f.get("link") or "")
        else:
            ok = _on(host, OFFICIAL) or (own and _on(host, (own,)))
        if not ok:
            errors.append(f"{where}: its link host {host or '(none)'} is not official, the company's own site or (for a rating rationale) a "
                          f"SEBI-registered rating agency")
        q = str(f.get("quote") or "")
        if q and isinstance(f.get("value"), (int, float)) and not _quote_has(q, f["value"], f.get("brackets"), str(f.get("measure") or "")):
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
        elif t.get("quote") and not _quote_has(str(t["quote"]), t["value"], t.get("brackets"), str(t.get("measure") or "")):
            errors.append(f"{where}: its quote does not contain its value {t['value']}")
        if not _on(_host(t.get("link") or ""), OFFICIAL):
            errors.append(f"{where}: an industry total comes from an official host only (a regulator or industry body)")
    return errors


def _numbers(quote: str, brackets_negative: bool = True, profit_measure: bool = True) -> List[float]:
    """Every number the quote shows, with its sign as written: "-696", "−1,697.8", "(59,051.92)" as in accounts and "a loss of 53" are
    negative; "Rs.1953", "152.180" and "2,43,124" read as written. A number inside a longer one (23456 in 1,23,456) is not one of them."""
    q = re.sub(r"(?<=\d),(?=\d)", "", quote).replace("\u2212", "-").replace("\u2013", "-")      # grouping removed; spaces kept (table cells)
    if brackets_negative:       # (59051.92) is -59051.92, as in accounts; a table whose brackets hold shares says so ("brackets": "share")
        q = re.sub(r"\(\s*(\d+(?:\.\d+)?)\s*\)", r"-\1", q)
    if profit_measure:          # "a loss of 53" is a negative profit; "AT&C losses of 6.12%" is a loss ratio, not a profit
        q = re.sub(r"\b((?:loss(?:es)?(?: after tax| before tax)?(?: of)?|negative)\s+(?:Rs\.?\s*|₹\s*|INR\s*)?)(\d)", r"\1-\2", q, flags=re.I)
    # a change written as a fall: "fell by 4.3", "a decrease of 4.3", "Decrease in Overseas cargo 4.32" (never "declined to 1.8", a level)
    q = re.sub(r"\b((?:decreased?|declined?|fell|fall(?:en)?)(?: by| of)?\s+(?:Rs\.?\s*|₹\s*)?)(\d)", r"\1-\2", q, flags=re.I)
    q = re.sub(r"\b(decrease in [A-Za-z ]{1,30}?\s)(\d)", r"\1-\2", q, flags=re.I)
    q = q.replace("--", "-")
    nums = re.findall(r"(?<![\d.])-?\d+(?:\.\d+)?(?![\d])|(?<=[A-Za-z]\.)-?\d+(?:\.\d+)?(?![\d])", q)
    return [float(n) for n in nums]


# a source table whose brackets hold shares ("(36.9)" of the total) or a second figure ("(13.54)" million TEUs beside the tonnes), not negatives
BRACKETS_NOT_NEGATIVE = ("share", "figure")
PROFIT_MEASURE = re.compile(r"profit|\bpat\b|^pat|income|earning|ebitda|margin|surplus|result", re.I)


def _quote_has(quote: str, value: float, brackets: Optional[str] = None, measure: str = "net_profit") -> bool:
    """Does the exact quote show the figure with its sign (task #817: a sign that differs is refused)?"""
    v = float(value)
    return any(abs(n - v) < 1e-9 for n in _numbers(quote, brackets not in BRACKETS_NOT_NEGATIVE, bool(PROFIT_MEASURE.search(measure or ""))))


def names(data: Optional[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    for c in (data or {}).get("companies") or []:
        out += [c.get("name") or ""] + list(c.get("aliases") or [])
    return [n for n in out if len(n) >= 4]
