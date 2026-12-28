"""The coordinator's page texts of 27 Dec 2026, from what each page already holds: BNK-14 UPI figures in crore and lakh crore, with the RBI
named instead of an unreadable NPCI page; CMD-03 no reader excuse; CBK-03 the RBI first and no misleading "next after these"; REG-01 opens
with what changed and since when, the circular's number after; TRD-14 the iron condor's maximum loss as the wider wing less the premium,
per contract on an assumed lot; BND-10 why state loans yield more, in the first sentence; MAC-24 how much depends on Taiwan first, the
no-forecast sentence last; minus signs; the plan beside Sector Pulse. Each short answer is checked against its row."""
import html
import json
import re

from finlit.learn import pack


def _doc(doc_id):
    p = pack.concept_files().get(doc_id) or (pack.DEEP / f"{doc_id}.json")
    return json.loads(p.read_text(encoding="utf-8"))


def _t(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def _row(doc_id, q):
    d = _doc(doc_id)
    body = next(s for s in d["sections"] if s["key"] == "faq")["body_html"]
    for qq, a in re.findall(r"<summary>(.*?)</summary>(?:<div>)?(.*?)(?:</div>)?</details>", body, re.S):
        if _t(qq) == q:
            return _t(a)
    raise AssertionError((doc_id, q))


def _short(doc_id, q):
    return next(x["a"] for x in _doc(doc_id)["ai_answers"] if html.unescape(x["q"]) == q)


def test_bnk14_upi_in_crore_and_lakh_crore_from_the_rbi():
    row = _row("A-I-financial-services--financial-technology", "How many UPI transactions happened last month, and by value?")
    assert "2,547 crore UPI transactions worth ₹31.53 lakh crore" in row and "2,070 crore worth ₹27.28 lakh crore" in row
    assert "FinLit's UPI figures are the RBI's, which run to October 2026." in row
    assert "lakh UPI" not in row and " Cr" not in row and "could not be read" not in row


def test_cmd03_no_reader_excuse():
    q = "Do the IEA, OPEC and EIA expect a surplus or deficit in the oil market next year?"
    assert "FinLit doesn't quote the IEA's or OPEC's monthly reports." in _row("B80", q)
    others = next(s for s in _doc("B80")["sections"] if s["key"] == "others")
    for t in (_row("B80", q), others["lead"], _short("B80", q)):
        assert "refuse" not in t and "can read" not in t and "cannot read" not in t


def test_cbk03_rbi_first_and_no_next_after_these():
    q = "When is the next RBI MPC, FOMC and ECB meeting?"
    assert _row("B42", q).startswith("The RBI's MPC meets on 3–5 Feb 2027") and _short("B42", q).startswith("RBI MPC 3–5 Feb 2027")
    cal = next(s for s in _doc("B42")["sections"] if s["key"] == "cal")["body_html"]
    assert "next after these" not in cal


def test_reg01_opens_with_what_changed_and_since_when():
    q = "What changed in SEBI's F&O rules for individual traders, and when do they apply?"
    first = _short("B94", q)
    assert first.startswith("Since 20 Nov 2024,") and "SEBI/HO/" not in first and len(first.split()) <= 45
    assert _row("B94", q).startswith(first) and "The circular is SEBI/HO/MRD/TPD-1/P/CIR/2024/132." in _row("B94", q)


def test_trd14_maximum_loss_formula_and_per_contract():
    q = "How does an iron condor work, and what is its maximum loss?"
    row = _row("B94", q)
    assert "the width of the wider wing, the gap between a short strike and the long option beyond it, less that premium" in row
    assert "the most it can lose ₹200 − ₹65 = ₹135" in row and "₹8,775 (135 × 65)" in row and 135 * 65 == 8775
    assert _short("B94", q).endswith("or ₹8,775 for an assumed lot of 65.") and not _short("B94", q).endswith("premi")


def test_bnd10_says_why_in_the_first_sentence():
    q = "What are state development loans, and why do they yield more than G-secs?"
    row = _row("B43", q)
    assert row.startswith("State development loans (SDLs) are bonds issued by India's state governments and auctioned by the RBI, and RBI "
                          "studies find they yield more")
    assert "51 basis points" in row and "mainly because they trade less and states borrow so much" in _short("B43", q)


def test_mac24_dependence_first_no_forecast_last():
    q = "How would a conflict over Taiwan affect chip supply and markets?"
    row = _row("B57", q)
    assert row.startswith("A great deal depends on Taiwan:") and row.endswith("FinLit does not forecast a conflict or its effects.")
    for f in ["36.1%", "US$33.49 billion", "45.1%", "35.6%", "21.5%", "42.6%"]:
        assert f in row, f


def test_minus_signs_and_the_plan_beside_sector_pulse():
    assert "−2.54 percentage points" in _row("B68", "What is the equity risk premium, and what does it say about valuations now?")
    r = _row("B67", "How often does the market fall 10% or more in a year?")
    assert "(−16.5%)" in r and "(−10.9%)" in r and "(−15.6%," in r and "(-" not in r
    assert "Sector Pulse page, on the Gold and Platinum plans," in _row("B74", "Is the rally broad, or driven by a few heavyweight stocks?")
