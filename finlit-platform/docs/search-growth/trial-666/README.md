# Lab trial, never merge: home shows its first view at once (task #666, 26 Dec 2026)

The server's page for `/` carries the first view (header, headline, buttons, picture, bottom bar) with its own small style, in place of the logo screen.
The app takes over in the same spot. Measured on local production builds only; nothing of this is on the site.

- `home-first-view-before.png`, `home-first-view-after.png`: a slow phone's first visit from 0.25 to 5 s, today and in the trial.
- `make-first-view.mjs`: makes `dist/home.html` and the trial's `theme-init` from a finished build served locally (`node make-first-view.mjs <port> <dist>`).
- `src/lib/splash.tsx`, `src/lib/auth.tsx`: the hand-over, and the mark that a member uses this device.

| Medians, today / trial | Phone, slow, first visit | Desktop, first visit |
|---|---|---|
| Main picture | 3.06 / 1.46 s | 0.64 / 0.31 s |
| Headline visible | 3.86 / 0.42 s | 2.57 / 0.11 s |

Not solved in the trial: the page does not scroll before the app is ready, text typed in that time is lost, each member's device shows the visitor's view
once, the picture's frame is black at first, and the headline changes from a substitute font.

## Second try: the real page, scrollable at once (26 Dec 2026)

The server's page carries the landing page's own markup in the normal flow, and the app moves those same elements into its own frame (5 to 8 ms)
instead of drawing them again. `make-full-page.mjs` makes this version; `Landing926.tsx` and `keepPlace.ts` hold the app's side.

| Medians, today / second try (local builds) | Phone, slow, 20 loads each | Desktop, 12 loads each |
|---|---|---|
| Main picture | 3.05 / 1.42 s | 0.63 / 0.28 s |
| Headline visible | 3.84 / 0.41 s | 2.57 / 0.11 s |
| App ready | 3.72 / 3.32 s | 2.47 / 0.63 s |
| Main thread blocked | 0.57 / 0.58 s | about 0 / about 0 |
| Worst layout shift | 0.007 / 0.012 | 0.005 / 0.005 |
| Home page file, compressed | 2.2 / 44 KB | same |

First taps on the slow phone, from opening the page to the answer (3 each): Screener 5.2 / 3.9 s, search 3.7 / 3.4 s.
Scrolling works from the first view (the part below arrives with the style sheets at about 2.5 s) and carries on through the takeover, on phone and desktop.
No page errors, no warnings, one drawing. Reload, `/#pricing`, scripts off and a failed main script behave.

Open: the picture changes once in the light theme; on the slow phone text below the hero moves 16 px at the takeover; the footer comes only with the app;
the raw page has two H1s and the hidden search text beside the real text; a member's device shows the visitor's view on its first visit;
text typed before the app is ready is still lost.

## Text before the style sheet (27 Dec 2026)

`make-text-before-sheet.mjs` makes a lab copy of a finished build whose page carries a small style of its own (about 10 KB, 1.5 KB compressed) above the text and asks for the big style sheet below it. Its figures and the plan are on workspace task #666.
