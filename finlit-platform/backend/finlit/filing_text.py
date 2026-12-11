"""Task #365, re-check (28 Nov 2026): the words of an exchange filing, so its sentiment is read from what the filing says, not from the exchange's
subject line ("... has informed the Exchange about Credit Rating"), which carries no tone and made about 97% of filings read 0.00 Neutral.

Two sources, in this order, both stored in feed_items.lead (migration 152; `summary` stays the administrator's own note):
  1. at load time, the exchange's own description when it is longer than the stored title (the title is cut to 140 characters: feed.rows_from_announcements).
     The provider (FinEdge /corp-announcements) gives one text field, `description`; NSE's `attchmntText` or BSE's `MORE` do not reach this code;
  2. the nightly `filing-text` job (read_pending): for a filing with no lead, the first two pages of its PDF on the exchange's archive, with the letterhead,
     the addresses, the salutation, the subject and reference lines, the regulation preamble and the signature taken out (lead_of).

Being gentle with the exchanges: the polite fetcher of the earnings-call reader (earnings/transcripts.Fetcher: robots.txt obeyed, one request at a time with
a pause, a request budget, back-off on 429/503, a refused host is left alone for the run, https exchange hosts only, a byte cap), a capped number of PDFs a
run, newest first, a time budget; every outcome is kept in filing_reads, and a file that failed is tried again only days later (3, 9, 27 days; then never).
A scan with no text layer is kept as 'no_text' and never asked for again. Routine filings (sentiment.is_routine) are not fetched at all.

Task #469 (29 Nov 2026): a file NSE's archive refuses at nsearchives.nseindia.com is asked once at nsearchives.nseindia.in (transcripts.Fetcher.pdf).
The lead skips the cover letter's procedural sentences (_substance), so the model's first 128 tokens are the announcement; a lead taken with older
rules (filing_reads.rules is not LEAD_RULES) is read again once, and its new text hash makes news-sentiment score it again.
30 Nov 2026 (lead-3): more of the letter's furniture seen on the live NSE letters is left out (a wrapped regulation reference, a letterhead before a
regulation line, "Madam/ Sir", reference codes, "Sincerely yours", "sending herewith"), and a file refused at .com before the .in address was asked
is asked again at once, once (REFUSED_BEFORE_MIRROR)."""

from __future__ import annotations

import logging
import re
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import urlsplit

log = logging.getLogger("finlit.filing_text")

LEAD_MIN, LEAD_MAX = 600, 1200      # the lead: the opening paragraphs, cut at a sentence end after 600 characters, never more than 1,200
MIN_WORDS = 8                       # less than this after cleaning: the file has no readable text (a scan, a cover page)
PDF_PAGES = 2
PDF_CAP = 20 * 1024 * 1024          # a letter is well under 1 MB; a results filing with scanned pages reaches 17 MB (Adani Enterprises, 28 Oct 2026)
# Reports of a hundred pages and more, whose first two pages are a cover and a contents page: never fetched for a lead.
BIG_REPORT = re.compile(r"annual report|integrated report|sustainability report|business responsibility|\bbrsr\b|esg report|prospectus|offer document"
                        r"|letter of offer|draft red herring|red herring", re.I)
RETRY_DAYS = (3, 9, 27)             # a failed file is tried again after these many days; after the last, never
# Task #469 (29 Nov 2026): refused files in a row on one host before that host is left alone for the rest of the run, as the company brief does
# (task #328). One refused file used to stop the whole run before anything was recorded, so every run asked the same newest file first, was refused
# again (NSE's archive refuses some single files even through the relay) and stopped: no filing got its PDF lead, and the job said "up to date".
HOST_REFUSALS = 3

# ------------------------------------------------------------------ the exchange's longer description
_SPACE = re.compile(r"\s+")


def exchange_lead(description: Optional[str], title: Optional[str]) -> Optional[str]:
    """The exchange's own description when the stored title is a cut of it (more than 160 characters: feed.rows_from_announcements), else None."""
    d = _SPACE.sub(" ", description or "").strip()
    if len(d) <= 160:
        return None
    return _cut(d)


# ------------------------------------------------------------------ PDF text -> lead
# A line that is letterhead, an address, the addressee or the signature: dropped whole.
_DROP_LINE = re.compile(
    r"^(?:to,?|the (?:general )?manager\b.*|the secretary\b.*|the listing (?:department|compliance)\b.*|listing (?:department|compliance)\b.*|corporate relationship"
    r".*|dept\.? of corporate.*|department of corporate.*|kind attn.*|kind attention.*|attn\.?:.*|dear (?:sir|madam|sirs|shareholder|members?)\b.*|sir(?:s)?\s*/\s*madam.*"
    r"|ladies and gentlemen.*|bse limited.*|bse ltd.*|national stock exchange.*|the national stock exchange.*|phiroze jeejeebhoy.*|phiroze jejeebhoy.*|dalal street.*"
    r"|exchange plaza.*|plot no\.?.*|bandra[- ](?:kurla|\(e\)|east).*|g[- ]block.*|mumbai\s*-?\s*400\s?\d{3}.*|(?:scrip|stock|security|bse|nse) (?:code|symbol|id)\b.*"
    r"|symbol\s*[:-].*|isin\s*[:-].*|series\s*[:-].*|cin\s*[:-]?\s*[lu]\d.*|corporate identity number.*|corporate identification number.*|registered office.*|regd\.? office.*"
    r"|corporate office.*|secretarial department.*|tel\.?\s*(?:no\.?)?\s*[:+(\d].*|phone\s*[:+(\d].*|fax\s*[:+(\d].*|e-?mail\s*(?:id)?\s*[:].*|website\s*[:].*|www\.\S+"
    r"|kindly take (?:the )?(?:same|this|above|note).*|(?:we )?request you to take.*|please take (?:the )?(?:same|this|above|note).*|this is for your (?:kind )?information.*"
    r"|the above is for your.*|thanking you.*|thank you\.?|yours (?:faithfully|truly|sincerely).*|(?:for|for and on behalf of) [a-z0-9&.,()' -]{3,80}(?:limited|ltd\.?)\s*$"
    r"|company secretary.*|compliance officer.*|chief financial officer\s*$|(?:a|f)cs\s*(?:no\.?)?\s*:?\s*\d+.*|\((?:a|f)cs\s*(?:no\.?)?\s*:?\s*\d+\).*|membership no.*"
    r"|encl(?:\.|osure|osures)?\s*[:.]?.*|cc\s*:.*|page \d+ of \d+|an iso \d+.*|digitally signed by.*|date\s*:\s*\d{4}\.\d{2}\.\d{2}.*|place\s*:.*|date\s*:.*)$", re.I)
_DATE_LINE = re.compile(r"^(?:dated?\s*:?\s*)?(?:\d{1,2}(?:st|nd|rd|th)?[\s.,/-]+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?[\s.,/-]+(?:\d{1,2}(?:st|nd|rd|th)?,?\s*)?\d{4}$"
                        r"|^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}$", re.I)
_REF_LINE = re.compile(r"^(?:ref(?:erence)?\.?\s*(?:no\.?)?\s*[:.-]|our ref|sec/|lt/s&b/|[a-z]{2,6}/\d{2,4}\s*$"
                       # task #469 (lead-3): a letter's own reference code, alone or with its date ("CC/S&B/SD/2026-27/521  16.11.2026", SBI;
                       # "AXIS/CO/CS/559/2026-27"; "TCS/PR/SE/36/2026-27"): one word of three or more parts joined by "/", no spaces inside
                       r"|[a-z][a-z0-9&.:_-]*(?:/[a-z0-9&.:_ -]{0,3}[a-z0-9&.:_-]+){2,}(?:\s+\d{1,2}[./-]\d{1,2}[./-]\d{2,4})?\s*$)", re.I)
_SUBJECT = re.compile(r"^(?:sub(?:ject)?|re)\s*\.?\s*[:-]\s*", re.I)
# The regulation the letter is filed under: legal wording, not news ("Disclosure under Regulation 30 of the SEBI (LODR) Regulations, 2015 - Credit Ratings")
_REGULATION = re.compile(r"(?:(?:intimation|disclosure|submission|information|update)s?\s+(?:under|pursuant to|in terms of)\s+)?(?:the\s+)?(?:regulations?|reg\.?)\s*\d+[\w() ,/&-]{0,40}?"
                         r"(?:\s+(?:read with|and)\s+[^.;:–—]{0,160}?)?\s+of\s+(?:the\s+)?(?:securities and exchange board of india|sebi)\s*\([^)]{0,90}\)\s*(?:regulations?,?\s*(?:20\d\d)?)?"
                         r"(?:\s*\([^)]{0,30}\))?\s*(?:\(\s*\"?(?:sebi\s+)?(?:listing regulations|lodr|sebi lodr)\"?\s*\))?(?:\s*(?:as amended|,\s*as amended))?\s*", re.I)
_PREAMBLE = re.compile(r"^(?:(?:this is )?further to (?:our|the)[^.]{0,200}?,\s*|(?:pursuant to|in terms of|in compliance with|as required under|under)\b[^.]{0,320}?,?\s*)?"
                       r"(?:we (?:wish|would like|are pleased|hereby wish) to (?:inform|intimate|state|submit)(?: you)?(?: that)?|we hereby (?:inform|intimate|submit)(?: you)?(?: that)?"
                       r"|(?:this is to|please be) (?:inform|informed|intimate)(?:ed)?(?: you)?(?: that)?|we (?:inform|intimate) (?:you )?that)\s*[,:]?\s*", re.I)
_ENCLOSE = re.compile(r"(?:^|(?<=[.!?]\s))(?:we )?(?:enclose|are enclosing|attach|are attaching|have enclosed|please find (?:enclosed|attached|herewith))[^.]{0,220}\.\s*", re.I)
_URL = re.compile(r"\bhttps?://\S+|\bwww\.\S+|\S+@\S+\.\w+|\S*%[0-9a-f]{2}\S*|\S+\.html?\b|\S*_\S*_\S*", re.I)
_LINK = re.compile(r"[^.]*\b(?:link|weblink|url)\b[^.:]*\b(?:as follows|given below|is below|is here)\s*:?[^.]*?(?=\s[A-Z]|$)", re.I)


def _unspace(line: str) -> str:
    """'P u r s u a n t  t o  R e g u l a t i o n' (a letter-spaced PDF line) -> 'Pursuant to Regulation'."""
    toks = line.split(" ")
    words = [t for t in toks if t]
    if len(words) >= 6 and sum(len(w) == 1 for w in words) / len(words) > 0.7:
        return " ".join(w.replace(" ", "") for w in re.split(r" {2,}", line.strip()) if w.strip())
    return line


def _caps_name(line: str) -> bool:
    """A signature name or a logo's words ('SUBRAMANIAN NARAYAN', 'e LARSEN & TOUBRO'): a few words, all capitals, no figures."""
    words = [w for w in line.split() if len(w) > 1]
    return 1 <= len(words) <= 4 and " ".join(words).isupper() and not re.search(r"\d", line) and len(line) <= 40


_PIN = re.compile(r"[-–,]?\s*\b\d{3}\s?\d{3}\b\s*[,.]?\s*(?:\(?india\)?)?\.?$", re.I)     # "... Mumbai - 400 001, INDIA": an address line
_START = re.compile(r"^(?:dear (?:sir|madam|sirs|shareholders?|members?)\b|sir(?:s)?\s*/\s*madam|madam\s*/\s*sirs?\b|ladies and gentlemen|(?:sub(?:ject)?|re)\s*\.?\s*[:-]"
                    # task #469 (lead-3): a letter with neither a salutation nor a "Sub:" label opens its body with the regulation it is filed under
                    # (Sun Pharma: "Intimation under Regulation 30 of SEBI (...) – International Credit Ratings"); what comes before is the letterhead
                    r"|(?:intimation|disclosure)s?\s+(?:under|pursuant to|in terms of)\s+(?:the\s+)?reg(?:ulation)?s?\.?\s*\d)", re.I)
# The first line of a letter's body (case as written: a subject line that runs on starts in lower case or with its own words)
_BODY = re.compile(r"^(?:Pursuant|PURSUANT|In terms of|In compliance|In accordance|In pursuance|As required|As per|Further to|In continuation|With reference|"
                   r"This is|This has|We |WE |Please |Kindly |The Board|The Company|The Bank|The meeting|At the|On [A-Z0-9])")
_CLOSE = re.compile(r"^(?:thanking you|thank you|yours (?:faithfully|truly|sincerely)|sincerely|(?:with )?(?:warm|kind|best) regards|regards$|kindly take"
                    r"|(?:we )?request you to take|please take|for and on behalf of)", re.I)


# Task #469 (29 Nov 2026): more of the cover letter's own furniture, seen on NSE letters: the exchanges' codes in either order ("BSE Scrip Code: 532215"),
# the signatory's title, a table's header row, and a long one-line office address (the letterhead's footer: "Axis House, C-2, Wadia International
# Centre, Pandurang Budhkar Marg, Worli, Mumbai – 400 025.").
_DROP_MORE = re.compile(r"^(?:(?:bse|nse)\s+)?(?:scrip|stock|security)\s+(?:code|symbol|id)\b.*|^(?:bse|nse)\s+(?:scrip\s+)?(?:code|symbol)\b.*"
                        r"|^authori[sz]ed signatory\b.*|^(?:encl|enclosure)s?\b.*|^(?:company secretary|cs)\s*(?:&|and)\s*(?:compliance officer|chief compliance)\b.*"
                        # Task #469 (30 Nov 2026, lead-3), seen on the live NSE letters: the salutation written the other way round ("Madam/ Sir,",
                        # SBI; "Sir/ Ma'am", Bharti), the closings "Sincerely yours" and "With warm regards" (their signatory's name followed them into the
                        # lead) and a letterhead's "T.: +91-124-...".
                        r"|^madam\s*/\s*sirs?\b.*|^sirs?\s*/\s*ma['’]?am\b.*|^(?:dear\s+)?sir\s*/\s*madam\b.*|^sincerely(?:\s+yours)?\s*$"
                        r"|^(?:with\s+)?(?:warm|kind|best)\s+regards\s*$|^regards\s*$|^t\.?\s*:\s*\+?\d.*", re.I)
# The tail of a regulation reference that a PDF wrapped onto the next line after a dropped "REF.:" line ("REQUIREMENTS) REGULATIONS, 2015 (“SEBI LISTING REGULATIONS”)", Axis Bank's
# letters) or that _REGULATION left after a comma ("Regulations, 2015 (‘SEBI Listing Regulations’)", Bharti Airtel's): legal wording, never news. It
# was the first thing the model read on every Axis Bank letter of the live sample (30 Nov 2026). Taken off each paragraph, never as a whole line
# (a wrapped line inside a subject or a sentence is part of the regulation _REGULATION removes whole).
_REG_TAIL = re.compile(r"(?:^|(?<=[\s.,;:–—-]))(?:(?:and\s+)?disclosure\s+)?(?:requirements\s*\)\s*,?\s*)?regulations?\s*,?\s*20\d\d\b"
                       r"(?:\s*\(\s*[\"“”‘’']?\s*(?:sebi\s+)?(?:listing\s+regulations|lodr|sebi\s+lodr|listing\s+obligations[^)]{0,40})\s*[\"“”‘’']?\s*\))?"
                       r"(?:\s*,?\s*as amended(?: from time to time)?)?\s*[.,;]?", re.I)
_HEADER_WORDS = frozenset("sr sl s no no. name of the credit rating ratings agency agencies instrument instruments facility facilities type amount rs inr crore "
                          "crores cr in action actions outlook previous revised current existing date particulars details remarks nature sno sr.no "
                          "srno sl.no".split())


def _table_header(low: str) -> bool:
    """A table's header row ("Sr. No. Name of the Credit Rating Agency Instrument Rating Rating Action"): only the words such headers use."""
    words = re.findall(r"[a-z.]+", low.lower())
    return len(words) >= 4 and all(w.strip(".") in _HEADER_WORDS or w in _HEADER_WORDS for w in words)


def _boiler(line: str) -> bool:
    low = line.strip(" ,.;:").strip()
    return (not low or bool(_DROP_LINE.match(low)) or bool(_DROP_MORE.match(low)) or bool(_DATE_LINE.match(low)) or bool(_REF_LINE.match(low))
            or _caps_name(low) or (len(low) <= 3 and not low.isalnum()) or _table_header(low)
            or (bool(_PIN.search(low)) and (len(low) <= 80 or (len(low) <= 240 and low.count(",") >= 2))))


# ------------------------------------------------------------------ task #469: the letter's procedural sentences, not its news
# A lead that read "Pursuant to Regulation 30 ..., please find enclosed herewith the press release" scored exactly 0.00 however good or bad the news
# was, and the model reads only its first 128 tokens, so the substance must come first. Each sentence of the cleaned text is read on its own:
# the regulatory lead-in is taken off its front, and a sentence that only points at the filing, the website or the record is left out.
_LEADIN = re.compile(r"^(?:(?:this is )?(?:further|with reference|in continuation) to\b[^.]{0,200}?,\s*)?(?:(?:pursuant to|in terms of|in compliance with|in accordance with|"
                     r"as required (?:under|by)|as per|under|in pursuance of)\b[^.]{0,320}?\b(?:regulations?|reg\.|circulars?|lodr|act|rules|schedule [ivx]+|"
                     r"listing regulations|guidelines)\b[^,.;]{0,120}?,\s*)", re.I)
# "... read with SEBI Master Circular No. SEBI/HO/CFD/PoD2/CIR/P/0155 dated November 11, 2024": the circular a letter is filed under, legal wording
_CIRCULAR = re.compile(r"(?:\s*,?\s*(?:and|read with|along with|including)\s+)?(?:the\s+)?(?:sebi\s+(?:master\s+)?circulars?|master\s+circulars?)\b"
                       r"(?:\s+(?:no\.?|number)?\s*(?:[a-z0-9]+[/-])+[a-z0-9]+)?"
                       r"(?:\s+(?:dated|dt\.?)\s+(?:[a-z]+\s+\d{1,2},?\s+\d{4}|\d{1,2}(?:st|nd|rd|th)?\s+[a-z]+,?\s+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}))?"
                       r"(?:\s*(?:,\s*)?as amended(?: from time to time)?)?", re.I)
_PROCEDURAL = re.compile(
    r"\bplease find\b|\b(?:we )?(?:are )?(?:hereby )?(?:enclos|attach)(?:e|ing|ed)\b[^.]{0,40}\b(?:herewith|hereto|herein|copy|press release|details|"
    r"intimation|letter|disclosure|presentation|statement|annexure|outcome|newspaper)|\b(?:is|are|has been|have been)\s+(?:enclosed|attached)\b"
    r"|\b(?:send|submit|forward)(?:ing)?\s+(?:herewith|hereby|herein)\b|\bself[- ]explanatory\b|\bfor (?:the )?(?:kind )?information of (?:the )?(?:exchanges?|members)\b"
    r"|\b(?:state and declare|hereby (?:declare|confirm))\b[^.]{0,200}\b(?:true|correct|complete)\b"
    r"|\benclosed (?:as|at|herewith|please)\b|\b(?:annexure|annexed)\b[^.]{0,60}\b(?:enclosed|attached|herewith|below|hereto)\b"
    r"|\b(?:website|web-?site|weblink|web link)\b[^.]{0,120}\b(?:available|uploaded|hosted|placed|disseminated|accessed)\b"
    r"|\b(?:available|uploaded|hosted|placed|disseminated)\b[^.]{0,120}\b(?:website|web-?site|weblink)\b"
    r"|\btake (?:the )?(?:same|above|this|it|these)\b[^.]{0,40}\b(?:on )?(?:your )?records?\b|\bfor your (?:kind )?(?:information|reference|records)\b"
    r"|\b(?:details|information|disclosures?)\b[^.]{0,120}\b(?:as required|required under|prescribed|stipulated|in terms of)\b[^.]{0,240}"
    r"\b(?:annexure|enclosed|attached|given below|as under|below|herewith)\b"
    r"|\b(?:meeting|it)\b[^.]{0,80}\bcommenced at\b|\bconcluded at \d|\bcommenced at \d"
    r"|^(?:this|the said|the above) (?:intimation|disclosure|information|letter)\b[^.]{0,40}\b(?:is|are|will be|shall be|being)\b[^.]{0,30}\b(?:submitted|made|given|uploaded|available|disseminated|filed)\b", re.I)
_TITLED = re.compile(r"\b(?:titled|entitled|captioned|headlined|with the (?:title|heading)|under the (?:title|heading))\s*[:\-–]?\s*[\"“‘']\s*([^\"”’']{12,240}?)\s*[\"”’']", re.I)
_ABBREV = re.compile(r"(?:\b(?:rs|no|nos|ltd|pvt|co|inc|mr|mrs|ms|dr|sr|st|viz|vs|approx|reg|sec|cl|para|ref|dt|govt|dept|vide|i\.e|e\.g|u\.s|u\.k)|\b[A-Z])\.$", re.I)


def _sentences(text: str) -> List[str]:
    """The text cut into sentences (and at a colon before a capital: "... details of the rating: CRISIL has ..."), not after "Rs.", "No.", "Ltd."
    or an initial."""
    out: List[str] = []
    for piece in re.split(r"(?<=[.!?:])\s+(?=[\"“‘'(\[]?[A-Z0-9₹])", text):
        if out and _ABBREV.search(out[-1]):
            out[-1] = f"{out[-1]} {piece}"
        else:
            out.append(piece)
    return [s.strip() for s in out if s.strip()]


def _substance(text: str) -> str:
    """The cleaned text without its procedural sentences, each kept sentence without its regulatory lead-in ("Pursuant to Regulation 30 ..., ")
    and its "we wish to inform that". A sentence that points at an enclosure keeps the title it quotes ('... the press release titled "X"' -> "X.")."""
    kept: List[str] = []
    titles: List[str] = []                   # task #469 (lead-3): a quoted title kept here is the release's own headline on the next page: said once
    for s in _sentences(text):
        for t in titles:
            if s.lower().startswith(t.lower()):
                s = s[len(t):].lstrip(" .:-–—")
        s = _LEADIN.sub("", s).strip()
        s = _PREAMBLE.sub("", s).strip()
        s = re.sub(r"^(?:pursuant to|in terms of|in compliance with|in accordance with|as required under|under)(?:\s|and\b|the\b|read with\b)*[,;:]\s*",
                   "", s, flags=re.I).strip()                                  # what _REGULATION and _CIRCULAR leave: "Pursuant to , ..."
        if _PROCEDURAL.search(s):
            t = _TITLED.search(s)
            if not t:
                continue
            s = t.group(1).strip(" .,;:")
            titles.append(s)
            s += "."
        s = s.strip(" ,;")
        if len(re.findall(r"[A-Za-z]{2,}", s)) < 2:
            continue
        kept.append(s[:1].upper() + s[1:])
    return " ".join(kept)


def _cut(text: str) -> str:
    """At most LEAD_MAX characters, ended at a sentence end after LEAD_MIN when there is one."""
    t = _SPACE.sub(" ", text).strip()
    if len(t) <= LEAD_MAX:
        return t
    head = t[:LEAD_MAX]
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", head) if m.end() >= LEAD_MIN]
    return head[:ends[-1]].strip() if ends else head.rsplit(" ", 1)[0].strip()


def _lines(pages: Sequence[str]) -> List[str]:
    """The lines of the first pages, letter-spacing undone; the letterhead and the addressee before the salutation or the subject line are left out."""
    text = "\n".join(p or "" for p in pages[:PDF_PAGES]).replace("\x00", "").replace("\u00a0", " ")
    lines = [_SPACE.sub(" ", _unspace(raw.rstrip())).strip() for raw in text.splitlines()]
    start = next((i for i, ln in enumerate(lines[:80]) if _START.match(ln)), 0)
    return lines[start:]


def lead_of(pages: Sequence[str]) -> str:
    """The opening of a filing's own words from the text of its first pages, or "" when there is none (a scan, a cover page, only letterhead)."""
    paras: List[List[str]] = [[]]
    signing = 0                              # after "Yours faithfully": up to 3 short lines of the signature block (a name, a title) are not content
    subject = 0                              # lines of the subject line so far (task #469: it ends where the letter's body begins)
    for line in _lines(pages):
        if not line:
            subject = 0
            if paras[-1]:
                paras.append([])
            continue
        if _boiler(line):
            subject = 0
            if _CLOSE.match(line.strip(" ,.;:")):
                signing = 3
            if paras[-1]:
                paras.append([])
            continue
        # A name in the signature block ("Subramanian Narayan", "(Shima Devi)", "AGM (Company Secretary)"), or the company's name above it ("Tata Motors
        # Passenger Vehicles Limited (formerly Tata Motors Limited)"; task #469, lead-3).
        if signing and (re.fullmatch(r"(?:\(?[A-Z][a-zA-Z.'&-]*\)?\s?){1,4}", line)
                        or re.fullmatch(r"[A-Z][\w&.,()' -]{2,100}?\b(?:limited|ltd\.?)\)?", line, re.I)):
            signing -= 1
            continue
        signing = 0
        # Task #469: a PDF often gives no blank line between the subject and the body, so "Sub: ... Credit Rating" and "Pursuant to Regulation 30 ...,
        # we inform that ICRA has downgraded ..." became one "subject" paragraph, and the body's preamble was never taken off.
        if _SUBJECT.match(line):
            if paras[-1]:
                paras.append([])
            subject = 1
        elif subject and (_BODY.match(line) or subject >= 3):
            subject = 0
            paras.append([])
        elif subject:
            subject += 1
        paras[-1].append(line)
    out: List[str] = []
    seen = set()
    subjects: List[str] = []
    for lines in paras:
        p = " ".join(lines).strip()
        if not p:
            continue
        if _SUBJECT.match(p):              # the subject line: keep what it says, without the label and the regulation it is filed under
            p = _REG_TAIL.sub(" ", _CIRCULAR.sub(" ", _REGULATION.sub(" ", _SUBJECT.sub("", p)))).strip(" -–—:,.;")
            p = re.sub(r"^(?:(?:read with|and|along with)\b\s*)+", "", p, flags=re.I).strip(" -–—:,.;")
            p = re.sub(r"^(?:intimation|disclosure|submission|update)s?\s*(?:of|on|regarding|about|-|–|—)?\s*", "", p, flags=re.I).strip(" -–—:,.;")
            if len(p.split()) < 3:
                continue
            subjects.append(p)
            p += "."
        else:
            for sj in subjects:            # a press release repeats the letter's subject as its headline: said once
                if p.lower().startswith(sj.lower()):
                    p = p[len(sj):].lstrip(" .:-–—")
            p = _PREAMBLE.sub("", _REG_TAIL.sub(" ", _CIRCULAR.sub(" ", _REGULATION.sub(" ", p)))).strip().lstrip("-–— ")
            p = _ENCLOSE.sub("", p).strip()
            p = _LINK.sub("", p)
        p = _SPACE.sub(" ", _URL.sub("", p)).strip(" ,;")
        key = re.sub(r"\W+", "", p.lower())[:120]
        if len(p.split()) < 2 or key in seen:
            continue
        seen.add(key)
        out.append(p[:1].upper() + p[1:])
    lead = _cut(_substance(" ".join(out)))
    return lead if len(re.findall(r"[A-Za-z]{2,}", lead)) >= MIN_WORDS else ""


# ------------------------------------------------------------------ the nightly job
# Task #469: the version of lead_of's rules. A filing whose PDF lead was taken with other rules is read again (filing_reads.rules, migration 158),
# so a better lead replaces the cover letter's procedural sentences; the new text's hash makes news-sentiment score it again by itself.
LEAD_RULES = "lead-3"
PENDING_SQL = """
SELECT f.id, f.kind, f.title, f.category, f.link, f.lead FROM feed_items f LEFT JOIN filing_reads r ON r.feed_id = f.id
WHERE f.kind IN ('news', 'result', 'document') AND f.auto AND f.source = $1 AND coalesce(f.summary, '') = ''
  AND (f.lead IS NULL OR (f.lead_src = 'pdf' AND r.rules IS DISTINCT FROM $4))
  AND f.link ~* '^https://([a-z0-9-]+\\.)*(nseindia\\.(com|in)|bseindia\\.com)/' AND f.item_date >= $2
  AND (r.feed_id IS NULL OR (r.retry_after IS NOT NULL AND (r.retry_after <= now() OR (r.status = 'failed' AND r.tries = 1 AND r.reason ~ $5)))
       OR (r.status = 'ok' AND r.rules IS DISTINCT FROM $4))
ORDER BY f.item_date DESC, f.id DESC LIMIT $3"""
# Task #469 (30 Nov 2026): a file refused at nsearchives.nseindia.com before the job asked NSE's other address (#1136, 29 Nov 2026) was kept as failed with
# its 3-day wait, so the newest filings of the largest companies (L&T's order wins among them) had no PDF lead until about 2 Dec. Such a refusal is
# the only one whose stored reason ends at the .com refusal: since #1136 a refused NSE file is first asked at .in and its reason names what .in did
# ("...; nsearchives.nseindia.in refused it too"). Those files are asked again now, once, newest first in the same queue: the retry records the new
# reason (or reads the file) and its second try, so the row never matches again (tries = 1 makes "once" hold whatever the reason), and a
# further failure waits 9 days as before.
REFUSED_BEFORE_MIRROR = r"^refused: nsearchives\.nseindia\.com refused the request \((?:401|403)\)$"
SAVE_LEAD_SQL = "UPDATE feed_items SET lead = $2, lead_src = 'pdf' WHERE id = $1 AND (lead IS NULL OR lead_src = 'pdf')"
# A lead taken with older rules that the new rules find to be only the letter's furniture: removed, so the filing is Not scored instead of 0.00.
DROP_LEAD_SQL = "UPDATE feed_items SET lead = NULL, lead_src = NULL WHERE id = $1 AND lead_src = 'pdf'"


def retry_after(status: str, tries: int = 1) -> Optional[timedelta]:
    """When a file may be asked for again: a failure after 3, 9 and 27 days, then never; a read, a scan or a file too large: never."""
    if status != "failed" or tries > len(RETRY_DAYS):
        return None
    return timedelta(days=RETRY_DAYS[tries - 1])


async def _record(conn, feed_id: int, status: str, reason: Optional[str]) -> None:
    tries = int(await conn.fetchval("SELECT tries FROM filing_reads WHERE feed_id = $1", feed_id) or 0) + 1
    wait = retry_after(status, tries)
    rules = LEAD_RULES if status in ("ok", "no_text") else None    # the rules a lead was taken with; a failed read keeps the row's earlier rules
    if wait is None:
        await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, read_at, retry_after, rules) VALUES ($1, $2, $3, $4, now(), NULL, $5) "
                           "ON CONFLICT (feed_id) DO UPDATE SET status = EXCLUDED.status, tries = EXCLUDED.tries, reason = EXCLUDED.reason, read_at = now(), "
                           "retry_after = NULL, rules = coalesce(EXCLUDED.rules, filing_reads.rules)", feed_id, status, tries, reason, rules)
    else:
        await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, read_at, retry_after, rules) VALUES ($1, $2, $3, $4, now(), now() + $5::interval, $6) "
                           "ON CONFLICT (feed_id) DO UPDATE SET status = EXCLUDED.status, tries = EXCLUDED.tries, reason = EXCLUDED.reason, read_at = now(), "
                           "retry_after = EXCLUDED.retry_after, rules = coalesce(EXCLUDED.rules, filing_reads.rules)", feed_id, status, tries, reason, wait, rules)


async def read_pending(store, limit: int = 300, max_minutes: float = 20.0, fetcher: Any = None, lookback_days: int = 730,
                       clock=time.monotonic) -> Dict[str, Any]:
    """The `filing-text` job: the lead of up to `limit` filings with no lead, newest first, from the first pages of their PDFs, until `max_minutes`.
    Every outcome is kept (filing_reads); the next run continues with the next filings. A routine filing is not fetched (it is not scored).
    Task #469: a filing whose PDF lead was taken with older rules (filing_reads.rules is not LEAD_RULES) is read again the same way."""
    from .earnings import transcripts as T
    from .feed import FILING_SOURCE
    from .sentiment import is_routine, load_routine

    t0 = clock()
    await load_routine(store)      # task #469: the team's routine category table (never raises; the built-in list when it cannot be read)
    since = date.today() - timedelta(days=lookback_days)
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(PENDING_SQL, FILING_SOURCE, since, limit * 3, LEAD_RULES, REFUSED_BEFORE_MIRROR)     # routine ones are skipped below, so a few more are asked for
    wanted = [r for r in rows if not is_routine(r["kind"], r["category"], r["title"])
              and not BIG_REPORT.search(f"{r['category'] or ''} {r['title'] or ''}")]
    todo = wanted[:limit]
    counts = {"read": 0, "noText": 0, "failed": 0, "tooLarge": 0, "fromStore": 0, "skipped": len(rows) - len(wanted),
              "reread": 0, "leadChanged": 0}   # skipped: routine filings and big reports
    keep = {r["id"] for r in wanted}
    skipped = [r["id"] for r in rows if r["id"] not in keep]
    if skipped:     # recorded, so they never take the places of the filings to read in later runs
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO filing_reads (feed_id, status, tries, reason, read_at, retry_after) "
                               "SELECT u, 'skipped', 0, 'routine filing or a long report: not fetched', now(), NULL FROM unnest($1::bigint[]) AS u "
                               "ON CONFLICT (feed_id) DO NOTHING", skipped)
    reasons: Dict[str, int] = {}
    stop: Optional[str] = None
    own = fetcher is None
    f = fetcher or T.Fetcher(budget=limit + 20)
    done = 0
    refusals: Dict[str, int] = {}            # refused files in a row, per host
    given_up: Dict[str, str] = {}            # host -> why it is not asked again in this run (robots.txt, or HOST_REFUSALS refusals in a row)
    counts["refused"] = counts["hostLeft"] = 0
    try:
        for r in todo:
            if (clock() - t0) / 60 >= max_minutes:
                stop = f"time budget of {max_minutes:g} min used"
                break
            host = (urlsplit(T.Fetcher.canonical(r["link"] or "")).hostname or "").lower()
            if host in given_up:                                    # not recorded: it keeps its place for the next run, newest first
                counts["hostLeft"] += 1
                continue
            pages: Optional[List[str]] = None
            try:
                from .ask import docstore                          # a presentation or transcript another job already read: no new request
                pages = await docstore.get_pages(store, r["link"])
            except Exception:
                pages = None
            if pages:
                counts["fromStore"] += 1
            status, reason = "ok", None
            if not pages:
                try:
                    pdf = await f.pdf(r["link"], cap=PDF_CAP)
                    pages = T.extract_pages(pdf, max_pages=PDF_PAGES)
                except T.BudgetSpent:
                    stop = "request budget used"
                    break
                except T.Blocked as e:
                    msg = str(e)
                    if "robots.txt" in msg:                         # the host's own rules: nothing more is asked of it this run; this file is not blamed
                        given_up[host] = msg
                        counts["hostLeft"] += 1
                        continue
                    # One file refused (401/403): kept as failed, so it is asked again only after 3, 9 and 27 days and never again takes the first
                    # place of the next run; the host is asked for the next file, and left for the run only after HOST_REFUSALS refusals in a row.
                    blocked = getattr(f, "blocked", None)
                    if isinstance(blocked, dict):          # task #469: also NSE's other archive address, asked for this file too (not when robots.txt)
                        for h in (host, T.ARCHIVE_MIRROR.get(host)):
                            if h and "robots.txt" not in blocked.get(h, ""):
                                blocked.pop(h, None)
                    refusals[host] = refusals.get(host, 0) + 1
                    counts["refused"] += 1
                    status, reason = "failed", f"refused: {msg}"
                    if refusals[host] >= HOST_REFUSALS:
                        given_up[host] = f"{host} refused {HOST_REFUSALS} files in a row ({msg})"
                except T.FetchFailed as e:
                    status, reason = ("too_large", str(e)) if "larger than the cap" in str(e) else ("failed", str(e))
                except Exception as e:                              # a broken file never stops the run
                    status, reason = "failed", type(e).__name__
            if not (reason or "").startswith("refused: "):
                refusals[host] = 0
            lead = lead_of(pages or []) if status == "ok" else ""
            if status == "ok" and not lead:
                status, reason = "no_text", "no readable text on the first pages (a scan or a cover page)"
            old = r["lead"]                                        # task #469: a PDF lead taken with older rules, read again
            if old and status in ("ok", "no_text"):
                counts["reread"] += 1
                counts["leadChanged"] += int((lead or None) != old)
            async with store.pool.acquire() as conn:
                if lead:
                    await conn.execute(SAVE_LEAD_SQL, r["id"], lead)
                elif old and status == "no_text":                  # the new rules find only the letter's furniture: Not scored, never 0.00
                    await conn.execute(DROP_LEAD_SQL, r["id"])
                await _record(conn, r["id"], status, (reason or "")[:200] or None)
            key = {"ok": "read", "no_text": "noText", "failed": "failed", "too_large": "tooLarge"}[status]
            counts[key] += 1
            if reason and status == "failed":
                reasons[reason[:60]] = reasons.get(reason[:60], 0) + 1
            done += 1
    finally:
        if own:
            await f.aclose()
    left = max(0, len(todo) - done)
    counts["fromOtherHost"] = int(getattr(f, "from_mirror", 0) or 0)     # task #469: read at nsearchives.nseindia.in after .com refused them
    res: Dict[str, Any] = {"status": "ok", "pending": len(todo), "tried": done, **counts, "left": left, "failures": dict(sorted(reasons.items(), key=lambda x: -x[1])[:5]),
                           "minutes": round((clock() - t0) / 60, 1)}
    if given_up and not stop:
        stop = "; ".join(f"host left for this run: {why}" for why in given_up.values())
    if stop:
        res["stopReason"] = stop + ("; the next run continues" if left or counts["hostLeft"] else "")
    if given_up or (counts["refused"] and not counts["read"]):     # the exchange refused us: degraded with the reason, never "up to date"
        res["status"] = "partial"
        res["why"] = (f"{counts['read']} of {len(todo)} filings got their PDF lead; "
                      + ("; ".join(given_up.values()) if given_up else f"{counts['refused']} files were refused")
                      + " (a 403 is asked again through the exchange relay when one is set, and an NSE file at NSE's other archive "
                      "address, nsearchives.nseindia.in); the next run continues")
    return res
