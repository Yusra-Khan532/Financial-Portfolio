"""Task #665 (search stage S5, part 8): an IPO page's crawler text says what the IPO record holds about the issue, not a few lines and the shared links.

The 13 Dec 2026 audit found IPO pages at 0 to 79 words of their own (the 0s were the app shell, task #708). The page said the board, sector, dates,
price band, size, overall subscription and listing price. Now it also says where the issue stands, its kind and exchanges, the fresh issue and the
offer for sale, the lot and the smallest application, subscription by investor category, the listing day's open, range and close against the issue
price, the last close since, the symbols, the offer document's timetable, face value, share count, promoter holding before and after, the value and
price to earnings at the issue price, what the money is for, the lead managers and registrar, links to the offer documents and the company report,
and the glossary entries of the words used. Never the grey market premium or a verdict (the record carries both for other screens). Made-up data."""
import html
import json
import re
from collections import Counter

from finlit import seo
from test_seo import BASE
from test_seo_values_662 import site  # noqa: F401  (the made-up site: the IPO record of 1913)

ADVICE = re.compile(r"\b(buy|sell|hold|accumulate|avoid|target|best|top pick|undervalued|overvalued|multibagger|cheap|expensive|should|recommend\w*|"
                    r"subscribe to|apply for|worth applying|GMP|grey market)\b", re.I)
OK = re.compile(r"not a recommendation[^.]*\.|not investment advice|sold by existing shareholders", re.I)
MORE = {"issue": {"pe": 71.47, "eps": 11.46, "postPe": 92.02, "epsPost": 8.9, "faceValue": 10.0, "totalShares": 3745000.0, "freshShares": 1230000.0,
                  "ofsShares": 2515000.0, "marketCapCr": 1225.11, "promoterPre": 96.12, "promoterPost": 71.4},
        "timetable": {"open": "2026-12-17", "close": "2026-12-21", "credit": "2026-12-23", "listing": "2026-12-24", "refunds": "2026-12-23", "allotment": "2026-12-22",
                      "anchorBid": "2026-12-16"},
        "people": {"registrar": "Example Registrar Pvt Ltd", "leadManagers": ["Example Capital Pvt Ltd", "Example Advisors Pvt Ltd"]},
        "objects": [{"label": "Funding of incremental working capital requirements", "amountCr": 55.0}, {"label": "Repayment of certain borrowings", "amountCr": 16.0},
                    {"label": "General corporate purposes", "amountCr": None}],
        "company": {"fullName": "Example Containers Ltd.", "city": "Example City"},
        "documents": {"rhp": "https://www.sebi.gov.in/filings/public-issues/example-rhp.html", "drhp": "https://nsearchives.nseindia.com/example-drhp.pdf", "prospectus": "javascript:x"}}
UPCOMING = {"id": 1913, "name": "Example Containers", "symbol": None, "nse": None, "bse": None, "board": "mainboard", "sector": "Industrial Products",
            "exchanges": ["BSE", "NSE"], "kind": "Book built", "status": "upcoming", "openDate": "2026-12-17", "closeDate": "2026-12-21", "listingDate": "2026-12-24",
            "priceLow": 774.0, "priceHigh": 819.0, "issuePrice": 819.0, "lotSize": 18.0, "minAmount": 14742.0, "issueSizeCr": 306.72, "freshCr": 100.74,
            "ofsCr": 205.98, "subscription": None, "gmp": 40.0, "gmpPct": 4.88, "verdict": "Listed above GMP", "more": MORE}
LISTED = {"id": 2386, "name": "Example Tapes", "symbol": "EXTAPES", "nse": "EXTAPES", "bse": "999001", "board": "sme", "sector": "Other Industrial Products",
          "exchanges": ["NSE SME"], "kind": "Fixed price", "status": "listed", "openDate": "2026-12-04", "closeDate": "2026-12-08", "listingDate": "2026-12-11",
          "priceLow": None, "priceHigh": None, "issuePrice": 114.0, "lotSize": 1200.0, "minAmount": 273600.0, "issueSizeCr": 16.54, "freshCr": 16.54, "ofsCr": None,
          "subscription": 2.61, "subQib": 1.2, "subNii": 3.4, "subRetail": 2.9, "listingPrice": 114.0, "listingPct": 0.0, "listingClose": 119.7, "listingClosePct": 5.0,
          "day1": {"open": 114.0, "high": 119.7, "low": 114.0, "close": 119.7, "source": "NSE"}, "lastClose": 108.2, "lastDay": "2026-12-12", "companyPage": True,
          "sinceIpoPct": -5.09, "adjustedBy": None, "gmp": 12.0, "gmpPct": 10.5, "verdict": "Listed below GMP",
          "more": {"issue": {"faceValue": 10.0, "totalShares": 1450800.0}, "timetable": {"allotment": "2026-12-09", "listing": "2026-12-11"},
                   "people": {"registrar": "Example Registrar Two Ltd", "leadManagers": ["Example Merchant Bankers Ltd"]}, "company": {"fullName": "Example Tapes Ltd."}}}


def _own(r: dict) -> str:
    body = seo.render_ipo(BASE, r["id"], r).body
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body.split('<nav aria-label="Main pages">')[0]))).strip()


def test_an_upcoming_issue_says_its_offer_document_details():
    t = _own(UPCOMING)
    for want in ("The issue has not opened for bids yet.", "A book built issue, to list on BSE and NSE.",
                 "Of the ₹307 crore, ₹101 crore is a fresh issue of shares and ₹206 crore an offer for sale by existing shareholders.",
                 "Shares are bid for in lots of 18; the smallest application comes to ₹14,742.", "Example Containers Ltd. is based in Example City.",
                 "Timetable from the offer document: anchor bids on 16 Dec 2026; allotment on 22 Dec 2026; refunds on 23 Dec 2026; shares credited on 23 Dec 2026; listing on 24 Dec 2026.",
                 "Face value ₹10 a share.", "The issue offers 37,45,000 shares: 12,30,000 new and 25,15,000 sold by existing shareholders.",
                 "The offer document puts the promoters' holding at 96.12% of the company before the issue and 71.40% after it.",
                 "At ₹819 a share the company is valued at ₹1,225 crore.",
                 "At ₹819 a share, the price to earnings ratio is 71.47 on earnings per share of ₹11.46 before the issue, and 92.02 on ₹8.90 after it.",
                 "What the company says the money is for: Funding of incremental working capital requirements (₹55.00 crore); Repayment of certain borrowings (₹16.00 crore); General corporate purposes.",
                 "Book running lead managers: Example Capital Pvt Ltd, Example Advisors Pvt Ltd.", "Registrar: Example Registrar Pvt Ltd.", seo.IPO_NOTE):
        assert want in t, want
    assert not ADVICE.search(OK.sub(" ", t)), ADVICE.search(OK.sub(" ", t))
    body = seo.render_ipo(BASE, 1913, UPCOMING).body
    assert '<a href="https://www.sebi.gov.in/filings/public-issues/example-rhp.html" rel="nofollow noopener">red herring prospectus (RHP)</a>' in body
    assert "javascript:" not in body and "₹40" not in body and "4.88" not in body and "verdict" not in body.lower()


def test_a_listed_sme_issue_says_its_listing_day_and_since():
    t = _own(LISTED)
    for want in ("Example Tapes IPO is an SME share issue in Other Industrial Products, with bidding from 4 Dec 2026 to 8 Dec 2026, at an issue price of ₹114 a share.", "A fixed price issue, listed on NSE SME.",
                 "All of it is a fresh issue of shares; no existing shareholder sells in the offer.",
                 "Subscription by investor category: qualified institutional buyers 1.20 times; non-institutional investors 3.40 times; retail individual investors 2.90 times.",
                 "On its listing day, 11 Dec 2026, the share opened at ₹114, at the issue price, traded between ₹114 and ₹119.70 and closed at ₹119.70, 5.00% above the issue price (NSE's file for the day).",
                 "Its last close in FinLit's data, ₹108.20 on 12 Dec 2026, is 5.09% below the issue price.", "It trades on the NSE as EXTAPES and on the BSE as 999001."):
        assert want in t, want
    body = seo.render_ipo(BASE, 2386, LISTED).body
    assert '<a href="/stocks/EXTAPES">Example Tapes</a>' in body and 'href="/glossary/qib-qualified-institutional-buyer"' in body
    assert "10.5" not in body and "GMP" not in body
    assert "Timetable from the offer document: allotment on 9 Dec 2026; listing on 11 Dec 2026." in t
    one = _own({**LISTED, "more": {**LISTED["more"], "timetable": {"listing": "2026-12-11"}}})
    assert "Timetable from the offer document" not in one          # one date alone is not a timetable


def test_where_the_issue_stands():
    base = {k: v for k, v in UPCOMING.items() if k != "more"}
    assert "The issue is open for bids until 21 Dec 2026." in _own({**base, "status": "open"})
    assert "Bidding closed on 21 Dec 2026; the timetable gives 24 Dec 2026 as the listing date." in _own({**base, "status": "closed"})
    assert "Bidding closed on 21 Dec 2026, and no listing has been recorded since." in _own({**base, "status": "not_listed", "listingDate": None})
    assert "The issue was withdrawn." in _own({**base, "status": "withdrawn"})


def test_each_kind_of_ipo_page_has_at_least_120_words_of_its_own():
    def other(more: dict, n: int) -> dict:            # another issue's offer document: its own figures, dates and people
        iss = {k: v * (1 + n / 7) for k, v in more["issue"].items()}
        tt = {k: v.replace("-12-", f"-{11 - n:02d}-") for k, v in more.get("timetable", {}).items()}
        ppl = {"registrar": f"Example Registrar {n} Ltd", "leadManagers": [f"Example Capital {n} Ltd"]}
        return {**more, "issue": iss, "timetable": tt, "people": ppl, "company": {"fullName": f"Example Issuer {n} Ltd.", "city": f"Example Town {n}"},
                "objects": [{"label": f"Building plant {n}", "amountCr": 40.0 + n}]}
    rows = [UPCOMING, LISTED, {**UPCOMING, "id": 1914, "name": "Example Pumps", "issueSizeCr": 512.4, "freshCr": 512.4, "ofsCr": None, "status": "open",
                               "openDate": "2026-12-12", "closeDate": "2026-12-16", "lotSize": 31.0, "minAmount": 14973.0, "issuePrice": 483.0, "more": other(MORE, 1)},
            {**LISTED, "id": 2387, "name": "Example Foods", "issuePrice": 92.0, "lastClose": 131.5, "sinceIpoPct": 42.93, "listingDate": "2026-11-20",
             "subQib": 2.2, "subNii": 5.1, "subRetail": 4.0, "more": other(LISTED["more"], 2)},
            {**UPCOMING, "id": 1915, "name": "Example Steel", "board": "sme", "lotSize": 1600.0, "minAmount": 291200.0, "issueSizeCr": 48.2, "freshCr": 40.0, "ofsCr": 8.2,
             "openDate": "2026-12-18", "closeDate": "2026-12-22", "priceLow": 86.0, "priceHigh": 91.0, "issuePrice": 91.0, "more": other(MORE, 3)},
            {**LISTED, "id": 2388, "name": "Example Fintech", "board": "mainboard", "subQib": 120.4, "subNii": 40.2, "subRetail": 12.9, "listingPct": -3.5,
             "listingPrice": 110.01, "listingDate": "2026-10-30", "lastDay": "2026-12-11", "lastClose": 101.1, "sinceIpoPct": -11.32, "more": other(LISTED["more"], 4)}]
    sentences = {r["id"]: set(x for x in re.split(r"(?<=[.!?:])\s+", _own(r)) if x) for r in rows}
    common = Counter(x for s in sentences.values() for x in s)
    for i, s in sentences.items():
        own = sum(len(x.split()) for x in s if common[x] <= max(2, len(rows) // 3))
        assert own >= 120, (i, own)


async def test_the_ipo_route_still_answers_when_the_record_has_no_details(site):
    r = await site.get("/ipo/1913")
    assert r.status_code == 200 and "<h1>Example Containers IPO</h1>" in r.text and "GMP" not in r.text
    assert "Shares are bid for in lots" not in r.text or "lots of" in r.text


def test_no_grey_market_figure_anywhere_in_the_page_sent_to_crawlers():
    """Task #931: new issues keep their GMP in the record for the app; the server's text, its title, description and structured data never carry it."""
    for r in (UPCOMING, LISTED, {**UPCOMING, "gmp": 987.65, "gmpPct": 43.21, "status": "open"}):
        p = seo.render_ipo(BASE, r["id"], r)
        sent = json.dumps({k: str(v) for k, v in vars(p).items()}) if hasattr(p, "__dict__") else str(p)
        assert not re.search(r"grey market|\bGMP\b|987\.65|43\.21", sent, re.I)
