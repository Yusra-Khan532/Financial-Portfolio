"""The Knowledge Centre documents (family K: K001-K199, docs/finlit-ai/KNOWLEDGE-CENTRE.md; the owner's roadmap of 24 Dec 2026).

A K document explains one topic in full, in the roadmap's 13 sections, and lives at /learn/knowledge/<category>/<slug>. Its source file is
data/knowledge/<doc_id>.json; the list of every K document, with its path, is data/knowledge_docs.csv (199 rows: K001-K186 from the roadmap and the register, K187-K199 from the gap research; a row whose file is not written
yet is a draft: no page, no search, no sitemap).

The source file (schema version 1):
  doc_id, path, title, category (slug), sub (one line), as_of (ISO date: "data as of"), schema: 1,
  sections   the 13 sections, in order, each {key, title, access, lead, body_html}; keys and access as SECTIONS below;
  sources    [{id, publisher, document, section, url, published, read, no_link?}]: every source with its publication date and the date it was read;
             no_link (a reason in words) cites the source in full without printing its address (kept in the file for checkers);
  facts      [{id, text, value, unit, source, locator, as_of}]: every figure, date, limit and rate the text may use, each with its source id;
  calcs      [{id, fn, args, key, result, places, pct, text}]: every worked example, computed by kcalc.<fn>; the text quotes `text`;
  rules      [{id, rule, instrument, effective, source, applies_to, effective_basis?, other_dates?, start_read?}]: the rules in force (circular number and effective date);
  announced_changes [{id, change, stage, announced, expected, source}]: announced and not yet in force (stage: board decision, consultation
             paper, draft, Budget proposal, notified-not-effective ...), each with its date;
  questions  [{q, bank_ids}]: the questions the document answers, with the question bank ids (ask/qbank.json, ask/smoke.json) it answers;
  links      {must_link: [paths]}: the overlap map's pages (knowledge-centre-overlap.csv), each linked from the body;
  aspects    {aspect: {status: covered, section, evidence} | {status: no_data|not_applicable, reason}} over ASPECTS;
  reviewed   {date, by: "checker", sources_reread, calcs_recomputed, findings, fixed}: the independent check (stage P4);
  refresh    {rule, every, next_review, watch: [what to re-read]}.

to_pack(doc) turns it into the pack's shape that the loader, the page and FinLit AI's chunker read (the sources section and the rules table are
rendered from the data, so the page and the data never disagree). audit(doc, ...) is the P5 check (scripts/knowledge_audit.py, and the tests).
"""
from __future__ import annotations

import csv
import hashlib
import html as _html
import json
import re
from urllib.parse import urlsplit
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import checks, kcalc

DATA = Path(__file__).resolve().parent / "data"
KDIR = DATA / "knowledge"
LIST = DATA / "knowledge_docs.csv"
# The instrument register (the coordinator, 26 Dec 2026): every circular, regulation, act or notification a written document's rules rest on,
# one row per source address, checked ONCE from primary sources: in force, amended (which text is quoted), consolidated into a later text
# that carries it on, replaced (by what), withdrawn, or can't tell (with what was tried). Built and refreshed by
# scripts/knowledge_instruments.py; the audit fails a rule resting on a replaced or withdrawn instrument unless the rule is told as history.
INSTRUMENTS = DATA / "knowledge_instruments.csv"
INSTRUMENT_STATUS = ("in_force", "amended", "consolidated", "replaced", "withdrawn", "cant_tell")
INSTRUMENT_DEAD = ("replaced", "withdrawn")
PREFIX = "/learn/knowledge/"
SCHEMA = 1

# The roadmap's 13 sections, in order: key, title, access. Open: the summary, the definition, the FAQs and the sources (as the deep reports keep
# their highlights, overview, FAQ, terms and method open); the rest is for members.
SECTIONS: Tuple[Tuple[str, str, str], ...] = (
    ("summary", "Executive summary", "free"),
    ("definition", "Definition and context", "free"),
    ("how", "How it works", "paid"),
    ("types", "Types and classifications", "paid"),
    ("metrics", "Key metrics and formulas", "paid"),
    ("india", "India-specific framework", "paid"),
    ("global", "Global context", "paid"),
    ("cases", "Real-world case studies", "paid"),
    ("impact", "Impact on investors and markets", "paid"),
    ("risks", "Risks and limitations", "paid"),
    ("monitor", "What to monitor", "paid"),
    ("faq", "FAQs and glossary", "free"),
    ("sources", "Sources and methodology", "free"),
)
KEYS = tuple(k for k, _, _ in SECTIONS)
MIN_WORDS = 5000                       # a floor, not a cap (the owner's "very deep report"; KNOWLEDGE-CENTRE.md P3)
MIN_SECTION_WORDS = {"summary": 150, "definition": 300, "how": 400, "types": 300, "metrics": 300, "india": 500, "global": 250, "cases": 600,
                     "impact": 250, "risks": 300, "monitor": 150, "faq": 300, "sources": 0}
MIN_CASES = 2                          # real, dated, sourced case studies (each an <h3> in "cases")
MIN_PARA_WORDS = 25                    # paragraphs shorter than this are not compared across the library

# What every K document accounts for (covered with its evidence, or the reason it cannot be).
ASPECTS: Dict[str, Tuple[str, str]] = {
    "definition": ("definition", "What it is, in one exact definition"),
    "mechanism": ("how", "How it works, step by step"),
    "types": ("types", "Its types and how they are classified"),
    "formulas": ("metrics", "The measures and formulas, each with a worked example computed in code"),
    "rule_in_force": ("india", "The rule in force in India, with its circular and effective date"),
    "announced": ("india", "Changes announced and not yet in force, with their stage and date"),
    "tax": ("india", "How it is taxed in India, where tax applies"),
    "global": ("global", "How it works outside India, and how India compares"),
    "cases": ("cases", "Real, dated, sourced case studies"),
    "impact": ("impact", "What it means for investors and markets"),
    "risks": ("risks", "Risks and limitations"),
    "monitor": ("monitor", "What to monitor: the indicators, releases and dates"),
    "live": ("", "FinLit's live data for the topic, where FinLit holds it"),
}

ADVICE = [                                                       # on top of checks.CALLS (the site's own call words)
    (r"\byou should\b|\byou must\b|\bwe recommend\b|\bwe suggest\b|\bour (?:pick|view|recommendation)\b", "tells the reader what to do"),
    (r"\b(?:best|top) (?:funds?|stocks?|schemes?|ipos?|picks?)\b|\btop picks?\b|\bmultibaggers?\b", "ranks for the reader"),
    (r"\b(?:should|must) (?:invest|apply|subscribe|redeem|switch|exit|start)\b", "tells the reader what to do"),
    (r"\b(?:hold|buy|sell)(?:ing)? (?:it|them|this fund|this stock|the fund|the stock|the ipo)\b", "call phrase"),
    (r"\b(?:sure-?shot|guaranteed (?:returns?|gains?|profits?)|risk-?free returns? of)\b", "promises a return"),
]
# Names of outside AI models and their makers: never in a K document (the owner's rule; CLAUDE.md "No model names").
PROVIDERS = re.compile(r"\b(?:anthropic|claude|openai|chat-?gpt|gpt-?\d\w*|gemini|bard|llama|mistral|copilot|perplexity|deepseek|grok|"
                       r"large language model|llm)s?\b", re.I)
OTHER_SITES = re.compile(r"multibagg|\bvalue ?research\b|\bmorningstar\b|\bmoneycontrol\b|\bscreener\.in\b|\bchittorgarh\b|\bgroww\b|\bzerodha\b|"
                         r"\bet ?money\b|\btickertape\b|\btrendlyne\b", re.I)
# sites closed to FinLit's fetching (finlit-platform/CLAUDE.md): they refuse automated clients, so no document may rest on them, whether a page
# once loaded or not (coordinator, 24 Dec 2026: NSE; BSE, CRISIL and NITI Aayog before it)
CLOSED_HOSTS = ("nseindia.com", "bseindia.com", "bse.com", "crisil.com", "niti.gov.in")  # the owner's list, always closed, with subdomains
CLOSED = DATA / "knowledge_closed_hosts.csv"  # every host closed to FinLit's fetching, and the sources that stand on one (27 Dec 2026)
NUM = re.compile(r"(?<![\w.])[−\-+]?(?:₹\s?)?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|×|x\b|Cr\b|crore|lakh|bn|billion|mn|million|pp|points?|bps))?")
YEAR = re.compile(r"^(?:18|19|20)\d\d$")
DATE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_IN_TEXT = re.compile(r"\b(?:18|19|20)\d\d-\d\d-\d\d\b")
DAY_MONTH = re.compile(r"\b\d{1,2}(?:st|nd|rd|th)? (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?(?= |,|$)", re.I)
MONTH_DAY = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}(?=,| \d{4})", re.I)
REF_NO = re.compile(r"\b[A-Z][A-Za-z]*(?:[/-][A-Za-z0-9.()]+){2,}")   # circular numbers: SEBI/HO/IMD/IMD-PoD-1/P/CIR/2024/90
SECTION_NO = re.compile(r"\b(?:Section|section|Regulation|regulation|Rule|rule|Clause|clause|Schedule|para|paragraph|Para|Chapter|chapter|"
                        r"Article|article|Form|form)s? \d+[A-Za-z]*(?:\(\d+\))*(?:\([a-z]+\))*(?:(?:, | and | to |-)\d+[A-Za-z]*(?:\(\d+\))*)*")
# a level name with a digit, never a figure: AT1, T+1, T+2, Q3, FY27, H1, Tier 1, Category I ...
NAMED = re.compile(r"\b(?:T\s?\+\s?\d|Tier[- ]\d|Category[- ](?:I{1,3}|\d)|Basel[- ]?I{1,3}|Article \d+|Nifty \d+|Sensex \d+|NIFTY \d+|"
                   r"BSE ?\d+|S&P \d+|FTSE \d+|DAX \d+|MSCI \w+ \d+|G-?\d+|top \d+|\d+(?:st|nd|rd|th)(?= )|\d+-day|\d+-year|\d+-month|"
                   r"\d+ (?:days?|months?|years?|weeks?|working days?|lots?)(?= )|\d+:\d+|section \d+)", re.I)


# ------------------------------------------------------------------------------------------------ the list
def instrument_key(url: str) -> str:
    """A source address as the instrument register keys it: no fragment, no trailing slash."""
    return (url or "").split("#")[0].strip().rstrip("/")


def instruments(path: Optional[Path] = None) -> Dict[str, Dict[str, str]]:
    """The instrument register (data/knowledge_instruments.csv), keyed by instrument_key(url). An empty status means not yet checked."""
    p = path or INSTRUMENTS
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8") as fh:
        return {instrument_key(r["url"]): r for r in csv.DictReader(fh)}


def closed_hosts(path: Optional[Path] = None) -> Tuple[Tuple[str, ...], Dict[str, str]]:
    """The closed-host list (data/knowledge_closed_hosts.csv): the hosts, each with its subdomains (the owner's list always among them), and
    the standing sources, address prefix -> reason: read openly before the host closed, or allowed by a ruling (eCFR's API)."""
    p = path or CLOSED
    hosts, standing = list(CLOSED_HOSTS), {}
    if p.exists():
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(line for line in fh if not line.startswith("#")):
                v = (r.get("value") or "").strip()
                if r.get("kind") == "host" and v:
                    hosts.append(v.lower())
                elif r.get("kind") == "standing" and v:
                    standing[v] = (r.get("why") or "").strip()
    return tuple(dict.fromkeys(hosts)), standing


def closed_site_faults(raw: str, path: Optional[Path] = None) -> List[str]:
    """Every address in a document on a closed host fails, unless it is a standing source (its prefix and reason in the list)."""
    hosts, standing = closed_hosts(path)
    err = []
    for u in dict.fromkeys(re.findall(r"https?://[^\s\"'<>\\]+", raw)):
        host = (urlsplit(u).hostname or "").lower()
        if any(host == h or host.endswith("." + h) for h in hosts) and not any(u.startswith(k) for k in standing):
            err.append(f"closed_site: rests on or links a site closed to FinLit's fetching: {u}")
    return err


def _cites_now(r: Dict[str, Any], row: Dict[str, str]) -> bool:
    """Whether a rule names what carries its consolidated instrument now: one of the register's now_cite forms ('|'-separated; default the
    now_carried_by text itself) appears in the rule or its instrument, case and spacing aside."""
    if not (row.get("now_carried_by") or "").strip():
        return False
    norm = lambda t: re.sub(r"\s+", " ", (t or "").lower()).strip()
    text = norm((r.get("rule") or "") + " " + (r.get("instrument") or ""))
    forms = [norm(f) for f in (row.get("now_cite") or row.get("now_carried_by") or "").split("|") if f.strip()]
    return any(f in text for f in forms)


def instrument_faults(doc: Dict[str, Any], register: Dict[str, Dict[str, str]]) -> Tuple[List[str], List[str]]:
    """(errors, warnings) for the rules of one document against the instrument register: a rule whose source is marked replaced or withdrawn
    fails unless the rule is told as history ('history': true, and its text says so); a source not in the register, or not yet checked, is
    a warning, so each new document only checks what it adds."""
    err: List[str] = []
    warn: List[str] = []
    srcs = {s.get("id"): s for s in doc.get("sources") or [] if isinstance(s, dict)}
    for r in doc.get("rules") or []:
        s = srcs.get(r.get("source")) or {}
        row = register.get(instrument_key(s.get("url", "")))
        if row is None:
            warn.append(f"instrument: {r.get('id')} rests on {r.get('source')}, which is not in the instrument register: run"
                        f" scripts/knowledge_instruments.py and check it once (in force, amended, consolidated, replaced, withdrawn or can't tell)")
            continue
        status = (row.get("status") or "").strip()
        if not status:
            warn.append(f"instrument: {r.get('id')} rests on {r.get('source')}, which the instrument register has not yet checked")
        elif status == "consolidated" and not r.get("history") and not _cites_now(r, row):
            # the coordinator (26 Dec 2026): a rule on a consolidated circular also names what carries it now, or it fails like "replaced"
            err.append(f"instrument: {r.get('id')} rests on {r.get('source')}, which the register marks consolidated into"
                       f" {row.get('now_carried_by') or '(not named)'}: the rule's text or instrument must name that text too")
        elif status in INSTRUMENT_DEAD and not r.get("history"):
            now = (row.get("now_carried_by") or "").strip()
            err.append(f"instrument: {r.get('id')} rests on {r.get('source')}, which the instrument register marks {status}"
                       + (f" (now: {now})" if now else "") + ": cite what carries the duty now, or tell the rule as history ('history': true)")
        elif status not in INSTRUMENT_STATUS:
            err.append(f"instrument: the register's status for {r.get('source')} is '{status}', not one of {', '.join(INSTRUMENT_STATUS)}")
    return err, warn


@lru_cache(maxsize=1)
def registry() -> Tuple[Dict[str, str], ...]:
    """The K document list (data/knowledge_docs.csv): doc_id, category_no, category, category_slug, slug, path, title, wave, bank_primary,
    synonyms (';'-separated: the words members type for the page, 4 to 8 for a written document; see synonym_faults)."""
    if not LIST.exists():
        return ()
    with open(LIST, newline="", encoding="utf-8") as f:
        rows = tuple(dict(r) for r in csv.DictReader(f))
    return rows


SYNONYMS_MIN, SYNONYMS_MAX, SYNONYM_PAGES_MAX = 4, 8, 2


def _topic_names(name: str) -> List[str]:
    """A page's name and its parts on either side of ':' or a dash, as FinLit AI's explanation path matches them."""
    parts = [name] + [x for x in re.split(r"\s*:\s*|\s+[–—-]\s+", name) if x]
    return [p.strip().casefold() for p in parts if p.strip()]


def synonym_faults(docs: List[Dict[str, Any]]) -> List[str]:
    """The synonyms column's rules over the whole doc list (tree.doc_list()): a written K document lists 4 to 8, each 1 to 60 characters; no
    synonym of a K document is listed on 3 or more pages (FinLit AI ignores it then); and none names another page's topic (its name, or a part
    of its name on either side of ':' or a dash); and a published K document's form is on no other published page. Returns the faults, empty
    when sound."""
    out: List[str] = []
    written = set(files())
    published = {d["doc_id"] for d in docs if d.get("phase") == 1 or (d.get("family") == "K" and d["doc_id"] in written)}
    pages: Dict[str, set] = {}
    for d in docs:
        for w in d.get("synonyms") or []:
            pages.setdefault(w.casefold(), set()).add(d["doc_id"])
    names: Dict[str, set] = {}
    for d in docs:
        for n in _topic_names(d.get("name") or ""):
            names.setdefault(n, set()).add(d["doc_id"])
    for d in docs:
        if d.get("family") != "K":
            continue
        syn = d.get("synonyms") or []
        if d["doc_id"] in written and not SYNONYMS_MIN <= len(syn) <= SYNONYMS_MAX:
            out.append(f"{d['doc_id']}: {len(syn)} synonyms; a written document lists {SYNONYMS_MIN} to {SYNONYMS_MAX}")
        for w in syn:
            if not 0 < len(w) <= 60:
                out.append(f"{d['doc_id']}: synonym {w!r} is not 1 to 60 characters")
            if len(pages.get(w.casefold(), ())) > SYNONYM_PAGES_MAX:
                out.append(f"{d['doc_id']}: synonym {w!r} is listed on {len(pages[w.casefold()])} pages ({', '.join(sorted(pages[w.casefold()]))}); FinLit AI ignores it")
            # one page per form (the coordinator, 26 Dec 2026): FinLit AI's picker gives no page on a tie, so a K document's form may not sit on
            # another published page; a form moves to a K page in the same pull request that publishes the page, and leaves the B row there
            shared = sorted(x for x in pages.get(w.casefold(), ()) if x != d["doc_id"] and x in published)
            if d["doc_id"] in published and shared:
                out.append(f"{d['doc_id']}: synonym {w!r} is also on published page(s) {', '.join(shared)}; one page per form")
            other = names.get(w.casefold(), set()) - {d["doc_id"]}
            if other:
                out.append(f"{d['doc_id']}: synonym {w!r} names another page's topic ({', '.join(sorted(other))})")
    return out


def primaries(doc_id: str) -> List[str]:
    """The bank questions whose home is this document (the overlap map's bank_primary, kept in knowledge_docs.csv): FinLit AI should answer
    them from it, so the document claims each one and the bank check fails when one misses the top 6."""
    row = next((r for r in registry() if r["doc_id"] == doc_id), None)
    return (row.get("bank_primary") or "").split() if row else []


def by_path() -> Dict[str, Dict[str, str]]:
    return {r["path"]: r for r in registry()}


def files() -> Dict[str, Path]:
    """Each written K document's id and file, from the folder's own listing (a request's id only picks a listed file)."""
    return {p.stem: p for p in sorted(KDIR.glob("K*.json"))} if KDIR.is_dir() else {}


def load(doc_id: str) -> Optional[Dict[str, Any]]:
    p = files().get(doc_id)
    return json.loads(p.read_text(encoding="utf-8")) if p else None


# ------------------------------------------------------------------------------------------------ text helpers
def text_of(h: str) -> str:
    return _html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "")).replace("\xa0", " ")).strip()


def prose_words(h: str) -> int:
    t = re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", h or "")
    return len(text_of(t).split())


def paragraphs(h: str) -> List[str]:
    """The body's paragraphs and list items, as plain text."""
    out = []
    for m in re.finditer(r"<(p|li|dd)\b[^>]*>([\s\S]*?)</\1>", h or "", re.I):
        t = text_of(m.group(2))
        if t:
            out.append(t)
    return out


def para_key(t: str) -> str:
    w = re.findall(r"[a-z0-9]+", t.lower())
    return " ".join(w)


def shingles(t: str, n: int = 8) -> Set[int]:
    w = para_key(t).split()
    return {hash(" ".join(w[i:i + n])) for i in range(max(0, len(w) - n + 1))}


def norm_num(tok: str) -> str:
    t = tok.strip().replace("₹", "").replace("−", "-").strip()
    m = re.match(r"^[+\-]?([\d,]*\.?\d+)", t)
    return m.group(1).replace(",", "") if m else ""


def variants(v: float) -> Set[str]:
    out = {f"{v:.0f}", f"{v:.1f}", f"{v:.2f}", f"{v:.3f}"}
    if float(int(v)) == v:
        out.add(str(int(v)))
    return {s.rstrip("0").rstrip(".") if "." in s else s for s in out} | out


def scrub(t: str) -> str:
    """The text with what is not a figure taken out: dates, circular and section numbers, and level names with a digit (T+1, AT1, Nifty 50)."""
    for rx in (ISO_IN_TEXT, REF_NO, SECTION_NO, DAY_MONTH, MONTH_DAY, NAMED):
        t = rx.sub(" ", t)
    return t


# ------------------------------------------------------------------------------------------------ the page shape
def _src_html(doc: Dict[str, Any]) -> str:
    items = []
    for s in doc.get("sources") or []:
        bits = [f"<b>{_html.escape(s.get('publisher') or '')}</b>", _html.escape(s.get("document") or "")]
        if s.get("section"):
            bits.append(_html.escape(s["section"]))
        link = f'<a class="kd-lk2" href="{_html.escape(s.get("url") or "")}" rel="noopener">{_html.escape(s.get("url") or "")}</a>'
        if str(s.get("no_link") or "").strip():
            # cited in full without its address (the coordinator, 26 Dec 2026): the address stays in the file for checkers, never on the page
            link = f"Not linked: {_html.escape(str(s['no_link']).strip())}."
        items.append(f'<li id="src-{_html.escape(s.get("id") or "")}">{", ".join(b for b in bits if b)}. Published {_html.escape(published_text(s.get("published")))}; '
                     f'read {s.get("read")}. {link}</li>')
    return '<h3>Sources</h3><ol class="kd-src">' + "".join(items) + "</ol>" if items else ""


TABLE_WORDS = 280      # a generated table is cut into runs of at most this many words, each under its own heading, so each run is one piece
                       # the chunker keeps whole (learn/chunker.py cuts tables only by row count, and rule rows are long)


def _runs(rows: List[str]) -> List[List[str]]:
    out: List[List[str]] = [[]]
    n = 0
    for r in rows:
        w = len(text_of(r).split())
        if out[-1] and (n + w > TABLE_WORDS or len(out[-1]) >= 12):
            out.append([])
            n = 0
        out[-1].append(r)
        n += w
    return [x for x in out if x]


def _tables(title: str, head: str, rows: List[str]) -> str:
    runs = _runs(rows)
    parts = []
    for i, run in enumerate(runs):
        h = f"<h3>{title}</h3>" if i == 0 else f"<h4>{title}, continued ({i + 1} of {len(runs)})</h4>"
        parts.append(f'{h}<div class="kd-tw"><table class="kd-t"><thead><tr>{head}</tr></thead><tbody>{"".join(run)}</tbody></table></div>')
    return "".join(parts)


RULE_BASIS = {  # effective_basis: how a rule's date was arrived at, shown in its date cell so the column never misstates it
    "start": "",                                                                     # the day the rule took effect, as printed
    "consolidated": ": in force under the consolidated text of this date (start date not verified)",  # K190, 24 Dec 2026
    "issue": ": the date of the circular (no separate start date printed)",           # KC-1, 24 Dec 2026
    "count": ": counted by FinLit from the period the instrument sets (no date printed)",  # KC-1, 24 Dec 2026
}


_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_FULL_DATE = re.compile(r"\b(\d{1,2}) (" + "|".join(_MONTHS) + r"|" + "|".join(m[:3] for m in _MONTHS) + r")\.? (\d{4})\b|\b("
                        + "|".join(_MONTHS) + r") (\d{1,2}), (\d{4})\b|\b(\d{4})-(\d{2})-(\d{2})\b")


def rule_dates(text: str) -> Set[str]:
    """The full dates (day, month and year) a rule's words name, as ISO: "1 July 2016", "1 Jul 2016", "July 1, 2016" or "2016-07-01"."""
    out: Set[str] = set()
    for m in _FULL_DATE.finditer(text):
        try:
            if m.group(1):
                out.add(date(int(m.group(3)), [x[:3] for x in _MONTHS].index(m.group(2)[:3]) + 1, int(m.group(1))).isoformat())
            elif m.group(4):
                out.add(date(int(m.group(6)), _MONTHS.index(m.group(4)) + 1, int(m.group(5))).isoformat())
            else:
                out.add(date(int(m.group(7)), int(m.group(8)), int(m.group(9))).isoformat())
        except ValueError:
            continue
    return out


_STARTS = re.compile(r"(w\.?e\.?f\.?|with effect from|effective(?: from)?|in force(?: from| on)?|from|since|to|until|on or after|moved|applicable (?:from|to)|starting)\W*$", re.I)


def _dates_as_issued(text: str) -> Set[str]:
    """The full dates an instrument prints as its own date ("dated 8 January 2025", "of 4 March 2021"), leaving out any it prints as a start
    ("w.e.f.", "with effect from", "effective", "from")."""
    out: Set[str] = set()
    for m in _FULL_DATE.finditer(text):
        if not _STARTS.search(text[max(0, m.start() - 30):m.start()]):
            out |= rule_dates(m.group(0))
    return out


def _rule_words(text: str) -> Set[str]:
    return set(re.findall(r"[a-z]{4,}", text.lower()))


_WHOLE = re.compile(r"^\s*(all|every|any|each)\b", re.I)
_NARROW = re.compile(r"\b(only|except|other than|excluding|leaving out|not applicable|does not apply|exempt)\b", re.I)
_BOARDS = (("SME", re.compile(r"\bSME\b")), ("Main Board", re.compile(r"\bmain board\b", re.I)))


def rule_scope_fault(r: Dict[str, Any]) -> str:
    """The coordinator (26 Dec 2026): every rule says whom it covers, in 'applies_to', in the words of its source. Faults a machine can see: no
    scope; a scope of everyone ("all investors", "every AMC") on a rule whose own sentence narrows it ("only", "except", "other than" ...); and
    a scope naming one board (SME or Main Board) on a rule that names only the other."""
    scope = str(r.get("applies_to") or "").strip()
    rule = r.get("rule") or ""
    if not scope:
        return "says nowhere whom it covers: add 'applies_to', in the words of its source"
    if _WHOLE.match(scope) and _NARROW.search(rule):
        return (f"applies_to is {scope!r}, but the rule's own sentence narrows it ({_NARROW.search(rule).group(0)!r}): say whom it covers and"
                f" whom it leaves out")
    for (a, ra), (b, rb) in (_BOARDS, _BOARDS[::-1]):
        if ra.search(scope) and not rb.search(scope) and rb.search(rule) and not ra.search(rule):
            return f"applies_to names the {a} board, but the rule names only the {b} board"
    return ""


def rule_clashes(docs: Iterable[Dict[str, Any]], alike: float = 0.5) -> List[str]:
    """One rule, two start dates, across K documents (the coordinator, 26 Dec 2026): two rules in different documents that state the same duty
    (the same figures, and half their words alike) and both claim a date of their own (basis start, issue or count) must give the same date. A
    "consolidated" date claims no start, so it never clashes; a rule that names its "other_dates" has been looked at and is left out."""
    rows = []
    for d in docs:
        for r in d.get("rules") or []:
            if r.get("effective_basis", "start") == "consolidated" or r.get("other_dates"):
                continue
            t = r.get("rule") or ""
            rows.append((d.get("doc_id"), r.get("id"), r.get("effective"), set(re.findall(r"\d+(?:\.\d+)?", t)) - set(re.findall(r"\d{4}", t)),
                         _rule_words(t)))
    out = []
    for i, (d1, i1, e1, n1, w1) in enumerate(rows):
        for d2, i2, e2, n2, w2 in rows[i + 1:]:
            if d1 != d2 and e1 != e2 and n1 == n2 and n1 and len(w1 & w2) >= alike * len(w1 | w2):
                out.append(f"rule_clash: {d1} {i1} is dated {e1} and {d2} {i2} {e2} for what reads as one rule: one of them is wrong, or the two"
                           f" are different duties and each says whom it covers")
    return out


def _rule_date(r: Dict[str, Any]) -> str:
    """A rule's date cell: the date, and after it how it was arrived at (RULE_BASIS). "start" (the default) is the day the rule took effect;
    "consolidated" the date of the consolidated text or master circular carrying a rule whose own start was not read; "issue" the date of a
    circular that prints no separate start date ("with immediate effect", or nothing); "count" FinLit's count of a period the instrument sets ("from the 30th day")."""
    d = r.get("effective") or ""
    return d + RULE_BASIS.get(r.get("effective_basis") or "start", "")


def _rules_html(doc: Dict[str, Any]) -> str:
    out = ""
    rules = doc.get("rules") or []
    if rules:
        rows = [f"<tr><td>{_html.escape(r.get('rule') or '')}</td><td>{_html.escape(r.get('instrument') or '')}</td>"
                f"<td>{_html.escape(_rule_date(r))}</td><td><a href=\"#src-{_html.escape(r.get('source') or '')}\">source</a></td></tr>"
                for r in rules]
        out += _tables("Rules in force", "<th>Rule</th><th>Instrument</th><th>In force from</th><th>Source</th>", rows)
    ch = doc.get("announced_changes") or []
    rows = [f"<tr><td>{_html.escape(c.get('change') or '')}</td><td>{_html.escape(c.get('stage') or '')}</td>"
            f"<td>{_html.escape(c.get('announced') or '')}</td><td>{_html.escape(c.get('expected') or 'not announced')}</td>"
            f"<td><a href=\"#src-{_html.escape(c.get('source') or '')}\">source</a></td></tr>" for c in ch]
    if ch:
        out += _tables("Changes announced, not yet in force", "<th>Change</th><th>Stage</th><th>Announced</th><th>Expected</th><th>Source</th>", rows)
    else:
        out += f"<h3>Changes announced, not yet in force</h3><p>None announced as of {doc.get('as_of')}.</p>"
    return out


def to_pack(doc: Dict[str, Any]) -> Dict[str, Any]:
    """The pack's shape ({doc_id, path, title, level, view, eb, sub, meta, bc, type, as_of, reviewed, glossary, questions, ai_answers,
    sections}) for the loader, the page and the chunker. Quick view only: a K document is one page."""
    reg = {r["doc_id"]: r for r in registry()}.get(doc["doc_id"], {})
    cat = reg.get("category") or doc.get("category") or ""
    secs = []
    for no, (key, title, access) in enumerate(SECTIONS, 1):
        s = next((x for x in doc.get("sections") or [] if x.get("key") == key), None) or {}
        body = s.get("body_html") or ""
        if key == "india":
            body += _rules_html(doc)
        if key == "sources":
            body += _src_html(doc)
        secs.append({"no": no, "key": key, "title": s.get("title") or title, "short": None, "access": access, "layer": "primer",
                     "lead": s.get("lead") or "", "body_html": body, "blocks": [], "lenses": [], "words": prose_words(body)})
    reviewed = (doc.get("reviewed") or {}).get("date")
    return {"doc_id": doc["doc_id"], "path": doc["path"], "title": doc["title"], "level": "knowledge", "view": "quick",
            "eb": f"Knowledge Centre · {cat}".strip(" ·"), "sub": doc.get("sub") or "",
            "meta": (f'<span><span class="kd-dot"></span>Data as of <b>{_html.escape(doc.get("as_of") or "")}</b></span>'
                     f'<span>Checked <b>{_html.escape(reviewed or "not yet")}</b></span>'
                     f'<span>Next review <b>{_html.escape((doc.get("refresh") or {}).get("next_review") or "")}</b></span>'),
            "bc": [{"name": "Learn", "to": "/learn"}, {"name": "Knowledge Centre", "to": "/learn"}, {"name": cat, "to": "/learn"}],
            "type": "quick", "as_of": doc.get("as_of"), "reviewed": reviewed,
            "glossary": doc.get("glossary") or {}, "questions": [q["q"] for q in doc.get("questions") or []], "ai_answers": [],
            "sections": secs}


# ------------------------------------------------------------------------------------------------ the library (duplicate check)
class Library:
    """The library's paragraphs for the duplicate check: exact (normalised text -> where) and an inverted index of 8-word shingles, so a
    near-copy is found without comparing every pair."""

    def __init__(self) -> None:
        self.exact: Dict[str, List[str]] = {}
        self.index: Dict[int, List[int]] = {}
        self.where: List[str] = []
        self.size: List[int] = []

    def add(self, where: str, text: str) -> None:
        self.exact.setdefault(para_key(text), []).append(where)
        sh = shingles(text)
        n = len(self.where)
        self.where.append(where)
        self.size.append(len(sh))
        for h in sh:
            self.index.setdefault(h, []).append(n)

    def same(self, text: str) -> List[str]:
        return self.exact.get(para_key(text), [])

    def near(self, text: str, skip: str = "", share: float = 0.6) -> Optional[Tuple[str, float]]:
        """The library paragraph sharing the most of this paragraph's shingles (as a share of the smaller), when it is `share` or more."""
        sh = shingles(text)
        if not sh:
            return None
        hits: Dict[int, int] = {}
        for h in sh:
            for n in self.index.get(h, ()):
                hits[n] = hits.get(n, 0) + 1
        best = None
        for n, c in hits.items():
            if skip and self.where[n].startswith(skip):
                continue
            j = c / max(1, min(len(sh), self.size[n]))
            if j >= share and (best is None or j > best[1]):
                best = (self.where[n], j)
        return best


def library_paragraphs(extra: Iterable[Tuple[str, str]] = (), skip_k: str = "") -> Library:
    """Every paragraph of the existing library of MIN_PARA_WORDS words or more: the pack's docs (both views), the concept docs, the deep reports
    and the written K documents (skip_k: one K document's id to leave out). extra: (where, html) pairs to add."""
    from . import pack
    lib = Library()

    def add(where: str, h: str) -> None:
        for p in paragraphs(h):
            if len(p.split()) >= MIN_PARA_WORDS:
                lib.add(where, p)
    for (doc_id, view) in pack.keys():
        d = pack.doc(doc_id, view) or {}
        for s in d.get("sections") or []:
            add(f"{d.get('path')}#{s.get('key')}", s.get("body_html") or "")
    for doc_id in pack.deep_ids():
        d = pack.doc(doc_id, "full") or {}
        for s in d.get("sections") or []:
            add(f"{d.get('path')}?view=full#{s.get('key')}", s.get("body_html") or "")
    for doc_id in files():
        if doc_id == skip_k:
            continue
        d = load(doc_id) or {}
        for s in d.get("sections") or []:
            add(f"{d.get('path')}#{s.get('key')}", s.get("body_html") or "")
    for where, h in extra:
        add(where, h)
    return lib


# ------------------------------------------------------------------------------------------------ the audit (P5)
MONTHS = "January February March April May June July August September October November December".split()


def _published(v: Any) -> Optional[date]:
    """A source's publication date as the page prints it: a day (2026-12-24), or only a month (2026-11) or a year (1979) when the page prints
    no day; never a day made up to fill the field. Returns the earliest date it can mean, or None when it is not one of the three forms."""
    if not isinstance(v, str):
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
            return date.fromisoformat(v)
        if re.fullmatch(r"\d{4}-\d{2}", v):
            return date(int(v[:4]), int(v[5:]), 1)
        if re.fullmatch(r"\d{4}", v):
            return date(int(v), 1, 1)
    except ValueError:
        return None
    return None


def published_text(v: Any) -> str:
    """2026-12-24 stays as it is; 1979-06 reads "June 1979"; 1979 reads "1979"."""
    if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}", v) and _published(v):
        return f"{MONTHS[int(v[5:]) - 1]} {v[:4]}"
    return str(v or "")


def _date_ok(v: Any) -> bool:
    if not isinstance(v, str) or not DATE_RX.match(v):
        return False
    try:
        date.fromisoformat(v)
        return True
    except ValueError:
        return False


def _known_numbers(doc: Dict[str, Any]) -> Set[str]:
    out: Set[str] = set()

    def walk(o: Any) -> None:
        if isinstance(o, bool) or o is None:
            return
        if isinstance(o, (int, float)):
            out.update(variants(abs(float(o))))
        elif isinstance(o, str):
            for m in NUM.finditer(o):
                n = norm_num(m.group(0))
                if n:
                    out.add(n)
                    try:
                        out.update(variants(abs(float(n))))
                    except ValueError:
                        pass
        elif isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk([f.get("value") for f in doc.get("facts") or []])
    walk([f.get("text") for f in doc.get("facts") or []])
    walk([c.get("text") for c in doc.get("calcs") or []])
    walk([c.get("args") for c in doc.get("calcs") or []])
    walk([c.get("result") for c in doc.get("calcs") or []])
    return out


def _is_label(tok: str) -> bool:
    n = norm_num(tok)
    if not n:
        return True
    bare = not re.search(r"%|×|Cr\b|crore|lakh|bn|billion|mn|million|bps|₹|pp\b|points?", tok)
    return bare and (bool(YEAR.match(n)) or (n.isdigit() and int(n) <= 12))


# Case titles (the coordinator, 27 Dec 2026): a judgment or order whose title names a private person is cited by its neutral citation or case
# number, never by the person's name, and that includes a company named after a living person ("SEBI v. <Name> Trading Academy Pvt. Ltd.").
# Every "X v. Y" title in a source, a fact or the text is listed, and passes only when each party is on this short list of institutions and of
# companies not named after a living person, or is described in lower case ("a trading academy company and another"). A name is added
# here only after a person has checked whom it names.
CASE_PARTIES_ALLOWED = (
    "SEBI", "Securities and Exchange Board of India", "Union of India", "State of ", "Reserve Bank of India", "RBI", "NSDL", "CDSL",
    "National Securities Depository", "Central Depository Services", "Commissioner of Income", "Income Tax Officer", "Income-tax Officer",
    "Deputy Commissioner", "Assistant Commissioner", "Principal Commissioner", "Registrar of Companies", "Association of Mutual Funds",
    "AMFI", "BSE", "National Stock Exchange", "Adjudicating Officer", "Whole Time Member", "Canbank", "Franklin Templeton", "Shriram Asset Management", "Opee Stock Link", "Bhagwati Developers",
    "Peerless General Finance",
)
_CASE_V = re.compile(r"(?<=\s)(?:v\.|vs\.|Vs\.)\s")   # lower-case "v." only: "Chapter V." and "A versus B" in prose are not titles
_PARTY_LEFT = re.compile(r"((?:[A-Z][\w&.'()-]*)(?:\s+(?:[A-Z][\w&.'()-]*|and|of|&|for))*)\s*$")
_PARTY_RIGHT = re.compile(r"^\s*([\w&.'-]+(?:\s+(?:[A-Z][\w&.'-]*|of|for))*)")


def _party_ok(party: str) -> bool:
    party = party.strip(" ,;:()")
    if not party or party[0].islower():
        return True
    return any(party.startswith(a) for a in CASE_PARTIES_ALLOWED)


def case_title_faults(doc: Dict[str, Any]) -> List[str]:
    """Each "X v. Y" title in the document whose parties are not on CASE_PARTIES_ALLOWED (or described in lower case). Pure: tested."""
    texts: List[Tuple[str, str]] = []
    for s in doc.get("sources") or []:
        texts.append((f"source {s.get('id')}", " ".join(str(s.get(k) or "") for k in ("document", "section", "title", "locator"))))
    for f in doc.get("facts") or []:
        texts.append((f"fact {f.get('id')}", str(f.get("text") or "")))
    for sec in doc.get("sections") or []:
        texts.append((f"section {sec.get('key')}", _html.unescape(re.sub(r"<[^>]+>", " ", sec.get("body_html") or ""))))
    out, seen = [], set()
    for where, t in texts:
        t = re.sub(r"\s+", " ", t)
        for m in _CASE_V.finditer(t):
            left = _PARTY_LEFT.search(t[max(0, m.start() - 120):m.start()])
            right = _PARTY_RIGHT.search(t[m.end():m.end() + 120])
            lp = re.split(r"\s+(?:and|&)\s+", (left.group(1) if left else "").split(" in ")[-1])
            rp = (right.group(1) if right else "").split(" and ")[0].split(" & ")[0]
            bad = [p for p in lp + [rp] if not _party_ok(p)]
            if bad:
                title = t[max(0, m.start() - 60):m.end() + 60].strip()
                key = (where, tuple(bad))
                if key not in seen:
                    seen.add(key)
                    out.append(f"case_title: {where} cites '{title}': a party ({', '.join(bad)}) is not on the allowed list of institutions"
                               f" and companies; cite the case by its neutral citation or number, the party described in lower case")
    return out


_TERMS_LIST = re.compile(r"<h3>\s*Terms\s*</h3>\s*<ul>(.*?)</ul>", re.S)


def glossary_faults(doc: Dict[str, Any]) -> List[str]:
    """KC-2 (27 Dec 2026): a page that prints its terms list in the FAQ section ("<h3>Terms</h3><ul><li><b>Term:</b> text</li>...") holds
    each term twice, there and in 'glossary'; the two copies drifted apart in K081 (a definition changed in one only) and the audit passed.
    Each glossary entry must stand in the printed list with the same text (a capital first letter and a closing full stop aside), and each
    printed term must be in the glossary. A page with no printed list is not checked. Pure: tested."""
    faq = "".join(s.get("body_html") or "" for s in doc.get("sections") or [] if s.get("key") == "faq")
    m = _TERMS_LIST.search(faq)
    if not m:
        return []

    def norm(t: str) -> str:
        return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", t))).strip().rstrip(".").casefold()
    printed: Dict[str, str] = {}
    for li in re.findall(r"<li>(.*?)</li>", m.group(1), re.S):
        mm = re.match(r"\s*<b>(.*?)</b>(.*)", li, re.S)
        if mm:
            printed[norm(mm.group(1)).rstrip(":").strip()] = norm(mm.group(2)).lstrip(":").strip()
    gloss = {norm(k).rstrip(":").strip(): (k, norm(str(v))) for k, v in (doc.get("glossary") or {}).items()}
    out = [f"glossary: '{k}' reads differently in the printed terms list than in 'glossary': the two copies must say the same"
           for key, (k, v) in gloss.items() if key in printed and printed[key] != v]
    out += [f"glossary: '{k}' is in 'glossary' but not in the printed terms list" for key, (k, _) in gloss.items() if key not in printed]
    out += [f"glossary: '{key}' is in the printed terms list but not in 'glossary'" for key in printed if key not in gloss]
    return out


def audit(doc: Dict[str, Any], *, link_ok: Callable[[str], bool] = lambda p: True, bank_ids: Optional[Set[str]] = None,
          library: Optional["Library"] = None, today: Optional[date] = None,
          require_reviewed: bool = True) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """The P5 audit of one K document. Returns (errors, warnings, stats); the document passes with no error. Each error names its rule:
    section, depth, figure, source_date, fact_source, calc, advice, provider, other_site, closed_site, link, must_link, duplicate, as_of, rules, changes,
    questions, aspects, reviewed, refresh, schema, rule_date, rule_scope, instrument, glossary, case_title."""
    err: List[str] = []
    warn: List[str] = []
    today = today or date.today()
    did = doc.get("doc_id", "?")

    # schema and identity
    if doc.get("schema") != SCHEMA:
        err.append(f"schema: schema must be {SCHEMA}")
    reg = {r["doc_id"]: r for r in registry()}.get(did)
    if reg and doc.get("path") != reg["path"]:
        err.append(f"schema: path {doc.get('path')} differs from the list's {reg['path']}")
    if not str(doc.get("path") or "").startswith(PREFIX):
        err.append(f"schema: path must start with {PREFIX}")

    # data as of
    if not _date_ok(doc.get("as_of")):
        err.append("as_of: no 'data as of' date (ISO)")
    elif date.fromisoformat(doc["as_of"]) > today:
        err.append(f"as_of: {doc['as_of']} is in the future")

    # sections: all 13, in order, with the right access and depth
    secs = doc.get("sections") or []
    keys = [s.get("key") for s in secs]
    if keys != list(KEYS):
        missing = [k for k in KEYS if k not in keys]
        err.append(f"section: the 13 sections in order are required; missing {missing}" if missing else f"section: out of order or extra: {keys}")
    total = 0
    for s in secs:
        k = s.get("key")
        want = next((a for kk, _, a in SECTIONS if kk == k), None)
        if want and s.get("access", want) != want:
            err.append(f"section: {k} access must be {want}")
        body = s.get("body_html") or ""
        n = prose_words(body)
        total += n
        if k != "sources" and not text_of(body):
            err.append(f"section: {k} is empty")
        elif n < MIN_SECTION_WORDS.get(k, 0):
            err.append(f"depth: {k} has {n} words of prose (minimum {MIN_SECTION_WORDS[k]})")
        for i in checks.run_section(did, dict(s, body_html=body)):
            if i.rule in ("call_words",):
                err.append(f"advice: {i.where}: {i.what}")
            elif i.rule in ("broker_source", "sample_values", "empty"):
                err.append(f"{i.rule}: {i.where}: {i.what}")
            elif i.rule == "official_source":
                warn.append(f"{i.where}: {i.what}")
            elif i.level == "error":
                err.append(f"{i.rule}: {i.where}: {i.what}")
            else:
                warn.append(f"{i.where}: {i.what} [{i.rule}]")
    # the publish check also reads what the page builds from the data (the rules, changes and calcs tables), so run its call-word rule on
    # the built sections too: "Promoters must hold at least 20%" in a rules table passed here and failed the publish (KC-3, 24 Dec 2026)
    try:
        built = to_pack(doc).get("sections") or []
    except Exception:  # pragma: no cover - a document too broken to build fails on its other errors
        built = []
    seen = set(err)
    for s in built:
        for i in checks.run_section(did, s):
            e = f"advice: {i.where}: {i.what}"
            if i.rule == "call_words" and e not in seen:
                err.append(e)
                seen.add(e)
    if total < MIN_WORDS:
        err.append(f"depth: {total} words of prose (floor {MIN_WORDS})")
    cases = next((s for s in secs if s.get("key") == "cases"), {})
    n_cases = len(re.findall(r"<h3\b", cases.get("body_html") or ""))
    if n_cases < MIN_CASES:
        err.append(f"depth: {n_cases} case studies (each an <h3> in 'cases'; at least {MIN_CASES})")

    # every text the reader sees
    all_text = " ".join([doc.get("title") or "", doc.get("sub") or ""] + [(s.get("lead") or "") + " " + text_of(s.get("body_html") or "")
                                                                         for s in secs] + [q.get("q", "") for q in doc.get("questions") or []]
                        + [str(v) for v in (doc.get("glossary") or {}).values()])
    for rx, why in ADVICE:
        for m in re.finditer(rx, all_text, re.I):
            err.append(f'advice: {why}: "…{all_text[max(0, m.start() - 40):m.end() + 30]}…"')
    raw = json.dumps(doc, ensure_ascii=False)
    for m in PROVIDERS.finditer(raw):
        err.append(f'provider: names an AI model or its maker: "{m.group(0)}"')
    for m in OTHER_SITES.finditer(raw):
        err.append(f'other_site: names another investing site: "{m.group(0)}"')
    err += closed_site_faults(raw)

    # sources: each dated (published and read), each used
    srcs = {s.get("id"): s for s in doc.get("sources") or []}
    if not srcs:
        err.append("source_date: no sources")
    # every link to a source in the text names a listed source: a source taken out leaves no link behind (KC-1, 27 Dec 2026)
    for sid in sorted({m.group(1) for m in re.finditer(r"#src-([A-Za-z0-9_.:-]+)", raw)} - {str(k) for k in srcs}):
        err.append(f"source_link: a link to #src-{sid} names no listed source")
    for sid, s in srcs.items():
        for f in ("publisher", "document", "url"):
            if not s.get(f):
                err.append(f"source_date: source {sid} has no {f}")
        if "no_link" in s:
            if len(str(s.get("no_link") or "").strip()) < 10:
                err.append(f"no_link: source {sid} withholds its address but gives no reason in words")
            elif s.get("url") and s["url"] in json.dumps({**doc, "sources": [x for x in doc.get("sources") or [] if x is not s]}, ensure_ascii=False):
                err.append(f"no_link: source {sid}'s address appears elsewhere in the document; a withheld address is kept only in its source entry")
        pub = _published(s.get("published"))
        if pub is None:
            err.append(f"source_date: source {sid} has no publication date (a day, or the month or year the page prints)")
        if not _date_ok(s.get("read")):
            err.append(f"source_date: source {sid} has no date read")
        elif date.fromisoformat(s["read"]) > today:
            err.append(f"source_date: source {sid} read in the future ({s['read']})")
        elif pub and pub > date.fromisoformat(s["read"]):
            err.append(f"source_date: source {sid} published ({s['published']}) after it was read ({s['read']})")
    used = {f.get("source") for f in doc.get("facts") or []} | {r.get("source") for r in doc.get("rules") or []} | \
           {c.get("source") for c in doc.get("announced_changes") or []}
    for sid in srcs:
        if sid not in used:
            warn.append(f"source {sid} is listed but no fact, rule or change cites it")

    # facts: each from a listed source, dated
    for f in doc.get("facts") or []:
        if f.get("source") not in srcs:
            err.append(f"fact_source: fact {f.get('id')} cites {f.get('source')!r}, not a listed source")
        if not _date_ok(f.get("as_of")):
            err.append(f"fact_source: fact {f.get('id')} has no date")
        if not f.get("text"):
            err.append(f"fact_source: fact {f.get('id')} has no text")

    # worked examples: recomputed in code
    for c in doc.get("calcs") or []:
        try:
            v = kcalc.run(c["fn"], c.get("args") or {}, c.get("key") or "")
        except Exception as e:          # noqa: BLE001 (any failure of a worked example is the document's error)
            err.append(f"calc: {c.get('id')}: {c.get('fn')} does not run: {e}")
            continue
        places = int(c.get("places", 2))
        if c.get("result") is None or abs(float(c["result"]) - v) > 0.5 * 10 ** (-places) + 1e-12 * max(1, abs(v)):
            err.append(f"calc: {c.get('id')}: stored result {c.get('result')} but {c['fn']} gives {v}")
        want = c.get("text") or ""
        got = kcalc.shown(v, places, bool(c.get("pct"))) if not c.get("indian") else kcalc.indian(v, max(places, 0))
        if norm_num(want) != norm_num(got):
            err.append(f"calc: {c.get('id')}: text {want!r} but the computed result reads {got!r}")
        if want and want not in all_text:
            err.append(f"calc: {c.get('id')}: its result {want!r} is not quoted in the text")

    # the summary's lead answers the title's question first, in plain words; the key figure second (the coordinator, 26 Dec 2026). A figure, a
    # date or a year in the first sentence is listed for the checker, who reads every lead anyway: a lead with no digit is not thereby a pass
    summ = next((s for s in secs if s.get("key") == "summary"), None)
    if summ and summ.get("lead"):
        first = re.split(r"(?<=[.!?])\s+(?=[A-Z₹\"'‘“])", summ["lead"].strip(), maxsplit=1)[0]
        if re.search(r"\d", first):
            warn.append(f"lead_first: the summary's first sentence carries a figure or date ({first[:90]}...): answer the title's question in"
                        f" plain words first, the key figure second")

    # figures: every figure in the text is a fact, a calc input or result
    known = _known_numbers(doc)
    for s in secs:
        if s.get("key") in ("sources",):
            continue
        t = scrub((s.get("lead") or "") + " " + text_of(s.get("body_html") or ""))
        for m in NUM.finditer(t):
            tok = m.group(0)
            if _is_label(tok):
                continue
            n = norm_num(tok)
            if n not in known and n.rstrip("0").rstrip(".") not in known:
                err.append(f"figure: {s.get('key')}: {tok.strip()!r} is not in the fact file (…{t[max(0, m.start() - 50):m.end() + 20]}…)")

    # ids: each id is used once within its list (a repeated id makes a fact, a calc or a rule ambiguous; KC-1, 24 Dec 2026)
    for part in ("sources", "facts", "calcs", "rules", "announced_changes", "cases"):
        seen: Set[str] = set()
        for item in doc.get(part) or []:
            i = item.get("id") if isinstance(item, dict) else None
            if i is None:
                continue
            if i in seen:
                err.append(f"ids: {part}: the id {i} is used more than once")
            seen.add(i)

    # rules in force and announced changes
    rules = doc.get("rules") or []
    if not rules:
        err.append("rules: no rule in force listed (circular number and effective date)")
    for r in rules:
        if not r.get("instrument") or not _date_ok(r.get("effective")) or r.get("source") not in srcs:
            err.append(f"rules: {r.get('id')} needs its instrument, an ISO effective date and a listed source")
        # the coordinator's three rule faults made visible (26 Dec 2026): a "consolidated" or "issue" date is the date of the text cited, so it is
        # that source's own date; and a rule naming a second date is split, unless "other_dates" says the other date is a deadline or a condition
        basis, eff = r.get("effective_basis", "start"), r.get("effective")
        pub = (srcs.get(r.get("source")) or {}).get("published")
        if basis in ("consolidated", "issue") and _date_ok(eff) and eff != pub:
            err.append(f"rule_date: {r.get('id')} is dated {eff} as '{basis}', but its source {r.get('source')} is dated {pub}: a '{basis}' date is"
                       f" the date of the text it cites; cite the text that prints {eff}, or date the rule {pub}")
        other = sorted(rule_dates(r.get("rule") or "") - {eff})
        if other and not str(r.get("other_dates") or "").strip():
            err.append(f"rule_date: {r.get('id')} names {', '.join(other)} besides its date {eff}: a rule with two start dates is split in two;"
                       f" if the other date is a deadline, a transition or a condition, say which in the rule's 'other_dates'")
        hidden = sorted(rule_dates(str(r.get("other_dates") or "")) - rule_dates((r.get("rule") or "") + " " + (r.get("instrument") or "")) - {eff})
        if hidden:   # KC-2 (26 Dec 2026): other_dates is never printed, so it explains dates the reader sees and never holds an older start alone
            err.append(f"rule_date: {r.get('id')} gives {', '.join(hidden)} only in 'other_dates', which the page never shows: put it in the"
                       f" rule or its instrument (e.g. 'replacing the circular of ... that set it')")
        if basis == "start" and _date_ok(eff) and eff in _dates_as_issued(r.get("instrument") or "") \
                and not str(r.get("start_read") or "").strip():
            # the coordinator (26 Dec 2026): a start that is also the date the instrument prints for itself is often an issue date read as a
            # start (a master circular's "inserted vide circular ... dated X"); listed for a checker to read, not failed
            warn.append(f"rule_date: {r.get('id')} starts on {eff}, the date its instrument prints for itself: read the instrument for its own"
                        f" start; if it prints none, the basis is 'issue' (cited to that circular) or 'consolidated'; once read and"
                        f" confirmed, quote where it prints the start in 'start_read'")
        scope_err = rule_scope_fault(r)
        if scope_err:
            err.append(f"rule_scope: {r.get('id')} {scope_err}")
        if r.get("effective_basis", "start") not in RULE_BASIS:
            err.append(f"rules: {r.get('id')} effective_basis is 'start' (the day it took effect), 'consolidated' (the date of the text carrying"
                       f" it), 'issue' (the circular's date; it prints no separate start) or 'count' (FinLit's count of a period the instrument sets)")
    err += glossary_faults(doc)
    err += case_title_faults(doc)
    ierr, iwarn = instrument_faults(doc, instruments())
    err += ierr
    warn += iwarn
    if "announced_changes" not in doc:
        err.append("changes: 'announced_changes' is required (an empty list states none is announced)")
    for c in doc.get("announced_changes") or []:
        if not c.get("stage") or not _date_ok(c.get("announced")) or c.get("source") not in srcs:
            err.append(f"changes: {c.get('id')} needs its stage, an ISO announced date and a listed source")
        if c.get("expected") and not _date_ok(c.get("expected")) and c.get("expected") != "not announced":
            err.append(f"changes: {c.get('id')} expected date must be ISO or 'not announced'")

    # links: internal links resolve; the overlap map's pages are linked
    hrefs: List[str] = []
    for s in secs:
        hrefs += re.findall(r'href="([^"]+)"', s.get("body_html") or "")
    for h in hrefs:
        if h.startswith("/"):
            p = h.split("#")[0].split("?")[0]
            if not link_ok(p):
                err.append(f"link: dead internal link {h}")
        elif h.startswith("#"):
            continue
        elif not h.startswith("https://"):
            err.append(f"link: {h} is neither an internal path nor https")
    linked = {h.split("#")[0].split("?")[0] for h in hrefs}
    for p in (doc.get("links") or {}).get("must_link") or []:
        if p not in linked:
            err.append(f"must_link: the overlap map's page {p} is not linked")

    # duplicates: no paragraph repeats one elsewhere in the library (exactly, or 60% of its 8-word runs)
    if library is not None:
        mine = f"{doc.get('path')}#"
        for s in secs:
            for p in paragraphs(s.get("body_html") or ""):
                if len(p.split()) < MIN_PARA_WORDS:
                    continue
                hits = [w for w in library.same(p) if not w.startswith(mine)]
                if hits:
                    err.append(f"duplicate: {s.get('key')}: a paragraph repeats {hits[0]}: \"{p[:80]}…\"")
                    continue
                if len(p.split()) >= 40:
                    nb = library.near(p, skip=mine)
                    if nb:
                        err.append(f"duplicate: {s.get('key')}: a paragraph is {nb[1]:.0%} the same as {nb[0]}: \"{p[:80]}…\"")

    # questions and the bank
    qs = doc.get("questions") or []
    if len(qs) < 5:
        err.append(f"questions: {len(qs)} questions (at least 5)")
    for q in qs:
        for b in q.get("bank_ids") or []:
            if bank_ids is not None and b not in bank_ids:
                err.append(f"questions: bank id {b} is not in the question bank")
    claimed = {b for q in qs for b in q.get("bank_ids") or []}
    for b in primaries(doc.get("doc_id") or ""):
        if b not in claimed:
            err.append(f"questions: the bank question {b} has this document as its home (knowledge_docs.csv) but no question claims it")

    # aspects
    asp = doc.get("aspects") or {}
    for a in ASPECTS:
        e = asp.get(a)
        if not e:
            err.append(f"aspects: {a} is not accounted for")
            continue
        if e.get("status") == "covered":
            sec = next((s for s in secs if s.get("key") == e.get("section")), None)
            if not sec or not e.get("evidence") or e["evidence"] not in text_of(sec.get("body_html") or ""):
                err.append(f"aspects: {a}: its evidence is not in section {e.get('section')}")
        elif e.get("status") in ("no_data", "not_applicable"):
            if len(e.get("reason") or "") < 20:
                err.append(f"aspects: {a}: a {e['status']} entry needs its reason (20 characters or more)")
        else:
            err.append(f"aspects: {a}: unknown status {e.get('status')!r}")

    # the independent check and upkeep
    rv = doc.get("reviewed") or {}
    if require_reviewed:
        if rv.get("by") != "checker" or not _date_ok(rv.get("date")):
            err.append("reviewed: the independent checker's review (by: checker, date) is required")
        elif rv.get("findings") is None or rv.get("fixed") is None or int(rv["fixed"]) < int(rv["findings"]):
            err.append("reviewed: every checker finding must be fixed (findings, fixed)")
    rf = doc.get("refresh") or {}
    if not rf.get("rule") or not _date_ok(rf.get("next_review")):
        err.append("refresh: a refresh rule and an ISO next_review date are required")

    stats = {"doc_id": did, "words": total, "sections": len(secs), "sources": len(srcs), "facts": len(doc.get("facts") or []),
             "calcs": len(doc.get("calcs") or []), "rules": len(rules), "changes": len(doc.get("announced_changes") or []),
             "cases": n_cases, "questions": len(qs), "bank_ids": sorted({b for q in qs for b in q.get("bank_ids") or []}),
             "links": len(set(hrefs)), "digest": hashlib.sha1(raw.encode("utf-8"), usedforsecurity=False).hexdigest()[:12]}
    return err, warn, stats
