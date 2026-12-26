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
