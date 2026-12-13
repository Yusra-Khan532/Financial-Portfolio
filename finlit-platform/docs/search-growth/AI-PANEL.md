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

Copy this table for each month (60 questions × 7 places = 420 rows; a spreadsheet is easier, with the same columns).

| Date | Q# | Place | Named (Y/N) | Position | Cited (Y/N) | Competitors named | Outside pages cited | Notes |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |

## Summary by month
| Month | Named (of 420) | Cited (of 420) | Category named (of 140) | Top competitors | New outside pages for M4 |
|---|---|---|---|---|---|
| Nov 2026 (baseline) | not run yet | | | | |
| Dec 2026 (baseline), part 1, 13 Dec: AI Overview, AI Mode, ChatGPT done; Gemini Q1–4 | 3 of 184 (Q20 only, in each finished place) | 4 of 184 (Q20 ×3; ChatGPT Q10 cited /documents) | 0 of 63 (Q1–19 and Gemini Q1–4) | Screener.in 45, Tickertape 39, Trendlyne 39, NSE 36, Finology Ticker 27, BSE 26, Tijori 23, StockEdge 21, TradingView 18, Value Research 17 | the founder's sheet, Summary tab: top 30 cited pages (screener.in, trendlyne.com, tickertape.in, ticker.finology.in, stockedge.com, tijorifinance.com …) |
