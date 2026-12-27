# KC-PLAN: where it stands (paused by the owner, 27 Dec 2026, about 09:15 UTC)

This branch is `claude/kc-schema-audit` (#2575, draft). Everything below is pushed here; nothing is half done.

## Done and pushed

- **a85f50fd9.** Merges main. The Knowledge Centre list now comes inside `/api/ask`'s own "done" event (`ask/deeper_stream.py`; one wrapper in `ask/api.py`). `GET /api/learn/deeper` is removed. The row's label is "In the Knowledge Centre" (task #613 already has a "Go deeper" button). It waits for B7's review.
- **3b979cee6.**
  - Word weights leave K pages out (fixes B94's joint failure).
  - Go deeper changes:
    - the tie-break;
    - hyphenated words split into their parts;
    - "not", "no", "before" and "after" kept;
    - dates shown as "27 Dec 2026";
    - a label too long to show whole shows the title alone, never cut.
  - The audit fails a `#src-` link that names no listed source.
  - K058 gains the synonym "etf kya hai".
- **The closed-host file.**
  - Closed, with dates: rbi.org.in from 23 Dec 12:58 UTC, indiabudget.gov.in from 22 Dec 05:49 UTC, incometaxindia, content.dgft, services9.arcgis, nber.org, kotakmf, invescomutualfund, data.worldbank.org, api.worldbank.org (ruled closed) and ccilindia.com (27 Dec 08:43:53, last commit).
  - Standing (read before the host closed): KC-1's kotak and invesco reads, and K056's IMF note.
- **The lane brief** (docs branch, 3014ffd36) carries the RBI and budget closures.

## Tests at a85f50fd9

| Suite | Passed | Failed | Skipped | Errors |
|---|---|---|---|---|
| Frontend components | 2543 | 0 | 1 | – |
| Backend ask + learn/K files | 2098 | 0 | 1 | 34 |

The 34 errors are `ask_check_runs_qset_check`. Main shows the same 34 (test order in one database), so they are not from this branch.

## Strict count (not to be quoted outside until confirmed)

Invesco's paper: the file marks it standing, because it was read before the host refused (26 Dec 21:23, refusal 27 Dec 05:52). The coordinator has not yet confirmed this.

| Who | Pages | Count |
|---|---|---|
| KC-2 | K063 K064 K066 K070 K071 K072 K073 K074 K075 K076 K080 K082 K083 (K070, K071, K074, K075, K076 passed full runs 09:32 UTC, after the pause) | 13 |
| KC-3 | K086 K087 K088 K089 K090 K092 K094 K095 K096 K097 K098 | 11 |
| KC-1 | K040 K044 K057 | 3 |
| KC-1, if Invesco stands | K047 K054 K055 K059 | +4 |
| KC-PLAN | K084 K196 | 2 |
| **Total** | | **29, or 33 with Invesco** |

KC-3 asked for K093 and K195 to count. Both carry RBI sources, so neither counts now.

## Coordinator rulings not yet passed to the lanes

The owner's pause came first, so none of these has gone out:
1. **rbiretaildirect.org.in:** allowed for the portal's own service; not for any paper that sits on the RBI site.
2. **The finance ministry's own page that cites a PIB release:** allowed, cited as the ministry's page.
3. **CAG reports through CAG's own redirect:** allowed; cite cag.gov.in.
4. **ccilindia.com:** closed from 27 Dec 08:43:53. **dea.gov.in:** a 503 is a fault, not a refusal; the two papers may be asked for once more tomorrow, not today.
5. **KC-1:**
   - Start K058, then K045, K046, K056.
   - Add K198's register rows now. They are at efcc9325a: `docs/finlit-ai/knowledge-centre-drafts/K198.register.json` and its synonyms. KC-PLAN still has to add them.
   - Hold K052.
6. **KC-3:**
   - K093: drop the side point on government bonds.
   - K195: drop or reword the 16 small sources that no other publisher carries, never vaguer.
   - DD News for the repo rate: allowed as "reported on <date>", if it equals FinLit's economy page.
7. **The owner's list:** one merged list of distinct documents, the ten that free the most pages, each with title, date, the exact page to open and the format to save. It is not built yet. Inputs:
   - KC-1: 619061c31, `KC-1.closed-host-rows.csv` and `KC-1.replacements.json`;
   - KC-2: 47dc2b2b9, `docs/finlit-ai/kc2-rbi-budget-rows.csv`;
   - KC-3: its six-file short list (K195 ×4, K085, K091);
   - KC-PLAN: `rbi/kc-plan-pilots.csv` (scratch; 13 rows: K039 4, K062 3, K190 2, K194 4).

## Lane questions still waiting for KC-PLAN

- **KC-2:**
  - The K077/K078 safe rate: a flat 6% assumption, or an overnight fund's returns (the coordinator hasn't ruled).
  - Go-ahead for K081, K079, K067, K077, K078.
  - K117's synonyms (8, in KC-2's message) and its five rows (`docs/finlit-ai/kc2-register-rows-k117.csv`).
  - Exfinity, the fund named in K117's SEBI order: check against CASE_PARTIES_ALLOWED.
  - Register changes: remove the Year End Review row (PRID 2351009, K007:r12); reword AU1287's evidence (K197:r21).
  - "Mozilla/5.0" requests on 24 Dec: K067 s80 and s103, plus others on SEBI, AMFI, fund houses, sec.gov and sat.gov.in. The coordinator says that from now on only the self-named agent is used; which sources are touched is not yet ruled.
- **KC-1:**
  - K188's rows: 5b20a3e3a, `K188.register.json`; four of them are RBI, so they wait.
  - K188's synonyms.
  - The SIF ₹10 lakh date clash: K039 r14 says 1 Apr 2026, K040 r17 and K198 r14 say 1 Apr 2025. K039 is mine and must be checked against regulation 49 and the circular of 27 Feb 2025.
  - "Mozilla/5.0" on 24 Dec (K045's checker, re-fetched as curl at 22:39).
- **KC-3:**
  - The register row for K195 r53 (DICGC circular CO.DICG.IOD.No.S1803/04-01-046/2025-2026, 6 Feb 2026, in force from 1 Apr 2026).
  - KC-3 also suggests ordering ties in Go deeper so that "price band" lists K090 first.

## Next step when work resumes

1. Pass rulings 1 to 7 to the lanes in one message each.
2. Add K198's and K117's register rows and synonyms, then run the register and synonym tests.
3. Re-source my own pilots, in the coordinator's order: K190 (Finance Act on India Code or the Gazette), then K062, then K039; then K194.
4. Fix K039 r14's date.
5. Build the owner's list of ten documents from the four row files.
6. Do the #2836 swap check once #2836 is on main.

## After the pause (09:33 UTC)

KC-2 reported five more full runs, which make 13 for KC-2. Its open questions are unchanged: the dea.gov.in ruling (the coordinator ruled at 08:49 that a 503 is a fault, and the two papers may be asked for once more tomorrow), the 6% safe rate, the go-ahead for the five light pages, the heavier pages, the 24 Dec browser-style requests and K117's synonyms. It has not been answered, because the coordinator asked that no lane be written to during the pause.

#2720 was merged at 18:22 UTC on 27 Dec, during the pause. This session no longer watches it. Nothing was done here.
