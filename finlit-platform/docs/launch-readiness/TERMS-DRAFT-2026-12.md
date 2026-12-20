# DRAFT for the lawyer's review; not live

**Terms of use: FinLit Ventures** (draft of 18 Dec 2026, workspace task #669, launch pipeline L3)

How to read this draft:
- It builds on the live `/legal/terms` (`frontend/src/pages/Legal.tsx:12-20`) and adds the paid-plan terms that launch readiness asks for (`docs/launch-readiness/CHECKLIST.md:37`): price and GST, renewal, cancellation, refunds, governing law and courts.
- Every factual sentence ends with the fact it rests on:
  - **F-numbers** are in `DATA-FACTS-2026-12.md`;
  - **T-numbers** are in the "Facts for the terms" list at the end of this file.
- Square brackets in capitals are facts the founder must give. Lines starting **DECIDE:** are choices for the founder and the lawyer.
- **No price is written here.** Plan prices live in one place only, `frontend/src/landing/goliveData.js` (the project rule), and the terms point to the `/plans` page.
- Nothing here is live. The live text changes only after the lawyer's read.

---

## 1. Who we are, and these terms

FinLit Ventures ("FinLit", "we") is a trading name of **[LEGAL ENTITY NAME]**, **[REGISTERED ADDRESS]**, **[CIN / GSTIN]**. We run finlitventures.com, which describes Indian companies and funds from their filings and prices [T1].

By using the site or creating an account, you agree to these terms and to the privacy notice. If you do not agree, please do not use the site.

## 2. Information, not advice

- FinLit Ventures is a technology company and is **not registered with SEBI or AMFI**. What the site shows is for information only and is **not investment advice** [T2].
- Nothing on the site is an offer, a solicitation or a recommendation to buy, sell or hold any security [T2].
- Scores, notes and summaries are produced automatically by fixed rules from filings and market data. They are not reviewed one by one by an analyst [T3].
- FinLit AI's answers are written by AI services and can be wrong [T3, F50].
- Investments in the securities market carry the risk of losing your money. Read all related documents before you invest [T3].

## 3. Your account

- You need an account for some parts of the site.
  - You give a true email address and a mobile number.
  - Each email and each mobile number can hold one account [F1, F3].
  - You confirm your email before you can sign in [F5].
- You keep your password secret, and you are responsible for what happens under your account. Tell us at once at contact@finlitventures.com if you think someone else has used it [F64].
- **DECIDE:** age. The draft privacy notice offers option (a), that the site is for people aged 18 or over [PRIVACY-DRAFT section 10]. If chosen, add here: "You must be 18 or over to create an account."
- You can delete your account at any time on the Account page [F60]. We may suspend or close an account that breaks these terms (section 6), and we will tell you why unless the law prevents it.

## 4. Free and paid plans

- **The plans:** Free, Mutual Fund + ETF, Equity Portfolio, the combined plan, Gold and Platinum. What each includes, and its price, are shown on the Plans page (finlitventures.com/plans) and nowhere else in these terms [T4].
- **Today:** paid plans are not sold on the site. A member asks for a plan from the Account page, and our team switches it on [T5, F12]. Card and UPI payments are not taken on the site yet [F12].

**DECIDE:** for when payments open, each needs the founder's decision and the lawyer's wording:

1. **Price and tax:** prices on the Plans page are **[inclusive / exclusive]** of GST at **[RATE]**. The invoice shows **[LEGAL ENTITY NAME]** and **[GSTIN]**.
2. **Term and renewal:** plans run for **[one year]** from the day they start. They **[renew automatically / do not renew]** **[if they renew: we remind you by email [N] days before; you can switch renewal off in your account]**.
3. **Cancellation:** you can cancel **[at any time / within N days]**; the plan then **[stays on until the end of the paid term / ends at once]**.
4. **Refunds:** **[for example: a full refund if you ask within 7 days of buying; none after that]**. The refund and cancellation policy must also be its own page, which the payment gateways check (`CHECKLIST.md:25, 40`).
5. **Price changes:** a new price applies from the next term, and we tell you **[N] days** before [T6].
6. **What happens to your data when a paid plan ends:** **[your saved lists stay; tools outside the Free plan lock again]**.
7. **The payment provider:** **[NAME]**. It handles your card or UPI details, and we never see them [F12].

## 5. Using the site and its data

You may use the site for your own personal, lawful purposes [T6]. You may not:
- copy, scrape or download the site's data in bulk, or resell or republish it [T6];
- break into, test or overload the site or its connector (`/mcp`). The connector is free and read-only, for your AI assistant's questions, and has limits per address [F38];
- share your account, or use the site to break the law [T6].

The data the site shows comes from:
- company filings;
- stock exchanges;
- AMFI;
- licensed market-data providers.

Some of it is shown under those providers' terms [T7].

**DECIDE:** the founder confirms in writing that each provider allows public and commercial display on a paid site (`CHECKLIST.md:44`).

## 6. Forum and anything you post

What you post in the forum is shown under your public handle, never your email [F17].

You may not post:
- contact details or invitations to private groups;
- buy or sell calls with a price or a time;
- promises of returns, or "guaranteed" or "risk free" claims;
- anything unlawful.

Posts are checked by rules and by a moderator, and we may hold or remove a post [T8].

You keep the rights to what you write. You let us show it on the site.

## 7. Accuracy of the data

- Figures come from company filings and market-data providers [T7].
- Our software runs consistency checks before a report is published, but data can still be late, incomplete or wrong, and prices may lag the exchange [T7].
- Every figure shows its date, and every gap says why [T9].
- Check the company's own filings before you act [T7].

**DECIDE:** the live text names one provider (FinEdge). The job notes say its feed ends on 20 Dec 2026 [T7]. Name no single provider, or update the list when the terms go live.

## 8. Company names and logos

- Company names, logos and trademarks belong to their owners. We show a company's logo only beside its name, unchanged, to identify it [T10].
- This does not mean the company endorses us [T10].
- A company can ask us to change or remove its logo [T10].

## 9. Liability

To the extent the law allows:
- FinLit is not liable for losses from decisions made using the site [T6];
- for a paid plan, our total liability is limited to **[the amount you paid in the 12 months before the claim]**.

**DECIDE:** the lawyer to confirm this limit under Indian consumer law.

## 10. Changes to the site and these terms

- We may change, add or remove features [T6].
- We will post changes to these terms here with their date. For a change that affects a paid plan, we tell you **[N] days** before it applies [T6].

## 11. Law and disputes

These terms are governed by the laws of India. Disputes go to the courts at **[CITY]** (`CHECKLIST.md:37`).

**DECIDE:** the founder names the city. The lawyer to advise on arbitration, if wanted.

## 12. Contact and grievances

- Questions: contact@finlitventures.com [F64].
- Complaints: our grievance officer, **[GRIEVANCE OFFICER NAME]**, **[grievance@finlitventures.com]**. We acknowledge a complaint within **[24 hours]** and resolve it within **[N] days** [F65; `CHECKLIST.md:26, 41`].

Last updated: **[DATE]**.

---

## Facts for the terms (T-numbers)

| # | Fact | Where shown |
|---|---|---|
| T1 | What FinLit does: describes companies and funds from filings and prices; never advises (the project's standing wording rule) | `finlit-platform/CLAUDE.md` ("Wording: describe, never advise"); `Legal.tsx:13` |
| T2 | The disclaimer: "FinLit Ventures is a technology company and is not registered with SEBI or AMFI. Research shown here is for information only and is not investment advice." Also: "Nothing on this site is an offer or recommendation to buy, sell or hold any security." | `frontend/src/content/site.ts:9-10`; `Legal.tsx:14` |
| T3 | Scores and notes are made by fixed rules and are not reviewed one by one; FinLit AI's answers are written by AI and can be wrong; the market-risk line | `Legal.tsx:39, 43` ("Research disclosures") |
| T4 | The plans and their prices are set only in `goliveData.js`, which the landing page and /plans read | `frontend/src/landing/goliveData.js:3-4`; `finlit-platform/CLAUDE.md` ("Plans", task #410) |
| T5 | A plan request from the Account page is stored for the team, which switches the plan on; no payment is taken | `backend/finlit/auth/routes.py:1164-1177`; `004_accounts.sql:68-76` |
| T6 | The live terms' use, liability and change lines | `Legal.tsx:15-19` |
| T7 | The live terms' accuracy line names FinEdge; FinEdge's feed ends 20 Dec 2026 23:59 IST | `Legal.tsx:16`; `docs/JOBS.md:125` ("FinEdge ends 20 Dec 23:59 IST") |
| T8 | Forum rules: rejects contact details, private-group invitations, buy or sell calls with a time or price, return promises; holds hype for a moderator | `backend/finlit/forum_rules.py:1-12` |
| T9 | Every figure carries its date; a blank says why (the project's accuracy rule) | `finlit-platform/CLAUDE.md` ("Accuracy first") |
| T10 | Company names and logos | `Legal.tsx:42` |
