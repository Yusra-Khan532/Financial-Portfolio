"""The rules of the offer documents (task #927): whose document it is, which one it is, and which sites may be asked. Text in, answer out."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Iterable, List, NamedTuple, Optional, Tuple
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

TYPES = ("DRHP", "UDRHP", "RHP", "DRAFT PROSPECTUS", "PROSPECTUS")          # oldest to newest in an issue's life (a draft prospectus takes the DRHP's place)
STAGE = {"DRHP": 0, "DRAFT PROSPECTUS": 0, "UDRHP": 1, "RHP": 2, "PROSPECTUS": 3}
BUTTON_FIRST = ("DRHP", "UDRHP", "DRAFT PROSPECTUS", "RHP", "PROSPECTUS")   # what the button opens: the DRHP when it is held

# ------------------------------------------------------------------------------------------------ the approved sites
SOURCES = {"sebi.gov.in": "SEBI", "nseindia.com": "NSE", "nseindia.in": "NSE", "bseindia.com": "BSE", "bsesme.com": "BSE SME", "startupsbse.com": "BSE", "chittorgarh.net": "Chittorgarh",
           "chittorgarh.com": "Chittorgarh", "investorgain.com": "InvestorGain"}
# SEBI-registered merchant bankers whose own sites hold their issues' documents (each seen as a link in the IPO records, 1 Jan 2027).
LEAD_MANAGERS = {
    "jmfl.com": "JM Financial", "hemsecurities.com": "Hem Securities", "axiscapital.co.in": "Axis Capital", "mefcomcap.in": "Mefcom Capital Markets",
    "iiflcapital.com": "IIFL Capital", "choiceindia.com": "Choice Capital Advisors", "fedsec.in": "Fedex Securities", "corpwis.com": "Corpwis Advisors",
    "icicisecurities.com": "ICICI Securities", "intensivefiscal.com": "Intensive Fiscal Services", "holaniconsultants.co.in": "Holani Consultants",
    "sarthi.in": "Sarthi Capital Advisors", "affinityglobalcap.in": "Affinity Global Capital", "iskadvisors.com": "ISK Advisors",
    "vatsacapitalventure.com": "Vatsa Capital Venture", "afsl.co.in": "Aryaman Financial Services", "socradamus.in": "Socradamus Capital",
    "getfive.in": "Getfive Advisors", "kreocapital.com": "Kreo Capital", "finaaxcapital.com": "Finaax Capital Advisors", "indcap.in": "Indcap Advisors",
    "shcapl.com": "Smart Horizon Capital Advisors", "finshoregroup.com": "Finshore Management Services", "emkayglobal.com": "Emkay Global",
    "gyrcapitaladvisors.com": "GYR Capital Advisors", "rarever.in": "Rarever Financial Advisors", "kotak.com": "Kotak Mahindra Capital",
    "wealthminenetworks.com": "Wealth Mine Networks", "motilaloswalgroup.com": "Motilal Oswal", "nuvama.com": "Nuvama", "damcapital.in": "DAM Capital",
    "sbicaps.com": "SBI Capital Markets", "pantomathgroup.com": "Pantomath Capital Advisors", "equirus.com": "Equirus Capital",
    # each the site of a lead manager that the same IPO record names
    "serencapital.in": "Seren Capital", "cumulativecapital.group": "Cumulative Capital", "sobhagyacapital.com": "Sobhagya Capital Options",
    "fintellectualadvisors.com": "Fintellectual Corporate Advisors", "suncapitalservices.co.in": "Sun Capital Advisory Services", "indorient.in": "Indorient Financial Services",
    "beelinemb.com": "Beeline Capital Advisors", "aftertrade.in": "Aftertrade Broking", "synfinx.com": "Synfinx Capital", "khambattasecurities.com": "Khambatta Securities",
    "marwadichandaranagroup.com": "Marwadi Chandarana Intermediaries Brokers", "3dcsl.com": "3Dimension Capital Services", "ifinservices.in": "Interactive Financial Services",
    "capitalsquare.in": "Capital Square Advisors", "kslindia.com": "Khandwala Securities", "ccvindia.com": "Corporate Capital Ventures",
}
_SECOND = {"co", "com", "gov", "net", "org", "ac", "nic", "edu"}


def host_of(url: Any) -> str:
    try:
        return (urlsplit(str(url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def site_of(url_or_host: Any) -> str:
    """The registrable part of an address or a host name: www.sebi.gov.in -> sebi.gov.in."""
    s = str(url_or_host or "").strip().lower()
    h = host_of(s if "//" in s else "https://" + s)
    p = h.split(".")
    if len(p) < 2:
        return h
    return ".".join(p[-3:] if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in _SECOND else p[-2:])


def source_name(url: str, company_site: Optional[str] = None) -> Optional[str]:
    """The name of an approved site, None for a site that is not approved: SEBI, the exchanges, our data source, the lead managers listed here, and
    the company's own website as its IPO record gives it."""
    site = site_of(url)
    if site in SOURCES:
        return SOURCES[site]
    if site in LEAD_MANAGERS:
        return LEAD_MANAGERS[site]
    return "the company's website" if company_site and site and "." in site and site == site_of(company_site) else None


def allowed(url: str, company_site: Optional[str] = None) -> bool:
    """https on its own port, no user name in it, and an approved site. Asked again for every redirect."""
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.port in (None, 443) and not p.username and not p.password and bool(source_name(url, company_site))
    except ValueError:
        return False


def https(url: Any) -> str:
    """A link as we keep it: trimmed, spaces escaped, and https (the sites above all answer on https)."""
    u = str(url or "").strip().replace(" ", "%20")
    return "https://" + u[7:] if u.lower().startswith("http://") else u


def unwrap(url: str) -> str:
    """SEBI shows a PDF as /web/?file=<the PDF's address>: the inner address."""
    q = parse_qs(urlsplit(url).query).get("file")
    return urljoin(url, unquote(q[0])) if q and ".pdf" in q[0].lower() else url


# ------------------------------------------------------------------------------------------------ names
_NOISE = {"limited", "ltd", "private", "pvt", "the", "co", "company", "india", "ipo"}


def words(name: Any) -> List[str]:
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"\(\s*i\s*\)", " ", str(name or "").lower()).replace("&", " and ").replace("’", "'").replace("'", "")).split()


def name_key(name: Any) -> str:
    """A company's name for an exact match: small letters, no spaces or punctuation, without Limited, Private, India and the like."""
    return "".join(w for w in words(name) if w not in _NOISE)


_LEGAL = re.compile(r"^(.*?)\b(?:limited|ltd)\b", re.I)


def names_on(text: str) -> List[str]:
    """The keys of the company names printed on a page, each a line (or two lines joined) ending in Limited."""
    lines = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"[\r\n]+", text or "")]
    lines = [x for x in lines if x]
    out = []
    for i, x in enumerate(lines):
        for t in (x, lines[i - 1] + " " + x if i else "", " ".join(lines[i - 2:i]) + " " + x if i > 1 else ""):
            m = _LEGAL.match(t)
            if m and m.group(1).strip():
                out.append(name_key(m.group(1)))
    return out


def names_company(text: str, name: Any) -> bool:
    """Whether the page names exactly this company: a line ending in Limited, or a line that is the name itself (an InvIT or a REIT has no Limited). A
    name that is only part of a longer one ("Steel" in "Tata Steel Limited") does not count."""
    k = name_key(name)
    return len(k) >= 2 and (k in names_on(text) or len(k) >= 6 and any(name_key(x) == k for x in re.split(r"[\r\n]+", text or "")))


# ------------------------------------------------------------------------------------------------ what the first page says
_TITLE = re.compile(r"(?P<add>\b(?:addendum|corrigendum)\b)|(?P<abr>\babridged\s+prospectus\b)|(?P<udrhp>\bupdated\s+draft\s+red\s+herring\s+prospectus\b)"
                    r"|(?P<drhp>\bdraft\s+red\s+herring\s+prospectus\b)|(?P<rhp>\bred\s+herring\s+prospectus\b)|(?P<dp>\bdraft\s+(?:offer\s+document|prospectus)\b)"
                    r"|(?P<p>\bprospectus\b)", re.I)
_KIND = {"udrhp": "UDRHP", "drhp": "DRHP", "rhp": "RHP", "dp": "DRAFT PROSPECTUS", "p": "PROSPECTUS"}
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
_MON = "|".join(m[:3] + "(?:" + m[3:] + ")?" if len(m) > 3 else m for m in _MONTHS) + "|sept"
_DATE = re.compile(rf"\b(?P<m1>{_MON})\.?\s+(?P<d1>\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(?P<y1>20\d\d)\b|\b(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?(?P<m2>{_MON})\.?\s*,?\s*(?P<y2>20\d\d)\b", re.I)


# A date in figures ("16.10.2026"), the day first as India writes it. Read only right after the word "Dated": elsewhere such figures are other things.
_DATE_FIGURES = re.compile(r"(\d{1,2})[./-](\d{1,2})[./-](20\d\d)\b")


class Cover(NamedTuple):
    doc_type: Optional[str]      # None when no title was read
    dated: Optional[date]
    not_full: Optional[str]      # "addendum" or "abridged prospectus": not the document itself


def _outside_brackets(text: str) -> str:
    """The page without what stands in brackets: "(Please scan this QR code to view the Draft Abridged Prospectus)" is not the title."""
    for _ in range(3):
        text = re.sub(r"[(\[][^()\[\]]{0,600}[)\]]", " ", text)
    return text


def _day(m: "re.Match[str]") -> Optional[date]:
    mon = (m.group("m1") or m.group("m2")).lower()[:3]
    try:
        return date(int(m.group("y1") or m.group("y2")), [x[:3] for x in _MONTHS].index(mon) + 1, int(m.group("d1") or m.group("d2")))
    except ValueError:
        return None


def _dated(after: str) -> Optional[date]:
    """The date a cover carries: the one after "Dated", else the first one written in words."""
    d = re.search(r"\bdated?\b\s*[:\-–]?\s*", after, re.I)
    if d:
        rest = after[d.end():]
        hit, fig = _DATE.match(rest), _DATE_FIGURES.match(rest)
        if hit:
            return _day(hit)
        if fig:
            try:
                return date(int(fig.group(3)), int(fig.group(2)), int(fig.group(1)))
            except ValueError:
                return None
    hit = _DATE.search(after)
    return _day(hit) if hit else None


TOP = 40        # a title stands in the first lines of its page


def read_cover(text: str) -> Cover:
    """Which document a page says it is, and the date it carries ("Dated: June 27, 2025", or the first date after the title). A title is a line of its
    own near the top, or stands in capitals; the same words inside a sentence ("... specified in this Red Herring Prospectus") are not one."""
    lines = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"[\r\n]+", _outside_brackets(text or "")) if x.strip()]
    for i, line in enumerate(lines[:TOP]):
        two = f"{line} {lines[i + 1]}" if i + 1 < len(lines) else line       # DRAFT RED HERRING / PROSPECTUS, on two lines
        for t in (line, two):
            m = _TITLE.search(t)
            if not m:
                continue
            alone = m.start() <= 2 and re.match(r"(?:\s*[-–—]?\s*(?:i{1,3}|[123])\b)?\W*(?:$|dated?\b|(?:" + _MON + r")\b|\d{1,2}\b)", t[m.end():], re.I)
            if not alone and not (m.group(0).isupper() and len(t) < 160):
                continue
            if t is line and len(lines) > i + 1 and m.group("dp") is None and m.end() == len(t) and _TITLE.match(two) and _TITLE.match(two).end() > m.end():  # type: ignore[union-attr]
                continue
            if m.group("add") or m.group("abr"):
                return Cover(None, None, "addendum" if m.group("add") else "abridged prospectus")
            after = (t[m.end():] + " " + " ".join(lines[i + (1 if t is line else 2):i + 8]))[:300]
            return Cover(_KIND[str(m.lastgroup)], _dated(after), None)
    # A cover laid out in boxes can give its corner last: the title then stands far down the page's text, still a line of its own with "Dated ..." under it.
    for line, below in zip(lines[TOP:], lines[TOP + 1:]):
        m = _TITLE.fullmatch(line)
        if m and re.match(r"dated\b", below, re.I):
            if m.group("add") or m.group("abr"):
                return Cover(None, None, "addendum" if m.group("add") else "abridged prospectus")
            return Cover(_KIND[str(m.lastgroup)], _dated(below), None)
    return Cover(None, None, None)


def judge(pages: List[str], name: Any, site: Optional[str] = None) -> Tuple[Cover, bool, str]:
    """What the first pages of a document say, together: (title and date, whether they name this company, a name they do carry). A cover is often a
    picture at its top; the same title then stands in words on the next page. The company is named by its name, or by its own web address (as its IPO
    record gives it) on a page that carries its name in an address too (cs@oswalcables.com, under a name drawn as a picture)."""
    covers = [read_cover(p) for p in pages]
    cover = next((c for c in covers if c.doc_type and c.dated), None) or next((c for c in covers if c.doc_type or c.not_full), None) or Cover(None, None, None)
    if covers and covers[0].not_full:
        cover = covers[0]
    ours = any(names_company(p, name) for p in pages)
    home, key = site_of(site) if site else "", name_key(name)
    if not ours and "." in home and len(key) >= 6:
        ours = any(re.search(rf"(?<![a-z0-9-]){re.escape(home)}(?![a-z0-9-])", p.lower()) and key in re.sub(r"[^a-z0-9]", "", p.lower()) for p in pages)
    return cover, ours, next((n for p in pages for n in names_on(p)), "")


def title_type(title: str) -> Optional[str]:
    """The type a SEBI list's title or a link's words name: "Zepto Limited - UDRHP-I" -> UDRHP; None for an addendum, a corrigendum or an abridged one."""
    t = re.sub(r"[_\-–]+", " ", unquote(title or ""))
    if re.search(r"addend|corrigend|abridged|\bnotice\b|advertis|\bad\b", t, re.I):
        return None
    for rx, kind in ((r"\bu\s*drhp\b|updated draft red herring", "UDRHP"), (r"\bdrhp\b|draft ?red ?herring", "DRHP"), (r"\brhp\b|red ?herring", "RHP"),
                     (r"\bdraft ?prospectus\b", "DRAFT PROSPECTUS"), (r"\bprospectus\b", "PROSPECTUS")):
        if re.search(rx, t, re.I):
            return kind
    return None


def newest_first(docs: Iterable[dict]) -> List[dict]:
    """An issue's documents, the newest first: by stage, then by the date each carries."""
    return sorted(docs, key=lambda d: (STAGE[d["doc_type"]], d.get("filing_date") or date.min), reverse=True)


RANK = {"record": 0, "calendar": 1, "sebi": 2, "company": 3, "manager": 4}      # the order in which the task asks for the sources


def best(docs: Iterable[dict]) -> List[dict]:
    """One readable document of each type: the latest by its own date, then the source asked first. Newest stage first."""
    held: dict = {}
    for d in docs:
        if d["status"] != "ok":
            continue
        k: Tuple = (-(d.get("filing_date") or date.min).toordinal(), RANK.get(d["found_by"], 9), d["id"])
        if d["doc_type"] not in held or k < held[d["doc_type"]][0]:
            held[d["doc_type"]] = (k, d)
    return newest_first(x[1] for x in held.values())
