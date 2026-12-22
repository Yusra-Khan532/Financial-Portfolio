"""Offer documents filed with SEBI (family (b) of the plan's A12 list): the "Summary of Restated ... Financial Information" of each draft
abridged prospectus.

SEBI lists every draft offer document on https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=10 (the
"Draft Offer Documents filed with SEBI" list, newest first; its robots.txt allows it), many with the company's Draft Abridged Prospectus: a short
PDF (13 to 20 pages, under 1 MB, measured 18 Dec 2026) in the layout SEBI's ICDR Regulations prescribe, where section "Summary of Restated
(Consolidated) Financial Information" is a table of the restated figures for the latest stub period and the last three financial years. The full
DRHP (300 to 600 pages) is never downloaded.

Rules, each measured on four abridged prospectuses (Navi, Razorpay Software, MSEDCL, NLC India Renewables, November and December 2026):
  * the section is found by its heading ("Summary of Restated ... Financial Information", or "Summary of selected financial information derived
    from the Restated ...") and read to its "Notes" (on its page and the next);
  * its periods come from its own column headings: a full date per column ("six months ended September 30, 2026", "Financial Year ended 2026",
    "Year ended March 31, 2025"), or dates grouped over a row of years ("As of September 30," over 2026 2025); a period ending on March 31 is
    that financial year; another end date is "the period ended <date>", or "the six (three, nine) months ended <date>" only when the headings
    name that one stub length; a balance (net worth, borrowings) is "as at" its date;
  * a row is read only when it ends with exactly one value per period; a label that wraps onto more lines is joined;
  * the unit is the row's own ("₹ in million") or the section's ("(₹ in million)", "(in ₹ million ...)"); a document whose section states no
    unit is refused whole, never assumed;
  * only six measures are read, by their label: revenue from operations, total income, profit (or loss) after tax, net worth, EBITDA and total
    borrowings; segment rows ("- India B2B Segment") are not; a value in brackets is negative.
A document whose first pages do not name the company SEBI lists it for is refused (a file name is no proof: South Eastern Coalfields' document
is filed as "Sunil Gold India Limited-prospectus", 18 Dec 2026; its own first page names it). A table drawn without text (that same document)
is refused, never read by guesswork. The company's CIN is taken from the first page when that page names the company. Read for each company the register holds (its listing name in source_names "sebi"); a filer the register does not hold is named as unmatched
(its industry is set by the editor, never guessed). At most MAX_DOCS new documents downloaded a run, each tried once, read or refused (unlisted_source.seen_links, migration 293); one that did not
download is asked again another run (the per-host cap bounds the requests).
"""
from __future__ import annotations

import hashlib
import html as htmlmod
import re
import tempfile
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from ...world.adapters import robots
from ...world.adapters.base import BadAnswer, SourceError
from ..store import Figure, norm
from . import Reading

LIST = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=10"
SOURCE = "SEBI, draft abridged prospectus (restated financial information)"
MAX_BYTES = 5_000_000
MAX_DOCS = 3
MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
MON_RE = "|".join(m.capitalize() for m in MONTHS)
VAL = re.compile(r"^(?:\(-?[\d,]+(?:\.\d+)?\)|-?[\d,]*\d(?:\.\d+)?|-)$")
UNIT = re.compile(r"(?:₹|Rs\.?|INR)\s*(?:in\s+)?(million|crore|crores|lakh|lakhs)\b|in\s+(?:₹|Rs\.?|INR)\s*(million|crore|crores|lakh|lakhs)\b", re.I)
MEASURES = (
    ("revenue_from_operations", "Revenue from operations (restated)", re.compile(r"^(total\s+)?revenue from operations\b(?!.*segment)", re.I)),
    ("total_income", "Total income (restated)", re.compile(r"^total income\b", re.I)),
    ("profit_after_tax", "Profit (or loss) after tax (restated)",
     re.compile(r"^(pat$|(restated\s+)?(net\s+)?(profit|loss|\(loss\)|profit\s*/\s*\(loss\)|\(loss\)\s*/\s*profit)\s*(/\s*\(?loss\)?\s*)?(after tax|for the (year|period))\b)",
                re.I)),
    ("net_worth", "Net worth (restated)", re.compile(r"^net\s*worth\b", re.I)),
    ("ebitda", "EBITDA (restated)", re.compile(r"^ebitda$", re.I)),
    ("total_borrowings", "Total borrowings (restated)", re.compile(r"^total borrowings\b", re.I)),
)


STOCKS = {"net_worth", "total_borrowings"}        # balances: "as at" a date, not "for" a period


def listing(html: str) -> List[Tuple[str, str]]:
    """(company name as SEBI lists it, abridged prospectus address) for each draft offer document on the list page that links one."""
    out: List[Tuple[str, str]] = []
    for title in re.findall(r'title="([^"]*)"', html or ""):
        m = re.search(r"href=\s*'(https://www\.sebi\.gov\.in/sebi_data/commondocs/[^']+\.pdf)'", title)
        if not m:
            continue
        head = htmlmod.unescape(title.split("<br>")[0])
        name = re.split(r"\s*[-–]\s*(?:U?DRHP|Addendum|Corrigendum)\b|\s*[-–]\s*$", head, maxsplit=1, flags=re.I)[0].strip(" -–")
        if name:
            out.append((name, m.group(1)))
    return out


CIN = re.compile(r"(?:CORPORATE\s+IDENTITY\s+NUMBER|\bCIN\b)\s*[:\-]?\s*([LU]\d{5}[A-Z]{2}\d{4}[A-Z]{3}\d{6})", re.I)


def cin(pages: List[str], company: str) -> Optional[str]:
    """The company's Corporate Identity Number as its abridged prospectus prints it on its first page (the Companies Act makes every company
    print it), only when that page names the company: a free route to the CIN while MCA refuses automated readers."""
    first = pages[0] if pages else ""
    if norm(company) not in norm(first):
        return None
    m = CIN.search(first)
    return m.group(1).upper() if m else None


def _date(month: str, day: str, year: str) -> date:
    return date(int(year), MONTHS.index(month.lower()) + 1, int(day))


def periods(header: str) -> List[Tuple[str, date]]:
    """The section's columns, left to right: (label, end date). [] when they cannot be told apart."""
    h = re.sub(r"\s+", " ", header or "")
    kinds = {k.lower() for k in re.findall(r"\b(three|six|nine)[\s-]*months?", h, re.I)}
    stub = f"{kinds.pop()} months" if len(kinds) == 1 else "period"
    toks: List[Tuple[str, object]] = []
    pat = re.compile(rf"(?P<full>({MON_RE})\s+(\d{{1,2}}),?\s*(\d{{4}}))|(?P<fy>(?:Financial\s+Year|Fiscal(?:\s+Year)?)\s*(?:ended\s*)?(\d{{4}}))|"
                     rf"(?P<md>({MON_RE})\s+(\d{{1,2}}),)|(?P<yr>\b(20\d\d)\b)", re.I)
    for m in pat.finditer(h):
        if m.group("full"):
            toks.append(("date", (m.group(2), m.group(3), m.group(4))))
        elif m.group("fy"):
            toks.append(("date", ("March", "31", m.group(6))))
        elif m.group("md"):
            toks.append(("md", (m.group(8), m.group(9))))
        else:
            toks.append(("yr", int(m.group(11))))
    if any(k == "md" for k, _ in toks):
        # Dates grouped over a row of years ("As of September 30, As of March 31," then "2026 2025 2026 2025 2024"): the last group's
        # "March 31, 2026" is a group and its first year, not a column of its own.
        flat: List[Tuple[str, object]] = []
        for k, v in toks:
            if k == "date":
                flat += [("md", (v[0], v[1])), ("yr", int(v[2]))]          # type: ignore[index]
            else:
                flat.append((k, v))
        toks = flat
    out: List[date] = []
    groups = [v for k, v in toks if k == "md"]
    if groups and all(k in ("md", "yr") for k, _ in toks):
        gi, prev = 0, None
        for k, v in toks:
            if k != "yr":
                continue
            if prev is not None and v > prev:
                gi += 1
            if gi >= len(groups):
                return []
            out.append(_date(groups[gi][0], groups[gi][1], str(v)))      # type: ignore[index]
            prev = v                                                       # type: ignore[assignment]
    else:
        out = [_date(*v) for k, v in toks if k == "date"]                  # type: ignore[misc]
    labels = []
    for d in out:
        if (d.month, d.day) == (3, 31):
            labels.append((f"financial year ended March 31, {d.year}", d))
        else:
            labels.append((f"{stub} ended {d:%B} {d.day}, {d.year}", d))
    return labels


def _value(tok: str) -> Optional[Decimal]:
    if tok == "-":
        return None
    neg = tok.startswith("(")
    v = Decimal(tok.strip("()").replace(",", ""))
    return -v if neg else v


def _unit(text: str) -> Optional[str]:
    m = UNIT.search(text or "")
    if not m:
        return None
    w = (m.group(1) or m.group(2)).lower().rstrip("s")
    return f"rupees {w}"


def section(pages: List[str]) -> Tuple[int, str]:
    """(page number, text) of the "Summary of Restated ... Financial Information" section, read to its Notes on that page and the next."""
    for i, t in enumerate(pages):
        m = re.search(r"summary\s+of\s+(the\s+)?(selected\s+financial\s+information\s+derived\s+from\s+the\s+)?restated[^\n]*financial", t or "",
                      re.I)
        if m and re.search(r"\b(Particulars|Metric)\b", (t or "")[m.end():], re.I):
            text = (t or "")[m.start():] + "\n" + (pages[i + 1] if i + 1 < len(pages) else "")
            end = re.search(r"\n\s*Notes?\s*:", text)
            return i + 1, text[:end.start()] if end else text
    raise BadAnswer("no 'Summary of Restated Financial Information' table in the abridged prospectus")


def parse(pages: List[str], key: str, link: str, digest: Optional[str] = None, company: Optional[str] = None) -> List[Figure]:
    """The figures of one abridged prospectus for the register's company `key`. BadAnswer when its section cannot be read by these rules, or when
    its first pages do not name `company` (a file name is no proof of whose document it is)."""
    if company and norm(company) not in norm(" ".join(pages[:2])):
        raise BadAnswer(f"the document's first pages do not name {company}: not its abridged prospectus")
    page, text = section(pages)
    hm = re.search(r"\b(Particulars|Metric)\b", text, re.I)
    assert hm is not None
    lines = text[hm.start():].splitlines()
    rows: List[Tuple[str, List[str]]] = []
    pending, skip = "", False
    pre, header = text[:hm.start()], ""                                        # the column headings start at "Particulars" / "Metric"
    for n, line in enumerate(lines):
        if rows and re.search(r"\b(Particulars|Metric)\b", line, re.I):
            pending, skip = "", True                                           # the headings repeated on the next page: not part of a label
            continue
        if rows and skip:
            if re.search(r"\d\s*$", line) and len(line.split()) >= 3 and VAL.match(line.split()[-1]) and VAL.match(line.split()[-2]) \
                    and VAL.match(line.split()[-3]):
                skip = False                                                   # the first row after the repeated headings
            elif not re.search(r"[a-z]", line) or re.search(rf"\b({MON_RE})\b|As at|ended|Financial Year|Fiscal|period|month", line, re.I):
                continue
            else:
                skip = False
        toks = line.split()
        vals: List[str] = []
        while toks and VAL.match(toks[-1]):
            vals.insert(0, toks.pop())
        if len(vals) >= 3 and toks:
            rows.append(((pending + " " + " ".join(toks)).strip(), vals))
            pending = ""
        elif len(vals) >= 3 and not toks and pending:
            rows.append((pending.strip(), vals))
            pending = ""
        elif not rows:
            header += "\n" + line
        else:
            pending = (pending + " " + line).strip()
    cols = periods(header)
    if len(cols) < 2:
        raise BadAnswer(f"the section's periods could not be read ({len(cols)} found)")
    sec_unit = _unit(header) or _unit(pre)
    figs: List[Figure] = []
    seen = set()
    for label, vals in rows:
        vals = vals[-len(cols):] if len(vals) >= len(cols) else vals
        if len(vals) != len(cols):
            continue
        unit = _unit(label) or sec_unit
        name = re.sub(r"^\s*\d{1,2}\.?\s+", "", label)                        # a serial number
        name = UNIT.sub("", name)
        name = re.sub(r"\(\d+\)|\(\s*[ivx]+\s*\)|[#*@^]+", "", name)            # footnote marks
        name = re.sub(r"\s+", " ", name).strip(" :-")
        for measure, words, rx in MEASURES:
            if measure in seen or not rx.search(name):
                continue
            if unit is None:
                raise BadAnswer(f"no unit stated for '{name}' in the section (never assumed)")
            seen.add(measure)
            for (plabel, end), tok in zip(cols, vals):
                v = _value(tok)
                if v is None:
                    continue
                m_key, m_words = measure, words
                if measure in STOCKS:
                    plabel = f"as at {end:%B} {end.day}, {end.year}"
                elif (end.month, end.day) != (3, 31):
                    # an interim period (three or six months) is its own measure, so "the newest figure" of a measure is always a full year
                    m_key, m_words = f"{measure}_interim", f"{words}, interim period"
                quote = f"Summary of Restated Financial Information: {name} ({unit}), {plabel}: {tok}"
                figs.append(Figure(company=key, measure=m_key, label=m_words, period=plabel, period_end=end, value=v, unit=unit,
                                   source_kind="offer_document", source_name=SOURCE, link=link, page=page, quote=quote, reader="sebi",
                                   source_sha=digest))
    if not {"revenue_from_operations", "total_income"} & seen or "profit_after_tax" not in seen:
        raise BadAnswer(f"the section gives no revenue or no profit row these rules can read (read: {sorted(seen) or 'none'})")
    return figs


async def read(http, names: Dict[str, str], listed: Dict[str, str], known_links: set) -> Reading:
    await robots.check(http, LIST)
    entries = listing((await http.get(LIST, conditional=False)).text)
    if not entries:
        raise BadAnswer("SEBI's list of draft offer documents shows no abridged prospectus (the page layout may have changed)")
    figs: List[Figure] = []
    unmatched: List[str] = []
    notes: List[str] = []
    cins: Dict[str, str] = {}
    seen: List[str] = []
    done = 0
    import pypdf
    for name, link in entries:
        key = names.get(norm(name))
        if key is None:
            if norm(name) not in listed:
                unmatched.append(name)
            continue
        if link in known_links or done >= MAX_DOCS:
            continue
        try:
            await robots.check(http, link)
            with tempfile.NamedTemporaryFile(suffix=".pdf") as fh:
                await http.download(link, fh, MAX_BYTES)
                # downloaded: it counts against MAX_DOCS and is remembered (a document that did not download is asked again another run)
                done += 1
                seen.append(link)
                fh.flush()
                fh.seek(0)
                hsh = hashlib.sha256()
                for chunk in iter(lambda: fh.read(65536), b""):
                    hsh.update(chunk)
                r = pypdf.PdfReader(fh.name)
                pages = [p.extract_text() or "" for p in r.pages]
            c = cin(pages, name)
            if c:
                cins[key] = c
            figs += parse(pages, key, link, hsh.hexdigest(), company=name)
        except (SourceError, ValueError) as e:
            notes.append(f"{name}: {e}")
    return Reading("sebi", period=None, link=LIST, figures=figs, unmatched=list(dict.fromkeys(unmatched)), note="; ".join(notes),
                   partial=bool(notes), cins=cins, seen=seen)
