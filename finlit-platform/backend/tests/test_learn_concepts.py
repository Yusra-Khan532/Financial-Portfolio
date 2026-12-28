"""Concept docs (AI-CONTENT, 22 Dec 2026): what FinLit AI is asked and no Learn pack doc held, written in the pack's own shape (data/concepts,
data/concept_docs.csv). Measured on the 130-prompt head-to-head set asked on FinLit's own path: the meeting dates of the RBI, the Fed and the ECB
(CBK-03), the neutral rate (CBK-10), state development loans (BND-10) and RBI Retail Direct (BND-17) were held nowhere in Learn.

Each concept doc: passes the publish checks (no call words, official links only, a one-line answer per section), carries the member's question
word for word in "Questions people ask" (question-to-question matching finds it), dates every source, names no model or provider, and is listed
once in the economy directory. The search test proves the question finds its own answer among the first three pieces."""
from __future__ import annotations

import csv
import html
import json
import re
from datetime import date, timedelta
from urllib.parse import urlparse

import pytest

from finlit.learn import checks, content, pack, search, tree
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration

# the head-to-head prompt each concept doc answers (ask/irischeck.rows: the bank questions of iris_h2h.json)
ASKED = {
    # questions with nothing held, page 1 (OWN-AI's list and KC-PLAN's check, 27 Dec 2026); ESG-04 is reworded on the page (REWORDED below)
    "B103": {"ESG-02": "What does the company's BRSR report disclose on water, waste and employees?", "ESG-13": "What are the ISSB climate disclosure standards, and who must follow them?", "ESG-11": "What is the EU carbon price now, and what drives it?", "ESG-12": "Which sectors face the most transition risk from climate policy?"},
    "B104": {"XIM-07": "Which are India's top 10 export products and destinations?",
             "XIM-08": "How much did India export of HS 8517 (smartphones) to the US last year?",
             "XIM-26": "How do I get an Importer Exporter Code (IEC) and start exporting?",
             "XIM-27": "Which export incentives (RoDTEP, duty drawback) apply to my product?"},
    # XIM-28 ("How do I find the HS code and import duty...") is on B104 as an FAQ but not claimed: the coordinator's rule is the working steps
    # and a worked example with a held rate, and FinLit holds no duty rate (CBIC's pages are built by script and give no text)
    # beginners' batch 1 (OWN-AI's reachability rows R001-R015; the coordinator read every sentence, 26 Dec 2026)
    "B98": {"BEG-R001": "What is a share, and what do I own when I buy one?", "BEG-R002": "What is the stock market, and how does a share price move?", "BEG-R003": "What is the difference between NSE and BSE?", "BEG-R004": "What are the Nifty 50 and the Sensex?", "BEG-R008": "How do I buy my first share: demat, trading account and broker?", "BEG-R024": "What is a market order, and what is a limit order?"},
    "B99": {"BEG-R005": "What is the difference between saving and investing?", "BEG-R006": "What is risk, and why does a higher return come with more risk?", "BEG-R007": "What is an emergency fund, and how big should it be?", "BEG-R012": "Why should I diversify, and how does it lower risk?", "BEG-R015": "What are the risks of small caps?"},
    "B100": {"BEG-R022": "What is ROE, and what is ROCE?", "BEG-R023": "What is book value, and what is price-to-book?", "BEG-R021": "What is the difference between profit and cash flow?", "BEG-R020": "What is a cash flow statement, and why is cash different from profit?", "BEG-R016": "What is the difference between equity and debt?"},
    "B101": {"BEG-S01": "What counts as a small cap in India?", "BEG-S02": "Why do small-cap shares fall more?", "BEG-S03": "What does thin trading mean for a small-cap share?", "BEG-S04": "Are small caps expensive?", "BEG-S05": "Can a single company's shares do worse than the small-cap index?"},
    "B102": {"BEG-T01": "What is a REIT payout made of?", "BEG-T02": "How is a REIT payout taxed?", "BEG-T03": "What is a return of capital in a REIT payout?", "BEG-T04": "How is a REIT payout different from fixed deposit interest?", "BEG-T05": "Is a REIT insured like a bank deposit?", "BEG-T06": "How have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"},
    "B94": {"TRD-16": "Calculate the payoff of a bull call spread at expiry.", "TRD-14": "How does an iron condor work, and what is its maximum loss?", "TRD-15": "What do delta, gamma, theta and vega tell me about an option?", "REG-01": "What changed in SEBI's F&O rules for individual traders, and when do they apply?"},
    "B93": {"DEA-06": "How do I apply for an IPO through UPI, and how is allotment decided?", "DEA-11": "What is an open offer, and when must an acquirer make one in India?", "DEA-15": "What happens to my shares if the company delists?", "DEA-16": "What is a QIP, and why do companies use it instead of a rights issue?", "COM-40": "What does the bonus issue or stock split mean for my holding?"},
    "B92": {"BND-22": "If yields fall 1%, how much does a bond with a duration of 7 years gain?", "BND-23": "What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?", "BND-13": "What does a credit rating downgrade from AA to A mean for a bond?", "BND-20": "What are target maturity funds, and how do they reduce interest-rate risk?"},
    "B91": {"MFD-01": "What is a mutual fund, and how is it different from buying stocks directly?", "MFD-02": "What is the difference between direct and regular plans?", "MFD-04": "What is NAV, and does a low NAV make a fund cheap?", "MFD-05": "What is the difference between growth and IDCW options?", "MFD-13": "What is the difference between point-to-point and rolling returns?", "MFD-15": "What does the riskometer mean?", "MFD-22": "SIP or lump sum: which works better when markets are high?", "BEG-R013": "What is a fixed deposit, and how is it different from a debt fund?", "BEG-R014": "What is a SIP?"},
    "B90": {"EDU-01": "What is compounding, explained with a simple example?", "EDU-14": "What is the CAGR if \u20b91 lakh grew to \u20b93 lakh in 8 years?", "EDU-15": "What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?", "EDU-16": "What is the present value of \u20b910 lakh received in 10 years at 7%?", "EDU-19": "Use the rule of 72: how long does money take to double at 9%?", "PFT-02": "How much do I need to save each month to have \u20b92 crore in 20 years?", "PFT-14": "What is the true interest rate on a \"no-cost EMI\" or credit card instalment?", "EDU-18": "What is the real return if my fund earned 12% and inflation was 6%?", "BEG-R011": "What is inflation, and why does it eat into savings?", "BEG-R028": "What is a credit score, and why does it matter?"},
    "B89": {"M6-28": "Which companies in the paints industry gained or lost market share over the last two years, judged from their revenues?"},
    "B88": {"PRT-10": "What is my portfolio's XIRR, given these dated cash flows?"},
    "B87": {"CUR-03": "How has the rupee done against the dollar, euro and yuan over 10 years?"},
    "B86": {"NEW-10": "What did SEBI change at its latest board meeting?"},
    "B85": {"M6-21": "Which industries are most cyclical, and how did their profits behave in the last downturn?"},
    "B84": {"NEW-16": "Is this viral message about a stock tip or a \"guaranteed return\" scheme genuine?"},
    "B83": {"ECO-03": "What does the Atlanta Fed GDPNow estimate say for this quarter?"},
    "B82": {"PFT-17": "Old or new tax regime: which is better for my salary and deductions?"},
    "B81": {"FIS-10": "Why do credit rating agencies care about a country's fiscal deficit?"},
    "B80": {"CMD-03": "Do the IEA, OPEC and EIA expect a surplus or deficit in the oil market next year?"},
    "B79": {"ETF-03": "What are smart-beta or factor ETFs (momentum, low volatility, quality)?"},
    "B78": {"EDU-10": "What is the DuPont breakdown of ROE?"},
    "B77": {"EDU-03": "What is market capitalisation, and how is it different from enterprise value?"},
    "B76": {"EDU-17": "How much do I need to earn after a 50% loss to get back to where I started?"},
    "B75": {"CUR-17": "What is purchasing power parity, and does it predict exchange rates?"},
    "B74": {"CTY-US-03": "What are the Magnificent Seven, and how much of the index's return came from them?"},
    "B73": {"CTY-EU-02": "Why are European stocks cheaper than US stocks?"},
    "B72": {"MAC-10": "Are emerging markets expected to do better than developed markets next year?"},
    "B71": {"PEQ-17": "How do listed managers like Blackstone and KKR make money, and how are they valued?"},
    "B70": {"VCS-10": "How do I value a pre-revenue startup?"},
    "B69": {"PFT-10": "How much term life cover do I need?"},
    "B68": {"MKT-10": "What is the equity risk premium, and what does it say about valuations now?"},
    "B67": {"MKT-24": "How often does the market fall 10% or more in a year?", "BEG-R026": "What is a bull market and a bear market?"},
    "B66": {"XIM-10": "Which markets are growing fastest for Indian engineering goods?"},
    "B65": {"M6-14": "Which Indian pharma companies received USFDA warning letters or import alerts in 2026?"},
    "B64": {"ECO-17": "What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?"},
    "B63": {"PFT-03": "How much do I need to retire at 50, given my expenses and inflation?"},
    "B62": {"ESG-03": "Why do two ESG rating agencies give the same company very different scores?"},
    "B61": {"TRD-17": "Why do option sellers lose money in a sudden spike in volatility?"},
    "B60": {"PEQ-03": "What are the \"2 and 20\" fees, hurdle rate and carried interest?"},
    "B59": {"PRT-17": "What happens to returns if you miss the 10 best days in the market?"},
    "B58": {"PRT-03": "How much international exposure should an Indian investor have, and why?",
            "ETF-10": "Which ETFs give exposure to the Nasdaq 100 from India?"},
    "B42": {"CBK-03": "When is the next RBI MPC, FOMC and ECB meeting?",
            "CBK-10": "What is the neutral interest rate, and where do central banks think it is?",
            "FIS-17": "How does fiscal policy affect inflation and interest rates?"},
    "B43": {"BND-10": "What are state development loans, and why do they yield more than G-secs?",
            "BND-17": "How can I buy government bonds through RBI Retail Direct?"},
    "B44": {"REG-03": "What are the insider trading rules, including the trading window?"},
    "B45": {"ALT-17": "What is peer-to-peer lending, and what are the RBI's rules for it?"},
    "B46": {"REG-10": "When must a company get a credit rating or appoint independent directors?"},
    "B47": {"PFT-24": "How much can a resident Indian send abroad each year under LRS, and what TCS applies?"},
    "B48": {"ECO-10": "What do inflation expectation surveys show?"},
    "B49": {"BNK-17": "What caused past bank failures like Silicon Valley Bank, and could it happen here?"},
    "B50": {"CUR-10": "What share of world reserves is held in dollars, and is it falling?"},
    "B51": {"EDU-24": "What causes a balance-of-payments crisis, with India's 1991 crisis as the example?"},
    "B52": {"ALT-10": "What are stablecoins, and how are they regulated in the US and India?"},
    "B53": {"CTY-US-01": "Is the US economy slowing, and which data show it?",
            "CTY-US-05": "What is the US housing market doing (prices, mortgage rates, sales)?",
            "CTY-US-06": "How can someone in India invest in US stocks, and what are the costs and taxes?"},
    "B54": {"CTY-EU-01": "Is the euro area growing, and which countries are weakest?",
            "CTY-EU-03": "How is Germany's fiscal policy changing, and what does it mean for growth?"},
    "B55": {"CTY-JP-01": "Why did Japanese stocks rally, and what are the Tokyo Stock Exchange reforms?",
            "CTY-JP-02": "Is Japan finally out of deflation?",
            "CTY-JP-03": "What happens to global markets if the yen carry trade unwinds?"},
    "B56": {"CTY-CN-01": "Is China facing deflation, and why?",
            "CTY-CN-02": "How deep is China's property crisis, and how exposed are banks and local governments?"},
    "B57": {"CTY-TW-01": "How much of Taiwan's stock market is TSMC?",
            "CTY-TW-02": "How fast are Taiwan's exports growing, and how much is driven by AI servers and chips?",
            "CTY-TW-05": "What is Taiwan's central bank doing on rates and the Taiwan dollar?",
            "MAC-24": "How would a conflict over Taiwan affect chip supply and markets?"},
}
KEYS = {"doc_id", "path", "title", "level", "view", "eb", "sub", "meta", "bc", "type", "as_of", "reviewed", "glossary", "questions", "ai_answers",
        "sections"}
SECTION_KEYS = {"no", "key", "title", "short", "access", "layer", "lead", "body_html", "blocks", "lenses", "lens_notes", "words"}
NO_NAMES = re.compile(r"\b(claude|anthropic|openai|chatgpt|gpt-?\d|gemini|perplexity|haiku|sonnet|opus|llama|qwen|mistral|multibagg|iris)\b", re.I)

# When each concept doc's dated figures are next due (its meta "Next release"; None for rules and history with no schedule). Past that day, plus
# GRACE to publish the new figure, the doc is stale: test_no_concept_doc_serves_figures_past_their_next_release fails until it is refreshed.
NEXT_RELEASE = {
    "B49": date(2027, 10, 31),   # DICGC Annual Report 2026-27 (end-March 2027 coverage figures), about October 2027
    "B42": date(2027, 1, 27),    # FOMC decision (then ECB 4 Feb, RBI MPC 5 Feb 2027); the Fed's next projections 17 Mar 2027
    "B43": date(2027, 4, 30),    # RBI Monetary Policy Report, April 2027 (the SDL spread for Oct 2026-Mar 2027)
    "B48": date(2027, 2, 5),     # the RBI's next household and forecasters' survey rounds, with the MPC decision of 5 Feb 2027
    "B50": date(2027, 3, 31),    # IMF COFER for Oct-Dec 2026: expected end of March 2027 by the usual pattern; the IMF has published no date
    "B53": date(2027, 1, 8),     # US jobs for December 8 Jan 2027; then CPI 13 Jan 2027, BEA GDP for Oct-Dec 28 Jan 2027 (third estimate for Jul-Sep came 23 Dec 2026)
    "B54": date(2027, 1, 7),     # Eurostat unemployment for November; then inflation 19 Jan 2027, GDP 5 Mar 2027
    "B55": date(2027, 1, 15),    # the TSE's disclosure list as of end-December (monthly); the BOJ meets 21-22 Jan 2027
    "B56": date(2027, 1, 12),    # NBS China prices for December, January 2027 (November's came on 10 Dec 2026; refresh with the release)
    "B57": date(2027, 1, 8),     # Taiwan's trade figures for December (Ministry of Finance, 16:00 Taipei)
    "B51": date(2027, 3, 31),    # RBI balance of payments for Oct-Dec 2026, end-March 2027 (the reserves figure is dated; the weekly one is in B14)
    "B64": date(2027, 1, 1),    # December's GST, power and UPI figures (fuel and vehicle sales follow in early January)
    "B65": date(2027, 1, 31),    # FDA has no release calendar; FinLit re-reads the warning letter list and Import Alert 66-40 monthly
    "B66": date(2027, 1, 15),    # DGCI&S's November 2026 trade data, about mid-January 2027
    "B68": date(2027, 1, 15),    # FinLit re-reads the Nifty 50 P/E and B04's 10-year G-sec yield monthly
    "B71": date(2027, 3, 5),    # Blackstone and KKR annual reports (Form 10-K) for 2026, about late Feb 2027
    "B72": date(2027, 1, 31),    # IMF World Economic Outlook Update, about late January 2027
    "B73": date(2027, 5, 31),    # ECB Financial Stability Review, May 2027
    "B74": date(2027, 5, 31),    # ECB Financial Stability Review, May 2027
    "B75": date(2027, 7, 31),    # World Bank WDI update (PPP and exchange-rate series)
    "B77": date(2027, 2, 15),    # Q3 FY27 results
    "B78": date(2027, 6, 30),    # FY27 annual results
    "B80": date(2027, 1, 12),    # EIA Short-Term Energy Outlook
    "B81": date(2027, 2, 1),    # Union Budget 2027-28
    "B82": date(2027, 2, 1),    # Union Budget 2027-28
    "B83": date(2027, 1, 4),    # GDPNow update
    "B85": date(2027, 5, 31),    # FY27 annual results (April-May 2027)
    "B86": date(2027, 3, 31),    # SEBI's next board meeting (about quarterly; date not yet published)
    "B87": date(2027, 1, 4),    # Federal Reserve H.10, weekly (Mondays); the year-end 2026 rates
    "B89": date(2027, 5, 31),    # FY27 annual results (April-May 2027)
    "B99": date(2027, 1, 10),     # NSE Indices' dashboard for December 2026 (the Smallcap 250 P/E, via C06; the coordinator, 27 Dec 2026)
    "B101": date(2027, 1, 10),    # NSE Indices' dashboard for December 2026 (the Smallcap 250 P/E and volatility, via C06)
    "B103": date(2027, 1, 4),     # the European Commission's CBAM certificate price for the fourth quarter of 2026
    "B104": date(2027, 4, 30),    # FinLit re-reads DGCI&S's 2026-27 export figures once the year closes (no release date held)
}
UNSCHEDULED = {"B44", "B45", "B46", "B47", "B52", "B58", "B59", "B60", "B61", "B62", "B63", "B67", "B69", "B70", "B76", "B79", "B84", "B88", "B90", "B91", "B92", "B93", "B100", "B94", "B98", "B102"}     # rules and history: no scheduled release; their sources carry the date they were read
GRACE = timedelta(days=14)
# A question that is one part of a wider doc holds fewer of the six places, though its answer still comes first. "Costs and taxes" draws in
# tax and cost pieces of other docs, and the tax rules are not written (the tax sites refused the fetcher on 22 Dec 2026): measured, the FAQ
# answer first and the doc's investing section second.
# Germany's fiscal question shares "fiscal policy" and "growth" with India's budget and growth docs: its FAQ answer first, the Germany section second.
FEWER_PLACES = {"How can someone in India invest in US stocks, and what are the costs and taxes?": 2,
                # B103's own FAQ answer first and its ETS/CBAM answer second; the next places go to the bank and financial-services pages'
                # climate-risk methods; FinLit holds no ranking of sectors by transition risk, and B103 says so rather than add sections for it
                "Which sectors face the most transition risk from climate policy?": 2,
                # B104's own FAQ answer first and its IEC and RoDTEP answer second; the rest go to industry pages' methods; FinLit has no
                # tariff schedule, so B104 says how a code is read and that it does not have the duty, and adds no sections for it (an FAQ
                # on the page, not a claimed question)
                "How do I find the HS code and import duty for a product entering India?": 2,
                "How is Germany's fiscal policy changing, and what does it mean for growth?": 2,
                # "What happens ... if" matches company FAQs that ask "What happened to ...": the FAQ answer second, the carry section third
                "What happens to global markets if the yen carry trade unwinds?": 3,
                # B42's own FAQ answer first and second; B81 (fiscal deficits and ratings) shares "fiscal", a rare word, and takes two places
                "How does fiscal policy affect inflation and interest rates?": 3,
                # B90's own FAQ answer and At a glance first and second; B76's "How long a steady return takes" (doubling at 10%) is on the same
                # subject and comes third; B90 has four sections, so it cannot fill four of six places
                "Use the rule of 72: how long does money take to double at 9%?": 2,
                # B90's own FAQ answer first; B69 and B63 (the money needed for retirement, spending at 50) are worked on the same future-value
                # arithmetic and take the next places after B90's EMI answer
                "How much do I need to save each month to have ₹2 crore in 20 years?": 2,
                # B91's own FAQ answer and its rules section first and second; other docs' pieces on SIP flows (B82, the capital-markets
                # industry FAQ, D08) share "SIP", a rare word, and take the next places
                "SIP or lump sum: which works better when markets are high?": 2,
                # B93's own FAQ answer and rules section first and second; D37 and B86's SME IPO section, both on IPOs, come next
                "How do I apply for an IPO through UPI, and how is allotment decided?": 3,
                # B94's own FAQ answer and payoffs section first and second; B61 (volatility spikes and option sellers) is on the same subject and
                # takes the next three places
                "What do delta, gamma, theta and vega tell me about an option?": 3,
                # The beginners' batch (26 Dec 2026), measured on a fresh seed: each new FAQ's own answer is first (BEGINNER_FIRST below), and
                # the other places go to held docs on the same subject, so the doc holds two of six. B98: a share, NSE and BSE, and a first share
                # share their words with the capital-markets industry docs (exchanges, brokers, depositories), which take the next four places
                "What is a share, and what do I own when I buy one?": 2,
                "What is the difference between NSE and BSE?": 2,
                "How do I buy my first share: demat, trading account and broker?": 2,
                # B99's diversification answer and its explainer first and second; the Diversified industry docs (retail, commercial services,
                # FMCG) share "diversify", a rare word once stemmed, and take the rest
                "Why should I diversify, and how does it lower risk?": 2,
                # B90's inflation answer and its real-return answer first and second; B99 (saving, risk and return) is on the same subject
                "What is inflation, and why does it eat into savings?": 2,
                # B91's deposit answer and its mutual fund answer first and second; B99, B88 (deposit insurance), B49 and the Banks FAQ follow
                "What is a fixed deposit, and how is it different from a debt fund?": 2,
                # B91's SIP answer and its SIP-or-lump-sum answer first and second; D08, D20 and B25 (SIP flows) share "SIP", a rare word
                "What is a SIP?": 2,
                # The beginners' batch 2 (27 Dec 2026), measured on a fresh seed, each own answer first: rare words pull other docs into the rest.
                # "limit": B58's mutual fund limits, B47 (LRS) and B45 (P2P lending limits)
                "What is a market order, and what is a limit order?": 2,
                # "book" and "terms": the industry docs' glossary sections ("The terms used here")
                "What is book value, and what is price-to-book?": 2,
                # B88 (XIRR on dated cash flows) and the industry docs' "Balance sheets and cash flows" method notes
                "What is the difference between profit and cash flow?": 2,
                # "score": B62 (ESG scores) and D07 (Mutual Fund Score)
                "What is a credit score, and why does it matter?": 2,
                # "bull": B94's bull call spread, and an industry doc's market-size piece
                "What is a bull market and a bear market?": 2}
# A bank question the page asks in other words, with the coordinator's leave (27 Dec 2026: "Has the company ..." needs a named company, so the
# page asks how a reader checks one); the bank's own wording must still reach the page's answer among the first three
REWORDED = {"ESG-04": ("B103", "Has the company set a net-zero target, and is it validated by an outside body?",
                       "How can I tell whether a company's net-zero target has been checked by an outside body?")}
# The beginners' batch: a member's first questions; each one's own answer must come FIRST in Learn search, not only in the first three
BEGINNER_FIRST = {q for asked in ASKED.values() for k, q in asked.items() if k.startswith("BEG-")}
# Dated meeting schedules a doc lists ("Meeting calendar"): every date is written in the doc; once all have passed, the year's schedule is spent
CALENDARS = {
    "B42": {"FOMC 2027": [(1, 27), (3, 17), (4, 28), (6, 9), (7, 28), (9, 15), (10, 27), (11, 17)],
            "ECB 2027": [(2, 4), (3, 18), (4, 29), (6, 10), (7, 22), (9, 9), (10, 28), (12, 16)]},
}
MONTH = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), range(1, 13)))


def _faq(doc):
    s = next(s for s in doc["sections"] if s["key"] == "faq")
    # as a reader sees each heading: "F&amp;O" in the HTML is "F&O" (B94's REG-01)
    return [html.unescape(re.sub(r"<[^>]+>", "", q)) for q in re.findall(r"<summary>(.*?)</summary>", s["body_html"])]


def test_the_concept_docs_are_listed_published_and_never_clash_with_the_pack():
    files = pack.concept_files()
    rows = list(csv.DictReader(open(pack.DATA / "concept_docs.csv", encoding="utf-8")))
    assert set(files) == {r["doc_id"] for r in rows} == set(ASKED)
    assert not set(files) & {v["doc_id"] for v in pack.manifest()["page"].values()}          # never an id the pack uses
    grouped = [d for _, ids in content.ECON_GROUPS for d in ids]
    for r in rows:
        d = tree.by_id()[r["doc_id"]]
        assert d["family"] == "B" and d["level"] == "economy" and d["phase"] == 1 and d["slug"] == "/learn/economy/" + r["code"]
        assert grouped.count(r["doc_id"]) == 1
        assert pack.doc(r["doc_id"])["path"] == d["slug"]


@pytest.mark.parametrize("doc_id", sorted(ASKED))
def test_a_concept_doc_has_the_packs_shape_and_passes_the_publish_checks(doc_id):
    doc = pack.doc(doc_id)
    assert set(doc) == KEYS and doc["view"] == "quick" and doc["doc_id"] == doc_id
    assert [s["no"] for s in doc["sections"]] == list(range(1, len(doc["sections"]) + 1))
    assert all(set(s) == SECTION_KEYS for s in doc["sections"])
    assert {"glance", "what", "faq", "src"} <= {s["key"] for s in doc["sections"]}
    assert checks.run_doc(doc) == []                       # no call words, no unofficial link, every section opens with its one-line answer
    text = json.dumps(doc, ensure_ascii=False)
    assert not NO_NAMES.search(text), NO_NAMES.search(text)
    for url in re.findall(r'href="(https?://[^"]+)"', text.replace('\\"', '"')):
        host = (urlparse(url).hostname or "").removeprefix("www.")
        assert any(host == d or host.endswith("." + d) for d in checks.OFFICIAL), url
    for term in re.findall(r'data-g=\\"([^\\]+)\\"', text):          # every term button opens a glossary line of the doc
        assert term in doc["glossary"], term


@pytest.mark.parametrize("doc_id", sorted(ASKED))
def test_the_members_questions_are_asked_word_for_word_and_answered(doc_id):
    doc = pack.doc(doc_id)
    faq = _faq(doc)
    for q in ASKED[doc_id].values():
        assert q in faq and q in doc["questions"]
        assert any(a["q"] == q and a["a"] for a in doc["ai_answers"])
    src = next(s for s in doc["sections"] if s["key"] == "src")
    items = re.findall(r"<li>(.*?)</li>", src["body_html"])
    months = r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}"
    assert items and all(re.search(r"\d{1,2} " + months + "|" + months, re.sub(r"<[^>]+>", "", i)) for i in items), items   # every source dated


@pg
async def test_each_question_finds_its_own_answer_first_in_learn_search(store):  # noqa: F811
    assert len(BEGINNER_FIRST) == 32          # batch 1: 13; batch 2: 8; batch 3 (B101, B102): 11
    got = await _seed(store)
    assert got["held"] == 0
    async with store.pool.acquire() as conn:
        for doc_id, asked in ASKED.items():
            for q in asked.values():
                # PFT-24 says "TCS" (tax collected at source) in capitals, which search.symbols_in reads as the NSE symbol TCS, so company pieces
                # come first (task #778); that routing is reported for a code fix, and the content is checked here with the word in lower case
                top = await search.search(conn, q.replace("TCS", "tcs") if doc_id == "B47" else q, "free", limit=6)
                # its own answer among the first three, and the doc holding most of the six places (measured 22 Dec 2026: first for three of
                # the four; second for the Retail Direct question, after a Diversified Retail piece that shares "retail")
                # the heading as a reader sees it: the index keeps "F&amp;O" as the page writes it (B94's REG-01; reported for a search fix)
                assert any(p["doc_id"] == doc_id and html.unescape(p["heading"]) == q for p in top[:3]), (q, [p["piece"] for p in top])
                assert sum(p["doc_id"] == doc_id for p in top) >= FEWER_PLACES.get(q, 4), (q, [p["piece"] for p in top])
                if q in BEGINNER_FIRST:
                    assert top[0]["doc_id"] == doc_id and html.unescape(top[0]["heading"]) == q, (q, [p["piece"] for p in top])
        for doc_id, bank, asked in REWORDED.values():
            top = await search.search(conn, bank, "free", limit=6)
            assert any(p["doc_id"] == doc_id and html.unescape(p["heading"]) == asked for p in top[:3]), (bank, [p["piece"] for p in top])


def test_no_concept_doc_serves_figures_past_their_next_release():
    """The coordinator's staleness rule (22 Dec 2026): a dated figure is never served past its next scheduled release. Every concept doc says
    when its figures are next due; a doc whose day has passed (plus GRACE) fails here until it is rewritten with the new release."""
    today = date.today()
    assert set(NEXT_RELEASE) | UNSCHEDULED == set(pack.concept_files()) and not set(NEXT_RELEASE) & UNSCHEDULED, \
        "every concept doc is either in NEXT_RELEASE or in UNSCHEDULED"
    for doc_id, due in NEXT_RELEASE.items():
        assert today <= due + GRACE, f"{doc_id}: its figures were due for an update on {due:%d %b %Y}; refresh the doc and NEXT_RELEASE"


def test_a_doc_with_a_next_release_says_so_on_its_page():
    """The coordinator (27 Dec 2026): B99 was due on 10 Jan 2027 in NEXT_RELEASE while its page said "Next release: A method; no data to refresh".
    A doc with a date here never tells the reader its figures do not change."""
    for doc_id in NEXT_RELEASE:
        line = re.search(r"Next release <b>(.*?)</b>", pack.doc(doc_id, "quick").get("meta") or "")
        if line:
            assert not re.search(r"no data to refresh|fixed history|rules change only", line.group(1), re.I), (doc_id, line.group(1))


@pytest.mark.parametrize("doc_id", sorted(CALENDARS))
def test_a_listed_meeting_calendar_is_written_in_the_doc_and_still_has_a_coming_date(doc_id):
    """The 2027 meeting dates are the Fed's and the ECB's published schedules; each decision day here must appear in the doc's calendar, and
    once the last listed date has passed the schedule is spent and the doc must carry the next year's."""
    cal = next(s["body_html"] for s in pack.doc(doc_id)["sections"] if s["key"] == "cal")
    text = re.sub(r"<[^>]+>", " ", cal)
    for name, days in CALENDARS[doc_id].items():
        year = int(name.split()[-1])
        listed = {(MONTH[m], int(d)) for d, m in re.findall(r"\d{1,2}–(\d{1,2}) ([A-Z][a-z]{2})", text)}
        assert set(days) <= listed, (name, sorted(set(days) - listed))
        assert date.today() <= max(date(year, m, d) for m, d in days), f"{doc_id}: every {name} meeting has passed; add the next schedule"
