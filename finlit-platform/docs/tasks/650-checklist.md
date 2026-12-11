# Task #650: Global Desk Part 21, terminal layout, Hindi and phone polish

Part 21 of docs/WORLD.md. Decisions D125-D132. Migration 232 (`world_i18n`), one route (`GET /api/world/i18n`), no job, no new page.
Tests: `backend/tests/test_world_i18n_650.py` (7, new) and `frontend/src/pages/worldWorkspace650.test.tsx` (10, new), plus the suites below.

Shots are in `docs/tasks/650-shots/`. They come from this branch's production build (`vite build`, `vite preview`) with a local API on the
task's own database (the driver library, the desk's status and the Hindi table). Stories, markets, the calendar, tone, sector heat and the
brief are sample figures, every one marked "(sample)" or "Sample". The `compact-gold` shots answer sector heat and the brief as for a Gold
member. Every view was checked for sideways page scroll (none) and page errors (none).

## Step 0: the task, word for word, as numbered points

| # | Point | Where | Evidence |
|---|---|---|---|
| 1 | "Desktop workspace on /world: feed, reading pane, markets strip, calendar rail, sector heat mini-panel, tone sparkline, reusing components/world/*" | `Workspace.tsx`, `WorkspacePanels.tsx`, `WorldDesk.tsx` | `world-desktop-*.jpg`; test "layout and gates" |
| 2 | "Resizable panels, sizes in localStorage inside try/catch" | `Splitter`, `useSizes` | test "splitter keys, reset and a store that throws" |
| 3 | "Density toggle (comfortable/compact)" | `WorkspaceBar`, `.wsx-compact` | `world-desktop-*-compact-gold.jpg`; test "density kept" |
| 4 | "`?` keyboard-shortcut help: j/k, o or Enter, /, g then m/c/d/b; no conflicts; ignored while typing" | `lib/worldDesk.ts`, `KeysDialog` | `world-desktop-*-keys.jpg`; tests "keys", "/ not reaching the site search", "ignored while typing" |
| 5 | "Dark mode first-class" | ui tokens only, the theme switch in the bar | every `-dark` shot |
| 6 | "Phone (<=768px): World hub with bottom tabs Desk, Markets, Calendar, Drivers, Brief" | `HubTabs`, `?panel=` | `world-phone-*.jpg`; test "phone hub tabs" |
| 7 | "No squeezed two-column grids" | `world-workspace.css` phone block | test "no two-column phone grid" |
| 8 | "The tab bar must not cover content or the site's own bottom elements" | sticky above `--ui-bar-h`, ends with the hub; the Tools button moved up | `world-phone-*-end.jpg`, `world-phone-*.jpg` |
| 9 | "Hindi toggle for FinLit-written text: driver names and descriptions, impact-card templates, desk labels" | `lib/worldI18n.ts`, `ImpactCard.tsx` | `*-hindi.jpg`, `world-phone-*-drivers-hindi.jpg`; test "Hindi and its fallback" |
| 10 | "Translation table: migration, backend lookup, fallback to English" | `232_world_i18n.sql`, `world/i18n.py` | backend tests "seed covers every key", "fallback", "route" |
| 11 | "Hindi for the fixed templates and labels seeded by hand" | 187 rows in migration 232 | backend test "no advice, numbers and codes kept" |
| 12 | "Machine-translated headlines optional" | not built (D132) | - |
| 13 | "Never translate source names or numbers" | headlines, outlets, figures untouched | tests in both files |
| 14 | "All plans see the layout; each panel keeps its own gate; do not widen any gate; world_* flags unchanged" | each panel calls its own hook | test "layout and gates"; no flag file touched |
| 15 | "Screenshots desktop 1280 and phone 390, light and dark" | `650-shots/` | 18 shots |
| 16 | "Low-end phone budget: JS for /world on a phone with 4x CPU throttling" | `WhenVisible`, lazy `WorkspacePanels` | numbers in the PR |
| 17 | "Lazy-load panels that are not visible" | IntersectionObserver, 200 px margin; phone tabs load on open | test "lazy mount" |
| 18 | "Decisions D125 onwards, row 21 Done, the Part 21 section" | docs/WORLD.md | this PR |
