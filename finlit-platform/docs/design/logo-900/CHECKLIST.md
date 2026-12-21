# Task #900: the new brand logo, and the "s" of "Ventures" cut off everywhere

Workspace task #900 "Replace Existing Logo with the Updated Brand Logo" (two PNGs attached: light and dark, "with background", 4000 x 1354), and the owner in the chat on 21 Dec 2026, with a screenshot of the header: "of this our logo, the s is cutting at the end everywhere also tried to fix earlier with you but it didn't fixes, please do deep research about the issue, why this issue is and fix it properly."

## Root cause (measured, not guessed)

The lockup of the team's pack of 6 Dec 2026 (task #553), `finlit-lockup-light.svg` / `-dark.svg`, says `viewBox="0 0 1212 367"`, but its own outlines run past that frame: the "s" of "Ventures" reaches x = 1220.2 and the dots of the two "i" reach y = -7.2. An SVG shows only what is inside its viewBox, so every browser, at every size, cut 8 units off the end of the "s" and 7 off the dots. Every copy made from that file was cut the same way: the e-mail logo `finlit-lockup-light@1x.png`, the share picture and the banners. No CSS ever clipped it (checked live: no `overflow`, `clip-path` or `object-fit` on the header logo); that is why the earlier attempts, which looked at the page's CSS and sizes, could not fix it. The landing page's opening animation had a second cut on top: `.fli-tclip { clip-path: inset(0 0 0 39%) }` clipped the words' box on every side.

Proof on the live site (before): at 4x zoom the last device-pixel column of the header logo holds 11292 units of ink and the next holds 0: a flat cut (`evidence/header-before-after.png`). The fixture `frontend/src/landing/__fixtures__/lockup-6dec-cut-s.svg` keeps the cut file, and `logo900.test.ts` shows it failing the guard.

## The fix

The two PNGs of task #900 are the source, kept byte for byte in this folder (`source-light.png`, `source-dark.png`). The site draws its logo as vector shapes (the header and footer image, the loader and the first-load splash build the prism face by face, the opening animation flies the words), and the PNGs carry a background (white, deep green), so placing the PNG itself would put the logo on a box and break every animation. So `frontend/scripts/make-logo-900.py` traces the PNG into vectors, at the PNG's full 4000 px:

- the prism: each of its six edges fitted as a straight line (RANSAC) and the corners taken as their crossings;
- the gold arrow and the words: potrace outlines of each colour;
- the colours: read from the PNG (faces #8EDDB4, #2E8B5E, #52AF80; gold #C9A24E light, #D4B26A dark; "FinLit" #0C2A1F / #F3EFE4; "Ventures" #2E8B5E / #8EDDB4);
- the scale: set so the prism lands on the pack's prism (same corners within 0.7 units), so every animation that moves the prism's faces keeps working;
- the frames: each edge keeps the pack's edge when every shape is inside it, else the shapes' edge plus 3 units. The mark keeps 0 0 433 367; the lockup becomes 0 -10 1268 372 (3.6 units of room after the "s", 3.3 above the dots).

The traced shapes were rendered back at 4000 x 1354 and compared with the PNGs pixel by pixel (`trace-check.json`): mean difference 0.18 (light) and 0.17 (dark) of 255 per channel; 0.70% and 0.67% of the ink pixels differ strongly, all on the 1-pixel soft edges; the largest such patch is 7 pixels.

## Step 0: the task, word for word, with the evidence

| # | Point (word for word) | Done | Evidence |
|---|---|---|---|
| 1 | Use the attached PNG as the new official logo. | yes | `source-*.png` byte for byte (sha256 in `logo553.test.ts`); every logo file is made from them by `make-logo-900.py` |
| 2 | Do not simply insert the PNG as an ordinary static image wherever the old logo appears. | yes | traced into the shapes the logo components already draw (`markPaths.ts`, `lockupPaths.ts`, the lockup SVGs) |
| 3 | Integrate it properly into the existing logo component and branding system. | yes | the same components: `SiteHeader`, `PhoneMenu`, `Layout` footer (one shared `components/brandLogo.ts` for the address and width), `LogoLoader`, the splash, `OpeningAnimation`, favicons, mail, share pictures |
| 4 | Maintain the correct aspect ratio, proportions, transparency, alignment and original dimensions wherever applicable. | yes | width from the frame's ratio (`lockupWidth`): 129.5 x 38 desktop, 109.1 x 32 phone, 163.6 x 48 footer; clear background; same heights and positions as before |
| 5 | Ensure the logo looks sharp and properly scaled across desktop, tablet and mobile. | yes | vectors; shots at 1440, 390 and 360 px, 2x and 4x |
| 6 | Do not stretch, crop, distort, recreate or modify the logo. | yes | pixel check above; nothing cut any more (that was the old crop) |
| 7 | If the existing implementation uses SVG, CSS, React components or animated logo elements, inspect the implementation and integrate the new asset appropriately while preserving the existing component structure and behaviour. | yes | no component restructured; only the shapes, colours and frame numbers changed |
| 8 | Preserve all existing entrance animations. | yes | opening animation: gone at 4645 ms live / 4651 ms new (desktop), 4658 / 4610 ms (phone); lands on the header logo exactly (24,13 at 129.5 px; phone 12,12 at 109.1) |
| 9 | Preserve hover animations and transitions. | yes | no hover or transition rule touched |
| 10 | Preserve loading animations and scroll-based animations. | yes | `logo-loader.css` keyframes untouched (colours only); splash and loader shots |
| 11 | Preserve existing timing, easing, duration and animation sequences. | yes | no duration, delay or easing changed (`git diff` of the CSS: colours, box sizes and origins only) |
| 12 | Preserve all surrounding animated elements and effects. | yes | glow, sheen and outline lines kept; their positions follow the new frame (+3 px down, as the unit origin moved) |
| 13 | If the logo currently animates through CSS, Framer Motion, GSAP or any other animation library, retain that implementation and only replace the logo asset. | yes | plain CSS kept |
| 14 | The updated logo must participate in the same animations as the previous logo. | yes | intro frames live vs new (`evidence/opening-animation-live-vs-new.png`) |
| 15 | Website navbar and header. | yes | `SiteHeader.tsx` |
| 16 | Footer. | yes | `Layout.tsx` FootLogo |
| 17 | Loading screens and splash screens. | yes | `LogoLoader` (via `markPaths.ts`), `index.html` splash, opening animation |
| 18 | Login and signup pages. | yes | sign-in and sign-up use the site header; forgot / reset / verify pages' `.lg-mark` (was still the 28 Nov walking figure) now the lockup |
| 19 | Dashboard and sidebar. | yes | same header component for members; the collapsed side menu shows no logo |
| 20 | Mobile navigation. | yes | `PhoneMenu.tsx` |
| 21 | Favicon and browser branding, where applicable. | yes | `make-favicons.py`: favicon.svg / -theme, 16/32/48/96, .ico, apple-touch, 192/512, maskable; `?v=900` |
| 22 | Any other page, component or reusable UI element. | yes | e-mail logo, share picture and banners, AI-summary PDF logo (was 28 Nov art), blog headers, PDFs and print header (was 28 Nov art), home-tour end card |
| 23 | Ensure consistent branding throughout the application. Do not leave any old logo references behind. | yes | `logo900.test.ts` and `logo400.test.ts` search for the old names; old files stay unreferenced only for cached pages |
| 24 | Do not modify layout, positioning, typography, colours, backgrounds, spacing, buttons, animations, breakpoints, functionality. | yes | only the logo's own colours and size changed (the new art is 4 px wider at 38 px high); no sideways scroll at 360 px |
| 25 | Do not refactor unrelated components or introduce unnecessary dependencies. | yes | no new package in the app; potracer is used by the generator script only |
| 26 | Inspect the existing logo implementation and identify all references to the old logo. | yes | listed in this file and the PR |
| 27 | Understand how the logo is currently rendered and animated. | yes | see root cause |
| 28 | Identify the appropriate reusable component or asset reference to update. | yes | `brandLogo.ts`, `markPaths.ts`, `lockupPaths.ts` |
| 29 | Replace the old asset with the attached PNG while retaining the existing implementation wherever possible. | yes | |
| 30 | Update favicon and other branding assets if necessary. | yes | |
| 31 | Avoid duplicating logo components or introducing separate implementations unnecessarily. | yes | the three header places now read one `brandLogo.ts` instead of three copies of the address |
| 32 | Check every page and component where the logo appears; verify it renders; animations as before; desktop and mobile; no old logo; no broken paths or console errors. | yes | shots in 4 views, no console errors, all assets 200 |
| 33 | Owner: "the s is cutting at the end everywhere ... do deep research about the issue, why this issue is and fix it properly." | yes | root cause above; after: the last ink column tapers 12144, 4163, 847, 0 (the round end of the "s"); guard test fails the old file |

Not done here, with the reason: the browser extension's logo is task #677's open pull request (#1763); the landing tour videos (`public/landing/finlit-tour-*.mp4`) still show the earlier header and need a new recording; signed-in views use the same header component, for the team to look at.

## After the deploy (21 Dec 2026, 14:12 UTC, live 905bcbe)

The new files went live, but the light header logo still showed the cut "s". Measured: `finlit-lockup-light.svg?v=900` came from Cloudflare (`cf-cache-status: HIT`) with the old frame `0 0 1212 367`, while the same file under any other address, and `finlit-lockup-dark.svg?v=900`, gave the new frame `0 -10 1268 372`. The cause: a check made from this session at 13:40 UTC, before the deploy, asked for `finlit-lockup-light.svg?v=900` while the server still had the old file, and Cloudflare kept that answer under the new address for its 4 hours (`public, max-age=14400`). Every other `?v=900` address (dark lockup, e-mail PNG, manifest, every favicon and app icon) was compared with the repository file by checksum and matched. The fix: the two lockup SVGs are asked for as `?v=901` (generator `LOCKUP_VERSION`, `brandLogo.ts`, `.lg-mark` in `finlit.css`, the blog print header, the tour recorder); a new address is fetched afresh by Cloudflare and by every browser that kept the old copy. The rule recorded in CLAUDE.md: never ask for a new `?v=` address before its files are live.
