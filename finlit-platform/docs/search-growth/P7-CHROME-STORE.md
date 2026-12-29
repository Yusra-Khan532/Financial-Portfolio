# P7. The Chrome Web Store listing on the new logo (browser prompt, ready to paste)

**What it does:** puts version 1.6.0 of the FinLit extension (task #677, search stage S9) and its new pictures on the Chrome Web Store item `kbhfebaigibcikomgkommpgfhgkmbkbo`, which on 12 Dec 2026 still showed the retired 28 Nov walking-figure logo (version 1.5.1) to every visitor. Only the founder can do this: the developer dashboard needs his signed-in Google account.

**Run it only when:** S9's pull request is merged and live, that is when https://finlitventures.com/extension/finlit-extension.zip is the new package (about 153 KB; its `manifest.json` says `"version": "1.6.0"`). Before that the zip on the site is still 1.5.1.

**What you need on the computer first** (from the repository, folder `finlit-platform/extension/`, on GitHub: Code > Download ZIP, or the files one by one):

| File | Where it goes in the dashboard | Size |
|---|---|---|
| `finlit-extension.zip` (download from https://finlitventures.com/extension/finlit-extension.zip) | Package > Upload new package | about 153 KB |
| `icons/icon128.png` | Store listing > Store icon | 128 x 128 |
| `store/screenshots/1-select.png` | Store listing > Screenshots (1st) | 1280 x 800 |
| `store/screenshots/2-company-card.png` | Screenshots (2nd) | 1280 x 800 |
| `store/screenshots/3-glossary-card.png` | Screenshots (3rd) | 1280 x 800 |
| `store/screenshots/4-dark-mode.png` | Screenshots (4th) | 1280 x 800 |
| `store/promo-tile-440x280.png` | Small promo tile | 440 x 280 |
| `store/marquee-1400x560.png` | Marquee promo tile | 1400 x 560 |

The pictures were taken from the real extension in Chromium on a plain sample article, signed out, so no member's data is in them (`store/make-store-pictures.mjs` makes them again). The logo in them is the site's logo of 21 Dec 2026 (task #900), as given.

---

```
You are working in my browser on FinLit's Chrome extension listing. I am the founder. I am signed in (or will sign in when you stop and ask) to the Google account that owns the Chrome Web Store developer account. Item ID: kbhfebaigibcikomgkommpgfhgkmbkbo.

RULES (follow every one):
- STOP and wait for me at every sign-in, password, 2-step code, passkey, account chooser, payment or identity check. Never type a password or code yourself.
- Before you press any Save, Upload, Replace, Delete-a-picture or Submit button, SHOW ME the exact change (old value, new value, or the file name) and wait for my "yes". One change at a time.
- Never delete or unpublish the item, never change its visibility, distribution, regions, pricing, category, privacy answers or permission justifications, and never touch any other item.
- Never write the words best, buy, sell, hold, target, tips, multibagger or top pick anywhere.
- If anything looks different from these steps (a warning, an error, a policy notice, a field I did not mention), stop and show it to me word for word.
- End with the FINAL REPORT below.

1. Open https://finlitventures.com/extension/finlit-extension.zip in a new tab so it downloads. Tell me its file name and size. (I may give you the files from my computer instead; then use those.)
2. Open https://chrome.google.com/webstore/devconsole . If it asks me to sign in, STOP and wait. Open the item kbhfebaigibcikomgkommpgfhgkmbkbo. Write down: the published version, the status (published, pending review, rejected), the number of users and the rating, and any warning or notice on the page, word for word.
   - If a review is already pending, STOP and tell me: a new upload would replace it.
3. Package tab: press "Upload new package", choose the zip from step 1. SHOW ME the version the dashboard reads from it (it must be 1.6.0) and any warning, then wait for my "yes" before it is saved. If it says the version is not higher than the published one, STOP.
4. Store listing tab, the pictures. For each picture, show me the old one and the new file name first, then replace after my "yes":
   a. Store icon: icons/icon128.png
   b. Screenshots: remove the old ones and add, in this order, 1-select.png, 2-company-card.png, 3-glossary-card.png, 4-dark-mode.png (all 1280 x 800).
   c. Small promo tile: promo-tile-440x280.png
   d. Marquee promo tile: marquee-1400x560.png
   If the dashboard refuses a file (size or format), stop and show me the message word for word.
5. Store listing tab, the text. Read the summary and description and show me any line that names "FinLit IQ", "Silver" or "Gold plan", or any of the words from the RULES. Change nothing unless I say so; if I do, show me the new text first.
6. Show me a summary of everything that will change before saving: the package version and each picture. After my "yes", press "Save draft".
7. Press "Submit for review" ONLY after I type "yes, submit". If a dialog asks about publishing automatically after approval, show it to me and do what I say.
8. After submitting, write down the review status shown.

FINAL REPORT
- Old version and status; new version uploaded.
- Each picture: replaced or not (and why not).
- Text: lines shown to me, and any change made.
- Review status after submitting, and the date and time.
- Every warning or message, word for word.
```

---

**After P7:** paste the FINAL REPORT into `PROGRESS.md` (S9, "P7"). When Google approves (usually 1 to 3 days), the store page https://chromewebstore.google.com/detail/kbhfebaigibcikomgkommpgfhgkmbkbo shows the new icon and pictures, and installed copies update to 1.6.0 by themselves. The website needs no change: its "Add to Chrome" buttons already open that listing.
