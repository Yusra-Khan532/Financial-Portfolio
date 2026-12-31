"""Task #665 (search stage S5): each public page's own crawler text, in seo.render_static before the site's shared links.

A page opens with a 40 to 60 word answer to "what is this page on FinLit?", then the parts a visitor sees on it, in page order, under the page's own
headings and in its own words (taken from the page's component in frontend/src), then a few example links the page leads to. The live audit of
13 Dec 2026 counted 25 to 45 words of a page's own on most of these; the done line is 120 (backend/scripts/seo_audit.py).

Rules (tests/test_seo_pages_665.py checks them): describe what the page shows, never advise; nothing a signed-out visitor cannot see is promised
(a part that needs sign-in or a plan says so); no counts or dates that change; the answer is new wording, not the PUBLIC intro or description (those
are repeated on other pages). When a page changes what it shows, change its entry here in the same pull request.
"""
from __future__ import annotations

import html
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

# The company that runs the site, as its certificate of incorporation of 30 Dec 2026 gives it; frontend content/site.ts REGISTERED says the same
# (tests/test_company_details.py). Never the PAN, the TAN or a director's details.
COMPANY = {"name": "Bodhvest Ventures Private Limited", "cin": "U66190MP2026PTC089185",
           "office": "P No 1040, New Adarsh Colony, Jabalpur 482002, Madhya Pradesh, India"}
RUN_BY = f"FinLit Ventures (FinLit) is run by {COMPANY['name']}, a company registered in India (CIN {COMPANY['cin']}). Registered office: {COMPANY['office']}."
GRIEVANCE = "Divyanshi Shrivastava"   # who answers complaints, named by the owner on 31 Dec 2026; site.ts REGISTERED.grievance
GRIEVANCE_LINE = f"Complaints: {GRIEVANCE}, Grievance Officer, contact@finlitventures.com. We acknowledge a complaint within 48 hours and resolve it within one month."


@dataclass(frozen=True)
class PageText:
    answer: str                                          # 40 to 60 words
    sections: Tuple[Tuple[str, Tuple[str, ...]], ...]    # (the page's own heading for a part, what that part shows)
    examples: Tuple[Tuple[str, str], ...] = ()           # (link text, address) the page leads to
    lists: Tuple[Tuple[str, Tuple[Tuple[str, str, str], ...]], ...] = ()   # a hub's linked lists: (heading, ((name, address, line), ...))


# Task #784: the questions at the foot of the About page; a byte-for-byte copy of frontend/src/content/aboutQuestions.json (tests/test_team_784.py)
ASKED = json.loads((Path(__file__).resolve().parent / "about_questions.json").read_text(encoding="utf-8"))["questions"]


def _e(s: str) -> str:
    return html.escape(s, quote=True)


def lead_html(t: PageText) -> Tuple[str, Tuple[str, ...]]:
    """The parts as HTML (an H2 for each, its lines as paragraphs, the examples as a list) and the addresses they link to."""
    out: List[str] = []
    for heading, lines in t.sections:
        out.append(f"<h2>{_e(heading)}</h2>" + "".join(f"<p>{_e(x)}</p>" for x in lines))
    for heading, items in t.lists:
        out.append(f"<h2>{_e(heading)}</h2><ul>" + "".join(f'<li><a href="{_e(href)}">{_e(name)}</a>: {_e(line)}</li>' for name, href, line in items) + "</ul>")
    if t.examples:
        out.append("<h2>For example</h2><ul>" + "".join(f'<li><a href="{_e(href)}">{_e(text)}</a></li>' for text, href in t.examples) + "</ul>")
    return "".join(out), tuple(href for _, href in t.examples) + tuple(href for _, items in t.lists for _, href, _ in items)


# Task #786: the learning paths (data/learning_paths.json), linked from /glossary: (title, address, its one line)
PATH_LINKS: Tuple[Tuple[str, str, str], ...] = tuple(
    (x["title"], f"/learn/paths/{x['slug']}", x["short"])
    for x in json.loads((Path(__file__).with_name("data") / "learning_paths.json").read_text(encoding="utf-8"))["paths"])


# Task #667: the place of the second copy of the database backups, as the privacy notice names it. None: there is no such copy and the text names none.
# The same line is in frontend/src/content/secondBackup.ts; tests/test_privacy_hosting_700.py keeps the two equal.
# >>> FILL IN with that one, for example: {"by": "Provider Ltd", "where": "City, Country", "days": 35}
SECOND_COPY = None


def second_copy_text(c) -> Tuple[str, str]:
    """What it adds to "Who sees it" and to "Where it is stored"."""
    return ("", "") if not c else (f" {c['by']} also keeps a copy of the database backups.",
                                   f" Once a day one backup copy is also sent, over an encrypted connection, to storage run by {c['by']} in {c['where']}, and deleted there after {c['days']} days.")


TEXT: Dict[str, PageText] = {
    "": PageText(
        "The FinLit home page is the front door to the site's research on Indian stocks and mutual funds. A visitor can look up a company they own, watch a short tour of the live site, see example readings from FinLit Prism and Mutual Fund Score, browse the tools area by area and compare the plans.",
        (
            ("Check a company you own", ("A search box takes a company's name, with quick picks for Reliance, HDFC Bank, Infosys and ITC.", "Beside it: Start free, See a sample company report and Watch FinLit in 40 seconds, a tour of the live site.", "The line under it reads: Updated after every market close · Information only · Not investment advice.",)),
            ("Your research lives in ten places. The answer lives in none.", ("Six everyday research problems, such as scattered tools, funds that are hard to compare and filings that get buried, each next to what FinLit gives instead.",)),
            ("Every company and fund, scored and explained.", (
                "FinLit Prism: a company score on 4 Fundamental Areas (Growth, Valuation, Quality, Risk), with 2 Technical Views kept apart, shown on an example of Reliance Industries.",
                "Mutual Fund Score: one fund score from Performance, Risk, Cost and Quality against similar funds, shown on an example fund; it describes the past, not a forecast.")),
            ("A score you can trust explains itself.", ("A table sets an AI chatbot rating and a typical platform score beside FinLit Prism and Mutual Fund Score: the method, the sector context, the years of data and how much of the working is shown.",)),
            ("Your money deserves an answer you can check.", ("FinLit AI beside standard AI chatbots: the documents and data functions its answers come from, and the check of each figure against its source. It describes and does not advise.",)),
            ("Life gets busy. FinLit watches what you can’t.", ("Example screens of the Advanced stock screener, All my investments, Alerts, Chart builder, Results, News sentiments, Sector Rotation and the Dashboard. The portfolios and the screener's scores on them are examples.",)),
            ("The platform", ("Tools in six areas: Discover, Company 360, Quant Lab, Track & manage, Follow the market, and Learn & connect; pick one to see its tools and their plans.",)),
            ("Where would you like to begin?", ("Let’s start opens three starting points: Mutual Funds, Equities and Investment Intelligence, each with the tools it leads to.",)),
            ("Indian stock research tools, compared.", ("On the Compare page: dated side-by-side articles on the kinds of tools Indian investors use, such as stock screeners, broker apps, fund sites and AI chatbots.",)),
        ),
        (("See a sample company report", "/stocks/RELIANCE"), ("Open FinLit Prism", "/prism/RELIANCE"), ("Open Mutual Fund Score", "/funds/122639"),),
        (("Start free. Add Prism when you need it.", (
            ("Plans and pricing", "/plans", "on the plans view, four starting points, from Small & mid portfolios to Businesses & teams, and a table that marks each tool as included, with a limit, not included or an add-on."),)),)),
    "companies": PageText(
        "The Companies page on FinLit is an A to Z index of the companies listed on India's exchanges. A visitor picks a letter, sees that letter's companies with their symbol and sector, and opens any name to read its full company report. It also links to the company report search, the stock screener and the glossary.",
        (
            ("Listed companies, A to Z", ("The header line reads: Every listed Indian company, A to Z: pick a letter, then open a company's report.", "Quick links lead to Company report, Stock screener and Glossary.", "A note under it says the pages describe each company's financial health from its filings and prices, as information only.",)),
            ("Letters", ("A bar of letters, All, A to Z and 0-9 for names that start with a digit; a letter with no company is greyed out.", "On the main page each letter is a tile with the number of companies filed under it.", "While the list loads it says Loading the company list; if it fails, it offers to search by name instead.",)),
            ("Companies starting with A", ("Each letter opens its own page, such as Companies starting with A, with its companies in alphabetical order.", "Every row shows the company's logo, name, symbol and sector, and links to that company's report.", "A letter with no names says so, with a link Back to all letters.",)),
        ),
        (("Companies starting with A", "/companies/a"), ("Company report", "/research"), ("Stock screener", "/screener"),)),
    "research": PageText(
        "Company report on FinLit is where a visitor starts reading about one listed Indian company. It offers a search for any company or ticker, short lists of companies to open, such as the largest companies and the day's biggest gainers and decliners, and links to the screener, Compare companies and FinLit Prism.",
        (
            ("Company report", ("The header lists what a report covers: Prism score, statements, ratios, ownership and peers.", "A search button, Search any company or ticker (Ctrl K), opens the company search.", "Quick links lead to Stock screener, Compare companies, FinLit Prism and Data stories.",)),
            ("Start exploring", ("Twelve company cards under the tabs Largest companies (shown first), Top gainers today and Top decliners today.", "Each card shows the company's symbol and name, its last price in ₹ and the day's change, and opens its report; Open the screener sits below.", "The Highest FinLit Prism tab carries a lock: ranking by FinLit Prism comes with a plan that has FinLit Prism.",)),
            ("Questions about this page", ("Questions on the Company report, such as How do I open a company's report?, What is in a report? and What is the difference between Consolidated and Standalone?",)),
        ),
        (("Reliance Industries", "/stocks/RELIANCE"), ("HDFC Bank", "/stocks/HDFCBANK"), ("Data stories", "/research/data"),)),
    "discover": PageText(
        "Discover on FinLit places each listed Indian company in a theme, taken from what its latest investor presentation and earnings calls say it is building. A visitor browses theme cards, recent filings by kind, NSE sectors and industries, a table of every placed company and what management said on calls, then opens a theme or a single company.",
        (
            ("Discover", ("Under the eyebrow Research · Find stocks, the line reads: Companies grouped by what they are building, from their newest investor presentations.", "A date line gives the presentations' date and the close used for prices, with two links into the page's own questions.",)),
            ("What’s inside & how to use", ("A fold, closed at first, naming the ways to look (Themes, What changed, Sectors, All companies, Earnings calls) and what each card shows.",)),
            ("Your names in Discover", ("Above it, Jump to any company in Discover opens one company in its theme's table.", "For a signed-out visitor this card reads: Sign in to see where your portfolio and watchlist names sit in these themes.",)),
            ("From investor presentations", ("A tab bar with Themes, What changed, Sectors and All companies, then From earnings calls: Earnings calls.", "Themes opens first: each card gives its company count, a stage bar (Operating, Under execution, Planned, MoU / pilot, Not stated), the 3-month and 1-year median price move and filings over 90 days.", "Prism readings on the cards are marked as part of Gold.",)),
            ("How it is built", ("A caution says a keyword mention alone does not prove real business in a theme; the fold below explains the method, with Sector Rotation read weekly and Sector Pulse daily.",)),
        ),
        (("What changed", "/discover/changes"), ("Sectors", "/discover/sectors"), ("Earnings calls", "/discover/calls"),)),
    "superinvestors": PageText(
        "Superinvestor portfolios on FinLit shows which named investors own 1% or more of listed Indian companies, as the companies' own filings report it. A signed-out visitor can search the open list of every name filed, with its companies, the value of its stakes in ₹ crore and the year's changes; the Tracked investors view needs the Gold plan.",
        (
            ("Superinvestor portfolios", ("The header line says the page shows what well-known investors own and changed, from company filings of stakes of 1% or more, with links to Company report, Stock screener and Plans.",)),
            ("Tracked investors", ("This tab opens first; for a visitor it sits behind a Gold plan card with Unlock with Gold.", "The card lists what Gold shows: each tracked investor's stocks under every name they file with, moves in the latest filings, stocks several investors own, and an alert when they file a change.", "Behind it is an outline with no figures, such as Latest moves and Stocks they agree on.", "Under the card, every tracked investor is named, A to Z, with a link to their page.",)),
            ("All named holders", ("Open to everyone: every name filed with 1% or more in two or more companies, as the filings write it, so insiders and family members appear too.", "Find an investor or a company searches the list; the tabs People and Companies and funds split it.", "Each row gives the companies named, the year's changes (newly named, up, down, no longer named), the largest stakes and their value today.",)),
            ("Source.", ("A closing note gives the source, the companies covered, the latest quarter and the price date, and who is listed.",)),
        ),
        (("Company report", "/research"),)),
    "screener": PageText(
        "The Stock screener on FinLit narrows the full list of listed Indian companies by rules a visitor sets: company size, sector, industry, index and ranges on figures such as P/E or ROE. Matches appear in a sortable table with a report link on every row, and a funnel line shows how many companies remain after each rule.",
        (
            ("Stock screener", ("The line reads: Filter every listed company by size, valuation, growth, debt, ownership and price trend.", "Boxes switch to the Advanced stock screener and the Query builder.",)),
            ("Filters", ("Tabs Your rules, Ready-made and Custom ratio; Start here offers Market cap, Macro sector, Sector, Industry and Index, and Quick shortlist opens Saved screens.", "A search finds any filter, + Add a rule opens the full list, and rules can be typed, for example pe < 20 and roe > 15.", "A line shows how many companies are left after each rule.",)),
            ("Custom ratio", ("Divide one figure by another, such as cash by market cap; for a visitor the tab says this comes with Gold and Platinum.",)),
            ("Companies", ("The count of matches, a search by name or symbol, a choice of columns and a link to each report.", "Save screen keeps a screen in this browser (sign in to keep it on any device); Tell me when a company joins needs sign-in.", "On the free view a long match shows its first rows only, with a note that a paid plan shows every match.",)),
            ("Questions about this page", ("Questions such as What can I filter on?, What are Quick screens? and Why do some companies show a dash?",)),
        ),
        ()),
    "compare": PageText(
        "Compare companies on FinLit lines up listed Indian companies next to each other: two at a time on the free view, up to four with Gold. A visitor picks the companies, then reads their price, size, P/E, ROE and debt side by side, plus a spider chart of eight measures set against all listed companies.",
        (
            ("Compare companies", ("The header line reads: Compare size, valuation, quality, growth and price behaviour across listed companies.", "Quick links lead to Company report, FinLit Prism and Stock screener.",)),
            ("Choose companies", ("A search box, Search a stock: name or ticker, and a Popular row of pairs; with nothing picked the page opens on Reliance and a company from its sector.", "A note reads: Compare up to 4 companies at once with Gold. Copy link shares the comparison.",)),
            ("Overview", ("The first of the tabs Overview, Financials, Spider, Valuation, Quality & Risk, Growth, Technical, Stress test and Build your own.", "Each company card shows its price, the day's change, Market cap, P/E, ROE and Debt/Equity; its FinLit Prism score sits behind a Gold lock.", "Quality & Risk, Growth and Technical carry a lock, and Stress test opens with Gold.",)),
            ("Eight measures, against every company", ("The Spider tab plots ROE, ROCE, Margin, Sales growth, Profit growth, Low debt, Low P/E and Dividend, each as the share of all companies the company beats.",)),
            ("Questions about this page", ("Questions such as How many companies can I compare?, What does each tab show? and How do I share a comparison?",)),
        ),
        (("Reliance Industries report", "/stocks/RELIANCE"), ("FinLit Prism", "/prism"),)),
    "prism": PageText(
        "FinLit Prism is FinLit's financial-health rating for a listed company: a score out of 100 built from Growth & Profitability, Valuation, Quality and Risk, with two price-trend views kept apart from it. A signed-out visitor sees what a rating includes and a locked example report; full ratings are part of the Gold plan.",
        (
            ("FinLit Prism", ("The header line reads: A company's financial health in four parts, the way a prism splits light.", "A Gold tag with a lock, a note that it describes the company's financial health from its filings and prices, and links to Company report and Compare companies.",)),
            ("FinLit Prism is part of Gold", ("A lock card lists what a rating gives: a score out of 100 and a label from Strong to Poor, or Not rated when the evidence is thin.", "Four parts: Growth & Profitability, Valuation, Quality and Risk, each with what supports it and what weighs on it, and every factor with its reading from Very strong to Very weak.", "The card ends with Unlock with Gold and Pricing at launch · Compare plans.",)),
            ("Example only: a fictional company.", ("Behind the lock sits a sample report for a made-up company, with the parts Every factor, Technical view, Financial history, Valuation against the benchmark and Notes.",)),
            ("Questions about this page", ("Questions marked Plan: Gold, such as What do I get from Prism?, How long does a rating take? and Is the technical view part of the score?",)),
        ),
        (("Reliance Industries on FinLit Prism", "/prism/RELIANCE"), ("Company report", "/research"), ("Compare companies", "/compare"),)),
    "tools": PageText(
        "All tools on FinLit is a single index of the site's screeners, company pages, charts, calculators, market pages and fund pages, sorted into groups by the job each one does. Every tile names a tool with one line on what it shows, and tools that need the Gold plan carry a Gold tag with a lock.",
        (
            ("Find stocks", ("Stock screener, Advanced stock screener (Gold), Query builder, Discover and Superinvestor portfolios: screeners, themes and what named investors of 1% or more own.",)),
            ("Analyse a company", ("Company report, News sentiments, FinLit Prism (Gold), Profit and revenue forecasting (Platinum), Stress Lab, and Annual reports & presentations.", "Each opens one company in depth: its report, rating, filings or forecasts.",)),
            ("Compare & chart", ("Compare companies (two to four side by side, in charts), Chart builder and Correlation charts, which show how two measures move together.",)),
            ("Valuation & SIP calculators", ("P/E, EPS & PEG calculator, DCF valuation calculator (Gold), Reverse valuation (Gold), SIP calculator, Sharpe ratio calculator and Sortino ratio calculator.",)),
            ("Markets & economy", ("Markets today, Market events & index (Gold), FII & DII flows, India economy, Economy docs, World markets, Global Desk sources and FinLit gauges.",)),
            ("Mutual funds & ETFs", ("Mutual funds, Mutual fund screener, ETFs and SIP Pulse, which shows where fund money went last month and how sector funds have done.", "The page ends: Information only, not investment advice. FinLit describes companies and markets.",)),
        ),
        (("Stock screener", "/screener"), ("SIP calculator", "/sip-calculator"), ("Markets today", "/markets"),)),
    "markets": PageText(
        "Markets today on FinLit gathers the Indian market's day on one screen: the Nifty 50, its chart and returns, the other main indices with their day range, money moved by FII and DII, IPOs and results due this week, the newest exchange filings and world markets. Each block shows its date and links to a fuller page.",
        (
            ("Nifty 50", ("Under the header line Indices, sectors, FII and DII money, IPO, results and world markets, live, the Nifty 50 card shows the level, the day's change and a line chart with returns over 1M, 3M, 6M and 1Y.", "India's other main indices follow, each with its close, change and day range.",)),
            ("Market mood", ("This card reads Sector Pulse; for a visitor it says: Sector Pulse is part of the Gold and Platinum plans, with a link to see plans.",)),
            ("Money in and out", ("Foreign (FII) net and Domestic (DII) net for the latest day in ₹ crore, cash market, with how many sessions in a row each side has run.",)),
            ("IPO this week / Results this week", ("IPO cards for issues open now or upcoming, each with Mainboard or SME, its dates, Price band and Issue size.", "The days of the next seven with results due, and the companies reporting on each.",)),
            ("Latest filings", ("The five newest exchange filings, each with the company and what it filed, opening that company's report.",)),
            ("World markets", ("Tabs Prices, Live board and Calendar, with links to All world markets and Sources; each row names its source and time.", "The page notes that market data may be delayed.",)),
        ),
        (("FII & DII flows", "/fii-dii"), ("IPO", "/ipo"), ("World markets", "/world/markets"),)),
    "sectors": PageText(
        "Sector Pulse is FinLit's daily reading of NSE industries and sectors: which ones are below trend, which are bouncing back and which are rising together at the latest close. For a signed-out visitor the page is locked: it shows its header, a Gold plan card listing what the page contains, and a sample layout with no real figures.",
        (
            ("Sector Pulse", ("The header line reads: Which industries are below trend, bouncing back or rising together, as of the latest close.", "A Gold tag with a lock sits by the title, with a link to Plans.",)),
            ("Gold plan", ("A lock card titled Sector Pulse lists what Gold opens: every industry and sector, below trend, bouncing back or rising together; and Sector Rotation, which groups lead the market, which lag and which are changing places.", "It adds each industry's page, with a year of readings, its stocks ranked and its sub-industries, and where each of your shares sits in its industry.", "The card ends with Unlock with Gold and Pricing at launch · Compare plans.",)),
            ("Layout only. Example rows with no real industry or figure.", ("Behind the card, a sample table with the columns Industry, Reading, Stocks rising and Stocks, its rows named Example industry A to D and filled with dashes.",)),
        ),
        (("Compare plans", "/plans"),)),
    "ipo": PageText(
        "The IPO page on FinLit follows Indian share issues from the day they open to the day they list. A visitor sees what is open now, upcoming or about to list, a timeline of application windows, recent listings against their issue price and a searchable record of every IPO since 2020.",
        (
            ("IPO", ("The header line reads: Current and recent issues and every IPO since 2020; the offer document is final.", "Counts follow for Open now, Upcoming, Closed, listing soon and Listed in the last 30 days. Add to Google Calendar asks a visitor to sign in.",)),
            ("Open and upcoming", ("The first of two views, with Every IPO since 2020; Bulk & block deals are in Markets. Search a company and filter by Board: All boards, Mainboard or SME.", "Cards give Opens, Closes, Lists, Price band, Lot size, Minimum investment, Issue size, Times subscribed and Latest GMP (unofficial), with Details and Full report.",)),
            ("Next seven weeks", ("A timeline where each bar is an issue's application window. The anchor lock-ins ending in the next 45 days are in Markets, beside the bulk and block deals.",)),
            ("Listed in the last 30 days", ("After the fold What GMP said vs what actually listed, a sortable table gives each listing's date, issue price, issue size, times subscribed, GMP and move at listing.", "GMP is as InvestorGain recorded it: an informal, unofficial price from the grey market, not an exchange or company figure.",)),
            ("Questions about this page", ("Questions such as What does the IPO calendar show?, What is the difference between Mainboard and SME? and Can I apply for an IPO here?",)),
        ),
        (("Every IPO since 2020", "/ipo?view=all"), ("Block and Bulk Deals", "/markets/block-bulk-deals"),)),
    "results": PageText(
        "Results on FinLit follows the quarterly results season of listed Indian companies: who has declared, who is due in the next seven days and when each board meets. A visitor can pick a quarter, move through a month calendar, open one day's companies, and switch to views by industry or by company.",
        (
            ("Results", ("Under the eyebrow Markets · Results, the line reads: Who reports when, how each industry did, and every company's results for the quarter.", "A quarter picker and Add to Google Calendar, with links to News & filings, Annual reports & presentations and IPO.",)),
            ("The quarter in six figures", ("Tiles for Declared so far, Due in the next 7 days and Your companies, then Typical revenue growth, Typical profit growth and Beat their industry; 3 more figures adds Profit up, Net margin up and Last full day.", "For a visitor the growth tiles read Paid plans: the growth figures, shares and verdicts are part of every paid plan.",)),
            ("Calendar", ("One of 3 views with Industries and Companies. A month grid shows board-meeting dates for quarterly results, as announced to the exchanges; select a day to see its companies.", "The calendar, the counts and the companies are open to everyone; each company's figures and verdict are part of every paid plan.", "Coming up this week lists every company whose board meets on results in the next seven days.",)),
            ("Questions about this page", ("Questions such as What does the results calendar show?, Where can I see the actual numbers? and How is operating profit defined?",)),
        ),
        (("Industries", "/results?view=industries"), ("Companies", "/results?view=companies"),)),
    "concalls": PageText(
        "Concall monitor on FinLit lists earnings calls of Indian companies as the companies announce them in their exchange filings, both recent and upcoming. Each call shows the company, its ticker and the time, with the investor presentation to open on the page and an AI summary for signed-in members on a paid plan.",
        (
            ("Concall monitor", ("The header line reads: Earnings call investor presentations, AI summaries and upcoming result meets.", "Quick links lead to Results and News & filings.",)),
            ("Latest", ("Tabs Latest and Upcoming, a search box (Search a company or symbol) and filters: Companies (All companies, My portfolio, My watchlist), Has (Presentation, AI summary possible), Quarter and Type.", "My portfolio and My watchlist need sign-in. A count line comes with Sort: Newest first, Oldest first or Company A–Z.", "Calls are grouped by day, and Show more adds the next ones.",)),
            ("Upcoming", ("Calls already scheduled in the filings, marked Upcoming. When none is filed the tab says companies announce a call a few days before it, and it appears here once the schedule is filed.",)),
            ("PPT", ("Opens on the page the investor presentation the company filed with NSE, with its filing day and a link, Open the PDF.",)),
            ("AI summary", ("Written by FinLit AI from the call's transcript, or from the investor presentation when no transcript is filed yet.", "For a visitor it reads: AI summaries are for signed-in members on a paid plan.", "A footer gives the source and says dates and times are as the companies' letters state them (IST).",)),
        ),
        (("Results", "/results"), ("News & filings", "/news"),)),
    "sip-calculator": PageText(
        "The SIP calculator on FinLit is a free tool that works out what a monthly investment could become at a constant yearly return you choose. Pick Normal SIP or Step-up SIP, enter the amount, period and return, then read the expected amount, the money put in, a growth chart and year-by-year tables.",
        (
            ("Normal SIP and Step-up SIP: what each calculator does", ("A fold-out note explains both kinds and gives Value = P × ((1 + i)^n − 1) ÷ i, where P is the monthly amount, i the monthly rate and n the months.", "For a step-up: Monthly amount in year y = starting amount × (1 + step-up)^(y − 1), with a worked example to load.",)),
            ("What you enter", ("Monthly investment (₹), Investment period (years) and Expected annual return (%), plus an Annual step-up by % or by ₹ for a Step-up SIP.", "More options add a one-time amount, start- or end-of-month instalments and the monthly rate (Annual ÷ 12 or Effective annual); a link uses a real fund's past return from AMFI's NAV history.",)),
            ("Expected amount", ("A ring and figures show the Invested amount, Wealth gained, Expected amount and the value In today's money at the inflation rate entered.", "Copy link and Download CSV keep the plan.",)),
            ("How it grows", ("A chart of value against money put in, year by year, with a band for returns 3 points lower or higher.",)),
            ("Year by year, Goal planner, Cost of waiting, After tax", ("Tabs give a yearly table, the monthly amount a goal needs, what starting later costs, and an estimate of equity capital-gains tax.",)),
            ("Disclaimer", ("Information only, not investment advice; it assumes the same return every month.",)),
        ),
        (("Mutual funds", "/funds"), ("P/E, EPS & PEG calculator", "/eps-calculator"),)),
    "xirr-calculator": PageText(
        "The XIRR calculator on FinLit finds the one yearly rate of return that fits cash invested and withdrawn on separate dates, matching Excel's XIRR method. Enter a monthly SIP, a lump sum or any dated cash flows plus today's value, then read the XIRR, the gain, the absolute return and each cash flow checked.",
        (
            ("Monthly SIP, Lump sum, Any cash flows", ("Monthly SIP takes the Monthly instalment with the First and Last instalment dates; Lump sum takes the Amount put in and the Date put in.", "Any cash flows is a table of dated rows marked Money put in or Money taken out, with Paste from a spreadsheet.",)),
            ("Value now", ("Value now and Value as on give what the units are worth on a date (0 if everything was taken out), and Name it (optional) labels the result.",)),
            ("XIRR", ("The result card shows the XIRR a year with an up or down arrow, Value now, Weighted average days, Put in, Taken out, Gain or Loss and Absolute return.", "Notes explain that under a year the rate is scaled up, and that flows changing direction can give more than one rate.",)),
            ("Each cash flow", ("A table brings every cash flow back to the first date at the XIRR, so the column adds up to zero.",)),
            ("About XIRR", ("It gives the formula Σ cash flow_i ÷ (1 + r)^((d_i − d_0) ÷ 365) = 0, solved by Newton's method from 10% as in Excel, and offers Excel's own example to try.",)),
            ("Disclaimer", ("Information only, not investment advice: XIRR describes the dates and amounts entered and is not a forecast.",)),
        ),
        (("XIRR in the glossary", "/glossary/xirr"), ("SIP calculator", "/sip-calculator"), ("Mutual funds list", "/funds"),)),
    "sharpe-ratio-calculator": PageText(
        "The Sharpe ratio calculator on FinLit turns a run of returns (monthly, weekly or daily), or a list of prices and NAVs, into a yearly Sharpe ratio: the mean return in excess of a risk-free rate per unit of standard deviation. It shows the ratio, the figures behind it, a table of every period and the exact formula used.",
        (
            ("Understanding the Sharpe ratio", ("A guide, open on a first visit, says what the ratio measures, how it differs from the Sortino ratio, and six steps to use the calculator.",)),
            ("Calculate Sharpe ratio", ("Choose Enter returns (%) or Enter prices / NAVs, oldest first, pick the Frequency (Monthly, Weekly or Daily) and type the Risk-free rate (annual).", "Advanced options set the standard deviation to Sample (n − 1) or Population (n), offer quick 0% or 6% rates and load the worked example.",)),
            ("Results", ("The panel gives the Sharpe ratio a year, how the number is usually read (below 1, 1 to 2, above 2), What this means, and the standard deviation, mean return, mean excess, ratio a period and periods below the rate.", "It also states the Sortino ratio on the same returns.",)),
            ("Period-wise breakdown", ("A table lists each period's return, excess return and (Excess − mean)², with periods below the risk-free rate marked ▼.",)),
            ("Methodology", ("Cards give Sharpe = (x̄ ÷ s) × √m, s = √( Σ (x_t − x̄)² ÷ (n − 1) ), with r_f = (1 + R_f)^(1/m) − 1 and m of 12, 52 or 252.",)),
            ("Disclaimer", ("Information only, not investment advice; the page's FAQ follows it.",)),
        ),
        (("Sortino ratio calculator", "/sortino-ratio-calculator"), ("Sharpe ratio in the glossary", "/glossary/sharpe-ratio"), ("Mutual funds list", "/funds"),)),
    "sortino-ratio-calculator": PageText(
        "The Sortino ratio calculator on FinLit works out a yearly Sortino ratio from monthly, weekly or daily returns, or from prices and NAVs: the mean return in excess of a minimum acceptable return (MAR) divided by the downside deviation, where only shortfalls count. It shows the ratio, its supporting figures, each period's shortfall and the formula used.",
        (
            ("Understanding the Sortino ratio", ("A guide, open on a first visit, explains why downside risk matters, how the ratio differs from the Sharpe ratio, what the MAR means and six steps to use it.",)),
            ("Calculate Sortino ratio", ("Choose Enter returns (%) or Enter prices / NAVs, pick Monthly, Weekly or Daily, and type the Minimum acceptable return (MAR) (annual).", "Advanced options set whether the downside deviation divides by All periods or Periods below the MAR.",)),
            ("Results", ("The panel gives the Sortino ratio a year, how the number is usually read, What this means, and the downside deviation, mean return, MAR a period, mean excess and periods below the MAR.", "It also states the Sharpe ratio on the same returns.",)),
            ("Period-wise breakdown", ("Each period's return, excess return and Shortfall², with periods below the MAR marked ▼; only those add to the downside deviation.",)),
            ("Methodology", ("Cards give Sortino = (x̄ ÷ DD) × √m, DD = √( Σ min(0, x_t)² ÷ n ), with mar = (1 + MAR)^(1/m) − 1.", "If no period falls below the MAR, the ratio is undefined and the calculator says so instead of showing a number.",)),
            ("Disclaimer", ("Information only, not investment advice; the page's FAQ follows it.",)),
        ),
        (("Sharpe ratio calculator", "/sharpe-ratio-calculator"), ("Downside deviation in the glossary", "/glossary/downside-deviation"), ("Mutual funds list", "/funds"),)),
    "eps-calculator": PageText(
        "The P/E, EPS & PEG calculator on FinLit turns four company figures (net profit, preference dividends, share count and share price) into EPS (earnings per share), P/E, PEG and an implied 5-year EPS. Further tabs project EPS under a growth rate you set, compare Bear, Base and Bull cases and export the numbers.",
        (
            ("Inputs", ("Start from a company fills net profit, diluted shares and the latest price from FinLit's stored figures, or you type Net profit (₹ crore), Preference dividends (₹ crore), Weighted average shares (crore) and Current share price (₹), with a Basic or Diluted EPS measure.", "EPS growth assumption takes the expected EPS growth (CAGR) for the next 5 years, with quick picks from 5% to 25%.",)),
            ("Calculated results", ("Tiles show EPS (₹), P/E ratio, PEG ratio and Implied 5Y EPS (₹), each with its working.", "The note reads: EPS = (Net profit − Preference dividends) ÷ weighted average basic or diluted shares, as selected.",)),
            ("Scenarios & valuation", ("Two tables show PEG at other growth rates and the indicative price at P/E multiples from 15x to 35x, then Future EPS & valuation gives the projected EPS (current EPS × (1 + g)^n), the implied price and the potential price return.",)),
            ("Sensitivity", ("A grid gives the implied future price or the potential price return for each growth rate and end-of-period P/E.",)),
            ("Charts", ("Year-by-year charts of projected EPS and the implied price path, and Bear, Base and Bull cases side by side.",)),
            ("Export", ("Copy share link, Download CSV (Excel) and Print / PDF.",)),
        ),
        (("What is EPS?", "/glossary/earnings-per-share-eps"), ("PEG ratio", "/glossary/peg-ratio"), ("DCF calculator", "/dcf-calculator"),)),
    "dcf-calculator": PageText(
        "The DCF valuation calculator on FinLit estimates a company's value per share from ten years of projected free cash flow, a discount rate and a terminal value. It sets the intrinsic value against today's price and shows a safety price, sensitivity grids, Bear, Base and Bull cases and a reverse DCF. The calculator itself needs the Gold plan.",
        (
            ("How this calculator works", ("A drop-down, closed at first, explains a DCF in six points, five steps to use it and what you get: intrinsic value per share, price against estimated value, the three cases, a sensitivity grid and year-wise cash flow.",)),
            ("DCF calculator", ("For a signed-out visitor the calculator is faded behind a lock card reading Gold plan, with Unlock with Gold and Compare plans.",)),
            ("Assumptions", ("Behind the lock you enter Starting free cash flow (₹ Cr), Growth for years 1–5 and 6–10, Terminal growth, Discount rate (with a CAPM and WACC helper), Margin of safety, Market cap, Share price, Net debt, Shares and the Terminal value method.",)),
            ("How it is built, Year by year, Sensitivity, Bear, base, bull, Reverse DCF", ("The result card gives Intrinsic value per share, Current price, Upside / downside, Safety price and Bear · Base · Bull, and these tabs show the working.",)),
            ("Methodology and important notes", ("It states the terminal value as FCF10 × (1 + terminal growth) ÷ (discount rate − terminal growth), Equity value = enterprise value − net debt, and Safety price = value per share × (1 − margin of safety).",)),
            ("Disclaimer", ("Information only, not investment advice: a calculation tool for education, and an estimate from the inputs, not a forecast of the share price.",)),
        ),
        (("What is a DCF?", "/glossary/discounted-cash-flow-dcf"), ("Compare plans", "/plans"), ("P/E, EPS & PEG calculator", "/eps-calculator"),)),
    "macro": PageText(
        "India macro insights on FinLit gathers the official numbers behind Indian markets: CPI and WPI inflation, GDP growth, industrial production, unemployment, the RBI repo rate, forex reserves and the rupee, from MoSPI and the RBI. Each figure opens its history, inflation is read against the RBI's mandate, and any two measures can be charted together.",
        (
            ("Latest figures", ("Cards give each measure's latest value, its source (or Derived for the real rate), the change from the period before, the figure a year earlier and a small trend line; selecting a card opens its history.",)),
            ("History", ("Tabs for Inflation, GDP growth, Industry and jobs, Interest rates, Real rate, Reserves and rupee, Brent crude, Copper and aluminium, Natural gas and Rupee draw each series over a chosen range, with a CSV download.",)),
            ("Is inflation inside the RBI's mandate?", ("A gauge places CPI inflation against the 2-6% tolerance band and shows quarterly averages, since the rule counts quarters in a row outside the band.",)),
            ("What is getting dearer", ("A colour table of CPI by division, all India, year on year, for the latest twelve months, sorted by the latest month.",)),
            ("Build your own chart", ("Pick any two measures to draw them on a 0-100 scale and read their correlation, which shows moving together, not one causing the other.",)),
            ("RBI rates today", ("Policy rates read from rbi.org.in and the latest repo rate decisions, followed by What the reserves are made of, Data coverage and Sources.",)),
        ),
        (("FII & DII flows", "/fii-dii"), ("IPO", "/ipo"), ("Screen companies", "/screener"),)),
    "fii-dii": PageText(
        "FII & DII flows on FinLit tracks how much money foreign portfolio investors and domestic institutions put into or took out of the Indian cash market on each trading day, in ₹ crore. It shows the latest session, streaks, cumulative and daily charts, calendars, monthly tables, F&O positioning, NSDL's FPI figures and a downloadable day-by-day record.",
        (
            ("Latest session", ("FII / FPI and DII cards give each side's net for the latest trade day, marked Net bought or Net sold, with the Net combined (FII + DII) figure.", "They are provisional end-of-day figures for the cash market; FII streak, DII streak and the recent sessions' totals sit beside them.",)),
            ("FII/DII activities", ("Cumulative lines or Daily net bars with a 20-session average, over a chosen range, with the totals for that range.",)),
            ("Daily flow calendar", ("One square per trading day for FII / FPI and DII, coloured by the size of the net flow; selecting a day shows its figures.",)),
            ("Month by month and year by year", ("Net flow for each calendar month and the year's total, for FII or DII, followed by Compare periods for any two periods side by side.",)),
            ("Derivatives positioning (F&O) · Participant-wise open interest", ("Long and short contracts outstanding for FII, DII, Pro and Client; FPI flows across asset classes adds NSDL's equity, debt and hybrid figures.",)),
            ("Day-by-day data", ("A searchable, sortable table of every session with each date's source and Download everything (CSV); Sources and method explains how each figure and total is made.",)),
        ),
        (("India macro insights", "/macro"), ("Screen companies", "/screener"),)),
    "status": PageText(
        "FinLit status is a public page showing whether the FinLit site and its key data services are responding at this moment. A checker on the server tests each service once a minute; the page gives one headline, marks each service Up, Down or Degraded with its recent record, and refreshes on its own.",
        (
            ("Status", ("Under the FinLit label, a line says each service is checked from the server once a minute and that the page refreshes by itself.",)),
            ("Overall headline", ("A card leads with one of four headlines: Everything is up, Some services are degraded, Something is down, or Status not available right now.",)),
            ("Each check", ("Each service is listed by name with the share of its last checks that were good, when it was last checked (in IST) and a tag: Up, Down, Degraded or Not checked yet.", "Degraded means the service answers now but fewer than 99% of its recent checks were good.",)),
            ("Read time", ("The card ends with the time the status was read; if it cannot be read, the page says the site may be under repair and to try again in a minute.",)),
        ),
        ()),
    "markets/seasonality": PageText(
        "Seasonality and cycles on FinLit looks back at how India's broad, sector and theme indices moved in each calendar month, which sectors usually ran ahead of the NIFTY 500 in a given month, and how sector leadership changed from year to year. Every figure is worked out from FinLit's own daily index closes and looks only at the past.",
        (
            ("Seasonality and cycles", ("The opening states the calendar years covered, how many indices and the source, with links to Markets today, Sector Pulse and Sector Rotation.",)),
            ("One index, month by month", ("Pick an index (Nifty 50 first) and, if you like, Compare with a second; a summary names its strongest and weakest average months, this month so far and the average of the month coming up.", "The chart Each month: the average, and every year marks each year's move, and the table Every month, year by year shows how often each month ended higher.",)),
            ("Sectors by month", ("Choose a month to rank sectors and themes by their average gap against the NIFTY 500 and the years they were ahead; The whole calendar shows that gap for all twelve months.",)),
            ("Sector cycles", ("A table ranks sectors and themes by each calendar-year move, and a chart shows a chosen sector's last 12 months minus the NIFTY 500's.", "A note says industry cycles are not shown yet, as the site keeps month-by-month history for indices only.",)),
        ),
        (("Markets today", "/markets"), ("Sector Pulse", "/sectors"), ("Sector Rotation", "/sectors/rotation"),)),
    # task #751 E1: the deals' own Markets page (what the News & filings desk and its rail card showed)
    "markets/block-bulk-deals": PageText(
        "Block and Bulk Deals on FinLit lists NSE's bulk, block and short-selling deals, each trade counted once when NSE files it as both a bulk and a block deal. It shows who bought and sold, how much, at what price, the share of the company traded and how the share has moved since the deal.",
        (
            ("Bulk & block deals", ("Bulk deals and block deals each with their trades and a bar of bought against sold, then Largest this week: the three biggest deals of the last 7 days with the side, stock, client and value.",)),
            ("Every deal", ("Bought and sold for bulk and block deals and the short-selling shares, then a table of each deal: stock, date, client, side, quantity, price, value, % of equity and the change since the deal, with most active shares and clients.", "Filters for side, kind, period and value, a CSV download and the anchor lock-ins ending in the next 45 days.",)),
            ("Source", ("A closing line reads \"Deals as NSE published them. Information only, not investment advice.\"",)),
        ),
        (("Markets today", "/markets"), ("News & filings", "/news"), ("IPO", "/ipo"),)),
    "documents": PageText(
        "Annual reports & presentations on FinLit collects documents that listed companies file with the exchanges: annual reports and investor presentations first, and call transcripts, offer documents, results filings and other filings behind a type filter. Each card names the company, links to the filing and shows its date and the sentiment of its wording.",
        (
            ("Annual reports & presentations", ("The header says the documents are linked to the exchange, and a switch, Only my watchlist, narrows the list to companies on your watchlist.",)),
            ("Search and type filter", ("A box, Search company or title, and type chips: Annual reports & presentations, Annual report, Investor presentation, Call transcript, Offer document, Results filing, Other filing and All filings.",)),
            ("Document cards", ("Each card shows the document type, a sentiment chip, the title linked to the filing and the company linked to its report, with the day it was filed.", "A first set of cards appears, with a Show more button and a line saying how many match.",)),
            ("No annual reports or presentations yet", ("When nothing matches, the page says Filings appear as companies are loaded, with a button to show all filings.",)),
        ),
        (("News", "/news"), ("Results", "/results"), ("Research", "/research"),)),
    "browser-extension": PageText(
        "The FinLit browser extension is a free add-on for desktop Chrome, Edge and other Chromium browsers. Highlight a finance word or the name of a listed company on any website and a compact card opens with the term's meaning and formula, or the company's key figures and, on Gold, its FinLit Prism score. This page covers setup and privacy.",
        (
            ("Add FinLit to your browser", ("An Add to Chrome button opens the Chrome Web Store; on a phone, Firefox or Safari the box reads Open this page in Chrome or Edge on a computer.", "Four lines list what it does: Any term, in plain words; A company's score at a glance; One click, any page; Only what you select.",)),
            ("Example card", ("An example card for a made-up company, Example Industries Ltd, shows FinLit Prism with its four parts and the key figures MCap, PE, ROE and Debt/Equity.",)),
            ("Try it here", ("With the extension installed, a sentence with highlighted words such as EBITDA and Return on equity lets you try the green FinLit button.",)),
            ("Questions", ("Answers cover whether it is free, why it asks to run on all websites, what it sends to FinLit, how to remove it and whether it is advice.",)),
            ("Privacy of the FinLit browser extension", ("It reads only the words you select and never sends them; for a recognised company it asks finlitventures.com for that one company by its stock symbol.", "It stores a few items on your device only and has no tracking, analytics or advertising.",)),
        ),
        (("Glossary", "/glossary"),)),   # 21 Dec 2026: Connect AI assistants (/mcp) is for administrators only
    "funds": PageText(
        "The Mutual funds page on FinLit is a table of mutual fund schemes from AMFI's NAV files. Each row shows the scheme's category, latest NAV, 1 year return, 3 and 5 year returns as yearly rates, fund size, expense ratio and a five-check checklist. Readers can search, filter, sort, choose columns and tick funds to compare.",
        (
            ("Mutual funds", ("The header reads \"Mutual funds in your chosen categories by returns, latest NAV, checklist and more.\"", "Tabs: All funds, Mutual Fund Score screener, Compare, ETFs and SIP Pulse.", "Buttons open \"Mutual fund industry trends\" and \"Import my mutual funds\".",)),
            ("How to read this table", ("A closed drop-down, \"What each column means and where the figures come from\", in three groups: Understanding returns, Understanding mutual fund scores, and Fund data and methodology.",)),
            ("Quick screens", ("Chips: ELSS (Tax Savings), Large-Cap Funds, Flexi Cap Funds, Small-Cap Funds, Money Market Funds and Corporate Bonds.", "Filters: Search, Fund type, Fund house, Plan, Option, Return range, and More filters with Status, Fund size, Expense ratio and Fund age.", "The score range is marked \"A Gold filter\".",)),
            ("Chosen categories, Ready list, Wishlist", ("Three views of the list; the Wishlist needs a free sign-in.",)),
            ("Mutual fund market overview", ("Five figures: Schemes, Rose over 1 year, Median return, Median expense and Largest fund.", "Columns: Category, Mutual Fund Score (a lock for the Gold plan), NAV, 1 year, 3 yrs p.a., 5 yrs p.a., Fund size, Expense ratio and Checklist.", "Ticked funds gather in a compare bar; 2 to 4 can be compared.",)),
            ("Disclaimer", ("A closed box shows \"Mutual fund investments are subject to market risks; read all scheme-related documents carefully.\"", "\"Questions about this page\" follows.",)),
        ),
        (("Mutual Fund Score screener", "/fund-score-screener"), ("SIP Pulse", "/sip-pulse"), ("What the score means", "/methodology/mf-score"),)),
    "fund-score-screener": PageText(
        "The Mutual Fund Score screener on FinLit is a Gold plan tool that sets out each scored mutual fund's Mutual Fund Score beside its four parts (Performance, Risk, Cost, Quality). A signed-out visitor sees the header, the fund tool tabs, a card saying what the Gold plan opens here and an example layout with no real fund.",
        (
            ("Mutual Fund Score screener", ("A back link, \"← All mutual fund schemes\", sits above the header, which carries a Gold tag with a lock.", "The header reads \"Every scored fund's Mutual Fund Score, with its four parts.\" and links to \"What the score means\".", "Tabs lead to All funds, Mutual Fund Score screener, Compare, ETFs and SIP Pulse.",)),
            ("Gold plan", ("A locked card lists what the tool offers: \"The Mutual Fund Score of every scored fund, with its four parts\".", "It adds filters by category, plan, score, each part, cost, size and age, and category leaderboards, compare and a CSV download.", "Its button reads \"Unlock with Gold\", with \"Pricing at launch · Compare plans\" under it.",)),
            ("Example of the fund score screener", ("Behind the card, a sample table is marked \"Layout only. Example rows with no real fund or figure.\"", "Its columns are Fund, Score, Performance, Risk, Cost and Quality, with dashes in place of figures.",)),
            ("What the score means", ("A last line says the score describes a fund's health from its past figures and is information only, not investment advice, with a link to the method page.",)),
        ),
        (("What the score means", "/methodology/mf-score"), ("All mutual fund schemes", "/funds"), ("Compare plans", "/plans"),)),
    "etfs": PageText(
        "The ETFs page on FinLit is a table of exchange-traded funds listed on the NSE. Each row shows the ETF's category, last closing price, 1 day, 1 year and 5 year price returns, expense ratio, price against NAV and average value traded a day. Readers can search, filter, choose columns and tick up to four ETFs to compare.",
        (
            ("ETFs", ("The header reads \"Price and 1-day, 1-year and 5-year returns of every NSE ETF; search, filter, compare up to four.\"", "Buttons open Compare ETFs, ETF vs index fund (marked as a Gold feature) and Mutual funds.",)),
            ("Quick screens", ("Chips for Equity, Gold, Silver, Debt, International and Liquid, each with how many ETFs it covers.", "Filters: Search, Type, Category and Fund house; More filters adds Expense ratio, Traded a day, 1-year price return, Premium to NAV and 5-year price return (total).",)),
            ("Columns", ("The table shows Category, Price, 1 day, 1 year, 5 years, Expense ratio, Price vs NAV and Traded a day; Fund house can be added.", "A dash means the figure is not available, with a short word under it saying why.",)),
            ("Compare", ("Ticked ETFs gather in a bar under the table; with two or more, a button opens the comparison.",)),
            ("Disclaimer", ("A closed box keeps \"Information only. Not investment advice. Past returns do not guarantee future returns.\" in view.", "Its details say prices are NSE closing prices, returns leave out dividends, and 5 years is the total change, not a yearly rate.",)),
            ("Questions about this page", ("ETF questions follow, such as \"Which ETFs are listed?\" and \"Do the returns include dividends?\"",)),
        ),
        (("Price return", "/glossary/price-return"), ("Premium and discount to NAV", "/glossary/premium-and-discount-to-nav"), ("Mutual funds", "/funds"),)),
    "sip-pulse": PageText(
        "SIP Pulse on FinLit reads AMFI's Monthly Category Report for the latest month: equity fund net inflow, folios, how money spread across the equity categories, and the whole industry's flows. A second part groups sector and theme funds and compares their size, returns, largest falls and costs. It is free and describes; it does not advise.",
        (
            ("In 30 seconds", ("Short lines on the month: what equity funds took in, how many equity categories took in more, and where money moved.", "A bar links the five parts (Overview, SIP health, Where money moved, Sector funds, What it means) and offers \"Take the tour\".",)),
            ("Overview", ("Tiles in four groups: Money coming in (equity funds), Investors, Where the money went, and Whole industry.", "\"Numbers most people miss\" turns the month's figures into short cards.",)),
            ("SIP health", ("\"Is money still coming in every month, and are investors staying? Told from AMFI's flows and folios.\"", "Charts show equity fund net inflow each month and folios at month end; \"SIP figures: not shown, and why\" explains the blanks.",)),
            ("Where money moved", ("Charts set every equity category against the month before, give each category's share of equity inflow, and follow small, mid and flexi cap funds.",)),
            ("Sector funds", ("A sector map, money in each sector, 1-year return, return vs fall, SIP return, yearly cost and new funds launched.", "A full sector table follows; a sector's card links to Sector Pulse and Rotation.",)),
            ("What it means", ("Readings of the month, each worked out from the figures above.", "A closed note reads \"For learning only, not investment advice.\" and names the sources.",)),
        ),
        (("Sector Pulse", "/sectors"), ("SIP calculator", "/sip-calculator"), ("Mutual funds", "/funds"),)),
    "news": PageText(
        "News & filings on FinLit lists every exchange filing of the listed Indian companies it covers for the last 7, 30 or 90 days, newest first. Each filing has a plain headline, a topic, how much a filing of that type usually matters (High, Medium or Low impact) and how its wording leans; routine paperwork is tucked away.",
        (
            ("News & filings", ("The lead reads \"Every exchange filing, read for you: how its wording leans, and how much it usually matters.\"", "Play digest walks through the newest filings worth a look, one company at a time; Saved and Alerts for My names sit beside the title.",)),
            ("Filters", ("Search a company or filing, the period (7D, 30D, 90D), Newest or Important first, Impact (High, Medium, Low) and Tone of the wording (Neutral–negative, Neutral, Neutral–positive, Not scored), each with its count.", "Topic chips with counts, quick views, a day picker, Hide routine and My names only; a company can be picked to see only its filings, with its own filings, presentations and annual reports below.",)),
            ("The feed and the reader", ("Filings come by day, each row with its tone, the company, the plain headline and topic, the impact and a link to the exchange's PDF.", "Selecting a row opens the reader: the tone and why, In brief (written from a fixed template, not by AI), the filing in plain words with the exchange's own headline, and more from the same company.",)),
            ("Explore", ("The Filing pulse is a grid of six topic groups by the latest seven days; Decode the filing is a short quiz on what filing types mean; My names lists the filings of the companies in a member's watchlists and portfolio.", "A closing line reads \"Filings as the companies filed them with the exchange; the topic, plain headline and sorting are FinLit's. Information only, not investment advice.\"",)),
        ),
        (("News Journal", "/news/journal"), ("Block and Bulk Deals", "/markets/block-bulk-deals"), ("Results", "/results"),)),
    "news/journal": PageText(
        "The News Journal is FinLit's own writing on market news from India and abroad. Each post card gives its region, title, short summary, writer, date, reading time, tags and the number of sources it draws on, and opens a full post ending in a numbered source list. A column of live exchange filings runs beside the posts.",
        (
            ("News Journal", ("The header links to News & filings, Results, FII & DII and India economy.",)),
            ("Region", ("When posts come from more than one region, chips filter the list by region, each with its post count.",)),
            ("Newest first", ("Each card shows the region, title and summary, then \"By\" the writer, the date, \"min read\", tags and its count of sources.", "With no posts, the page says \"No journal posts yet\" and that every post names its writer, its date and its sources.", "A closing line says the posts describe events and markets, and are not investment advice.",)),
            ("Live from the exchanges", ("\"Company filings and results as the exchanges publish them, newest first.\"", "Each line gives the company, the day and the source, ending with \"All news & filings →\".",)),
        ),
        (("All news & filings", "/news"), ("FII & DII", "/fii-dii"), ("India economy", "/macro"),)),
    "world/sources": PageText(
        "Global Desk sources is FinLit's register of what its Global Desk reads: central banks, regulators, exchanges, statistics offices, the business press and market data. For each source the page gives its topic and region, how often FinLit reads it, whether it is working now, the backups behind it, its known limits, and the credit line printed with its figures.",
        (
            ("At a glance", ("Four tiles: Live now (sources FinLit reads today), Coming (arrive as the desk is built), Topics, and Regions (India, US, Europe, Asia, Global).", "A line under them names the source read most recently.",)),
            ("How the Global Desk reads the world", ("Three steps: Read (official sites, market data and news feeds), Check (a backup takes over if a source stops answering) and Show (on the Global Desk, with the source named).",)),
            ("Coverage map", ("A grid of areas against regions: how many sources the desk has in each, and how many FinLit reads today.", "Choosing a square lists its sources.",)),
            ("Explore the sources", ("Search, a State switch (All, Live now, Coming), Area and Region lists, and two views: By topic or Table.", "By topic shows each topic's first choice and backups; Table lists Source, Topic, Region, How often and State.",)),
            ("What the states mean", ("A side column explains the states, from Serving now and Standing by to Not answering, Paused and Coming.", "Boxes follow on FinLit gauges, Methodology and corrections, How FinLit uses AI, and Report a problem, where a person reads every message and the team usually replies within one working day.",)),
        ),
        (("See the gauges", "/world/gauges"), ("Read the methodology", "/world/methodology"), ("Markets today", "/markets"),)),
    "world/gauges": PageText(
        "FinLit gauges are figures FinLit calculates on its own from public data: an overnight India signal, the Indian ADR premium, a dollar gauge, an India import basket, shipping-lane stress and a Nifty 50 realised volatility stand-in for India VIX. Each tile gives its latest figure, as-of date and sources, and opens its inputs, method and history.",
        (
            ("The gauges", ("Each tile has the gauge's name, how often it is worked out, a one-line meaning, the latest figure and its change.", "Under it come \"As of\" a day, \"Computed by FinLit from\" its sources, and \"How it is computed\" with the day's sum.", "A blank tile says \"Why it is blank\"; opened, a tile lists the inputs, method, formula, sources and history.",)),
            ("Coming", ("Gauges not built yet, Policy path and India activity pulse, each with the reason.",)),
            ("How to read a gauge", ("\"As of\" is the day the inputs describe, not the day FinLit worked it out.", "\"A dash means an input is missing or too old; the reason is shown, and nothing is filled in.\"",)),
            ("Where the inputs come from", ("Every source a gauge reads is in the Global Desk's register, linked as Global Desk sources.",)),
            ("Report a problem", ("Readers can write in with the gauge and the day; a person reads every message, and the team usually replies within one working day.",)),
        ),
        (("Global Desk sources", "/world/sources"), ("Markets today", "/markets"), ("India economy", "/macro"),)),
    "world/markets": PageText(
        "World markets on FinLit puts markets outside India on one screen: GIFT Nifty, world indices, US futures, Indian ADRs, currencies, yields, commodities, crypto and volatility. Every tile credits where its figure came from, how late it is by design and when it is for, and adds FinLit's line on how that market reaches India.",
        (
            ("GIFT Nifty", ("A status line gives how many markets have a figure and are trading now, and says the screen refreshes every 5 minutes.", "\"India before the open: Nifty 50 futures traded in GIFT City\", with its gap to the Nifty 50's last close.", "When its last trade is old, the India funds and ADRs in New York stand beside it.",)),
            ("Live strip", ("TradingView's real-time currencies, crypto and index prices; FinLit's own figures show when it cannot load.",)),
            ("World markets", ("Tabs: Indices, US futures, Funds and ADRs, Currencies, Rates, Commodities, Crypto, Volatility, FinLit gauges and Emerging markets.", "Funds and ADRs adds \"Each ADR beside its NSE close\" in rupees a share; Emerging markets sets India beside other emerging economies.",)),
            ("How to read a tile", ("The large figure is the latest, with its change; under it are the source, the delay and the India time or day it is for.", "\"A dash means the figure is missing or too old; the reason is shown, and nothing is filled in.\"",)),
            ("Where the figures come from", ("A side column adds \"Where the markets are\", a globe coloured by each market's last day's move, the credit lines, and Report a problem.",)),
        ),
        (("Markets today", "/markets"), ("FinLit gauges", "/world/gauges"), ("Global Desk sources", "/world/sources"),)),
    "world/methodology": PageText(
        "The Global Desk methodology page explains how FinLit's Global Desk groups news items into stories, tags them with world drivers by written rules, and judges whether a story concerns India. It also shows whether each source lane is on time, the precision and recall of the desk's labels on a gold set of headlines, and a log of corrections.",
        (
            ("How the desk works", ("A story: items from the last 72 hours that report the same event are grouped into one story.", "Driver labels come from FinLit's written rules only: \"No AI decides a label.\"", "An impact card is marked \"AI-assisted · reviewed\" or \"AI-assisted · not reviewed\".",)),
            ("Sources and lanes", ("A table gives each lane's Read, Late after, Behind after, State and Last good read.", "It links to Global Desk sources for each source's delay and credit line.",)),
            ("How often the driver labels are right: the gold set", ("Precision and recall for Driver labels, Entity links and India relevance, each with the floor under which the build fails.", "\"Who labelled it\" says the first labels were machine-written by an AI coding session, not by a person.", "A note calls it a method figure, not a measure of markets, prices or returns.",)),
            ("Corrections", ("Each entry gives what was wrong, what changed, when and by whom; an entry is never edited or deleted.", "With none, it reads \"No corrections have been logged yet.\"",)),
            ("On this page", ("Side boxes list the parts, link to every source, and ask readers to report a mistake by email.",)),
        ),
        (("Global Desk sources", "/world/sources"), ("FinLit gauges", "/world/gauges"), ("News & filings", "/news"),)),
    "methodology/mf-score": PageText(
        "The Mutual Fund Score page on FinLit explains what the score describes: a 0 to 100 health check of a fund's past NAVs, costs and portfolio against funds of the same category and plan. It covers the four parts, who a fund is compared with, how NAV history sets its status, the labels and colours, and common questions.",
        (
            ("What the score is, and what it is not", ("It is a health check against funds of the same kind; it is not a forecast and not a return against an index.", "For debt funds it sees the effect of a credit problem, not its cause, and it is not advice.",)),
            ("Four parts, one total", ("The total runs from 0 to 100 and combines Performance, Risk, Cost and Quality, each shown as Strong, Fair or Weak.", "Each part has a plain question, such as \"Is the fund proven, big enough and built soundly?\"",)),
            ("Who a fund is compared with", ("Funds of the same category and plan: Direct plans with Direct, Regular with Regular.", "Under \"Gaps are shown as gaps\", a figure a fund has not reported never helps its score.",)),
            ("History and status", ("36 or more months of NAV history: Rated; 12 to 35: Provisional, label at most Healthy; under 12: Not rated.", "Under \"Freshness\", scores are worked out every night and stored once a week.",)),
            ("Questions", ("Questions open in place, such as \"Why do two funds with the same return have different scores?\" and \"Why are Direct and Regular plans scored separately?\"",)),
            ("Labels and colours", ("Labels run Poor, Weak, Average, Healthy and Strong; green from 70, orange from 50 and red under 50.", "It also lists what this version does not score.",)),
        ),
        (("Mutual Fund Score screener", "/fund-score-screener"), ("All mutual fund schemes", "/funds"),)),
    "leadership-label": PageText(
        "The leadership label page on FinLit explains the three labels a company page can show, Leader, In line and Laggard, which compare a stock's share price over the last 12 months with similar companies and its sector index. It covers what each label says, three things to read beside it and its limits. It describes past prices only.",
        (
            ("Leader, In line, Laggard", ("The page opens with \"How a stock's last 12 months compare with similar companies. It looks back; it does not predict.\"", "A note says the label describes past performance and is not advice and not a signal to trade.",)),
            ("What each one says", ("Leader: among the stronger performers of its peer group over the last 12 months, and ahead of its sector index.", "In line: in the middle of its peer group, or not clearly apart from it.", "Laggard: among the weaker performers of its peer group, and behind its sector index.",)),
            ("Three things to look at", ("The peers, shown on the stock page; the direction, \"Gaining\" or \"weakening\"; and the company's Growth & Profitability score, since the label is about the share price.",)),
            ("What to keep in mind", ("Labels are refreshed weekly after Friday's close, and a stock can move between labels.", "The label covers prices only; thinly traded stocks and stocks with less than a year of prices have none.", "Leadership does not always last, so the label describes the past, not the future.",)),
            ("Browse research", ("A button at the end leads to the Company report page.",)),
        ),
        (("Browse research", "/research"),)),
    "glossary": PageText(
        "The FinLit Glossary is a searchable A to Z list of investing and finance terms written in plain words. Each term opens into a card: its meaning, How to use it, Why it matters and, where they apply, a formula and How FinLit measures it. Readers can browse by letter or topic, or see FinLit's own words together.",
        (
            ("Glossary", ("Under the Learn label: every term in plain words, with its meaning, why it matters, how to use it and its formula.", "Below it: a search box (Ctrl K), four tiles (Terms, Topics, New this update, Rewritten this update) and links to Insights & blog, FAQs, Learning paths and a Company report.",)),
            ("Views", ("Three buttons switch the list: Browse A to Z (by letter or topic), FinLit words (the terms behind the scores and labels) and New and updated.",)),
            ("Topic", ("A list on the left filters by topic, from All topics to groups such as Company statements, Valuation and FinLit words, each with its number of terms.",)),
            ("Letters", ("Letter buttons show one letter's terms; each row gives the term, its topic and its meaning.", "Opening a row adds Why it matters, How to use it, the Formula where there is one, How FinLit measures it, and a link to the term's own page.", "Show more loads further terms; Other letters jumps to another letter.",)),
            ("Questions about this page", ("The glossary's own questions, such as how to find a term and what FinLit words are.", "A closing note says definitions are for education only and FinLit Ventures is not registered with SEBI as an investment adviser or research analyst.",)),
        ),
        (("Price-to-earnings ratio (P/E)", "/glossary/price-to-earnings-ratio-p-e"), ("FinLit Prism", "/glossary/finlit-prism"), ("Company report: RELIANCE", "/stocks/RELIANCE"),),
        (("Learning paths", PATH_LINKS),)),   # task #786: the five ordered paths through the glossary, as the page's Learning paths strip lists them
    "faq": PageText(
        "FinLit's FAQ page gathers the questions and answers that sit at the bottom of each tool page into one list. Visitors can search every question at once or jump to a section such as Find stocks, Investment calculators or Mutual funds & ETFs, then open any answer. Each set names its page and links back to it.",
        (
            ("Questions about every page", ("Under the FAQs label, a line gives how many questions and pages are covered and notes that each page also lists its own at the bottom.", "A search box (Search all questions) keeps only the questions whose words match and opens their answers; with no match it says to try fewer or different words.",)),
            ("Sections", ("Jump links lead to each section: Overview, Find stocks, Analyse a company, Investment calculators, Charts, Markets, News & events, Mutual funds & ETFs, Your workspace and Gold dashboards.",)),
            ("Find stocks", ("Questions for the Stock screener, the Advanced stock screener and the Query builder; each set's title links to its page and shows how many questions it has.", "Sets for Gold pages carry a Plan: Gold label with a lock.",)),
            ("Analyse a company", ("Questions for the Company report, Compare companies, FinLit Prism, Profit and revenue forecasting and Premium reports, each opening as an accordion with Expand all.",)),
            ("Investment calculators", ("Questions for the P/E, EPS & PEG calculator, the DCF valuation calculator, the Sharpe and Sortino ratio calculators, and the SIP and XIRR calculators.",)),
            ("Mutual funds & ETFs", ("Questions for Mutual funds, ETFs and Mutual fund industry trends; the sections after it cover Your workspace and Gold dashboards.",)),
        ),
        (("Stock screener", "/screener"), ("SIP calculator", "/sip-calculator"), ("FII and DII flows", "/fii-dii"),)),
    "plans": PageText(
        "FinLit's Plans page sets Free beside Gold, Platinum and the two one-area plans, Mutual Fund + ETF and Equity Portfolio, in one table of tools grouped by area. Visitors open an area to see which tools and limits each plan includes. Paid plans read Launching soon, and anyone can start on Free without a card.",
        (
            ("Plans. Start free.", ("Under the title, a line says Free is where everyone starts, each one-area plan is built for one kind of investor, the combined plan joins the two, and Gold and Platinum add more tools.",)),
            ("What each plan gives you", ("A table sets Free, Gold, Platinum, Mutual Fund + ETF and Equity Portfolio side by side; Free shows ₹0 and each paid plan reads Launching soon.", "Tools sit in areas: Discover, Company 360, Quant Lab, Track & manage, Follow the market, and Learn & connect; open one to see each plan's tools and limits.", "The last row offers Start free and Notify me.",)),
            ("Combined plan", ("A card for Equity portfolio + mutual funds + ETFs: both one-area plans in one, plus All my investments, Full dashboard, Watchlists, Discussion forums and FinLit AI from Gold.",)),
            ("About these plans", ("A fold-out note explains one-area plans, single tools marked Add-on that can be added on their own, and that paid plans will be yearly.",)),
            ("Start on Free, no card needed.", ("Payments are not live yet: create a free account, then ask for a plan from the account page; the FinLit team switches it on and confirms by email.",)),
        ),
        ()),
    "services": PageText(
        "FinLit's Services page describes five conversations with the FinLit team, from a first investment to a second look at an existing portfolio, each with an Enquire button. It lists the session options, whose prices are still to be announced, introduces the DCF calculator from the Gold plan, and states plainly what the team does not do.",
        (
            ("Talk to someone about investing.", ("Under the Services label, the opening line runs from a first investment to a portfolio review and offers a first session to anyone unsure which fits.",)),
            ("Five services", ("Numbered cards for 0 → 1 investing, Wealth planning, Family financial planning, Global investing, and Portfolio review & stock research, each with a short description.", "Each Enquire button opens a short form, Tell us what you need.",)),
            ("What a session costs", ("First Session, 1 Month, 3 Months, 6 Months and 1 Year, each with an Enquire button; every price reads Price to be announced.", "A note says the website tools (screener, scores, watchlists) are separate and are on the Plans page.",)),
            ("DCF calculator", ("Labelled Gold tool: it works out a company's value from the cash it is expected to generate, with every step shown, sensitivity grids, reverse DCF, and bear, base and bull cases.", "It links to the DCF calculator, part of the Gold plan.",)),
            ("What we do not do", ("The team does not pick stocks or amounts for anyone or make claims about returns, does not manage money or place trades, and is not registered with SEBI or AMFI.", "Investments in securities markets carry market risks, and money can be lost.",)),
        ),
        (("Plans page", "/plans"), ("DCF calculator", "/dcf-calculator"),)),
    "about": PageText(
        "The About page introduces FinLit Ventures through its founder, who leads the research, and its five co-founders with their roles, then four cards on what FinLit works on and three working habits. It also states that the credentials shown are not a SEBI registration and that FinLit is not registered with SEBI or AMFI.",
        (
            ("A small team that likes explaining things.", ("Under the About FinLit label, the page says FinLit is an Indian stock and mutual fund research platform: company filings explained in plain English.",)),
            ("Who leads the research", ("A portrait and profile of Nishant Jain, the founder, who leads FinLit's research: an independent equity investor and researcher, with a LinkedIn link.", "Credentials are listed: B.Tech and a minor in finance from IIT Kanpur, CFA Level I cleared and NISM certified research analyst; the page says these are credentials, not a SEBI registration, and FinLit is not registered with SEBI or AMFI.",)),
            ("The co-founders", ("Pranshu Mishra: co-founder and Chief Technology Officer (CTO) (JEC, AI Engineer). Chinmay Jain: co-founder and Chief Operating Officer (COO) (NIT Allahabad). Rochak Jain: co-founder and Chief Business Officer (CBO) (IIT Roorkee, IIM Bangalore). Vedant Borse: co-founder and Chief Marketing Officer (CMO) (SCMS Pune). Yusra Khan: co-founder, Product & Analytics (IIT Kanpur).",)),
            ("What we work on", ("Four cards: Research (how a company earns, how much debt it carries and whether the price asks too much), Portfolio thinking (how much sits in each name and what could go wrong together), Explaining, and Beyond India (options abroad, their costs and risks).",)),
            ("Three habits", ("Think for yourself, Keep it simple and Stay steady, each in one line, followed by a button, Why we started FinLit.",)),
            ("Our standards", ("Under How we publish, three cards open the Editorial policy (how figures and readings are made and checked), Corrections (how to report an error and how fixes are dated) and Data sources (every source and how often it is read).",)),   # task #679
            *((x["q"], (x["a"],)) for x in ASKED),   # task #784: Questions about FinLit Ventures
        ),
        (("Why we started FinLit", "/why-we-exist"), ("Editorial policy", "/editorial-policy"), ("Data sources", "/data-sources"))),
    "why-we-exist": PageText(
        "FinLit's Why we exist page tells, in a few short paragraphs, why the company was started: many Indian investors have SIPs and shares but no plan for the money. It then describes the three kinds of investor the team meets, the four things FinLit offers, a six-step loop of review and change, and three working principles.",
        (
            ("Many people invest. Few have a plan.", ("Short paragraphs say many people in India began with a tip, a few SIPs and a demat account and never asked what the money is for.", "FinLit's website gives free data and tools to look at companies yourself, and the sessions give you a person to talk to; neither picks investments for anyone.",)),
            ("Three kinds of investor", ("Scattered (a few SIPs and stocks with no plan tying them together), Stuck at zero (ready to start but unsure how, how much or where) and Earning, no goals (income is fine, but nobody has asked what the savings are for).",)),
            ("Four things we do", ("Research tools (free company data, a screener and a score), Portfolio review, Financial planning tied to goals such as a home or a child's education, and Wealth planning revisited as income and life change.",)),
            ("Six steps, repeated", ("A loop of Look at where you are, Spot the gaps, Learn what you need, Act, Review and Adjust.", "Three principles follow: Goals first, Portfolio before picks, and Review before reacting.",)),
        ),
        ()),
    "contact": PageText(
        "FinLit's Contact page is a short form for sending the FinLit team a message, with the team's email address and social profiles beside it. Visitors give a name, an email address and a message, with mobile and subject optional. The page says a person reads every message and replies usually come within one working day.",
        (
            ("Write to us.", ("Under the Contact label: tell us what you need; a person reads every message, and the team usually replies within one working day.",)),
            ("Send message", ("Fields for Name, Email, Mobile (optional), Subject (optional) and Message, with a Send message button.", "The form checks the entries first, for example a valid email address and a message of at least 10 characters, and shows Message sent once it goes through.",)),
            ("Prefer email?", ("The team's address, contact@finlitventures.com, with links to FinLit on LinkedIn and FinLit on Instagram.", "A note says the team cannot give personal investment advice and asks visitors not to send account numbers or passwords, and that FinLit Ventures is a technology company not registered with SEBI or AMFI.",)),
            ("Company details", (RUN_BY, GRIEVANCE_LINE)),
        ),
        ()),
    "learn": PageText(
        "FinLit Learn is the home of FinLit's written docs on Indian industries and the economy. Visitors can search docs and companies, see what changed in the docs and which releases are coming up, browse economy docs by the question they answer, and explore industries on a map, each marked with its Sector Pulse state.",
        (
            ("FinLit Learn", ("A search box (An industry, an indicator or a company) finds docs and companies, with Try chips such as retail inflation and tariffs.", "Beside it: counts for Industries, Economy, Indices and Tool guides, the data date, and Sign in to follow docs.",)),
            ("Today", ("For you asks a signed-out visitor to sign in to see the docs for their portfolio and watchlist.", "What changed lists dated changes to the docs; Coming up lists dated releases, with a link to the Full economic calendar.",)),
            ("The economy now", ("Tiles with India's economy figures, then every economy doc grouped by the question it answers, filtered by how often it comes out.",)),
            ("Industries", ("Industries by macro-sector and sector, each with its company count and Sector Pulse state, as a Map or A to Z.", "The Moving now view and the state filters open on Platinum.",)),
            ("Indices and tools", ("Market indices and Tool guides are being written for a later phase; Also in Learn links to the Glossary, F&O Academy, Market state, Indian economy hub and Economic calendar.",)),
            ("Ask across all docs", ("Starter questions such as What does CPI inflation measure?, with a note that FinLit AI comes with paid plans.",)),
        ),
        (("Indian economy hub", "/learn/economy/indian-economy-hub"), ("Economic calendar", "/learn/economy/economic-calendar"), ("F&O Academy", "/learn/fno-academy"),)),
    "learn/sector-signals": PageText(
        "How to use Sector Pulse is a plain-words guide to the readings on FinLit's Sector Pulse pages for NSE industries. It explains the industry states, the three breadth bars, the market backdrop and leader flags, what an industry page shows, and a few habits for reading a state, then links to Sector Pulse itself.",
        (
            ("How to use Sector Pulse", ("Under Learn · Sector Pulse: what each Sector Pulse reading means for an NSE industry, and how to use it.",)),
            ("What Sector Pulse shows", ("Each morning before the market opens, Sector Pulse checks every NSE industry with enough actively traded stocks: are most of its stocks rising together, or only a few?", "It counts only liquid, established stocks, and reads small industries together within their NSE sector.",)),
            ("The four things to read", ("The state: Below trend, Bouncing back, Bouncing back after a deep fall, Rising together, Losing steam or No clear signal, each with one line.", "The three bars (stocks rising over the short, medium and longer term), the market backdrop, and leader flags for a stock at a new high while its industry is well below its own.",)),
            ("On an industry page", ("What is happening, Against the other industries (its Sector Rotation corner and rank), Breadth over the past year, and The counted stocks.",)),
            ("Good habits", ("A state describes today, not what comes next; many rebounds fade; Sector Pulse reads share prices only, not whether the businesses are sound.", "The page ends with an Open Sector Pulse button.",)),
        ),
        (("Sector Pulse", "/sectors"), ("Industry states (glossary)", "/glossary/sector-signal-states-washout-thrust-confirmed-fading"), ("Stocks rising (industry breadth)", "/glossary/stocks-rising-industry-breadth"),)),
    "learn/fno-academy": PageText(
        "The F&O Academy is FinLit's free course on how exchange-traded futures and options work in India. Ten modules of short lessons each carry a worked example in rupees and a quiz, beside a payoff diagram, a Greeks explorer and an F&O costs calculator. Progress is kept in the browser, and every lesson repeats the high risk of loss.",
        (
            ("F&O Academy", ("Under Learn: Indian futures and options in ten modules, with rupee examples and quizzes.",)),
            ("Start here", ("A progress card points to lesson 1.1, What a derivative is, in Module 1: What derivatives are, with the lessons done so far and a Start lesson 1.1 button.", "Progress is kept in this browser; signing in keeps it with your account on every device.",)),
            ("Modules", ("Ten module cards, from What derivatives are, Futures and Options basics through Option Greeks, open interest and volatility to Costs and taxes, Risk, and Rules and protections, each with a progress bar and its numbered lessons.",)),
            ("Practice tools", ("Payoff diagram (breakevens and the largest profit and loss at expiry), Greeks explorer (delta, gamma, theta and vega from the Black-Scholes model) and F&O costs calculator (STT, exchange charges, SEBI fee, stamp duty and GST on one round trip).",)),
            ("Before you start", ("The Academy is free and open to everyone and explains without telling anyone what to trade; rules are described as announced, with their circular and date.", "SEBI's own studies found most individual traders lost money in equity F&O, and examples use illustrative lot sizes and premiums.", "The footer says F&O carries a high risk of loss and that rules, rates and lot sizes change.",)),
        ),
        (("What a derivative is (lesson 1.1)", "/learn/fno-academy/what-is-a-derivative"), ("Payoff diagram", "/learn/fno-academy/payoff-diagram"), ("F&O costs calculator", "/learn/fno-academy/costs-calculator"),)),
    "learn/sector-rotation": PageText(
        "How to use Sector Rotation is a plain-words guide to FinLit's Sector Rotation page, which compares every NSE industry with the average group. It explains the four corners, broad and narrow breadth, the weekly rotation rank and the views on the page, lists a few habits for reading a corner, and links to Sector Rotation and Sector Pulse.",
        (
            ("How to use Sector Rotation", ("Under Learn · Sector Rotation: what the corners, breadth and rotation rank mean, and how to use them, with a link to Sector Rotation.",)),
            ("What Sector Rotation shows", ("Which NSE industries have been pulling ahead of the rest, and which have been falling behind: each is compared with the average group, all NSE industries and sector groups with a reading, counted equally.",)),
            ("The three things to read", ("The corner: compared over 6 months (ahead or behind) and over the last month, each industry sits in Ahead and gaining, Ahead but slowing, Behind but gaining or Behind and slowing.", "Breadth is Broad when most stocks are above their 50-day average and Narrow when a few carry it; the rotation rank lists every group weekly, with its moves since last week and 4 weeks ago.",)),
            ("The views on the page", ("Corners and Map (with the path of the last 8 weeks), Changed corner this week, Biggest rank moves, and How the ranking changed over the last 12 weekly closes.",)),
            ("Good habits", ("A corner describes the past and is not a forecast; Behind but gaining is often a short bounce; read the corner together with the industry's Sector Pulse state.", "The page ends with an Open Sector Rotation button.",)),
        ),
        (("Sector Pulse", "/sectors"), ("Rotation corners (glossary)", "/glossary/rotation-corners"), ("Rotation rank (glossary)", "/glossary/rotation-rank"),)),
    "legal/terms": PageText(
        "FinLit's Terms of use are the conditions for anyone visiting the FinLit Ventures site. The page opens with the main points in plain words: who runs it, that its research is information rather than advice, permitted use, how far the data can be relied on and where payments stand. The full terms, in 36 numbered parts, follow.",
        (
            ("Who we are", (RUN_BY, "FinLit offers investment research information, portfolio reviews and planning conversations through this website.",)),
            ("Information, not advice", ("FinLit Ventures is a technology company not registered with SEBI or AMFI, its research is information only and not investment advice, and nothing on the site is an offer, or advice to trade or keep, any security.",)),
            ("Using the site", ("You may use the site for your own personal, lawful purposes, but not scrape it, try to break its security or resell its data.",)),
            ("Accuracy", ("Figures come from company filings and market data providers and pass automated checks before a report is published, but data can still be late, incomplete or wrong and prices may lag the exchange, so the terms ask you to check the company's own filings before acting.",)),
            ("Plans and payments", ("Paid website plans are not on sale yet, sessions and reviews from the Services page are arranged with the team directly, and changes to prices or features are announced before they apply.",)),
            ("Liability", ("As far as the law allows, FinLit is not liable for losses from decisions made using the site.",)),
            ("Contact", ("Questions go to contact@finlitventures.com.", GRIEVANCE_LINE)),
            ("The full terms of use", ("The complete document covers accounts and security, permitted and prohibited use, intellectual property, FinLit Prism and the other scoring models, calculators, market data, AI answers, subscriptions, payments, the browser extension, liability, suspension, and changes to the terms.", "Indian law applies, with the courts at Jabalpur, Madhya Pradesh, subject to consumer rights.")),
        ),
        (("Privacy policy", "/legal/privacy"), ("Refund and cancellation policy", "/legal/refunds"), ("Disclaimer", "/legal/disclaimer"),)),
    "legal/privacy": PageText(
        "FinLit's Privacy policy explains what personal data the FinLit Ventures website collects, why, and what happens to it. It opens with today's facts in plain words: visit counts without cookies, Google Analytics only after consent, sign-in, the AI chat, the service providers and where data is stored. The full policy follows.",
        (
            ("What we collect", ("Details you give (name, email, mobile, messages) when you contact FinLit, enquire about a service or create an account, plus basic usage data needed to run and secure the site.",)),
            ("Why", ("To reply to you, deliver services, keep the site secure and improve it; consent is asked where the law requires it and can be withdrawn at any time.",)),
            ("Counting visits", ("Page opens are counted on FinLit's own server without cookies or anything that identifies you; your internet address is used for about a minute and not kept, and administrator and automated visits are not counted.",)),
            ("Google Analytics, only if you accept", ("Google Analytics loads only if you choose Accept on the cookie banner, then sets two cookies and receives page, device and approximate location details, never your name, email or account number; Decline or no choice loads nothing from Google, and Cookie settings changes it at any time.",)),
            ("Sign-in", ("You sign in with an email address and a password; only a salted, one-way hash of the password is kept, and administrators also use an authenticator app.",)),
            ("AI assistant", ("If you use the FinLit AI chat, its answers are built from FinLit's own data, filings and reports, with sources. Your question, the recent messages in that chat and the FinLit data needed to answer it may be sent to an outside AI service, which writes the answer for us. Your name, email, phone number, watchlist, portfolio, alerts and the facts you asked FinLit AI to remember are not sent with it; questions about them are answered on FinLit's own server. The same applies to questions you ask on the Global Desk. Do not type personal details or account numbers into the chat.",)),
            ("Who sees it", ("The service providers that help run the site (Amazon Web Services and Cloudflare for hosting, MongoDB Atlas for blog content and form messages, Resend and Amazon Web Services for email, an outside AI service, for the FinLit AI chat as described above, and Google for accepted analytics) process data on FinLit's behalf under their standard terms; personal data is not sold." + second_copy_text(SECOND_COPY)[0],)),
            ("Where it is stored", ("FinLit's server and its databases run on Amazon Web Services in Sydney, Australia, so account data is stored outside India; visits pass through Cloudflare's network, blog content and form messages are kept in MongoDB Atlas, and backups are copied over an encrypted connection to a second FinLit server in Sydney." + second_copy_text(SECOND_COPY)[1],)),
            ("Your rights", ("You can ask to access, correct, export or delete your data, or withdraw consent, by writing to contact@finlitventures.com.", GRIEVANCE_LINE, RUN_BY, "The company decides why and how your personal data is used.")),   # the page's "Who we are"; a page has ten parts at most
            ("Retention", ("Data is kept only as long as the stated purposes or the law require.",)),
        ),
        (("Terms of use", "/legal/terms"), ("Cookie policy", "/legal/cookies"), ("Research disclosures", "/legal/disclosures"),)),
    "legal/cookies": PageText(
        "FinLit's Cookie policy lists the small files the FinLit Ventures website stores in a browser. It names the one cookie that keeps a member signed in and the two that Google Analytics sets after a visitor accepts them, says that no advertising cookies are used today, and explains how to change the choice later.",
        (
            ("The sign-in cookie, always needed", ("Signing in sets one cookie, __Host-fl_session, holding a random code and no name, email address or password; for members it lasts up to 30 days and ends sooner after 7 days without a visit or on signing out.",)),
            ("Google Analytics, only if you accept", ("Accept on the cookie banner lets Google Analytics set two cookies, _ga and _ga_5LBVRHGNM0, kept for up to a year; Decline, or no choice, sets neither.",)),
            ("Advertising cookies", ("There are none on the site today, and Google's advertising features are off.",)),
            ("Your settings", ("Choices such as the light or dark theme, and the cookie choice itself, stay in the browser's own storage, not in a cookie.",)),
            ("The full cookie policy", ("The policy explains what cookies are, the uses FinLit may make of them, that consent is asked for non-essential cookies where the law requires it, and that a visitor can change or withdraw a choice at any time.",)),
        ),
        (("Privacy policy", "/legal/privacy"), ("Terms of use", "/legal/terms"),)),
    "legal/refunds": PageText(
        "FinLit's Refund and cancellation policy sets out what happens after a payment to FinLit Ventures. It says which payments can be returned, how a member asks to end a subscription and when that takes effect, how each request is reviewed, and which route an approved refund takes back to the person who paid.",
        (
            ("Where things stand today", ("Paid website plans are not on sale yet, so there is no subscription to cancel or renew on the site; sessions and reviews from the Services page are arranged with the team directly, and payment questions go to contact@finlitventures.com.",)),
            ("The policy", (
                "Purchases and subscriptions are generally final and non-refundable, except for duplicate payments, verified billing errors, technical failures attributable to FinLit, or where the law requires a refund.",
                "A cancellation can be requested through the site or by email. It ordinarily takes effect from the next billing cycle, with no refund for the unused part of an active subscription, subject to the law.",
                "Eligible refund requests are reviewed case by case, and an approved refund ordinarily goes back by the original payment method, in the time the payment gateway or bank takes.",)),
        ),
        (("Terms of use", "/legal/terms"), ("Plans", "/plans"),)),
    "legal/disclaimer": PageText(
        "FinLit's Disclaimer states what the content of the FinLit Ventures website is for: information, education and analysis. It explains how FinLit Prism and the Mutual Fund Health Score are meant to be read, where data and AI answers can fall short, and that every investment decision remains the reader's own responsibility.",
        (
            ("What the content is for", ("Data, research, tools, screeners, calculators, scores and insights are provided strictly for informational, educational and analytical purposes, and none of it is investment advice, financial planning, portfolio management or an offer to trade.",)),
            ("The scores", ("FinLit Prism, the Mutual Fund Health Score, rankings and AI-generated insights rest on methods, assumptions and data sources that can have limits, errors or changes; they help a reader understand a company or fund, are not a guarantee of performance, and are not meant to be the sole or main basis of a decision.",)),
            ("Risk", ("Investments are subject to market risks, including possible loss of capital, and past performance does not indicate future results; the page asks readers to check all information themselves and to consult a SEBI-registered investment adviser or another qualified professional before deciding.",)),
            ("Third-party data", ("FinLit does not guarantee the accuracy, completeness, reliability or timeliness of information obtained from other sources.",)),
        ),
        (("Research disclosures", "/legal/disclosures"), ("Terms of use", "/legal/terms"),)),
    "legal/disclosures": PageText(
        "FinLit's Research disclosures page states the limits of the research shown on the site. It says FinLit is not a registered adviser, explains that scores and notes come from fixed software rules, describes the FinLit Prism model and what it cannot do, lists possible conflicts, explains how company logos are used, and repeats the market risk warning.",
        (
            ("Not a registered adviser", ("FinLit Ventures is a technology company not registered with SEBI or AMFI, and research shown on the site is information only, not investment advice.", f"The same is true of {COMPANY['name']}, the company that runs FinLit.")),
            ("How scores are made", ("Scores, pros and cons, and notes are made automatically by fixed rules from filings and market data, are not reviewed one by one by an analyst and can be wrong or out of date; the FinLit AI chat's answers are built from FinLit's own data, filings and reports, with sources, and can also make mistakes.",)),
            ("Model", ("FinLit Prism, FinLit's only company score, weighs four financial-health parts (Growth & Profitability, Valuation, Quality, Risk), each read against the company's industry group; its two technical views are shown separately and are not part of the score, and the score has not been back-tested against future returns and does not predict them.",)),
            ("Conflicts", ("Team members may own or trade securities discussed on the site, before or after anything is published, and the Portfolio page's realised results from one broker statement are an unaudited record of past trades that says nothing about future returns.",)),
            ("Company names and logos", ("Names, logos and trademarks belong to their owners; a logo appears unchanged beside its company's name only to identify it and implies no endorsement or link, and a company can ask through the contact page to change or remove it.",)),
            ("Risk", ("Investments in securities markets carry market risks, including the loss of your capital, and the page asks you to read all related documents carefully before investing.",)),
        ),
        (("Terms of use", "/legal/terms"), ("Disclaimer", "/legal/disclaimer"), ("Privacy policy", "/legal/privacy"),)),
    "pricing": PageText(
        "FinLit's Plans page sets Free beside Gold, Platinum and the two one-area plans, Mutual Fund + ETF and Equity Portfolio, in one table of tools grouped by area. Visitors open an area to see which tools and limits each plan includes. Paid plans read Launching soon, and anyone can start on Free without a card.",
        (
            ("Plans. Start free.", ("Under the title, a line says Free is where everyone starts, each one-area plan is built for one kind of investor, the combined plan joins the two, and Gold and Platinum add more tools.",)),
            ("What each plan gives you", ("A table sets Free, Gold, Platinum, Mutual Fund + ETF and Equity Portfolio side by side; Free shows ₹0 and each paid plan reads Launching soon.", "Tools sit in areas: Discover, Company 360, Quant Lab, Track & manage, Follow the market, and Learn & connect; open one to see each plan's tools and limits.", "The last row offers Start free and Notify me.",)),
            ("Combined plan", ("A card for Equity portfolio + mutual funds + ETFs: both one-area plans in one, plus All my investments, Full dashboard, Watchlists, Discussion forums and FinLit AI from Gold.",)),
            ("About these plans", ("A fold-out note explains one-area plans, single tools marked Add-on that can be added on their own, and that paid plans will be yearly.",)),
            ("Start on Free, no card needed.", ("Payments are not live yet: create a free account, then ask for a plan from the account page; the FinLit team switches it on and confirms by email.",)),
        ),
        ()),
}

# Task #660 (O7): the Services page is hidden (seo.TEMPORARY sends it to Contact). Its text is kept for the day it comes back, out of the public pages' texts.
HIDDEN_TEXT: Dict[str, PageText] = {"services": TEXT.pop("services")}


# Task #665 (the tool template): the /calculators and /methodology hubs (frontend/src/pages/Hubs.tsx), in the lines people see there.
# CALC_HUB is frontend/src/lib/nav.ts's "calc" group (path, label, line, Gold), with the method each page writes out (frontend/src/content/hubs.ts
# CALC_METHOD); METHOD_HUB and PRISM_NOTE are that file's METHOD_GROUPS and PRISM_NOTE. tests/test_hubs_665.py keeps all three equal to those files.
CALC_HUB: Tuple[Tuple[str, str, str, bool, str], ...] = (
    ("/eps-calculator", "P/E, EPS & PEG calculator", "Estimate earnings per share and explore P/E and PEG", False,
     "EPS is net profit less preference dividends, divided by the weighted average basic or diluted shares; PEG uses the growth rate you assume, not a history."),
    ("/dcf-calculator", "DCF valuation calculator", "Estimate intrinsic value using projected future cash flows", True,
     "Free cash flow is projected for ten years, a terminal value is added by the growth formula or an exit multiple, and all of it is discounted to today; equity value is enterprise value less net debt."),
    ("/reverse-valuation", "Reverse valuation", "Solve for the growth, margin, exit multiple or return today\u2019s price assumes", True,
     "It projects revenue, margin and free cash flow, discounts them to today, and finds the one assumption (growth, margin, exit multiple or return) that today's price needs."),
    ("/sip-calculator", "SIP calculator", "Project potential wealth creation through monthly investments", False,
     "Value = P \u00d7 ((1 + i)^n \u2212 1) \u00f7 i for a Normal SIP paid at the start of each month; a Step-up SIP raises the monthly amount once a year."),
    ("/sharpe-ratio-calculator", "Sharpe ratio calculator", "Return above the risk-free rate for each unit of volatility", False,
     "The mean return above the risk-free rate, divided by the standard deviation of those returns, made yearly by the square root of the periods in a year."),
    ("/sortino-ratio-calculator", "Sortino ratio calculator", "Return above a minimum for each unit of downside, counting only the falls", False,
     "The mean return above a minimum acceptable return, divided by the downside deviation, which counts only the falls below it, made yearly the same way."),
)
METHOD_HUB: Tuple[Tuple[str, Tuple[Tuple[str, str, str], ...]], ...] = (
    ("Scores and labels", (
        ("/methodology/mf-score", "What the Mutual Fund Score means", "Its four parts (Performance, Risk, Cost and Quality), who a fund is compared with, and how much history a fund needs."),
        ("/leadership-label", "Leader, In line, Laggard", "How a share price is placed against its peer group over the last 12 months and its sector index, refreshed weekly after Friday's close."),
    )),
    ("Sectors", (
        ("/learn/sector-signals", "How to use Sector Pulse", "What each Sector Pulse reading means for an NSE industry with enough actively traded stocks, from Below trend onwards."),
        ("/learn/sector-rotation", "How to use Sector Rotation", "How every NSE industry is compared with the average group, all industries and sector groups counted equally."),
    )),
    ("Global Desk", (
        ("/world/methodology", "Methodology and corrections", "How the desk forms stories and labels them with world drivers, how fresh each source lane is, and how often the labels match a gold set of labelled headlines."),
        ("/world/sources", "Global Desk sources", "Where the desk reads the world, how a backup takes over when a source stops answering, and how FinLit uses AI."),
        ("/world/gauges", "FinLit gauges", "Each gauge's sum written out with that day's inputs, under How it is computed, with its sources and history."),
    )),
    ("How FinLit publishes", (
        ("/editorial-policy", "Editorial policy", "How figures, scores and readings are made and checked, how AI-written text is checked, and why no one pays for placement."),
        ("/corrections", "Corrections", "How to report an error from any page, what the team does with it, and how fixes are recorded and dated."),
        ("/data-sources", "Data sources", "Every source behind FinLit's figures, with what each gives and how often it is read."),
    )),
    ("Calculators and words", (
        ("/calculators", "Calculators", "The formula each calculator uses, from P/E and DCF to SIP growth and the Sharpe and Sortino ratios."),
        ("/glossary", "Glossary", "Term cards with a How FinLit measures it line where FinLit works a figure out in its own way."),
    )),
)
PRISM_NOTE = ("FinLit Prism, the company score, is not explained here: its report shows every input it used and every result it reached, while its weights, "
              "industry ranges and rules are not published.")
GOLD_TOOL = "The calculator needs the Gold plan; its method is open to every visitor."

TEXT["calculators"] = PageText(
    "The Calculators page on FinLit gathers every calculator in its menu: P/E, EPS and PEG, DCF valuation, reverse valuation, SIP, and the Sharpe and "
    "Sortino ratios. Each tile names the calculator, says what it works out and writes the method its page uses, so a reader can see the formula before "
    "opening it.",
    (("Methodology", ("A line under the tiles links to the Methodology page, for how FinLit works out its scores, labels and readings.",)),),
    lists=(("The calculators", tuple((label, path, f"{line}. {method}" + (f" {GOLD_TOOL}" if gold else "")) for path, label, line, gold, method in CALC_HUB)),),
)
TEXT["methodology"] = PageText(
    "The Methodology page on FinLit lists the pages where FinLit explains how it works something out: the Mutual Fund Score, the Leader, In line and "
    "Laggard labels, Sector Pulse and Sector Rotation, the Global Desk's methods, sources and gauges, the calculators' formulas and the glossary's How "
    "FinLit measures it lines.",
    (("FinLit Prism", (PRISM_NOTE,)),),
    lists=tuple((title, tuple((name, path, line) for path, name, line in items)) for title, items in METHOD_HUB),
)


# Task #679 (search pipeline S11): /editorial-policy, /corrections and /data-sources (frontend/src/pages/Trust.tsx). Their words are read from
# trust_pages.json, a byte-for-byte copy of frontend/src/content/trust.json (tests/test_trust_pages_679.py keeps the two equal), so crawlers and the
# Markdown copies read exactly what people see: the answer, then each card under its own heading, then the links to the other trust pages.
TRUST = json.loads((Path(__file__).resolve().parent / "trust_pages.json").read_text(encoding="utf-8"))
for _k, _pg in TRUST["pages"].items():
    TEXT[_k] = PageText(_pg["answer"], tuple((x["heading"], tuple(x["lines"])) for x in _pg["sections"]), tuple((x["label"], x["to"]) for x in _pg["see"]),
                        lists=(("How FinLit works", tuple((x["label"], x["to"], next((a["text"] for a in TRUST["about"] if a["to"] == x["to"]), x["label"] + " on FinLit."))
                                                         for x in TRUST["links"] if x["to"] != "/" + _k)),))
