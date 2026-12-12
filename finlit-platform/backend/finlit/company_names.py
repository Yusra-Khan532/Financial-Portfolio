"""Task #657: company names the provider cut at 35 characters ("Sri Lakshmi Saraswathi Textiles (Ar").

The company list (worker.refresh_universe, every night through the listing job) takes each company's name from the data provider's symbol list, whose
name field holds at most 35 characters: 89 names in the list were exactly 35 characters long on 12 Dec 2026, and 20 of them were visibly cut (19 of
those BSE-only). The depository's ISIN list (NSDL "ISIN details", `isin_master`, shipped with the code and loaded at `worker migrate`) names every issuer
in full, so a name of exactly 35 characters is completed from it:

  1. the company's ISIN is its exchange ISIN (dhan_instruments, by NSE code, else by BSE code: the same rule as isin.SYMBOL_ISIN_SQL);
  2. the provider's name, without its last (possibly cut) word, must be the start of the depository's issuer name, word for word (letters and digits
     only, so "TEXTILES(ARNI)" matches "Textiles (Ar");
  3. the rest of the issuer name is added in the provider's style (capitals at word starts: "(ARNI) LIMITED" becomes "(Arni) Limited").

Anything else is left exactly as the provider sent it, never guessed; `dataaudit` lists every name still exactly 35 characters long that does not end
in "Ltd" or "Limited", so the team can check those by hand. The provider's own name is kept in `companies.provider_name` whenever it is completed, so
the change can always be undone.
"""
from __future__ import annotations

import logging
import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.company_names")

CUT = 35                                  # the provider's name field: at most this many characters
_WORD_START = re.compile(r"(^|[\s(&/\-.])([a-z])")


def _key(s: str) -> str:
    """Letters and digits only, "&" read as AND (the depository writes "HOTELS AND INDUSTRIES" where the provider has "Hotels & Industries")."""
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper().replace("&", " AND "))


def looks_cut(name: Optional[str]) -> bool:
    """A name exactly as long as the provider's field that does not end like a company name: the ones completed, and the ones the data audit lists."""
    n = (name or "").strip()
    return len(name or "") == CUT and not re.search(r"(?:\bLtd\.?|\bLimited)$", n, re.I)


def _style(rest: str) -> str:
    """The depository writes in capitals: lower case, then a capital at each word start, as the provider writes names."""
    return _WORD_START.sub(lambda m: m.group(1) + m.group(2).upper(), rest.lower())


def _letters(issuer: str) -> List[Tuple[int, str]]:
    """The issuer name as (end position, letter) pairs, "&" giving A, N, D, so a match can be cut back to a place in the original text."""
    out = []
    for i, ch in enumerate(issuer):
        if ch == "&":
            out += [(i + 1, c) for c in "AND"]
        elif ch.isalnum():
            out.append((i + 1, ch.upper()))
    return out


def complete(stored: Optional[str], issuer: Optional[str]) -> Optional[str]:
    """The full name for a provider name of exactly 35 characters that looks cut, from the depository's issuer name; None when it cannot be done
    safely (the words differ, or the provider's last word is not the start of the issuer's next word: "Investment" is not "INVESTSMENT")."""
    if not stored or not looks_cut(stored) or not issuer:
        return None
    cut = max(stored.rstrip().rfind(" "), 0)          # the last word may be cut ("Lt", "(Ar", "Industr"): it is taken from the issuer name instead
    base = re.sub(r"[^A-Za-z0-9&]+$", "", stored[:cut]).rstrip(" &")   # and the punctuation before it (")", "&"): the issuer name has its own
    base = re.sub(r"[^A-Za-z0-9]+$", "", base)
    want, tail = _key(base), _key(stored[cut:])
    if len(base.split()) < 2 or not want:
        return None
    letters = _letters(issuer)
    if len(letters) <= len(want) or "".join(c for _, c in letters[:len(want)]) != want:
        return None
    end = letters[len(want) - 1][0]
    if end < len(issuer) and issuer[end - 1].isalnum() and issuer[end].isalnum():   # the match must end at a word boundary ("ARNI" is not "AR")
        return None
    rest = issuer[end:].strip()
    words = [_key(w) for w in re.findall(r"[A-Za-z0-9]+|&", rest)]
    if words and words[0] == "AND" and re.search(r"&\s*$", stored[:cut]):   # "Mills & Industr": the cut word comes after the "&" (or "AND")
        words = words[1:]
    nxt = words[0] if words else ""
    if tail and not (nxt.startswith(tail) or (tail in ("L", "LT", "LTD") and nxt in ("LIMITED", "LTD"))):
        return None
    if not rest:
        return None
    full = base + ("" if rest[0] in ").,-" else " ") + _style(rest)
    if len(full) <= CUT or _key(full) == _key(stored):
        return None
    return full


ISSUER_SQL = """
SELECT DISTINCT ON (r.symbol) r.symbol, m.issuer FROM unnest($1::text[], $2::text[], $3::text[]) AS r(symbol, nse, bse)
JOIN LATERAL (
    SELECT n.isin, 1 AS pri FROM dhan_instruments n WHERE n.exch = 'NSE' AND coalesce(r.nse, '') <> '' AND n.symbol = r.nse AND n.isin LIKE 'IN%'
    UNION ALL
    SELECT b.isin, 2 FROM dhan_instruments b WHERE b.exch = 'BSE' AND coalesce(r.bse, '') <> '' AND b.security_id = r.bse AND b.isin LIKE 'IN%'
) x ON true
JOIN isin_master m ON m.isin = x.isin
ORDER BY r.symbol, x.pri
"""


async def issuers(conn, rows: Sequence[Tuple[str, Optional[str], Optional[str]]]) -> Dict[str, str]:
    """The depository's issuer name for each (symbol, NSE code, BSE code); a company with no exchange ISIN or no depository row is left out."""
    if not rows:
        return {}
    try:
        got = await conn.fetch(ISSUER_SQL, [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows])
    except Exception:                                  # a missing table (a fresh database before the first instrument load) never stops the import
        log.warning("issuer names not read; the names stay as the provider sent them", exc_info=True)
        return {}
    return {r["symbol"]: r["issuer"] for r in got if r["issuer"]}


async def by_name(conn, name: str) -> Optional[str]:
    """For a company the exchanges' lists give no ISIN (often a suspended BSE share): the one equity issuer whose name starts with the provider's
    words, the last (cut) word left out. None when no issuer, or more than one, matches: never a guess between two companies."""
    cut = max(name.rstrip().rfind(" "), 0)
    base = re.sub(r"[^A-Za-z0-9]+$", "", name[:cut])
    first = re.match(r"[A-Za-z0-9]+", base)
    if len(base.split()) < 3 or not first:
        return None
    try:
        got = await conn.fetch("SELECT DISTINCT issuer FROM isin_master WHERE isin LIKE 'INE%' AND cfi LIKE 'E%' AND issuer ILIKE $1 LIMIT 200",
                               first.group(0) + "%")
    except Exception:
        log.warning("depository names not read", exc_info=True)
        return None
    want = _key(base)
    hits = {r["issuer"] for r in got if _key(r["issuer"]).startswith(want)}
    return hits.pop() if len(hits) == 1 else None


async def full_names(conn, rows: Iterable[Tuple[str, str, Optional[str], Optional[str]]]) -> Dict[str, str]:
    """{symbol: full name} for the given (symbol, name, NSE code, BSE code) whose cut 35-character name the depository's list completes: by the
    company's exchange ISIN, else by its name when exactly one issuer has it."""
    cut = [(s, n, nse, bse) for s, n, nse, bse in rows if looks_cut(n)]
    names = await issuers(conn, [(s, nse, bse) for s, _n, nse, bse in cut])
    out = {}
    for s, n, _nse, _bse in cut:
        issuer = names.get(s) or await by_name(conn, n)
        full = complete(n, issuer)
        if full:
            out[s] = full
    return out


async def complete_stored(pool) -> dict:
    """Once at `worker migrate` (and harmless again): complete the stored names still cut, keeping the provider's name in provider_name."""
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT symbol, name, nse_code, bse_code FROM companies WHERE length(name) = $1", CUT)   # about 90 of 5,900
        done = await full_names(conn, [(r["symbol"], r["name"], r["nse_code"], r["bse_code"]) for r in rows])
        by = {r["symbol"]: r["name"] for r in rows}
        for s, full in done.items():
            await conn.execute("UPDATE companies SET provider_name = $3, name = $2, updated_at = now() WHERE symbol = $1 AND name = $3", s, full, by[s])
        # the screener, search and Superinvestors read scores.name and reload only rows whose changed_at moved: the score rows still carrying a cut
        # name take the completed one now, not at the company's next scoring
        scored = await conn.execute("UPDATE scores s SET name = c.name, changed_at = now() FROM companies c WHERE c.symbol = s.symbol "
                                    "AND c.provider_name IS NOT NULL AND s.name = c.provider_name AND c.name <> c.provider_name")
    if done:
        log.info("company names completed from the depository's list: %d of %d names 35 characters long", len(done), len(rows))
    return {"long35": len(rows), "completed": len(done), "scores": int(str(scored).split()[-1] or 0)}


def names_for_upsert(records: List[tuple], full: Dict[str, str]) -> List[tuple]:
    """The import's (symbol, name, nse, bse, consolidated) rows with each cut name completed and the provider's name added as a sixth field."""
    return [(s, full.get(s, n), nse, bse, cons, n if s in full else None) for s, n, nse, bse, cons in records]


NAMES_TTL = 3600


async def completed(app) -> Dict[str, str]:
    """{symbol: full name} of the companies whose name was completed (provider_name kept), read once an hour per process: about 15 rows. A report
    built before the name was completed still carries the cut name; the summary answer is given the full one (api.with_isin)."""
    import time
    held = getattr(app.state, "completed_names", None)
    if held and time.time() - held[0] < NAMES_TTL:
        return held[1]
    try:
        async with app.state.store.pool.acquire() as conn:
            got = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE provider_name IS NOT NULL AND name <> provider_name")}
    except Exception:
        log.warning("completed company names not read", exc_info=True)
        got = held[1] if held else {}
    app.state.completed_names = (time.time(), got)
    return got


def with_full_name(body: dict, full: Optional[str]) -> bool:
    """Put the full name into a summary whose profile still has the 35-character cut; True when it changed."""
    prof = body.get("profile") if isinstance(body, dict) else None
    if not full or not isinstance(prof, dict) or len(prof.get("name") or "") != CUT or len(full) <= CUT:
        return False
    prof["name"] = full
    return True
