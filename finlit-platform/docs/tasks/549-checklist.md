# Task #549: Follow on LinkedIn and Follow on Instagram at the bottom (docs/TASK-PROMPT.md)

Task (workspace, 6 Dec 2026, word for word): "add these buttons at the bottom
linkedin: https://www.linkedin.com/company/finlitventures/posts/?viewAsMember=true
instagram: https://www.instagram.com/finlit.ventures?fqnt=c3MzNmxreGtjcXRp"
Screenshot (`549-shots/team-2026-12-06.png`, the home page's footer, dark): two buttons marked in red on the right of the logo and "Follow the numbers,
not the noise.": "Follow on LinkedIn" and "Follow on Instagram", each with the network's mark and an "opens elsewhere" arrow; under them a rule and
the footer's links on the right.

| # | Point | Done | Evidence |
| --- | --- | --- | --- |
| 1 | "add these buttons at the bottom": Follow on LinkedIn | yes | Before: no button (`before-home-desktop-dark.png`; other pages had a plain "LinkedIn" text link, `before-about-desktop-light.png`). After: `after-home-desktop-dark.png`, `after-home-desktop-light.png` |
| 2 | Follow on Instagram | yes | Before: no Instagram link anywhere on the site. After: the same shots |
| 3 | The links the team gave | yes | LinkedIn https://www.linkedin.com/company/finlitventures/ and Instagram https://www.instagram.com/finlit.ventures/, each in a new tab (`SocialFollow549.test.tsx`). Decision: the same profiles without `posts/?viewAsMember=true` (LinkedIn's admin-only "view as member" switch) and `?fqnt=...` (Instagram's share-tracking code), which belong to the team's own browser, not to visitors |
| 4 | As in the picture: the network's mark, the words, the arrow; on the right of the logo; the links under the rule | yes | `after-home-desktop-dark.png` against `team-2026-12-06.png`: the two 236 x 44 px buttons at the right, the rule, then About ... Status on the right. One rule only (the fine print's own rule is dropped on the desktop home footer, as in the picture) |
| 5 | "at the bottom" of every page, not only the home page | yes | The full footer of every other page: under the email, in place of the plain "LinkedIn" link (`after-about-desktop-dark.png`, `after-about-desktop-light.png`, `after-about-tablet1024-light.png`) |
| 6 | Desktop and phone, light and dark; no sideways scroll | yes | The phone footer does not draw the desktop footer (under 860 px), so a smaller pair (206 x 40 px) sits under its links: `after-home-phone-dark.png`, `after-home-phone-light.png`, `after-about-phone-dark.png`, `after-about-phone-light.png`; in-between widths `after-home-880-light.png`, `after-home-tablet1024-dark.png`; page overflow 0 and no console errors in every view |
| 7 | A test that would have caught it | yes | `frontend/src/components/SocialFollow549.test.tsx` (the two links, new tab, marks, every footer, phone CSS) |

Standing rules: no figures, wording of the footer, disclaimer or plan gates changed. No job touched.
Neighbours: the footer's fine print, version line, phone links and "Back to the mobile site" unchanged; the chart inventory test lists the new file as
icons only.

Upgrades (Step 5):
- The site's Organization data for search engines (`sameAs`, backend/finlit/seo.py) names the Instagram profile beside LinkedIn, so search results
  can tie it to FinLit (docs/search-growth/PROGRESS.md updated: the profile is @finlit.ventures, not @finlitventures).
- The Contact page's "Prefer email?" box gives "FinLit on Instagram" under "FinLit on LinkedIn" (`after-contact-desktop-light.png`, `after-contact-phone-dark.png`).
- Each button tells a screen reader "Follow FinLit Ventures on LinkedIn (opens in a new tab)"; 44 px tap height on desktop; a gold border on hover and a focus ring.

How the shots were made: local build of this branch (the footer needs no sign-in); the before shots are of the live site.
