# Task #598: the landing page's videos on the current site, checklist

Task (Chinmay, 7 Dec 2026), word for word: "latest videos needed in it in the landing page these videos are with old platform"
Area: https://finlitventures.com/. Attachment: a screenshot of the landing page's tool list (Company 360) with the preview of "Annual reports & presentations" marked; the preview shows the old header and side rail.

| # | Point | Status | Evidence |
|---|---|---|---|
| 1 | The landing page's videos are recorded on the current platform (header, side rail and pages as they are now), not the old one | done except 2 tools (see 2) | 2-5 below |
| 2 | The tool clips (`public/landing/golive/clips/*.mp4`, one per tool with a Video badge) | done for 37 of 39; **not done for 2** | 37 clips re-recorded on the live site with a member session (960x540, about 10 s, 101 frames). Not re-recorded: **Market events & index** and **Reverse valuation**: both pages show nothing without a real Gold member's session (the announcement feeds and a company's DCF figures come from the server only for Gold), and the site's sign-in is a cookie, which the secure credential form cannot hold. Their old clips stay until they are recorded with `FINLIT_COOKIE` set (see 6). |
| 3 | The preview pictures shown when a tool is pointed at (`public/landing/golive/posters/*.jpg`), the marked one in the screenshot | done for 44 of 46; not done for the same 2 tools as point 2 (their old pictures stay) | "Annual reports & presentations" (the marked one) and every other tool's picture now show the current header and side rail. FinLit AI's picture shows the assistant open with a question typed (it opens on the home page, so the first frame was the landing page). Mutual Fund Score's picture is the tour's own Mutual Fund Score frame, as before (its screener page shows no funds without a paid member's session). |
| 4 | The product tour in the hero, light and dark (`public/landing/finlit-tour-{light,dark}-720p.mp4`), whose parts also play for six tools | done | Both re-recorded (45.2 s each): screener, company report, FinLit Prism, Sector Pulse, Sector Rotation, Mutual Fund Score, portfolio. Frames checked in both themes. The Sector Rotation step pointed at a button that no longer exists; it now clicks "All groups". |
| 5 | The tour's pictures (`finlit-tour-{light,dark}-poster.webp`, `golive/tour-poster.jpg`, `golive/tour-dark-poster.jpg`) | done | All four come from the new tours; the two JPGs showed the old platform before. |
| 6 | The recordings can be made again (scripts in the repo) | done | `scripts/record-home-tour.mjs` (tours, `THEME=dark` for dark), `scripts/record-tool-clips.mjs` (clips and pictures), `scripts/landing-recording.mjs` (shared). With `FINLIT_COOKIE` set to a Gold member's session cookie (read from the environment, never stored), the clips script also records the two tools of point 2. |
| 7 | Page speed: the files stay about their current size and still load only when a visitor points at a tool | done | Tours 2.65 MB + 2.76 MB (were 3.36 + 3.16). Tool clips 10.2 MB in all (were 8.7), each still loaded only when its tool is pointed at. Pictures 2.39 MB (were 1.94; the current pages hold more detail; saved at a lower JPEG quality setting that looks the same at 2x). Tour pictures 32 KB + 32 KB webp, 66 KB + 64 KB jpg (were 54 + 52 KB, 132 + 89 KB). Nothing new loads with the page. |

Open items
- Point 2: Market events & index and Reverse valuation need a Gold member's session to record (founder step: run `FINLIT_COOKIE=<cookie> node scripts/record-tool-clips.mjs` on a computer with the repo, never paste the cookie in chat).
- The MF portfolio, ETF portfolio and Alerts clips show the member's empty starting state (the recording member holds no funds or alerts); they are on the current platform.

Tests: `src/landing` 147 passed (golive411 checks the tour files and pictures exist and are not empty).

## 1 January 2027: the owner's new product tour

The owner sent a new tour in a light and a dark version (1920x1080, 60 frames a second, 50 s, with sound, 31 MB each) to take the place of the 45-second one.
- Files, under the old names: `public/landing/finlit-tour-{light,dark}-720p.mp4` (1280x720, 30 frames a second, 3.8 to 3.9 MB each, under the 4 MB limit of tourTheme.test.ts, was 2.6 to 2.7 MB; still fetched only after the page has loaded, and not on a data saver). Made with `ffmpeg -i <original> -vf "scale=1280:720:flags=lanczos,fps=30,format=yuv420p,setsar=1" -c:v libx264 -profile:v high -preset veryslow -crf 33.5 -g 150 -bf 5 -x264-params "aq-mode=3:aq-strength=0.8:rc-lookahead=60" -c:a aac -b:a 64k -movflags +faststart -map_metadata -1`. The sound is kept; the site still starts the tour muted.
- Pictures: the tour's first frame, four files as in point 5.
- Sections, in seconds: search 0, company report 4, advanced stock screener 12, Sector Pulse 20, Sector Rotation 25, Discover 30, equity portfolio 36, Mutual Fund Score 41, all pages together 44, end 46. Six tools play their part of it (`REC` in `src/landing/golive.js`).
- As before, the page in the light theme shows the dark tour and the page in the dark theme the light one (task #926).
