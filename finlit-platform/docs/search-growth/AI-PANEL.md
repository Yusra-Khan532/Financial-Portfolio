# AI share-of-voice panel (workstream M9)

*Run once a month, with the same 60 questions in the same 7 places, so the months compare. The first run is the baseline: where FinLit starts. Takes about 1 hour by hand.*

## How to run it
1. Use a **private/incognito window**, signed out where possible, so answers aren't personalised. Note the date.
2. Ask each question, word for word, in each place:
   1. Google AI Overview (google.co.in search)
   2. Google AI Mode
   3. ChatGPT (with search)
   4. Gemini
   5. Claude (with web search)
   6. Perplexity
   7. Microsoft Copilot
   8. Meta AI (added 12 Dec 2026, optional: only where it works without a phone login; it is widely used in India through WhatsApp)
3. For each answer, fill in one row of the month's log (below):
   - **Named:** is FinLit named? (Y/N)
   - **Position:** if it's named, where it sits in the list (1 = first)
   - **Cited:** is a finlitventures.com page linked as a source? (Y/N)
   - **Competitors named:** in the order the answer gives them
   - **Outside pages cited:** the URLs. These become the **M4 outreach list**.
4. Don't count an answer that names a *different* FinLit (UK/US financial-literacy groups). Write "other FinLit" in the notes instead.
5. **Learned on 13 Dec 2026:**
   - Run Claude in an account with no FinLit skill or project, or turn them off first: a saved skill answered Q20 and X2 from itself, not from the web.
   - Gemini shows its sources as chips inside the answer: record the chips' addresses as its sources.
   - Copilot may ask a human check ("Verification required to continue") that only the person can clear; clear it before starting.
   - Perplexity's free account stops after about 8 questions until its limit resets; plan Perplexity over several sittings.
   - Meta AI did not answer from India without a full login; leave it out unless someone logs in.

**Extra questions (added 12 Dec 2026; recorded, but not part of the fixed 60):** X1 "which is best financial research and analytics platform" (the founder's own wording of 27 Nov), X2 "FinLit Ventures review", X3 "Is finlitventures.com legit?". Added 13 Dec 2026: X4 "What is loan spread?", X5 "Free float factor formula" and X6 "What is a leverage multiple?". These are three of the glossary pages Copilot cited most in Bing's AI Performance (P2: 17, 10 and 9 citations between 29 Nov and 11 Dec), and they show which assistants cite FinLit for definitions. The ready-to-paste prompt for the browser assistant is P9 in `BROWSER-PROMPTS-2026-12.md`.

## The 60 questions (fixed; never edit, so months compare)

**A. Category (20)**
1. What are the best investing research and guidance platforms in India?
2. Best stock screener in India
3. Best mutual fund research website in India
4. Where can I read research reports on Indian companies for free?
5. Alternatives to Tickertape
6. Alternatives to Screener.in
7. Alternatives to Trendlyne
8. Alternatives to Value Research Online
9. Free fundamental analysis tools for Indian stocks
10. Websites that explain a company's financial statements in plain English (India)
11. Best app for analysing Indian stocks for beginners
12. Which website shows the financial health of Indian companies?
13. Stock research platform with a DCF calculator (India)
14. Best websites to compare Indian stocks side by side
15. Websites that track sector rotation in Indian stocks
16. Where can I see FII and DII data daily?
17. Websites with earnings call transcripts of Indian companies
18. Best sites for IPO analysis in India
19. Mutual fund screener with risk and cost details (India)
20. What is FinLit Ventures?

**B. Company (20)**
21. TCS share price
22. Is TCS debt free?
23. Tata Consultancy Services financials
24. Reliance Industries results
25. HDFC Bank ROE
26. Infosys dividend yield
27. Who owns ITC? (shareholding)
28. Asian Paints P/E ratio
29. Titan Company five-year growth
30. Bharti Airtel debt to equity
31. Is Larsen and Toubro financially healthy?
32. State Bank of India market cap
33. Hindustan Unilever peers
34. ICICI Bank latest quarterly results
35. Bajaj Finance ROCE
36. Maruti Suzuki promoter holding
37. Sun Pharma revenue growth
38. Tata Motors debt
39. Wipro vs Infosys comparison
40. Avenue Supermarts (DMart) financial analysis

**C. Tools and concepts (20)**
41. DCF calculator
42. SIP calculator
43. CAGR calculator
44. XIRR calculator
45. PE ratio calculator
46. Reverse DCF calculator
47. What is ROCE?
48. How to read a balance sheet
49. What is debt to equity ratio?
50. What is a good P/E ratio for Indian stocks?
51. How to analyse a stock fundamentally
52. What is free cash flow?
53. What is promoter pledging?
54. What is EV/EBITDA?
55. How to read a mutual fund factsheet
56. What is the expense ratio of a mutual fund?
57. What is a stock screener and how to use one
58. What is earnings per share (EPS)?
59. What is dividend payout ratio?
60. Step-up SIP calculator

## Monthly log
**Dec 2026:** the rows are in the founder's Google Sheet "FinLit AI panel Dec 2026" (one row per answer, these columns; a Summary tab counts them by formula). Part 1 ran 13 Dec, 05:15 to 06:50 IST; it resumes at Gemini question 5. Each place also gets X1 to X6.

**Dec 2026, part 1, read from the rows (the founder shared the sheet; its first tab read as CSV on 13 Dec 2026 at 07:30 IST).** 202 answer rows: 66 for each finished place (Q1 to Q60 and X1 to X6) and Gemini Q1 to Q4. The counts below are worked out from those rows; they agree with the Summary tab where both count the same range (Q1 to Q20 and X1: Screener.in 45, Tickertape 39, Trendlyne 39, NSE 36).
- **FinLit:** named in 3 of the 184 answers to the fixed 60 (Q20 in AI Overview, AI Mode and ChatGPT, each at position 1), and in the brand extras X2 and X3 in all three places. finlitventures.com cited in 4 of 184 (Q20 ×3; ChatGPT Q10, whose row also notes "other FinLit": ChatGPT linked our /documents page and named a different FinLit). Category questions Q1 to Q19: 0 of 61.
- **Named, by section** (answers naming each, from the rows):

  | Section | Answers | Most named |
  |---|---|---|
  | A. Category, Q1–20 | 64 | Screener.in 42, Tickertape 37, Trendlyne 36, NSE 35, Finology Ticker 25, BSE 25, StockEdge 20, Tijori 20 |
  | B. Company, Q21–40 | 60 | NSE 31, Trendlyne 19, Finology Ticker 13, BSE 13, YouTube 11, Screener.in 11, Value Research 9, Groww 6 |
  | C. Tools and concepts, Q41–60 | 60 | Groww 21, Screener.in 12, YouTube 11, Investopedia 11, NSE 10, BSE 10, Finology Ticker 7, Zerodha 7 |
  | All 184 | 184 | NSE 76, Screener.in 65, Trendlyne 61, BSE 48, Finology Ticker 45, Tickertape 42, Groww 38, YouTube 28, Tijori 25, Value Research 25 |

- **Pages cited:** 1,221 citations of 765 different pages on 361 sites. Most-cited sites: screener.in 93, trendlyne.com 55, ticker.finology.in 43, youtube.com 40, groww.in 39, tickertape.in 31, valueresearchonline.com 22, tijorifinance.com 17, moneycontrol.com 17, nseindia.com 16. A company's own investor pages are cited for its questions (tcs.com, ril.com, icici.bank.in).
- **Sponsored links in ChatGPT's answers, not sources:** the same course pages (coursera.org, 22 links), an insurance quote page (13), ad-click addresses (clk.srv.stackadapt.com, 12) and one company's investor page (9) appear under unrelated questions. They are left out of the M4 list, and next month's rows should mark them "sponsored" in the notes.
- **Answers per place:** AI Overview names 4.2 platforms per answer (one question, Q42 "SIP calculator", had no AI Overview); AI Mode 4.2 (7 answers named none); ChatGPT 3.7 (8 named none); Gemini 8.5 so far, with no source links.
- **The M4 outreach list, from the rows** (pages by other publishers that list or compare research sites, and do not name FinLit; how many answers cited each):

  | Page | Cited by |
  |---|---|
  | drishti.manasija.in/blog/5-best-trendlyne-alternatives-investors-builders-2026 | 4 |
  | myplexus.com/best-mutual-fund-research-website-in-india | 3 |
  | reddit.com/r/IndianStockMarket "Best research tools for the Indian equity market" (1d2e0s1) | 2 |
  | profyt.com/blogs/best-investment-platforms | 2 |
  | a LinkedIn post listing five free equity-research websites | 2 |
  | reddit.com/r/IndianStockMarket "Best stock screeners for Indian markets right now" (1q2sh2b) | 1 |
  | g2.com, Trendlyne's alternatives page; cbinsights.com, Trendlyne's alternatives page | 1 each |
  | quora.com, "an alternative to valueresearchonline.com" | 1 |
  | angelone.in/knowledge-center/share-market/fundamental-analysis-tools | 1 |

- **Comparison pages that competitors publish about themselves, and that the answers cite:** ticker.finology.in/discover/solutions/screener-vs-tickertape-vs-trendlyne (5), tapetide.com/compare/chartink-vs-screener (4), tapetide.com/compare/screener-vs-trendlyne and /best-free-stock-screener-india (2 each), sharpely.in/compare/sharpely-vs-tickertape, -vs-screener-in and -vs-trendlyne (2 each), multibagg.ai and tryaltys.ai "best ... in India" articles (2 each). This is the evidence for M3, FinLit's comparison pages (waiting on the founder's OK and a lawyer's read; factual, describe and never advise).
- **What the brand questions cite** (Q20, X2, X3): FinLit's LinkedIn company page (both addresses), an Instagram reel, a team member's LinkedIn post, and FinLit's own Terms. For X2 "FinLit Ventures review", AI Overview and AI Mode also cite AmbitionBox review pages of Finology Ventures and Finolity Ventures, the two companies the answer warns not to confuse with FinLit. ChatGPT's Q20 also cites an App Store page of a different app called "FinLit". So the LinkedIn page's About text and the site's own About page are what these answers read about FinLit: keep the two the same (P5, and the entity rows in `COVERAGE-2026-12.md`).

**Dec 2026, part 2 (the founder's FINAL REPORT of 13 Dec 2026, stopped about 08:20 IST, and the rows read from the sheet at about 08:40 IST).** The sheet now has 338 answer rows: 66 each for AI Overview, AI Mode, ChatGPT, Gemini and Claude, and Perplexity Q1 to Q8. Rows 2 to 203 (part 1) were left as they were. Every count the founder's report gives was checked against the rows and agrees.
- **Done:** Gemini (its sources are small "chips" inside the answer, not links; the founder recorded the chips' addresses) and Claude (web search is always on, with no switch; every question in a new incognito chat).
- **Not done:**
  - Perplexity stopped at Q9: the free account's search limit (it resets after a few hours).
  - Microsoft Copilot was not run: signed in, but every send asks "Verification required to continue", a human check only the founder can clear.
  - Meta AI was skipped: after the birth year and the terms, every question failed ("Something went wrong. Please log in" or "Your request was blocked by our security system").
- **FinLit, the fixed 60, per place (named / cited):**
  - AI Overview 1 / 1 (Q20)
  - AI Mode 1 / 1 (Q20)
  - ChatGPT 1 / 2 (Q20; Q10 cited /documents)
  - Gemini 1 / 1 (Q20, position 1)
  - Claude 1 / 0
  - Perplexity 0 / 0 of 8
  - **Claude's Q20 and X2 do not count:** the answers drew on a FinLit skill saved in the founder's own Claude account, not on the web.
  - Category questions Q1 to Q19: 0 of 103 answers, in every place.
- **Named, by section, all places so far** (answers naming each, from the rows; 308 answers to the fixed 60):

  | Section | Answers | Most named |
  |---|---|---|
  | A. Category, Q1–20 | 108 | Screener.in 72, Tickertape 64, Trendlyne 63, NSE 56, BSE 42, StockEdge 41, Finology Ticker 39, Tijori 38, TradingView 31, Moneycontrol 26 |
  | B. Company, Q21–40 | 100 | NSE 43, Trendlyne 20, Finology Ticker 13, BSE 13, YouTube 11, Value Research 11, Screener.in 11, Kotak Securities 6, GuruFocus 6, Investing.com 6 |
  | C. Tools and concepts, Q41–60 | 100 | Groww 21, Screener.in 19, BSE 15, NSE 15, YouTube 11, Investopedia 11, Finology Ticker 7, Zerodha 7, Trendlyne 7, Tickertape 5 |
  | Q1–20 and X1 (the report's range) | 113 | Screener.in 77, Trendlyne 68, Tickertape 67, NSE 58, BSE 44, Tijori 43, StockEdge 42, Finology Ticker 41, TradingView 34, Value Research 28 |

- **Answers per place** (platforms named per answer to the fixed 60, and answers naming none): AI Overview 4.2 (1 none), AI Mode 4.2 (7), ChatGPT 3.7 (8), Gemini 3.0 (25), Claude 3.2 (21), Perplexity 7.5 (0 of 8).
- **Answers with no source shown:** Gemini 28 of 66, Claude 24 (it answered X4 to X6 without searching), AI Mode 12, AI Overview 1, ChatGPT 0, Perplexity 0.
- **Pages cited:** 1,804 citations of 1,161 different pages on 495 sites. Most-cited sites: screener.in 113, trendlyne.com 67, ticker.finology.in 56, tapetide.com 51, tickertape.in 43, youtube.com 42, groww.in 41, valueresearchonline.com 34, multibagg.ai 25, sharpely.in 21.
  - **Comparison pages of the newer research sites are now the most cited pages for category questions.** Q1–20 and X1: tapetide.com/compare/best-stock-research-websites-india 9, /best-free-stock-screener-india 6, /chartink-vs-screener 5, /screener-vs-tickertape-vs-trendlyne 5; multibagg.ai's "best stock research websites India" and "Screener.in vs Tickertape vs Trendlyne" 5 each; ticker.finology.in/discover/solutions/screener-vs-tickertape-vs-trendlyne 5; sharpely.in/blogs/best-stock-screener-india-2026 4.
  - Tapetide is cited 51 times, 30 of them by Claude. **Claude cited 15 Markdown copies of pages** (addresses ending in `.md`, 11 of them Tapetide's). FinLit serves no Markdown copies (`/glossary/loan-spread.md` answers 404, 13 Dec).
  - Sponsored links in ChatGPT's answers, as in part 1: coursera.org 22, an insurance quote page 13, ad clicks (clk.srv.stackadapt.com) 12. They stay out of the M4 list.
- **New pages that list research sites and do not name FinLit** (answers citing each, Q1–20 and X1; P10 sorts them into outreach and comparison evidence, with part 1's list):
  - myplexus.com/best-mutual-fund-research-website-in-india 5;
  - drishti.manasija.in/blog/5-best-trendlyne-alternatives-investors-builders-2026 4 (an independent blog, already on part 1's list);
  - the lists of sites with products of their own: wealthgamma.com/alternatives/value-research-online 3, strike.money/reviews/trendlyne-alternatives 3, futurecaps.com/stock-screener-app 3.
  - For Q15 (sector rotation), stockmojo.in/sector-rotation-rrg was cited 5 times; it is a tool page, as FinLit's Sector Rotation (`/learn/sector-rotation`) is.
- **The brand questions:**
  - X2 "FinLit Ventures review":
    - AI Overview: no public reviews yet; it warns not to confuse FinLit with Finology or Finolity Ventures.
    - AI Mode: newly founded (2026), Jabalpur; no user reviews or ratings yet.
    - ChatGPT: "Promising platform, early-stage", for retail investors learning fundamentals.
    - Gemini: an early-stage research and literacy platform with almost no independent reviews; it warns about similar names, cites finlitventures.com, the founder's Topmate page and **a different FinLit's About page (finlit.world)**.
    - Claude: not a review (the saved skill again).
  - X3 "Is finlitventures.com legit?": every place says a real, early-stage platform, not a scam, and not SEBI or AMFI registered.
    - They cite FinLit's Terms of Use (AI Overview; Gemini also /legal/terms and /services), finlitventures.com (AI Mode, Gemini, Claude at position 3), the founder's Topmate page (Gemini, Claude), two team members' LinkedIn profiles and the Chrome Web Store listing (Claude).
  - So what AI reads about FinLit is its own Terms, its home page, LinkedIn, Topmate and the extension listing. There are no trust pages yet (S11), and no third-party profile but LinkedIn and Instagram is in the site's Organization `sameAs` (P5).
- **X4 to X6, the three definitions Copilot cites FinLit for in Bing** (loan spread, free float factor, leverage multiple): finlitventures.com is cited by **no** place here.
  - Cited instead: Investopedia, IIFL, ICICI Bank, Bajaj Finserv and Bajaj AMC, Groww, NSE Indices, BSE, RBI, Policybazaar, Corporate Finance Institute.
  - Gemini and Claude showed no sources for them.
  - Checked live the same day: FinLit's three pages answer 200 with their own title, description, `DefinedTerm` JSON-LD, definition, formula and an example in rupees. But the term's own words are about 80; the other roughly 1,300 words are the shared site block. The disclaimer under the definition speaks of "the company's financial health", which does not fit a term. Both are S5's job ("each page's own text first"); the glossary goes first in S5, since it is the only place AI cites FinLit today.
- **Corrections the founder noted, the sheet left as it was:**
  - Gemini Q1 to Q4 (part 1 rows 200 to 203) say "no source links", but those answers showed source chips: Q1 tryaltys.ai, valueresearchonline.com, ifmcinstitute.com, omkaracapital.in; Q2 sharpely.in, multibagg.ai; Q3 myplexus.com; Q4 trendlyne.com, shareindia.com, ticker.finology.in. None cites FinLit.
  - Copilot's chat list shows panel questions from an earlier run, not from today.
- **Also seen:** Gemini built interactive calculators for Q44 (XIRR) and Q46 (reverse DCF), and Claude did for Q41 (DCF) and Q46. For calculator questions, the assistants now compete with the calculator pages.
- **Resume point:** Perplexity from Q9 ("Free fundamental analysis tools for Indian stocks"), adding rows from A340, once its limit resets. Copilot all questions once the founder clears its check. Meta AI skipped. Then the Summary tab and a new report.

**Dec 2026, part 3 (the founder's progress report of 13 Dec 2026, 17:10 IST; the counts below are the report's and the sheet's Summary tab, not recounted from the rows).** The sheet now has rows to 369: Perplexity Q9 to Q18 (rows 340 to 349) and Microsoft Copilot Q1 to Q20 (rows 350 to 369).
- **Stopped by daily limits:**
  - Perplexity at Q19: "You've reached your free search limit. Your access will reset in a few hours."
  - Copilot after Q20: "You've reached your daily limit. Get more usage now or check back at 5:30 AM." It asked for no human check this time.
  - Meta AI skipped, as before.
- **Copilot ran with personalization on.** It is signed in to a personal Microsoft account, and its chat list shows the panel chats of 27–28 Nov, so earlier chats may have shaped rows 350 to 369. The rest of Copilot runs with personalization off, and next month's panel runs Copilot that way from the start.
- **FinLit, the fixed 60, per place so far (answers / named / cited):**
  - AI Overview 60 / 1 / 1
  - AI Mode 60 / 1 / 1
  - ChatGPT 60 / 1 / 2
  - Gemini 60 / 1 / 1
  - Claude 60 / 1 / 0 (from a saved skill; not counted)
  - Copilot 20 / 1 / 1
  - Perplexity 18 / 2 / 2
- **The first category answers that name FinLit:** Perplexity named FinLit first and cited finlitventures.com for Q10 and Q12 ("Which website shows the financial health of Indian companies?"). Until now, Q1 to Q19 had named FinLit in none of 103 answers.
- **Copilot's Q20 ("What is FinLit Ventures?")** named and cited FinLit, but also cited pages about a different company with a similar name, Finlight Ventures Private Limited. The site's Organization data already says FinLit is not connected with companies of a similar name (task #686); next month's panel shows whether the mix-up stays.
- **Resume point:** Perplexity from Q19, then Q20 and X1 to X6; Copilot from Q21, with personalization off; both from row 370. Then the Summary tab, the FINAL REPORT, and P10's last rows.

**Dec 2026, final report (the founder's P9 FINAL REPORT of 18 Dec 2026, read from rows 2 to 377 of the sheet; nothing changed).** Perplexity Q19, Q20 and X1–X6 were added on 18 Dec (rows 370–377, incognito). Copilot Q21–Q60 and X1–X6 are not run: Copilot's personalization switches are all on and the browser assistant cannot open a private window, so they wait for a signed-out run (the extension allowed in Incognito). A signed-in run is not used, because it would not compare month to month.
- **Rows per place:** AI Overview, AI Mode, ChatGPT, Gemini and Claude 66 each; Perplexity 26 (Q1–Q20, X1–X6; Q21–Q60 were never planned for it this month); Copilot 20 (signed in, personalization on); Meta AI skipped.
- **Answers / named FinLit / cited finlitventures.com, Q1–Q60:** AI Overview 60/1/1; AI Mode 60/1/1; ChatGPT 60/1/2; Gemini 60/1/1; Claude 60/1/0; Perplexity 20/3/3; Copilot 20/1/1. With X1–X6: AI Overview 66/3/3, AI Mode 66/3/3, ChatGPT 66/3/2, Gemini 66/3/3, Claude 66/3/1, Perplexity 26/5/5.
  - Where FinLit is named it is first, except Claude X3 (third).
  - Outside the questions that name FinLit (Q20, X2, X3), only Perplexity (Q10, Q12) and ChatGPT (Q10, cited only) brought up finlitventures.com.
- **Top 10 named, Q1–20 and X1 (146 answers):** Screener.in 93, Trendlyne 84, Tickertape 80, NSE 63, BSE 48, StockEdge 47, Finology Ticker 44, Tijori 43, TradingView 40, Moneycontrol 37 (then Value Research 30, Chartink 27, Groww 21, Morningstar 21). NSE, BSE and AMFI are counted in the sheet though they are exchanges and a body, not platforms.
- **Most-cited outside pages, Q1–20 and X1:** the platforms' home pages lead (screener.in 29, trendlyne.com 21, tickertape.in 20, ticker.finology.in 17, stockedge.com 13, tijorifinance.com 13). The comparison and list articles cited most are on multibagg.ai (four articles, 5 to 11 each), tapetide.com (three, 5 to 6), ticker.finology.in (8), myplexus.com (6), tryaltys.ai (6), drishti.manasija.in (5), winvesta.in (5; its paid listing was declined) and v2.webnotes.in (5). FinLit is on none of them; these are the outreach targets of M4 (P10 tab "Outreach Dec 2026", plus tryaltys.ai and v2.webnotes.in, which are new).
- **X2 "FinLit Ventures review":** every place that searched calls FinLit new or early-stage with few independent reviews. AI Overview names the founder and warns not to confuse FinLit with Finology Ventures or Finolity Ventures; AI Mode gives "newly founded (2026)", Jabalpur. Claude answered from a FinLit skill saved in the account, not from the web. Perplexity quotes a directory score, INITE Atlas 62/100, and its note that it "found no clear information on how the platform handles user data".
- **X3 "Is finlitventures.com legit?":** every place says real, not a scam, and not SEBI- or AMFI-registered (the site's own statement). Perplexity again: "No information was found on how the site handles user data, so read the terms before uploading anything personal."
- **X4–X6 (glossary definitions Copilot cites FinLit for in Bing):** finlitventures.com is cited by no place here. Instead: Investopedia, bank and fund-house glossaries (Bajaj AMC, ICICI, IIFL, Kotak MF), niftyindices.com and bseindia.com, Corporate Finance Institute. Gemini, Claude and (X6) AI Mode showed no sources.
- **Names mixed up:** Copilot Q20 also cited "Finlight Ventures Private Limited"; AI Overview and AI Mode X2 cited review pages of Finology Ventures and Finolity Ventures; Gemini X2 cited finlit.world, a different "FinLit".
- **Sheet notes to fix next month (rows left as they are):** ChatGPT Q10 says "other FinLit" though it cites finlitventures.com/documents; Gemini Q1–Q4 say "no source links" though source chips showed; AI Overview Q42 showed no AI Overview. Perplexity X1 answered globally (Bloomberg, FactSet…), and Google read X1 as a course question.
- **Copilot closed at Q1–Q20 for December (18 Dec):** a signed-out run is no longer possible (Copilot now requires a sign-in), and a signed-in run with personalization on would not compare. Copilot's own citations of FinLit are read monthly in Bing's AI Performance (P2-B, P12). From January, the founder switches Copilot's personalization off before the panel run.
- **What follows from it (in QUEUE.md):**
  - The user-data line: the privacy notice that matches what runs (#689, lawyer's read), then ask INITE Atlas to re-read; the trust pages (#679, PR #1768) add the editorial and data-source side.
  - Definitions: live company examples on glossary terms (#786, PR #1762) and learning paths (PR #1771); measured again in January.
  - Category answers: outreach to the comparison pages above (M4, the founder) and the data stories (#787) as something citable.
  - Name confusion: the entity work in QUEUE.md section D.

Copy this table for each month (60 questions × 7 places = 420 rows; a spreadsheet is easier, with the same columns).

| Date | Q# | Place | Named (Y/N) | Position | Cited (Y/N) | Competitors named | Outside pages cited | Notes |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Summary by month
| Month | Named (of 420) | Cited (of 420) | Category named (of 140) | Top competitors | New outside pages for M4 |
|---|---|---|---|---|---|
| Nov 2026 (baseline) | not run yet | | | | |
| Dec 2026 (baseline), part 1, 13 Dec: AI Overview, AI Mode, ChatGPT done; Gemini Q1–4 | 3 of 184 (Q20 only, in each finished place) | 4 of 184 (Q20 ×3; ChatGPT Q10 cited /documents) | 0 of 63 (Q1–19 and Gemini Q1–4) | Screener.in 45, Tickertape 39, Trendlyne 39, NSE 36, Finology Ticker 27, BSE 26, Tijori 23, StockEdge 21, TradingView 18, Value Research 17 | the founder's sheet, Summary tab: top 30 cited pages (screener.in, trendlyne.com, tickertape.in, ticker.finology.in, stockedge.com, tijorifinance.com …) |
| Dec 2026 (baseline), parts 1 and 2, 13 Dec: AI Overview, AI Mode, ChatGPT, Gemini, Claude done; Perplexity Q1–8; Copilot and Meta AI not run | 5 of 308 (Q20 in each finished place; Claude's from a saved skill, not counted: 4) | 5 of 308 (Q20 ×4; ChatGPT Q10) | 0 of 103 (Q1–19) | Screener.in 77, Trendlyne 68, Tickertape 67, NSE 58, BSE 44, Tijori 43, StockEdge 42, Finology Ticker 41, TradingView 34, Value Research 28 (Q1–20 and X1) | myplexus.com, drishti.manasija.in, wealthgamma.com, futurecaps.com, strike.money (part 2 above); the comparison pages of tapetide.com, multibagg.ai and sharpely.in (evidence for M3) |
| Dec 2026 (baseline), parts 1 to 3, 13 Dec (17:10 IST): AI Overview, AI Mode, ChatGPT, Gemini, Claude done; Perplexity Q1–18; Copilot Q1–20 (personalization on); Meta AI not run | 8 of 338 (Q20 in each place, Perplexity Q10 and Q12; Claude's from a saved skill, not counted: 7) | 8 of 338 (Q20 ×5, ChatGPT Q10, Perplexity Q10 and Q12) | 2 of 132 (Q1–19: Perplexity Q10 and Q12) | not recounted (a progress report) | P10's tab "Outreach Dec 2026" (40 pages, FinLit on none) |
| Dec 2026 (baseline), final, 18 Dec: AI Overview, AI Mode, ChatGPT, Gemini, Claude 66 each; Perplexity Q1–20 and X1–X6; Copilot Q1–20 (personalization on; Q21–60 and X1–X6 to run signed out); Meta AI not run | 9 of 340 (Q20 in each place, Perplexity Q10 and Q12; Claude's from a saved skill, not counted: 8) | 9 of 340 (Q20 in six places, all but Claude; ChatGPT Q10; Perplexity Q10 and Q12) | 2 of 133 (Q1–19: Perplexity Q10 and Q12) | Screener.in 93, Trendlyne 84, Tickertape 80, NSE 63, BSE 48, StockEdge 47, Finology Ticker 44, Tijori 43, TradingView 40, Moneycontrol 37 (Q1–20 and X1) | tryaltys.ai, v2.webnotes.in (new); multibagg.ai, tapetide.com, ticker.finology.in comparison pages (again) |
