"""Which group a question asks about, and whether a line names one of its members (task #873, A12b's must-pass answers of 23 Dec 2026).

A correct answer to "Which IT services companies grew revenue fastest?" names Persistent Systems and Mphasis, never "IT services companies";
one to "each Nifty IT stock" names Infosys and TCS; one to "which sectors moved into confirmed strength" names Capital Goods and Realty. The
on-topic test (ask/ontopic.py) counts the group's own words as said when a line names a member that truly belongs to the asked group: a company
listed in FinLit's Learn report of that industry (the packaged deep reports' company links), a stock of the named NSE sector index (its industry's
companies), or a sector or industry by its Learn title for "sectors" or "industries". A member of another group never counts (Sona BLW is no IT
company). Pure over the packaged reports, read once: tested."""
from __future__ import annotations

import functools
import json
import re
from pathlib import Path
from typing import Dict, FrozenSet, List, Optional, Set, Tuple

_DEEP = Path(__file__).resolve().parents[1] / "learn" / "data" / "deep"
_ANCHOR = re.compile(r'href=\\?"/stocks/([A-Z][A-Z0-9&-]{1,19})\\?">([^<]{2,80})</a>')
# first words that name a business group, not one company: "Tata Motors" and "Tata Consultancy Services" are two companies
_HOUSE = {"tata", "bajaj", "mahindra", "hindustan", "indian", "state", "bharat", "adani", "jsw", "aditya", "birla", "godrej", "reliance", "larsen",
          "hdfc", "icici", "sbi", "axis", "kotak", "national", "the", "new", "great", "jindal", "torrent", "united", "india", "shree", "sri"}
_TITLE_DROP = {"and", "&", "-", "other", "others", "allied", "equipment", "equipments", "product", "products", "services", "service", "industries",
               "industry", "activities", "related", "diversified", "misc", "miscellaneous"}
# NSE sector indices and the industry words FinLit's industry lookup (ask/ownreports) reads for them
_NIFTY = {"it": "IT companies", "bank": "banks", "psu bank": "public sector banks", "private bank": "private banks", "pharma": "pharma companies",
          "healthcare": "healthcare companies", "auto": "automobile makers", "fmcg": "FMCG companies", "metal": "metal companies",
          "realty": "realty companies", "media": "media companies", "energy": "oil and gas companies", "oil & gas": "oil and gas companies",
          "financial services": "banks", "consumer durables": "consumer durables companies", "chemicals": "chemicals companies"}
_NIFTY_RX = re.compile(r"\bnifty\s+(" + "|".join(sorted((re.escape(k) for k in _NIFTY), key=len, reverse=True)) + r")\b", re.I)
_SECTORS_RX = re.compile(r"\b(sectors|industries)\b", re.I)

_DOCS: List[Tuple[str, str, FrozenSet[str], FrozenSet[str]]] = []      # (key, title, member name keys, member symbols)


def _key_of(doc_id: str) -> str:
    return re.sub(r"^A-[A-Z]-", "", doc_id or "")


def _name_key(name: str) -> Optional[str]:
    """The words a line names a company by, as written: its first word, or its first two when the first is a business house or short
    ("Tata Motors", "Sona BLW"). Matched as a proper noun (a capital first), so "Persistent" is the company and "persistent" a word."""
    name = re.sub(r"^open the\s+|\s+report$", "", name.strip(), flags=re.I)
    if not name or name.lower().startswith("company"):
        return None
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9&.'-]*", name)
    if not words:
        return None
    if (words[0].lower() in _HOUSE or len(words[0]) < 4) and len(words) > 1:
        return words[0] + " " + words[1]
    return words[0] if len(words[0]) >= 4 else None


def _docs() -> List[Tuple[str, str, FrozenSet[str], FrozenSet[str]]]:
    if not _DOCS:
        for f in sorted(_DEEP.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            raw = json.dumps(d)
            keys: Set[str] = set()
            syms: Set[str] = set()
            for sym, name in _ANCHOR.findall(raw):
                syms.add(sym)
                k = _name_key(name)
                if k:
                    keys.add(k)
            _DOCS.append((_key_of(d.get("doc_id", "")), d.get("title") or "", frozenset(keys), frozenset(syms)))
        common = _common_words()
        for i, (k, t, n, sy) in enumerate(_DOCS):
            _DOCS[i] = (k, t, frozenset(x for x in n if " " in x or x.lower() not in common), sy)
        _DOCS.append(("", "", frozenset(), frozenset()))       # read once, even with no report packaged
    return [x for x in _DOCS if x[0]]


@functools.lru_cache(maxsize=1024)
def _common_words() -> Set[str]:
    """Words no single-word company key may be: the on-topic test's common, finance and asking words and every Learn title's words ("Steel",
    "Power", "Cement" begin company names too)."""
    from . import ontopic as O
    out = set(O._GENERIC) | set(O._FINANCE) | set(O._FRAME) | set(O._MEASURES)
    for _, t, _, _ in _DOCS:
        out |= {w.lower() for w in re.findall(r"[A-Za-z]+", t)}
        out |= {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]+", t)}
    return out


@functools.lru_cache(maxsize=1024)
def _title_words(title: str) -> FrozenSet[str]:
    from .ontopic import _words
    return frozenset(w for w in _words(title.replace("-", " ")) if w not in _TITLE_DROP)


def _members_of(keys: Set[str]) -> Tuple[FrozenSet[str], FrozenSet[str]]:
    """The companies of these industries and every industry under them."""
    names: Set[str] = set()
    syms: Set[str] = set()
    for k, _, n, s in _docs():
        if any(k == x or k.startswith(x + "--") for x in keys):
            names |= n
            syms |= s
    return frozenset(names), frozenset(syms)


@functools.lru_cache(maxsize=4096)
def asked_groups(question: str) -> List[Tuple[FrozenSet[str], FrozenSet[str], FrozenSet[str]]]:
    """[(the question's words naming the group, member name keys, member symbols)]: one per group the question asks about."""
    from . import ownreports
    from .ontopic import _words
    q = " ".join((question or "").split())
    out = []
    qw = _words(q)
    keys: Set[str] = set()
    hit = ownreports.any_industry_of(q)
    span: Set[str] = set()
    if hit:
        keys.add(_key_of(hit[0]))
        for _, _, rx in ownreports.INDUSTRIES + ownreports.WIDE:
            for m in rx.finditer(q):
                span |= _words(m.group(0)) | set(re.findall(r"[a-z]+", m.group(0).lower()))
    for k, title, _, _ in _docs():                         # the industry by its Learn title ("auto component makers": Auto Components)
        tw = _title_words(title)
        if tw and tw <= qw and k.count("--") >= 1:
            keys.add(k)
            span |= tw
    if keys:
        names, syms = _members_of(keys)
        out.append((frozenset(span), names, syms))
    m = _NIFTY_RX.search(q)
    if m:
        h = ownreports.any_industry_of(_NIFTY[m.group(1).lower()])
        if h:
            names, syms = _members_of({_key_of(h[0])})
            out.append((frozenset(_words(m.group(0)) | set(re.findall(r"[a-z]+", m.group(0).lower()))) | (qw & {"stock", "company", "share"}),
                        names, syms))
    m = _SECTORS_RX.search(q)
    if m:
        titles = frozenset(t for k, t, _, _ in _docs() if t and k.count("--") <= 1)
        out.append((frozenset(_words(m.group(0))), titles, frozenset()))
    return out


@functools.lru_cache(maxsize=4096)
def _member_rx(names: FrozenSet[str], syms: FrozenSet[str]) -> Tuple[Optional[re.Pattern], Optional[re.Pattern]]:
    by_name = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(sorted((re.escape(n) for n in names), key=len, reverse=True)) + r")(?![A-Za-z0-9])", re.I) if names else None
    keep = [s for s in syms if len(s) >= 3 and s.isalpha()]
    by_sym = re.compile(r"\b(?:" + "|".join(sorted(keep, key=len, reverse=True)) + r")\b") if keep else None
    return by_name, by_sym


def names_member(text: str, names: FrozenSet[str], syms: FrozenSet[str]) -> bool:
    """The text names one of the members: a company by its name words, or its NSE symbol written in capitals ("TCS")."""
    by_name, by_sym = _member_rx(names, syms)
    # a name as a proper noun, whatever its inner capitals ("Mphasis" for "MphasiS"); "persistent" in lower case is a word, not the company
    if by_name and any(m.group(0)[0].isupper() for m in by_name.finditer(text or "")):
        return True
    return bool(by_sym and by_sym.search(text or ""))
