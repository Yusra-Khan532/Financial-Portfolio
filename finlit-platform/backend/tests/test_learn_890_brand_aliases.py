"""Task #890 (A14; the coordinator's go of 23 Dec 2026): a company named by its brand (IndiGo for InterGlobe Aviation) gets its filing mark
(finlit/learn/sourcemarks.py ALIASES).

1. The table: each brand is in its company's own words, a filing FinLit stores or the company's website, with the link and the date.
2. No collision: a brand is never another company's symbol or name, never an ordinary word the reports write, and one brand is one company.
3. Matching: whole words, case as written (IndiGo, never Indigo Paints or "indigo"), and a capitalised word after it that is not the company's
   own (SBI Life, L&T Finance, Sun Pharma Advanced Research) names the other company.
4. A brand wins over another company's first word or first two words (SBI is State Bank, not SBI Life; Sun Pharma is not SPARC), and a brand
   whose company is not in the report's group names no one.
"""
import glob
import html
import json
import re
from datetime import date
from pathlib import Path

from finlit.learn import pack
from finlit.learn import sourcemarks as M

LINK = "https://nsearchives.nseindia.com/corporate/X_results.pdf"


def _universe():
    """Every company of every deep report's group, and every word the reports write in lower case."""
    names, lower = {}, set()
    for f in sorted(glob.glob(str(pack.DEEP / "*.json"))):
        rep = json.loads(Path(f).read_text())
        facts = json.loads((Path(__file__).resolve().parents[2] / rep["facts"].split("finlit-platform/")[-1]).read_text())
        names.update({c["symbol"]: c["name"] for c in facts.get("companies") or [] if c.get("name")})
        allp = " ".join((s.get("lead") or "") + " " + (s.get("body_html") or "") for s in rep["sections"])
        lower |= set(re.findall(r"(?<![A-Za-z0-9&])[a-z][a-z&]*(?![A-Za-z0-9&])", html.unescape(re.sub(r"<[^>]+>", " ", allp))))
    return names, lower


def _who(sentence, names):
    secs = [{"key": "money", "lead": "", "body_html": f"<p>{sentence}</p>"}]
    return [c["symbol"] for c in M.candidates(secs, names)]


# ---------------------------------------------------------------------------------------------------- 1. the table
def test_each_brand_is_in_its_companys_own_words_with_the_source_and_its_date():
    assert len(M.ALIASES) >= 10
    for a in M.ALIASES:
        assert re.search(r"(?<![A-Za-z0-9])" + re.escape(a.brand) + r"(?![A-Za-z0-9])", a.words), a
        assert re.fullmatch(r"https://nsearchives\.nseindia\.com/corporate/\S+\.pdf|https://www\.[a-z]+\.com/?", a.where), a
        assert date(2026, 1, 1) <= date.fromisoformat(a.on) <= date(2026, 12, 23), a
        assert re.fullmatch(r"[A-Z][A-Z0-9&-]{1,19}", a.symbol), a


# ---------------------------------------------------------------------------------------------------- 2. no collision
def test_no_brand_is_another_companys_symbol_or_name_or_an_ordinary_word_and_one_brand_is_one_company():
    names, lower = _universe()
    brands = [a.brand.lower() for a in M.ALIASES]
    assert len(set(brands)) == len(brands)                                  # one brand, one company
    assert len({a.symbol for a in M.ALIASES}) == len(M.ALIASES)
    for a in M.ALIASES:
        assert a.symbol in names, a                                         # a listed company FinLit reports on
        b = a.brand.lower()
        assert b not in M.GENERIC and b not in lower, a                    # never a word the reports write in lower case
        for sym, name in names.items():
            if sym == a.symbol:
                continue
            assert b != sym.lower() and b != M.short_name(name).lower(), (a, sym, name)


# ---------------------------------------------------------------------------------------------------- 3. matching
def test_a_brand_names_its_company_as_a_whole_word_in_its_own_case():
    names = {"INDIGO": "InterGlobe Aviation Ltd", "INDIGOPNTS": "Indigo Paints Ltd", "PAYTM": "One 97 Communications Ltd"}
    assert _who("IndiGo turned ₹22,151 Cr of Jul–Sep 2026 revenue into ₹2,176 Cr of net profit.", names) == ["INDIGO"]
    assert _who("Paytm's revenue was ₹2,061 Cr in Jul–Sep 2026.", names) == ["PAYTM"]
    assert _who("Indigo Paints' revenue was ₹310 Cr in Jul–Sep 2026.", names) == ["INDIGOPNTS"]
    assert _who("The indigo dye's revenue was ₹310 Cr in Jul–Sep 2026.", names) == []
    assert _who("IndiGoAir's revenue was ₹310 Cr in Jul–Sep 2026.", names) == []


# ---------------------------------------------------------------------------------------------------- 4. a brand wins
def test_a_brand_wins_over_another_companys_first_words_and_the_others_keep_their_own_names():
    names = {"SBIN": "State Bank Of India", "SBILIFE": "SBI Life Insurance Company Ltd", "SBICARD": "SBI Cards And Payment Services Ltd",
             "SUNPHARMA": "Sun Pharmaceutical Industries Ltd", "SPARC": "Sun Pharma Advanced Research Company Ltd",
             "LT": "Larsen & Toubro Ltd", "LTF": "L&T Finance Ltd", "LTTS": "L&T Technology Services Ltd"}
    assert _who("SBI earned ₹20,160 Cr of net profit in Jul–Sep 2026.", names) == ["SBIN"]
    assert _who("SBI Life earned ₹595 Cr of net profit in Jul–Sep 2026.", names) == ["SBILIFE"]
    assert _who("SBI Cards earned ₹445 Cr of net profit in Jul–Sep 2026.", names) == ["SBICARD"]
    assert _who("Sun Pharma turned ₹16,199 Cr of Jul–Sep 2026 revenue into ₹1,989 Cr of net profit.", names) == ["SUNPHARMA"]
    assert _who("Sun Pharma Advanced Research Company lost ₹80 Cr in Jul–Sep 2026.", names) == ["SPARC"]
    assert _who("L&T earned ₹3,926 Cr of net profit in Jul–Sep 2026.", names) == ["LT"]
    assert _who("L&T Finance earned ₹735 Cr of net profit in Jul–Sep 2026.", names) == ["LTF"]
    assert _who("L&T Technology Services earned ₹320 Cr of net profit in Jul–Sep 2026.", names) == ["LTTS"]


def test_a_brand_whose_company_is_not_in_the_group_names_no_one():
    names = {"SPARC": "Sun Pharma Advanced Research Company Ltd", "SBILIFE": "SBI Life Insurance Company Ltd"}
    assert _who("Sun Pharma turned ₹16,199 Cr of Jul–Sep 2026 revenue into ₹1,989 Cr of net profit.", names) == []
    assert _who("SBI earned ₹20,160 Cr of net profit in Jul–Sep 2026.", names) == []
    assert _who("SBI Life earned ₹595 Cr of net profit in Jul–Sep 2026.", names) == ["SBILIFE"]
