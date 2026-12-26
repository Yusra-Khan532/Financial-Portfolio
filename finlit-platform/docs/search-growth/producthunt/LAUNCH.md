# FinLit on Product Hunt: the launch pack (task #788, 18 Dec 2026)

*Why: the P5-D report (18 Dec 2026) found FinLit missing from Product Hunt. A listing there is free, but it must be posted by a person's own account (company accounts cannot post). It needs a 240×240 logo and at least one 1270×760 gallery image. This folder holds both, the texts to paste, and the browser prompt P5-I for the founder.*

The texts use only the owner's facts (P5-D and P5-E), brought up to date on 25 Dec 2026. They are:
- 5,800+ companies;
- 1,700+ funds;
- 40+ tools (the site's own list holds 44);
- 1,200+ glossary terms (the glossary holds 1,274);
- free to start;
- "Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI."

The facts come from `PROFILE-CHECKLIST-FILLED.md` section 7, brought up to date. They describe and never advise. The two rounded figures are the ones the site itself shows, so they stay true when a tool or a term is added; the guard counts them from the site's own files. The guard `backend/tests/test_producthunt_pack_788.py` checks:
- the limits;
- the facts;
- the advice words;
- the image sizes.

## 1. The files

| File | Size | What it shows |
|---|---|---|
| `finlit-logo-240x240.png` | 240×240 | The logo (thumbnail). It is the pack's `icon-512.png`, the mark on the pack's cream square, scaled down evenly from 512×512. It is not cropped, stretched or recoloured, and it is the same picture as every FinLit profile. |
| `01-home-1270x760.png` | 1270×760 | The home page: "Research deeper. Invest with clarity.", the company search and the product tour. |
| `02-company-report-tcs-1270x760.png` | 1270×760 | The company report for Tata Consultancy Services (TCS): its price, FinLit Prism, its position against its peers, its sector path and the latest change. |
| `03-screener-1270x760.png` | 1270×760 | The stock screener: 5,880 companies, the filters and the accounting checks. |
| `04-fund-page-1270x760.png` | 1270×760 | A fund page, UTI Nifty 50 Index Fund (Direct, Growth): NAV history, returns, expense ratio, fund size and risk-o-meter. |
| `05-glossary-1270x760.png` | 1270×760 | The glossary on "Debt-to-equity ratio (D/E)": 1,261 terms in 20 topics. |

**How the images were made:**
- One single load of each public page on https://finlitventures.com (live version `ddf80ad`), on 18 Dec 2026 at about 11:00 IST.
- Signed out, so no member's data appears anywhere.
- The cookie choice was set to "declined" before loading, so no analytics ran and no cookie card covers the page.
- The light theme, a 1270×760 window at 1× scale, and reduced motion (so the opening animation does not show).
- The script is `capture.js` (Playwright): `node capture.js '[["01-home-1270x760","https://finlitventures.com/",5000]]'`.
- The logo was made with one line of Pillow: `Image.open("frontend/public/brand/icon-512.png").resize((240, 240), Image.LANCZOS)`.

**To make them again** (for example after a redesign): run the same script once per page, never in a loop (the live server is short of memory). Then run the guard test.

**Before the launch, look at each page again:** the pictures are of 18 Dec 2026. On 25 Dec the home page still had the same headline as picture 01. Picture 05 shows the glossary's count of that day (1,261), which has grown since.

**Gallery order:** 01 to 05 as numbered. Product Hunt shows the first image as the cover, and the home page says what FinLit is at a glance.

## 2. The texts (paste exactly)

**Name** (15 of 40 characters)
```
FinLit Ventures
```

**Tagline** (53 of 60 characters)
```
Plain-English research on every listed Indian company
```

**Description** (254 of 500 characters)
```
FinLit explains 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English. 40+ tools and 1,200+ glossary terms. Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.
```

**Links**
- Website: `https://finlitventures.com`
- X account: `@FinLitVentures`

**Pricing:** `Free options` (free to start, with paid plans; the paid plans are not yet open for payment).

**Other fields:**
- Open source: No.
- Makers: the founder's own Product Hunt account only. Add no one else unless the founder says so.
- Promo or discount code: none.
- Video: none. The home page tour is on the site, not on YouTube.

**Topics** (Product Hunt offers its own list; choose the closest names, in this order; it takes one to three)
1. Fintech
2. Investing
3. Personal Finance

**First comment** (the maker, posted right after the launch goes live)
```
Hi Product Hunt! I'm Nishant Jain, founder of FinLit Ventures.

Company filings in India are public, but reading them takes hours, and most stock apps are built around trading. I wanted the opposite: one page per company that explains its financial health in plain English, with the working shown for every number and a reason given for every blank.

What's live today:
• Reports on 5,800+ listed Indian companies: statements, ratios, growth, peers, ownership
• A stock screener and side-by-side comparison
• FinLit Prism, a 0 to 100 financial health score that shows how it is calculated
• 1,700+ mutual funds with the Mutual Fund Score
• Sector Pulse, the results calendar, earnings call transcripts, IPOs, FII/DII flows and macro data
• DCF, SIP and other calculators (40+ tools in all) and a glossary of 1,200+ terms

It's free to start. It describes companies and funds; it never tells you what to do with your money.

Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

I'd love your honest feedback: what's confusing, what's missing, what would you use every week?
```

**Launch day:**
- A Tuesday, Wednesday or Thursday, at 12:01 am Pacific time. That is 1:31 pm IST while the US is on standard time (early November to early March).
- On the day, tell your network that FinLit is live and ask for **feedback**.
- Never ask for upvotes. Product Hunt's rules forbid it, and it can get the launch hidden.
- Use the founder's account normally for a week or two before the launch (follow, comment), because brand-new accounts get little reach and may need posting access.

## 3. Browser prompt P5-I: post FinLit on Product Hunt (the founder's own account)

**Before you start (on your PC):** download the six PNG files of this folder to one folder on your PC, for example `Desktop\FinLit-producthunt`. Use the company repository on GitHub, folder `finlit-platform/docs/search-growth/producthunt/`, and the "Download raw file" button on each file. The assistant cannot choose files on your PC. When an upload box opens, you pick the file yourself.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you help me post FinLit on Product Hunt from MY OWN personal Product Hunt account. I stay at the screen.

RULES (follow all of them):
1. Sign-ins: whenever a sign-in, sign-up, login code, password, phone number or ID check appears (Product Hunt, Google, X, LinkedIn or any other), STOP and let me do it. Never type or paste a password, code or key. Then continue.
2. Use my own personal account only. If the signed-in Product Hunt account is not mine, or is a company account, stop and tell me.
3. Never click "Launch", "Schedule", "Submit", "Publish" or "Post" until you have shown me the WHOLE post (every field, the logo, every gallery image in order, the topics, the links, the pricing and the launch date and time) and I have written "yes". Save a draft only after my "yes" too.
4. Schedule the launch only after a second, separate "yes" from me for the exact date and time. If I do not give it, leave the post as a saved draft.
5. Never invent facts. Use only the texts below, exactly. If a field needs anything not listed here, stop and ask me, and type exactly what I say.
6. Never use these words anywhere: best, top pick, buy, sell, hold, target, multibagger, guaranteed, tips, SEBI-registered. FinLit describes; it does not advise.
7. Never pay, start a trial, buy a promotion or pick a paid option. Never ask anyone for upvotes. Never follow, upvote, comment or message anyone.
8. Uploads: when an upload box opens, stop and ask me to pick the file named in the step from my folder FinLit-producthunt. You cannot choose files on my PC.
9. Keep a numbered log. End with the FINAL REPORT.

THE TEXTS (paste exactly):
- Name: FinLit Ventures
- Tagline (60 characters max): Plain-English research on every listed Indian company
- Description (500 characters max): FinLit explains 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English. 40+ tools and 1,200+ glossary terms. Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.
- Website: https://finlitventures.com
- X account: @FinLitVentures
- Pricing: Free options (if the form uses other words, choose the one meaning "free, with paid plans")
- Open source: No
- Topics (choose the closest names Product Hunt offers, in this order, three at most): Fintech, Investing, Personal Finance
- Makers: me only. Do not add or invite anyone.
- Promo code, video, interactive demo: leave empty.
- Thumbnail (logo): finlit-logo-240x240.png
- Gallery, in this order: 01-home-1270x760.png, 02-company-report-tcs-1270x760.png, 03-screener-1270x760.png, 04-fund-page-1270x760.png, 05-glossary-1270x760.png
- First comment (for the maker comment field if the form has one; otherwise I post it myself on launch day):
Hi Product Hunt! I'm Nishant Jain, founder of FinLit Ventures.

Company filings in India are public, but reading them takes hours, and most stock apps are built around trading. I wanted the opposite: one page per company that explains its financial health in plain English, with the working shown for every number and a reason given for every blank.

What's live today:
• Reports on 5,800+ listed Indian companies: statements, ratios, growth, peers, ownership
• A stock screener and side-by-side comparison
• FinLit Prism, a 0 to 100 financial health score that shows how it is calculated
• 1,700+ mutual funds with the Mutual Fund Score
• Sector Pulse, the results calendar, earnings call transcripts, IPOs, FII/DII flows and macro data
• DCF, SIP and other calculators (40+ tools in all) and a glossary of 1,200+ terms

It's free to start. It describes companies and funds; it never tells you what to do with your money.

Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

I'd love your honest feedback: what's confusing, what's missing, what would you use every week?

STEPS:
1. Open https://www.producthunt.com . Record which account is signed in (the name only). If no one is signed in, stop and let me sign in (rule 1). If it is not my personal account, stop (rule 2).
2. Search Product Hunt for "FinLit" and "FinLit Ventures". Record any product already listed under either name, and any similar name (for example a financial-literacy "FinLit"), with its address. If FinLit (finlitventures.com) is already listed, stop and tell me; do not make a second post.
3. Open the new-product form: the "Submit" (or "Launch") button, then "Launch a product" (or https://www.producthunt.com/posts/new). If Product Hunt says my account cannot post yet, copy its message word for word and stop.
4. Fill every field with THE TEXTS. Check the character counters: the tagline must show 53 and the description 252 (if a counter differs, copy what it shows into the log; never shorten the disclaimer sentence).
5. Thumbnail and gallery: ask me to pick each file in turn (rule 8). After each upload, check that Product Hunt shows it without cropping. If it crops or asks for another size, copy its message and stop.
6. Launch date: show me the next three Tuesdays, Wednesdays or Thursdays the form offers, at 12:01 am Pacific time (1:31 pm IST in winter). Do not pick one yourself.
7. Show me the whole post (rule 3): every field, the logo, the five images in order, the topics, links and pricing. Wait for my "yes", then save it as a draft.
8. Schedule only after my second "yes" for the exact date and time (rule 4). Then record the scheduled date and time as Product Hunt shows it, and the post's address (the draft or the upcoming page).
9. Do not post the first comment now unless the form has a maker-comment field; otherwise leave it for launch day.

FINAL REPORT (paste-ready), one line each:
Signed-in account (name only; never an email or a password):
Already listed / look-alike names found:
Draft saved (yes/no) and its address:
Scheduled (yes/no; date and time in Pacific and IST):
Fields as saved (name, tagline count, description count, pricing, topics chosen, makers):
Images (logo and gallery uploaded, in order, any cropping message word for word):
First comment (in the form, or left for launch day):
Any message from Product Hunt, word for word:
Anything unexpected:
```

After P5-I, paste its FINAL REPORT to Claude Code. The post's address then goes into the site's Organization `sameAs` list once the launch is live (a small code change, as for the other profiles).
