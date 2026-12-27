"""A share picture of its own for each company, fund, ETF, IPO, tracked investor, glossary term and Learn doc (task #919): what WhatsApp, LinkedIn, X and Google Images show for a
link to the page. 1200 x 630, the logo, the page's name and two or three facts already public on that page, each with its period. No share price, NAV or
return: a picture is kept by the apps that show it, so nothing on it may go out of date without its own date beside it. It describes and never advises.

Drawn in plain Python, on request (web.py /share/<page>.png). No picture library: Pillow is in the image only for the PDFs, its open advisory is ignored
on the promise that no FinLit code imports it (tests/test_audit_ignores.py), and the website has 500 MB. The letters were drawn once on a developer's
machine (frontend/scripts/make-share-glyphs.py); here they are set beside each other in one byte a pixel, and written as a PNG with zlib.
Measurements: docs/search-growth/SHARE-PICTURES-919.md."""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import re
import struct
import unicodedata
import zlib
from datetime import date
from functools import lru_cache, wraps
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple
from urllib.parse import quote

log = logging.getLogger("finlit.share_pictures")
W, H, LEFT, RIGHT = 1200, 630, 72, 1128
DESIGN = "1"            # part of every address: change it when the drawing changes, so apps and caches fetch the pictures afresh
FILE = Path(__file__).with_name("assets") / "share" / "glyphs.bin.gz"
CREAM, MINT, SOFT, GOLD, LINE = 0, 1, 2, 3, 4
COLOURS = ((251, 250, 246), (127, 216, 166), (185, 217, 198), (212, 178, 106), (44, 92, 70))     # the general share picture's own
NOTE = "Information only, not advice"


class Card(NamedTuple):
    """What a picture says. `facts`: (label, value, period), at most three."""
    path: str
    kicker: str
    title: str
    line: str = ""
    facts: Tuple[Tuple[str, str, str], ...] = ()


# ------------------------------------------------------------------------------------------------------------------------------ what each page's says

def _words(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _never_fails(make):
    """A page is never lost to its picture: facts of an unexpected shape mean no picture of its own (the general one), and a line in the log."""
    @wraps(make)
    def made(*a: Any) -> Optional[Card]:
        try:
            return make(*a)
        except Exception:
            log.warning("no share picture facts for %s", a[:1], exc_info=True)
            return None
    return made


def _rupees(v: float) -> str:
    from .seo import inr            # the pages' own grouping of digits (seo.py imports this module)
    return ("\u2212" if round(v) < 0 else "") + f"\u20b9{inr(abs(v))} crore"


@_never_fails
def company(sym: str, short: str, codes: str, industry: Optional[str], f: Dict[str, Any]) -> Card:
    """The latest quarter's revenue and net profit, or the last full year's, and the promoters' holding: figures with a period of their own on the page.
    The ratios are left out: the page gives most of them for "the last twelve months", which says nothing on a picture seen months later."""
    q, y, facts = f.get("quarter") or {}, f.get("years") or {}, []
    for label, key in (("Revenue", "revenue"), ("Net profit", "profit")):
        now, year = (q.get(key) or [None])[0], (y.get(key) or [None, None])[1]
        if now is not None and q.get("now"):
            facts.append((label, _rupees(now), f"quarter to {q['now']}"))
        elif year is not None and y.get("to"):
            facts.append((label, _rupees(year), str(y["to"])))
    basis = f", {f['statement']} figures" if facts and f.get("statement") in ("consolidated", "standalone") else ""
    own = f.get("owners") or {}
    held = ((own.get("mix") or {}).get("promoters") or [None])[0]
    if held is not None and own.get("asOf"):
        facts.append(("Promoters' holding", f"{held:.2f}%", str(own["asOf"])))
    return Card(f"stocks/{sym}", " \u00b7 ".join(x for x in ("Indian company" if f.get("lastTrade") else "Listed company", _words(industry)) if x), short, codes + basis, tuple(facts))


@_never_fails
def fund(code: int, row: Dict[str, Any], plan: str) -> Card:
    """The fund's size and its expense ratio, each with its date; no NAV and no return."""
    from .report_format import day_text
    facts, day, ter_day = [], row.get("aum_asof"), row.get("ter_date")
    if row.get("aum_lakh") is not None and float(row["aum_lakh"]) > 0 and isinstance(day, date):
        when = f"end of {day_text(day)[-8:].strip()}" if row.get("aum_kind") == "m" else f"average, quarter to {day_text(day)}"
        facts.append(("Fund size, all plans", _rupees(float(row["aum_lakh"]) / 100), when))
    if row.get("ter") is not None and isinstance(ter_day, date):
        facts.append(("Expense ratio", f"{float(row['ter']):.2f}% a year", f"as of {day_text(ter_day)}"))
    return Card(f"funds/{code}", "Mutual fund \u00b7 " + _words(row["category"]).split(" - ")[-1], row["name"],
                " \u00b7 ".join(x for x in (_words(row["amc"]), f"{plan} plan" if plan else "") if x), tuple(facts))


@_never_fails
def term(term_id: str, name: str, topic: str, meaning: str) -> Card:
    return Card(f"glossary/{term_id}", f"Glossary · {_words(topic)}", name, _words(meaning))


@_never_fails
def learn(path: str, name: str, eyebrow: str, sub: str) -> Card:
    return Card(path, " · ".join(x for x in ("FinLit Learn", _words(eyebrow).split(" · ")[0]) if x), name, _words(sub))


@_never_fails
def etf(sym: str, name: str, category: Optional[str], house: Optional[str], isin: Any, ter: Any, ter_day: Optional[date]) -> Card:
    """The ETF's names and its expense ratio with its date; no price, NAV, return or premium. What it trades a day has no date on the page, so it is left out."""
    from .report_format import day_text
    facts = [("Expense ratio", f"{float(ter):.2f}% a year", f"as of {day_text(ter_day)}")] if ter is not None and ter_day else []
    return Card(f"etfs/{sym}", " \u00b7 ".join(x for x in ("Exchange-traded fund", _words(category)) if x), name,
                " \u00b7 ".join(x for x in (_words(house), f"NSE: {sym}", f"ISIN {_words(isin)}" if isin else "") if x), tuple(facts))


def _span(a: date, b: date) -> str:
    """"3 to 5 Nov 2026", "30 Sep to 3 Oct 2019", "30 Dec 2026 to 1 Jan 2027"."""
    from .report_format import day_text
    left, right = day_text(a), day_text(b)
    if a == b:
        return right
    same = 2 if (a.year, a.month) == (b.year, b.month) else 1 if a.year == b.year else 0
    return f"{' '.join(left.split()[:3 - same])} to {right}"


@_never_fails
def ipo(ig_id: int, name: str, r: Dict[str, Any], opened: Optional[date], closed: Optional[date], listed: Optional[date]) -> Card:
    """The issue's dates and size. Left out: the price band and every price since, the listing gain, the grey market premium and the times it was
    subscribed (they read as a reason to apply or to buy). A withdrawn issue says so and shows no date."""
    from .report_format import day_text
    sme, status, size = str(r.get("board") or "").lower() == "sme", str(r.get("status") or ""), r.get("issueSizeCr")
    exchanges = " and ".join(_words(x) for x in r.get("exchanges") or [] if x)
    line = " \u00b7 ".join(x for x in (_words(r.get("sector")), exchanges) if x)
    kicker = f"{'SME' if sme else 'Mainboard'} IPO"
    if status == "withdrawn":
        return Card(f"ipo/{ig_id}", kicker + " \u00b7 withdrawn", f"{name} IPO", line)
    facts = []
    if opened and closed and opened <= closed:
        over = status in ("closed", "not_listed", "listed")
        facts.append(("Bidding", _span(opened, closed), "closed" if over else "dates as announced"))      # an issue still to come can move its dates
    if size and float(size) > 0 and opened:
        v = float(size)
        from .seo import inr
        facts.append(("Issue size", f"\u20b9{inr(v, 2 if v < 100 else 0)} crore", f"offer of {' '.join(day_text(opened).split()[1:])}"))
    if status == "listed" and listed:
        facts.append(("Listed", day_text(listed), f"on {exchanges}" if exchanges else "first day of trading"))
    return Card(f"ipo/{ig_id}", kicker, f"{name} IPO", line, tuple(facts))


@_never_fails
def investor(key: str, name: str, companies: Optional[int], as_of: Any) -> Card:
    """A tracked investor: in how many listed companies the filings name them, and the filings' quarter. Never the value (it moves with the share prices
    every day), a holding, a rank or a photo."""
    facts = [("Named with 1% or more in", f"{companies} listed {'company' if companies == 1 else 'companies'}", f"filings to {_words(as_of)}")] if companies and as_of else []
    return Card(f"superinvestors/{key}", "Superinvestor portfolio", name, "From listed companies' quarterly shareholding filings", tuple(facts))


def address(card: Optional[Card]) -> Optional[str]:
    """/share/<page>.png?v=<what it says>: the address changes only when the picture does. None when a letter of its name cannot be drawn."""
    if card is None or not drawable(card.title):
        return None
    said = hashlib.sha256(json.dumps([DESIGN, *card], ensure_ascii=False).encode()).hexdigest()[:10]
    return f"/share/{quote(card.path, safe='/')}.png?v={said}"


# ------------------------------------------------------------------------------------------------------------------------------------------- drawing

@lru_cache(maxsize=1)
def _font() -> Tuple[Dict[str, Any], bytes]:
    raw = gzip.decompress(FILE.read_bytes())
    n = int.from_bytes(raw[:4], "big")
    return json.loads(raw[4:4 + n]), raw[4 + n:]


# byte tables: a letter's 16 steps of cover to the picture's colour numbers (0 is the green; each colour has 15 steps of its own)
_STEPS = [bytes([0] + [1 + 15 * c + i for i in range(15)] + [0] * 240) for c in range(len(COLOURS))]
_LOGO_FROM = 1 + 15 * len(COLOURS)


def _known(text: str) -> str:
    """The text in letters the file holds: another sign's plain form (é stays, ā becomes a), and what has none is left out."""
    glyphs = _font()[0]["faces"]["body"]["glyphs"]
    out = []
    for ch in text:
        if ch not in glyphs:
            ch = "".join(c for c in unicodedata.normalize("NFKD", ch) if c in glyphs)
        out.append(ch)
    return "".join(out)


def drawable(text: str) -> bool:
    text = _words(text)
    return bool(text) and len(re.sub(r"\s", "", _known(text))) >= len(re.sub(r"\s", "", text))


def width(text: str, face: str) -> float:
    f = _font()[0]["faces"][face]
    g, k = f["glyphs"], f["kern"]
    return (sum(g[c][0] for c in text) + sum(k.get(a + b, 0) for a, b in zip(text, text[1:]))) / 64


def lines(text: str, face: str, wide: float) -> List[str]:
    """The text in lines no wider than `wide`, broken at spaces; a word that is wider on its own is broken inside."""
    out, cur = [], ""
    for word in text.split():
        while width(word, face) > wide:
            n = next(i for i in range(len(word), 0, -1) if width(word[:i], face) <= wide)
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:n])
            word = word[n:]
        both = f"{cur} {word}".strip()
        if width(both, face) > wide:
            out.append(cur)
            cur = word
        else:
            cur = both
    return out + [cur] if cur else out


def _cut(text: str, face: str, wide: float, most: int) -> List[str]:
    """At most `most` lines; what does not fit ends in "..." at a whole word."""
    got = lines(text, face, wide)
    if len(got) <= most:
        return got
    last = got[most - 1]
    while last and width(last.rstrip(" ,;:.-") + "…", face) > wide:
        last = last.rpartition(" ")[0]
    return got[:most - 1] + [last.rstrip(" ,;:.-") + "…"]


def _put(px: bytearray, x: float, base: int, text: str, face: str, colour: int) -> None:
    f, data = _font()[0]["faces"][face], _font()[1]
    g, k, steps, at = f["glyphs"], f["kern"], _STEPS[colour], x * 64
    before = ""
    for ch in text:
        adv, x0, y0, w, h, off = g[ch]
        at += k.get(before + ch, 0)
        left, top = round(at / 64) + x0, base + y0
        if w and left >= 0 and left + w <= W and top >= 0 and top + h <= H:
            shape = data[off:off + w * h].translate(steps)
            for r in range(h):
                p = (top + r) * W + left
                row, there = shape[r * w:r * w + w], px[p:p + w]
                # two letters' boxes can share a column: the stronger of the two stays
                px[p:p + w] = row if not any(there) else bytes(map(max, row, there))
        at += adv
        before = ch


def png(px: bytes, palette: bytes) -> bytes:
    def part(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = b"".join(b"\0" + px[y * W:y * W + W] for y in range(H))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 3, 0, 0, 0)) + part(b"PLTE", palette)
            + part(b"IDAT", zlib.compress(rows, 6)) + part(b"IEND", b""))


def _palette() -> bytes:
    font = _font()[0]
    green = font["green"]
    out = bytes(green)
    for c in COLOURS:
        for i in range(1, 16):
            out += bytes(round(g + (v - g) * i / 15) for g, v in zip(green, c))
    return out + bytes(font["logo"]["colours"])


def draw(card: Card) -> bytes:
    """The picture as PNG bytes (the measured cost of one: docs/search-growth/SHARE-PICTURES-919.md)."""
    font, data = _font()
    px = bytearray(W * H)
    logo = font["logo"]
    shape = data[logo["at"]:logo["at"] + logo["w"] * logo["h"]].translate(bytes((i + _LOGO_FROM) % 256 for i in range(256)))
    for r in range(logo["h"]):
        p = (52 + r) * W + LEFT
        px[p:p + logo["w"]] = shape[r * logo["w"]:(r + 1) * logo["w"]]
    wide = RIGHT - LEFT
    y = 206
    for ln in _cut(_known(_words(card.kicker)), "label", wide, 1):
        _put(px, LEFT, y, ln, "label", MINT)
    title, facts = _known(_words(card.title)), [tuple(_known(_words(v)) for v in f) for f in card.facts]
    # the largest size that fits; beside figures there is less room, so a long name goes to a smaller size sooner
    sizes = (("t1", 1), ("t2", 1), ("t3", 2), ("t4", 2)) if facts else (("t1", 2), ("t2", 2), ("t3", 3), ("t4", 3))
    face, most = next(((f, n) for f, n in sizes if len(lines(title, f, wide)) <= n), sizes[-1])
    size = font["faces"][face]["size"]
    y += 24 + size
    said = _cut(title, face, wide, most)
    for ln in said:
        _put(px, LEFT, y, ln, face, CREAM)
        y += round(size * 1.17)
    y += (54 if len(said) == 1 else 48) - round(size * 1.17)
    for ln in _cut(_known(_words(card.line)), "body", wide, 1 if facts else max(1, min(4, (524 - y) // 44 + 1))):
        _put(px, LEFT, y, ln, "body", SOFT)
        y += 44
    col = wide // max(2, len(facts))
    for i, (label, value, period) in enumerate(facts):
        x = LEFT + i * col
        big = next((f for f in ("value", "t4", "body") if width(value, f) <= col - 24), "label")
        for text, face, base, colour in ((label, "small", 434, SOFT), (value, big, 484, CREAM), (period, "small", 519, SOFT)):
            for ln in _cut(text, face, col - 24, 1):
                _put(px, x, base, ln, face, colour)
    rule = bytes([15 + 15 * LINE]) * wide
    for r in (546, 547):
        px[r * W + LEFT:r * W + RIGHT] = rule
    _put(px, RIGHT - width(NOTE, "small"), 589, NOTE, "small", GOLD)
    for ln in _cut(_known(f"finlitventures.com/{card.path}"), "small", wide - width(NOTE, "small") - 40, 1):
        _put(px, LEFT, 589, ln, "small", SOFT)
    return png(bytes(px), _palette())
