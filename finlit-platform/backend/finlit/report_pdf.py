"""Part 13R: the company report as a PDF, for the Console's FinEdge vs FinLit Data Platform comparison (administrators only; never a visitor's page).

One renderer, render_report_pdf(), draws a company's report data (finlit/report_sources.py: snapshot.build on either source's bundle) with the
website's sections, order, numbers, headings and labels (frontend/src/lib/sectionNav.ts NAV and HEADING, stock/Hero.tsx, Sections*.tsx) and its
number formats (finlit/report_format.py mirrors lib/format.ts). The platform's report shows each section's X-FDP-Source beside its heading.
render_comparison_pdf() draws the comparison (data_source.compare_company with compare_classify): page 1 the counts per section, the top
differences, the reasons and the newest period on each side; then every figure, section by section.

What the website works out in the browser or reads from other endpoints (the charts, FinLit Prism, the browser's own flags and readings, the
peers' names, NSE's classification) is not drawn; the report lists it at the end instead of inventing it. Every page carries the footer: the
source, the data date, the generated time (IST) and "For internal comparison only"."""
from __future__ import annotations

import io
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from . import compare_classify as cc
from .dataplatform import redact_secrets
from .normalize import sanity
from .normalize.common import quarter_back
from .report_format import BLANK, MINUS, cr, date_in, date_long, fmt_unit, nf, num, pct, signed, time_ist

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
FONT, BOLD = "FinLitSans", "FinLitSans-Bold"
FOOT_NOTE = "For internal comparison only"
IST = timezone(timedelta(hours=5, minutes=30))

# The report's sections in the website's order (lib/sectionNav.ts NAV): id, number, heading (HEADING). tests/test_report_pdf.py reads the TypeScript
# file and holds this list to it. `drawn` False: the section is not in the PDF (see NOT_DRAWN for why).
REPORT_SECTIONS: Tuple[Tuple[str, str, str, bool], ...] = (
    ("business", "01", "Company description", True),
    ("notes", "02", "Strengths and weaknesses", True),
    ("price", "03", "Price, technicals and returns", True),
    ("quarter", "04", "Latest quarterly results", True),
    ("financials", "05", "Profit & loss, balance sheet and cash flow", True),
    ("trends", "06", "Sales, profit and cash over the years", False),
    ("segments", "07", "Revenue by business segment", True),
    ("ratios", "08", "Financial ratios and history", True),
    ("dupont", "09", "DuPont analysis", False),
    ("earnings", "10", "Earnings quality and cash conversion", False),
    ("dividends", "11", "Dividends and history", True),
    ("ownership", "12", "Shareholding pattern", True),
    ("peers", "13", "Comparison with peers", True),
    ("sector", "14", "Industry analysis", False),
    ("macro", "15", "Macro impact on the sector", False),
    ("news", "16", "Exchange filings and news", False),
    ("community", "17", "Community discussions", False),
)
NOT_DRAWN = {
    "prism": "Scores (FinLit Prism) and the technical rows: FinLit's own score, from its own job, not from the data source",
    "trends": "charts only",
    "dupont": "its own endpoint (worked out from the stored statements)",
    "earnings": "its own endpoint, and the browser's checks",
    "sector": "FinLit's industry pages (its database)",
    "macro": "FinLit's macro outlook (its database)",
    "news": "the News sentiments page",
    "community": "members' discussions",
}
NOT_DRAWN_EXTRA = (
    "Every chart and sparkline (the figures behind them are in the tables)",
    "The red flags worked out in the browser from the profit and loss checks, and the earnings checks (02 shows the stored watch items and strengths)",
    "The ratio readings (best and weakest year, n/m marks) worked out in the browser",
    "NSE's classification, themes, trading details and the peers' names (FinLit's database, not the data source)",
    "The forecast, the industry card and the ownership insights and deals (other endpoints)",
)

# the eight headline tiles (stock/Hero.tsx KPI_SPEC)
KPI_SPEC = (("market_cap", "Market cap"), ("pe", "P/E"), ("pb", "P/B"), ("ev_ebitda", "EV/EBITDA"), ("dividend_yield", "Div. yield"), ("roe", "ROE"),
            ("roce", "ROCE"), ("debt_to_equity", "Debt/Equity"))
LENDER_NA = {"debt_to_equity", "ev_ebitda"}
FIN_ROWS = {   # stock/Sections.tsx ROWS (with PL_LABEL): key, label, total row
    "pl": (("revenue", "Revenue", False), ("other_income", "Other income", False), ("expenses", "Total expenses", False),
           ("operating_profit", "Operating profit (EBITDA)", True), ("finance_costs", "Interest", False), ("depreciation", "Depreciation", False),
           ("profit_before_tax", "Profit before tax", True), ("tax", "Tax", False), ("net_profit", "Net profit", True), ("eps", "EPS (₹)", False)),
    "bs": (("equity_capital", "Equity capital", False), ("reserves", "Reserves", False), ("total_equity", "Total equity", True), ("borrowings", "Borrowings", False),
           ("other_liabilities", "Other liabilities", False), ("total_liabilities", "Total liabilities", True), ("fixed_assets", "Fixed assets", False),
           ("cwip", "Capital WIP", False), ("investments", "Investments", False), ("inventories", "Inventories", False), ("receivables", "Receivables", False),
           ("cash", "Cash", False), ("total_assets", "Total assets", True)),
    "cf": (("operating", "Cash from operations", False), ("investing", "Cash from investing", False), ("financing", "Cash from financing", False),
           ("net_cash_flow", "Net cash flow", True), ("capex", "Capital expenditure", False), ("free_cash_flow", "Free cash flow", True),
           ("dividends_paid", "Dividends paid", False)),
}
QUARTER_LINES = (("Revenue", "revenue", False), ("Expenses", "expenses", False), ("Operating profit", "operating_profit", True),
                 ("Other income", "other_income", False), ("Interest", "finance_costs", False), ("Depreciation", "depreciation", False),
                 ("Profit before tax", "profit_before_tax", True), ("Tax", "tax", False), ("Net profit", "net_profit", True), ("EPS (₹)", "eps", False))
DUPES = {"sales_cagr": "revenue_cagr_5y", "profit_cagr": "profit_cagr_5y", "npm": "net_margin", "opm": "operating_margin"}
CMP_SECTION_ORDER = ("summary", "financials", "segments", "ratios", "events", "ownership", "peers")

INK, MUTED, FAINT = colors.HexColor("#1d2a25"), colors.HexColor("#5b6470"), colors.HexColor("#9aa1ab")
GOLD, GOLD_SOFT = colors.HexColor("#b8892b"), colors.HexColor("#f6efdc")
POS, NEG, LINE, HEAD_BG = colors.HexColor("#15803d"), colors.HexColor("#b91c1c"), colors.HexColor("#d9dde3"), colors.HexColor("#f2f4f6")
SRC_COLOR = {"platform": colors.HexColor("#0f766e"), "finedge-copy": colors.HexColor("#9a6b00"), "mixed": colors.HexColor("#7c3aed"),
             "no answer": NEG}
CAT_COLOR = {"same": FAINT, "differs": NEG, "missing_ours": colors.HexColor("#9a6b00"), "only_ours": colors.HexColor("#0f766e"),
             "lagging": colors.HexColor("#7c3aed")}


# ------------------------------------------------------------------------------------------------ fonts and styles
_FONTS: Dict[str, Any] = {"ok": None}


def _fonts() -> bool:
    """DejaVu Sans (bundled) draws ₹, −, ▲▼, × and —; without it Helvetica and plain stand-ins ("Rs", "-")."""
    if _FONTS["ok"] is None:
        try:
            pdfmetrics.registerFont(TTFont(FONT, os.path.join(FONT_DIR, "DejaVuSans.ttf")))
            pdfmetrics.registerFont(TTFont(BOLD, os.path.join(FONT_DIR, "DejaVuSans-Bold.ttf")))
            pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=BOLD, italic=FONT, boldItalic=BOLD)
            _FONTS["ok"] = True
        except Exception:   # a missing font file: the PDF is still made, with stand-ins for the symbols
            _FONTS["ok"] = False
    return bool(_FONTS["ok"])


def _txt(s: Any) -> str:
    """Text for a cell or paragraph: no secret, and the symbols Helvetica lacks replaced when the bundled font is missing."""
    out = redact_secrets("" if s is None else str(s))
    if not _fonts():
        for a, b in (("₹", "Rs "), (MINUS, "-"), ("▲", "+"), ("▼", "-"), ("×", "x"), ("—", "-"), ("·", "-")):
            out = out.replace(a, b)
    return out


def _styles() -> Dict[str, ParagraphStyle]:
    f, b = (FONT, BOLD) if _fonts() else ("Helvetica", "Helvetica-Bold")
    base = ParagraphStyle("base", fontName=f, fontSize=8.6, leading=11.4, textColor=INK)
    return {
        "base": base,
        "small": ParagraphStyle("small", parent=base, fontSize=7.4, leading=9.6, textColor=MUTED),
        "tiny": ParagraphStyle("tiny", parent=base, fontSize=6.6, leading=8.2, textColor=MUTED),
        "cell": ParagraphStyle("cell", parent=base, fontSize=7.4, leading=9.2),
        "title": ParagraphStyle("title", parent=base, fontName=b, fontSize=17, leading=21, spaceAfter=2),
        "big": ParagraphStyle("big", parent=base, fontName=b, fontSize=13, leading=16),
        "h2": ParagraphStyle("h2", parent=base, fontName=b, fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=2),
        "h3": ParagraphStyle("h3", parent=base, fontName=b, fontSize=9.6, leading=12.5, spaceBefore=7, spaceAfter=3),
        "plain": ParagraphStyle("plain", parent=base, backColor=GOLD_SOFT, borderPadding=(4, 5, 4, 5), spaceBefore=4, spaceAfter=7),
        "bold": ParagraphStyle("bold", parent=base, fontName=b),
        "fname": f, "fbold": b,
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_txt(text)), style)


def _pm(markup: str, style: ParagraphStyle) -> Paragraph:
    """A paragraph whose markup the caller escaped already."""
    return Paragraph(_txt(markup), style)


def _ist(dt: datetime) -> str:
    d = dt.astimezone(IST)
    return f"{date_in(d.date().isoformat())}, {time_ist(d)}"   # task #542: "1 Dec 2026, 3:00 pm IST", the website's time


# ------------------------------------------------------------------------------------------------ the document
class _Doc(BaseDocTemplate):
    def __init__(self, buf: io.BytesIO, footer: str, title: str):
        super().__init__(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=13 * mm, bottomMargin=16 * mm, title=title,
                         author="FinLit", subject=FOOT_NOTE, creator="FinLit", producer="FinLit")
        self.footer = footer
        pw, ph = A4
        lw, lh = landscape(A4)
        self.addPageTemplates([
            PageTemplate("portrait", [Frame(14 * mm, 16 * mm, pw - 28 * mm, ph - 29 * mm, id="p", leftPadding=0, rightPadding=0, topPadding=0,
                                            bottomPadding=0)], onPage=self._foot, pagesize=A4),
            PageTemplate("landscape", [Frame(12 * mm, 16 * mm, lw - 24 * mm, lh - 27 * mm, id="l", leftPadding=0, rightPadding=0, topPadding=0,
                                             bottomPadding=0)], onPage=self._foot, pagesize=landscape(A4)),
        ])

    def _foot(self, canvas, doc) -> None:
        canvas.saveState()
        w, _h = canvas._pagesize
        canvas.setStrokeColor(LINE)
        canvas.line(12 * mm, 12.5 * mm, w - 12 * mm, 12.5 * mm)
        f, b = (FONT, BOLD) if _fonts() else ("Helvetica", "Helvetica-Bold")
        first, _sep, gen = _txt(self.footer).partition(" · Generated ")
        canvas.setFont(f, 6.8)
        canvas.setFillColor(MUTED)
        canvas.drawString(12 * mm, 9 * mm, first[:230])                              # the source and the data date
        canvas.setFont(b, 6.8)
        canvas.drawString(12 * mm, 5.6 * mm, FOOT_NOTE)                              # line 2: "For internal comparison only", the generated time
        if gen:
            canvas.setFont(f, 6.8)
            canvas.drawString(12 * mm + pdfmetrics.stringWidth(FOOT_NOTE, b, 6.8), 5.6 * mm, " · Generated " + gen)
        canvas.setFont(f, 6.8)
        canvas.drawRightString(w - 12 * mm, 5.6 * mm, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()


def _table(rows: List[List[Any]], widths: Optional[Sequence[float]], st: Dict[str, Any], *, head: int = 1, latest_col: Optional[int] = None,
           bold_rows: Sequence[int] = (), tones: Optional[Dict[Tuple[int, int], Any]] = None, size: float = 7.4, align_right_from: int = 1,
           zebra: bool = False) -> Table:
    th_l = ParagraphStyle("thl", fontName=st["fbold"], fontSize=size - 0.4, leading=size + 1.6, textColor=MUTED)
    th_r = ParagraphStyle("thr", parent=th_l, alignment=2)
    body = [[c if isinstance(c, Paragraph) else (Paragraph(escape(_txt(c)), th_r if ci >= align_right_from else th_l) if ri < head else _txt(c))
             for ci, c in enumerate(r)] for ri, r in enumerate(rows)]
    t = Table(body, colWidths=widths, repeatRows=head, hAlign="LEFT")
    cmds: List[Tuple] = [
        ("FONT", (0, 0), (-1, -1), st["fname"], size), ("FONT", (0, 0), (-1, head - 1), st["fbold"], size) if head else ("FONT", (0, 0), (0, 0), st["fname"], size),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE), ("TOPPADDING", (0, 0), (-1, -1), 2.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
        ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("ALIGN", (align_right_from, 0), (-1, -1), "RIGHT"),
    ]
    if head:
        cmds += [("BACKGROUND", (0, 0), (-1, head - 1), HEAD_BG), ("TEXTCOLOR", (0, 0), (-1, head - 1), MUTED)]
    if latest_col is not None:
        cmds += [("BACKGROUND", (latest_col, head), (latest_col, -1), GOLD_SOFT), ("FONT", (latest_col, 0), (latest_col, -1), st["fbold"], size)]
    for r in bold_rows:
        cmds.append(("FONT", (0, r), (-1, r), st["fbold"], size))
    if zebra:
        for r in range(head, len(rows), 2):
            cmds.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#fafbfc")))
    for (c, r), col in (tones or {}).items():
        cmds.append(("TEXTCOLOR", (c, r), (c, r), col))
    for r, row in enumerate(rows):
        for c, v in enumerate(row):
            if v == BLANK:
                cmds.append(("TEXTCOLOR", (c, r), (c, r), FAINT))
    t.setStyle(TableStyle(cmds))
    return t


def _tone(text: str) -> Optional[Any]:
    return NEG if text.startswith("▼") or text.startswith(MINUS) else POS if text.startswith("▲") or text.startswith("+") else None


def _chunks(n: int, size: int) -> List[Tuple[int, int]]:
    """Column ranges for a table of n periods, at most `size` a table (the label column repeats on each)."""
    if n <= size:
        return [(0, n)]
    return [(i, min(n, i + size)) for i in range(0, n, size)]


# ------------------------------------------------------------------------------------------------ the report
class _Report:
    def __init__(self, rep: Dict[str, Any]):
        self.rep = rep
        self.sec = rep.get("sections") or {}
        self.st = _styles()
        self.story: List[Any] = []
        self.sources = rep.get("sectionSources") or {}

    # -- helpers
    def chip(self, sec: str) -> str:
        if not self.rep.get("sectionSources"):
            return ""
        src = (self.sources.get(sec) or {}).get("source") or "no answer"
        col = SRC_COLOR.get(src, MUTED).hexval()[2:]
        return f'  <font size="7.5" color="#{col}">[X-FDP-Source: {escape(src)}]</font>'

    def head(self, sid: str, sub: Optional[str] = None) -> None:
        no, heading = next(((n, h) for i, n, h, _d in REPORT_SECTIONS if i == sid), ("", sid))
        self.story.append(CondPageBreak(42 * mm))
        self.story.append(_pm(f'<font color="#{GOLD.hexval()[2:]}">{no}</font>  {escape(heading)}{self.chip(sid)}', self.st["h2"]))
        if sub:
            self.story.append(_p(sub, self.st["small"]))
        self.story.append(Spacer(1, 3))
        parts = (self.sources.get(sid) or {}).get("parts") or {}
        if self.rep.get("sectionSources") and len(parts) > 1:
            self.story.append(_p("Sources: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in parts.items()), self.st["tiny"]))

    def plain(self, text: Optional[str]) -> None:
        if text:
            self.story.append(_p(text, self.st["plain"]))

    def kv(self, pairs: List[Tuple[str, str]], cols: int = 4) -> None:
        cells = [[_pm(f'<font size="7" color="#{MUTED.hexval()[2:]}">{escape(_txt(k))}</font><br/><b>{escape(_txt(v))}</b>', self.st["base"])
                  for k, v in pairs[i:i + cols]] for i in range(0, len(pairs), cols)]
        for row in cells:
            row += [""] * (cols - len(row))
        w = (A4[0] - 28 * mm) / cols
        t = Table(cells, colWidths=[w] * cols, hAlign="LEFT")
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        self.story += [t, Spacer(1, 5)]

    # -- the header (stock/Hero.tsx)
    def header(self) -> None:
        s = self.sec.get("summary") or {}
        p, q = s.get("profile") or {}, s.get("quote") or {}
        basis = self.rep.get("statementUsed") or (s.get("meta") or {}).get("statement") or "consolidated"
        req = self.rep.get("requestedStatement")
        basis_txt = basis.capitalize() + (f" ({req} requested, out of date)" if req and req != basis and (self.rep.get("basisChoice") or {}) else
                                          f" ({req} requested, not available)" if req and req != basis else "")
        self.story.append(_p(p.get("name") or self.rep.get("symbol"), self.st["title"]))
        price = q.get("price")
        line = "₹" + (MINUS if price is None else nf(price))
        if q.get("change") is not None:
            ch = q["change"]
            line += "   " + ("+" if ch > 0 else MINUS if ch < 0 else "") + nf(abs(ch)) + " · " + signed(q.get("changePct"))
        col = POS if (q.get("change") or 0) >= 0 else NEG
        self.story.append(_pm(f'<b>{escape(_txt(line.split("   ")[0]))}</b>' + (f'   <font color="#{col.hexval()[2:]}">{escape(_txt(line.split("   ", 1)[1]))}</font>'
                                                                               if "   " in line else ""), self.st["big"]))
        asof = q.get("asOf")
        self.story.append(_p(f"{self.rep.get('source')} report · {basis_txt} accounts" + (f" · Last trade {date_in(asof)}" if asof else "") + self.chip_text("header"),
                             self.st["small"]))
        mc = p.get("marketCapCr")
        size = None
        if mc is not None and mc > 0:
            size = "Large cap" if mc > 75000 else "Mid cap" if mc >= 25000 else "Small cap" if mc >= 10000 else "Micro cap"
        note = p.get("marketCapNote")     # task #935: a share count settled from a filing says so
        self.kv([("Market cap", (f"₹{nf(mc, 0)} Cr · {size}" + (f" · {note}" if note else "")) if mc and mc > 0 else note or "Not reported"),
                 ("Listed as", " · ".join(x for x in (p.get("nse") or p.get("symbol"), "NSE", f"BSE {p['bse']}" if p.get("bse") else None) if x)),
                 ("Sector (data source)", p.get("sector") or BLANK), ("Industry (data source)", p.get("industry") or BLANK)])
        self.kpis()

    def chip_text(self, sec: str) -> str:
        if not self.rep.get("sectionSources"):
            return ""
        return f" · X-FDP-Source: {(self.sources.get(sec) or {}).get('source') or 'no answer'}"

    def kpis(self) -> None:
        s, r = self.sec.get("summary") or {}, self.sec.get("ratios") or {}
        metrics = {m.get("key"): m for m in s.get("keyMetrics") or []}
        latest, blanks = r.get("latest") or {}, r.get("blanks") or {}
        lender = bool((s.get("dataQuality") or {}).get("isBank"))
        pairs = []
        for key, label in KPI_SPEC:
            m, e = metrics.get(key) or {}, latest.get(key) or {}
            val = ((s.get("profile") or {}).get("marketCapCr") if key == "market_cap" else None)
            if val is None:
                val = m.get("value") if m.get("value") is not None else e.get("value")
            unit, period = m.get("unit") or e.get("unit"), m.get("period") or e.get("period")
            if key == "market_cap" and val is not None:
                shown = "₹" + (nf(val / 100000) + " L Cr" if val >= 100000 else nf(val, 0) + " Cr")
            else:
                shown = fmt_unit(val, unit)
            if val is None:
                why = "Not used for lenders" if lender and key in LENDER_NA else "Not available" if blanks.get(key) else "Not reported"
                pairs.append((label, f"{shown}\n{why}"))
            else:
                sub = "Latest" if period == "latest" else (period or "")
                pairs.append((label, f"{shown}  ({sub}{' · Reported, year-end equity' if key == 'roe' else ''})" if sub or key == "roe" else shown))
        self.story.append(_p("Headline figures", self.st["h3"]))
        self.kv(pairs, 4)

    # -- 01 Company (Sections2.BusinessSection)
    def business(self) -> None:
        s = self.sec.get("summary") or {}
        p = s.get("profile") or {}
        self.head("business")
        desc = re.sub(r"\s+", " ", p.get("description") or "Neither of our data sources holds a description of this company yet. The sector, the exchange "
                      "codes and the announcements below are still shown.")
        self.story.append(_p(desc, self.st["base"]))
        self.story.append(Spacer(1, 4))
        mc = p.get("marketCapCr")
        self.kv([("Market cap", "₹" + cr(mc) + " Cr" if mc else BLANK), ("Employees", nf(p["employees"], 0) if p.get("employees") else BLANK),
                 ("NSE code", p.get("nse") or BLANK), ("BSE code", str(p.get("bse") or BLANK))])

    # -- 02 Strengths and weaknesses (KeyFindings.tsx)
    def notes(self) -> None:
        s = self.sec.get("summary") or {}
        watch, good = s.get("watchouts") or [], s.get("strengths") or []
        self.head("notes", f"{len(watch)} to watch · {len(good)} {'positive' if len(good) == 1 else 'positives'} (stored scorecard notes)")
        rows = [["", "Finding", "What it says"]]
        tones = {}
        for tag, items, col in (("Watch", watch, colors.HexColor("#9a6b00")), ("Strength", good, POS)):
            for it in items:
                rows.append([tag, _p(it.get("title"), self.st["cell"]), _p(it.get("text"), self.st["cell"])])
                tones[(0, len(rows) - 1)] = col
        if len(rows) == 1:
            self.story.append(_p("Nothing stands out yet.", self.st["small"]))
        else:
            self.story.append(_table(rows, [18 * mm, 55 * mm, None], self.st, tones=tones, align_right_from=99))
        self.story.append(_p("Red flag column: the website works it out in the browser from the profit and loss checks and the earnings checks; not "
                             "drawn here.", self.st["tiny"]))

    # -- 03 Price (Sections.PriceSection)
    def price(self) -> None:
        s, pr = self.sec.get("summary") or {}, self.sec.get("price") or {}
        one = self.sec.get("price-1Y") or {}
        t = one.get("technical") or pr.get("technical") or {}
        c = ((one.get("series") or {}).get("c") or [])
        chg = (c[-1] / c[0] - 1) * 100 if len(c) > 1 and c[0] else None
        self.head("price", "1Y daily closes, as the page opens. The chart and the intraday views are not drawn.")
        if chg is not None:
            line = f"Over this period the price {'rose' if chg >= 0 else 'fell'} {nf(abs(chg), 1)}%."
            if t.get("vsEma200Pct") is not None:
                v = t["vsEma200Pct"]
                trend = ("which suggests the longer trend is weak" if v < 0 else
                         "after a fall: its 50-day average is still below the 200-day, so the longer trend has not turned up yet"
                         if t.get("ema50") is not None and t.get("ema200") is not None and t["ema50"] < t["ema200"] else "which suggests the longer trend is healthy")
                line += f" It trades {nf(abs(v), 1)}% {'below' if v < 0 else 'above'} its 200-day average, {trend}."
            self.plain(line)
        rg = s.get("range52") or {}
        self.kv([("52W high", BLANK if rg.get("high") is None else "₹" + nf(rg["high"])), ("52W low", BLANK if rg.get("low") is None else "₹" + nf(rg["low"])),
                 ("Range change", BLANK if chg is None else signed(chg)), ("vs 200-day average", BLANK if t.get("vsEma200Pct") is None else signed(t["vsEma200Pct"]))])
        self.story.append(_p("Momentum", self.st["h3"]))
        self.kv([("RSI (14)", BLANK if t.get("rsi14") is None else nf(t["rsi14"], 1)), ("vs 50-day average", signed(t.get("vsEma50Pct"))),
                 ("vs 200-day average", signed(t.get("vsEma200Pct"))), ("", "")])
        rows = [["Period", "Price", "Dividends", "Total return (price + dividends)", "A year"]]
        tones = {}
        for i, r in enumerate(s.get("returns") or [], start=1):
            tot = ("held back" if r.get("withheld") else "n/a") if r.get("total") is None else signed(r["total"])
            rows.append([r.get("period"), signed(r.get("price")) if r.get("price") is not None else BLANK,
                         signed(r.get("dividend")) if r.get("dividend") is not None else BLANK, tot,
                         signed(r.get("annualised")) if r.get("annualised") is not None else BLANK])
            for ci in (1, 2, 3, 4):
                tn = _tone(rows[-1][ci])
                if tn is not None:
                    tones[(ci, i)] = tn
        self.story.append(_p("Total return (price + dividends)", self.st["h3"]))
        self.story.append(_table(rows, [32 * mm, 30 * mm, 30 * mm, 50 * mm, 30 * mm], self.st, tones=tones))
        self.story.append(_p("“n/a” means this company's price history does not cover that period. “Held back” means the dividend part of that figure did "
                             "not pass FinLit's checks.", self.st["tiny"]))
        st = self.sec.get("stats") or {}
        if st.get("available"):
            dd, vol = st.get("drawdown") or {}, st.get("volatility") or {}
            self.story.append(_p("Price statistics", self.st["h3"]))
            self.kv([("Sessions", nf(st.get("sessions") or 0, 0)), ("From", date_in(st.get("from"))), ("To", date_in(st.get("to"))),
                     ("A year (CAGR)", pct(st.get("cagrPct"), 1)), ("Deepest fall", pct((dd.get("max") or {}).get("pct"), 1)),
                     ("Below its high now", pct(dd.get("current"), 1)), ("Volatility now (60 days)", pct(vol.get("current"), 1)),
                     ("Volatility median", pct(vol.get("median"), 1))])

    # -- 04 Latest quarter (Sections4.QuarterSection)
    def quarter(self) -> None:
        q = ((self.sec.get("financials") or {}).get("quarterly") or {}).get("pl") or {}
        per = q.get("periods") or []
        if len(per) < 2:
            return
        n, last = len(per), len(per) - 1
        back = lambda months: (lambda j: -1 if j is None else j)(quarter_back(q.get("periodEnds"), per, last, months))  # noqa: E731
        yo, qo = back(12), back(3)          # by the quarters' ends; -1: that quarter is not in the table
        rows_ = q.get("rows") or {}
        row = lambda k: list(rows_.get(k) or [None] * n)  # noqa: E731
        chg = lambda a, b: None if a is None or b is None or not b else (a - b) / abs(b) * 100  # noqa: E731
        ends = q.get("periodEnds") or []
        end = date_long(ends[last]) if len(ends) > last and ends[last] else per[last]
        self.head("quarter", f"Quarter ended {end}. Compared with the previous quarter and the same quarter a year earlier.")
        rev, op, npf, ep = row("revenue"), row("operating_profit"), row("net_profit"), row("eps")
        rev_r = sanity.ratio_revenue(rev)   # tasks #789, #940: no margin or growth on a revenue of zero or below
        ratio = lambda a, b: [x / b[i] * 100 if x is not None and b[i] else None for i, x in enumerate(a)]  # noqa: E731
        opm, npm = ratio(op, rev_r), ratio(npf, rev_r)
        rvy, npy = chg(rev_r[last], rev_r[yo] if yo >= 0 else None), chg(npf[last], npf[yo] if yo >= 0 else None)
        if rvy is not None and npy is not None:
            line = (f"In the latest quarter, sales {'grew' if rvy >= 0 else 'fell'} {nf(abs(rvy), 1)}% and profit {'rose' if npy >= 0 else 'fell'} "
                    f"{nf(abs(npy), 1)}% compared with the same quarter last year.")
            if opm[last] is not None and yo >= 0 and opm[yo] is not None:
                line += f" The operating margin {'widened' if opm[last] >= opm[yo] else 'narrowed'} from {nf(opm[yo], 1)}% to {nf(opm[last], 1)}%."
            self.plain(line)

        def delta(v: Optional[float], label: str) -> str:
            return f"{label} {BLANK}" if v is None else ("▲ +" if v >= 0 else "▼ " + MINUS) + nf(abs(v), 1) + f"% {label}"
        money = lambda x: BLANK if x is None else (MINUS if x < 0 else "") + "₹" + cr(abs(x)) + " Cr"  # noqa: E731
        g = lambda s: rev_r if s is rev else s  # noqa: E731
        tiles = [("Revenue", money(rev[last]), "", rev), ("Operating profit", money(op[last]), f"{nf(opm[last], 1)}% margin" if opm[last] is not None else "", op),
                 ("Net profit", money(npf[last]), f"{nf(npm[last], 1)}% margin" if npm[last] is not None else "", npf),
                 ("Earnings per share", BLANK if ep[last] is None else (MINUS if ep[last] < 0 else "") + "₹" + nf(ep[last], 2), "", ep)]
        self.kv([(k, f"{v}{('  · ' + sub) if sub else ''}\n{delta(chg(g(s)[last], g(s)[yo] if yo >= 0 else None), 'vs year ago')}\n"
                     f"{delta(chg(g(s)[last], g(s)[qo] if qo >= 0 else None), 'vs last quarter')}") for k, v, sub, s in tiles], 4)
        self.notes_pl(q)
        cols = [i for i in (last, qo, yo) if i >= 0]
        hdr = ["Line"] + [per[i] + (" (latest)" if i == last else " (last quarter)" if i == qo else " (year ago)") for i in cols] + [
            "vs last quarter", "vs year ago"]
        rows, bold, tones = [hdr], [], {}
        total = (("Total income", "total_income", False),) if sanity.total_only_of(q) else ()
        for label, key, tot in (*QUARTER_LINES[:1], *total, *QUARTER_LINES[1:]):
            v = row(key)
            if not any(x is not None for x in v):
                continue
            w = rev_r if key == "revenue" else v
            qoq, yoy = chg(w[last], w[qo]) if qo >= 0 else None, chg(w[last], w[yo]) if yo >= 0 else None
            tag = lambda c: BLANK if c is None else ("+" if c >= 0 else MINUS) + nf(abs(c), 1) + "%"  # noqa: E731
            rows.append([label] + [BLANK if v[i] is None else num(v[i], 2 if label.startswith("EPS") else 0) for i in cols] + [tag(qoq), tag(yoy)])
            r = len(rows) - 1
            if tot or label in ("Revenue", "Net profit"):
                bold.append(r)
            for ci, c in ((len(cols) + 1, qoq), (len(cols) + 2, yoy)):
                if c is not None:
                    tones[(ci, r)] = POS if c >= 0 else NEG
        self.story.append(_p("Profit and loss for the quarter  (₹ Crore)", self.st["h3"]))
        self.story.append(_table(rows, [44 * mm] + [26 * mm] * len(cols) + [24 * mm, 24 * mm], self.st, latest_col=1, bold_rows=bold, tones=tones))
        self.story.append(_p("Figures are as reported on the exchange filing.", self.st["tiny"]))

    # -- 05 Financials (Sections.FinancialsSection), landscape
    def notes_pl(self, tbl: Dict[str, Any]) -> None:
        """Task #940: the periods without revenue from operations, with their total income, in plain words."""
        for e in sanity.no_sales_of(tbl).values():
            self.story.append(_p(f"{e['period']}: {sanity.no_sales_text(e)}. Its margins and growth rates are {sanity.NO_SALES_RATIOS}.", self.st["tiny"]))

        only = list(sanity.total_only_of(tbl).values())
        if only:   # task #944
            self.story.append(_p(f"{', '.join(str(e['period']) for e in only)}: {sanity.TOTAL_ONLY_NOTE}. The total income is in its own row; margins and "
                                 f"growth rates in revenue are {sanity.TOTAL_ONLY_RATIOS}.", self.st["tiny"]))

    def financials(self) -> None:
        f = self.sec.get("financials") or {}
        y = f.get("yearly") or {}
        basis = ((f.get("meta") or {}).get("statement") or "consolidated")
        self.story += [NextPageTemplate("landscape"), PageBreak()]
        self.head("financials", f"{'Consolidated' if basis == 'consolidated' else 'Standalone'}, ₹ crore. L Cr = lakh crore. FY = April–March.")
        pl, cfl = y.get("pl") or {}, y.get("cf") or {}

        def yoy(series: List[Optional[float]], lag: int = 1) -> Optional[float]:
            if len(series) <= lag:
                return None
            a, b = series[-1], series[-1 - lag]
            return None if a is None or b is None or b <= 0 else (a / b - 1) * 100
        rev, npf, opc = list((pl.get("rows") or {}).get("revenue") or []), list((pl.get("rows") or {}).get("net_profit") or []), list((cfl.get("rows") or {}).get("operating") or [])
        rev_r = sanity.ratio_revenue(rev)
        margin = [n / r * 100 if r and n is not None else None for r, n in zip(rev_r, npf)]
        fy, cfy = (pl.get("periods") or [""])[-1], (cfl.get("periods") or [""])[-1]
        mdelta = margin[-1] - margin[-2] if len(margin) > 1 and margin[-1] is not None and margin[-2] is not None else None
        tiles = [("Revenue", fy, rev[-1] if rev else None, "cr", yoy(rev_r), "%"), ("Net profit", fy, npf[-1] if npf else None, "cr", yoy(npf), "%"),
                 ("Operating cash", cfy, opc[-1] if opc else None, "cr", yoy(opc), "%"), ("Net margin", fy, margin[-1] if margin else None, "pct", mdelta, " pts")]
        self.kv([(f"{k} · {p_}", f"{BLANK if v is None else ('₹' + cr(v) + ' Cr' if u == 'cr' else nf(v) + '%')}   "
                                 f"{BLANK if d is None else signed(d, 1, sfx)} YoY") for k, p_, v, u, d, sfx in tiles], 4)
        if rev and npf and yoy(rev_r) is not None and yoy(npf) is not None:
            rv, np_ = yoy(rev_r), yoy(npf)
            self.plain(f"Sales {'grew' if rv >= 0 else 'fell'} {nf(abs(rv), 1)}% last year and profit {'rose' if np_ >= 0 else 'fell'} {nf(abs(np_), 1)}%.")
        for kind, title in (("pl", "Profit & loss"), ("bs", "Balance sheet"), ("cf", "Cash flow"), ("q", "Profit & loss, quarterly")):
            tbl = ((f.get("quarterly") or {}).get("pl") if kind == "q" else y.get(kind)) or {}
            self.fin_table(kind, title, tbl, basis, len(pl.get("periods") or []))
        self.story += [NextPageTemplate("portrait"), PageBreak()]

    def fin_table(self, kind: str, title: str, tbl: Dict[str, Any], basis: str, pl_years: int) -> None:
        per, rows_ = tbl.get("periods") or [], tbl.get("rows") or {}
        if not per:
            self.story.append(_p(f"{title}: no figures in this source.", self.st["small"]))
            return
        self.story.append(_p(title, self.st["h3"]))
        if kind in ("pl", "q"):
            self.notes_pl(tbl)
        if kind != "q":
            for g in _year_gaps(per):
                self.story.append(_p(f"No {basis} figures for {g} in our data sources: the columns on either side are not consecutive years.", self.st["tiny"]))
            if kind in ("bs", "cf") and len(per) < pl_years:
                self.story.append(_p(f"Our data sources hold {len(per)} year{'s' if len(per) != 1 else ''} of {'balance sheet' if kind == 'bs' else 'cash flow'} "
                                     f"figures for this company, against {pl_years} of profit and loss.", self.st["tiny"]))
        spec = FIN_ROWS["pl" if kind == "q" else kind]
        if kind in ("pl", "q") and sanity.total_only_of(tbl):
            spec = (spec[0], ("total_income", "Total income", False), *spec[1:])
        keys = [(k, lab, tot) for k, lab, tot in spec if rows_.get(k)]
        width = landscape(A4)[0] - 24 * mm
        for a, b in _chunks(len(per), 12):
            chg_cols = ["vs last qtr", "vs year ago"] if kind == "q" else ([] if kind == "cf" else ["vs last year"])
            show_chg = b == len(per)
            hdr = ["₹ Cr"] + per[a:b] + (chg_cols if show_chg else [])
            rows, bold, tones = [hdr], [], {}
            for k, lab, tot in keys:
                v = list(rows_[k])
                cells = [BLANK if x is None else (num(x, 2) if k == "eps" else cr(x)) for x in v[a:b]]
                extra: List[str] = []
                if show_chg:
                    lags = (1, 4) if kind == "q" else (() if kind == "cf" else (1,))
                    for lag in lags:
                        g = None
                        if len(v) > lag and v[-1] is not None and v[-1 - lag] is not None and v[-1 - lag] > 0 and (k != "revenue" or v[-1] > 0):
                            g = (v[-1] / v[-1 - lag] - 1) * 100
                        extra.append(BLANK if g is None else signed(g, 1))
                rows.append([lab] + cells + extra)
                r = len(rows) - 1
                if tot:
                    bold.append(r)
                for i, e in enumerate(extra):
                    tn = _tone(e)
                    if tn is not None:
                        tones[(1 + (b - a) + i, r)] = tn
            ncol = len(hdr) - 1
            label_w = 52 * mm
            w = (width - label_w) / max(ncol, 1)
            self.story.append(_table(rows, [label_w] + [min(w, 24 * mm)] * ncol, self.st, latest_col=(b - a) if b == len(per) else None,
                                     bold_rows=bold, tones=tones, size=7.2))
            self.story.append(Spacer(1, 4))

    # -- 07 Segments (Sections2.SegmentCard)
    def segments(self) -> None:
        seg = self.sec.get("segments") or {}
        latest = seg.get("latest") or []
        per = seg.get("periods") or []
        self.head("segments")
        if not latest:
            self.story.append(_p("Segment history is not available for this company." if seg else "This company does not report revenue by segment.", self.st["small"]))
            return
        self.story.append(_p(f"Revenue by business segment · {per[-1] if per else ''}", self.st["h3"]))
        rows, tones = [["Segment", "Share of all segments' revenue", "Revenue", "vs last year", "Margin"]], {}
        for x in latest:
            m = x["ebit"] / x["revenue"] * 100 if x.get("ebit") is not None and x.get("revenue") else None
            g = x.get("growthPct")
            rows.append([_p(x.get("name"), self.st["cell"]), BLANK if x.get("sharePct") is None else pct(x["sharePct"], 1),
                         BLANK if x.get("revenue") is None else f"₹{cr(x['revenue'])} Cr", BLANK if g is None else signed(g, 1) + " vs last year",
                         BLANK if m is None else f"{nf(m, 1)}% margin"])
            if g is not None:
                tones[(3, len(rows) - 1)] = POS if g >= 0 else NEG
        self.story.append(_table(rows, [58 * mm, 36 * mm, 32 * mm, 30 * mm, 26 * mm], self.st, tones=tones))
        top = latest[0]
        conc = top.get("sharePct") or 0
        self.story.append(_p(f"{top.get('name')} brings in {nf(conc, 0)}% of revenue, so the business depends mostly on one segment." if conc >= 70 else
                             "Revenue is spread across several segments, which spreads the risk.", self.st["small"]))
        hist = seg.get("segments") or {}
        if per and hist:
            self.story.append(_p("Segment revenue over the years (₹ Cr)", self.st["h3"]))
            for a, b in _chunks(len(per), 8):
                rows = [["Segment"] + per[a:b]]
                for name, d in hist.items():
                    rows.append([_p(name, self.st["cell"])] + [BLANK if v is None else cr(v) for v in (d.get("revenue") or [])[a:b]])
                self.story.append(_table(rows, [52 * mm] + [16 * mm] * (b - a), self.st, latest_col=(b - a) if b == len(per) else None))

    # -- 08 Ratios (Sections3.RatiosSection)
    def ratios(self) -> None:
        r = self.sec.get("ratios") or {}
        latest, gloss = r.get("latest") or {}, r.get("glossary") or {}
        self.head("ratios", "Latest value with its period.")
        for n in r.get("notes") or []:
            self.story.append(_p(n, self.st["tiny"]))
        self.story.append(_p("All ratios today", self.st["h3"]))
        cells = []
        for g in r.get("groups") or []:
            keys = [k for k in g.get("keys") or [] if k in latest and not (DUPES.get(k) and DUPES[k] in latest)]
            if not keys:
                continue
            lines = [f"<b>{escape(_txt(g.get('label')))}</b>  <font size=\"6.8\" color=\"#{MUTED.hexval()[2:]}\">{len(keys)} ratios</font>"]
            for k in keys:
                e = latest[k]
                mark = "▲" if e.get("better") == "higher" else "▼" if e.get("better") == "lower" else "•"
                lines.append(f"{mark} {escape(_txt(e.get('label')))}: <b>{escape(_txt(fmt_unit(e.get('value'), e.get('unit'))))}</b>"
                             f" <font size=\"6.6\" color=\"#{MUTED.hexval()[2:]}\">{escape(_txt(e.get('period') or ''))}</font>")
            cells.append(_pm("<br/>".join(lines), self.st["cell"]))
        grid = [cells[i:i + 3] + [""] * (3 - len(cells[i:i + 3])) for i in range(0, len(cells), 3)]
        if grid:
            w = (A4[0] - 28 * mm) / 3
            t = Table(grid, colWidths=[w] * 3, hAlign="LEFT")
            t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.4, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
            self.story.append(t)
        self.story.append(_p("▲ higher is usually better · ▼ lower is usually better", self.st["tiny"]))
        hist = r.get("history") or {}
        per, rows_ = hist.get("periods") or [], hist.get("rows") or {}
        if per:
            self.story.append(_p("Ratio history", self.st["h3"]))
            rows, tones = [["Ratio"] + per + ["Change"]], {}
            for k, vals in rows_.items():
                if not (gloss.get(k) or {}).get("label"):
                    continue
                unit = (latest.get(k) or gloss.get(k) or {}).get("unit")
                vals = list(vals)
                cells = [BLANK if x is None else num(x, 0 if unit == "days" else 2) for x in vals]
                ch = BLANK
                if len(vals) > 1 and vals[-1] is not None and vals[-2] is not None:
                    d = vals[-1] - vals[-2]
                    sg = "+" if d > 0 else MINUS if d < 0 else ""
                    ch = f"{sg}{nf(abs(d), 0)} days" if unit == "days" else f"{sg}{nf(abs(d), 2)}×" if unit == "x" else f"{sg}{nf(abs(d), 2)} pts"
                rows.append([gloss[k]["label"]] + cells + [ch])
                better = gloss[k].get("better") or (latest.get(k) or {}).get("better")
                if ch != BLANK and better in ("higher", "lower"):
                    up = not ch.startswith(MINUS)
                    tones[(len(per) + 1, len(rows) - 1)] = POS if (up if better == "higher" else not up) else NEG
            self.story.append(_table(rows, [48 * mm] + [15 * mm] * len(per) + [20 * mm], self.st, latest_col=len(per), tones=tones, size=7.0))
        vh = r.get("valuationHistory") or {}
        if vh.get("periods"):
            self.story.append(_p("Valuation history · How much investors paid over the years", self.st["h3"]))
            names = {"pe": "P/E", "pb": "P/B", "ps": "P/S", "average_price": "Average price (₹)"}
            rows = [["Measure"] + list(vh["periods"]) + ["Average"]]
            for k, lab in names.items():
                v = [x for x in (vh.get("rows") or {}).get(k) or []]
                if not v:
                    continue
                have = [x for x in v if x is not None]
                fmt = (lambda x: nf(x, 2)) if k == "average_price" else (lambda x: nf(x, 1) + "×")
                rows.append([lab] + [BLANK if x is None else fmt(x) for x in v] + [fmt(sum(have) / len(have)) if have else BLANK])
            self.story.append(_table(rows, [40 * mm] + [15 * mm] * len(vh["periods"]) + [18 * mm], self.st, latest_col=len(vh["periods"]), size=7.0))

    # -- 11 Dividends (Sections2.DividendsSection)
    def dividends(self) -> None:
        e = self.sec.get("events") or {}
        r = self.sec.get("ratios") or {}
        if not e:
            return
        self.head("dividends", "Amounts are adjusted for splits and bonuses.")
        fy = e.get("dividendsByFY") or {}
        part = set(fy.get("partial") or [])
        years = [(p, (fy.get("dps") or [])[i] if i < len(fy.get("dps") or []) and (fy.get("dps") or [])[i] is not None else 0.0, p in part)
                 for i, p in enumerate(fy.get("periods") or [])]
        ended = [y for y in years if not y[2]]
        partial = next((y for y in years if y[2]), None)
        fi = next((i for i, y in enumerate(ended) if y[1] > 0), -1)
        first, last = (ended[fi] if fi >= 0 else None), (ended[-1] if ended else None)
        span = len(ended) - 1 - fi if fi >= 0 else 0
        cagr = ((last[1] / first[1]) ** (1 / span) - 1) * 100 if first and last and last[1] > 0 and span > 0 else None
        counted = [y for y in years if not y[2] or y[1] > 0]
        streak = 0
        for y in reversed(counted):
            if y[1] <= 0:
                break
            streak += 1
        rising = 0
        for i in range(len(years) - 1, 0, -1):
            if years[i][1] < years[i - 1][1]:
                break
            rising += 1
        payout = ((r.get("latest") or {}).get("dividend_payout") or {}).get("value")
        yld = e.get("dividendYieldTtm")
        if yld is not None:
            yrs = (" It has not paid a dividend in its latest financial year." if streak == 0 else " It paid a dividend in the last financial year." if streak == 1
                   else f" It has paid a dividend in each of the last {streak} financial years" + (f", and raised it {rising} years in a row" if rising >= 2 else "") + ".")
            self.plain(f"For every ₹100 invested at today's price, this company pays about ₹{nf(yld, 2)} a year.{yrs}"
                       + (f" It keeps about {nf(100 - payout, 0)}% of its profit to grow the business." if payout is not None else ""))
        safe = None if payout is None else "Comfortable" if payout < 40 else "Moderate" if payout < 70 else "Stretched"
        self.kv([("Dividend yield", pct(yld)), ("Share of profit paid out", BLANK if payout is None else f"{nf(payout, 0)}% · {safe}"),
                 ("Dividend growth", BLANK if cagr is None else ("+" if cagr >= 0 else MINUS) + nf(abs(cagr), 0) + "% a year"),
                 ("Years paid in a row", f"{streak} of {len(counted)}")])
        if first and last:
            self.story.append(_p(f"From ₹{nf(first[1], 2)} ({first[0]}) to ₹{nf(last[1], 2)} ({last[0]}) per share." + (f" {partial[0]} is not over yet." if partial else ""),
                                 self.st["small"]))
        if years:
            self.story.append(_p("Dividend per share by year (₹, adjusted)", self.st["h3"]))
            un = fy.get("dpsUnadjusted") or []
            rows = [["Financial year"] + [p + (" (so far)" if pt else "") for p, _v, pt in years],
                    ["Dividend per share"] + [nf(v, 2) for _p_, v, _pt in years]]
            if un:
                rows.append(["As declared"] + [BLANK if x is None else nf(x, 2) for x in un])
            self.story.append(_table(rows, [34 * mm] + [17 * mm] * len(years), self.st, latest_col=len(years)))
            if fy.get("basis"):
                self.story.append(_p(fy["basis"], self.st["tiny"]))
        divs = [a for a in e.get("actions") or [] if str(a.get("type", "")).endswith("dividend")]
        if divs:
            self.story.append(_p("Recent payouts", self.st["h3"]))
            rows = [["Date", "Kind", "Amount", "Adjusted", "For"]]
            for a in divs[:6]:
                kind = {"interim_dividend": "Interim", "special_dividend": "Special"}.get(a.get("type"), "Final")
                amt = a.get("amount") or 0
                rows.append([date_in(a.get("date")), kind, "₹" + nf(amt, 2 if amt % 1 else 0), "₹" + nf(a.get("adjustedAmount") or 0, 2), a.get("forFY") or BLANK])
            self.story.append(_table(rows, [30 * mm, 26 * mm, 26 * mm, 26 * mm, 22 * mm], self.st))
        acts = [a for a in e.get("actions") or [] if a.get("type") in ("split", "bonus", "rights", "buyback")]
        self.story.append(_p("Bonus and splits", self.st["h3"]))
        if acts:
            rows = [["Date", "Action", "Ratio"]] + [[date_in(a.get("date")), a.get("title") or a.get("type"), a.get("ratio") or BLANK] for a in acts]
            self.story.append(_table(rows, [30 * mm, 90 * mm, 30 * mm], self.st, align_right_from=99))
        else:
            self.story.append(_p("No bonus issue or split in the years this source covers.", self.st["small"]))

    # -- 12 Shareholding (own/OwnershipSection)
    def ownership(self) -> None:
        o = self.sec.get("ownership") or {}
        per, latest = o.get("periods") or [], o.get("latest") or []
        if not (latest and per):
            self.head("ownership")
            self.story.append(_p("Shareholding data for this company has not been loaded yet.", self.st["small"]))
            return
        self.head("ownership", f"Shareholding pattern, {per[-1]}")
        rows, tones = [["Owners today", per[-1], f"Change since {o.get('comparedWith') or 'a year ago'}"]], {}
        for x in latest:
            c = x.get("change1yPts")
            rows.append([x.get("label"), BLANK if x.get("value") is None else pct(x["value"]), BLANK if c is None else ("+" if c > 0 else MINUS if c < 0 else "") + nf(abs(c)) + " pts"])
            if c:
                tones[(2, len(rows) - 1)] = POS if c > 0 else NEG
        self.story.append(_table(rows, [70 * mm, 30 * mm, 50 * mm], self.st, tones=tones))
        series = o.get("series") or {}
        labels = {x.get("key"): x.get("label") for x in latest}
        a = max(0, len(per) - 8)
        self.story.append(_p("Pattern over time (%), the latest eight filings", self.st["h3"]))
        rows = [["Owner"] + per[a:]]
        for k, vals in series.items():
            rows.append([labels.get(k) or k] + [BLANK if v is None else nf(v) for v in list(vals)[a:]])
        self.story.append(_table(rows, [52 * mm] + [16 * mm] * (len(per) - a), self.st, latest_col=len(per) - a))
        self.story.append(_p("pts = percentage points of the company. From quarterly shareholding filings. Information only, not advice.", self.st["tiny"]))

    # -- 13 Peers (Sections3.PeersSection)
    def peers(self) -> None:
        p = self.sec.get("peers") or {}
        sym = self.rep.get("symbol")
        peers = [x for x in p.get("symbols") or [] if x != sym]
        if not peers:
            return
        self.head("peers", "The closest peers, as this source lists them. Their names and figures come from FinLit's database; not drawn here.")
        self.story.append(_p(" · ".join(peers), self.st["base"]))

    def not_drawn(self) -> None:
        self.story.append(CondPageBreak(60 * mm))
        self.story.append(_p("Not in this report", self.st["h2"]))
        lines = [f"Scores · {NOT_DRAWN['prism']}"] + [f"{n} {h} · {NOT_DRAWN.get(i, '')}" for i, n, h, d in REPORT_SECTIONS if not d] + list(NOT_DRAWN_EXTRA)
        self.story.append(_pm("<br/>".join("• " + escape(_txt(x)) for x in lines), self.st["small"]))

    def requests(self) -> None:
        parts = self.rep.get("parts")
        errs = self.rep.get("errors") or {}
        if parts is None and not errs:
            return
        self.story.append(CondPageBreak(60 * mm))
        self.story.append(_p("Every request", self.st["h2"]))
        if parts is not None:
            rows = [["Part", "HTTP status", "X-FDP-Source"]] + [[k, str(v.get("status") if v.get("status") is not None else "no answer"), v.get("source") or BLANK]
                                                                for k, v in sorted(parts.items())]
            self.story.append(_table(rows, [50 * mm, 30 * mm, 40 * mm], self.st, align_right_from=99))
        if errs:
            self.story.append(_p("Parts without an answer: " + ", ".join(f"{k} ({v})" for k, v in sorted(errs.items())), self.st["small"]))

    def build(self) -> List[Any]:
        self.header()
        self.business()
        self.notes()
        self.price()
        self.quarter()
        self.financials()
        self.segments()
        self.ratios()
        self.dividends()
        self.ownership()
        self.peers()
        self.not_drawn()
        self.requests()
        return self.story


def _year_gaps(periods: Sequence[str]) -> List[str]:
    ys = [int(m.group(1)) if (m := re.fullmatch(r"FY(\d{2})", p)) else None for p in periods]
    out = []
    for a, b in zip(ys, ys[1:]):
        if a is not None and b is not None and b - a > 1:
            out.append(f"FY{a + 1:02d}" if b - a == 2 else f"FY{a + 1:02d} to FY{b - 1:02d}")
    return out


def _dates(dates: Dict[str, Optional[str]]) -> str:
    d = []
    if dates.get("price"):
        d.append("price " + date_in(dates["price"]))
    if dates.get("fundamentals"):
        d.append("statements " + str(dates["fundamentals"]))
    return ", ".join(d) if d else BLANK


def footer_text(source: str, dates: Dict[str, Optional[str]], generated_at: datetime, platform_dates: Optional[Dict[str, Optional[str]]] = None) -> str:
    bits = [f"Source: {source}"]
    if platform_dates is None:
        bits.append("Data: " + _dates(dates))
    else:
        bits.append(f"Data: FinEdge {_dates(dates)}; platform {_dates(platform_dates)}")
    bits.append("Generated " + _ist(generated_at))
    return " · ".join(bits)       # "For internal comparison only" is the footer's second line, on every page


def _render(story: List[Any], footer: str, title: str) -> bytes:
    buf = io.BytesIO()
    doc = _Doc(buf, footer, title)
    doc.build(story)
    return buf.getvalue()


def render_report_pdf(rep: Dict[str, Any], *, generated_at: datetime) -> bytes:
    """One company's report (report_sources.finedge_report / platform_report) as the website shows it."""
    _fonts()
    r = _Report(rep)
    story = r.build()
    name = ((r.sec.get("summary") or {}).get("profile") or {}).get("name") or rep.get("symbol")
    return _render(story, footer_text(rep.get("source") or "", rep.get("dates") or {}, generated_at), f"{name}: {rep.get('source')} report")


# ------------------------------------------------------------------------------------------------ the comparison
def _short_field(field: str) -> str:
    """The field without the period ids (they have their own column); other row ids (a name, a symbol) stay."""
    def keep(m: "re.Match[str]") -> str:
        ids = [x for x in m.group(1).split(",") if not re.match(r"(period_end|year|date|ex_date|record_date|header|announcement_date)=", x)]
        return "[" + ",".join(ids) + "]" if ids else ""
    s = re.sub(r"\[([^\]]*)\]", keep, field)
    s = re.sub(r"\.(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}$", "", s)
    return s if len(s) <= 64 else s[:30] + "…" + s[-33:]


def _val(v: Any) -> str:
    if v is None or v == "":
        return BLANK
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, (int, float)):            # the raw figure as the source sent it (rupees, codes, dates like 20260331): no grouping
        if float(v).is_integer() and abs(v) < 1e18:
            return (MINUS if v < 0 else "") + str(abs(int(v)))
        t = f"{abs(float(v)):.6f}".rstrip("0").rstrip(".")
        return (MINUS if v < 0 else "") + t
    s = str(v)
    return s if len(s) <= 28 else s[:27] + "…"


def _kpi_values(rep: Optional[Dict[str, Any]]) -> Dict[str, str]:
    if not rep:
        return {}
    sec = rep.get("sections") or {}
    s, r = sec.get("summary") or {}, sec.get("ratios") or {}
    metrics = {m.get("key"): m for m in s.get("keyMetrics") or []}
    latest = r.get("latest") or {}
    out = {"Price": "₹" + nf((s.get("quote") or {}).get("price")) if (s.get("quote") or {}).get("price") is not None else BLANK}
    for key, label in KPI_SPEC:
        m, e = metrics.get(key) or {}, latest.get(key) or {}
        val = (s.get("profile") or {}).get("marketCapCr") if key == "market_cap" else None
        val = val if val is not None else (m.get("value") if m.get("value") is not None else e.get("value"))
        out[label] = fmt_unit(val, m.get("unit") or e.get("unit")) + (f" ({m.get('period') or e.get('period')})" if val is not None and (m.get("period") or e.get("period")) else "")
    fin = (sec.get("financials") or {}).get("yearly") or {}
    pl = fin.get("pl") or {}
    if pl.get("periods"):
        for k, lab in (("revenue", "Revenue"), ("net_profit", "Net profit"), ("eps", "EPS (₹)")):
            v = ((pl.get("rows") or {}).get(k) or [None])[-1]
            out[f"{lab}, {pl['periods'][-1]}"] = BLANK if v is None else (num(v, 2) if k == "eps" else "₹" + cr(v) + " Cr")
    return out


def render_comparison_pdf(cmp: Dict[str, Any], *, generated_at: datetime, fe: Optional[Dict[str, Any]] = None, pf: Optional[Dict[str, Any]] = None) -> bytes:
    """data_source.compare_company's result (with its Part 13R categories) as a PDF: page 1 the summary, then every figure by section."""
    _fonts()
    st = _styles()
    story: List[Any] = []
    rows_all = cmp.get("rows") or []
    name = (((fe or {}).get("sections") or {}).get("summary") or {}).get("profile", {}).get("name") or cmp.get("symbol")
    basis = cmp.get("statement") or "consolidated"
    story.append(_p(f"{name}: FinEdge vs FinLit Data Platform", st["title"]))
    story.append(_p(f"{basis.capitalize()} accounts · Every figure of {len(cmp.get('parts') or [])} requests compared with FinLit's 0.5% rule · As of {date_in(cmp.get('asOf'))}"
                    + (f" · The platform settled on {pf.get('statementUsed')} accounts" if pf and pf.get("statementUsed") and pf.get("statementUsed") != basis else ""),
                    st["small"]))
    cats = cmp.get("categories") or {}
    story.append(Spacer(1, 4))
    story.append(_p(f"{nf(cats.get('same', 0), 0)} of {nf(cmp.get('fields', 0), 0)} figures the same", st["big"]))
    story.append(_p("Same: within 0.5%. Differs: both have it, more than 0.5% apart. Missing on our side: FinEdge has it, the platform does not "
                    "(FinEdge's zero-fills are here, explained). Only on our side: the platform only. Lagging: a FinEdge period newer than the platform's "
                    f"newest. Fields blank on both sides are not counted ({nf(cmp.get('blankBothSides') or 0, 0)}).", st["tiny"]))
    # the grid: sections x categories
    secs = cmp.get("sections") or {}
    hdr = ["Section", "Figures", "Same", "Differs (unexplained)", "Differs (explained)", "Missing on our side (explained)", "Only on our side", "Lagging"]
    rows = [hdr]
    for s in CMP_SECTION_ORDER + tuple(k for k in secs if k not in CMP_SECTION_ORDER):
        v = secs.get(s)
        if not v:
            continue
        rows.append([cc.SECTION_LABEL.get(s, s), nf(v["fields"], 0), nf(v["same"], 0), nf(v["differsUnexplained"], 0),
                     nf(v["differs"] - v["differsUnexplained"], 0), f"{nf(v['missing_ours'], 0)} ({nf(v.get('missingExplained', 0), 0)})",
                     nf(v["only_ours"], 0), nf(v["lagging"], 0)])
    rows.append(["All", nf(cmp.get("fields", 0), 0), nf(cats.get("same", 0), 0),
                 nf(sum(v["differsUnexplained"] for v in secs.values()), 0), nf(cats.get("differs", 0) - sum(v["differsUnexplained"] for v in secs.values()), 0),
                 f"{nf(cats.get('missing_ours', 0), 0)} ({nf(sum(v.get('missingExplained', 0) for v in secs.values()), 0)})",
                 nf(cats.get("only_ours", 0), 0), nf(cats.get("lagging", 0), 0)])
    story.append(Spacer(1, 4))
    story.append(_table(rows, [34 * mm, 17 * mm, 17 * mm, 26 * mm, 24 * mm, 24 * mm, 22 * mm, 18 * mm], st, bold_rows=[len(rows) - 1]))
    # the headline figures as each report shows them
    kf, kp = _kpi_values(fe), _kpi_values(pf)
    if kf or kp:
        story.append(_p("Headline figures as each report shows them", st["h3"]))
        rows = [["Figure", "FinEdge report", "Platform report", ""]]
        tones = {}
        for k in list(kf) + [k for k in kp if k not in kf]:
            a, b = kf.get(k, BLANK), kp.get(k, BLANK)
            rows.append([k, a, b, "same" if a == b else "differs"])
            if a != b:
                tones[(3, len(rows) - 1)] = NEG
        story.append(_table(rows, [42 * mm, 50 * mm, 50 * mm, 20 * mm], st, tones=tones))
    # top differences
    top = cmp.get("top") or []
    story.append(_p("Top differences (not explained by a known reason)", st["h3"]))
    if top:
        rows = [["Section", "Part", "Field", "Period", "FinEdge", "Platform", "%"]]
        for t in top:
            rows.append([cc.SECTION_LABEL.get(t.get("section"), t.get("section")), t.get("part"), _p(_short_field(t.get("field") or ""), st["cell"]),
                         t.get("period") or BLANK, _val(t.get("finedge")), _val(t.get("platform")),
                         BLANK if t.get("diffPct") is None else nf(t["diffPct"], 1) + "%"])
        story.append(_table(rows, [22 * mm, 22 * mm, 52 * mm, 20 * mm, 22 * mm, 22 * mm, 14 * mm], st, align_right_from=4, size=7.0))
    else:
        story.append(_p("None: every difference has a known reason.", st["small"]))
    # explained by reason
    reasons = cmp.get("reasons") or []
    if reasons:
        story.append(_p("By reason", st["h3"]))
        rows = [["Reason", "Figures", "Explained", "Example"]]
        for e in reasons:
            ex = e.get("example") or {}
            rows.append([_p(e.get("reason"), st["cell"]), nf(e.get("count") or 0, 0), "yes" if e.get("explained") else "no",
                         _p(f"{ex.get('part')} · {_short_field(ex.get('field') or '')} · {ex.get('period') or ''}: {_val(ex.get('finedge'))} vs {_val(ex.get('platform'))}", st["cell"])])
        story.append(_table(rows, [62 * mm, 16 * mm, 16 * mm, None], st, align_right_from=1))
    # lagging: newest period per part
    parts = cmp.get("parts") or []
    story.append(_p("Newest period in each source", st["h3"]))
    rows, tones = [["Part", "X-FDP-Source", "FinEdge newest", "Age (days)", "Platform newest", "Age (days)", "Behind"]], {}
    for p in parts:
        has = p.get("hasPeriods")
        rows.append([p.get("part"), p.get("fdpSource") or BLANK, (p.get("finedgeNewest") or BLANK) if has else "no periods",
                     BLANK if p.get("finedgeAgeDays") is None else nf(p["finedgeAgeDays"], 0), (p.get("platformNewest") or BLANK) if has else "no periods",
                     BLANK if p.get("platformAgeDays") is None else nf(p["platformAgeDays"], 0),
                     (f"{p.get('behindPeriods')} period{'s' if p.get('behindPeriods') != 1 else ''}" if p.get("lagging") else "no")])
        if p.get("lagging"):
            tones[(6, len(rows) - 1)] = NEG
    story.append(_table(rows, [30 * mm, 26 * mm, 26 * mm, 18 * mm, 26 * mm, 18 * mm, 22 * mm], st, tones=tones, align_right_from=3))
    # every figure, section by section (landscape)
    story += [NextPageTemplate("landscape"), PageBreak()]
    by_sec: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows_all:
        by_sec.setdefault(r.get("section") or "other", []).append(r)
    src_of = {p["part"]: p.get("fdpSource") for p in parts}
    for s in CMP_SECTION_ORDER + tuple(k for k in by_sec if k not in CMP_SECTION_ORDER):
        rs = by_sec.get(s)
        if not rs:
            continue
        srcs = sorted({src_of.get(r["part"]) or "no answer" for r in rs})
        label = srcs[0] if len(srcs) == 1 else "mixed"
        col = SRC_COLOR.get(label, MUTED).hexval()[2:]
        story.append(CondPageBreak(30 * mm))
        story.append(_pm(f"{escape(cc.SECTION_LABEL.get(s, s))}  <font size=\"7.5\" color=\"#{col}\">[X-FDP-Source: {escape(label)}]</font>", st["h2"]))
        v = secs.get(s) or {}
        story.append(_p(f"{nf(len(rs), 0)} figures: {nf(v.get('same', 0), 0)} same, {nf(v.get('differs', 0), 0)} differ, {nf(v.get('missing_ours', 0), 0)} missing on our side, "
                        f"{nf(v.get('only_ours', 0), 0)} only on our side, {nf(v.get('lagging', 0), 0)} lagging.", st["small"]))
        rows, tones = [["Part", "Field", "Period", "FinEdge", "Platform", "%", "Category", "Reason"]], {}
        for r in rs:
            reason = r.get("reason") or ""
            rows.append([r.get("part"), _short_field(r.get("field") or ""), r.get("period") or BLANK, _val(r.get("finedge")), _val(r.get("platform")),
                         BLANK if r.get("diffPct") is None else nf(r["diffPct"], 2), cc.CATEGORY_LABEL.get(r.get("category"), r.get("category") or ""),
                         reason if len(reason) <= 64 else reason[:63] + "…"])
            tones[(6, len(rows) - 1)] = CAT_COLOR.get(r.get("category"), INK)
        story.append(_table(rows, [22 * mm, 74 * mm, 18 * mm, 26 * mm, 26 * mm, 13 * mm, 26 * mm, 68 * mm], st, tones=tones, size=6.4, align_right_from=3, zebra=True))
    story.append(_p("Requests", st["h2"]))
    rows = [["Part", "Dataset", "FinEdge", "Platform", "X-FDP-Source", "Figures", "Over 0.5%"]]
    for p in parts:
        rows.append([p.get("part"), p.get("dataset"), p.get("finedgeSource"), _p(p.get("platformSource"), st["cell"]), p.get("fdpSource") or BLANK,
                     nf(p.get("fields") or 0, 0), nf(p.get("off") or 0, 0)])
    story.append(_table(rows, [28 * mm, 30 * mm, 40 * mm, 80 * mm, 28 * mm, 20 * mm, 20 * mm], st, align_right_from=5))
    return _render(story, footer_text("FinEdge vs FinLit Data Platform", (fe or {}).get("dates") or {}, generated_at, (pf or {}).get("dates") or {}),
                   f"{name}: FinEdge vs FinLit Data Platform")
