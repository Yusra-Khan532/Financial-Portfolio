"""B93 (shareholder events): every worked figure a member reads is recomputed here, so no hand arithmetic reaches a member (the coordinator's
bar, 24 Dec 2026); each rule's threshold is checked as SEBI's texts state it (read on sebi.gov.in, 24 Dec 2026)."""
import re

from finlit.learn import pack


def _faq(question: str) -> str:
    body = next(s for s in pack.doc("B93")["sections"] if s["key"] == "faq")["body_html"]
    i = body.index(question)
    return re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)])


def _ind(n: int) -> str:
    t = str(n)
    out, t = t[-3:], t[:-3]
    while t:
        out, t = t[-2:] + "," + out, t[:-2]
    return out


def test_ipo_lottery_from_sebis_example_b():
    # ICDR Schedule XIV Part A, Example B: 35 lakh retail shares, a minimum bid lot of 20, two lakh retail applicants
    retail, lot, applicants = 35_00_000, 20, 2_00_000
    lots = retail // lot
    assert lots == 1_75_000                  # SEBI's own figure: "1,75,000 retail applicants shall get the minimum bid lot"
    a = _faq("How do I apply for an IPO through UPI, and how is allotment decided?")
    assert f"{_ind(retail)} retail shares in lots of {lot} make {_ind(lots)} lots for {_ind(applicants)} applicants" in a
    assert f"{lots / applicants:.1%} of applicants get one lot" in a
    assert all(x in a for x in ("by 5 pm on the day the issue closes (T)", "by T+1", "by T+2", "on T+3", "up to ₹2 lakh"))


def test_open_offer_thresholds_and_illustration():
    a = _faq("What is an open offer, and when must an acquirer make one in India?")
    assert all(x in a for x in ("reaches 25% of the voting rights (regulation 3(1))", "more than 5% in a financial year (3(2))",
                                "takes control, whatever its holding (regulation 4)", "at least 26% of the company's total shares (regulation 7(1))"))
    shares = 10 * 10 ** 7
    assert f"{shares // 10 ** 7} crore shares" in a and f"{shares * 25 // 100 / 10 ** 7:.1f} crore shares reaches 25%" in a
    assert f"at least {shares * 26 // 100 / 10 ** 7:.1f} crore more" in a


def test_delisting_fixed_price_and_thresholds():
    a = _faq("What happens to my shares if the company delists?")
    assert f"on a floor of ₹100, at least ₹{round(100 * 1.15)}" in a and "reaches 90% of the shares" in a and "within three months" in a


def test_qip_floor_price_discount_and_dilution():
    weeks = [(510, 490), (520, 500)]
    floor = sum(h + low for h, low in weeks) / 4
    a = _faq("What is a QIP, and why do companies use it instead of a rights issue?")
    assert f"the floor is ₹{floor:.2f} and the lowest price ₹{floor * 0.95:.2f}" in a
    assert f"a holder of 1% owns {1 / 110 * 100:.2f}% after it" in a


def test_bonus_and_split_keep_the_holdings_value():
    a = _faq("What does the bonus issue or stock split mean for my holding?")
    assert 200 * (1000 / 2) == 500 * (1000 / 5) == 100 * 1000
    assert "200 shares at about ₹500" in a and "500 shares at about ₹200" in a and "still ₹1,00,000" in a
