"""Hindi from the same facts, by code (FinLit AI plan D8 part 2; task #819 follow-up).

No translation model and no outside service: a Hindi text here is written by code from the same facts its English text is written from, with
the same figures. What it holds:

- GLOSSARY: the financial terms FinLit's code-built texts use, in plain Hindi (Devanagari), with the English term kept in brackets where a reader
  meets it on statements and in filings ("शुद्ध लाभ (net profit)"). Nothing outside the glossary is translated.
- Figures exactly as the English writes them: the same digits and separators (Indian grouping, "1,23,456" stays "1,23,456"), "₹", "%", "Cr"
  written "करोड़", "lakh" "लाख"; dates "18 Dec" -> "18 दिसंबर"; quarter labels ("Q2 FY27") kept as they are.
- figures_match(en, hi): every figure of the English text is in the Hindi text and no other (as a multiset); checked by code before a Hindi
  text is kept. A text that fails is not kept: the English is shown.
- advice_hi(text): the Hindi call words (खरीदें, बेचें, होल्ड करें, लक्ष्य मूल्य ...). Describe only, never advise, in Hindi too.
- filing_line_hi(...): the Hindi of filingday.line_html, from the same inputs.

Free text written by a model (FinLit AI's answers) is not translated here: that waits for FinLit's own writer (plan F6), never an outside API."""
from __future__ import annotations

import re
from collections import Counter
from html import escape
from typing import Any, Dict, List, Optional, Sequence

GLOSSARY: Dict[str, str] = {
    "revenue": "राजस्व (revenue)", "sales": "बिक्री (sales)", "net profit": "शुद्ध लाभ (net profit)", "net loss": "शुद्ध घाटा (net loss)",
    "operating profit": "परिचालन लाभ (operating profit)", "operating margin": "परिचालन मार्जिन (operating margin)", "EBITDA": "EBITDA (ब्याज, कर और मूल्यह्रास से पहले का लाभ)",
    "profit before tax": "कर से पहले लाभ (profit before tax)", "earnings per share": "प्रति शेयर आय (EPS)", "dividend": "लाभांश (dividend)",
    "market capitalisation": "बाज़ार पूंजीकरण (market cap)", "price to earnings": "मूल्य-आय अनुपात (P/E)", "return on equity": "इक्विटी पर रिटर्न (ROE)",
    "return on capital employed": "लगाई गई पूंजी पर रिटर्न (ROCE)", "debt to equity": "कर्ज़-इक्विटी अनुपात (debt to equity)", "borrowings": "उधारी (borrowings)",
    "interest coverage": "ब्याज कवरेज (interest coverage)", "cash flow": "नकदी प्रवाह (cash flow)", "free cash flow": "मुक्त नकदी प्रवाह (free cash flow)",
    "working capital": "कार्यशील पूंजी (working capital)", "capital expenditure": "पूंजीगत व्यय (capex)", "order book": "ऑर्डर बुक (order book)",
    "net interest margin": "शुद्ध ब्याज मार्जिन (NIM)", "gross NPA": "सकल NPA (गैर-निष्पादित परिसंपत्तियाँ)", "net NPA": "शुद्ध NPA",
    "CASA ratio": "CASA अनुपात (चालू और बचत खाते की जमा का हिस्सा)", "deposits": "जमा (deposits)", "advances": "दिए गए ऋण (advances)",
    "promoter holding": "प्रमोटर हिस्सेदारी (promoter holding)", "pledged shares": "गिरवी रखे शेयर (pledged shares)", "results": "तिमाही नतीजे (results)",
    "investor presentation": "निवेशक प्रस्तुति (investor presentation)", "call transcript": "कॉल ट्रांसक्रिप्ट (call transcript)", "annual report": "वार्षिक रिपोर्ट (annual report)",
    "quarter": "तिमाही", "year": "वर्ष", "on the year": "पिछले वर्ष की तुलना में", "up": "बढ़कर", "down": "घटकर", "unchanged": "बिना बदलाव",
}
MONTHS_HI = {"Jan": "जनवरी", "Feb": "फ़रवरी", "Mar": "मार्च", "Apr": "अप्रैल", "May": "मई", "Jun": "जून", "Jul": "जुलाई", "Aug": "अगस्त",
             "Sep": "सितंबर", "Oct": "अक्टूबर", "Nov": "नवंबर", "Dec": "दिसंबर"}
UNITS_HI = {"Cr": "करोड़", "crore": "करोड़", "lakh": "लाख"}
WORD_HI = {"Results filing": "नतीजे (results)", "Investor presentation": "निवेशक प्रस्तुति (investor presentation)", "Call transcript": "कॉल ट्रांसक्रिप्ट (call transcript)"}
SOURCE_HI = {"NSE": "NSE", "BSE": "BSE", "exchange": "एक्सचेंज"}
ADVICE_HI = re.compile(r"खरीद(?:ें|ना चाहिए|िए|ो)|बेच(?:ें|ना चाहिए|िए|ो)|होल्ड करें|बनाए रखें|लक्ष्य मूल्य|टारगेट|मल्टीबैगर|सबसे अच्छा शेयर|निवेश करें|"
                       r"\b(?:buy|sell|hold|target price|multibagger|accumulate)\b", re.I)

_FIG = re.compile(r"(?<![\w.])[-+−]?\d[\d,]*(?:\.\d+)?(?![\w])")


def figures(text: str) -> Counter:
    """The figures of a text as written (separators kept), tags removed: the multiset the check compares. Pure: tested."""
    plain = re.sub(r"<[^>]+>", " ", text or "")
    return Counter(f.replace("−", "-").lstrip("+") for f in _FIG.findall(plain))


def figures_match(en: str, hi: str) -> bool:
    """Every figure of the English in the Hindi and no other, as written. Pure: tested."""
    return figures(en) == figures(hi)


def advice_hi(text: str) -> bool:
    return bool(ADVICE_HI.search(re.sub(r"<[^>]+>", " ", text or "")))


def term(en: str) -> str:
    """The glossary's Hindi for a term, or the English as it is (nothing outside the glossary is translated). Pure: tested."""
    return GLOSSARY.get(en, en)


def money_hi(en_money: str) -> str:
    """"₹4,820 Cr" -> "₹4,820 करोड़": the figure exactly as the English writes it. Pure: tested."""
    out = en_money
    for k, v in UNITS_HI.items():
        out = re.sub(rf"(?<=\d) {re.escape(k)}\b", f" {v}", out)
    return out


def day_hi(en_day: str) -> str:
    """"18 Dec" -> "18 दिसंबर". Pure: tested."""
    return re.sub(r"\b(" + "|".join(MONTHS_HI) + r")\b", lambda m: MONTHS_HI[m.group(1)], en_day)


def change_hi(p: Optional[float]) -> str:
    """The Hindi of filingday.change, with the same figure. Pure: tested."""
    if p is None:
        return ""
    if round(p, 1) == 0:
        return "पिछले वर्ष के बराबर"
    return f"पिछले वर्ष से {abs(p):.1f}% {'अधिक' if p > 0 else 'कम'}"


def filing_line_hi(symbol: str, name: str, period: str, filings: Sequence[Dict[str, Any]], figs: Optional[Dict[str, Optional[float]]]) -> str:
    """The Hindi of filingday.line_html from the same inputs: the same company link, quarter, figures and filing links. Pure: tested."""
    from .filingday import KINDS, _day, money, source_name
    parts: List[str] = []
    if figs:
        if figs.get("revenue") is not None:
            r = f"{term('revenue')} {money_hi(money(figs['revenue']))}"
            c = change_hi(figs.get("revenue_yoy"))
            parts.append(f"{r} ({c})" if c else r)
        p = figs.get("profit")
        if p is not None:
            label = term("net loss") if p < 0 else term("net profit")
            c = change_hi(figs.get("profit_yoy")) if p >= 0 else ""
            parts.append(f"{label} {money_hi(money(p))}" + (f" ({c})" if c else ""))
    elif any(f["kind"] == "Results filing" for f in filings):
        parts.append("इस तिमाही के FinLit के आंकड़े अभी उसके नतीजों के डेटा में नहीं हैं")
    docs = []
    for f in sorted(filings, key=lambda x: (KINDS.index(x["kind"]), str(x["filed"] or ""))):
        when = f" ({day_hi(_day(f['filed']))})" if f.get("filed") else ""
        docs.append(f'<a class="kd-lk2" href="{escape(f["link"], quote=True)}" target="_blank" rel="noopener noreferrer">{WORD_HI[f["kind"]]}</a>{when}')
    head = f'<a class="kd-lk2" href="/stocks/{escape(symbol, quote=True)}">{escape(name)}</a> {escape(period)}: '
    body = "; ".join(parts)
    filed = f"{SOURCE_HI[source_name(filings[0]['link'])]} में दाखिल: " + ", ".join(docs) if docs else ""
    return head + (f"{body}; {filed}।" if body and filed else f"{body or filed}।")


def checked(en: str, hi: str) -> Optional[str]:
    """The Hindi when it passes the code checks (the same figures as the English, no call word), else None: the English is shown. Pure: tested."""
    if not hi or not figures_match(en, hi) or advice_hi(hi):
        return None
    return hi
