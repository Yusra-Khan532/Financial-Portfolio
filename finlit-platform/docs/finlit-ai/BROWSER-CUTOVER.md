# Browser prompt: Announcements to FinLit Data after FinEdge ended (20 Dec 2026, task #899)

Why: FinEdge stopped at 20 Dec 23:59 IST; the platform held 100% of FinEdge's announcements on 19-20 Dec (C2, filing-feed-check). This prompt makes the one Console switch and reads the after-state. Copy everything below the line into the browser assistant.

---

You are helping the owner of FinLit Ventures in their own signed-in Chrome. Do ONLY the steps below, in order, and change nothing else. Never read, copy, type or report any key, token, password or secret value. If any page looks different from what is described, or asks for anything not listed here, STOP and write it in the report instead of guessing. Decline cookie banners. If a sign-in is needed, stop and let the owner sign in.

STEP 1 (read only): GitHub secret check
1. Open https://github.com/Yusra-Khan532/Financial-Portfolio/settings/secrets/actions
2. Under "Repository secrets", read the row OFFLOAD_SECRET and write down only the "Last updated" text shown beside it (for example "now" or "5 minutes ago"). Do not click anything.

STEP 2 (read only): Data source page, before
1. Open https://finlitventures.com/console and go to "Data source".
2. Write down: the summary line ("N of 18 datasets ready"), the main switch's current setting, and for the row "Announcements": its mode (FinEdge / Shadow / FinLit Data / Frozen), its clean nights (for example "0 of 4") and any verdict or note text on that row.
3. Write down any banner or alert at the top of the page, word for word.

STEP 3 (the one change): Announcements to FinLit Data
1. On the "Announcements" row only, choose "FinLit Data" (the dataset's own switch, NOT the main switch at the top, and do NOT tick "include not-ready datasets").
2. If a confirmation dialog appears, read it, write its text in the report, and confirm only if it is about Announcements alone. If it mentions any other dataset or the main switch, press Cancel and STOP.
3. Wait one minute, reload the page, and write down the Announcements row again (mode, clean nights, note) and the newest row of the switch log (time, dataset, from, to, by whom).
4. Do not change any other dataset. If the page offers to move other datasets, decline.

STEP 4 (read only): after-checks
1. Open https://finlitventures.com/console, go to "Data health", find "Offloaded work", and write down the state of the secret (OFFLOAD_SECRET) and the dispatch key (OFFLOAD_GH_TOKEN). They are expected to show "not set" until tomorrow's restart; just write what it says.
2. On "Data health", find the feature switch "Filing feed, BSE-only companies" and write down its setting. Do not change it.
3. Open https://finlitventures.com/news (or the site's announcements/news feed page from the menu) and write down the date and time of the newest three announcements shown, with the company names. Do not open any member-only page.

REPORT (fill in exactly this format)
- Step 1: OFFLOAD_SECRET last updated: ...
- Step 2 (before): summary: ... / main switch: ... / Announcements: mode ..., clean nights ..., note ... / banners: ...
- Step 3: dialog text: ... / confirmed: yes or no / Announcements after: mode ..., note ... / newest switch-log row: ...
- Step 4: Offloaded work: secret ..., dispatch key ... / BSE-only filing feed switch: ... / newest three announcements: ...
- Anything that differed from these steps (page, what you saw):
Confirm at the end: no key, token or secret value was seen, copied or recorded, and nothing other than the Announcements row was changed.
