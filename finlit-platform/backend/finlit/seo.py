"""Search-engine readiness for the single-page website, without a framework migration.

The website is a React app: the HTML a crawler first receives is an empty page. This module gives every public address its own head (title, description, canonical,
Open Graph, JSON-LD) and a short block of real content inside the page, and gives unknown addresses a true 404, all on the server in web.py. React replaces the block
when it starts (createRoot), so visitors see no difference. It also builds /sitemap.xml from the database and the glossary.

Rules kept here: only facts we hold (a company's name and sector, a glossary entry); nothing that depends on a plan (no scores); no ratings or reviews; wording
describes, it never advises. Private pages carry noindex. Information only, not investment advice.
"""

from __future__ import annotations

import html
import json
import re
import time
from urllib.parse import quote
from dataclasses import dataclass
from html.parser import HTMLParser
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .screener.catalog import visitor_count
from .normalize.glossary import TERMS
from .normalize.sanity import NO_SALES_RATIOS, TOTAL_ONLY, TOTAL_ONLY_RATIOS, no_sales_section, unsold_of
from .report_format import day_text
from . import datastory, seo_md, seo_pages, share_pictures
from .learn import crawlhtml
from .screener import trading

_SITE_ROOT = "https://finlitventures.com"
BRAND = "FinLit"
SITE_NAME = "FinLit Ventures"
# Task #755 (P5-B brand report, 17 Dec 2026): Google turns the one-word query "finlitventures" into another company's name, so the
# one-word spelling of the address is named as well
ALT_NAMES = [SITE_NAME, "finlitventures"]
# The share picture and the publisher logo are the 6 Dec 2026 logo pack's (task #553), since search pipeline stage S1 (task #661, 13 Dec 2026): the share
# picture is made from the pack's lockup by frontend/scripts/make-share-images.py under a new name (the 28 Nov one was og-finlit-1200x630.png), and the
# publisher logo is the pack's own lockup PNG, 1212 x 367, the same file the e-mails use.
OG_IMAGE = "/brand/finlit-share-961-1200x630.png"   # task #961 fix 13: the line under the logo changed; a new name so share previews fetch it afresh
PUBLISHER_LOGO = "/brand/finlit-lockup-light@1x.png"
OG_IMAGE_ALT = "The FinLit Ventures logo, a green prism with a gold arrow, and the line: Research for Indian stocks and mutual funds"
SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
DISCLAIMER = "Describes the company's financial health from its filings and prices; not a recommendation. Information only, not investment advice."
# Task #687 (13 Dec 2026, found while checking the glossary pages Copilot cites for the AI answers panel, P9): DISCLAIMER speaks of "the company", so it
# stays on company pages only. Every other crawler page ends with a line that fits what it shows; all of them describe and never advise.
TERM_NOTE = "Explains an investing term, with its formula and an example; not a recommendation. Information only, not investment advice."
SITE_NOTE = "FinLit describes companies and funds from their filings and public data; it does not recommend. Information only, not investment advice."
SECTOR_NOTE = "Describes the group and its companies from their filings and prices; not a recommendation. Information only, not investment advice."
MF_NOTE = "Describes the fund from AMFI's and the fund house's public data; not a recommendation. Information only, not investment advice."
IDENTITY = "Indian stock and mutual fund research platform"     # search growth M1: the same words on the site, in JSON-LD and on every outside profile
ABOUT_FIRST = ("FinLit (finlitventures.com) is an Indian stock and mutual fund research platform. It is run by Bodhvest Ventures Private Limited. It explains the financial health of 5,600+ listed companies "
               "and 1,700+ mutual funds from their filings, in plain English, free to start.")
# Task #686 (the AI answers panel, P9, 13 Dec 2026): Google's AI Overview and Gemini warned readers not to confuse FinLit with similarly named
# companies, and Gemini's answer about FinLit cited another FinLit's About page. The site says once, the same way in the JSON-LD, the About page and
# llms.txt, which site is FinLit Ventures'. Only "not connected", never a claim about anyone else.
GLOSSARY_ABOUT = f"{len(TERMS) // 100 * 100:,}+"   # "1,200+": rounded down to the hundred, so it stays true as terms are added (task #686)
FOUNDED_IN = "Jabalpur, India"   # the owner's founder facts of 27 Nov 2026 (docs/search-growth/PROGRESS.md "Founder facts")
DISAMBIGUATION = ("FinLit Ventures runs finlitventures.com, an Indian stock and mutual fund research platform founded in Jabalpur, India, in 2026. "
                  "It is not connected with other companies, apps or financial-literacy groups that use a similar name.")
FOUNDED = date(2026, 12, 1)     # the owner, 27 Nov 2026: founded December 2026. foundingDate appears in the JSON-LD only from that day, never as a future date.
CONTACT_EMAIL = "contact@finlitventures.com"   # the owner, 27 Nov 2026: FinLit's address (frontend content/site.ts COMPANY.email says the same)
# FinLit's own profiles, as the Organization's sameAs and llms.txt's "Who FinLit is" give them. A profile is added only once its link is confirmed:
# LinkedIn (27 Nov 2026), Instagram (task #549, 6 Dec), X, Crunchbase and the YouTube channel made that morning (the founder's P5 reports of 13 Dec,
# task #690), Wellfound's company profile (live from the P5-E report of 18 Dec, task #765). Facebook when a Page exists; Tracxn once its profile is up.
PROFILES = ("https://www.linkedin.com/company/finlitventures/", "https://www.instagram.com/finlit.ventures/",
            "https://x.com/FinLitVentures", "https://www.youtube.com/@FinlitVentures", "https://www.crunchbase.com/organization/finlit-ventures",
            "https://wellfound.com/company/finlit-ventures")


@dataclass(frozen=True)
class Page:
    title: str            # 50 to 60 characters where the page can carry it; the brand ends it
    description: str      # 120 to 160 characters
    h1: str
    intro: str
    crumb: str = ""       # the name in the breadcrumb ("" for the home page)
    index: bool = True


PUBLIC: Dict[str, Page] = {
    "": Page("FinLit Ventures: Indian Stock Research and Scores | FinLit", "FinLit Ventures: financial statements, ratios, peers, ownership and filings for every listed Indian company, with a 0 to 100 score and the reasons behind it.",
             "Every listed Indian stock, scored and explained", "FinLit reads company filings and prices and describes each listed Indian company's financial health with a 0 to 100 score and the reasons behind it. Free to start; information only, not investment advice."),
    "companies": Page("All Listed Indian Companies, A to Z | FinLit", "Browse every listed Indian company from A to Z with its sector, and open its financial statements, ratios, peers and ownership. Free to start.",
                      "Listed Indian companies, A to Z", "Every listed Indian company in one alphabetical directory. Pick a letter, then open a company to see its statements, ratios, growth, peers and ownership.", "Companies"),
    "research": Page("Stock Research: Company Reports for Indian Stocks | FinLit", "Browse research on listed Indian companies: statements, ratios, peers, ownership and a plain-English reading of each company's financial health.", "Stock research", "Company reports for listed Indian stocks, built from filings and prices.", "Research"),
    # task #260: the page's address is /discover (its views and pages under it); /discovery redirects there and is kept out of the index (PRIVATE)
    "discover": Page("Discover: Indian Companies by What They Build | FinLit", "Listed Indian companies grouped by the themes their own investor presentations talk about: AI, defence, solar, batteries, data centres, EVs and more.",
                     "Discover", "Companies grouped by what they are building: the theme their newest investor presentation talks about most, the stage their own words show, recent exchange filings, NSE sectors and industries, Sector Rotation and Sector Pulse. A keyword mention by itself is not proof of a material business. Information only, not investment advice.", "Discover"),
    "superinvestors": Page("Superinvestor Portfolios: Named Investors' Stocks | FinLit", "See what named investors own in listed Indian companies: every stake of 1% or more from company filings, its value today, sector split and the year's changes.",
                           "Superinvestor portfolios", "What named investors own, from the companies' own shareholding filings: every public shareholder named with 1% or more in at least two listed companies, with the value of each stake today and what changed over the year. Information only, not investment advice.", "Superinvestor portfolios"),
    "screener": Page("Stock Screener India: Filter Stocks by Ratio | FinLit", "Screen listed Indian stocks with {} filters in {} groups, save your screens and see why each company passes. Free to start.".format(*visitor_count()), "Stock screener for Indian stocks", "Filter every listed Indian company by ratios, growth, size and score.", "Stock screener"),
    "compare": Page("Compare Stocks India: Side-by-Side Analysis | FinLit", "Compare listed Indian companies side by side on financials, ratios, growth and FinLit scores to see how they differ.", "Compare stocks", "Put two or more listed Indian companies side by side.", "Compare stocks"),
    "prism": Page("FinLit Prism: Financial Health Rating for Stocks | FinLit", "FinLit Prism rates a company's financial health in four parts from its filings, with the working shown. Information only, not advice.", "FinLit Prism", "A four-part financial health rating for listed companies, from their filings.", "FinLit Prism"),
    "sip-calculator": Page("SIP Calculator: Plan SIP Returns and Step-Up SIPs | FinLit", "Work out what a monthly SIP could grow to, with step-ups, a goal and inflation. A free calculator with clear working. Not a forecast.", "SIP calculator", "Estimate what a monthly SIP could grow to under the rate and years you enter.", "SIP calculator"),
    # task #439: the XIRR calculator, beside the SIP calculator (free, no sign-in)
    "xirr-calculator": Page("XIRR Calculator: SIP and Mutual Fund Returns by Date | FinLit", "Work out the yearly return (XIRR) on SIPs, lump sums, top-ups and withdrawals made on different dates, as Excel does. Free, with every cash flow shown.",
                            "XIRR calculator", "The yearly return on money put in and taken out on different dates, worked out the way Excel's XIRR does.", "XIRR calculator"),
    # task #474: the Sharpe and Sortino ratio calculators, in the Valuation & SIP calculators group (free, no sign-in)
    "sharpe-ratio-calculator": Page("Sharpe Ratio Calculator: Return per Unit of Risk | FinLit", "Work out the annualised Sharpe ratio from monthly, weekly or daily returns or prices, with the risk-free rate stated and every step shown. Free.",
                                    "Sharpe ratio calculator", "The return a series earned above the risk-free rate for each unit of volatility, from its returns or prices, made yearly.", "Sharpe ratio calculator"),
    "sortino-ratio-calculator": Page("Sortino Ratio Calculator: Return per Unit of Downside | FinLit", "Work out the annualised Sortino ratio from returns or prices: the return above a minimum acceptable return per unit of downside, every step shown. Free.",
                                     "Sortino ratio calculator", "The return a series earned above a minimum acceptable return for each unit of downside, counting only the falls below it, made yearly.", "Sortino ratio calculator"),
    "eps-calculator": Page("P/E, EPS & PEG Calculator: EPS, P/E and PEG | FinLit", "Work out earnings per share, the P/E ratio and the PEG ratio from profit, share count and price, with every formula shown. Free.", "P/E, EPS & PEG calculator", "Earnings per share, P/E and PEG from profit, share count and price, with the formula shown.", "P/E, EPS & PEG calculator"),
    "dcf-calculator": Page("DCF Calculator: Estimate a Company's Value | FinLit", "Build a simple discounted cash flow from the numbers you enter and see how the value changes with each assumption. A scenario tool, not a forecast.", "DCF calculator", "A discounted cash flow calculator where every assumption is yours.", "DCF calculator"),
    "macro": Page("India Macro Indicators: CPI, GDP, Repo Rate Data | FinLit", "India's inflation, growth, interest rates, reserves and more in one place, from MoSPI and RBI releases, with plain-English readings.", "India macro indicators", "Inflation, growth, interest rates and reserves from official releases.", "Macro"),
    "fii-dii": Page("FII and DII Data: Daily Institutional Flows | FinLit", "Daily FII and DII buying and selling in Indian equities, with trends over time and what the flows describe. Information only.", "FII and DII activity", "Daily institutional flows in Indian equities.", "FII and DII"),
    "sectors": Page("Sector Performance India: Sector Pulse and Rotation | FinLit", "See which Indian sectors are strengthening or weakening, how breadth is changing and which companies lead each sector.", "Indian sectors", "Sector states, breadth and leaders across Indian markets.", "Sectors"),
    # task #329 (developer file 29): one page, IPOs, in place of the IPO calendar and All IPOs; /ipo/all redirects to /ipo?view=all (KEEP_QUERY)
    "ipo": Page("IPO India: Upcoming IPO and Every IPO since 2020 | FinLit", "Every open, upcoming and recently listed Indian IPO, and every mainboard and SME IPO since 2020 with listing, subscription and GMP. Information only.", "IPO",
                "The open and upcoming IPO calendar for India, and every IPO since 2020 with listing and subscription figures.", "IPO"),
    # the phone app (docs/MOBILE-APP.md, 25 Nov 2026): the Markets tab's first page, and every tool by group
    "markets": Page("Markets Today: Nifty 50, Sectors, FII and DII | FinLit", "The Nifty 50 with its returns, India's main indices, sector mood, FII and DII money, IPO and results this week, the latest filings and world markets.",
                    "Markets today", "The day's market on one page: indices, sector mood, institutional flows, IPO, results, filings and world markets. Information only, not investment advice.", "Markets today"),
    "tools": Page("All FinLit Tools: Screeners, Reports and Calculators | FinLit", "Every FinLit tool in one place: stock and fund screeners, company reports, FinLit Prism, charts, comparisons, and the valuation and SIP calculators.",
                  "All tools", "Every screener, report, chart and calculator on FinLit, grouped by what it is for.", "All tools"),
    # task #665 (S5, the tool template): two hubs that answered 404 in the audit of 13 Dec 2026 (frontend/src/pages/Hubs.tsx)
    "calculators": Page("Calculators: P/E, DCF, SIP, Sharpe and Sortino | FinLit", "Every FinLit calculator in one place: P/E, EPS and PEG, DCF, reverse valuation, SIP, Sharpe and Sortino, each with the method its page writes out.",
                        "Calculators", "Every FinLit calculator, with the method each one writes out on its page.", "Calculators"),
    "methodology": Page("Methodology: How FinLit Works Things Out | FinLit", "The pages where FinLit explains how it works things out: the Mutual Fund Score, the stock labels, Sector Pulse, the Global Desk and the calculators.",
                        "Methodology", "The pages where FinLit explains how it works something out, each open to every visitor.", "Methodology"),
    # task #679 (S11): the trust pages of a money site, which answered 404 on 12 Dec 2026 (frontend/src/pages/Trust.tsx). Their description, heading and
    # opening line are the page's own, read from finlit/trust_pages.json (a copy of frontend/src/content/trust.json); seo_pages.TEXT gives their parts.
    **{k: Page(t, seo_pages.TRUST["pages"][k]["description"], seo_pages.TRUST["pages"][k]["h1"], seo_pages.TRUST["pages"][k]["lead"], seo_pages.TRUST["pages"][k]["title"])
       for k, t in (("editorial-policy", "Editorial Policy: How FinLit Checks Its Figures | FinLit"), ("corrections", "Corrections Policy: Report an Error on FinLit | FinLit"),
                    ("data-sources", "Data Sources: Where FinLit's Figures Come From | FinLit"))},
    "status": Page("Is FinLit Up? Live Status of the Website and Data | FinLit", "Whether FinLit's website and its main data pages are answering right now, checked every few minutes, with each check's recent record of good answers.", "FinLit status", "Live checks of the website and its main data pages, run every minute.", "Status"),
    # task #665: Listen and Transcript left the page in task #339; it offers the investor presentation and, for paid members, an AI summary
    "concalls": Page("Concall Monitor: Earnings Calls and Presentations | FinLit", "Indian companies' earnings calls from their own exchange filings: the date and time, the investor presentation and, for paid members, an AI summary of the call.", "Concall Monitor", "Earnings calls from the companies' own filings, with their investor presentations and, for paid members, AI summaries.", "Concall Monitor"),
    "results": Page("Quarterly Results Calendar: Company Results India | FinLit", "Which Indian companies report results and when, with the numbers once they are out and how they compare with the year before.", "Quarterly results", "Company results calendar and the numbers as they arrive.", "Results"),
    "funds": Page("Mutual Fund Screener India: Compare Fund Returns | FinLit", "Search and compare Indian mutual funds on returns, cost, size and risk, with Mutual Fund Score. Information only.", "Mutual funds", "Search and compare Indian mutual funds.", "Mutual funds"),
    "fund-score-screener": Page("Mutual Fund Score: Filter Mutual Funds by Score | FinLit", "Filter Indian mutual funds by Mutual Fund Score and the four parts behind it: performance, risk, cost and quality.", "Mutual Fund Score screener", "Filter mutual funds by Mutual Fund Score and its four parts.", "Mutual Fund Score screener"),
    "etfs": Page("ETF List India: Compare ETFs and Index Funds | FinLit", "Every ETF listed on the NSE with its price, returns, cost and value traded a day, and each ETF's own page with its tracking difference against its index.", "ETFs",
             "Every NSE-listed ETF with its price, returns, cost and value traded; each ETF's own page adds its tracking difference.", "ETFs"),   # task #665: the list itself shows no tracking column
    # task #550: SIP Pulse, AMFI's monthly flows and FinLit's sector fund groups (free)
    "sip-pulse": Page("SIP Pulse: Mutual Fund Flows and Sector Funds | FinLit", "Where India's mutual fund money went last month, which equity categories gained or lost buyers, and how sector fund groups have done. AMFI data.",
                      "SIP Pulse", "Where India's mutual fund money went last month and how every group of sector funds has done, from AMFI's data. Information only, not investment advice.", "SIP Pulse"),
    "news": Page("Market News: Indian Stocks and Economy | FinLit", "Market news for Indian stocks and the economy, collected in one place with links to the original sources.", "Market news", "Market news with links to the sources.", "News"),
    # task #535: the FinLit News Journal, world and market news written by the FinLit team; each post is /news/journal/<slug> (render_journal_post)
    "news/journal": Page("News Journal: World and Market News Explained | FinLit", "World and Indian market news written by the FinLit team in plain English, each post with its sources and dates, beside the live exchange filings.",
                         "FinLit News Journal", "World and market news written by the FinLit team, each post with its sources and dates. It describes events and markets; it is not a recommendation. Information only, not investment advice.", "News Journal"),
    # Global Desk Part 0 (task #556, docs/WORLD.md): every source the Global Desk reads, with its credit line, the AI note and Report a problem
    "world/sources": Page("Global Desk Sources: World News and Market Data | FinLit", "Every source behind FinLit's Global Desk: central banks, exchanges, news coverage and world market data, how often each is read, its limits and its credit line.",
                          "Global Desk sources", "Every source behind FinLit's Global Desk, with what it is used for, how often it is read, its limits and the credit shown with its data. Information only, not investment advice.", "Global Desk sources"),
    # Global Desk Part 26 (task #581, docs/WORLD.md D45-D48): the gauges FinLit works out from public sources, each with its inputs and method
    "world/gauges": Page("FinLit Gauges: Overnight India, Dollar, Imports, Shipping | FinLit", "Gauges FinLit works out from public sources: overnight India, the ADR premium, the dollar, India's import basket, shipping lanes and Nifty volatility, with inputs.",
                         "FinLit gauges", "Gauges FinLit works out itself from public sources, each with its as-of date, its sources and the day's inputs worked through. Information only, not investment advice.", "FinLit gauges"),
    # Global Desk Part 7 (task #588, docs/WORLD.md D57-D60): the world markets screen. Public and indexed: market figures with their sources, like the
    # gauges above and Markets today's World markets section, open to every plan and signed-out readers; it is not behind the world_desk switch.
    "world/markets": Page("World Markets: Indices, GIFT Nifty, Rupee, Crude | FinLit", "World indices, US futures, GIFT Nifty, the rupee, yields, crude, gold and crypto on one screen, each with its source, delay and time, and how it reaches India.",
                          "World markets", "World indices, US futures, currencies, rates, commodities, crypto, GIFT Nifty and the US VIX, each with its source, delay, as-of time and a line on how it reaches India. Information only, not investment advice.", "World markets"),
    # Global Desk Part 12 (task #637, docs/WORLD.md D80): how the desk forms, tags and links stories, its lanes and delays, the gold set's scores
    # (a method figure, never a market claim) and the corrections log. Public and indexed.
    "world/methodology": Page("Global Desk Methodology and Corrections | FinLit", "How FinLit's Global Desk forms stories, labels world drivers and links them to India; each lane with its delay and as-of time; the gold set's scores; corrections.",
                              "Methodology and corrections", "How the Global Desk forms stories, labels them and links them to India, how fresh each lane is, how accurately its labels match a gold set of labelled headlines, and every correction made. Information only, not investment advice.", "Methodology and corrections"),
    # task #621 part D (pack 03): Seasonality and cycles under Markets, public index figures with their source (behind p1_season, on from migration 210)
    "markets/seasonality": Page("Seasonality and Cycles: Indian Indices by Month | FinLit", "How each Indian index, sector and theme has done month by month, which sectors tend to lead in which months, and how leadership turned. Not a forecast.",
                                "Seasonality and cycles", "Month-by-month returns of Indian indices, sectors and themes, which sectors led in which months, and how leadership turned year to year. It describes the past; it is not a forecast.", "Seasonality and cycles"),
    # task #751 E1 (Chinmay Jain's change spec, 16 Dec 2026): NSE's bulk and block deals moved out of News & filings into their own Markets page
    "markets/block-bulk-deals": Page("Block and Bulk Deals: NSE Trades by Client | FinLit", "NSE's bulk, block and short-selling deals, each trade counted once: bought and sold, the largest this week, every trade with its client. Information only.",
                                     "Block and Bulk Deals", "NSE's bulk, block and short-selling deals, each trade counted once: who bought and sold, how much, and how the share has moved since.", "Block and Bulk Deals"),
    "documents": Page("Company Documents: Annual Reports and Filings | FinLit", "Annual reports, presentations and filings of listed Indian companies, collected in one place.", "Company documents", "Annual reports, presentations and filings.", "Documents"),
    # task #686: the count comes from the glossary itself (it said 450 and 443 while the glossary held 1,261 terms)
    "glossary": Page(f"Investing Glossary: {GLOSSARY_ABOUT} Terms in Plain English | FinLit", f"{GLOSSARY_ABOUT} investing and finance terms explained in plain English, each with why it matters, how to use it and the formula where there is one.", "Investing glossary", f"{len(TERMS):,} investing terms in plain English, from A to Z, with formulas.", "Glossary"),
    # task #594: the blog handoff's own title and description (content/blog/build.py build_home)
    "blog": Page("FinLit Blog: Investing Explained in Plain Language", "Long-form articles on investing, finance and Indian markets: explainers, myth-busters and data reports in plain language. Never a recommendation.",
                 "Long-form articles on investing, finance and markets", "Explainers, myth-busters and thought pieces on investing, in plain language; never a recommendation.", "Blog"),
    "faq": Page("FinLit FAQs: Scores, Data, Plans and Privacy | FinLit", "Answers to common questions about how FinLit scores companies, where the data comes from, plans and how your data is handled.", "Frequently asked questions", "Answers about scores, data, plans and privacy.", "FAQ"),
    "plans": Page("FinLit Plans and Pricing: Free to Platinum | FinLit", "Compare FinLit plans: what is free and what Mutual Fund + ETF, Gold and Platinum add, with every feature listed.", "Plans and pricing", "What each FinLit plan includes.", "Plans"),
    "pricing": Page("FinLit Plans and Pricing: Free to Platinum | FinLit", "Compare FinLit plans: what is free and what Mutual Fund + ETF, Gold and Platinum add, with every feature listed.", "Plans and pricing", "What each FinLit plan includes.", "Plans"),
    "services": Page("Portfolio Review and Financial Planning Services | FinLit", "Portfolio reviews and financial planning conversations with the FinLit team. Information and education, not investment advice.", "Services", "Portfolio reviews and planning conversations.", "Services"),
    "about": Page("About FinLit Ventures: Who We Are and Why | FinLit", "FinLit Ventures builds free, plain-English financial research for Indian investors. Who we are, what we publish and how we work.", "About FinLit Ventures", ABOUT_FIRST, "About"),
    "why-we-exist": Page("Why FinLit Exists: Financial Research in Plain English", "Why FinLit Ventures was started: to make company filings and prices readable for everyone, with the working shown.", "Why we exist", "Why FinLit was started.", "Why we exist"),
    "contact": Page("Contact FinLit Ventures: Questions and Support", "Contact the FinLit Ventures team with questions about the site, the data, your account or the portfolio review and planning services.", "Contact us", "Reach the FinLit team.", "Contact"),
    # task #665: the page has its own crawler text (render_mcp), the same words people see on it
    "browser-extension": Page("FinLit Browser Extension: Select Any Term or Company", "Select a financial term or a listed company on any web page to see its meaning or its Prism Fundamental in a small card. Free for Chrome and Edge.", "Browser extension", "Select a financial term or company on any page and see what it means.", "Browser extension"),
    "methodology/mf-score": Page("What the Mutual Fund Score Means | FinLit", "What Mutual Fund Score describes, which parts it has and how to read it. Information only, not a recommendation.", "Mutual Fund Score: how to read it", "What Mutual Fund Score describes and how to read it.", "Fund score method"),
    "leadership-label": Page("What the FinLit Leadership Labels Mean | FinLit", "What each leadership label on a company page means and how to read it. Describes price strength; not a recommendation.", "What the leadership labels mean", "The meaning of each label.", "Leadership labels"),
    "learn/sector-signals": Page("How to Read Sector Pulse: States and Breadth | FinLit", "A step-by-step guide to the sector states, the breadth bars and the leader flags on the FinLit sector pages, and what each one describes.", "How to use Sector Pulse", "Reading the states, breadth bars and leader flags.", "Sector Pulse guide"),
    "learn/fno-academy": Page("F&O Academy: Futures and Options Lessons with Quizzes | FinLit", "Free lessons on Indian futures and options: margins, option Greeks, open interest, volatility, payoff diagrams, costs, taxes and SEBI's F&O rules, with quizzes.",
                              "F&O Academy", "Ten short modules on how exchange-traded futures and options work in India, each lesson with a worked example in rupees and a quiz. Education only; F&O carries a high risk of loss. Information only, not investment advice.", "F&O Academy"),
    # task #640: FinLit Learn, the hub of the sector, industry and economy docs; each doc is /learn/sectors/... or /learn/economy/... (render_learn_doc)
    "learn": Page("FinLit Learn: Sector, Industry and Economy Docs | FinLit", "Living docs on India's sectors, industries and economy: what each business is, the numbers that move it, what changed and its sources, each dated.",
                  "FinLit Learn", "Docs on Indian sectors, industries and the economy, each section opening with a one-line answer and every number with its date and source. Information only, not investment advice.", "Learn"),
    "learn/paths": Page("Learning Paths: Investing Terms in Order | FinLit", "Five ordered reading lists through the FinLit glossary: market basics, financial statements, ratios, valuation and mutual funds, one term at a time.",
                        "Learning paths", "Five ordered reading lists through the FinLit glossary.", "Learning paths"),   # task #786 (seo.render_paths_hub)
    "learn/sector-rotation": Page("How to Read Sector Rotation: Four Corners | FinLit", "A step-by-step guide to the four corners of the sector rotation chart and the rotation rank, and what each position describes.", "How to use Sector Rotation", "Reading the four corners and the rotation rank.", "Sector Rotation guide"),
    "legal/terms": Page("Terms of Use of the FinLit Website | FinLit Ventures", "The terms for using the FinLit Ventures website: who we are, what the information is and is not, accuracy, plans and liability.", "Terms of use", "The terms for using this website.", "Terms"),
    "legal/privacy": Page("Privacy Policy: Your Data and Rights | FinLit Ventures", "What FinLit collects, why it is collected, who sees it, where it is stored and your rights to access, correct or delete it.", "Privacy policy", "What we collect and why.", "Privacy"),
    "legal/cookies": Page("Cookie Policy: What This Site Sets | FinLit Ventures", "The cookies the FinLit Ventures website sets: one that keeps you signed in, and Google Analytics cookies only after you accept them. How to change your choice.", "Cookie policy", "The cookies this website sets and how to change your choice.", "Cookies"),
    "legal/refunds": Page("Refund and Cancellation Policy | FinLit Ventures", "When a payment to FinLit Ventures can be refunded, how to ask for a cancellation, when it takes effect and how an approved refund is paid back to you.", "Refund and cancellation policy", "When a payment can be refunded and how to cancel.", "Refunds"),
    "legal/disclaimer": Page("Disclaimer: Information Only, Not Advice | FinLit Ventures", "What FinLit's scores, research, tools and AI answers are for: information, education and analysis only. The limits of the data and the market risk.", "Disclaimer", "What the site's information is for, and its limits.", "Disclaimer"),
    "legal/disclosures": Page("Research Disclosures | FinLit Ventures", "How FinLit scores are made, the limits of the model and any conflicts, disclosed in plain words.", "Research disclosures", "How the scores are made and their limits.", "Disclosures"),
}

# Pages a visitor reaches only after signing in, or that have no content of their own: kept out of search results.
PRIVATE = ("account", "dashboard", "console", "admin", "login", "verify-email", "unsubscribe", "forgot-password", "reset-password", "watchlist", "holdings", "mf-portfolio", "etf-portfolio", "my-investments", "alerts", "baskets",
           "query-builder", "premium", "portfolio", "feedback", "forum", "graphs", "advanced-score-screener", "outlook", "results/quarter", "funds/screener", "funds/compare",
           "funds/insights", "etfs/compare", "etfs/compare-index-funds", "sectors/rotation", "sectors/capital-goods", "research/stress-lab", "research-reports", "reverse-valuation",
           "discovery",      # task #260: the old address of Discover, now a redirect to /discover
           "world/drivers",  # Global Desk driver library (task #580): behind the world_desk switch until the desk opens (Part 6), never indexed before
           "world/calendar",  # Global Desk calendar (task #582): behind the world_desk switch until the desk opens (Part 6), never indexed before
           "world/story",     # Global Desk story pages (task #591, Part 6): behind the world_desk switch, never indexed before the desk opens
           "world/brief",     # Global Desk India pre-open brief and evening wrap (task #641, Part 11): members only, behind the world_desk switch
           "mcp",             # 21 Dec 2026 (the owner): Connect AI assistants is for administrators only until its plan is decided; no crawler text, never indexed
           "brief",           # FinLit AI D10 (task #831): the member's own morning brief, built from their holdings and watchlists; members only, never indexed
           "world/sectors",   # Global Desk sector heat and analog explorer (task #642, Part 17): behind the world_desk switch and the Gold tier, never indexed
           "world/alerts",    # Global Desk saved feeds, alerts and preferences (task #648, Part 19): members only, behind world_desk and world_alerts
           "world/digest",    # Global Desk exposure digest (task #648, Part 19): a member's own digest, never indexed
           "filing",          # a kept filing's page opened from a FinLit AI answer's figure (task #840, D7): the company's own text, not FinLit's, never indexed
           "lab", "lab/flow")   # Trading Lab and its Order Flow page: open only to members an administrator names (docs/TRADING-LAB.md), never indexed
# Addresses that carry a value in the last part and are answered with a generic head (their content is checked in the app).
PARAM_PREFIXES = ("learn/fno-academy", "ipo", "funds", "etfs", "prism", "sectors", "blog", "legal", "outlook", "premium/report", "graphs/advanced", "account", "forum", "research/stress-lab", "superinvestors", "superinvestors/name", "timeline")   # timeline: one company's timeline (task #470); superinvestors/name: one filed name as written (task #289)

# Task #473: a fund's full list of its plans and similar funds (/funds/<code>/similar). A real address, kept out of search results: it is a list made from
# the fund's own page and the scheme list, not content of its own.
FUND_SIMILAR = re.compile(r"^funds/[^/]{1,40}/similar$")   # the app checks the code itself, as for /funds/<code>
# Task #927: the reader of an IPO's offer document (/ipo/<id>/drhp). A real address, never in search results: the document is its source's, not ours.
IPO_READER = re.compile(r"^ipo/[^/]{1,12}/drhp$")      # the app checks the number itself, as for /ipo/<id>
# Task #535: a News Journal post (/news/journal/<slug>); a real page only while the post is published.
JOURNAL_POST = re.compile(r"^news/journal/[a-z0-9]+(?:-[a-z0-9]+)*$")
# Task #640: a FinLit Learn doc (/learn/sectors/<sector>[/<industry>[/<sub-industry>]], /learn/sectors/map/<macro>, /learn/economy/<slug>; task #723:
# /learn/indices/<slug> and /learn/tools/<slug>); a real page only while the doc is published (web.py asks finlit.learn).
LEARN_DOC = re.compile(r"^learn/(?:sectors|economy|indices|tools)/[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*){0,2}$")
# Task #787: FinLit's monthly data stories (/research/data, /research/data/<slug>); only the slugs in finlit/datastory.py are pages.
DATA_STORIES = "research/data"
DATA_STORY = re.compile(r"^research/data/[a-z0-9]+(?:-[a-z0-9]+)*$")
# A theme of Discover (/discover/themes/<slug>), answered only when the kept board has it (web.py); any other address under discover/themes/ is a 404.
THEME_PAGE = re.compile(r"^discover/themes/[a-z0-9]+(?:-[a-z0-9]+)*$")
# The same for an NSE macro sector, a sector in it, or an industry of Discover (board.sector_pages).
SECTOR_PAGE = re.compile(r"^discover/(?:sectors(?:/[a-z0-9]+(?:-[a-z0-9]+)*){1,2}|industries/[a-z0-9]+(?:-[a-z0-9]+)*)$")
DISCOVER_VIEWS = ("changes", "sectors", "industries", "companies", "calls", "results")     # Discover's other views (frontend discovery/model.ts parseRoute)


@lru_cache(maxsize=1)
def discover_looked_up() -> frozenset:
    """The views and groups whose own figures web.py looks up; Discover's other addresses (DISCOVER_PLAIN) have none of their own."""
    from .discovery import board
    return frozenset(["changes", "sectors", "calls", *(f"changes/{k}" for k in board.GROUPS), *(g for g in discover_groups() if g.startswith("calls/"))])


@lru_cache(maxsize=1)
def discover_groups() -> frozenset:
    """The pages under Discover's What changed and Earnings calls views: the filing groups with the page's two brief cards, and the topics of the
    keyword directory. Fixed lists, so any other address there is a 404."""
    from .discovery import board, sources
    return frozenset([f"changes/{k}" for k in (*board.EVENTS, "order-book", "plans")]
                     + [f"{src}/{board.slug_of(sources.label_of(b))}" for src, x in sources.SOURCE_JSON.items() if isinstance(x, dict) for b in x["buckets"]])


# Task #662 (search pipeline S2): a value under these is answered only once web.py has looked it up the way its page does (an unknown value is a 404).
LOOKUP_PREFIXES = ("funds/house", "etfs", "ipo", "ipo/year", "sectors", "superinvestors", "superinvestors/name", "timeline", "prism", "blog")
SYMBOL_VALUE = re.compile(r"^[A-Za-z0-9&_.\-]{1,24}$")       # an ETF or company symbol in any case (the pages upper-case it), or an ETF's ISIN
IPO_ID = re.compile(r"^[1-9][0-9]{0,7}$")                     # an IPO record's number
IPO_YEAR = re.compile(r"^20[0-9]{2}$")                       # task #921: a year of IPOs
SLUG_VALUE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")       # a sector, an investor, a blog post: lower-case words and hyphens


def _value_ok(head: str, value: str) -> bool:
    if head == "ipo":
        return bool(IPO_ID.match(value))
    if head == "ipo/year":
        return bool(IPO_YEAR.match(value))
    if head in ("etfs", "timeline", "prism"):
        return bool(SYMBOL_VALUE.match(value))
    return len(value) <= 120 and bool(SLUG_VALUE.match(value))


# Addresses that moved for good: answered with a 301 to the new address before anything else (web.py), and never listed in the sitemap. The query string is
# dropped: an old link's parameters belonged to the page that is gone. Task #283 (21 Nov 2026): FinLit IQ is retired and FinLit Prism is FinLit's only company
# score, so the Basic stock screener (built on the IQ) opens the Advanced stock screener; the IQ's glossary entry (its old id and the address people type)
# opens FinLit Prism's, and the entries of the IQ's five pillars and its rating words (Mixed, Watch) open the glossary.
REDIRECTS: Dict[str, str] = {
    "score-screener": "/advanced-score-screener",
    "screener/advanced": "/advanced-score-screener",     # task #394 re-check (28 Nov 2026): the address typed in the founder's check
    "glossary/finlit-iq": "/glossary/finlit-prism",
    "glossary/finlit-score": "/glossary/finlit-prism",
    "glossary/pillars-quality-growth-profitability-balance-sheet-technical": "/glossary",
    "glossary/score-bands-strong-healthy-mixed-watch": "/glossary",
    # task #317 (developer file 23, 22 Nov 2026): two pages taken off the site
    "commodities": "/macro",                 # Commodity prices -> India economy (free; it still shows crude and the rupee)
    "premium/fundamentals": "/research",     # Company financials -> the Company report (its Financials section carries a company's financials)
    # task #449 Gold check (29 Nov 2026): the stock page's "Open Sector Rotation" link (task #390, PR #963) pointed here; the page is /sectors/rotation
    "sector-rotation": "/sectors/rotation",
    # task #640: the two Learn doc families have no page of their own; their bare addresses open the Learn hub
    "learn/sectors": "/learn",
    "learn/economy": "/learn",
    "learn/indices": "/learn",               # task #723: the index docs and the tool guides, the same way
    "learn/tools": "/learn",
    # task #752 (News & filings pack, 17 Dec 2026): News sentiments is part of News & filings; /timeline/<SYMBOL> opens it for that company once the
    # company is found (web.py, timeline_moved), a made-up one is a 404
    "timeline": "/news",
    "team": "/about",                        # task #784: the founder and the co-founders are on the About page; one full page, not two thin ones
}


# Addresses that moved for good and keep their query string: the old page's parameters still mean the same thing at the new address.
# Task #329 (developer file 29, 23 Nov 2026): All IPOs (/ipo/all) is the second view of the one IPOs page; its filters carry over.
KEEP_QUERY: Dict[str, str] = {
    # task #876 (seen 20 Dec 2026): /ai showed "Page not found". It opens the home page with FinLit AI's panel open, as the header's "Ask FinLit AI"
    # button does, for a signed-out visitor too (frontend AssistantLauncher reads ask=1); ?q= carries a question for the panel to ask
    "ai": "/?ask=1",
    "ipo/all": "/ipo?view=all",
    "deals": "/markets/block-bulk-deals",    # Bulk & Block Deals (27 Nov 2026), on News & filings (task #727, 14 Dec 2026), then its own Markets page (task #751 E1); its filters carry over
    # task #707 (live audit, 13 Dec 2026): Discover's Themes view is /discover (frontend discovery/model.ts pathOf); /discover/themes showed the same view as
    # a thin copy with its own canonical, so it opens /discover, its table's filters and sort kept
    "discover/themes": "/discover",
    # task #665 part 5 (search plan Phase 2): the DCF calculator's address says what it is; /dcf, its links and its ?sym= copies open /dcf-calculator
    "dcf": "/dcf-calculator",
    "index.html": "/",        # the app's shell by its file name: the home page without its head, so a copy with no canonical (task #915's survey)
}


def redirect_for(path: str, query: str = "") -> Optional[str]:
    """The new address of a path that moved for good (REDIRECTS, the query string dropped; KEEP_QUERY, the query string kept), or None."""
    p = clean(path)
    if p in KEEP_QUERY:
        rest, to = "&".join(x for x in query.split("&") if x and not x.startswith("view=")), KEEP_QUERY[p]
        return to + (("&" if "?" in to else "?") + rest if rest else "")
    return REDIRECTS.get(p)


def clean(path: str) -> str:
    return "/".join(p for p in path.strip("/").split("/") if p)


# Task #917 (second part): one address per page. The value under these is a symbol, written in capitals; under the next ones it is lower-case words or
# a number. Any other address keeps its letters as they came (a filed name, a token, a story's id).
SYMBOL_HEADS = ("stocks", "etfs", "prism", "timeline")
LOWER_HEADS = ("glossary", "learn", "funds", "ipo", "sectors", "superinvestors", "blog", "legal", "companies", "news/journal", "research/data", "discover")
NEVER_MOVED = ("api", "assets", "sitemaps", "internal", "mcp", ".well-known")


def one_address(path: str) -> Optional[str]:
    """The one way this page's address is written, when `path` writes it another way: no slash at the end, none doubled, pages in lower case and symbols
    in capitals, all in one step. None when it is already so, and for an API route, a file or a name with a dot (never moved)."""
    p = clean(path)
    parts, low = p.split("/"), p.lower()
    if parts[0].lower() in NEVER_MOVED or "." in parts[-1]:
        return None
    if low in PUBLIC or low in REDIRECTS or low in KEEP_QUERY or low in PRIVATE or low in PRIVATE_EXACT:
        one = low
    elif len(parts) == 2 and parts[0].lower() in SYMBOL_HEADS:
        one = f"{parts[0].lower()}/{parts[1].upper()}"
    elif low.startswith("superinvestors/name/"):
        one = "superinvestors/name/" + p[len("superinvestors/name/"):]        # one filed name, as written
    elif any(low.startswith(h + "/") for h in LOWER_HEADS):
        one = low
    else:
        one = p
    return one if one != path else None


# Private at this exact address only: the pages under it are classified on their own. Task #591 (Global Desk Part 6): /world, the desk itself,
# behind the world_desk switch until the desk opens, while /world/sources and /world/gauges stay public pages.
PRIVATE_EXACT = ("world",)


def is_private(path: str) -> bool:
    p = clean(path)
    return p in PRIVATE_EXACT or any(p == x or p.startswith(x + "/") for x in PRIVATE)


def is_known(path: str) -> Optional[bool]:
    """True: a real address; False: not one; None: depends on a database lookup (a company or a glossary term)."""
    p = clean(path)
    if p in PUBLIC or is_private(p) or p in REDIRECTS or p in KEEP_QUERY:
        return True
    if p.startswith("stocks/") and p.count("/") == 1 or p.startswith("glossary/") and p.count("/") == 1:
        return None
    if p.startswith("funds/") and p.count("/") == 1 and p.split("/")[1].isdigit():
        return None
    if FUND_SIMILAR.match(p) or IPO_READER.match(p):
        return True
    if JOURNAL_POST.match(p):           # task #535: one News Journal post; answered only when it is published (web.py looks it up)
        return None
    if LEARN_DOC.match(p):              # task #640: one Learn doc; answered only when it is published (web.py looks it up)
        return None
    if p == DATA_STORIES or DATA_STORY.match(p):   # task #787: the data stories and one story; their figures come from the database (web.py)
        return None if p == DATA_STORIES or p.rsplit("/", 1)[1] in datastory.BY_SLUG else False
    if p.startswith("companies/"):
        return None if p.count("/") == 1 and p.split("/")[1] in DIR_LETTERS else False
    if p.startswith("discover/themes/"):
        return None if THEME_PAGE.match(p) else False
    if p.startswith(("discover/sectors/", "discover/industries/")):
        return None if SECTOR_PAGE.match(p) else False
    if p.startswith("discover/"):       # task #260: the other views and the pages under them
        rest = p[len("discover/"):]
        return None if rest in discover_looked_up() else rest in DISCOVER_VIEWS or rest in discover_groups()
    head, _, value = p.rpartition("/")
    if head == "learn/fno-academy":     # task #662: the Academy's lessons and tools are fixed (data/fno_academy.json)
        return fno_item(value) is not None
    if head == "learn/paths":           # task #786: the learning paths are fixed (data/learning_paths.json)
        return learning_path(value) is not None
    if head in ("funds", "legal"):       # a fund is a number (above); the legal documents are pages of their own (PUBLIC)
        return False
    if head == "blog" and blog_article(value):
        return True
    if head in LOOKUP_PREFIXES:          # task #662: looked up by web.py; a value that cannot be one is a 404 at once
        return None if _value_ok(head, value) else False
    return any(p.startswith(x + "/") and p.count("/") == x.count("/") + 1 for x in PARAM_PREFIXES)


def _e(s: Any) -> str:
    return html.escape(str(s), quote=True)


def _crumbs(base: str, trail: List[Tuple[str, str]]) -> Dict[str, Any]:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": base + u} for i, (n, u) in enumerate([("Home", "/")] + trail)]}


# Task #784: the co-founders, named publicly with their agreement (the owner, 27 Dec 2026); the About page shows the same names and titles
# (frontend/src/content/site.ts COFOUNDERS; tests/test_team_784.py keeps the two equal). Nobody is added without their own yes.
COFOUNDERS = (
    ("Pranshu Mishra", "Co-founder and Chief Technology Officer (CTO)"),
    ("Chinmay Jain", "Co-founder and Chief Operating Officer (COO)"),
    ("Rochak Jain", "Co-founder and Chief Business Officer (CBO)"),
    ("Vedant Borse", "Co-founder and Chief Marketing Officer (CMO)"),
    ("Yusra Khan", "Co-founder, Product & Analytics"),
)


def organization(base: str, today: Optional[date] = None) -> List[Dict[str, Any]]:
    """Organization and WebSite JSON-LD for the home page (search growth M1: one clear identity, the same everywhere)."""
    org: Dict[str, Any] = {"@context": "https://schema.org", "@type": "Organization", "name": BRAND, "legalName": seo_pages.COMPANY["name"], "alternateName": list(ALT_NAMES), "url": base + "/", "logo": base + "/icon-512.png",
                           "description": ABOUT_FIRST + " Information only, not investment advice.",
                           "slogan": IDENTITY, "disambiguatingDescription": DISAMBIGUATION, "areaServed": {"@type": "Country", "name": "India"},
                           "foundingLocation": {"@type": "Place", "name": FOUNDED_IN},
                           # task #961 fix 6: the CIN and the registered office, from the one place that holds them (seo_pages.COMPANY)
                           "identifier": {"@type": "PropertyValue", "propertyID": "CIN", "value": seo_pages.COMPANY["cin"]}, "address": seo_pages.COMPANY["office"],
                           "sameAs": list(PROFILES),
                           "founder": [{"@type": "Person", "name": "Nishant Jain", "jobTitle": "Founder", "sameAs": "https://www.linkedin.com/in/nishant-jain-1464071ab/"}]
                           + [{"@type": "Person", "name": n, "jobTitle": t} for n, t in COFOUNDERS],
                           "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": CONTACT_EMAIL, "areaServed": "IN", "availableLanguage": "English"}}
    # task #679 (S11): the editorial policy and the corrections policy (schema.org: publishingPrinciples and correctionsPolicy, both on Organization)
    org["publishingPrinciples"], org["correctionsPolicy"] = base + "/editorial-policy", base + "/corrections"
    if (today or date.today()) >= FOUNDED:
        org["foundingDate"] = FOUNDED.strftime("%Y-%m")
    return [org, {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "alternateName": list(ALT_NAMES), "url": base + "/"}]


@dataclass
class Rendered:
    status: int
    head: str
    body: str
    robots: str
    title: str
    location: Optional[str] = None   # task #542 (item 14): set on a 301; web.py answers with a redirect to it, the query string kept
    follow: bool = False             # a noindex page whose links a crawler may still follow (web.py writes the header)
    card: Optional[share_pictures.Card] = None   # task #919: what this page's own share picture says (web.py /share/<page>.png)

    def __post_init__(self) -> None:
        """Task #921 (PR D): the page's breadcrumb, visible. It is read from the page's own BreadcrumbList data, here for every page, so what a reader
        sees and what a search engine is told are one list. The home page and a page without that data have none."""
        found = _TRAIL.search(self.head)
        if found and self.body.startswith("<main") and TRAIL_NAV not in self.body:
            trail = [(x["name"], x["item"]) for x in json.loads(found.group(1))["itemListElement"]]
            at, shared = self.body.index(">") + 1, self.body.find('<nav aria-label="Main pages">')
            nav, rest = trail_html(trail), self.body[shared:] if shared > 0 else ""
            for href, _ in _links_in(nav):          # task #665's rule: the shared block repeats no address the page already links
                rest = re.sub(rf'<li><a href="{re.escape(_e(href))}">[^<]*</a></li>', "", rest)
            self.body = self.body[:at] + nav + (self.body[at:shared] + rest if shared > 0 else self.body[at:])


_TRAIL = re.compile(r'<script type="application/ld\+json">(\{"@context": "https://schema\.org", "@type": "BreadcrumbList".*?)</script>')
TRAIL_NAV = '<nav aria-label="Breadcrumb">'


def trail_html(trail: List[Tuple[str, str]]) -> str:
    """Home / Mutual funds / <the page itself, not a link>; the addresses as the site's own paths."""
    path = lambda u: re.sub(r"^https?://[^/]+", "", u) or "/"   # noqa: E731
    return (TRAIL_NAV + "".join(f'<a href="{_e(path(u))}">{_e(n)}</a> / ' for n, u in trail[:-1])
            + f'<span aria-current="page">{_e(trail[-1][0])}</span></nav>')


def moved_for_now(location: str) -> Rendered:
    """Task #921: this address leads to `location` today and may have its own page again tomorrow (a 302; web.py drops the query string)."""
    return Rendered(302, "", "", "noindex", "", location)


def moved(location: str) -> Rendered:
    """Task #542 (item 14): this address moved for good to `location` (a 301; the query string is kept by web.py)."""
    return Rendered(301, "", "", "noindex", "", location)


def _head(base: str, path: str, title: str, desc: str, index: bool, ld: List[Dict[str, Any]], og_type: str = "website", image: Optional[str] = OG_IMAGE, extra: str = "", follow: bool = False) -> str:
    image = image or OG_IMAGE
    url = base + ("/" + path if path else "/")
    robots = "index, follow, max-image-preview:large, max-snippet:-1" if index else "noindex, follow" if follow else "noindex, nofollow"
    tags = [f"<title>{_e(title)}</title>", f'<meta name="description" content="{_e(desc)}">', f'<meta name="robots" content="{robots}">']
    if index:
        tags.append(f'<link rel="canonical" href="{_e(url)}">')
        tags.append(f'<link rel="alternate" hreflang="en-IN" href="{_e(url)}"><link rel="alternate" hreflang="x-default" href="{_e(url)}">')
        copy = (path or "index") + ".md"
        if seo_md.copied(path) and seo_md.page_of(copy) == path:   # task #913: the page names its Markdown copy (task #678), so an AI agent finds it from the page
            tags.append(f'<link rel="alternate" type="text/markdown" title="Markdown copy of this page" href="{_e(base + "/" + copy)}">')
        img = base + image
        alt = OG_IMAGE_ALT if image == OG_IMAGE else title   # a page's own share picture (the blog's) shows its title
        tags += [f'<meta property="og:type" content="{og_type}">', f'<meta property="og:site_name" content="{SITE_NAME}">', f'<meta property="og:locale" content="en_IN">',
                 f'<meta property="og:title" content="{_e(title)}">', f'<meta property="og:description" content="{_e(desc)}">', f'<meta property="og:url" content="{_e(url)}">',
                 f'<meta property="og:image" content="{_e(img)}">', '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
                 f'<meta property="og:image:alt" content="{_e(alt)}">',
                 '<meta name="twitter:card" content="summary_large_image">', f'<meta name="twitter:title" content="{_e(title)}">', f'<meta name="twitter:description" content="{_e(desc)}">',
                 f'<meta name="twitter:image" content="{_e(img)}">', f'<meta name="twitter:image:alt" content="{_e(alt)}">']
    if extra:
        tags.append(extra)
    for block in ld:
        tags.append('<script type="application/ld+json">' + json.dumps(block, ensure_ascii=False).replace("</", "<\\/") + "</script>")
    return "\n".join(tags)


NAV = [("Stock screener", "/screener"), ("Compare stocks", "/compare"), ("Mutual funds", "/funds"), ("Glossary", "/glossary"), ("Sectors", "/sectors"), ("SIP calculator", "/sip-calculator"),
       ("Plans", "/plans"), ("About", "/about")]


POPULAR = [("Reliance Industries", "RELIANCE"), ("Tata Consultancy Services", "TCS"), ("HDFC Bank", "HDFCBANK"), ("Infosys", "INFY"), ("ICICI Bank", "ICICIBANK"),
           ("State Bank of India", "SBIN"), ("Bharti Airtel", "BHARTIARTL"), ("ITC", "ITC"), ("Larsen and Toubro", "LT"), ("Hindustan Unilever", "HINDUNILVR"),
           ("Asian Paints", "ASIANPAINT"), ("Titan Company", "TITAN")]
GUIDE_TERMS = ("price-to-earnings-ratio-p-e", "return-on-equity-roe", "return-on-capital-employed-roce", "earnings-per-share-eps", "debt-to-equity-ratio-d-e", "market-capitalisation-market-cap", "dividend-yield", "free-cash-flow-fcf", "operating-margin-opm", "book-value")


TRUST_PAGES = ("data-sources", "editorial-policy", "corrections")   # task #679 (S11): listed with the sources in the shared block, not with the tools
SOURCES = [("Securities and Exchange Board of India (SEBI)", "https://www.sebi.gov.in/"), ("National Stock Exchange of India (NSE)", "https://www.nseindia.com/"),
           ("BSE Limited", "https://www.bseindia.com/"), ("Reserve Bank of India (RBI)", "https://www.rbi.org.in/"), ("Ministry of Statistics and Programme Implementation (MoSPI)", "https://www.mospi.gov.in/")]


def _explore(current: str, taken: set) -> str:
    """The same block on every page, after the page's own text: the site's pages, well-known companies and terms, where the data comes from. Gives a reader (and a
    crawler that does not run scripts) real links to every part of the site. Each link text and address appears once on the page.
    Task #665 (S5, the shared block shorter): the links stay, the words around them go. It was about 1,240 words (each page's one-line summary beside its link),
    more than most pages' own text, so every page read alike; each page's summary is on that page itself. Link texts are the pages' own headings and the companies' names."""
    def li(text: str, href: str, ext: bool = False) -> str:
        if href in taken:
            return ""
        if text.lower() in taken:   # the name already links elsewhere on the page (on /glossary, "FinLit Prism" is the term): keep the address
            text = f"The {text} page"
            if text.lower() in taken:
                return ""
        taken.update((href, text.lower()))
        rel = ' rel="noopener" target="_blank"' if ext else ""
        return f'<li><a href="{_e(href)}"{rel}>{_e(text)}</a></li>'

    out = ["<h2>What you can do on FinLit</h2><p>FinLit turns company filings and prices into plain-English readings of financial health.</p><ul>"]
    out += [li(pg.h1, "/" + k) for k, pg in PUBLIC.items() if k and k != current and pg.index and not k.startswith("legal/") and k not in TRUST_PAGES]
    out.append("</ul><h2>Well-known companies</h2><ul>")
    out += [li(f"{n} ({sym})", f"/stocks/{sym}") for n, sym in POPULAR]
    out.append("</ul><h2>Learn the terms</h2><ul>")
    out += [li(TERMS[tid]["term"], f"/glossary/{tid}") for tid in GUIDE_TERMS if tid in TERMS]
    out.append("</ul><h2>Where the data comes from</h2><ul>")
    out += [li(n, u, ext=True) for n, u in SOURCES]
    out += [li(pg.crumb, "/" + k) for k, pg in PUBLIC.items() if k in TRUST_PAGES and k != current]   # task #679: by their short names, so the block stays short
    out.append("</ul><h2>Share FinLit</h2><ul>")
    url = quote(f"{_SITE_ROOT}/{current}".rstrip("/"), safe="")
    out += [li("Share on WhatsApp", f"https://wa.me/?text={url}", ext=True), li("Share on LinkedIn", f"https://www.linkedin.com/sharing/share-offsite/?url={url}", ext=True),
            li("Share on X", f"https://twitter.com/intent/tweet?url={url}", ext=True), li("Share on Facebook", f"https://www.facebook.com/sharer/sharer.php?u={url}", ext=True)]
    out.append("</ul>")
    return "".join(out)


_WORD = re.compile(r"[A-Za-z]{4,}")


class _Links(HTMLParser):
    """Task #665: the addresses and link texts already in a page's own HTML (the parser, not a regular expression, so long or odd text stays fast)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.found: List[Tuple[str, str]] = []
        self._href: Optional[str] = None
        self._text: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag == "a":
            self._href, self._text = dict(attrs).get("href") or "", []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.found.append((self._href, "".join(self._text).strip()))
            self._href = None


def _links_in(fragment: str) -> List[Tuple[str, str]]:
    parser = _Links()
    parser.feed(fragment)
    parser.close()
    return parser.found


class Heading(str):
    """Task #913: a line in a page's list of sentences that is a sub-heading (H2), so a page of stored figures (a fund, an ETF, an IPO) is read in
    named parts, not as one run of sentences."""


def _parts(lines: List[str]) -> List[str]:
    """The lines without a heading that has nothing under it (a part whose figures are all missing)."""
    return [x for i, x in enumerate(lines) if x and not (isinstance(x, Heading) and (i + 1 == len(lines) or isinstance(lines[i + 1], Heading)))]


def _body(h1: str, paragraphs: List[str], links: List[Tuple[str, str]], current: str = "", extra: str = "", lead: str = "", lead_links: Tuple[str, ...] = ()) -> str:
    """`lead` is the page's own content (search growth, Phase 1): it comes straight after the opening text, before the site's shared links. `lead_links` are the addresses
    and link texts it already uses, so the shared blocks do not repeat them."""
    paragraphs = list(paragraphs)
    seen_text = " ".join(paragraphs).lower()
    if paragraphs and any(w.lower() not in seen_text for w in _WORD.findall(h1)):
        paragraphs[0] = f"{h1}. {paragraphs[0]}"      # the heading's words are said in the text too
    taken: set = set(lead_links)
    nav = "".join(f'<li><a href="{_e(u)}">{_e(n)}</a></li>' for n, u in links if u not in taken and n.lower() not in taken and not taken.update((u, n.lower())))
    for href, text in _links_in(lead + extra):   # task #665: the shared block repeats no address or link text the page already has
        taken.update((href, text.lower()))
    return ('<main data-seo="1" style="max-width:760px;margin:0 auto;padding:24px;font-family:system-ui,sans-serif">' + f"<h1>{_e(h1)}</h1>"
            + "".join(f"<h2>{_e(p)}</h2>" if isinstance(p, Heading) else f"<p>{_e(p)}</p>" for p in paragraphs)
            + lead + f'<nav aria-label="Main pages"><ul>{nav}</ul></nav>' + extra + _explore(current, taken) + "</main>")


# Task #665 (S5, the tool template): the six calculators that crawlers index carry WebApplication data beside their breadcrumb, so search engines
# read them as tools that run in the browser. Free means the page's own PageHeader says plan="free" and lib/nav.ts gives it no Gold tag; the DCF
# calculator sits behind the Gold plan (frontend/src/pages/Dcf.tsx), so it says so and names no price. No rating is given: FinLit collects none.
CALCULATORS: Dict[str, bool] = {"sip-calculator": True, "xirr-calculator": True, "sharpe-ratio-calculator": True, "sortino-ratio-calculator": True,
                                "eps-calculator": True, "dcf-calculator": False}   # page -> free for every visitor


def web_application(base: str, p: str) -> Dict[str, Any]:
    pg, free = PUBLIC[p], CALCULATORS[p]
    out: Dict[str, Any] = {"@context": "https://schema.org", "@type": "WebApplication", "name": pg.h1, "url": f"{base}/{p}", "description": pg.description,
                           "applicationCategory": "FinanceApplication", "operatingSystem": "Any", "browserRequirements": "Requires JavaScript",
                           "inLanguage": "en-IN", "isAccessibleForFree": free, "publisher": {"@type": "Organization", "name": "FinLit Ventures", "url": base}}
    if free:
        out["offers"] = {"@type": "Offer", "price": "0", "priceCurrency": "INR"}
    return out


def web_page(base: str, p: str) -> Dict[str, Any]:
    """Task #913: what a fixed page is and whose it is (its own H1 and description, both on the page), so every page ties back to FinLit's one
    identity (organization()). No date is given: a fixed page stores none."""
    pg = PUBLIC[p]
    return {"@context": "https://schema.org", "@type": "WebPage", "name": pg.h1, "url": f"{base}/{p}", "description": pg.description, "inLanguage": "en-IN",
            "isPartOf": {"@type": "WebSite", "name": BRAND, "url": base + "/"}, "publisher": {"@type": "Organization", "name": SITE_NAME, "url": base + "/"}}


def render_static(base: str, path: str, listed: str = "") -> Rendered:
    """`listed`: a hub's own list as HTML (task #921, seo_lists.of), after the page's own words and before the site's shared links."""
    p = clean(path)
    if p == "blog":
        return render_blog_home(base)
    if p == "learn/paths":
        return render_paths_hub(base)   # task #786
    pg = PUBLIC[p]
    ld = organization(base) if not p else [_crumbs(base, [(pg.crumb, "/" + p)])] + [web_application(base, p) if p in CALCULATORS else web_page(base, p)]
    if p == "about":              # task #784: the questions at the foot of the page, as people see them
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "url": f"{base}/about",
                   "mainEntity": [{"@type": "Question", "name": x["q"], "acceptedAnswer": {"@type": "Answer", "text": x["a"]}} for x in seo_pages.ASKED]})
    own = seo_pages.TEXT.get(p)   # task #665: the page's opening answer and what is on it, before the site's shared links
    first = [own.answer] if own else []
    # task #686: About opens with what FinLit is (ABOUT_FIRST), then its own answer; every other page opens with its own answer
    paras = [pg.intro] + first + [DISAMBIGUATION, pg.description] if p == "about" else first + [pg.intro, pg.description]   # task #686
    if own is None:
        return Rendered(200, _head(base, p, pg.title, pg.description, True, ld), _body(pg.h1, paras + [SITE_NOTE], NAV, p), "index", pg.title)   # the note: task #687
    lead, used = seo_pages.lead_html(own)
    return Rendered(200, _head(base, p, pg.title, pg.description, True, ld), _body(pg.h1, paras, NAV, p, lead=lead + listed + f"<p>{_e(SITE_NOTE)}</p>", lead_links=used), "index", pg.title)


def render_private(base: str, path: str) -> Rendered:
    p = clean(path)
    title = f"{p.split('/')[0].replace('-', ' ').title()} | {BRAND}"
    return Rendered(200, _head(base, p, title, "FinLit Ventures member area.", False, []), "", "noindex", title)


def render_generic(base: str, path: str) -> Rendered:
    """An address with a value in it whose content is checked inside the app (a fund, a blog post, a legal document): a real head from the section, no content block."""
    p = clean(path)
    if FUND_SIMILAR.match(p):   # task #473: a real page, never indexed
        title = f"All plans and similar funds | {BRAND}"
        return Rendered(200, _head(base, p, title, "Every plan and option of a mutual fund and comparable funds of other fund houses, with NAVs. Information only.", False, []), "", "noindex", title)
    if IPO_READER.match(p):     # task #927: the reader of an offer document
        title = f"IPO offer document | {BRAND}"
        return Rendered(200, _head(base, p, title, "An IPO's offer document, read from its source. FinLit does not store or edit it. Information only.", False, []), "", "noindex", title)
    if p.startswith("blog/") and blog_article(p.split("/", 1)[1]):
        return render_blog_article(base, blog_article(p.split("/", 1)[1]))  # type: ignore[arg-type]
    if p.startswith("learn/fno-academy/") and fno_item(p.rsplit("/", 1)[1]):
        return render_fno(base, p.rsplit("/", 1)[1])  # type: ignore[return-value]
    if p.startswith("learn/paths/") and learning_path(p.rsplit("/", 1)[1]):
        return render_learning_path(base, p.rsplit("/", 1)[1])  # type: ignore[return-value]
    known = is_known(p)
    if known is False:            # task #662: not an address of the site (web.py answers these with not_found before asking here)
        return not_found(base)
    if known is None:             # task #662: a value only a lookup can confirm (web.py makes it): never indexed without one
        return _held(base, p)
    if p.startswith("discover/"):
        return render_discover_plain(base, p)
    section = p.split("/")[0]
    parent = PUBLIC.get(section) or PUBLIC.get(p.rsplit("/", 1)[0])
    if p.startswith("legal/") and p in PUBLIC:
        return render_static(base, p)
    if is_private(p) or parent is None:
        return render_private(base, p)
    title = f"{parent.crumb} | {BRAND}" if parent.crumb else parent.title
    return Rendered(200, _head(base, p, title, parent.description, True, [_crumbs(base, [(parent.crumb, "/" + section), (p.rsplit('/', 1)[-1].replace('-', ' ').title(), "/" + p)])]), _body(parent.h1, [parent.intro, SITE_NOTE], NAV), "index", title)


DIR_LETTERS = tuple("abcdefghijklmnopqrstuvwxyz") + ("0-9",)


def letter_of(name: str) -> str:
    """The directory page a company name belongs on: its first letter or digit; a digit goes to 0-9."""
    for ch in name:
        if ch.isalnum():
            c = ch.lower()
            return c if "a" <= c <= "z" else "0-9"
    return "0-9"


def bucket(rows: List[Tuple[str, str, Optional[str]]]) -> Dict[str, List[Tuple[str, str, Optional[str]]]]:
    out: Dict[str, List[Tuple[str, str, Optional[str]]]] = {k: [] for k in DIR_LETTERS}
    for sym, name, sector in rows:
        if SYMBOL.match(sym) and not trading.is_entitlement(sym):       # task #917: a rights entitlement (NATCO-RE) is not a company
            out[letter_of(name)].append((sym, name, sector))
    for v in out.values():
        v.sort(key=lambda r: (r[1].lower(), r[0]))
    return out


def render_directory(base: str, letter: Optional[str], groups: Dict[str, List[Tuple[str, str, Optional[str]]]]) -> Rendered:
    """/companies (every letter with its count) or /companies/<letter> (that letter's companies, each a link to its report)."""
    total = sum(len(v) for v in groups.values())
    pg = PUBLIC["companies"]
    nav = "<nav aria-label=\"Letters\"><ul>" + "".join(f'<li><a href="/companies/{k}">{k.upper()} ({len(groups[k])})</a></li>' for k in DIR_LETTERS if groups.get(k)) + "</ul></nav>"
    if letter is None:
        desc = "Browse listed Indian companies from A to Z with their sectors, and open any company's statements, ratios, peers and ownership. Free to start."
        title = pg.title
        extra = nav
        # task #665: /companies is served here, not by render_static, so it opens with its own answer and what is on it here too (the note after them)
        own = seo_pages.TEXT["companies"]
        lead, used = seo_pages.lead_html(own)
        h1, paras, trail = pg.h1, [own.answer, pg.intro, desc], [("Companies", "/companies")]
        lead, path = lead + f"<p>{_e(SITE_NOTE)}</p>", "companies"
    else:
        rows = groups.get(letter, [])
        shown = letter.upper()
        title = f"Indian Companies Starting with {shown}: List of {len(rows)} | {BRAND}"
        desc = f"{len(rows)} listed Indian companies whose names start with {shown}, with their sectors. Open any to see its statements, ratios, peers and ownership."
        extra = nav + f"<h2>Companies starting with {shown}</h2><ul>" + "".join(
            f'<li><a href="/stocks/{_e(sym)}">{_e(name)} ({_e(sym)})</a>' + (f" · {_e(sec)}" if sec else "") + "</li>" for sym, name, sec in rows) + "</ul>"
        lead, used = "", ()
        h1, paras, trail = f"Indian companies starting with {shown}", [f"{len(rows)} listed Indian companies start with {shown}. Each links to its FinLit report: financial statements, ratios, growth, peers, ownership and filings.", SITE_NOTE], [("Companies", "/companies"), (shown, f"/companies/{letter}")]
        path = f"companies/{letter}"
    ld = [_crumbs(base, trail), {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, bool(total) and (letter is None or bool(groups.get(letter))), ld), _body(h1, paras, NAV, path, extra, lead=lead, lead_links=used), "index" if (letter is None or groups.get(letter)) else "noindex", title)


def _pct(v: Any) -> str:
    """"7.50%", "−3.20%": a negative figure carries the minus sign, never a hyphen (task #660 K)."""
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v:
        return ""
    return "0.00%" if round(v, 2) == 0 else f"{v:.2f}%".replace("-", "−")


# Task #665 (part 6): the fund page's own words. Every sentence is one stored figure of THIS scheme with its date and source, in the words the visitor's page
# uses (lib/mf.ts noReturnsText, aumText, terText; FundTable's fund size source). Never a SIP or XIRR figure (task #530: XIRR only on the MF portfolio),
# never a score, a rank or a verdict.
FUND_RETURNS = (("1 month", "r1m"), ("6 months", "r6m"), ("1 year", "r1y"), ("3 years a year", "r3y"), ("5 years a year", "r5y"))
FUND_HELD = ("r1y", "r3y", "r5y")       # the returns the nightly fund check can hold back (fundcheck.held, mf.held_returns)
NO_RETURNS = {"stopped": "This scheme has stopped publishing NAVs.",
              "idcw": "Returns are not worked out for IDCW (payout) options: each payout lowers the NAV. See the Growth option of the same fund.",
              "unstated": "Neither AMFI's NAV file nor its scheme master states a Growth option for this scheme, so NAV-to-NAV returns could miss payouts.",
              "no_history": "NAV history for this scheme is not loaded yet.",
              "short": "Not enough NAV history yet."}
SCHEME_TYPES = {"Open Ended": "an open-ended scheme", "Close Ended": "a close-ended scheme", "Closed Ended": "a close-ended scheme", "Interval Fund": "an interval scheme"}
# The glossary entry of the scheme's SEBI category, by the words of AMFI's category (first match wins; a category with none links no entry).
FUND_CATEGORY_TERMS = ((r"\bELSS\b", "elss-equity-linked-savings-scheme"), (r"\bIndex Funds?\b", "index-fund"), (r"Fund of Funds", "fund-of-funds-fof"),
                       (r"\bArbitrage\b", "arbitrage-fund"), (r"Sectoral|Thematic", "sectoral-and-thematic-funds"),
                       (r"\bLiquid\b|Money Market|\bOvernight\b", "liquid-fund-and-money-market-fund"), (r"Large Cap|Mid Cap|Small Cap", "large-cap-mid-cap-and-small-cap"),
                       (r"Solution Oriented|Retirement|Children", "solution-oriented-fund"), (r"\bHybrid\b", "hybrid-fund"), (r"\bDebt\b|\bIncome\b", "debt-fund"))


def _no_returns(row: Dict[str, Any]) -> Optional[str]:
    """mf.why_no_returns on a row that may lack a column (the stored copy of an older page): why the scheme shows no returns at all, else None."""
    if row.get("r1y") is not None or row.get("r5y") is not None:
        return None
    if not row.get("active"):
        return "stopped"
    oc = row.get("option_class")
    if oc == "IDCW":
        return "idcw"
    if oc != "Growth":
        return "unstated"
    return "no_history" if not row.get("has_hist") else "short"


def _fund_held(row: Dict[str, Any]) -> List[str]:
    from .fundcheck import held
    return held(row, row.get("metrics_date"), FUND_HELD) if row.get("ret_hold") else []


def _crore(v: float) -> str:
    """Fund size in rupees crore, as the fund pages write it (lib/mf.ts aumText): "1,47,064", "45.30"."""
    return inr(v, 0 if v >= 100 else 2)


def _month_text(d: Any) -> str:
    return f"{MONTHS[d.month - 1]} {d.year}" if isinstance(d, date) else ""


def fund_facts(code: int, row: Dict[str, Any]) -> Tuple[List[str], str, Tuple[str, ...]]:
    """(sentences, own HTML with links, the addresses it links) for /funds/<code>: what the stored row holds about this scheme, each figure with its date."""
    name, amc, cat = row["name"], row["amc"], row["category"]
    plan = " ".join(x for x in (row.get("plan") if row.get("plan") != "Unspecified" else "", row.get("option_class") if row.get("option_class") != "Other" else "") if x)
    nav, nav_day = row.get("nav"), row.get("nav_date")
    short = cat.split(" - ")[-1]
    out = [f"{name} is {'an' if short[:1].lower() in 'aeiou' else 'a'} {short} scheme from {amc}" + (f" ({plan} plan)." if plan else ".")]
    kind = SCHEME_TYPES.get(str(row.get("scheme_type") or ""), f"a scheme of type {row['scheme_type']}" if row.get("scheme_type") else "a scheme")
    out.append(f"AMFI lists it as {kind} in the category {cat}" + (f", ISIN {row['isin']}" if row.get("isin") else "") + f", scheme code {code}.")
    out.append(Heading("NAV"))
    if nav and nav_day:
        out.append(f"Latest NAV Rs {nav:,.4f} on {day_text(nav_day)}.")
        prev, prev_day = _num(row.get("prev_nav")), row.get("prev_date")
        if prev and prev > 0 and prev_day:
            ch = (nav / prev - 1) * 100
            move = "unchanged" if round(ch, 2) == 0 else f"{'up' if ch > 0 else 'down'} {abs(ch):.2f}%"
            out.append(f"That is {move} from Rs {prev:,.4f} on {day_text(prev_day)}, the NAV before it.")
    else:
        out.append("The latest NAV is not available yet.")
    if isinstance(row.get("hist_from"), date):
        out.append(f"The daily NAV history FinLit stores for this scheme starts on {day_text(row['hist_from'])}.")
    out.append(Heading("Past returns"))
    why = _no_returns(row)          # before held returns are left out: a held figure is not "no history"
    held = _fund_held(row)
    rets = [f"{lbl} {_pct(row.get(k))}" for lbl, k in FUND_RETURNS if k not in held and _pct(row.get(k))]
    if rets:
        when = f" to {day_text(row['metrics_date'])}" if isinstance(row.get("metrics_date"), date) else ""
        out.append(f"Past returns on the stored NAV history{when}: " + "; ".join(rets) + ". Past returns do not describe what a fund will do next.")
    if held:
        lbl = " and ".join(dict((k, l) for l, k in FUND_RETURNS)[k] for k in held)
        many = len(held) > 1
        out.append(f"The {lbl} return{'s are' if many else ' is'} not shown: worked out again from the stored NAVs, {'they' if many else 'it'} did not match, "
                   f"so the nightly fund check is looking at {'them' if many else 'it'}.")
    if why:
        first = f" The first NAV on file is dated {day_text(row['hist_from'])}." if why == "short" and isinstance(row.get("hist_from"), date) else ""
        out.append(NO_RETURNS[why] + first)
    out.append(Heading("Ups and downs"))
    vols = [f"{_pct(row.get(k))} over {n}" for k, n in (("vol1y", "1 year"), ("vol3y", "3 years")) if _pct(row.get(k))]
    if vols:
        out.append("Volatility, the yearly spread of daily NAV changes: " + " and ".join(vols) + ".")
    if _pct(row.get("mdd")):
        since = f" since {day_text(row['hist_from'])}" if isinstance(row.get("hist_from"), date) else ""
        out.append(f"Largest fall from a NAV high to a later low{since}: {_pct(row.get('mdd'))}.")
    if _pct(row.get("mdd3y_m")):
        out.append(f"Largest fall between month-end NAVs over the last 3 years: {_pct(row.get('mdd3y_m'))}.")
    out.append(Heading("Fund size and expense ratio"))
    aum = _num(row.get("aum_lakh"))
    if aum is not None and aum >= 0:
        asof = row.get("aum_asof")
        src = (f"net assets at the end of {_month_text(asof)}, all plans together (fund house's portfolio file)" if row.get("aum_kind") == "m" and isinstance(asof, date)
               else f"the average for the quarter to {day_text(asof)}, all plans together (AMFI)" if isinstance(asof, date) else "all plans together")
        out.append(f"Fund size Rs {_crore(aum / 100)} crore, {src}.")
    else:
        out.append("Fund size is not in the AMFI or fund-house files loaded.")
    ter = _num(row.get("ter"))
    if ter is not None:
        out.append(f"Expense ratio {ter:.2f}% a year" + (f" as of {day_text(row['ter_date'])}" if isinstance(row.get("ter_date"), date) else "") + ", from AMFI's TER data.")
    else:
        out.append("Expense ratio not in AMFI's latest TER file.")
    own, used = "", []
    g = row.get("growth")
    if why == "idcw" and g and g.get("code"):
        gr = [f"{lbl} {_pct(g.get(k))}" for lbl, k in (("1 year", "r1y"), ("3 years a year", "r3y"), ("5 years a year", "r5y")) if _pct(g.get(k))]
        if gr:
            u = f"/funds/{int(g['code'])}"
            own += (f'<p>The <a href="{_e(u)}">Growth option of the same fund and plan</a> (scheme code {int(g["code"])}) returned, before payouts: '
                    + _e("; ".join(gr)) + ".</p>")
            used.append(u)
    kin = [k for k in row.get("kin") or [] if k.get("code") and k.get("plan")][:6]
    if kin:
        items = []
        for k in kin:
            u = f"/funds/{int(k['code'])}"
            what = ", ".join(x for x in (f"{k['plan']} plan" if k["plan"] != "Unspecified" else "", k.get("option_label") or "") if x) or f"scheme code {int(k['code'])}"
            navk = f" (NAV Rs {k['nav']:,.4f} on {day_text(k['nav_date'])})" if _num(k.get("nav")) and isinstance(k.get("nav_date"), date) else ""
            items.append(f'<a href="{_e(u)}">{_e(what)}</a>{_e(navk)}')
            used.append(u)
        own += "<p>Other plans and options of the same fund on FinLit: " + "; ".join(items) + ".</p>"
    terms = _fund_terms(row, bool(rets), bool(vols))
    if terms:
        own += "<p>Terms on this page, explained in the FinLit glossary: " + ", ".join(_term_link(t, TERMS[t]["term"]) for t in terms) + ".</p>"
        used += [f"/glossary/{t}" for t in terms]
    return _parts(out), own, tuple(used)


def _fund_terms(row: Dict[str, Any], rets: bool, vols: bool) -> List[str]:
    """The glossary entries for the words the fund page uses, in the order they come; only entries the glossary has."""
    cat = str(row.get("category") or "")
    want = ["mutual-fund", next((t for rx, t in FUND_CATEGORY_TERMS if re.search(rx, cat, re.I)), ""), "fund-category-sebi-scheme-category", "fund-house-amc",
            {"Direct": "direct-plan", "Regular": "regular-plan"}.get(str(row.get("plan")), ""),
            {"Growth": "growth-option", "IDCW": "idcw-income-distribution-cum-capital-withdrawal"}.get(str(row.get("option_class")), ""),
            "amfi", "open-ended-and-closed-ended-funds" if row.get("scheme_type") else "", "isin" if row.get("isin") else "", "net-asset-value-nav",
            "absolute-return" if rets else "", "cagr-compound-annual-growth-rate" if rets and (row.get("r3y") is not None or row.get("r5y") is not None) else "",
            "volatility" if vols else "", "drawdown" if row.get("mdd") is not None or row.get("mdd3y_m") is not None else "",
            "assets-under-management-aum" if row.get("aum_lakh") is not None else "", "expense-ratio" if row.get("ter") is not None else ""]
    return list(dict.fromkeys(t for t in want if t and t in TERMS))


# What AMFI's scheme names carry in brackets that is not the fund's name: a former name, or a note on segregated portfolios
_FUND_ASIDE = re.compile(r"erstwhile|former|known? as|earlier|previous|segregated portfolio", re.I)


def fund_short_name(name: str) -> str:
    """The scheme's name for a search title: without "(erstwhile ...)", "(formerly ...)" and the notes on segregated portfolios. The page itself says the
    whole name. A bracket AMFI never closes ("(Formerly Union Tax Saver (ELSS) Fund") runs to the end; every other bracket is part of the name."""
    out, i = "", 0
    while i < len(name):
        if name[i] == "(":
            depth, j = 0, i
            while j < len(name):
                depth += (name[j] == "(") - (name[j] == ")")
                j += 1
                if depth == 0:
                    break
            if _FUND_ASIDE.search(name[i:j]):
                i = j
                continue
        out += name[i]
        i += 1
    return " ".join(out.split()).rstrip(" -,&") or name


def fund_title(code: int, row: Dict[str, Any]) -> str:
    """A fund's search title: always the whole name, so no two funds share one (26 Dec 2026: cut at 46 characters, 53 funds of the sitemap shared 23 titles,
    and others ended in "(erstwhile" or "Fund of"). The words after the name give way first; a few very long names make a title over 70 characters.
    `twins`: other active schemes AMFI lists under the very same name, plan and kind of option; then the scheme code tells them apart."""
    name = fund_short_name(row["name"]) + (f" ({code})" if row.get("twins") else "")
    fof = re.sub(r"\bFund of Funds?\b", "FoF", name, flags=re.I)
    for t in (f"{name} NAV, Returns and Details | {BRAND}", f"{name} NAV and Returns | {BRAND}", f"{name} NAV | {BRAND}", f"{fof} NAV and Returns | {BRAND}", f"{fof} NAV | {BRAND}"):
        if len(t) <= 70:
            return t
    return f"{fof} | {BRAND}"


def render_fund(base: str, code: int, row: Dict[str, Any]) -> Rendered:
    """One mutual fund plan: its name, AMC, category and the latest NAV and returns the stored data holds. Only an active scheme is offered to search engines.
    Task #542 (item 14): an ETF has one page, /etfs/<symbol>; its AMFI scheme code (/funds/<code>) moves there for good.
    Task #665 (part 6): the page's own words (fund_facts) say every stored figure of the scheme, so the page is more than the site's shared links."""
    if row.get("etf"):
        return moved(f"/etfs/{quote(str(row['etf']), safe='')}")
    name, amc, cat = row["name"], row["amc"], row["category"]
    title = fund_title(code, row)
    nav = row.get("nav")
    nav_txt = f"Latest NAV Rs {nav:,.4f} on {day_text(row['nav_date'])}." if nav and row.get("nav_date") else "The latest NAV is not available yet."
    desc = f"{name}: {cat} from {amc}. {nav_txt} Returns, risk and holdings described from public data. Information only, not investment advice."
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0] + "..."
    facts, own, used = fund_facts(code, row)
    house = row.get("house")            # task #921 (PR D): {slug, name} of its fund house's page, when the house has one
    ld = [_crumbs(base, [("Mutual funds", "/funds")] + ([(house["name"], f"/funds/house/{house['slug']}")] if house else []) + [(name, f"/funds/{code}")]),
          {"@context": "https://schema.org", "@type": "InvestmentFund", "name": name, "url": f"{base}/funds/{code}", "description": desc, "provider": {"@type": "Organization", "name": amc}}]
    ok = bool(row.get("active"))
    card = share_pictures.fund(code, row, " ".join(x for x in (row.get("plan"), row.get("option_class")) if x and x not in ("Unspecified", "Other")))
    return Rendered(200, _head(base, f"funds/{code}", title, desc, ok, ld, "article", share_pictures.address(card)),
                    _body(name, facts, NAV, f"funds/{code}", lead=own + f"<p>{_e(MF_NOTE)}</p>", lead_links=used), "index" if ok else "noindex", title, card=card)


def render_fund_house(base: str, h: Dict[str, Any]) -> Rendered:
    """/funds/house/<slug> (task #921, fundhouses.held): one fund house and its Direct plan Growth funds by type, A to Z, each a link. Names only."""
    name, n, path = h["name"], h["count"], f"funds/house/{h['slug']}"
    kinds = _and([f"{len(g['funds'])} {g['label'].lower() if g['label'] != 'Others' else 'other'}" for g in h["groups"]])
    funds = "fund" if n == 1 else "funds"
    title = _title(f"{name}: All {n} Direct Plan Funds | {BRAND}", f"{name} Funds | {BRAND}")
    first = f"{name} has {n} {funds} on FinLit in the Direct plan with the Growth option: {kinds}."
    desc = _fit(first, "Open any for its NAV, returns, risk and cost.", "Information only.")
    lead = "".join(f"<h2>{_e(g['label'])} ({len(g['funds'])})</h2><ul>" + "".join(
        f'<li><a href="/funds/{f["code"]}">{_e(f["name"])}</a> · {_e(f["category"])}</li>' for f in g["funds"]) + "</ul>" for g in h["groups"])
    paras = [first, "Each name opens the fund's page: its NAV, past returns, risk, size and expense ratio, each with its date. The Regular plan and the payout options are linked from there.",
             "The list is A to Z within each type, not a ranking."]
    ld = [_crumbs(base, [("Mutual funds", "/funds"), (name, "/" + path)]),
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, True, ld), _body(f"{name}: all funds", paras, NAV, path, lead=lead + f"<p>{_e(MF_NOTE)}</p>"), "index", title)


# ---------------------------------------------------------------------------------------------------------------- company pages (search growth, Phase 1)
# The crawler HTML of /stocks/SYMBOL carries the company's real stored figures, the same ones the report shows a visitor who is not signed in (the summary, financials,
# ownership, peers and events sections of its stored snapshot), each with its date and source. Never a plan-gated score, never a rating, never advice.

_LTD = re.compile(r"\s+(?:ltd\.?|limited)$", re.I)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# the glossary entry each figure links to (search growth: company pages link the terms they use)
METRIC_TERMS = {"pe": "price-to-earnings-ratio-p-e", "pb": "price-to-book-ratio-p-b", "roe": "return-on-equity-roe", "roce": "return-on-capital-employed-roce",
                "debt_to_equity": "debt-to-equity-ratio-d-e", "dividend_yield": "dividend-yield", "market_cap": "market-capitalisation-market-cap",
                "operating_margin": "operating-margin-opm", "ev_ebitda": "enterprise-value-to-ebitda-ev-ebitda", "dividend_payout": "dividend-payout-ratio",
                "sales_cagr": "cagr-compound-annual-growth-rate", "profit_cagr": "cagr-compound-annual-growth-rate"}
METRIC_ORDER = ("market_cap", "pe", "pb", "roe", "roce", "debt_to_equity", "dividend_yield", "operating_margin", "ev_ebitda", "dividend_payout", "sales_cagr", "profit_cagr")
METRIC_NAMES = {"market_cap": "Market capitalisation", "pe": "Price to earnings (P/E)", "pb": "Price to book (P/B)", "roe": "Return on equity (ROE)", "roce": "Return on capital employed (ROCE)",
                "debt_to_equity": "Debt to equity", "dividend_yield": "Dividend yield", "operating_margin": "Operating margin", "ev_ebitda": "EV / EBITDA",
                "dividend_payout": "Dividend payout", "sales_cagr": "Sales growth a year (CAGR)", "profit_cagr": "Profit growth a year (CAGR)"}
OWNERS = (("promoters", "promoters"), ("fii", "foreign institutions (FII/FPI)"), ("dii", "domestic institutions (DII)"), ("public", "the public"), ("government", "the government"))
OWNER_TERMS = {"promoters": "promoter", "fii": "foreign-institutional-investors-fii-fpi", "dii": "domestic-institutional-investors-dii"}


def possessive(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def short_name(name: str) -> str:
    """"Tata Consultancy Services Ltd" -> "Tata Consultancy Services": how people search for a company."""
    return _LTD.sub("", name.strip()) or name.strip()


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f and abs(f) != float("inf") else None


def inr(v: float, dec: int = 0) -> str:
    """Indian digit grouping: 935981.13 -> "9,35,981"; 2572.5 with dec=2 -> "2,572.50"."""
    neg, v = v < 0, abs(v)
    whole, frac = f"{v:.{dec}f}".split(".") if dec else (f"{v:.0f}", "")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    out = ",".join(groups + [tail]) if groups else tail
    return ("-" if neg else "") + out + (f".{frac}" if frac else "")


def _day(iso: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return None


def say_day(d: Optional[date]) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}" if d else ""


def _metric_value(key: str, v: float) -> str:
    if key == "market_cap":
        return f"₹{inr(v)} crore"
    if key in ("pe", "pb", "ev_ebitda", "debt_to_equity"):
        return f"{v:.2f}"
    return f"{v:.2f}%"


def _period(p: Any) -> str:
    p = str(p or "")
    return {"TTM": "last twelve months", "Today": "today", "5Y": "over 5 years"}.get(p, p[6:] if p.startswith("As of ") else p)


def company_facts(sections: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The compact facts the company page needs, from the stored snapshot's sections (each the exact JSON the report reads). None when the summary is missing.
    Only figures that are there are kept; a missing one is left out, never guessed."""
    s = sections.get("summary")
    if not isinstance(s, dict):
        return None
    meta, prof, quote_ = s.get("meta") or {}, s.get("profile") or {}, s.get("quote") or {}
    dq = s.get("dataQuality") or {}
    out: Dict[str, Any] = {**({"capNote": prof["marketCapNote"]} if prof.get("marketCapNote") else {}), "legal": prof.get("name"), "nse": prof.get("nse"), "bse": prof.get("bse"), "isin": meta.get("isin"), "industry": prof.get("industry"),
                           "basic": prof.get("subIndustry") or prof.get("sector"), "macro": prof.get("macroSector"), "website": prof.get("website"),
                           "statement": meta.get("statement") or dq.get("statement"), "built": str(meta.get("generatedAt") or "")[:10] or None,
                           "priceAsOf": dq.get("priceAsOf"), "fundamentalsAsOf": dq.get("fundamentalsAsOf"), "isBank": bool(dq.get("isBank"))}
    price = _num(quote_.get("price"))
    if price and price > 0:
        out["price"], out["priceDay"] = price, str(quote_.get("asOf") or dq.get("priceAsOf") or "")[:10] or None
    for k in ("high52", "low52"):
        if _num(quote_.get(k)):
            out[k] = _num(quote_.get(k))
    metrics = {}
    for m in s.get("keyMetrics") or []:
        if isinstance(m, dict) and m.get("key") in METRIC_NAMES and _num(m.get("value")) is not None:
            metrics[m["key"]] = {"v": _num(m["value"]), "p": m.get("period")}
    out["metrics"] = metrics
    fin = sections.get("financials") or {}
    fin = no_sales_section(fin) if isinstance(fin, dict) else {}     # tasks #940 and #944: the crawler page reads the stored bytes
    q = (fin.get("quarterly") or {}).get("pl") or {}
    per, rows = q.get("periods") or [], q.get("rows") or {}
    if len(per) >= 5:
        def pair(key: str) -> Optional[List[Optional[float]]]:
            vals = rows.get(key) or []
            return [_num(vals[-1]), _num(vals[-5])] if len(vals) == len(per) else None
        out["quarter"] = {"now": per[-1], "before": per[-5], "revenue": pair("revenue"), "profit": pair("net_profit")}
        e = unsold_of(q).get(str(per[-1]))
        if e:   # tasks #940 and #944: said plainly, never other income or total income as revenue
            out["quarter"]["noSales"] = {"income": _num(e.get("totalIncome")), **({"only": True} if e.get("rule") == TOTAL_ONLY else {})}
    y = ((fin.get("yearly") or {}).get("pl") or {}) if isinstance(fin, dict) else {}
    yp, yr = y.get("periods") or [], y.get("rows") or {}
    if len(yp) >= 6:
        def span(key: str) -> Optional[List[Optional[float]]]:
            vals = yr.get(key) or []
            return [_num(vals[-6]), _num(vals[-1])] if len(vals) == len(yp) else None
        out["years"] = {"from": yp[-6], "to": yp[-1], "revenue": span("revenue"), "profit": span("net_profit")}
        none = {k: {"income": _num(e.get("totalIncome")), **({"only": True} if e.get("rule") == TOTAL_ONLY else {})}
                for k, e in unsold_of(y).items() if k in (yp[-6], yp[-1])}
        if none:   # task #940
            out["years"]["noSales"] = none
    own = sections.get("ownership") or {}
    ser = own.get("series") or {} if isinstance(own, dict) else {}
    if ser and own.get("asOf"):
        per_o = own.get("periods") or []
        back = per_o.index(own["comparedWith"]) - len(per_o) if own.get("comparedWith") in per_o else None
        mix = {}
        for k, _ in OWNERS:
            vals = ser.get(k) or []
            if vals and _num(vals[-1]) is not None:
                mix[k] = [_num(vals[-1]), _num(vals[back]) if back is not None and len(vals) == len(per_o) else None]
        if mix:
            out["owners"] = {"asOf": own["asOf"], "comparedWith": own.get("comparedWith") if back is not None else None, "mix": mix}
    peers = sections.get("peers") or {}
    out["peers"] = [{"symbol": p["symbol"], "name": p.get("name") or p["symbol"]} for p in (peers.get("items") or []) if isinstance(p, dict) and SYMBOL.match(str(p.get("symbol", "")))][:5]
    ev = sections.get("events") or {}
    div = ev.get("dividendsByFY") or {} if isinstance(ev, dict) else {}
    if div.get("endedFY") in (div.get("periods") or []):
        dps = _num((div.get("dps") or [None] * 99)[div["periods"].index(div["endedFY"])]) if len(div.get("dps") or []) == len(div["periods"]) else None
        if dps is not None:
            out["dividend"] = {"fy": div["endedFY"], "dps": dps}
    return out


def _growth(now: Optional[float], before: Optional[float]) -> Optional[float]:
    return (now - before) / abs(before) * 100 if now is not None and before not in (None, 0) else None


def _change(word: str, now: float, before: Optional[float]) -> str:
    g = _growth(now, before) if not (word == "revenue" and (now <= 0 or (before or 0) <= 0)) else None   # tasks #789, #940
    if g is None or before is None:
        return f"{word} was ₹{inr(now)} crore"
    return f"{word} was ₹{inr(now)} crore, {'up' if g >= 0 else 'down'} {abs(g):.1f}% from ₹{inr(before)} crore"


def _no_sales(e: Dict[str, Any]) -> str:
    """Task #940: a period without revenue from operations, with its total income: "no revenue from operations; its total income was ₹96 crore"."""
    if e.get("only"):   # task #944: its revenue is not known, which is not "none"
        return f"a total income of ₹{inr(e.get('income') or 0, 2)} crore (its source gives total income only, so revenue from operations is not known)"
    return "no revenue from operations" + (f"; its total income was ₹{inr(e['income'], 2)} crore" if e.get("income") else "")


def _term_link(tid: Optional[str], text: str) -> str:
    return f'<a href="/glossary/{_e(tid)}">{_e(text)}</a>' if tid and tid in TERMS else _e(text)


def company_answers(name: str, f: Dict[str, Any]) -> Dict[str, Any]:
    """Task #663 (Phase 1 part 2): the answer-first reading and the questions people ask, in the words the crawler page uses, so the React report
    (GET /api/stocks/{symbol}/answers) and the crawler HTML say the same thing. Numbers only, each dated; never advice. Empty lists when the figures
    are not there."""
    m, short = f.get("metrics") or {}, short_name(name)
    of = possessive(short)
    asof = say_day(_day(f.get("priceAsOf")))
    basis = "consolidated" if f.get("statement") == "consolidated" else "standalone"
    fy = f.get("fundamentalsAsOf") or ""
    ratios_day = say_day(_day(f.get("ratiosAsOf")))
    parts = []
    if "debt_to_equity" in m and not f.get("isBank"):
        parts.append(f"a debt to equity ratio of {m['debt_to_equity']['v']:.2f}")
    if "roce" in m:
        parts.append(f"a return on capital employed of {m['roce']['v']:.1f}%")
    elif "roe" in m:
        parts.append(f"a return on equity of {m['roe']['v']:.1f}%")
    if "operating_margin" in m:
        parts.append(f"an operating margin of {m['operating_margin']['v']:.1f}%")
    answer = []
    if parts:
        # task #663: figures from the score row (seofacts.from_score) say the day they were worked out: the row does not name each ratio's period
        said = f"In FinLit's figures of {ratios_day}, {short} had " if ratios_day else f"Over the last twelve months {short} reported "
        answer.append(said + (", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else parts[0]) + f" ({basis} figures to {fy}).".replace(" to )", ")"))
    if "sales_cagr" in m and "profit_cagr" in m:
        answer.append(f"Over five years its sales grew {m['sales_cagr']['v']:.1f}% a year and its net profit {m['profit_cagr']['v']:.1f}% a year.")
    if answer:
        answer.append("Each figure is worked out from its filings; the report shows the working.")
    od = f.get("owners") or {}
    nxt = say_day(_day(f.get("nextResults")))
    qa = []
    if "debt_to_equity" in m and not f.get("isBank"):
        de = m["debt_to_equity"]["v"]
        qa.append((f"Is {short} debt free?", f"{of} debt to equity ratio was {de:.2f} " + (f"in FinLit's figures of {ratios_day}" if ratios_day else "over the last twelve months") + ": " + ("its borrowings were nil or close to nil against shareholders' equity." if de < 0.005 else f"its borrowings were {de:.2f} times shareholders' equity.")))
    if "dividend_yield" in m:
        dv = f.get("dividend") or {}
        tail = f" For {dv['fy']} it declared ₹{dv['dps']:.2f} per share in dividends." if dv else ""
        qa.append((f"What is {of} dividend yield?", f"{of} dividend yield was {m['dividend_yield']['v']:.2f}% over the last twelve months, at the {ratios_day or asof} share price.{tail}"))
    if "pe" in m:
        qa.append((f"What is {of} P/E ratio?", f"{of} price to earnings ratio was {m['pe']['v']:.2f} {'on the earnings of the last twelve months' if m['pe']['p'] == 'TTM' else 'as of ' + _period(m['pe']['p'])}: the share price was {m['pe']['v']:.2f} times its earnings per share."))
    if "market_cap" in m:
        cap_day = say_day(_day(f.get("priceDay"))) if m["market_cap"]["p"] == "Today" else ""   # task #631 DC1: the day of the price it is worked out from
        qa.append((f"What is {of} market capitalisation?", f"{of} market capitalisation was ₹{inr(m['market_cap']['v'])} crore" + (f" on {cap_day}" if cap_day else "")
                   + (f". {f['capNote']}" if f.get("capNote") else ", the share price times the number of shares.")))
    if nxt:
        qa.append((f"When are {of} next results?", f"{short} has announced a board meeting for its results on {nxt}, as listed in FinLit's results calendar."))
    if od.get("mix", {}).get("promoters"):
        qa.append((f"How much of {short} do its promoters own?", f"Promoters held {od['mix']['promoters'][0]:.2f}% of {short} in the shareholding pattern for {od['asOf']}."))
    return {"heading": f"How healthy is {short} financially?", "answer": answer, "questionsHeading": f"Questions about {short}",
            "questions": [{"q": q, "a": a} for q, a in qa]}


def _company_lead(name: str, sym: str, f: Dict[str, Any], group: Optional[Dict[str, str]]) -> Tuple[str, List[str], List[str]]:
    """The company's own content: the answer-first reading, key figures, latest quarter, five years, owners, questions, peers and sector. Returns the HTML, the plain
    sentences used for the description, and the addresses it links (so the shared blocks do not repeat them)."""
    m, short, links = f.get("metrics") or {}, short_name(name), []
    of = possessive(short)
    asof = say_day(_day(f.get("priceAsOf")))
    basis = "consolidated" if f.get("statement") == "consolidated" else "standalone"
    h: List[str] = []

    # 1. the answer first: what the figures say about its finances, in numbers only (the same words the report shows: company_answers)
    said = company_answers(name, f)
    answer = said["answer"]
    if answer:
        h.append(f"<h2>{_e(said['heading'])}</h2><p>{_e(' '.join(answer))}</p>")

    # 2. key figures, each with its period and the glossary entry that explains it
    rows = []
    if f.get("price"):
        day = say_day(_day(f.get("priceDay"))) or asof
        rows.append(f"<tr><th scope=\"row\">Share price</th><td>₹{inr(f['price'], 2)}</td><td>{_e(day)}</td></tr>")
    if f.get("high52") and f.get("low52"):
        rows.append(f"<tr><th scope=\"row\">52-week range</th><td>₹{inr(f['low52'], 2)} to ₹{inr(f['high52'], 2)}</td><td>last 52 weeks</td></tr>")
    links_seen: set = set()
    for k in METRIC_ORDER:
        if k in m and not (k == "debt_to_equity" and f.get("isBank")):
            tid = METRIC_TERMS.get(k)
            if tid in links_seen:
                tid = None                     # sales and profit growth share the CAGR entry: linked once
            if tid and tid in TERMS:
                links.append(f"/glossary/{tid}")
                links_seen.add(tid)
            per = (say_day(_day(f.get("priceDay"))) or _period(m[k]["p"])) if m[k]["p"] == "Today" else _period(m[k]["p"])   # task #631 DC1: "Today" names the quote's day
            rows.append(f"<tr><th scope=\"row\">{_term_link(tid, METRIC_NAMES[k])}</th><td>{_e(_metric_value(k, m[k]['v']))}</td><td>{_e(per)}</td></tr>")
    if rows:
        h.append(f"<h2>{_e(short)} key figures</h2><table><thead><tr><th scope=\"col\">Figure</th><th scope=\"col\">Value</th><th scope=\"col\">Period</th></tr></thead><tbody>{''.join(rows)}</tbody></table>")

    # 3. the latest quarter against the same quarter a year before
    qd = f.get("quarter") or {}
    qs = []
    if qd.get("noSales"):
        qs.append(f"it had {_no_sales(qd['noSales'])}")
    elif (qd.get("revenue") or [None])[0] is not None:
        qs.append(_change("revenue", qd["revenue"][0], qd["revenue"][1]))
    if (qd.get("profit") or [None])[0] is not None:
        qs.append(_change("net profit", qd["profit"][0], qd["profit"][1]))
    nxt = say_day(_day(f.get("nextResults")))   # task #663: the next board meeting for results, from FinLit's results calendar (web.with_next_results)
    nxt_line = f'{_e(short)} has announced a board meeting for its next results on {_e(nxt)}, as listed in FinLit\'s <a href="/results">results calendar</a>.' if nxt else ""
    if nxt:
        links.append("/results")
    if qs or nxt:
        line = ("In the quarter to " + str(qd["now"]) + ", " + " and ".join(qs) + (" a year earlier (" + str(qd["before"]) + ")" if qd.get("before") and " from ₹" in qs[-1] else "") + ". These are " + basis + " figures from its quarterly filings.") if qs else ""
        h.append(f"<h2>{_e(short)} latest quarterly results</h2>" + (f"<p>{_e(line)}</p>" if line else "") + (f"<p>{nxt_line}</p>" if nxt_line else ""))

    # 4. five years in sentences
    yd = f.get("years") or {}
    ys = []
    for word, key in (("Revenue", "revenue"), ("Net profit", "profit")):
        a, b = (yd.get(key) or [None, None])
        none = yd.get("noSales") if key == "revenue" else None
        if none:   # task #940: a year without revenue from operations is said to have none, and gives no growth
            ys += [f"In {p} it had {_no_sales(none[p])}." if p in none else f"Revenue was ₹{inr(v)} crore in {p}."
                   for p, v in ((yd["from"], a), (yd["to"], b)) if p in none or v is not None]
            ys.append(f"A growth rate in revenue is {TOTAL_ONLY_RATIOS if any(e.get('only') for e in none.values()) else NO_SALES_RATIOS}.")
            continue
        if a is not None and b is not None:
            ys.append(f"{word} went from ₹{inr(a)} crore in {yd['from']} to ₹{inr(b)} crore in {yd['to']}.")
    if ys:
        h.append(f"<h2>{_e(short)} five-year growth</h2><p>{_e(' '.join(ys))}</p>")

    # 5. who owns it
    od = f.get("owners") or {}
    if od.get("mix"):
        bits = []
        for k, label in OWNERS:
            if k in od["mix"] and not (k == "government" and not od["mix"][k][0]):
                now, before = od["mix"][k]
                tid = OWNER_TERMS.get(k)
                if tid and tid in TERMS:
                    links.append(f"/glossary/{tid}")
                bits.append(f"{_term_link(tid, label)} {now:.2f}%" + (f" ({'up' if now > before else 'down' if now < before else 'unchanged'} from {before:.2f}%)" if before is not None and od.get("comparedWith") else ""))
        if "shareholding-pattern" in TERMS:
            links.append("/glossary/shareholding-pattern")
        than = f", compared with {_e(od['comparedWith'])}" if od.get("comparedWith") else ""
        h.append(f"<h2>Who owns {_e(short)}?</h2><p>In the {_term_link('shareholding-pattern', 'shareholding pattern')} for {_e(od['asOf'])}{than}: " + "; ".join(bits) + ".</p>")

    # 6. the questions people ask, each answered with a dated number (company_answers)
    qa = [(x["q"], x["a"]) for x in said["questions"]]
    if qa:
        h.append(f"<h2>Questions about {_e(short)}</h2>" + "".join(f"<h3>{_e(qn)}</h3><p>{_e(an)}</p>" for qn, an in qa))

    # 7. peers and the industry group
    peer_li = [f'<li><a href="/stocks/{_e(p["symbol"])}">{_e(p["name"])} ({_e(p["symbol"])})</a></li>' for p in f.get("peers") or [] if p["symbol"] != sym]
    links += [f"/stocks/{p['symbol']}" for p in f.get("peers") or []]
    grp = ""
    if group and group.get("slug"):
        links.append(f"/sectors/{group['slug']}")
        grp = f'<p>{_e(short)} is in the <a href="/sectors/{_e(group["slug"])}">{_e(group.get("name") or group["slug"])} industry group</a> on Sector Pulse, which tracks how its shares are moving together.</p>'
    if peer_li or grp:
        h.append(f"<h2>{_e(short)} peers</h2>" + (f"<p>Companies in the same line of business:</p><ul>{''.join(peer_li)}</ul>" if peer_li else "") + grp)

    # 8. where the figures come from
    built = say_day(_day(f.get("built")))
    src = (f"Figures are from {of} {basis} filings with the stock exchanges (NSE and BSE) and exchange prices" + (f" to {asof}" if asof else "")
           + (f", in the FinLit report built on {built}" if built else "") + ". A figure the filings do not give is left out, never estimated.")
    h.append(f"<h2>Sources</h2><p>{_e(src)}</p><p>{_e(DISCLAIMER)}</p>")
    return "".join(h), answer, links


# Task #684: Bing flagged /stocks/TCS (160 characters) "Meta Description too long or too short" on 13 Dec 2026 (prompt P2); its range is about
# 25 to 160. Company descriptions now stay at 155 or fewer, with room for a longer market cap.
DESC_MAX_COMPANY = 155


def _codes(sym: str, held: Dict[str, Any]) -> str:
    """ "NSE: RBLBANK, BSE: 540065", from the exchange codes held."""
    nse, bse = held.get("nse"), held.get("bse")
    return ", ".join(x for x in (f"NSE: {nse}" if nse else "", f"BSE: {bse}" if bse else "") if x) or (f"BSE: {sym}" if sym.isdigit() else f"NSE: {sym}")


def _company_known(name: str, sym: str, held: Dict[str, Any], missing: str) -> Tuple[str, str, List[str]]:
    """(first paragraph, own HTML, the addresses it links) of a company without a report (task #948, seofacts.known): never a figure."""
    short, basic, links = short_name(name), held.get("basic") or held.get("industry"), []      # type: str, Any, List[str]
    levels = [x for x in dict.fromkeys((held.get("macro"), held.get("sector"), held.get("industry"), held.get("basic"))) if x]
    intro = f"{held.get('legal') or name} ({_codes(sym, held)}) is a listed Indian company" + (f" in the {basic} industry" if basic else "") + f". No figures are shown for {short} yet: {missing} This is what FinLit holds of it."
    lead = "<h2>The company on the exchange</h2>"
    if levels:
        lead += f"<p>In the National Stock Exchange's classification it stands under {_e(' > '.join(levels))}.</p>"
    if held.get("isin"):
        lead += f"<p>The ISIN of its share is {_e(held['isin'])}.</p>"
    if held.get("listing"):
        x = held["listing"]
        links.append(f"/ipo/{int(x['id'])}")
        lead += f'<p>It was listed on {say_day(_day(x["day"]))}, after its <a href="{links[-1]}">{_e(x["name"])} IPO</a>.</p>'
    if held.get("filings"):
        def item(day: str, title: str, link: Any) -> str:
            text = _e(_clip(" ".join(str(title).split()), 200))
            return f"<li>{say_day(_day(day))}: " + (f'<a href="{_e(link)}" rel="nofollow noopener">{text}</a>' if str(link or "").startswith("https://") else text) + "</li>"
        lead += "<h2>Its latest exchange filings</h2><ul>" + "".join(item(*x) for x in held["filings"]) + "</ul>"
    if held.get("peers"):
        lead += f"<h2>Other companies in {_e(basic)}, A to Z</h2><ul>" + "".join(f'<li><a href="/stocks/{_e(s)}">{_e(short_name(n))} ({_e(s)})</a></li>' for s, n in held["peers"]) + "</ul>"
        links += [f"/stocks/{s}" for s, _ in held["peers"]]
    return intro, lead + "<p>From the exchanges' lists and the company's own filings; no figure is shown. Information only, not investment advice.</p>", links


def render_company(base: str, symbol: str, name: str, sector: Optional[str], facts: Optional[Dict[str, Any]] = None, group: Optional[Dict[str, str]] = None) -> Rendered:
    sym = symbol.upper()
    f = facts or {}
    missing = str(f.get("missing") or "")      # task #663: no figures at all, and why (seofacts.why_none)
    held: Dict[str, Any] = {}
    if missing:
        held, f = f.get("known") or {}, {}
    short = short_name(name)
    m = f.get("metrics") or {}
    # task #631 DC1: the figures are dated by the quote they come from (its own day); the report's build day was used first, so a price
    # refreshed on a later day read as the build day's
    price_day = _day(f.get("priceDay")) or _day(f.get("priceAsOf"))
    year = f" {price_day.year}" if price_day and m else ""
    title = f"{short} Share Price, Financials, Results & Analysis{year} | {BRAND}"
    for alt in (f"{short} Share Price, Financials & Results{year} | {BRAND}", f"{short} Share Price & Financials{year} | {BRAND}", f"{sym} Share Price & Financials{year} | {BRAND}"):
        if len(title) <= 70:
            break
        title = alt
    if len(title) > 70:
        title = f"{short[:40].rsplit(' ', 1)[0]} Share Price | {BRAND}"
    ind = f.get("basic") or f.get("industry") or sector
    where = f" in the {ind} industry" if ind else ""
    # task #758: a company listed only on BSE has a numeric code (539149), so its address code is a BSE code, never "NSE: 539149"
    own = f"NSE: {f['nse']}" if f.get("nse") else f"BSE: {sym}" if sym.isdigit() else f"NSE: {sym}"
    codes = ", ".join(dict.fromkeys(x for x in (own, f"BSE: {f['bse']}" if f.get("bse") else "") if x))
    nums = []
    if "market_cap" in m:
        nums.append(f"market cap ₹{inr(m['market_cap']['v'])} crore")
    if "pe" in m:
        nums.append(f"P/E {m['pe']['v']:.1f}")
    if "roce" in m:
        nums.append(f"ROCE {m['roce']['v']:.1f}%")
    elif "roe" in m:
        nums.append(f"ROE {m['roe']['v']:.1f}%")
    if "debt_to_equity" in m and not f.get("isBank"):
        nums.append(f"debt to equity {m['debt_to_equity']['v']:.2f}")
    if nums and f.get("ratiosAsOf"):
        # task #663: the score row's figures have two days (the listing's price, the day the ratios were worked out): each group names its own
        cap = nums[:1] if "market_cap" in m and m["market_cap"]["p"] == "Today" else []
        groups = [(cap, price_day), (nums[len(cap):], _day(f["ratiosAsOf"]))]
        while True:
            desc = f"{short} ({own}): " + ", ".join(", ".join(g) + f" ({say_day(d)})" for g, d in groups if g) + ". Key figures from its filings, each dated."
            if len(desc) <= DESC_MAX_COMPANY or not groups[1][0]:
                break
            groups[1][0].pop()
    elif nums:
        nse = own
        desc = f"{short} ({nse}): " + ", ".join(nums) + (f" ({say_day(price_day)})" if price_day else "") + ". Results, five-year growth, owners and peers, described from filings."
        while len(desc) > DESC_MAX_COMPANY and len(nums) > 1:   # the last figure goes first
            nums.pop()
            desc = f"{short} ({nse}): " + ", ".join(nums) + (f" ({say_day(price_day)})" if price_day else "") + ". Results, growth, owners and peers, described from filings."
    else:
        desc = f"{name} ({sym}){where}: financial statements, ratios, peers, ownership and a plain-English reading of its financial health. Information only, not investment advice."
    if held.get("basic"):       # no price and no results on it, so its title does not promise them
        title = _title(f"{short} ({sym}): Listing, Filings and Similar Companies | {BRAND}", f"{short}: Listing, Filings and Similar Companies | {BRAND}", f"{short}: Listing and Filings | {BRAND}")
        desc = _fit(f"{name} ({_codes(sym, held)}) is in NSE's {held['basic']} industry.", "Its listing, filings and similar companies.", "Figures are not shown yet; the page says why.")
    if len(desc) > DESC_MAX_COMPANY:
        desc = desc[:DESC_MAX_COMPANY - 3].rsplit(" ", 1)[0] + "..."
    corp: Dict[str, Any] = {"@type": "Corporation", "name": short, "legalName": f.get("legal") or name, "tickerSymbol": f"NSE:{f.get('nse') or sym}"}
    alt_names = [x for x in dict.fromkeys((name, f.get("legal"), sym, *(f.get("formerly") or ()))) if x and x != short]
    if alt_names:
        corp["alternateName"] = alt_names
    if f.get("isin"):
        corp["identifier"] = {"@type": "PropertyValue", "propertyID": "ISIN", "value": f["isin"]}
    site = str(f.get("website") or "").strip()
    if site and re.match(r"^(https?://)?[a-z0-9.-]+\.[a-z]{2,}(/\S*)?$", site, re.I):
        site = site if site.lower().startswith("http") else "https://" + site
        corp["url"] = site
        corp["sameAs"] = [site]
    page: Dict[str, Any] = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": f"{base}/stocks/{sym}", "description": desc, "about": corp}
    if f.get("built"):
        page["dateModified"] = f["built"]
    ld = [_crumbs(base, [("Research", "/research"), (short, f"/stocks/{sym}")]), page]
    lead, _, links = _company_lead(name, sym, f, group) if f else ("", [], [])
    intro = f"{f.get('legal') or name} ({codes}) is a listed Indian company{where}" + (f", part of {f['macro']}" if f.get("macro") and f.get("macro") != ind else "") + "."
    intro += (f" Below are {possessive(short)} key figures, each with its date, from its filings and exchange prices." if f.get("ratiosAsOf") else
              f" Below are {possessive(short)} share price, key financials, latest results, five-year growth, owners and peers, from its filings and exchange prices.") if lead else \
             " FinLit describes its financial health from its filings and prices: statements, ratios, growth, peers, ownership and filings."
    if f.get("formerly"):
        intro += f" It formerly traded as {' and '.join(f['formerly'])}."
    if missing:
        intro += f" No figures are shown for {short} yet: {missing}"
    if any(held.get(k) for k in ("basic", "industry", "filings", "listing", "nse", "bse")):       # task #948: a real company without a report: what is known of it instead
        intro, lead, links = _company_known(name, sym, held, missing)
        body = _body(f"{name} ({sym}): what FinLit holds", [intro], NAV, f"stocks/{sym}", lead=lead, lead_links=tuple(links))
    else:
        body = _body(f"{short} share price, financials and results" if lead else f"{name} ({sym}) share analysis", [intro] if lead else [intro, DISCLAIMER], NAV, f"stocks/{sym}",
                     lead=lead, lead_links=tuple(links))
    card = share_pictures.company(sym, short, codes.replace(", ", " · "), ind, f)
    return Rendered(200, _head(base, f"stocks/{sym}", title, desc, True, ld, "article", share_pictures.address(card)), body, "index", title, card=card)


NEAR_TERMS = 6


def _near_terms(term_id: str) -> List[str]:
    """Task #913: the next terms of the same glossary topic, A to Z and round to the start, so every term's page is linked from other terms' pages
    (before, most term pages were linked from no other page's crawler text: only the sitemap named them)."""
    topic = TERMS[term_id].get("topic")
    ring = sorted((k for k, x in TERMS.items() if x.get("topic") == topic), key=lambda k: (TERMS[k]["term"].lower(), k))
    at = ring.index(term_id)
    return [k for k in (ring[at + 1:] + ring[:at])[:NEAR_TERMS]]


def term_title(term: str) -> str:
    """A term's search title with the whole term, or the term without its closing bracket ("Broad market indices (Nifty 500, ...)"): never cut inside a word."""
    main = re.sub(r"\s*\([^()]*\)$", "", term)
    for t in (f"{term}: Meaning, Formula and Example | {BRAND}", f"{term}: Meaning and Formula | {BRAND}", f"{term}: Meaning | {BRAND}", f"{main}: Meaning and Formula | {BRAND}"):
        if len(t) <= 70:
            return t
    return f"{main}: Meaning | {BRAND}"


def render_term(base: str, term_id: str, examples: Optional[Dict[str, Any]] = None) -> Optional[Rendered]:
    """`examples`: the term's "Example from listed companies" (task #786, finlit/glossary_examples.for_term), or None when it has none."""
    t = TERMS.get(term_id)
    if not t:
        return None
    meaning = t["meaning"].strip()
    title = term_title(t["term"])
    desc = (meaning if len(meaning) <= 155 else meaning[:152].rsplit(" ", 1)[0] + "...")
    ld = [_crumbs(base, [("Glossary", "/glossary"), (t["term"], f"/glossary/{term_id}")]),
          {"@context": "https://schema.org", "@type": "DefinedTerm", "name": t["term"], "description": meaning, "url": f"{base}/glossary/{term_id}",
           "inDefinedTermSet": {"@type": "DefinedTermSet", "name": "FinLit Glossary", "url": base + "/glossary"}}]
    # task #913: the term is named in its own first sentence, so the definition reads whole when an answer quotes it alone; the card's parts
    # (Glossary.tsx: Why it matters, How to use it, Formula, How FinLit measures it) are headings, as on the card
    paras = [meaning if meaning.lower().startswith(t["term"].lower()) else f"{t['term']}: {meaning}"]
    for label, key in (("Why it matters", "why"), ("How to use it", "how"), ("Formula", "formula"), ("How FinLit measures it", "finlit")):
        if t.get(key):                                             # task #665: the parts the term's card shows people, for crawlers too
            paras += [Heading(label), t[key]]
    lead, used = _term_parts(t)
    shown, co_links = term_examples(examples)
    lead += shown
    near = _near_terms(term_id)
    lead += f"<h2>More glossary terms: {_e(t['topic'])}</h2><ul>" + "".join(f'<li><a href="/glossary/{_e(n)}">{_e(TERMS[n]["term"])}</a></li>' for n in near) + "</ul>" if near else ""
    used = used + co_links + tuple(f"/glossary/{n}" for n in near)
    lead += f"<p>{_e(TERM_NOTE)}</p>"   # the note still ends the term's own text (task #687)
    card = share_pictures.term(term_id, t["term"], t["topic"], meaning)
    return Rendered(200, _head(base, f"glossary/{term_id}", title, desc, True, ld, "article", share_pictures.address(card)),
                    _body(t["term"], paras, [("All glossary terms", "/glossary")] + NAV[:5], lead=lead, lead_links=used), "index", title, card=card)


TERM_EXAMPLE_NOTE = "Made-up round numbers, not a real company."   # the same words as the card (frontend/src/p1/gloss/GlossParts.tsx, EXAMPLE_NOTE)
TERM_COMPANY = "TCS"   # a "Company report" place opens the company a reader opened last; a crawler has none, so the card's own fallback


def _term_parts(t: Dict[str, Any]) -> Tuple[str, Tuple[str, ...]]:
    """Task #665: a term card's "Where to find it on FinLit" and "Worked example" (task #621) as crawler text, in the card's words.
    Returns the HTML and the addresses it links to (so the shared links do not repeat them)."""
    out, used = "", []
    if t.get("where"):
        items = []
        for w in t["where"]:
            href = w["href"].replace("{company}", TERM_COMPANY)
            text = (f"type <code>{_e(w['code'])}</code> to {_e(re.sub(r'^type it to ', '', w['text']))}" if w.get("code") else _e(w["text"]))
            link = f"Open {TERM_COMPANY}" if "{company}" in w["href"] else "Open"
            items.append(f'<li><b>{_e(w["label"])}:</b> {text} <a href="{_e(href)}">{link}</a></li>')
            used.append(href)
        out += "<h2>Where to find it on FinLit</h2><ul>" + "".join(items) + "</ul>"
    if t.get("example"):
        out += ("<h2>Worked example</h2><ol>" + "".join(f"<li>{_e(x.replace('**', ''))}</li>" for x in t["example"]) + "</ol>"
                f"<p>{_e(TERM_EXAMPLE_NOTE)}</p>")
    hit = path_of(t["id"])   # task #786: the learning path this term is a step of, as the term page says it (Glossary.tsx, pathOf)
    if hit:
        x, k, n = hit
        out += f'<p>Learning path: <a href="/learn/paths/{_e(x["slug"])}">{_e(x["title"])}</a>, step {k} of {n}.</p>'
        used.append(f"/learn/paths/{x['slug']}")
    return out, tuple(used)


def term_examples(answer: Optional[Dict[str, Any]]) -> Tuple[str, Tuple[str, ...]]:
    """Task #786: a term's "Example from listed companies" as crawler text, in the words the React term page shows (GlossExamples.tsx draws the
    same answer from GET /api/glossary/{term}/examples). Nothing when the term has no example (a figure missing means no example, never a guess)."""
    exs = (answer or {}).get("examples") or []
    if not exs:
        return "", ()
    day = say_day(_day(answer.get("asOf"))) if answer.get("asOf") else ""   # type: ignore[union-attr]
    out = f"<h2>{_e(answer['title'])}</h2>" + f"<p>{_e(f'Worked out on {day} from figures FinLit stores. ' if day else 'Worked out from figures FinLit stores. ')}{_e(answer['rule'])}</p>"  # type: ignore[index]
    links = []
    for x in exs:
        href = f"/stocks/{x['symbol']}"
        out += (f"<h3>{_e(x['name'])} ({_e(x['symbol'])}), {_e(x['sector'])}</h3><ul>"
                + "".join(f"<li>{_e(i['label'])}: {_e(i['value'])}</li>" for i in x["inputs"]) + "</ul>"
                + f"<p>Working: {_e(x['working'])}</p><p>{_e(x['sentence'])} Source: {_e(x['source'])} "
                + f'<a href="{_e(href)}">{_e(x["name"])} share price, financials and results</a></p>')
        links.append(href)
    out += f"<p>{_e(answer['note'])}</p>"   # type: ignore[index]
    return out, tuple(links)


JOURNAL_DISCLAIMER = ("Written by the FinLit team from the sources listed with each post. It describes events and markets; it is not a recommendation. "
                      "Information only, not investment advice.")


def render_journal_post(base: str, post: Dict[str, Any]) -> Rendered:
    """A published News Journal post (task #535): its own title, standfirst, writer, dates, body text and sources, the same words the page shows.
    `post` is finlit.newsjournal.published_for_seo()."""
    path = f"news/journal/{post['slug']}"
    title = f"{post['title']} | FinLit News Journal"
    if len(title) > 75:
        title = f"{post['title'][:66].rstrip()}... | {BRAND}" if len(post["title"]) > 66 else f"{post['title']} | {BRAND}"
    summary = post.get("summary") or ""
    desc = summary if len(summary) <= 160 else summary[:157].rsplit(" ", 1)[0] + "..."
    published, updated = post.get("publishedAt"), post.get("updatedAt")
    article: Dict[str, Any] = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": post["title"][:110], "description": desc, "url": f"{base}/{path}",
                               "mainEntityOfPage": f"{base}/{path}", "author": {"@type": "Person", "name": post.get("author") or SITE_NAME},
                               "publisher": {"@type": "Organization", "name": SITE_NAME, "url": base + "/", "logo": {"@type": "ImageObject", "url": base + PUBLISHER_LOGO}},
                               "image": base + OG_IMAGE, "isAccessibleForFree": True, "articleSection": post.get("region") or "Global"}
    if published:
        article["datePublished"] = published
    if updated:
        article["dateModified"] = updated
    if post.get("tags"):
        article["keywords"] = ", ".join(post["tags"])
    srcs = [s for s in post.get("sources") or [] if s.get("url")]
    if srcs:
        article["citation"] = [{"@type": "CreativeWork", "name": s.get("title") or s["url"], "url": s["url"]} for s in srcs[:10]]
    ld = [_crumbs(base, [("News", "/news"), ("News Journal", "/news/journal"), (post["title"], "/" + path)]), article]

    def day(iso: Any) -> str:
        return say_day(_day(str(iso)[:10])) if iso else ""
    parts = [f"By {post['author']}" if post.get("author") else "", f"Published {day(published)}" if published else "",
             f"updated {day(updated)}" if updated and str(updated)[:10] != str(published or "")[:10] else "", post.get("region") or ""]
    byline = " · ".join(x for x in parts if x)
    lead = "".join(f"<p>{_e(p)}</p>" for p in post.get("paragraphs") or [])
    if srcs:
        lead += "<h2>Sources</h2><ul>" + "".join(
            f'<li><a href="{_e(s["url"])}" rel="noopener nofollow" target="_blank">{_e(s.get("title") or s["url"])}</a>'
            f'{_e(" · " + s["publisher"]) if s.get("publisher") else ""}{_e(" · " + s["date"]) if s.get("date") else ""}</li>' for s in srcs) + "</ul>"
    lead += '<p><a href="/news/journal">More from the FinLit News Journal</a> · <a href="/news">News and filings</a></p>' + f"<p>{_e(JOURNAL_DISCLAIMER)}</p>"
    body = _body(post["title"], [summary, byline] if summary else [byline], NAV[:5], path, lead=lead,
                 lead_links=("/news/journal", "/news", "more from the finlit news journal", "news and filings"))
    return Rendered(200, _head(base, path, title, desc or post["title"], True, ld, "article"), body, "index", title)


# ---------------------------------------------------------------------------------------------------------------- FinLit Learn docs (task #640)

def _plain(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html or "").split())


def _learn_meta(meta: str) -> str:
    """A Learn doc's own release line ("Latest: October 2026, released 12 Nov 2026 · Next release ... · Source: MoSPI"), its parts set apart by a dot."""
    return _plain(re.sub(r"</span>\s*<span[^>]*>", " · ", meta)).replace(" ,", ",").strip(" ·")


def _learn_access(page: Dict[str, Any]) -> Dict[str, Any]:
    """What the Article data says about access, as the page shows it: free, or free with the parts in the page's locked list (LearnDoc.tsx,
    section.lk-lockgrp) kept for a plan. Those parts' text is never in this HTML."""
    if not any(s.get("locked") for s in page["sections"]):
        return {"isAccessibleForFree": True}
    return {"isAccessibleForFree": False, "hasPart": {"@type": "WebPageElement", "isAccessibleForFree": False, "cssSelector": ".lk-lockgrp"}}


def render_learn_doc(base: str, page: Dict[str, Any]) -> Rendered:
    """A published Learn doc as a signed-out visitor receives it (finlit.learn.api.doc_payload): the free sections in full, each opening with its one-line
    answer; a paid section's text is never in this HTML (spec 3: paid sections are not sent to crawlers). "Questions people ask" carries FAQPage data."""
    path = clean(page["to"])
    name = page["title"]
    title = f"{name}: {page.get('eb') or 'FinLit Learn'} | FinLit"
    if len(title) > 75:
        title = f"{name} | FinLit Learn"
    first = next((s for s in page["sections"] if not s.get("locked") and s.get("lead")), None)
    answer = _plain(first["lead"]) if first else f"{name}: a FinLit Learn doc."
    desc = answer
    desc = desc if len(desc) <= 160 else desc[:157].rsplit(" ", 1)[0] + "..."
    trail = [(c["name"], c["to"]) for c in page.get("breadcrumb") or [] if c.get("to")] + [(name, "/" + path)]
    ld: List[Dict[str, Any]] = [_crumbs(base, trail), {"@context": "https://schema.org", "@type": "Article", "headline": name[:110], "description": desc,
                                                        "url": f"{base}/{path}", **_learn_access(page), "publisher": {"@type": "Organization", "name": SITE_NAME, "url": base + "/"},
                                                        **({"dateModified": page["as_of"]} if page.get("as_of") else {})}]
    faq = next((s for s in page["sections"] if s["key"] == "faq" and not s.get("locked") and s.get("body_html")), None)
    if faq:
        qa = re.findall(r"<summary>([\s\S]*?)</summary>([\s\S]*?)</details>", faq["body_html"])
        if qa:
            ld.append({"@context": "https://schema.org", "@type": "FAQPage",
                       "mainEntity": [{"@type": "Question", "name": _plain(q), "acceptedAnswer": {"@type": "Answer", "text": _plain(a)}} for q, a in qa[:10]]})
    lead = ""
    for s in page["sections"]:
        if s.get("locked") or s.get("held") or s.get("writing"):
            continue
        text = crawlhtml.simple(s.get("body_html") or "")   # task #913: tables, lists, questions and links kept, nothing cut
        own = "" if s is first else _plain(s.get("lead") or "")   # the first section's answer opens the page already
        if own or text:
            lead += f'<h2 id="{_e(s["key"])}">{_e(s["title"])}</h2>' + (f"<p><b>{_e(own)}</b></p>" if own else "") + text
    near = [r for r in page.get("related") or [] if r.get("to") and r.get("name")]
    if near:   # the page's own "Related docs" list, open to every visitor
        lead += "<h2>Related docs</h2><ul>" + "".join(f'<li><a href="{_e(r["to"])}">{_e(r["name"])}</a></li>' for r in near) + "</ul>"
    lead += f'<p><a href="/learn">FinLit Learn</a></p><p>{_e(page.get("disclaimer") or "Information only, not investment advice.")}</p>'
    # the answer first, then what the page is and its date, as its header says them (a pack doc's own release line, else "Data as of")
    dated = _learn_meta(page.get("meta") or "") or (f"Data as of {say_day(_day(page['as_of']))}" if page.get("as_of") else "")
    body = _body(name, [answer, " · ".join(x for x in (page.get("eb") or "", dated) if x)], NAV[:5], path, lead=lead,
                 lead_links=("/learn", "finlit learn"))
    card = share_pictures.learn(path, name, page.get("eb") or "", page.get("sub") or "")
    return Rendered(200, _head(base, path, title, desc, True, ld, "article", share_pictures.address(card)), body, "index", title, card=card)


# ---------------------------------------------------------------------------------------------------------------- the blog (task #594)

BLOG_PUBLISHER = {"@type": "Organization", "name": SITE_NAME, "url": _SITE_ROOT, "logo": {"@type": "ImageObject", "url": _SITE_ROOT + PUBLISHER_LOGO}}
BLOG_DISCLAIMER = "Information and education only. Not investment advice and not a recommendation to buy, sell or hold any security or fund. FinLit Ventures is not registered with SEBI as an investment adviser or research analyst."


def blog_article(slug: str) -> Optional[Dict[str, Any]]:
    """One of the handoff's articles (finlit/blog_articles.py, written from content/blog/build.py), or None."""
    from .blog_articles import ARTICLES
    return next((a for a in ARTICLES if a["slug"] == slug), None)


def _blog_time(day: str) -> str:
    return f"{day}T09:00:00+05:30"     # the handoff's publishing time, India time


def render_blog_home(base: str) -> Rendered:
    """/blog: the handoff's title, description, Blog and BreadcrumbList JSON-LD, and a crawler copy that lists every article."""
    from .blog_articles import ARTICLES
    pg = PUBLIC["blog"]
    arts = sorted(ARTICLES, key=lambda a: a["date"], reverse=True)
    ld = [{"@context": "https://schema.org", "@type": "Blog", "name": "FinLit blog", "url": f"{base}/blog", "description": "Explainers, myth-busters and thought pieces on investing, in plain language.",
           "publisher": BLOG_PUBLISHER, "inLanguage": "en-IN",
           "blogPost": [{"@type": "BlogPosting", "headline": a["title"], "url": f"{base}/blog/{a['slug']}", "datePublished": _blog_time(a["date"]), "image": f"{base}/blog/og/{a['slug']}.png"} for a in arts]},
          _crumbs(base, [("Blog", "/blog")])]
    lead = "<h2>Latest articles</h2><ul>" + "".join(
        f'<li><a href="/blog/{_e(a["slug"])}">{_e(a["title"])}</a> · {_e(a["cat"])} · {_e(say_day(_day(a["date"])))}<br>{_e(a["description"])}</li>' for a in arts) + "</ul>"
    extra = f'<link rel="alternate" type="application/rss+xml" title="FinLit blog" href="{_e(base)}/blog/rss.xml">'
    body = _body(pg.h1, [pg.intro, "Information only, not investment advice. FinLit Ventures is not registered with SEBI as an investment adviser or research analyst."], NAV, "blog", lead=lead)
    return Rendered(200, _head(base, "blog", pg.title, pg.description, True, ld, image="/blog/og/blog.png", extra=extra), body, "index", pg.title)


def render_blog_article(base: str, a: Dict[str, Any]) -> Rendered:
    """/blog/<slug>: the handoff's head for one article (its title, description, canonical, Open Graph and Twitter tags with its own share image,
    and the three JSON-LD blocks: Article or Report, BreadcrumbList, FAQPage), and a crawler copy of the article's own words: the summary, every
    section, the questions, the sources and the disclaimer."""
    path = f"blog/{a['slug']}"
    url = f"{base}/{path}"
    title = f"{a['seoTitle']} | {BRAND}"
    image = f"/blog/og/{a['slug']}.png"
    when = _blog_time(a["date"])
    art: Dict[str, Any] = {"@context": "https://schema.org", "@type": "Report" if a["type"] == "report" else "Article", "headline": a["title"], "description": a["description"],
                           "image": [base + image], "datePublished": when, "dateModified": when,
                           "author": {"@type": "Organization", "name": "FinLit research team", "url": f"{base}/blog"}, "publisher": BLOG_PUBLISHER,
                           "mainEntityOfPage": url, "articleSection": a["cat"], "keywords": a["keywords"], "inLanguage": "en-IN", "isAccessibleForFree": True,
                           "citation": [s["url"] for s in a["sources"]]}
    faq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in a["faq"]]}
    ld = [art, _crumbs(base, [("Blog", "/blog"), (a["cat"], "/blog?cat=" + quote(a["cat"]).replace("%20", "+")), (a["title"], "/" + path)]), faq]
    extra = (f'<meta name="keywords" content="{_e(a["keywords"])}"><meta property="article:published_time" content="{when}">'
             f'<meta property="article:section" content="{_e(a["cat"])}"><link rel="alternate" type="application/rss+xml" title="FinLit blog" href="{_e(base)}/blog/rss.xml">')
    lead = "<h2>In 30 seconds</h2><ul>" + "".join(f"<li>{_e(x)}</li>" for x in a["summary"]) + "</ul>"
    for sec in a["sections"]:
        lead += f'<h2 id="{_e(sec["id"])}">{_e(sec["heading"])}</h2>' + "".join(f"<p>{_e(x)}</p>" for x in sec["paragraphs"])
    lead += "<h2>Questions people ask</h2>" + "".join(f"<h3>{_e(f['q'])}</h3><p>{_e(f['a'])}</p>" for f in a["faq"])
    lead += "<h2>Sources</h2><ol>" + "".join(f'<li>{_e(s["publisher"])}, <a href="{_e(s["url"])}" rel="noopener" target="_blank">{_e(s["title"])}</a>, {_e(s["date"])}.</li>' for s in a["sources"]) + "</ol>"
    lead += f'<p><a href="/blog/pdf/{_e(a["slug"])}.pdf">Download this article as a PDF</a> · <a href="/blog">More from the FinLit blog</a></p><p>{_e(BLOG_DISCLAIMER)}</p>'
    byline = f"FinLit research team · {say_day(_day(a['date']))} · {a['cat']}"
    body = _body(a["title"], [a["dek"], byline], NAV[:5], path, lead=lead, lead_links=("/blog", "more from the finlit blog"))
    return Rendered(200, _head(base, path, title, a["description"], True, ld, "article", image=image, extra=extra), body, "index", title)


# ---------------------------------------------------------------------------------------------------------------- data stories (task #787)

DATA_TERMS = (("debt-to-equity-ratio-d-e", "Debt-to-equity ratio (D/E)"), ("borrowings-total-debt", "Borrowings (total debt)"),
              ("market-capitalisation-market-cap", "Market capitalisation"))


def _story_table(head: Tuple[str, ...], rows: List[Tuple[str, ...]]) -> str:
    return ("<table><thead><tr>" + "".join(f'<th scope="col">{_e(h)}</th>' for h in head) + "</tr></thead><tbody>"
            + "".join("<tr>" + "".join(f"<td>{_e(c)}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")


def render_story_waiting(base: str, story: Any) -> Rendered:
    """A data story whose figures have not been read yet (task #917): the page exists, so it answers 200 with its name, its question and that."""
    title = f"{story.seo_title} | {BRAND}"
    ld = [_crumbs(base, [("Research", "/research"), ("Data stories", "/" + DATA_STORIES), (story.title, "/" + story.path)])]
    paras = [story.dek, "The figures of this story have not been read yet. FinLit reads them once from its stored filings and dates them here."]
    return Rendered(200, _head(base, story.path, title, story.description, True, ld, "article"), _body(story.title, paras, NAV[:5], story.path), "index", title)


def render_data_story(base: str, story: Any, fig: Dict[str, Any], read_on: date) -> Rendered:
    """/research/data/<slug>: a monthly data story (finlit/datastory.py) with its own head, Article data (the author is the organisation), the
    answer-first figures, the sector and size tables, the method, the sources, the CSV and the disclaimer; the same words the page shows."""
    path, url = story.path, f"{base}/{story.path}"
    title = f"{story.seo_title} | {BRAND}"
    t = datastory.texts(story, fig, read_on)
    when = read_on.isoformat()
    org = {"@type": "Organization", "name": SITE_NAME, "url": base + "/"}
    art: Dict[str, Any] = {"@context": "https://schema.org", "@type": "Article", "headline": story.title[:110], "description": story.description,
                           "url": url, "mainEntityOfPage": url, "datePublished": when, "dateModified": when, "author": org,
                           "publisher": {**org, "logo": {"@type": "ImageObject", "url": base + PUBLISHER_LOGO}}, "image": base + OG_IMAGE,
                           "inLanguage": "en-IN", "isAccessibleForFree": True, "articleSection": "Data stories",
                           "about": "Borrowings of listed Indian companies by sector", "citation": [x["url"] for x in t["sources"]],
                           "associatedMedia": {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": f"{base}/api/data-stories/{story.slug}.csv"}}
    ld = [_crumbs(base, [("Research", "/research"), ("Data stories", "/" + DATA_STORIES), (story.title, "/" + path)]), art]
    extra = f'<meta property="article:published_time" content="{when}"><meta property="article:section" content="Data stories">'
    lead = "<h2>The figures</h2>" + "".join(f"<p>{_e(x)}</p>" for x in t["lead"])
    lead += "<h2>By sector</h2>" + _story_table(("Sector", "Companies counted", "Debt-free", "Share debt-free"),
                                               [(r["sector"] + (" (fewer than %d companies)" % datastory.SMALL_GROUP if r["small"] else ""), f"{r['companies']:,}",
                                                 f"{r['debtFree']:,}", datastory._pct(r["share"])) for r in fig["sectors"]]
                                               + [("All sectors", f"{fig['counted']:,}", f"{fig['debtFree']:,}", datastory._pct(fig["share"]))])
    lead += "<h2>By company size</h2>" + _story_table(("Size", "Market value", "Companies counted", "Debt-free", "Share debt-free"),
                                                     [(r["size"], r["range"], f"{r['companies']:,}", f"{r['debtFree']:,}", datastory._pct(r["share"])) for r in fig["sizes"]])
    lead += "<h2>Method</h2>" + "".join(f"<p>{_e(x)}</p>" for x in t["method"])
    lead += "<h2>Sources</h2><ol>" + "".join(f'<li><a href="{_e(x["url"])}" rel="noopener" target="_blank">{_e(x["title"])}</a></li>' for x in t["sources"]) + "</ol>"
    lead += ("<h2>Download and reuse</h2>"
             f'<p><a href="/api/data-stories/{_e(story.slug)}.csv" rel="nofollow">Download the table as CSV</a> · <a href="/{_e(path)}.md">Read this page as Markdown</a> · '
             f'<a href="/{DATA_STORIES}">All FinLit data stories</a></p>'
             "<p>Free to quote with a link to this page, citing FinLit Ventures and the date the figures were read.</p>"
             "<p>Terms used: " + ", ".join(f'<a href="/glossary/{tid}">{_e(name)}</a>' for tid, name in DATA_TERMS) + ".</p>"
             f"<p>{_e(t['disclaimer'])}</p>")
    byline = f"By {SITE_NAME} · Figures read on {datastory.day_text(read_on)} · {story.month_text}"
    body = _body(story.title, [story.dek, byline], NAV[:5], path, lead=lead,
                 lead_links=("/" + DATA_STORIES, "all finlit data stories") + tuple(f"/glossary/{tid}" for tid, _ in DATA_TERMS))
    return Rendered(200, _head(base, path, title, story.description, True, ld, "article", extra=extra), body, "index", title)


def render_data_stories(base: str, days: Dict[str, date]) -> Rendered:
    """/research/data: the list of data stories, newest first."""
    path = DATA_STORIES
    title = f"Data Stories: Indian Listed Companies in Numbers | {BRAND}"
    desc = ("FinLit's monthly data stories: original figures on listed Indian companies from FinLit's own stored filings, each with its method, "
            "sources and a CSV table.")
    items = sorted(datastory.STORIES, key=lambda s: s.month, reverse=True)
    ld = [_crumbs(base, [("Research", "/research"), ("Data stories", "/" + path)]),
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": "FinLit data stories", "url": f"{base}/{path}", "description": desc,
           "hasPart": [{"@type": "Article", "headline": s.title, "url": f"{base}/{s.path}"} for s in items]}]
    lead = "<h2>The stories</h2><ul>" + "".join(
        f'<li><a href="/{_e(s.path)}">{_e(s.title)}</a>: {_e(s.dek)}' + (f" Figures read on {_e(datastory.day_text(days[s.slug]))}." if s.slug in days else "") + "</li>"
        for s in items) + "</ul>"
    lead += f"<h2>{_e(datastory.HOW_HEADING)}</h2>" + "".join(f"<p>{_e(x)}</p>" for x in datastory.HOW) + f"<p>{_e(datastory.DISCLAIMER)}</p>"
    body = _body("FinLit data stories", [datastory.OPENING],
                 NAV[:5], path, lead=lead, lead_links=tuple("/" + s.path for s in items))
    return Rendered(200, _head(base, path, title, desc, True, ld), body, "index", title)


# ---------------------------------------------------------------------------------------------------------------- pages with a value (search pipeline S2, task #662)
# Until 13 Dec 2026 these addresses were answered with their section's head whatever the value: /etfs/NIFTYBEES and /etfs/GOLDBEES both read "ETFs | FinLit"
# (Google folds pages with one title and heading together as duplicates), and /etfs/zz-made-up answered 200 (a soft 404). Now web.py looks each value up
# the way its page does: a made-up value is a 404, and a real one has its own title, description and heading from the figures the page shows.
# Indexed: an ETF, an IPO, a tracked superinvestor and an F&O Academy lesson or tool. Own head but kept out of search (noindex): a sector or industry and
# a filed name (Gold only: a visitor below Gold sees a lock), FinLit Prism (its scores are plan-gated, and a score never goes in a head) and a company's
# timeline (exchange and news headlines; the company's own page, /stocks/<symbol>, is the one indexed).

FUND_NOTE = "Describes the fund from exchange and AMFI data; not a recommendation. Information only, not investment advice."
IPO_NOTE = "Describes the issue from the exchanges' and the offer documents' data; not a recommendation to apply. Information only, not investment advice."
_DATA = Path(__file__).parent / "data"
_static: Dict[str, Any] = {}


def _data_file(name: str) -> Dict[str, Any]:
    """A JSON file of finlit/data, read once per process (the F&O Academy's index, the tracked investors)."""
    if name not in _static:
        try:
            _static[name] = json.loads((_DATA / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _static[name] = {}
    return _static[name]


def fno_item(slug: str) -> Optional[Tuple[str, Dict[str, Any]]]:
    """An F&O Academy lesson or tool by its address (data/fno_academy.json, written from the app's own lessons by a frontend test), or None."""
    a = _data_file("fno_academy.json")
    for m in a.get("modules", []):
        for i, lesson in enumerate(m.get("lessons", [])):
            if lesson.get("id") == slug:
                return "lesson", {**lesson, "module": m, "index": i}
    for t in a.get("tools", []):
        if t.get("id") == slug:
            return "tool", t
    return None


def fno_slugs() -> List[str]:
    a = _data_file("fno_academy.json")
    return [x["id"] for m in a.get("modules", []) for x in m.get("lessons", [])] + [t["id"] for t in a.get("tools", [])]


def tracked_investor(key: str) -> Optional[Dict[str, Any]]:
    """One of the investors FinLit's editors track (data/tracked_investors.json): their own page, open to search. None for any other key."""
    return next((i for i in _data_file("tracked_investors.json").get("investors", []) if i.get("key") == key), None)


def tracked_keys() -> List[str]:
    return [i["key"] for i in _data_file("tracked_investors.json").get("investors", []) if i.get("key")]


def _clip(text: str, n: int = DESC_MAX_COMPANY) -> str:
    """At most n characters, cut at a whole word (Bing flags descriptions over about 155 characters)."""
    t = " ".join(str(text).split())
    return t if len(t) <= n else t[: n - 1].rsplit(" ", 1)[0].rstrip(" ,;:-(") + "…"


def _fit(*sentences: str, n: int = DESC_MAX_COMPANY) -> str:
    """Whole sentences, in order, while they fit in n characters (the first always, cut at a word if it alone is too long): a description never ends mid-sentence
    when a shorter one would do."""
    parts = [" ".join(x.split()) for x in sentences if x and x.strip()]
    out = _clip(parts[0], n) if parts else ""
    for x in parts[1:]:
        if len(out) + 1 + len(x) <= n:
            out += " " + x
    return out


def _title(*options: str) -> str:
    """The first title that fits a search result (about 65 characters); else the last one, cut at a whole word."""
    for t in options:
        if len(t) <= 65:
            return t
    return _clip(options[-1], 65)


def _rs(v: Any) -> str:
    f = _num(v)
    if f is None:
        return ""
    return "₹" + (inr(f) if f == int(f) else inr(f, 2))


def _held(base: str, p: str) -> Rendered:
    """A value only a lookup can confirm, when no lookup was made: the section's head, never indexed."""
    parent = PUBLIC.get(p.rsplit("/", 1)[0]) or PUBLIC.get(p.split("/")[0])
    title = f"{parent.crumb} | {BRAND}" if parent and parent.crumb else f"{BRAND}"
    return Rendered(200, _head(base, p, title, parent.description if parent else ABOUT_FIRST, False, []), "", "noindex", title)


def _kept_out(base: str, path: str, title: str, desc: str, h1: str, paras: List[str], trail: List[Tuple[str, str]]) -> Rendered:
    """A real page with its own head that stays out of search (noindex): its title and heading still name it, so a shared link reads right."""
    return Rendered(200, _head(base, path, title, desc, False, [_crumbs(base, trail)]), _body(h1, paras, NAV, path), "noindex", title)


# Task #665 (part 7): the ETF page's own words, each a stored figure of THIS ETF with its date, in the words its page uses (etf.detail: "Price change,
# dividends not included"; the NAV and its premium or discount, held back past the team's limit; the expense ratio the list shows). Never a rank, a score or a verdict.
ETF_RETURNS = (("1 month", "ret1m"), ("6 months", "ret6m"), ("1 year", "ret1y"), ("3 years a year", "cagr3y"), ("5 years a year", "cagr5y"))
ETF_FALLS = (("1y", "the last year"), ("3y", "the last 3 years"), ("5y", "the last 5 years"))
ETF_CATEGORY_TERMS = {"gold": "gold-etf-and-silver-etf", "silver": "gold-etf-and-silver-etf", "gsec": "g-sec-etf-gilt-etf", "liquid": "liquid-etf-1-day-rate-or-overnight-etf",
                      "intl": "overseas-international-etf"}


def _money(v: float) -> str:
    """A rupee amount in words a reader takes in: "₹2,572.50", "₹48.6 lakh", "₹1,234 crore"."""
    if v >= 1e7:
        cr = v / 1e7
        return f"₹{inr(cr, 0 if cr >= 100 else 2)} crore"
    if v >= 1e5:
        return f"₹{v / 1e5:.1f} lakh"
    return _rs(round(v, 2))


def etf_facts(r: Dict[str, Any]) -> Tuple[List[str], str, Tuple[str, ...]]:
    """(sentences, own HTML with links, the addresses it links) for /etfs/<symbol>, from the row as the ETF page shows it (etf.row_view)."""
    from . import etf
    v = etf.row_view({"display_name": r.get("symbol"), "isin": None, **r})
    why = v.get("why") or {}
    extra = etf._jsond(r.get("extra"))
    sym = str(r["symbol"]).upper()
    out: List[str] = []
    ids = [f"It trades on the NSE under the symbol {sym}"] + ([f"its ISIN is {v['isin']}"] if v.get("isin") else [])
    out.append("; ".join(ids) + ".")
    scheme = etf.tidy_scheme(r.get("scheme_name"))
    if scheme and scheme != v.get("name"):
        out.append(f"AMFI's name for the scheme is {scheme}.")
    group = etf.GROUPS.get(str(r.get("asset_class") or ""))
    if group:
        out.append(f"Asset class: {group.lower() if group != 'International' else 'international'}.")
    out.append(Heading("Price and past changes"))
    price, day = _num(v.get("price")), _day(v.get("priceDate"))
    prev = _num(v.get("previousClose"))
    if price and day and prev and prev > 0:
        ch = (price / prev - 1) * 100
        move = "unchanged from" if round(ch, 2) == 0 else f"{'up' if ch > 0 else 'down'} {abs(ch):.2f}% from"
        out.append(f"The NSE close of {say_day(day)} was {move} the close before it, {_rs(prev)}.")
    gone = {f"cagr{k}" for k in ("3y", "5y") if why.get(f"ret_{k}") == etf.HELD_WHY}   # a held-back change is held as a yearly rate too
    rets = [f"{lbl} {_pct(v.get(k))}" for lbl, k in ETF_RETURNS if k not in gone and _pct(v.get(k))]
    if rets:
        out.append(f"Price change to {say_day(day)}, dividends not included: " + "; ".join(rets) + ". Past returns do not describe what a fund will do next."
                   if day else "Price change, dividends not included: " + "; ".join(rets) + ". Past returns do not describe what a fund will do next.")
    held = [lbl for lbl, k in (("1 year", "ret_1y"), ("3 year", "ret_3y"), ("5 year", "ret_5y")) if why.get(k) == etf.HELD_WHY]
    if held:
        out.append(f"The {' and '.join(held)} price change{'s are' if len(held) > 1 else ' is'} not shown: worked out again from the stored closing prices, "
                   f"{'they' if len(held) > 1 else 'it'} did not match, so the nightly fund check is looking at {'them' if len(held) > 1 else 'it'}.")
    if any(why.get(k) == etf.FLAT_WHY for k in ("ret_1m", "ret_6m", "ret_1y", "cagr_3y", "cagr_5y")):   # the page's own reason for a price change of about 0%
        out.append(etf.FLAT_WHY)
    lo, hi = _num(v.get("low52")), _num(v.get("high52"))
    if lo and hi:
        frm = _day(v.get("rangeFrom"))
        out.append(f"52-week range of the closing price: {_rs(lo)} to {_rs(hi)}" + (f", from {say_day(frm)}" if frm else "") + "."
                   + (f" The last close is {abs(v['from52']):.2f}% below the 52-week high." if _num(v.get("from52")) is not None and v["from52"] < -0.005 else
                      " The last close is the 52-week high." if _num(v.get("from52")) is not None else ""))
    out.append(Heading("Ups and downs"))
    if _pct(v.get("vol1y")):
        out.append(f"Volatility over 1 year, the yearly spread of daily price changes: {_pct(v.get('vol1y'))}.")
    for key, span in ETF_FALLS:
        val = _pct(v.get(f"mdd{key}"))
        if val:
            pt = extra.get(f"mdd_{key}") or {}
            pk, tr = _day(pt.get("peak")), _day(pt.get("trough"))
            out.append(f"Largest fall from a closing high to a later low over {span}: {val}" + (f", from {say_day(pk)} to {say_day(tr)}" if pk and tr else "") + ".")
    out.append(Heading("NAV, cost and trading"))
    nav, nav_day = _num(v.get("nav")), _day(v.get("navDate"))
    if nav and nav_day:
        line = f"AMFI's NAV was ₹{inr(nav, 4)} on {say_day(nav_day)}."
        prem = _num(v.get("premium"))
        if prem is not None:
            line += (" The NSE close of the same day was at the NAV." if round(prem, 2) == 0 else
                     f" The NSE close of the same day was {abs(prem):.2f}% {'above' if prem > 0 else 'below'} it (a {'premium' if prem > 0 else 'discount'}).")
            if v.get("premiumChecked"):
                line += f" {v['premiumChecked']}."
        elif why.get("nav_premium"):
            line += " " + str(why["nav_premium"]).rstrip(".") + "."
        out.append(line)
    ter = _num(r.get("ter"))
    if ter is not None:
        tday = _day(r.get("ter_date"))
        out.append(f"Expense ratio {ter:.2f}% a year" + (f" as of {say_day(tday)}" if tday else "") + ".")
    elif r.get("ter_why"):
        tw = str(r["ter_why"]).rstrip(".")
        out.append("Expense ratio: " + tw[:1].lower() + tw[1:] + ".")
    turn = _num(v.get("avgTurnover"))
    if turn:
        out.append(f"Average value traded a day over the last 20 sessions: {_money(turn)}.")
    first = _day(v.get("firstDate"))
    if first:
        out.append(f"FinLit's price history for it starts on {say_day(first)}; that is not the launch date, as the price source goes back 10 years at most.")
    if extra.get("break_note"):
        out.append(str(extra["break_note"]))
    terms = [t for t in ("etf-exchange-traded-fund", ETF_CATEGORY_TERMS.get(str(r.get("category") or ""), ""),
                         "sector-and-thematic-etf" if str(r.get("category") or "") in SECTOR_ETFS else "",
                         "index-tracking" if r.get("asset_class") not in ("gold", "silver") else "", "isin" if v.get("isin") else "",
                         "net-asset-value-nav" if nav else "", "premium-and-discount-to-nav" if v.get("premium") is not None else "", "absolute-return" if rets else "",
                         "cagr-compound-annual-growth-rate" if v.get("cagr3y") is not None or v.get("cagr5y") is not None else "", "volatility" if _pct(v.get("vol1y")) else "",
                         "drawdown" if any(_pct(v.get(f"mdd{k}")) for k, _ in ETF_FALLS) else "", "expense-ratio" if ter is not None else "") if t and t in TERMS]
    terms = list(dict.fromkeys(terms))
    own = ("<p>Terms on this page, explained in the FinLit glossary: " + ", ".join(_term_link(t, TERMS[t]["term"]) for t in terms) + ".</p>") if terms else ""
    return _parts(out), own, tuple(f"/glossary/{t}" for t in terms)


SECTOR_ETFS = {"bank", "psu_bank", "pvt_bank", "financial", "ev", "auto", "health", "it", "internet", "fmcg", "consumption", "metal", "commodities", "energy", "power", "infra", "psu",
               "realty", "chemicals", "defence", "manufacturing", "theme"}


# A theme page of Discover with fewer companies than this says too little of its own to be a search result; nor do the two broad groups, which
# general words such as orders and capacity place, not a technology. Both stay open pages, kept out of search and of the sitemap.
THEME_MIN = 5


def theme_indexed(t: Dict[str, Any]) -> bool:
    return not t.get("moved") and not t["broad"] and t["n"] >= THEME_MIN


def render_theme(base: str, slug: str, t: Dict[str, Any]) -> Rendered:
    """One theme of Discover (/discover/themes/<slug>): what its page shows from the stored board (discovery/board.theme_pages), and its companies A to
    Z. Says what companies write about themselves; no company comes before another for any reason but its name."""
    name, n, also, path = t["label"], t["n"], t["also"], f"discover/themes/{slug}"
    title = _title(f"{name}: Listed Indian Companies | {BRAND}", f"{name}: Companies | {BRAND}")
    if n:
        what = (f"{n} listed Indian {'company has' if n == 1 else 'companies have'} {name} as {'its' if n == 1 else 'their'} main theme"
                + (f", and {also} more {'mentions' if also == 1 else 'mention'} it" if also else "") + ".")
    else:
        what = f"No company on FinLit Discover has {name} as its main theme now" + (f"; {also} {'mentions' if also == 1 else 'mention'} it" if also else "") + "."
    desc = _fit(what, "Placed by their own investor presentations.", "See each one's stage and filings.", "Information only.")
    lines: List[str] = [what, "FinLit places a company in a theme by the words of its newest investor presentation filed with NSE."]
    if t["from"]:
        a, b = say_day(_day(t["from"])), say_day(_day(t["to"]))
        lines.append(f"The {'presentation is' if n == 1 else 'presentations are'} dated {a}." if a == b else f"The presentations are dated {a} to {b}.")
    if n:
        said = [f"{k} {s if s.startswith('MoU') else s.lower()}" for s, k in t["stages"]]
        lines += [Heading("How far along they are"), ("By the company's" if n == 1 else "By the companies'") + f" own sentences on the theme: {_and(said)}."]
    if t["industries"]:
        top, rest = t["industries"][:5], t["industries"][5:]
        lines += [Heading("Where they sit on NSE's classification"), "By industry: " + _and([f"{i} ({k})" for i, k in top] + ([f"{len(rest)} more"] if rest else [])) + "."]
    if t["filings"]:
        lines += [Heading("Exchange filings"), f"{t['filings']:,} exchange {'filing' if t['filings'] == 1 else 'filings'} of the last {t['days']} days "
                  f"{'names' if t['filings'] == 1 else 'name'} this theme."]
    lead = ""
    if t["verify"]:
        lead += "<h2>What to check in this theme</h2><ul>" + "".join(f"<li>{_e(v)}</li>" for v in t["verify"]) + "</ul>"
    lead += ("<p>A theme word or a filing alone is not proof of real business. Check the figures, orders and status in the company's own documents. "
             "Information only, not a recommendation.</p>")
    if t["companies"]:
        lead += f"<h2>Companies in {_e(name)}, A to Z</h2><ul>" + "".join(f'<li><a href="/stocks/{_e(s)}">{_e(c)} ({_e(s)})</a></li>' for c, s in t["companies"]) + "</ul>"
    ok = theme_indexed(t)
    ld = [_crumbs(base, [("Discover", "/discover"), (name, "/" + path)]),
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": name, "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, ok, ld), _body(name, lines, NAV, path, lead=lead), "index" if ok else "noindex", title)


def sector_indexed(s: Dict[str, Any]) -> bool:
    """A level of the NSE classification is a search result when it has enough companies and is not the same list as a level above it."""
    return s["n"] >= THEME_MIN and not s["same"]


def render_sector_page(base: str, key: str, pages: Dict[str, Dict[str, Any]], themes: Dict[str, Dict[str, Any]]) -> Rendered:
    """One macro sector, sector or industry of Discover (/discover/<key>): the companies Discover has placed in it, A to Z, with the themes of their own
    presentations. `pages` is board.sector_pages, `themes` board.theme_pages. Only pages that may be indexed are linked. It gives no reading of the
    sector and sets no company before another."""
    s, path = pages[key], f"discover/{key}"
    name, kind, n = s["name"], s["kind"], s["n"]
    said = f"{name} (Macro Sector)" if kind == "macro sector" else f"{name} {kind.title()}"
    title = _title(f"{said}: Listed Indian Companies | {BRAND}", f"{said}: Companies | {BRAND}", said)
    what = f"{n} listed Indian {'company' if n == 1 else 'companies'} on FinLit Discover {'is' if n == 1 else 'are'} in NSE's {name} {kind}."
    desc = _fit(what, "With the themes of their own investor presentations.", "Information only.")
    lines: List[str] = [what, "Discover holds the companies whose newest investor presentation, filed with NSE, names one of its themes, so this is not every listed company of the "
                        f"{kind}."]
    if s["from"]:
        a, b = say_day(_day(s["from"])), say_day(_day(s["to"]))
        lines.append(f"The {'presentation is' if n == 1 else 'presentations are'} dated {a}." if a == b else f"The presentations are dated {a} to {b}.")
    lines += [Heading("How far along they are"), ("By the company's" if n == 1 else "By the companies'") + " own sentences on the main theme: "
              + _and([f"{k} {x if x.startswith('MoU') else x.lower()}" for x, k in s["stages"]]) + "."]

    def item(name: str, k: int, to: str, ok: bool) -> str:
        return "<li>" + (f'<a href="/discover/{_e(to)}">{_e(name)}</a>' if ok else _e(name)) + f" ({k})</li>"
    lead = ""
    if s["same"]:
        top = pages[s["same"]]
        lead += f'<p>These are the same companies as in the {_e(top["kind"])} <a href="/discover/{_e(s["same"])}">{_e(top["name"])}</a>.</p>'
    if s["down"]:
        kinds = {pages[d]["kind"] for d in s["down"]}
        lead += (f"<h2>{'Sectors' if kinds == {'sector'} else 'Industries' if kinds == {'industry'} else 'Sectors and industries'} in {_e(name)}</h2><ul>"
                 + "".join(item(pages[d]["name"], pages[d]["n"], d, sector_indexed(pages[d])) for d in s["down"]) + "</ul>")
    if s["themes"]:
        lead += ("<h2>Their main themes</h2><ul>" + "".join(item(label, k, f"themes/{slug}", slug in themes and theme_indexed(themes[slug])) for label, slug, k in s["themes"]) + "</ul>")
    lead += "<p>A theme word is not proof of real business. Check the figures and status in the company's own documents. Information only, not a recommendation.</p>"
    lead += f"<h2>Companies in {_e(name)}, A to Z</h2><ul>" + "".join(f'<li><a href="/stocks/{_e(x)}">{_e(c)} ({_e(x)})</a></li>' for c, x in s["companies"]) + "</ul>"
    trail = [("Discover", "/discover")] + [(pages[u]["name"], f"/discover/{u}") for u in s["up"] if not pages[u]["same"]] + [(name, "/" + path)]
    ok = sector_indexed(s)
    ld = [_crumbs(base, trail), {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{name} ({kind})", "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, ok, ld), _body(name, lines, NAV, path, lead=lead), "index" if ok else "noindex", title)


# Discover's addresses with nothing of their own to say to a search engine: (heading, what the page is, the address it belongs under). They stay open and their
# links may be followed.
DISCOVER_PLAIN = {
    "companies": ("All companies on Discover", "Every company placed in Discover, in one table with ready-made views and filters.", None),
    "industries": ("Sectors on Discover", "The companies of Discover by NSE macro sector, sector and industry.", ("Sectors", "/discover/sectors")),
    "changes/order-book": ("Order book (₹)", "Order books from full company briefs, each with its value, its date and the page of the filing it is on.", ("What changed", "/discover/changes")),
    "changes/plans": ("Guidance and dated plans", "Guidance and dated plans from full company briefs, each with its date and the page of the filing it is on.", ("What changed", "/discover/changes")),
}
DISCOVER_RESULTS = ("Earnings calls on Discover", "What management said on its latest results call, by topic.", ("Earnings calls", "/discover/calls"))


def _discover_page(base: str, path: str, title: str, desc: str, h1: str, trail: List[Tuple[str, str]], lines: List[str], lead: str, ok: bool) -> Rendered:
    """A page of Discover from its parts; one that is not for search (`ok` False) still lets its links be followed."""
    ld = [_crumbs(base, [("Discover", "/discover"), *trail, (h1, "/" + path)]), {"@context": "https://schema.org", "@type": "CollectionPage", "name": h1, "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, ok, ld, follow=not ok), _body(h1, lines, NAV, path, lead=lead), "index" if ok else "noindex", title, follow=not ok)


def render_discover_plain(base: str, path: str) -> Rendered:
    h1, what, up = DISCOVER_PLAIN.get(path[len("discover/"):], DISCOVER_RESULTS)
    return _discover_page(base, path, _title(f"{h1} | {BRAND}"), _fit(what, "Information only."), h1, [up] if up else [], [what], "", False)


def _of_sectors(rows: List[Tuple[str, int]], levels: Dict[str, Dict[str, Any]]) -> str:
    """How many of a page's companies are in each NSE macro sector, each a link where that sector's page is in search."""
    from .discovery.board import slug_of
    if not rows:
        return ""
    key = {name: f"sectors/{slug_of(name)}" for name, _ in rows}
    return "<h2>By NSE macro sector</h2><ul>" + "".join("<li>" + (f'<a href="/discover/{_e(key[m])}">{_e(m)}</a>' if key[m] in levels and sector_indexed(levels[key[m]]) else _e(m)) + f" ({k:,})</li>"
                                                       for m, k in rows) + "</ul>"


def group_indexed(g: Dict[str, Any]) -> bool:
    """A filing group or a call topic with enough companies; two groups never (board.GROUPS_NOT_FOR_SEARCH)."""
    return g["n"] >= THEME_MIN and g.get("search", True)


def render_group(base: str, key: str, g: Dict[str, Any], levels: Dict[str, Dict[str, Any]]) -> Rendered:
    """One filing group of What changed (/discover/changes/<key>), from board.group_pages: who filed, how often, the newest filings with the exchange's document,
    and the companies A to Z."""
    name, n, path = g["label"], g["n"], f"discover/changes/{key}"
    who = f"{n:,} listed Indian {'company' if n == 1 else 'companies'}" if n else "No company"
    # a filing is sorted by its words, and can be sorted wrongly or say the opposite (a penalty set aside): what was filed, never that it happened
    what = f"{who} on FinLit Discover made {'at least one' if n else 'an'} exchange filing in the last {g['days']} days that FinLit sorts under {name}."
    lines = [what]
    if n:
        lines.append(f"They made {g['filings']:,} such exchange {'filing' if g['filings'] == 1 else 'filings'}. FinLit sorts each filing by NSE's category and the words of its headline, so one can be sorted wrongly.")
    lead = ""
    if g["latest"]:
        lead += "<h2>The newest filings</h2><ul>" + "".join(f'<li>{_e(say_day(_day(d)))}: <a href="/stocks/{_e(s)}">{_e(c)}</a>' + (f' (<a href="{_e(u)}" rel="nofollow noopener">filing</a>)' if u else "") + "</li>"
                                                            for d, c, s, u in g["latest"]) + "</ul>"
    lead += _of_sectors(g["sectors"], levels)
    lead += "<p>A filing's group says what it is about, not how large or important it is. Read the filing itself. Information only, not a recommendation.</p>"
    if n:
        lead += "<h2>The companies, A to Z</h2><ul>" + "".join(f'<li><a href="/stocks/{_e(s)}">{_e(c)} ({_e(s)})</a></li>' for c, s in g["companies"]) + "</ul>"
    return _discover_page(base, path, _title(f"{name}: Filings of the Last {g['days']} Days | {BRAND}", f"{name} | {BRAND}"), _fit(what, "With the newest filings and the companies A to Z.", "Information only."),
                          name, [("What changed", "/discover/changes")], lines, lead, group_indexed(g))


CHANGES_DESC = "Order wins, new capacity, acquisitions, fund raising, credit ratings and more: what listed Indian companies filed in the last {days} days. Information only."


def render_changes(base: str, groups: Dict[str, Dict[str, Any]]) -> Rendered:
    """Discover's What changed view: the filing groups with their counts."""
    days = next(iter(groups.values()))["days"]
    lines = [f"The exchange filings of the last {days} days by the companies on FinLit Discover, in {len(groups)} groups. A company can be in more than one group."]
    lead = "<h2>The groups</h2><ul>" + "".join("<li>" + (f'<a href="/discover/changes/{k}">{_e(g["label"])}</a>' if group_indexed(g) else _e(g["label"])) + f": {g['n']:,} {'company' if g['n'] == 1 else 'companies'}, "
                                               f"{g['filings']:,} {'filing' if g['filings'] == 1 else 'filings'}</li>" for k, g in groups.items()) + "</ul>"
    return _discover_page(base, "discover/changes", f"What Changed: Filings of Listed Indian Companies | {BRAND}", CHANGES_DESC.format(days=days), "What changed", [], lines, lead,
                          any(group_indexed(g) for g in groups.values()))


def render_sectors_view(base: str, levels: Dict[str, Dict[str, Any]]) -> Rendered:
    """Discover's Sectors view: every macro sector with what is right below it (board.sector_pages), A to Z."""
    tops = sorted((k for k, s in levels.items() if not s["up"]), key=lambda k: levels[k]["name"].lower())
    n = sum(levels[k]["n"] for k in tops)

    def item(k: str) -> str:
        s = levels[k]
        return (f'<a href="/discover/{_e(k)}">{_e(s["name"])}</a>' if sector_indexed(s) else _e(s["name"])) + f" ({s['n']:,})"
    lead = "<h2>Macro sectors, A to Z</h2><ul>" + "".join(f"<li>{item(k)}" + (": " + ", ".join(item(d) for d in levels[k]["down"]) if levels[k]["down"] else "") + "</li>" for k in tops) + "</ul>"
    desc = f"{n:,} listed Indian companies on FinLit Discover by NSE macro sector, sector and industry. Information only."
    lines = [f"{n:,} listed Indian companies on FinLit Discover, by NSE's own classification: {len(tops)} macro sectors, each with its sectors or industries. The figure beside a name is its number of companies on Discover."]
    return _discover_page(base, "discover/sectors", f"NSE Sectors and Industries: Listed Indian Companies | {BRAND}", desc, "Sectors", [], lines, lead, n >= THEME_MIN)


def render_calls(base: str, c: Dict[str, Any]) -> Rendered:
    """Discover's Earnings calls view (sources.topic_pages): the topics with their counts."""
    k, topics = c["companies"], c["topics"]
    lines = [f"The newest earnings-call transcript of {k:,} listed Indian companies, filed with NSE in the last {c['days']} days" + (f" (newest {say_day(_day(c['newest']))})" if c["newest"] else "")
             + f", sorted into {len(topics)} topics by the keywords in it. A company can be in more than one topic."]
    lead = "<h2>The topics</h2><ul>" + "".join("<li>" + (f'<a href="/discover/calls/{_e(slug)}">{_e(t["label"])}</a>' if group_indexed(t) else _e(t["label"])) + f": {t['n']:,} {'company' if t['n'] == 1 else 'companies'}, "
                                               f"{t['figures']:,} with a figure</li>" for slug, t in topics.items()) + f"</ul><p>{_e(CALLS_CHECK)}</p>"
    return _discover_page(base, "discover/calls", f"Indian Earnings Calls by Topic | {BRAND}",
                          f"The newest earnings calls of {k:,} listed Indian companies, sorted into {len(topics)} topics. Information only.", "Earnings calls", [], lines, lead, k >= THEME_MIN)


CALLS_CHECK = "A topic on a call is not proof of business: check the figures in the call or filing itself. Information only, not a recommendation."


def render_topic(base: str, slug: str, t: Dict[str, Any], levels: Dict[str, Dict[str, Any]]) -> Rendered:
    """One topic of the earnings calls (/discover/calls/<slug>): counts over the stored transcripts, the keywords that place a call in it and what to check."""
    name, n, path = t["label"], t["n"], f"discover/calls/{slug}"
    what = f"{name}: {n:,} listed Indian {'company names' if n == 1 else 'companies name'} its keywords on {'its' if n == 1 else 'their'} newest earnings call."
    lines = [what]
    if n:
        lines.append(f"{t['figures']:,} of them {'gives' if t['figures'] == 1 else 'give'} a figure in the same sentence as a keyword. A call is in the topic when it names 2 different keywords or repeats them 5 times.")
        if t["from"]:
            a, b = say_day(_day(t["from"])), say_day(_day(t["to"]))
            lines.append(f"The transcripts were filed with NSE {'on ' + a if a == b else f'from {a} to {b}'}.")
        said = [f"{k:,} {w.lower()}" for w, k in t["tones"].items() if k]
        if said:
            lines += [Heading("The tone of these calls"), f"By the finance words of each whole call: {_and(said)}. It describes the wording, not the business."]
    lead = "<h2>The keywords</h2><ul>" + "".join(f"<li>{_e(k)}</li>" for k in t["keywords"]) + "</ul>"
    if t["verify"]:
        lead += "<h2>What to check</h2><ul>" + "".join(f"<li>{_e(v)}</li>" for v in t["verify"]) + "</ul>"
    lead += _of_sectors(t["sectors"], levels) + f"<p>{_e(CALLS_CHECK)}</p>"
    return _discover_page(base, path, _title(f"{name}: Indian Earnings Calls | {BRAND}", f"{name}: Earnings Calls | {BRAND}", f"{name} | {BRAND}"),
                          _fit(what, "How many give a figure, and what to check.", "Information only."), name, [("Earnings calls", "/discover/calls")], lines, lead, group_indexed(t))


def render_etf(base: str, r: Dict[str, Any]) -> Rendered:
    """One ETF (/etfs/<symbol>): its name, fund house, category and the latest price and returns the stored data holds, as its page shows them.
    Task #665 (part 7): the page's own words (etf_facts) say every stored figure of the ETF, so the page is more than the site's shared links."""
    sym = str(r["symbol"]).upper()
    name, house, cat = r.get("display_name") or sym, r.get("fund_house"), r.get("category_label")
    path = f"etfs/{sym}"
    title = _title(f"{name} ({sym}): Price, Returns and Risk | {BRAND}", f"{name} ({sym}) | {BRAND}", f"{sym} ETF | {BRAND}")
    what = f"{name} ({sym}) is " + (f"{'an' if cat and cat[:1].lower() in 'aeiou' else 'a'} {cat} exchange-traded fund" if cat else "an exchange-traded fund") + (f" from {house}." if house else ".")
    price, day = _num(r.get("price")), r.get("price_date")
    price_txt = f"Last price {_rs(price)} on {say_day(_day(day))}." if price and day else ""
    one_year = _num(r.get("ret_1y"))
    desc = _fit(what, price_txt, f"1-year return {_pct(one_year)}." if one_year is not None and abs(one_year) >= 0.005 else "", "Price, returns, risk and holdings.",
                "Information only.")
    facts, own, used = etf_facts(r)
    ld = [_crumbs(base, [("ETFs", "/etfs"), (name, "/" + path)]),
          {"@context": "https://schema.org", "@type": "InvestmentFund", "name": name, "url": f"{base}/{path}", "description": desc, **({"provider": {"@type": "Organization", "name": house}} if house else {})}]
    card = share_pictures.etf(sym, name, cat, house, r.get("isin"), _num(r.get("ter")), _day(r.get("ter_date")))
    return Rendered(200, _head(base, path, title, desc, True, ld, "article", share_pictures.address(card)),
                    _body(name, [x for x in [what, price_txt] + facts if x], NAV, path, lead=own + f"<p>{_e(FUND_NOTE)}</p>", lead_links=used), "index", title, card=card)


# Task #665 (part 8): the IPO page's own words, each a figure of THIS issue from the record its page reads (ipoapi.row), with its date. Never the grey
# market premium or a verdict (the record carries both for other screens; a test keeps them off this page), never a view on applying.
IPO_STATUS = {"upcoming": "The issue has not opened for bids yet.", "open": "The issue is open for bids until {close}.",
              "closed": "Bidding closed on {close}; the timetable gives {listing} as the listing date.",
              "not_listed": "Bidding closed on {close}, and no listing has been recorded since.", "withdrawn": "The issue was withdrawn."}
IPO_CATS = (("subQib", "qualified institutional buyers", "qib-qualified-institutional-buyer"), ("subNii", "non-institutional investors", "nii-non-institutional-investor-or-hni"),
            ("subRetail", "retail individual investors", "rii-retail-individual-investor"))


def _vs_issue(v: Optional[float]) -> str:
    """5.0 -> "5.00% above the issue price"; -3.2 -> "3.20% below the issue price"; 0 -> "at the issue price"."""
    if v is None:
        return ""
    return "at the issue price" if round(v, 2) == 0 else f"{abs(v):.2f}% {'above' if v > 0 else 'below'} the issue price"


def ipo_facts(r: Dict[str, Any]) -> Tuple[List[str], str, Tuple[str, ...]]:
    """(sentences, own HTML with links, the addresses it links) for /ipo/<id>, from the record the IPO page reads."""
    out: List[str] = []
    st = str(r.get("status") or "")
    close, listing = say_day(_day(r.get("closeDate"))), say_day(_day(r.get("listingDate")))
    line = IPO_STATUS.get(st, "")
    if line and ("{close}" not in line or close) and ("{listing}" not in line or listing):
        out.append(line.format(close=close, listing=listing))
    kind, exch = str(r.get("kind") or "").strip(), [str(x) for x in r.get("exchanges") or [] if x]
    if kind or exch:
        where = " and ".join(exch)
        verb = "listed on" if st == "listed" else "to list on"
        out.append(f"{'A ' + kind.lower() + ' issue' if kind else 'The issue'}" + (f", {verb} {where}" if where else "") + ".")
    size, fresh, ofs = _num(r.get("issueSizeCr")), _num(r.get("freshCr")), _num(r.get("ofsCr"))
    cr = lambda v: f"₹{inr(v, 2 if v < 100 else 0)} crore"   # noqa: E731
    if size and fresh and ofs:
        out.append(f"Of the {cr(size)}, {cr(fresh)} is a fresh issue of shares and {cr(ofs)} an offer for sale by existing shareholders.")
    elif size and fresh and not ofs:
        out.append("All of it is a fresh issue of shares; no existing shareholder sells in the offer.")
    elif size and ofs and not fresh:
        out.append("All of it is an offer for sale by existing shareholders; the company raises no new money.")
    lot, least = _num(r.get("lotSize")), _num(r.get("minAmount"))
    if lot:
        out.append(f"Shares are bid for in lots of {inr(lot)}" + (f"; the smallest application comes to {_rs(least)}" if least else "") + ".")
    out.append(Heading("Subscription"))
    cats = [(lbl, _num(r.get(k)), term) for k, lbl, term in IPO_CATS if _num(r.get(k)) is not None]
    if cats:
        out.append("Subscription by investor category: " + "; ".join(f"{lbl} {v:.2f} times" for lbl, v, _ in cats) + ".")
    out.append(Heading("Listing and trading"))
    d1 = r.get("day1") or {}
    if st == "listed" and listing:
        lp, pct_open = _num(r.get("listingPrice")), _num(r.get("listingPct"))
        hi, lo, cl, pct_close = _num(d1.get("high")), _num(d1.get("low")), _num(r.get("listingClose")), _num(r.get("listingClosePct"))
        bits = ([f"opened at {_rs(lp)}" + (f", {_vs_issue(pct_open)}" if pct_open is not None else "")] if lp else []) \
            + ([f"traded between {_rs(lo)} and {_rs(hi)}"] if lo and hi and d1 else []) \
            + ([f"closed at {_rs(cl)}" + (f", {_vs_issue(pct_close)}" if pct_close is not None else "")] if cl else [])
        if bits:
            src = f" ({d1['source']}'s file for the day)" if d1.get("source") else ""
            out.append(f"On its listing day, {listing}, the share " + ", ".join(bits[:-1]) + (" and " if len(bits) > 1 else "") + bits[-1] + src + ".")
    last, last_day, since = _num(r.get("lastClose")), _day(r.get("lastDay")), _num(r.get("sinceIpoPct"))
    if last and last_day and since is not None:
        out.append(f"Its last close in FinLit's data, {_rs(last)} on {say_day(last_day)}, is {_vs_issue(since)}"
                   + (" (prices adjusted for splits and bonuses since listing)." if r.get("adjustedBy") else "."))
    nse, bse = r.get("nse"), r.get("bse")
    if nse or bse:
        out.append("It trades " + " and ".join(x for x in (f"on the NSE as {nse}" if nse else "", f"on the BSE as {bse}" if bse else "") if x) + ".")
    more = r.get("more") or {}
    iss, tt, ppl, co = more.get("issue") or {}, more.get("timetable") or {}, more.get("people") or {}, more.get("company") or {}
    out.append(Heading("From the offer document"))
    if co.get("fullName") or co.get("city"):
        out.append(f"{co.get('fullName') or r.get('name')}" + (f" is based in {co['city']}." if co.get("city") else " is the company behind the issue."))
    steps = [(f"anchor bids on {say_day(_day(tt.get('anchorBid')))}" if _day(tt.get("anchorBid")) else ""),
             (f"allotment on {say_day(_day(tt.get('allotment')))}" if _day(tt.get("allotment")) else ""),
             (f"refunds on {say_day(_day(tt.get('refunds')))}" if _day(tt.get("refunds")) else ""),
             (f"shares credited on {say_day(_day(tt.get('credit')))}" if _day(tt.get("credit")) else ""),
             (f"listing on {say_day(_day(tt.get('listing')))}" if _day(tt.get("listing")) else "")]
    steps = [x for x in steps if x]
    if len(steps) >= 2:
        out.append("Timetable from the offer document: " + "; ".join(steps) + ".")
    fv, total, new_sh, old_sh = _num(iss.get("faceValue")), _num(iss.get("totalShares")), _num(iss.get("freshShares")), _num(iss.get("ofsShares"))
    if fv:
        out.append(f"Face value {_rs(fv)} a share.")
    if total:
        out.append(f"The issue offers {inr(total)} shares" + (f": {inr(new_sh)} new and {inr(old_sh)} sold by existing shareholders." if new_sh and old_sh else "."))
    pre, post = _num(iss.get("promoterPre")), _num(iss.get("promoterPost"))
    if pre is not None and post is not None:
        out.append(f"The offer document puts the promoters' holding at {pre:.2f}% of the company before the issue and {post:.2f}% after it.")
    at = f"At {_rs(r['issuePrice'])} a share" if _num(r.get("issuePrice")) else "At the issue price"
    mcap = _num(iss.get("marketCapCr"))
    if mcap:
        out.append(f"{at} the company is valued at ₹{inr(mcap, 0 if mcap >= 100 else 2)} crore.")
    pe, eps, pe2, eps2 = _num(iss.get("pe")), _num(iss.get("eps")), _num(iss.get("postPe")), _num(iss.get("epsPost"))
    if pe and eps:
        out.append(f"{at}, the price to earnings ratio is {pe:.2f} on earnings per share of {_rs(eps)} before the issue"
                   + (f", and {pe2:.2f} on {_rs(eps2)} after it." if pe2 and eps2 else "."))
    objs = [o for o in more.get("objects") or [] if isinstance(o, dict) and str(o.get("label") or "").strip()][:5]
    if objs:
        out.append("What the company says the money is for: " + "; ".join(
            str(o["label"]).strip().rstrip(".")[:140] + (f" (₹{inr(_num(o['amountCr']), 2 if _num(o['amountCr']) < 100 else 0)} crore)" if _num(o.get("amountCr")) else "")
            for o in objs) + ".")
    lead_mgrs = [str(x).strip() for x in ppl.get("leadManagers") or [] if str(x).strip()][:6]
    if lead_mgrs:
        out.append(f"Book running lead manager{'s' if len(lead_mgrs) > 1 else ''}: {', '.join(lead_mgrs)}.")
    if str(ppl.get("registrar") or "").strip():
        out.append(f"Registrar: {str(ppl['registrar']).strip()}.")
    own, used = "", []
    docs = [(lbl, str(u)) for k, lbl in (("rhp", "red herring prospectus (RHP)"), ("drhp", "draft red herring prospectus (DRHP)"), ("prospectus", "prospectus"))
            for u in [(more.get("documents") or {}).get(k)] if u and str(u).startswith("https://")]
    if docs:
        own += "<p>Offer documents: " + ", ".join(f'<a href="{_e(u)}" rel="nofollow noopener">{_e(lbl)}</a>' for lbl, u in docs) + ".</p>"
    sym = r.get("symbol")
    if r.get("companyPage") and sym:
        u = f"/stocks/{quote(str(sym), safe='&')}"      # M&M: the "&" as the company's own address, the sitemap and the other links write it
        own += f'<p>FinLit\'s company report on it: <a href="{_e(u)}">{_e(r.get("name") or sym)}</a>, from its filings.</p>'
        used.append(u)
    board = "sme-ipo" if str(r.get("board") or "").lower() == "sme" else "mainboard-ipo"
    terms = ["ipo-initial-public-offering", board, "book-building" if "book" in kind.lower() else "", "price-band-floor-price-and-cap-price" if r.get("priceLow") and r.get("priceHigh") else "",
             "issue-price", "lot-size-market-lot" if lot else "", "fresh-issue" if fresh else "", "offer-for-sale-ofs" if ofs else "",
             "subscription-times-subscribed" if _num(r.get("subscription")) or cats else ""] + [t for _, _, t in cats] + \
            ["listing-date-and-listing-gain" if st == "listed" or listing else "", "rhp-red-herring-prospectus"]
    terms = list(dict.fromkeys(t for t in terms if t and t in TERMS))
    if terms:
        own += "<p>Terms on this page, explained in the FinLit glossary: " + ", ".join(_term_link(t, TERMS[t]["term"]) for t in terms) + ".</p>"
        used += [f"/glossary/{t}" for t in terms]
    return _parts(out), own, tuple(used)


def render_ipo(base: str, ig_id: int, r: Dict[str, Any]) -> Rendered:
    """One IPO (/ipo/<id>): its board, sector, dates, price band, size and subscription, from the IPO record its page reads (finlit/ipoapi.py).
    Task #665 (part 8): the page's own words (ipo_facts) say every figure of the issue, so the page is more than the site's shared links."""
    name = str(r.get("name") or "").strip() or f"IPO {ig_id}"
    path = f"ipo/{ig_id}"
    board = "SME" if str(r.get("board") or "").lower() == "sme" else "mainboard"
    title = _title(f"{name} IPO: Price Band, Dates and Subscription | {BRAND}", f"{name} IPO: Dates and Price Band | {BRAND}", f"{name} IPO | {BRAND}")
    opened, closed, listed_on = (say_day(_day(r.get(k))) for k in ("openDate", "closeDate", "listingDate"))
    lo, hi, issue = _num(r.get("priceLow")), _num(r.get("priceHigh")), _num(r.get("issuePrice"))
    band = f"price band {_rs(lo)} to {_rs(hi)}" if lo and hi and lo != hi else (f"issue price {_rs(issue or hi or lo)}" if (issue or hi or lo) else "")
    size, sub = _num(r.get("issueSizeCr")), _num(r.get("subscription"))
    lp = _num(r.get("listingPrice")) if r.get("status") == "listed" else None
    facts = [x for x in (f"bidding {opened} to {closed}" if opened and closed else "", band, f"issue size ₹{inr(size, 2 if size < 100 else 0)} crore" if size else "",
                         f"subscribed {sub:.2f} times" if sub else "", f"listed on {listed_on} at {_rs(lp)}" if lp and listed_on else "") if x]
    desc = _clip(f"{name} IPO ({board}" + (f", {r['sector']}" if r.get("sector") else "") + "): " + (", ".join(facts) + ". " if facts else "")
                 + "Timetable, subscription by category, listing and offer documents.")
    more, own, used = ipo_facts(r)
    # task #913: the first paragraph answers "what is this IPO, when, at what price?" in full sentences (it was the name and the board alone)
    first = f"{name} IPO is {'an' if board == 'SME' else 'a'} {board} share issue" + (f" in {r['sector']}" if r.get("sector") else "")
    first += (f", with bidding from {opened} to {closed}" if opened and closed else "")
    first += (f", at {band.replace('price band', 'a price band of').replace('issue price', 'an issue price of')} a share." if band else ".")
    said = [first] + ([f"The issue size is ₹{inr(size, 2 if size < 100 else 0)} crore."] if size else []) + ([f"It was subscribed {sub:.2f} times."] if sub else [])
    said += [f"It listed on {listed_on} at {_rs(lp)}."] if lp and listed_on else []
    if more and IPO_STATUS.get(str(r.get("status") or "")) and not isinstance(more[0], Heading):   # where the issue stands (ipo_facts says it first)
        said.append(more.pop(0))
    paras = [" ".join(said)] + more + [Heading("What the page shows"),
        "The page shows the timetable, the subscription of each investor category, the reservation, the listing and the offer documents, each with its source."]
    year = str(r.get("openDate") or r.get("listingDate") or "")[:4]        # task #921 (PR D): its year's page, by the rule of ipoyears.years_of
    ld = [_crumbs(base, [("IPO", "/ipo")] + ([(f"IPO list {year}", f"/ipo/year/{year}")] if IPO_YEAR.match(year) else []) + [(f"{name} IPO", "/" + path)])]
    card = share_pictures.ipo(ig_id, name, r, *(_day(r.get(k)) for k in ("openDate", "closeDate", "listingDate")))
    return Rendered(200, _head(base, path, title, desc, True, ld, "article", share_pictures.address(card)),
                    _body(f"{name} IPO", paras, NAV, path, lead=own + f"<p>{_e(IPO_NOTE)}</p>", lead_links=used), "index", title, card=card)


MONTH_NAMES = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def ipo_when(r: Dict[str, Any]) -> str:
    """Where an issue of ipoyears stands, in a few words with its date: "listed 10 Nov 2026", "bidding 3 Nov 2026 to 5 Nov 2026", "withdrawn"."""
    opened, closed, listed = (say_day(_day(r[k])) for k in ("open", "close", "listing"))
    if r["status"] == "withdrawn":
        return "withdrawn"
    if r["status"] == "listed":
        return f"listed {listed}" if listed else "listed"
    return f"bidding {opened} to {closed}" if opened and closed else (f"bidding from {opened}" if opened else "dates not announced yet")


def ipo_item(r: Dict[str, Any]) -> str:
    return f'<li><a href="/ipo/{r["id"]}">{_e(r["name"])}</a> · {"SME" if r["sme"] else "Mainboard"}, {_e(ipo_when(r))}</li>'


def render_ipo_year(base: str, year: str, years: Dict[str, List[Dict[str, Any]]]) -> Rendered:
    """/ipo/year/<year> (task #921, ipoyears.held): every issue whose bidding opened that year, by month, newest first, each a link. No price or gain."""
    rows, path = years[year], f"ipo/year/{year}"
    n, sme = len(rows), sum(1 for r in rows if r["sme"])
    kinds = _and([f"{k} {w}" for k, w in ((n - sme, "mainboard"), (sme, "SME")) if k])
    title = _title(f"IPO List {year}: All {n} Mainboard and SME Issues | {BRAND}", f"IPO List {year} | {BRAND}")
    first = f"FinLit's IPO record has {n} {'issue' if n == 1 else 'issues'} that opened for bids in {year}: {kinds}."
    desc = _fit(first, "Open any for its dates, price band, subscription and listing.", "Information only.")
    months: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        months.setdefault(r["day"][:7], []).append(r)
    lead = "".join(f"<h2>{MONTH_NAMES[int(m[5:7]) - 1]} {year} ({len(v)})</h2><ul>" + "".join(ipo_item(r) for r in v) + "</ul>" for m, v in months.items())
    known = [y for y in years if y]
    others = [y for y in known if y != year]
    lead += ("<h2>Other years</h2><ul>" + "".join(f'<li><a href="/ipo/year/{y}">IPO list {y}</a> ({len(years[y])})</li>' for y in others) + "</ul>") if others else ""
    paras = [first, "Each name opens the issue's page: its timetable, price band, subscription by investor category, listing and offer documents, each with its source.",
             "The months go by the day bidding opened, newest first. The list is not a ranking."]
    if year == min(known):
        paras.append(f"The record begins in {MONTH_NAMES[int(rows[-1]['day'][5:7]) - 1]} {year}, so earlier issues are not in it.")
    ld = [_crumbs(base, [("IPO", "/ipo"), (f"IPO list {year}", "/" + path)]),
          {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "url": f"{base}/{path}", "description": desc}]
    return Rendered(200, _head(base, path, title, desc, True, ld), _body(f"IPO list {year}", paras, NAV, path, lead=lead + f"<p>{_e(IPO_NOTE)}</p>"), "index", title)


def render_sector(base: str, slug: str, row: Dict[str, Any], kind: str) -> Rendered:
    """One sector or industry group (/sectors/<slug>): its own name in the head; noindex, as the page is for Gold members (a lock below Gold)."""
    name = str(row.get("name") or slug.replace("-", " ").title())
    n = row.get("stocks_counted") or row.get("stocks_listed")
    title = f"{name}: NSE {kind} | {BRAND}"
    desc = _fit(f"{name} on NSE" + (f", {n} stocks" if isinstance(n, int) and n else "") + f": what its stocks are doing, a year of readings and how it compares with the other {kind} groups.",
                "For Gold members.")
    return _kept_out(base, f"sectors/{slug}", title, desc, name, [desc, SECTOR_NOTE], [("Sectors", "/sectors"), (name, f"/sectors/{slug}")])


SI_KIND = {"person": "a person", "firm": "a company or fund"}
SI_FREE = ("key", "name", "kind", "companies", "valueCr", "valueNote", "top", "changes")      # the fields of a row on the list open to everyone
# with its place on that list by value (rank of `of` names, kindRank of kindOf people or companies and funds), worked out from the same rows
SI_TERMS = ("shareholding-pattern", "promoter", "market-capitalisation-market-cap", "portfolio")


def _nth(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _and(items: List[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def _si_changes(c: Any) -> str:
    """The year's changes as the list says them: "1 newly named, 9 stakes down and 1 no longer named"; "" when none."""
    c = c if isinstance(c, dict) else {}
    parts = []
    for k, one, many in (("new", "newly named", "newly named"), ("added", "stake up", "stakes up"), ("reduced", "stake down", "stakes down"),
                         ("exited", "no longer named", "no longer named")):
        n = c.get(k)
        if isinstance(n, int) and not isinstance(n, bool) and n > 0:
            parts.append(f"{n} {one if n == 1 else many}")
    return _and(parts)


def superinvestor_rows(d: Dict[str, Any], key: str) -> List[Dict[str, Any]]:
    """The list's rows (SI_FREE fields only) of the names tracked investor `key` files under, each with its place on the list by value today: `rank` of
    the `of` names, and `kindRank` of the `kindOf` people (or companies and funds). The order is the list's own (superinvestors.summary)."""
    marks, invs = d.get("trackedNames") or {}, d.get("investors") or {}
    order = [x for x in sorted(invs.values(), key=lambda x: (-(_num(x.get("valueCr")) or 0), str(x.get("name")))) if _num(x.get("valueCr"))]
    place = {x.get("key"): i + 1 for i, x in enumerate(order)}
    kind_place: Dict[Any, int] = {}
    counted: Dict[Any, int] = {}
    for x in order:
        counted[x.get("kind")] = counted.get(x.get("kind"), 0) + 1
        kind_place[x.get("key")] = counted[x.get("kind")]
    kinds: Dict[Any, int] = {}
    for x in invs.values():
        kinds[x.get("kind")] = kinds.get(x.get("kind"), 0) + 1
    out = []
    for fk, m in marks.items():
        x = invs.get(fk)
        if (m or {}).get("key") == key and isinstance(x, dict):
            out.append({**{k: x.get(k) for k in SI_FREE}, "rank": place.get(x.get("key")), "of": len(invs), "kindRank": kind_place.get(x.get("key")),
                        "kindOf": kinds.get(x.get("kind"))})
    return out


def superinvestor_names(name: str, rows: Optional[List[Dict[str, Any]]], prices_at: Any) -> Tuple[str, Tuple[str, ...]]:
    """Task #665 part 9: what the list open to everyone (/api/superinvestors, the All named holders tab) says about each name a tracked investor files under:
    the name as the filings write it, person or company, the companies named, their value, its place on the list by value, the year's changes and the
    largest stakes by value. Only those fields (SI_FREE and the place); never the Gold portfolio, its sectors, its moves or the grouped totals. `rows`
    None: no stored copy, nothing said."""
    if rows is None:
        return "", ()
    day = say_day(_day(prices_at))
    if not rows:
        return (f"<p>None of the names {_e(name)} files under is named in two or more companies in the stored filings, so the list of named holders, "
                "open to everyone, has no row for them yet.</p>"), ()
    used: List[str] = []
    items = []
    for r in sorted(rows, key=lambda x: (-(_num(x.get("valueCr")) or 0), str(x.get("name")))):
        n, v = r.get("companies"), _num(r.get("valueCr"))
        bits = f"“{_e(r.get('name'))}”" + (f" ({SI_KIND[r['kind']]})" if r.get("kind") in SI_KIND else "")
        if isinstance(n, int) and n:
            bits += f": named with 1% or more in {n} listed {'company' if n == 1 else 'companies'}"
            bits += (f", worth ₹{inr(v)} crore at the prices of {day}." if v and day else ", with no market value for the stakes today." if v is None else ".")
        else:
            bits += "."
        if r.get("valueNote"):
            bits += " " + _e(str(r["valueNote"]).strip())
        rank, of, krank, kof = (r.get(x) for x in ("rank", "of", "kindRank", "kindOf"))
        if all(isinstance(x, int) and x > 0 for x in (rank, of)):
            bits += f" By the value of its stakes today it is {_nth(rank)} of the {inr(of)} names on the list"
            bits += (f", and {_nth(krank)} of the {inr(kof)} {'people' if r['kind'] == 'person' else 'companies and funds'}." if r.get("kind") in SI_KIND
                     and all(isinstance(x, int) and x > 0 for x in (krank, kof)) else ".")
        ch = _si_changes(r.get("changes"))
        bits += f" The year's changes under this name: {ch}." if ch else " No changes in the year under this name."
        top = []
        for t in (r.get("top") or [])[:3]:
            sym = str(t.get("symbol") or "")
            if not re.fullmatch(r"[A-Z0-9&_.-]{1,20}", sym):
                continue
            w = _num(t.get("weightPct"))
            u = f"/stocks/{sym}"
            top.append(f'<a href="{_e(u)}">{_e(short_name(str(t.get("name") or sym)))}</a>' + (f" ({w:.0f}% of the value)" if w is not None else ""))
            used.append(u)
        if top:
            bits += " The largest by value: " + _and(top) + "."
            if isinstance(n, int) and n > len(top):
                rest = n - len(top)
                bits += (" The other company named under this name, with the stake in it, is in the full portfolio, part of Gold." if rest == 1 else
                         f" The other {rest} companies named under this name, with the stake in each, are in the full portfolio, part of Gold.")
        items.append(f"<li>{bits}</li>")
    many = len(rows) > 1
    own = (f"<p>The list of named holders, open to everyone, marks {len(rows) if many else 'one'} {'names' if many else 'name'} as {_e(name)}'s, "
           f"as the filings write {'them' if many else 'it'}:</p><ul>" + "".join(items) + "</ul>")
    terms = [t for t in SI_TERMS if t in TERMS]
    if terms:
        own += "<p>Terms on this page, explained in the FinLit glossary: " + ", ".join(_term_link(t, TERMS[t]["term"]) for t in terms) + ".</p>"
        used += [f"/glossary/{t}" for t in terms]
    return own, tuple(dict.fromkeys(used))


def render_superinvestor(base: str, key: str, name: str, tracked: bool, by_name: bool = False, facts: Optional[Dict[str, Any]] = None) -> Rendered:
    """A superinvestor's page. A tracked investor (/superinvestors/<key>, chosen by FinLit's editors) is open to search: the head names the investor and what
    the page shows, never a holding. A filed name as written (/superinvestors/name/<key>, or an older /superinvestors/<key>) stays out of search.
    `facts`: the free list's own figures for the filed name of the same key (companies, valueCr, asOf, pricesAt), the ones a visitor below Gold sees on the
    page; never the Gold-only figures of the investor's grouped names. `facts["names"]`: the list's rows (SI_FREE fields only) of the names the investor
    files under, said one by one (task #665 part 9)."""
    path = f"superinvestors/{'name/' if by_name else ''}{key}"
    f = facts or {}
    n, v, day = f.get("companies"), _num(f.get("valueCr")), _day(f.get("pricesAt"))
    figures = (f"{name} is named with 1% or more in {n} listed {'company' if n == 1 else 'companies'}" + (f" (filings to {f['asOf']})" if f.get("asOf") else "")
               + f", worth ₹{inr(v)} crore at the prices of {say_day(day)}.") if isinstance(n, int) and n and v and day else ""
    desc = _fit(figures or f"What {name} holds, from listed companies' shareholding filings: stakes of 1% or more, their value today and the year's moves.",
                "Stakes, their value and the year's moves." if figures else "", "Information only, not advice.")
    trail = [("Superinvestors", "/superinvestors"), (name, "/" + path)]
    if not tracked:
        return _kept_out(base, path, f"{name}: Portfolio | {BRAND}", desc, f"{name}: portfolio", [desc], trail)
    title = _title(f"{name} Portfolio: Stocks Held and Changes | {BRAND}", f"{name} Portfolio | {BRAND}")
    paras = [desc] + ([figures] if figures and figures not in desc else []) + [(f"{name} is one of the investors FinLit's editors track: individuals widely followed as market investors, who are not promoters of the companies shown. "
                    "The page groups the names they file under, checked against the filings."),
             "Companies name every holder of 1% or more in their quarterly shareholding filings; smaller stakes and the prices paid are not in the filings. "
             "The full portfolio, its sectors and the year's changes are for Gold members.", "Describes public filings; not a recommendation. Information only, not investment advice."]
    ld = [_crumbs(base, trail), {"@context": "https://schema.org", "@type": "ProfilePage", "url": f"{base}/{path}", "name": title, "mainEntity": {"@type": "Person", "name": name}}]
    own, used = superinvestor_names(name, f.get("names"), f.get("pricesAt"))
    card = share_pictures.investor(key, name, n if figures else None, f.get("asOf"))      # only what the page itself says
    return Rendered(200, _head(base, path, title, desc, True, ld, "profile", share_pictures.address(card)),
                    _body(f"{name}: portfolio", paras, NAV, path, lead=own, lead_links=used), "index", title, card=card)


def timeline_moved(symbol: str) -> Rendered:
    """Task #752: one company's News sentiments (/timeline/<SYMBOL>) is News & filings for that company over 90 days (a 301)."""
    return moved(f"/news?co={quote(symbol.upper(), safe='')}&range=90")


def render_prism(base: str, symbol: str, name: str) -> Rendered:
    """FinLit Prism for one company (/prism/<symbol>). Noindex, and the head never carries a score: the scores are plan-gated."""
    co = short_name(name)
    desc = _fit(f"FinLit Prism for {co} ({symbol}): the company's financial health in four parts, each with its working.", "Gold members see every company.")
    return _kept_out(base, f"prism/{symbol}", f"{co} FinLit Prism | {BRAND}", desc, f"{co} FinLit Prism", [desc], [("FinLit Prism", "/prism"), (co, f"/prism/{symbol}")])


def _fno_blocks(blocks: List[Dict[str, Any]]) -> str:
    out = []
    for b in blocks:
        if "p" in b:
            out.append(f"<p>{_e(b['p'])}</p>")
        elif "list" in b:
            out.append("<ul>" + "".join(f"<li>{_e(x)}</li>" for x in b["list"]) + "</ul>")
        elif "terms" in b:
            out.append("<dl>" + "".join(f"<dt>{_e(t)}</dt><dd>{_e(d)}</dd>" for t, d in b["terms"]) + "</dl>")
        elif "note" in b:
            out.append(f"<p>{_e(b['note'])}</p>")
        elif "formula" in b:
            out.append(f"<p><code>{_e(b['formula'])}</code> {_e(b.get('what', ''))}</p>")
    return "".join(out)


def render_fno(base: str, slug: str) -> Optional[Rendered]:
    """An F&O Academy lesson or practice tool (/learn/fno-academy/<slug>): its own title and summary, and for a lesson its full text and worked example
    (the same words the page shows). None for an address that is not in the Academy."""
    hit = fno_item(slug)
    if hit is None:
        return None
    kind, x = hit
    a = _data_file("fno_academy.json")
    path = f"learn/fno-academy/{slug}"
    trail = [("Learn", "/learn"), ("F&O Academy", "/learn/fno-academy"), (x["title"], "/" + path)]
    title = _title(f"{x['title']} | F&O Academy | {BRAND}", f"{x['title']} | {BRAND}")
    if kind == "tool":
        # task #665 (13 Dec audit): a tool page said its one line, a link and the lessons' risk line ("This lesson is education only") under a tool.
        # It now says what the tool takes and gives (the words the app's tool page shows) and the lesson that explains it, with its summary.
        desc = _fit(x["line"], "A free practice tool of FinLit's F&O Academy.", "Free.")
        lesson = fno_item(x.get("lesson") or "")
        lead = "".join(f"<p>{_e(p)}</p>" for p in x.get("about") or [])
        if lesson:
            ln, m = lesson[1], lesson[1]["module"]
            lead += (f'<p>Explained in lesson {m["n"]}.{ln["index"] + 1}, <a href="/learn/fno-academy/{_e(ln["id"])}">{_e(ln["title"])}</a>, in module {m["n"]}, '
                     f'{_e(m["title"])}: {_e(ln["summary"])}</p>')
        ld = [_crumbs(base, trail)]
        return Rendered(200, _head(base, path, title, desc, True, ld), _body(x["title"], [x["line"], a.get("toolRisk") or a.get("risk", "")], NAV, path, lead=lead,
                                                                             lead_links=(f"/learn/fno-academy/{lesson[1]['id']}",) if lesson else ()), "index", title)
    m = x["module"]
    desc = _fit(x["summary"], "A free F&O Academy lesson with a worked example and a quiz.", "A free F&O Academy lesson.")
    ex = x.get("example") or {}
    lead = _fno_blocks(x.get("body") or [])
    if ex:
        lead += f"<h2>Worked example: {_e(ex.get('title', ''))}</h2><ol>" + "".join(f"<li>{_e(s)}</li>" for s in ex.get("steps", [])) + f"</ol><p>{_e(ex.get('result', ''))}</p>"
    if x.get("sources"):
        lead += "<h2>Sources</h2><ul>" + "".join(f'<li><a href="{_e(s["url"])}" rel="noopener" target="_blank">{_e(s["label"])}</a></li>' for s in x["sources"]) + "</ul>"
    lessons = m.get("lessons", [])
    near = [(w, lessons[j]) for w, j in (("Before this", x["index"] - 1), ("Next", x["index"] + 1)) if 0 <= j < len(lessons)]
    lead += "".join(f'<p>{w}: <a href="/learn/fno-academy/{_e(l["id"])}">{_e(l["title"])}</a></p>' for w, l in near)
    ld = [_crumbs(base, trail),
          {"@context": "https://schema.org", "@type": "LearningResource", "name": x["title"], "description": x["summary"], "url": f"{base}/{path}", "learningResourceType": "Lesson",
           "inLanguage": "en-IN", "isAccessibleForFree": True, "isPartOf": {"@type": "Course", "name": "F&O Academy", "url": f"{base}/learn/fno-academy"},
           "provider": {"@type": "Organization", "name": SITE_NAME, "url": _SITE_ROOT}}]
    paras = [x["summary"], f"Module {m['n']}, {m['title']}: {m['line']}", a.get("risk", "")]
    return Rendered(200, _head(base, path, title, desc, True, ld, "article"),
                    _body(x["title"], [p for p in paras if p], NAV, path, lead=lead, lead_links=tuple(f"/learn/fno-academy/{l['id']}" for _, l in near)), "index", title)


# ---------------------------------------------------------------------------------------------------------------- learning paths (task #786)
PATHS_NOTE = "Explains investing words and methods in order; not a recommendation. Information only, not investment advice."


def learning_paths() -> List[Dict[str, Any]]:
    """The learning paths in order (data/learning_paths.json; the React pages read a byte-for-byte copy, frontend/src/learnpaths/learningPaths.json)."""
    return list(_data_file("learning_paths.json").get("paths") or [])


def learning_path(slug: str) -> Optional[Dict[str, Any]]:
    return next((x for x in learning_paths() if x["slug"] == slug), None)


def path_of(term_id: str) -> Optional[Tuple[Dict[str, Any], int, int]]:
    """Task #786: the first learning path a term is a step of, its step number and the path's number of steps; None when it is on none."""
    for x in learning_paths():
        urls = [u for _, u, _, _ in path_steps(x)]
        if f"/glossary/{term_id}" in urls:
            return x, urls.index(f"/glossary/{term_id}") + 1, len(urls)
    return None


def path_steps(x: Dict[str, Any]) -> List[Tuple[str, str, str, str]]:
    """A path's steps as (name, address, its meaning, why it comes here); a glossary term adds its own meaning, a page only why it comes here."""
    out = []
    for st in x["steps"]:
        if st.get("term"):
            t = TERMS.get(st["term"])
            if t:
                out.append((t["term"], f"/glossary/{st['term']}", t["meaning"].strip(), st["why"]))
        else:
            out.append((st["title"], st["page"], "", st["why"]))   # a page says only why it comes here (the React page shows the same)
    return out


def render_paths_hub(base: str) -> Rendered:
    """/learn/paths: the five paths, each with its line, its number of steps and its first steps."""
    hub, paths = _data_file("learning_paths.json").get("hub") or {}, learning_paths()
    pg = PUBLIC["learn/paths"]
    lead = "<h2>The paths, in order</h2><ol>"
    for x in paths:
        steps = path_steps(x)
        lead += (f'<li><a href="/learn/paths/{_e(x["slug"])}">{_e(x["title"])}</a>: {_e(x["short"])} {len(steps)} steps, starting with '
                 + ", ".join(_e(n) for n, _, _, _ in steps[:3]) + ".</li>")
    lead += f'</ol><p>{_e(hub.get("line", ""))}</p><p><a href="/glossary">All glossary terms, A to Z</a></p><p>{_e(PATHS_NOTE)}</p>'
    ld = [_crumbs(base, [("Learn", "/learn"), ("Learning paths", "/learn/paths")]), web_page(base, "learn/paths"),     # task #913's WebPage data, as every fixed page
          {"@context": "https://schema.org", "@type": "ItemList", "name": "FinLit learning paths", "url": f"{base}/learn/paths",
           "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": x["title"], "url": f"{base}/learn/paths/{x['slug']}"} for i, x in enumerate(paths)]}]
    return Rendered(200, _head(base, "learn/paths", pg.title, pg.description, True, ld),
                    _body(pg.h1, [hub.get("intro", pg.intro), pg.description], NAV, "learn/paths", lead=lead,
                          lead_links=tuple(f"/learn/paths/{x['slug']}" for x in paths) + ("/glossary",)), "index", pg.title)


def render_learning_path(base: str, slug: str) -> Optional[Rendered]:
    """/learn/paths/<slug>: the path's own title, description and H1, its intro, its steps in order (each a link with its meaning and why it comes there),
    the path before and after it, and Course and ItemList data. None for an address that is not a path."""
    x = learning_path(slug)
    if x is None:
        return None
    paths = learning_paths()
    i = next(j for j, y in enumerate(paths) if y["slug"] == slug)
    path = f"learn/paths/{slug}"
    steps = path_steps(x)
    title = _title(f"{x['title']}: Learning Path in {len(steps)} Steps | {BRAND}", f"{x['title']}: Learning Path | {BRAND}")
    desc = _fit(f"{x['title']}, a FinLit learning path. {x['short']}", f"{len(steps)} glossary terms and pages in order, each in plain words.", "Free.")
    lead = "<h2>The steps, in order</h2><ol>" + "".join(
        f'<li><a href="{_e(u)}">{_e(n)}</a>: {_e(" ".join(x for x in (w, m) if x))}</li>' for n, u, m, w in steps) + "</ol>"
    near = [(w, paths[j]) for w, j in (("Before this path", i - 1), ("Next path", i + 1)) if 0 <= j < len(paths)]
    lead += "".join(f'<p>{w}: <a href="/learn/paths/{_e(y["slug"])}">{_e(y["title"])}</a></p>' for w, y in near)
    lead += f'<p><a href="/learn/paths">All learning paths</a> · <a href="/glossary">All glossary terms</a></p><p>{_e(PATHS_NOTE)}</p>'
    trail = [("Learn", "/learn"), ("Learning paths", "/learn/paths"), (x["title"], "/" + path)]
    ld = [_crumbs(base, trail),
          {"@context": "https://schema.org", "@type": "Course", "name": f"{x['title']} (FinLit learning path)", "description": x["intro"], "url": f"{base}/{path}",
           "inLanguage": "en-IN", "isAccessibleForFree": True, "provider": {"@type": "Organization", "name": SITE_NAME, "url": _SITE_ROOT},
           "hasPart": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListOrderAscending",
                       "itemListElement": [{"@type": "ListItem", "position": k + 1, "name": n, "url": base + u} for k, (n, u, _, _) in enumerate(steps)]}}]
    used = tuple(u for _, u, _, _ in steps) + tuple(f"/learn/paths/{y['slug']}" for _, y in near) + ("/learn/paths", "/glossary")
    return Rendered(200, _head(base, path, title, desc, True, ld, "article"), _body(x["title"], [x["intro"]], NAV, path, lead=lead, lead_links=used), "index", title)


def render_cms_post(base: str, slug: str, c: Dict[str, Any]) -> Rendered:
    """A post the team published from the admin's content screen (/blog/<slug>, from the site backend's /api/content/<slug>)."""
    name = " ".join(str(c.get("title") or slug.replace("-", " ").capitalize()).split())
    path = f"blog/{slug}"
    title = _title(f"{name} | {BRAND} Blog", f"{name} | {BRAND}")
    desc = _clip(_plain(c.get("excerpt") or "") or f"{name}, on the FinLit blog. Information and education only, not investment advice.")
    day = _day(c.get("publishedAt") or c.get("createdAt"))
    ld = [_crumbs(base, [("Blog", "/blog"), (name, "/" + path)]),
          {"@context": "https://schema.org", "@type": "BlogPosting", "headline": name[:110], "description": desc, "url": f"{base}/{path}", "publisher": BLOG_PUBLISHER,
           **({"datePublished": day.isoformat()} if day else {})}]
    return Rendered(200, _head(base, path, title, desc, True, ld, "article"), _body(name, [desc, BLOG_DISCLAIMER], NAV, path), "index", title)


def not_found(base: str) -> Rendered:
    return Rendered(404, _head(base, "", f"Page not found | {BRAND}", "This page does not exist.", False, []), "", "noindex", "Page not found")


# ---------------------------------------------------------------------------------------------------------------- putting it into the page

_TITLE = re.compile(r"<title>.*?</title>", re.S)
_STRIP = re.compile(r'<meta (?:name="(?:description|twitter:card)"|property="og:[a-z:_]+")[^>]*>', re.I)
_ROOT = '<div id="root"></div>'
# Task #705: Cloudflare's email obfuscation turned the address on /contact and the legal pages into "[email protected]" and a link to
# /cdn-cgi/l/email-protection (404 to crawlers, a different value on every answer). Cloudflare leaves what sits between these two comments alone.
EMAIL_OFF, EMAIL_ON = "<!--email_off-->", "<!--/email_off-->"


def inject(index_html: str, r: Rendered) -> str:
    """The app shell with this page's head and content. Everything the shell already says about the page is replaced, so there is one title, one description, one set of tags."""
    page = _TITLE.sub("", index_html, count=1)
    page = _STRIP.sub("", page)
    page = page.replace("</head>", r.head + "\n</head>", 1)
    if r.body and _ROOT in page:
        page = page.replace(_ROOT, f'<div id="root">{EMAIL_OFF}{r.body}{EMAIL_ON}</div>', 1)
    return page


# ---------------------------------------------------------------------------------------------------------------- sitemap

# The sitemap web.py keeps in Redis for an hour (newsjournal drops it when a post changes); v2 since task #662 added ETFs, IPOs, tracked investors and the
# F&O Academy, v3 since task #664 part 2 dated each page by its own last change, v4 since part 3 keeps the index and its parts together (JSON), v5
# since task #917 left out the rights entitlements and added the fund houses and the IPO years, v6 since the themes of
# Discover joined (task #913), v7 since its sectors and industries did, v8 since
# its other views, filing groups and call topics did, so a copy made before them is never served.
SITEMAP_KEY = "seo:sitemap:v8"
SITEMAP_LAST_KEY, SITEMAP_LOCK_KEY = SITEMAP_KEY + ":last", SITEMAP_KEY + ":building"   # the last one built whole, and one build at a time (web.py sitemap_copy)
SITEMAP_BEFORE_KEY = "seo:sitemap:v7:last"   # the last good copy of the version before: its rows stand in on the first start, until this one has a last copy of its own


# Task #664 part 3: /sitemap.xml is an index of one sitemap per page type, so Search Console and Bing report indexing per type (the stage's plan:
# stocks, funds, glossary, and every other page). Each part is well under the protocol's 50,000 addresses.
SITEMAP_PARTS = ("pages", "stocks", "funds", "glossary")
_URLSET = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'


def _part_of(path: str) -> str:
    head = path.split("/", 1)[0]
    return head if "/" in path and head in ("stocks", "funds", "glossary") else "pages"


def sitemap_rows(base: str, companies: List[Tuple[str, Optional[date]]], today: date, letters: Tuple[str, ...] = (),
                 funds: Tuple[Tuple[int, Optional[date]], ...] = (), journal: Tuple[Tuple[str, Optional[date]], ...] = (),
                 learn: Tuple[Tuple[str, Optional[date]], ...] = (), etfs: Tuple[Tuple[str, Optional[date]], ...] = (),
                 ipos: Tuple[Tuple[int, Optional[date]], ...] = (), stories: Optional[Dict[str, date]] = None,
                 written: Optional[Dict[str, Optional[date]]] = None, houses: Tuple[str, ...] = (),
                 ipo_years: Tuple[str, ...] = (), themes: Tuple[Tuple[str, Optional[date]], ...] = (),
                 sectors: Tuple[Tuple[str, Optional[date]], ...] = (), views: Tuple[Tuple[str, Optional[date]], ...] = ()) -> List[Tuple[str, str, Optional[date]]]:
    """Every sitemap entry as (part, <url> element, lastmod), each address once.
    Task #664 part 2: each `lastmod` is a day the page's own content really changed, and a page whose day is not known has none (the protocol
    allows that; a made-up "today" teaches engines to ignore the field). `today` only keeps a day still to come (an IPO's coming listing) out of
    `lastmod`. `written`: the day each repository-written page (glossary terms, F&O lessons, tracked investors) last changed (content_dates.dated);
    without it, the recorded days only."""
    from . import content_dates
    from .blog_articles import ARTICLES as BLOG
    written = content_dates.dated() if written is None else written

    def own(prefix: str) -> List[Optional[date]]:   # one page of the list changed on a day not known: then so did the hub, and it has no day either
        days = [d for p, d in written.items() if p.startswith(prefix)]
        return [] if None in days else days

    # a hub that is a list of dated pages changed when the newest of them did; every other public page's day is not known, so it has none
    hubs = {"news/journal": [d for _, d in journal], "learn": [d for _, d in learn], "blog": [_day(a["date"]) for a in BLOG],
            "glossary": own("glossary/"), "learn/fno-academy": own("learn/fno-academy/")}
    hub_day = {p: max((d for d in days if d and d <= today), default=None) for p, days in hubs.items()}
    seen = set()
    rows: List[Tuple[str, str, Optional[date]]] = []

    def add(path: str, lastmod: Optional[date], freq: str, prio: str) -> None:
        if path in seen:
            return
        seen.add(path)
        if lastmod and lastmod > today:
            lastmod = None
        when = f"<lastmod>{lastmod.isoformat()}</lastmod>" if lastmod else ""
        rows.append((_part_of(path), f"<url><loc>{_e(base + ('/' + path if path else '/'))}</loc>{when}<changefreq>{freq}</changefreq><priority>{prio}</priority></url>",
                     lastmod))

    for p in PUBLIC:
        if p == "pricing":
            continue                                  # the same page as /plans, which is the one listed
        add(p, hub_day.get(p), "weekly" if p in ("", "news", "news/journal", "results", "ipo", "fii-dii", "macro") else "monthly", "1.0" if not p else "0.8")
    for slug, changed in journal:                     # task #535: each published News Journal post, dated by its last change
        if JOURNAL_POST.match(f"news/journal/{slug}"):
            add(f"news/journal/{slug}", changed, "monthly", "0.6")
    for slug, changed in learn:                             # task #640: each published Learn doc (its own address; a single-child sub-industry's is its industry's)
        if LEARN_DOC.match(clean(slug)):
            add(clean(slug), changed, "weekly", "0.7")   # #664: the day its open text last changed (learn/site.py)
    if stories is not None:                           # task #787: the data stories, each dated by the day its figures were read
        add(DATA_STORIES, max(stories.values(), default=None), "monthly", "0.6")
        for st in datastory.STORIES:
            add(st.path, stories.get(st.slug), "monthly", "0.7")
    for a in sorted(BLOG, key=lambda x: x["date"], reverse=True):   # task #594: the blog's articles, dated by their publishing day
        add(f"blog/{a['slug']}", _day(a["date"]), "monthly", "0.7")
    for slug in fno_slugs():                          # task #662: the F&O Academy's lessons and practice tools, dated by their own text (#664)
        add(f"learn/fno-academy/{slug}", written.get(f"learn/fno-academy/{slug}"), "monthly", "0.6")
    for x in learning_paths():                        # task #786: each learning path (the hub is in PUBLIC); its day is not recorded, so no date (#664)
        add(f"learn/paths/{x['slug']}", None, "monthly", "0.7")
    for key in tracked_keys():                        # task #662: the investors FinLit's editors track, dated by their own entry (#664)
        add(f"superinvestors/{key}", written.get(f"superinvestors/{key}"), "monthly", "0.5")
    for slug, day in themes:                          # each theme of Discover that may be indexed, dated by its companies' newest presentation
        add(f"discover/themes/{slug}", day, "weekly", "0.6")
    for key, day in views:                            # its What changed, Sectors and Earnings calls views, and the groups and topics under them
        add(f"discover/{key}", day, "daily" if key.startswith("changes") else "weekly", "0.6")
    for key, day in sectors:                          # each macro sector, sector and industry of Discover that may be indexed, the same way
        add(f"discover/{key}", day, "weekly", "0.6")
    for sym, day in etfs:                             # task #662: each active ETF, dated by its last price
        if SYMBOL.match(sym):
            add(f"etfs/{sym}", day, "weekly", "0.6")
    for ig_id, day in ipos:                           # task #662: each IPO record, dated by its listing (or bidding) day
        add(f"ipo/{ig_id}", day, "monthly", "0.5")
    for slug in houses:                               # task #921: each fund house's page; when its list last changed is not recorded, so no date
        add(f"funds/house/{slug}", None, "weekly", "0.6")
    for year in ipo_years:                            # task #921: each year of IPOs, the same way
        add(f"ipo/year/{year}", None, "weekly", "0.6")
    for code, day in funds:                           # #664: the fund's own dated facts (month-end net assets, expense ratio), not its daily NAV
        add(f"funds/{code}", day, "weekly", "0.5")
    for lt in letters:                                # #664: when a letter's list of companies last changed is not recorded, so no date
        add(f"companies/{lt}", None, "weekly", "0.6")
    for tid in TERMS:
        if f"glossary/{tid}" not in REDIRECTS:
            add(f"glossary/{tid}", written.get(f"glossary/{tid}"), "yearly", "0.5")   # #664: the day the term's own text last changed
    for sym, changed in companies:                    # #664: the day its own figures last changed (seofacts), else its latest results day
        if SYMBOL.match(sym) and not trading.is_entitlement(sym):       # task #917: a rights entitlement is not a company
            add(f"stocks/{sym}", changed, "weekly", "0.6")
    return rows


def sitemap_xml(base: str, companies: List[Tuple[str, Optional[date]]], today: date, *args: Any, **kwargs: Any) -> str:
    """Every entry in one flat sitemap (the arguments of sitemap_rows)."""
    rows = sitemap_rows(base, companies, today, *args, **kwargs)
    return _URLSET + "\n".join(r for _, r, _ in rows[:49000]) + "\n</urlset>\n"


def sitemap_set(base: str, rows: List[Tuple[str, str, Optional[date]]]) -> Dict[str, str]:
    """{"index": the sitemap index, and one sitemap per part}. A part's lastmod in the index is the latest day among its addresses, when any is known."""
    out: Dict[str, str] = {}
    index = []
    for part in SITEMAP_PARTS:
        mine = [(r, d) for p, r, d in rows if p == part]
        if not mine:
            continue
        out[part] = _URLSET + "\n".join(r for r, _ in mine[:49000]) + "\n</urlset>\n"
        days = [d for _, d in mine if d]
        when = f"<lastmod>{max(days).isoformat()}</lastmod>" if days else ""
        index.append(f"<sitemap><loc>{_e(f'{base}/sitemaps/{part}.xml')}</loc>{when}</sitemap>")
    out["index"] = ('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                    + "\n".join(index) + "\n</sitemapindex>\n")
    return out


# What the crawler pages keep in this process, oldest first. Task #920: past PAGE_LIMIT the entries whose time is over go first, then the oldest,
# down to nine tenths of it. Before, everything went at once, so one crawl of the 5,849 companies kept emptying it, the company list with it.
# PINNED entries (the one company list) are never dropped to make room and do not count; like every entry, they still end with their own time.
PAGE_LIMIT = 4000
PINNED = ("dir:all",)
_cache: Dict[str, Tuple[float, Optional[Tuple[str, Optional[str]]]]] = {}


def _make_room() -> None:
    now, keep = time.monotonic(), PAGE_LIMIT * 9 // 10
    for k in [k for k, (until, _) in _cache.items() if until <= now]:
        del _cache[k]
    loose = [k for k in _cache if k not in PINNED]
    for k in loose[:max(0, len(loose) - keep)]:
        del _cache[k]


def remember(symbol: str, value: Optional[Tuple[str, Optional[str]]], ttl: float = 600.0) -> None:
    _cache.pop(symbol, None)        # kept again: it moves to the young end
    if symbol not in PINNED and len(_cache) - sum(k in _cache for k in PINNED) >= PAGE_LIMIT:
        _make_room()
    _cache[symbol] = (time.monotonic() + ttl, value)


def recall(symbol: str) -> Tuple[bool, Optional[Tuple[str, Optional[str]]]]:
    hit = _cache.get(symbol)
    if hit and hit[0] > time.monotonic():
        return True, hit[1]
    return False, None
