"""The "Go deeper" list (the coordinator, 27 Dec 2026): the Knowledge Centre documents leave the shared ranking of learn/search.py and are listed
apart under the answer, matched only on each page's own title, search words and FAQ questions. Nothing shown is better than something loose.

The pages below are the written pages' own lines as they stood on 27 Dec 2026 (title, search words, FAQ questions; no answer text). The ten
questions are the bank questions KC-PLAN showed the coordinator; the five that must show nothing include the four the shared ranking got wrong."""
from finlit.learn import search

PAGES = [
 {
  "doc_id": "K040",
  "title": "Mutual Fund Categories in India",
  "path": "/learn/knowledge/mutual-funds/mutual-fund-categories-in-india",
  "as_of": "2026-12-22",
  "synonyms": [
   "types of mutual funds",
   "SEBI fund categories",
   "equity debt hybrid funds",
   "mutual fund ke types",
   "fund categorisation"
  ],
  "faqs": [
   "What are SEBI's fund categories: large cap, flexi cap, mid cap and so on?",
   "Why did SEBI create mutual fund categories in 2017?",
   "Can a fund house run two schemes in the same category?",
   "How does AMFI decide which companies are large, mid and small cap?",
   "What does true to label mean for a mutual fund?",
   "What is style drift, and which rules limit it?",
   "Why did so many multi cap funds become flexi cap funds?",
   "Are children's and retirement mutual funds still open?",
   "How does a life cycle fund work?",
   "How is a Specialised Investment Fund different from a mutual fund category?",
   "What is Mutual Fund Lite?",
   "Did the 2017 rules reduce the number of mutual fund schemes?"
  ]
 },
 {
  "doc_id": "K046",
  "title": "Sectoral and Thematic Funds",
  "path": "/learn/knowledge/mutual-funds/sectoral-and-thematic-funds",
  "as_of": "2026-12-26",
  "synonyms": [
   "sector fund",
   "sectoral mutual fund",
   "thematic fund",
   "thematic mutual fund",
   "theme based fund",
   "ESG mutual fund",
   "sectoral fund kya hai"
  ],
  "faqs": [
   "What are ESG mutual funds in India, and how do they pick stocks?",
   "What is the difference between a sectoral fund and a thematic fund?",
   "How have new sector and theme funds done against a Nifty 500 index fund?",
   "How long have sector funds taken to recover from a big fall?",
   "Why do two funds with the same theme own different companies?",
   "How much of a sector fund can be in one company?",
   "What does a business cycle fund invest in?",
   "How are gains on sectoral and thematic funds taxed?"
  ]
 },
 {
  "doc_id": "K064",
  "title": "Direct vs Regular Plans",
  "path": "/learn/knowledge/mutual-funds/direct-vs-regular-plans",
  "as_of": "2026-12-24",
  "synonyms": [
   "direct vs regular mutual fund",
   "commission in mutual funds",
   "direct plan kya hai",
   "direct mutual fund"
  ],
  "faqs": [
   "How do the direct and the regular plan of one mutual fund scheme differ?",
   "How are existing units switched from a regular plan to a direct plan, and is the switch taxed?",
   "How big is the yearly cost gap between the two plans, by type of scheme?",
   "How does a yearly gap of 1.20 percentage points add up over 10 and 20 years?",
   "Can one firm advise a client and also earn commission from that client's funds?",
   "Where does an investor see what the distributor was paid?",
   "Which plan is allotted if the application form does not name one?"
  ]
 },
 {
  "doc_id": "K067",
  "title": "Exit Load, Redemption and Settlement",
  "path": "/learn/knowledge/mutual-funds/exit-load-redemption-and-settlement",
  "as_of": "2026-12-24",
  "synonyms": [
   "exit load",
   "mutual fund redemption",
   "mutual fund redemption time",
   "withdraw from mutual fund",
   "exit load kya hai",
   "mutual fund se paise kaise nikale"
  ],
  "faqs": [
   "Which mutual funds charge a load on leaving, how much is it, and after how long does it stop?",
   "How is the exit load worked out on SIP units bought on different dates?",
   "Which NAV applies to a redemption request made before or after 3:00 p.m.?",
   "Within how many working days does redemption money have to be paid, and what interest is due on a delay?",
   "Who keeps the exit load, and what is the highest rate allowed?",
   "When can a fund house restrict redemptions or adjust the NAV with swing pricing?",
   "How do investors get out of closed-end funds, ETFs and segregated portfolios?"
  ]
 },
 {
  "doc_id": "K081",
  "title": "Portfolio Turnover and Concentration",
  "path": "/learn/knowledge/mutual-funds/portfolio-turnover-and-concentration",
  "as_of": "2026-12-27",
  "synonyms": [
   "portfolio turnover ratio kya hai",
   "portfolio turnover ratio meaning",
   "fund turnover ratio",
   "fund churning meaning",
   "fund kitna churn karta hai",
   "top 10 holdings percentage",
   "effective number of holdings",
   "portfolio churn"
  ],
  "faqs": [
   "What does the portfolio turnover ratio of a mutual fund tell an investor?",
   "Is a high portfolio turnover ratio bad?",
   "Can portfolio turnover be above 100%?",
   "Why does a fund print two turnover figures?",
   "Why does an index fund have any turnover at all?",
   "What is concentration risk in a mutual fund?",
   "How much of a fund is usually in its top 10 holdings?",
   "Does a fund with more stocks have less risk?",
   "What is the effective number of holdings?",
   "Is there a SEBI limit on concentration in equity funds?",
   "Do trades inside a fund create tax for the investor in India?"
  ]
 },
 {
  "doc_id": "K088",
  "title": "Book Building and Price Discovery",
  "path": "/learn/knowledge/ipo-and-capital-raising/book-building-and-price-discovery",
  "as_of": "2026-12-24",
  "synonyms": [
   "book building",
   "price discovery in IPO",
   "book built issue",
   "how IPO price is set"
  ],
  "faqs": [
   "How is the price of a book-built issue worked out from the bids?",
   "Can the issuer choose a price below the one the curve gives?",
   "Does a bidder who offered more than the final price pay more?",
   "Why can a book be covered many times and still not reveal the right price?",
   "Does SEBI approve the price at which shares are issued?",
   "Can bids be taken back once they are in the book?",
   "What does lowering the band do to the bidding period?",
   "Is the subscription figure shown during bidding final?",
   "How does an equity book differ from an auction of government bonds?",
   "Why does a share open at a different price from its issue price?"
  ]
 },
 {
  "doc_id": "K091",
  "title": "IPO Subscription: QIB, NII and Retail",
  "path": "/learn/knowledge/ipo-and-capital-raising/ipo-subscription-qib-nii-and-retail",
  "as_of": "2026-12-26",
  "synonyms": [
   "IPO subscription",
   "QIB",
   "NII",
   "retail quota",
   "subscription status",
   "oversubscribed IPO"
  ],
  "faqs": [
   "What do QIB, NII and RII mean in an IPO?",
   "How is the subscription of an IPO calculated?",
   "If retail is subscribed 9 times, does one applicant in nine get shares?",
   "Can an IPO be fully subscribed when the retail part is not?",
   "What share of an IPO is kept for retail investors?",
   "Is an application of ₹3 lakh retail or non-institutional?",
   "Are anchor investors counted in the subscription figure?",
   "What happens to shares that institutions do not take?",
   "Does heavy oversubscription mean that the price will rise on listing?",
   "Why is the NII figure often larger than the retail one?",
   "What does a subscription of 0.00 times mean?",
   "Can one person bid in two categories?"
  ]
 },
 {
  "doc_id": "K093",
  "title": "Grey Market Premium (GMP)",
  "path": "/learn/knowledge/ipo-and-capital-raising/grey-market-premium-gmp",
  "as_of": "2026-12-26",
  "synonyms": [
   "GMP",
   "grey market premium",
   "IPO GMP",
   "grey market kya hai",
   "is GMP reliable"
  ],
  "faqs": [
   "What is the grey market premium, and how reliable is it?",
   "Is the grey market for IPO shares legal in India?",
   "Who decides the GMP figure?",
   "What did SEBI ask brokers to do about GMP in December 2026?",
   "Can the grey market premium be negative?",
   "Does a high GMP mean the company is worth more?",
   "Do academic studies support using GMP?",
   "Does heavy subscription push the premium up?",
   "What protection is there if a grey market deal goes wrong?",
   "How is GMP different from the listing gain?",
   "Will India have a regulated market for shares between allotment and listing?",
   "Why does FinLit not show GMP figures?"
  ]
 },
 {
  "doc_id": "K194",
  "title": "Investor Protection and Grievance Redress: SCORES, SMART ODR, Ombudsmen and Who May Advise You",
  "path": "/learn/knowledge/market-concepts/investor-protection-and-grievance-redress",
  "as_of": "2026-12-21",
  "synonyms": [
   "SMART ODR",
   "investor complaint",
   "complaint against broker",
   "SEBI complaint",
   "shikayat kaise kare",
   "SCORES complaint"
  ],
  "faqs": [
   "How do I file a complaint against a broker or company through SCORES?",
   "What are the rules on finfluencers and unregistered investment advice?",
   "What is the difference between a SEBI-registered investment adviser and a research analyst?",
   "What is SMART ODR, and how long does a dispute take there?",
   "How can an investor check that an adviser, broker or payment account is genuinely SEBI-registered?",
   "What happens to an investor's money if a stock broker defaults?",
   "How much can a SEBI-registered investment adviser or research analyst charge?",
   "Where does a complaint about a bank, an insurer or an NPS account go?",
   "Do stock exchanges still have an investor grievance redressal panel (IGRP)?",
   "Does SEBI registration mean an adviser's advice is safe or its returns assured?"
  ]
 },
 {
  "doc_id": "K196",
  "title": "Taxing Your Investments in India: Capital Gains, Dividends, Interest, Losses and the 2025 Act",
  "path": "/learn/knowledge/market-concepts/taxing-your-investments",
  "as_of": "2026-12-24",
  "synonyms": [
   "capital gains tax",
   "tax on shares",
   "dividend tax",
   "share bechne par tax",
   "capital gains tax on shares"
  ],
  "faqs": [
   "What are the current short-term and long-term capital-gains tax rates on shares?",
   "How are dividends, interest and F&O profits taxed?",
   "Rent or buy: compare the cost of owning a home with renting over 10 years.",
   "How do I calculate tax on selling shares I bought in 2015 (grandfathering)?",
   "Can I set off capital losses against gains, and how many years can I carry them forward?",
   "What is tax-loss harvesting, and is it allowed in India?",
   "What are tax-free bonds and capital-gains bonds (Section 54EC)?",
   "How are REIT distributions taxed (interest, dividend, repayment of capital)?",
   "What changed when the Income-tax Act, 2025 replaced the 1961 Act on 1 April 2026?",
   "How are buybacks taxed from 1 April 2026?",
   "Is a Sovereign Gold Bond tax-free on redemption?"
  ]
 }
]

SHOWS = {
    # bank id: (question, the page listed first, its FAQ question that matched or None for a title or search word)
    "REG-04": ("How do I file a complaint against a broker or company through SCORES?", "K194",
               "How do I file a complaint against a broker or company through SCORES?"),
    "MFD-24": ("How do I switch from a regular plan to a direct plan, and is it taxed?", "K064",
               "How are existing units switched from a regular plan to a direct plan, and is the switch taxed?"),
    "MFD-17": ("Is there an exit load, and when does it end?", "K067", None),
    "ESG-06": ("What are ESG mutual funds in India, and how do they pick stocks?", "K046",
               "What are ESG mutual funds in India, and how do they pick stocks?"),
    "MFD-03": ("What are SEBI's fund categories: large cap, flexi cap, mid cap and so on?", "K040",
               "What are SEBI's fund categories: large cap, flexi cap, mid cap and so on?"),
    "PFT-15": ("What are the current short-term and long-term capital-gains tax rates on shares?", "K196",
               "What are the current short-term and long-term capital-gains tax rates on shares?"),
    "DEA-05": ("What is the grey market premium, and how reliable is it?", "K093", "What is the grey market premium, and how reliable is it?"),
}
NOTHING = {
    "ALT-01": "What are REITs and InvITs, and how do they pay investors?",
    "MAC-06": 'I keep hearing "soft landing". What does it mean, and are we getting one?',
    "MKT-23": "What is the put-call ratio telling us about the Nifty?",
    "EDU-21": "What is the Phillips curve, and does it still hold?",
    "none": "Which shares will double next year?",
    "none-2": "What is the repo rate today?",
    "none-3": "How did TCS do this quarter?",
    "none-4": "What is a good PE ratio for a bank?",
}


def test_the_ten_bank_questions_list_the_right_page_with_its_own_line():
    for bank, (q, doc, faq) in SHOWS.items():
        got = search.go_deeper(q, pages=PAGES)
        assert got and got[0]["doc_id"] == doc, (bank, got)
        assert got[0]["question"] == faq, (bank, got[0])
        assert got[0]["link"].endswith("#faq" if faq else "#summary") and got[0]["as_of"], (bank, got[0])


def test_nothing_loose_is_listed():
    for bank, q in NOTHING.items():
        assert search.go_deeper(q, pages=PAGES) == [], (bank, search.go_deeper(q, pages=PAGES))


def test_a_line_holds_no_answer_text_and_never_repeats_a_doc_shown_above():
    q = SHOWS["REG-04"][0]
    got = search.go_deeper(q, pages=PAGES)
    assert set(got[0]) == {"doc_id", "title", "question", "as_of", "link"}
    assert search.go_deeper(q, shown={"K194"}, pages=PAGES) == [x for x in got if x["doc_id"] != "K194"]
    assert len(search.go_deeper("mutual fund", pages=PAGES)) <= search.GO_DEEPER_MAX


def test_a_half_term_never_matches():
    # "ratio" alone, or "curve" alone, is not the question's subject
    assert search.deeper_match("What is the put-call ratio?", "Portfolio Turnover and Concentration", ["turnover ratio"], []) is None
    assert search.deeper_match("What is the Phillips curve?", "Yield curve", [], ["What does the yield curve show?"]) is None
    assert search.subject_words("What does soft landing mean?") == {"soft", "landing"}


def test_the_shared_ranking_leaves_the_knowledge_centre_out_unless_its_docs_are_given():
    assert "p.doc_id !~ '^K[0-9]{3}$'" in search.NO_K and "$2::text[] IS NOT NULL" in search.NO_K


# K044, K047, K057 (KC-1) and K007 (KC-2) as they stood on 27 Dec 2026, for the tie-break and the hyphen
EXTRA = [
 {
  "doc_id": "K044",
  "title": "Flexi-Cap and Multi-Cap Funds",
  "path": "/learn/knowledge/mutual-funds/flexi-cap-and-multi-cap-funds",
  "as_of": "2026-12-26",
  "synonyms": [
   "flexi cap fund",
   "multi cap fund",
   "flexicap fund",
   "multicap fund",
   "flexicap vs multicap",
   "flexi cap kya hai"
  ],
  "faqs": [
   "Can a flexi cap fund hold no small caps at all?",
   "Has a multi cap fund broken the rule if one size reads 24%?",
   "Why did so many multi cap funds become flexi cap funds in 2021?",
   "Which index is a flexi cap fund compared with?",
   "Why does a fund look better against one index than another?",
   "Do multi cap funds fall more than flexi cap funds?",
   "How much can AMFI's list change a multi cap portfolio overnight?",
   "Does the 25% floor make a multi cap fund dearer to run?",
   "Can turnover ratios from two fund houses be compared directly?",
   "Does a multi cap fund have to match the 50:25:25 index?",
   "Are stress test results published for these funds?"
  ]
 },
 {
  "doc_id": "K047",
  "title": "Value, Contra and Focused Funds",
  "path": "/learn/knowledge/mutual-funds/value-contra-and-focused-funds",
  "as_of": "2026-12-26",
  "synonyms": [
   "value fund",
   "contra fund",
   "focused fund",
   "value mutual fund",
   "contra mutual fund kya hai",
   "focused fund kya hota hai",
   "concentrated mutual fund",
   "value investing fund"
  ],
  "faqs": [
   "What is the difference between a value fund and a contra fund?",
   "Can one fund house run both a value fund and a contra fund?",
   "What does a focused fund focus on?",
   "Are focused funds riskier than flexi cap funds?",
   "Do value funds really own cheap shares?",
   "How long have value funds lagged the Nifty 50 in India?",
   "What happens to a focused fund if its largest holding falls by half?",
   "Is a value index fund the same as a value fund?",
   "How are gains on value, contra and focused funds taxed?"
  ]
 },
 {
  "doc_id": "K057",
  "title": "Index Funds",
  "path": "/learn/knowledge/mutual-funds/index-funds",
  "as_of": "2026-12-27",
  "synonyms": [
   "index fund kya hai",
   "index mutual fund",
   "passive fund kya hota hai",
   "index fund vs active fund",
   "nifty 50 index fund"
  ],
  "faqs": [
   "What is an index fund?",
   "Did an index fund return more than active large cap funds over 10 years?",
   "Can an index fund lose money?",
   "Why does an index fund return less than its index?",
   "Is a demat account needed for an index fund?",
   "Can a monthly SIP be run in an index fund?",
   "Do two Nifty 50 index funds hold different shares?",
   "What happens when a company leaves the index?",
   "How are index funds taxed in India?",
   "Does an index fund always hold every share of the index?"
  ]
 },
 {
  "doc_id": "K007",
  "title": "Government Debt and Debt-to-GDP",
  "path": "/learn/knowledge/macroeconomics/government-debt-and-debt-to-gdp",
  "as_of": "2026-12-27",
  "synonyms": [
   "sarkari karz kitna hai",
   "Bharat par kitna karz hai",
   "desh ka karz",
   "national debt meaning",
   "public debt India",
   "US debt ceiling kya hai",
   "US debt limit",
   "India debt to GDP"
  ],
  "faqs": [
   "What is debt-to-GDP, in simple words?",
   "Is government debt the same as the fiscal deficit?",
   "Why do papers give different figures for India's debt?",
   "Did India's debt ratio rise in 2026 because of the new GDP series?",
   "How much of the centre's income goes to interest?",
   "Who lends to the Government of India?",
   "Did India meet the 40% debt mark in the FRBM Act?",
   "Is there a debt level at which a country gets into trouble?",
   "What is the US debt ceiling, and what follows when it is not raised?",
   "Does a very high debt ratio always lead to default?",
   "Can a state government borrow as much as it wants?",
   "Does more government borrowing push up bond yields?"
  ]
 }
]


def test_equal_matches_put_the_page_whose_own_line_is_the_question_first():
    """Pages that match equally are ordered by how close their own nearest line is to the question, before the document number (KC-1)."""
    got = [x["doc_id"] for x in search.go_deeper("What is an index fund?", pages=PAGES + EXTRA)]
    assert got and got[0] == "K057", got


def test_a_hyphenated_word_meets_its_parts():
    """"debt-to-GDP" in a question meets K007's own "Debt-to-GDP" and its "debt to GDP" alike (KC-2)."""
    for q in ("What is India's debt-to-GDP ratio?", "India debt to GDP"):
        got = [x["doc_id"] for x in search.go_deeper(q, pages=PAGES + EXTRA)]
        assert got and got[0] == "K007", (q, got)
    assert search.subject_words("short-term debt-to-GDP") == {"short", "term", "debt", "gdp"}


def test_not_before_and_after_are_subject_words():
    """They change what is asked (the coordinator, 27 Dec 2026): they are never dropped as question words."""
    assert {"not", "before", "after"} <= search.subject_words("Can I not redeem before or after the lock-in?")


def test_the_list_rides_in_the_answers_done_event_and_never_touches_the_answer():
    """/api/ask carries the list in its own "done" event (ask/deeper_stream.py): only for a typed question, never under a refusal, a guard or a
    clarifying reply, never a page the answer already links, and any fault leaves the event exactly as it was (the coordinator, 27 Dec 2026)."""
    import asyncio
    import json
    from fastapi.responses import StreamingResponse
    from finlit.ask import deeper_stream
    from finlit.ask.api import sse

    def finder(q):
        return search.go_deeper(q, pages=PAGES + EXTRA)

    q = "What is an index fund?"
    done = sse("done", {"disclaimer": "d", "sources": [], "pages": []})
    out = json.loads(deeper_stream.add_to_done(done, q, finder).split(b"\ndata: ", 1)[1])
    assert [x["doc_id"] for x in out["go_deeper"]][:1] == ["K057"] and out["disclaimer"] == "d"
    linked = sse("done", {"pages": [{"to": out["go_deeper"][0]["link"].split("#")[0], "label": "x"}]})
    again = json.loads(deeper_stream.add_to_done(linked, q, finder).split(b"\ndata: ", 1)[1])
    assert "K057" not in [x["doc_id"] for x in again.get("go_deeper") or []]
    for data in ({"refusal": True, "pages": []}, {"engine": "guard"}, {"engine": "clarify"}, {"engine": "refusal"}):
        ev = sse("done", data)
        assert deeper_stream.add_to_done(ev, q, finder) == ev
    text = sse("text", {"text": "What is an index fund?"})
    assert deeper_stream.add_to_done(text, q, finder) == text

    def broken(q):
        raise RuntimeError("no pages")
    assert deeper_stream.add_to_done(done, q, broken) == done

    async def gen():
        yield sse("meta", {})
        yield sse("text", {"text": "An answer."})
        yield done

    async def body(resp):
        return [c async for c in resp.body_iterator]

    plain = asyncio.run(body(deeper_stream.wrap(StreamingResponse(gen(), media_type="text/event-stream"), q, "summary")))
    assert plain[-1] == done
    asked = asyncio.run(body(deeper_stream.wrap(StreamingResponse(gen(), media_type="text/event-stream"), q, "question")))
    assert asked[:2] == plain[:2]
