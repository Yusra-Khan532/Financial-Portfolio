# DRAFT for the lawyer's review; not live

**Privacy notice: FinLit Ventures** (draft of 18 Dec 2026, workspace task #669, launch pipeline L3)

How to read this draft:
- It is shaped for India's Digital Personal Data Protection Act, 2023 and the DPDP Rules, 2025: notice, purpose, consent and its withdrawal, rights, grievance contact, children, transfer outside India, and breach notice.
- Every factual sentence ends with the number of the fact it rests on, for example [F39]. The facts are in `DATA-FACTS-2026-12.md`, each with the place in the code that shows it.
- Square brackets in capitals, such as **[LEGAL ENTITY NAME]**, are facts the founder must give. Lines starting **DECIDE:** are choices for the founder and the lawyer; this draft does not make them.
- Nothing here is live. The live text is `/legal/privacy` (`frontend/src/pages/Legal.tsx`), and it changes only after the lawyer's read (task #689).
- The wording describes what the site does today. Where the site does not yet do something the law asks for, the draft says so in a **DECIDE:** line instead of promising it.

---

## 1. Who we are

FinLit Ventures ("FinLit", "we") runs finlitventures.com, a website that describes Indian companies and funds from their filings and prices. **[LEGAL ENTITY NAME]**, **[REGISTERED ADDRESS]**, **[CIN / GSTIN]** decides why and how your personal data is used: under the DPDP Act, it is the *data fiduciary*.

You can write to us about this notice at contact@finlitventures.com [F64], or to our grievance officer (section 11).

## 2. What we collect, and why

We collect only what each part of the site needs. For each kind of data we say why.

| What | Why | Facts |
|---|---|---|
| **Your account:** email, password (kept only as a one-way hash), name (optional), mobile number | To create your account, sign you in, keep one account per person, and send the mails your account needs | F1, F2, F3, F4 |
| **Sign-in records:** the time, your internet address and your browser's description (user-agent) when you sign in; a security log of account events (sign-in, failed sign-in, password changes) with the time and internet address | To keep your account secure, stop break-in attempts and investigate problems | F7, F8, F9, F10 |
| **What you save:** watchlists, portfolios (company or fund, quantity, buy price and date, notes, the portfolio and broker names you type), mutual fund and ETF holdings, alerts, saved screens, baskets, preferences | To show you your own lists and holdings and run the alerts you set | F13, F14, F16 |
| **Statements you import:** broker statements and CAS files are read **in your browser**; the file and its password never reach us; only the rows you keep are sent | To fill in your holdings | F15 |
| **FinLit AI:** your questions; the facts you ask it to remember; the actions it proposes and what you chose; your rating of an answer | To answer your questions and use your earlier questions in later answers (you can switch this off) | F19, F20, F21, F22 |
| **Messages you send us:** the contact form, service enquiries, "Raise a Query", the feedback survey, "notify me at launch" (name, email, phone, what you write) | To reply to you and improve the site | F24, F25, F26, F27 |
| **Mail list:** your email, name and where you gave it, and whether you unsubscribed | To send you our mails, and never again once you unsubscribe | F30 |
| **Page counts:** which page was opened, the site you came from, phone- or desktop-sized screen, with no cookie and nothing that identifies you | To count how the site is used | F32 |
| **Error reports:** the error, the page address without anything after "?", and your browser's description | To find and fix faults | F35 |

We do not take card or UPI details: paid plans are not on sale on the site yet [F12].

**DECIDE:** the mobile number is required at sign-up but is not checked by SMS [F1, F3]. The lawyer should confirm that "one account per person" is a purpose the notice may state for it.

## 3. Your consent, and taking it back

- When you create an account, you agree to this notice and the terms [F1]. Where the law lets us use your data without consent, for example to keep the site secure or to meet a legal duty, we say so. **DECIDE:** the lawyer to name which uses rest on consent and which on a "legitimate use" under section 7 of the Act.
- **Google Analytics runs only if you choose Accept** on the cookie card. Decline, making no choice, or your browser's Global Privacy Control means nothing is loaded from Google. You can change your choice at any time under "Cookie settings" at the foot of every page; choosing Decline after Accept removes Google's cookies [F33].
- **FinLit AI memory** can be switched off in your account, and you can delete what it remembered [F19, F21].
- **Our mails:** every mail that is not an account mail has a one-click unsubscribe [F30, F31].
- You can withdraw consent to everything by deleting your account (section 7) [F60].

Withdrawing consent does not undo what was done before you withdrew it.

## 4. Cookies and your browser's storage

- **The sign-in cookie** is the only cookie our server sets. It keeps you signed in: for members up to 30 days, or 7 days without use; for administrators until they sign out. It holds a random value, not your details [F7, F34].
- **Google Analytics cookies** (`_ga`, `_ga_5LBVRHGNM0`, up to a year) are set only after Accept [F33].
- Some things are kept **only in your browser**, not on our server:
  - your FinLit AI conversations (the newest 30);
  - your holdings and watchlist when you use the site without an account;
  - your theme;
  - your cookie choice.

  Clearing your browser's site data removes them [F18, F20, F34].

## 5. Who else receives your data

We share personal data only with service providers who run parts of the site for us. Each receives only what that part needs [F46 to F56]:

| Provider | What it receives |
|---|---|
| **Amazon Web Services** | Runs our server, its databases and backups, and sends our mails to many members at once. It holds everything in section 2 that we store [F39, F43, F46]. |
| **Cloudflare** | Every visit passes through its network, so it sees your internet address and the pages you open [F42, F47]. |
| **MongoDB Atlas** | Keeps the messages you send through the contact and service-enquiry forms [F41, F48]. |
| **Resend** | Delivers account mails (confirmation, password reset) and our team's copies of contact messages [F29, F49]. |
| **Anthropic (Claude), OpenAI (ChatGPT), Perplexity** | If you use FinLit AI, one of them receives your question and what the answer needs from your account, for example your holdings or watchlists when you ask about them. Our team chooses which one answers; another answers if that one is unavailable [F50]. |
| **Anthropic** | Receives your portfolio if you ask for its AI summary [F51]. |
| **Groq** | Receives questions you ask on the Global Desk [F52]. |
| **Google (Google Analytics)** | Only if you choose Accept [F33, F54]. |
| **Logo.dev** | Your browser loads company logos from it, so it sees your internet address and the page you are on [F37, F55]. |

Other AI services and GitHub receive only public market text or market data, never your data [F53, F56]. Our market-data sources receive no personal data [F58].

We do not sell personal data.

**DECIDE:** the lawyer to check each provider's terms for what it keeps, and for how long. In the code:
- OpenAI and Perplexity are asked not to keep requests, but for Perplexity that request is not always sent;
- no such setting is sent to Anthropic;
- Groq is set not to keep data [F57].

The notice should describe only what the providers' contracts confirm.

## 6. Where your data is kept, and transfer outside India

- **Our server and its databases are in Sydney, Australia** (Amazon Web Services), so your account and what you save are stored **outside India** [F39].
- **Backups:** copies of our databases are taken every night and copied, over an encrypted connection, to a second server of ours, also in Sydney [F43, F44].
  - **TO FILL (task #667), only once the second copy is switched on:** "Once a day, one backup copy is also sent, over an encrypted connection, to storage run by **[PROVIDER]** in **[PLACE]**, and deleted there after **[DAYS]** days." The provider then also goes into the table of section 5, and where this draft says backups are removed after 14 days (retention, account deletion), the longer period applies.
- **Cloudflare** carries each visit through a data centre near you [F42].
- **Messages through our forms** are kept in MongoDB Atlas, in **[ATLAS REGION]** [F41].
- **AI services and Google** may process data outside India, including in the United States [F50 to F54].

**DECIDE:**
- The DPDP Act allows transfer outside India except to countries the government restricts by notification. The lawyer to confirm Australia and the United States are not restricted, and whether to name the countries.
- A move of the server to Mumbai is planned but not done [F39]. Do not say "stored in India" until it is.

## 7. How long we keep it

| Data | Kept |
|---|---|
| Your account and everything saved with it | Until you delete the account [F60] |
| An account whose email was never confirmed | Removed after 7 days, if nothing is saved on it [section D of the facts] |
| Sign-in sessions | Up to 30 days, or until you sign out [F7] |
| Password-reset codes | 15 minutes [F6, F10] |
| FinLit AI remembered questions | 180 days, at most 200 [F19] |
| FinLit AI proposed actions | 180 days [F21] |
| Database backups | Up to 14 days, then removed [F43] |
| Our service logs | A few days, never more than 3 × 10 MB per service [F36] |
| Google Analytics data | 14 months (Google's setting) [F33] |

**DECIDE:** for the items below, the code has no deletion rule today [facts, section D]:
- the security log;
- messages you send us;
- the feedback survey;
- launch sign-ups;
- the mail list;
- AI answer ratings;
- usage counts.

The founder to choose a period for each, for example 1 year for messages and 2 years for the security log. The team then builds the clean-up before this table goes live. Until then, the live notice must not promise a period.

## 8. Keeping it safe

- Passwords are kept only as a one-way hash (argon2id) [F4].
- Confirmation and reset links and the sign-in cookie are kept only as hashes [F5, F6, F7].
- Administrators sign in with an authenticator app, whose secret is stored encrypted [F11].
- Every connection to the site is encrypted (HTTPS) [F45].
- Our server accepts web traffic only through Cloudflare, and is reached for maintenance only through Amazon's own secure access [F45].
- The database and its cache are reachable only from inside the server [F39, F40].
- Secrets are kept only on the server [F45].

**DECIDE:** backups are encrypted while they are copied, but not encrypted on the backup server's disk. The server's disk and the database are not encrypted at rest by any step in the code [F44]. The lawyer to advise whether the notice may describe security as "reasonable safeguards" (section 8(5) of the Act) before encryption at rest is added. The team can add it (a technical task, not a wording one).

## 9. Your rights

Under the DPDP Act you may:

- **See your data and who it was shared with.** You can see your name and mobile in your account, and your saved lists, holdings and alerts on their pages [F62]. For a summary of everything we hold, and of who received it, write to us (section 11).
  **DECIDE:** there is no download of all your data in one file [F63]. The founder to choose between answering such requests by hand within [N] days and building an export.
- **Correct or update it.** You can edit your name and mobile in your account [F62]. Write to us for anything else.
- **Delete it.** You can delete your account yourself on the Account page, with your password. This deletes your account and everything saved with it: sessions, watchlists, holdings, alerts, notifications, baskets and FinLit AI memory [F60].
  **DECIDE:** account deletion does **not** remove today [F61]:
  - your row on our mail list;
  - messages you sent through "Raise a Query" or our forms;
  - feedback you gave;
  - older security-log rows;
  - copies in backups (until they age out after 14 days).

  Either the team extends the deletion, or the notice says what stays and why (for example, the security log kept for a set period to protect accounts). This is a founder and lawyer choice.
- **Withdraw consent** (section 3).
- **Make a complaint** to our grievance officer, and then to the Data Protection Board of India (section 11).
- **Nominate someone** to use these rights for you if you die or cannot act.
  **DECIDE:** there is no way to record a nominee today. Requests by mail are the simplest first step.

We will answer a request within **[N]** days. **DECIDE:** the DPDP Rules set the time limits; the lawyer to fill them in.

## 10. Children

**DECIDE:** the site has no age check or parental-consent step at sign-up [F67]. Under the DPDP Act, data of anyone under 18 needs verifiable consent from a parent or guardian, and must not be used for tracking or targeted advertising. Two options for the founder and lawyer:

- **(a)** State that the site is for people aged 18 or over, and add an age confirmation at sign-up (a small build).
- **(b)** Build verifiable parental consent.

Option (a) is the usual choice for an investing site. Draft wording for option (a):

> FinLit is for people aged 18 or over. If you are under 18, please do not create an account. If we learn that an account belongs to someone under 18, we will delete it.

## 11. Grievances

Write to our grievance officer:

- **[GRIEVANCE OFFICER NAME]**
- **[grievance@finlitventures.com]**
- **[ADDRESS]**

We will acknowledge your complaint within **[24 hours]** and resolve it within **[N] days**. If you are not satisfied with our answer, you may complain to the **Data Protection Board of India**.

**DECIDE:**
- the founder to name the officer, and to set up the address [F65];
- the lawyer to confirm the times (the IT Rules and the DPDP Rules each set some).

## 12. If something goes wrong (personal data breach)

If a breach affects your personal data, we will tell you and the Data Protection Board of India, as the DPDP Rules require. We will say what happened, what it may mean for you, what we are doing, and what you can do.

**DECIDE:** there is no incident plan yet (launch item L4, task #670). That plan comes first, so this promise matches a process that exists [F66]. CERT-In also requires certain incidents to be reported within 6 hours.

## 13. Changes to this notice

We will post any change here with its date. If a change affects how we use data you have already given us, we will tell you before it applies.

Last updated: **[DATE]**.

---

## For the reviewer: what changed against the live notice

The live notice (`Legal.tsx`) is already accurate on hosting (AWS Sydney behind Cloudflare), MongoDB Atlas, Resend and SES, and the AI services. This draft adds:

- **Who we are:** the data fiduciary line, with placeholders.
- **Consent:** the consent and withdrawal section.
- **Data the live notice leaves out:**
  - the mobile number and the security log;
  - FinLit AI memory and how to switch it off;
  - statements read in the browser.
- **Providers the live notice leaves out:**
  - the portfolio AI summary (Anthropic);
  - Logo.dev;
  - GitHub (market data only).
- **Required sections:**
  - real retention periods, and the gaps;
  - rights as the Act names them, with what the site can and cannot do today;
  - children, grievances and breach notice.

Every gap is marked **DECIDE:**, so nothing goes live that the setup does not keep.
