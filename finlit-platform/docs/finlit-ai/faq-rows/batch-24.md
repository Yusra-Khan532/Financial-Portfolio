# FAQ rows, batch 24 (30 Dec 2026)

100 questions as a first-time investor types them, written before looking at the rows, were run through FinLit AI's meaning search against the rows, their wordings, the Learn questions and the Glossary, on batch 22 merged with batch 21 (the fresh 100, docs/finlit-ai/measured/fresh100-ai-content-30dec.txt). Every top match was read: 81 had the right row first at 0.86 or more. The 19 that did not are below, grouped, with the row or wording written for each group or the reason none was.

- BHC-003: "is mutual fund better than fd" (the nearest row compares a fixed deposit with a debt fund only; a wording of it failed the check by 0.14)
- BHC-004: "can nri invest in mutual funds" (no row; FinLit holds the NRE and NRO accounts but nothing on NRIs and mutual funds, so the row says so)
- BHC-002: "how does the budget affect the stock market" (no row; the mechanism is described, and no record of past Budget days is held)
- BHC-001: "what is the difference between ppf and elss" (no row; both are in the Glossary, apart)
- no row: "how do i start investing with 5000 rupees"; "what is a bonus share"; "why does rbi change interest rates"; "is gold a good investment" (held but not reached; a wording each was added to the row that answers (B99, B93, B42, B58))
- no row: "how much fd is insured"; "is fd safe"; "what happens if my bank fails" (held on B49 but not reached; one wording ("Is my FD covered by deposit insurance?") passed the check, while every FD-safety and bank-fails wording fell nearer the corporate FD or past-bank-failure rows, by 0.04 to 0.17; the rows' own headings need rewording, which touches tests across seven files and is left for its own change)
- no row: "are index funds good for beginners" (held on B91's index fund row but not reached; four wordings failed the check by 0.00 to 0.04)
- no row: "why does the share market go up and down" (held on B98's stock market row; four wordings failed the check by 0.00 to 0.07, nearer "Why do share prices rise in the long run?")
- no row: "what is intraday trading"; "what is pe ratio"; "what is a current account deficit" (Glossary terms (Intraday and delivery trades; Price-to-earnings ratio (P/E); Current account); wordings go under asked_as.json's "glossary" key once WRITER's change that reads it is in)
- no row: "why did my mutual fund nav fall today" (a question about today's move: FinLit holds no live day figures)
- no row: "should i sell when the market falls" (asks for advice; B59's row on moving to cash before a correction describes what happened, and FinLit does not advise)
- no row: "why do foreign investors sell indian stocks" (no row; FinLit holds the FPI limits on B58 but no official text on why foreign investors make sales, so no row is written)

## Routing cases for WRITER

Each row's own question and its first other wording were sent through FinLit AI (POST /api/ask, ASK_EXPLAIN=on, no model key). Learn search finds every row; these did not open with the row's first words:

- BHC-001, own question, "How is PPF different from a tax-saving mutual fund?": answered with the Glossary's side-by-side of the two terms ("- PPF: PPF, the Public Provident Fund, is a long-term savings scheme …"), which is FinLit's comparison path for two Glossary terms; the row adds that ELSS units are locked in for three years and that PPF's figures are in the government's notices.
- BHC-003, other wording, "What is the difference between a mutual fund and an FD?": answered with the Glossary's side-by-side ("Mutual fund and Fixed deposit are not the same thing. The table sets out what each one is…"), the same comparison path; the row's own question reaches it.

## The rows

### BHC-001: How is PPF different from a tax-saving mutual fund?
Page: B91, /learn/economy/mutual-fund-basics

PPF, the Public Provident Fund, is a government savings scheme that pays interest at a rate the government sets, while ELSS is an equity mutual fund whose value moves with share prices and whose units are locked in for three years. PPF's rate, deposit limits and terms are set by the government and change over time; the current figures are in the government's small savings notices, which are not on FinLit. An ELSS fund's three years run from each instalment's own date, and what is put into it counts toward a tax deduction only in the old income tax regime, as the answer on the ELSS lock-in explains.

Also asked as: What is the difference between PPF and ELSS? / PPF or ELSS: how do they differ? / Is PPF the same as ELSS?

### BHC-002: How do share prices react to the Union Budget?
Page: B81, /learn/economy/fiscal-deficit-and-sovereign-ratings

The Union Budget moves share prices through what it changes: taxes on gains and on company profits, government spending on sectors, and how much the government plans to borrow, which moves bond yields. On Budget day, shares react to the changes that touch their own sector, while a change in the tax on gains or on trades touches the whole market. FinLit holds no record of how the market moved on past Budget days.

Also asked as: How do shares react to the Budget? / How do share prices react to the Budget? / Why do shares react to the Budget?

### BHC-003: How is a mutual fund different from an FD?
Page: B91, /learn/economy/mutual-fund-basics

An FD (fixed deposit) earns an interest rate fixed on the day it is opened, for a set period, while a mutual fund pools money into shares or other holdings, and its value moves every day with their prices, so it can rise or fall. An FD with a bank is covered by deposit insurance up to a limit, as the answer on deposit insurance sets out; money in a mutual fund is not.

Also asked as: What is the difference between a mutual fund and an FD? / Mutual fund vs FD: how do they differ? / How is an FD different from a mutual fund?

### BHC-004: Can an NRI invest in Indian mutual funds?
Page: B91, /learn/economy/mutual-fund-basics

Whether a non-resident Indian (NRI) can invest in Indian mutual funds, and the rules that apply, are held nowhere on FinLit. The Glossary describes the two rupee accounts an NRI holds in India: an NRE account for money earned abroad, which can be taken back freely, and an NRO account for income earned in India, such as rent or dividends.

Also asked as: Can NRIs invest in mutual funds in India? / Can a non-resident Indian put money in Indian mutual funds? / How does an NRI invest in mutual funds?
