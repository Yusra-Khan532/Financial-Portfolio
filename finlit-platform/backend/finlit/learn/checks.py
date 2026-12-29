"""The checks run before a doc publishes (spec section 11; the pack's reference/checks.py, ported as it is, plus a rule name on every issue).

run_doc(doc) -> [Issue(level, where, what, rule, key)]. An 'error' holds the publish: here, the section it is found in is held (its text is not
sent; the page says it is being checked), and a page-level error holds the doc. A 'warn' goes to review (kept in check_result).
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence
from urllib.parse import urlparse

from .sanitize import sample_marks

DISCLAIMER = "Information only, not investment advice."


@dataclass
class Issue:
    level: str
    where: str
    what: str
    rule: str = ""
    key: Optional[str] = field(default=None)       # the section key, None for the page


# ---------- numbers ----------
def check_observation(o: dict) -> List[Issue]:
    """o: {series_id, value, unit, period, source_url, fetched_at, base_year?}: every number has a unit, period, source link and fetch date."""
    return [Issue("error", o.get("series_id", "?"), f"missing {f}", "number_fields") for f in ("unit", "period", "source_url", "fetched_at") if not o.get(f)]


def check_scale(series_id: str, value: Optional[float], history: Sequence[Optional[float]], lo: Optional[float] = None, hi: Optional[float] = None,
                factor: float = 5.0) -> List[Issue]:
    """Hold a value more than `factor` times off its own history, or outside the series' set range (catches a tenfold error)."""
    out: List[Issue] = []
    hist = [abs(h) for h in history if h not in (None, 0)]
    if hist and value not in (None, 0):
        m = statistics.median(hist)
        if abs(value) > m * factor or abs(value) < m / factor:          # type: ignore[arg-type]
            out.append(Issue("error", series_id, f"{value} is more than {factor:g}x off its median {m:g}", "scale"))
    if value is not None and (lo is not None and value < lo or hi is not None and value > hi):
        out.append(Issue("error", series_id, f"{value} outside the set range {lo}..{hi}", "range"))
    return out


def check_sum(name: str, parts: Iterable[float], total: float, tol: float = 0.5) -> List[Issue]:
    s = sum(parts)
    return [] if abs(s - total) <= tol else [Issue("error", name, f"parts add to {s:g}, total is {total:g}", "sum")]


def check_base(series_id: str, series_base: str, obs_base: str) -> List[Issue]:
    return [] if series_base == obs_base else [Issue("error", series_id, f"observation on base {obs_base}, series is base {series_base}; link with the official factor", "base_year")]


# ---------- words ----------
CALLS = [
    (r"\b(should|must|consider|time to|good time to|investors may|you may|you can)\s+(buy|sell|hold|accumulate|exit|book profits?)\b", "call phrase"),
    (r"\b(buy|sell|accumulate)\s+(the|this|these|on|at|now|more)\b", "call phrase"),
    (r"(^|[.!?]\s+)(buy|sell|accumulate|avoid)\b", "call word at the start of a sentence"),
    (r"\b(target price|price target|upside of|downside of)\b", "target"),
    (r"\btarget of\s*₹", "target"),
    (r"\b(set-?up|entry (point|level|price)|break-?out|stop-?loss)\b", "trading word"),
    (r"\b(hold|buy|sell) rating\b", "rating"),
    (r"\b(over-?valued|under-?valued|fairly valued|attractively valued)\b", "valuation label (task #872: describe the multiple, never a verdict)"),
    (r"\b(dhan|upstox)\b", "names a broker FinLit never names"),
]
# Procurement words allowed by phrase (spec: "Buy (Indian-IDDM)" is a defence procurement category, not a call).
ALLOW = ("Buy (Indian-IDDM)", "Buy and Make", "Buy (Indian)", "Buy (Global)")


def check_words(where: str, text: str, allow: Sequence[str] = ALLOW) -> List[Issue]:
    t = re.sub(r"<[^>]+>", " ", text or "")
    for a in allow:
        t = t.replace(a, " ")
    out: List[Issue] = []
    for pat, why in CALLS:
        for m in re.finditer(pat, t, re.I):
            ctx = t[max(0, m.start() - 30): m.end() + 30].replace("\n", " ")
            out.append(Issue("error", where, f'{why}: "{ctx.strip()}"', "call_words"))
    return out


NON_ANSWER = re.compile(r"^(each |where |how |what |short answers|every figure|the terms|tracked |your |a list|this section|below )", re.I)
NAV_SECTIONS = {"faq", "src", "gloss", "meth", "cal"}


def check_lead(where: str, key: str, lead: str) -> List[Issue]:
    """Every section opens with a one-line answer: a fact, not a description of the section, 45 words at most."""
    plain = re.sub(r"<[^>]+>", "", lead or "").strip()
    if not plain:
        return [Issue("error", where, "no one-line answer", "lead_missing")]
    out: List[Issue] = []
    if len(plain.split()) > 45:
        out.append(Issue("warn", where, f"one-line answer is {len(plain.split())} words (limit 45)", "lead_length"))
    if key not in NAV_SECTIONS and (NON_ANSWER.match(plain) or (not re.search(r"\d", plain) and len(plain.split()) < 9)):
        out.append(Issue("warn", where, f'describes the section instead of answering: "{plain[:90]}"', "lead_answers"))
    return out


# ---------- links ----------
OFFICIAL = ("gov.in", "nic.in", "rbi.org.in", "sebi.gov.in", "nseindia.com", "bseindia.com", "niftyindices.com", "nsdl.co.in",
            "npci.org.in", "amfiindia.com", "fbil.org.in", "ccilindia.com", "grid-india.in", "siam.in", "fada.in", "ppac.gov.in",
            "federalreserve.gov", "ustr.gov", "federalregister.gov", "whitehouse.gov", "imf.org", "worldbank.org", "adb.org",
            "spglobal.com", "ec.europa.eu", "mfat.govt.nz", "finlitventures.com", "idsa.in", "eia.gov",
            # the pack v44's reference/checks.py list (task #723): industry bodies, depositories and the two sources of its new economy docs
            "gicouncil.in", "acma.in", "nasscom.in", "uscis.gov", "pharmexcil.com", "cdslindia.com", "iexindia.com", "aepcindia.com", "pngrb.gov.in",
            "nhb.org.in", "commerce.gov", "fda.gov", "ukmto.org", "stats.gov.cn",
            # the concept docs (data/concepts): the ECB's own pages and the RBI's Retail Direct portal
            "ecb.europa.eu", "rbiretaildirect.org.in", "dicgc.org.in", "bea.gov", "bls.gov", "census.gov", "boj.or.jp", "jpx.co.jp", "bis.org", "mof.gov.tw", "twse.com.tw", "cbc.gov.tw", "sec.gov", "atlantafed.org",
            # B103: the ISSB's own site, for its standard (IFRS S2) and its list of jurisdictions
            "ifrs.org",
            # FAQ rows, batch 7 (27 Dec 2026): the UK statistics office and central bank, Japan's Ministry of Finance, the EU markets regulator,
            # NISM (set up by SEBI) and Equifax India (an RBI-licensed credit information company, for its own rules and score range)
            "ons.gov.uk", "bankofengland.co.uk", "mof.go.jp", "esma.europa.eu", "nism.ac.in", "equifax.co.in",
            # FAQ rows, batch 8 (27 Dec 2026): the UK government, for the India–UK trade agreement in force
            "gov.uk",
            # FAQ rows, batch 13 (28 Dec 2026): China's customs administration (GACC), for its monthly trade tables, and the Finance
            # Ministry's Department of Investment and Public Asset Management (DIPAM), for its receipts
            "customs.gov.cn", "dipam.gov.in")
# Task #792 (plan A12a, the owner's 18 Dec rule: unlisted companies in the deep documents): the SEBI-registered credit rating agencies, whose
# published rationales disclose an unlisted company's reported figures. Allowed as the source of an UNLISTED company's figures only (the audit's
# unlisted check), never for a listed company's numbers or an industry figure.
REGULATED_DISCLOSURE = ("crisil.com", "crisilratings.com", "icra.in", "careratings.com", "careedge.in", "indiaratings.co.in", "acuite.in", "infomerics.com",
                        "brickworkratings.com")
BROKERS = ("kotakneo.com", "kotaksecurities.com", "angelone.in", "jmfinancialservices.in", "zerodha.com", "groww.in", "dhan.co", "upstox.com", "sahi.com",
           "5paisa.com", "icicidirect.com", "hdfcsec.com", "motilaloswal.com", "sharekhan.com")


def check_links(where: str, html: str, company_domains: Sequence[str] = ()) -> List[Issue]:
    out: List[Issue] = []
    for url in re.findall(r'href="(https?://[^"]+)"', html or ""):
        host = urlparse(url).hostname or ""
        host = host[4:] if host.startswith("www.") else host
        if any(host == b or host.endswith("." + b) for b in BROKERS):
            out.append(Issue("error", where, f"links a broker as a source: {host}", "broker_source"))
        elif any(host == d or host.endswith("." + d) for d in REGULATED_DISCLOSURE):
            continue        # task #792: a rating rationale, allowed for an unlisted company's figures (the deep report audit checks that use)
        elif not any(host == d or host.endswith("." + d) for d in OFFICIAL + tuple(company_domains)):
            out.append(Issue("warn", where, f"not an official source: {host} (fine for a reported statement, never for a number)", "official_source"))
    return out


def check_samples(where: str, html: str) -> List[Issue]:
    n = sample_marks(html)
    return [Issue("error", where, f"{n} sample values still on the page", "sample_values")] if n else []


def check_words_limit(where: str, body: str, limit: int) -> List[Issue]:
    prose = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", body or "")
    n = len(re.sub(r"<[^>]+>", " ", prose).split())
    return [Issue("warn", where, f"{n} words of prose (template limit {limit})", "word_limit")] if limit and n > limit else []


# ---------- whole doc ----------
def run_section(doc_id: str, s: dict, allow: Sequence[str] = ALLOW, word_limit: int = 0) -> List[Issue]:
    """The section's one-line answer and body (its Platinum blocks are checked one by one: run_block)."""
    w = f"{doc_id}›{s['key']}"
    body = s.get("body_html", "") or ""
    out: List[Issue] = []
    live = bool(s.get("live"))           # a live block fills it per request: its one-line answer is written from the data (live.lead_for)
    if not re.sub(r"<[^>]+>|\s", "", body) and not live:
        out.append(Issue("error", w, "empty section", "empty"))
    if s.get("lead") or not live:
        out += check_lead(w, s["key"], s.get("lead"))
    out += check_words(w, (s.get("lead") or "") + " " + body, allow)
    out += check_links(w, body)
    out += check_samples(w, body + (s.get("lead") or ""))
    out += check_words_limit(w, body, word_limit)
    for i in out:
        i.key = s["key"]
    return out


def run_block(doc_id: str, key: str, b: dict, allow: Sequence[str] = ALLOW) -> List[Issue]:
    """One Platinum block inside a section: an error holds the block, not the section around it."""
    w = f"{doc_id}›{key}/{b.get('id')}"
    h = b.get("html") or ""
    out = check_words(w, h, allow) + check_links(w, h) + check_samples(w, h)
    for i in out:
        i.key = f"{key}/{b.get('id')}"
    return out


def run_doc(doc: dict, allow: Sequence[str] = ALLOW) -> List[Issue]:
    out: List[Issue] = []
    keys = [s["key"] for s in doc["sections"]]
    if len(set(keys)) != len(keys):
        out.append(Issue("error", doc["doc_id"], "repeated section key", "repeated_key"))
    for s in doc["sections"]:
        if s.get("writing"):
            continue                     # not published: the page says it is being written
        out += run_section(doc["doc_id"], s, allow)
        for b in s.get("blocks") or []:
            out += run_block(doc["doc_id"], s["key"], b, allow)
    return out


def run_page(html: str) -> List[Issue]:
    return [] if DISCLAIMER in (html or "") else [Issue("error", "page", f'missing "{DISCLAIMER}"', "disclaimer")]
