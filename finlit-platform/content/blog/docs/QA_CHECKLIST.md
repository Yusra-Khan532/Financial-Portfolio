# QA checklist

Run this on staging before the blog goes live. Test in Chrome, Safari (macOS and iPhone) and Firefox, at 1440, 1024, 768 and 390px wide.

## Layout and visual

- [ ] Logo, page headings, cards, footer columns and the legal line start on the same left edge at every width.
- [ ] No horizontal scroll at 360px (the category chips row may scroll on its own).
- [ ] Every button, input, tab, chip and nav link is 44px tall; secondary controls are 36px.
- [ ] Only the type sizes in `docs/DESIGN_SPEC.md` appear (check with the browser's computed styles).
- [ ] Fonts are Source Serif 4 (headlines) and Inter (everything else), loading from `/assets/fonts/`, with no flash of fallback fonts on a normal connection.
- [ ] The pages match `docs/screenshots/` at all three widths.

## Header and navigation

- [ ] Below 1100px the Menu button opens and closes the panel; Esc closes it and focus returns to the button.
- [ ] "Blog" shows as the current page in the header.
- [ ] The reading progress bar fills as the article scrolls.

## Blog home

- [ ] Each category chip shows only its section; "All Articles" shows every section.
- [ ] "Everything / Articles / Reports & data" filters cards; the count updates.
- [ ] Search filters as you type; an unmatched word shows "Nothing matches that yet", and "Show all articles" resets everything.
- [ ] Filters survive a reload through the URL (`?cat=`, `?type=`, `?q=`).
- [ ] "See all …" opens that category.

## Article

- [ ] Listen free reads the article aloud in Chrome, Edge and Safari; Pause, Resume, the speed button (1×, 1.25×, 1.5×, 0.75×) and Stop work; leaving the page stops the voice.
- [ ] In Firefox without a voice, the error line appears instead.
- [ ] Download PDF downloads `FinLit-<slug>.pdf`.
- [ ] Copy link copies the canonical URL (on phones it opens the share sheet).
- [ ] A− / A+ change paragraph size between 15 and 24px and the choice is remembered.
- [ ] Clicking a highlighted word opens its meaning; Esc, the × button or a click outside closes it; keyboard focus moves in and back.
- [ ] Clicking a word in the sidebar scrolls to it and opens its meaning.
- [ ] Every citation number jumps to the right source; every source link opens in a new tab.
- [ ] The contents list highlights the section in view (desktop); "On this page" opens on tablet and phone.
- [ ] The FAQ rows open and close.
- [ ] "Was this helpful?" swaps to a thank-you line.
- [ ] The Keep reading tabs switch with mouse and with the arrow keys.
- [ ] The newsletter rejects "abc" with an inline message and accepts a real address (once it is wired to your email provider).

## PDF

- [ ] Each PDF is 4 A4 pages with the cover on page 1, the header on pages 2–4 and the footer with "Page X of 4" on every page.
- [ ] No page ends with a heading; no page starts with a stray word or footnote number.
- [ ] Every link works: logo, "Open on FinLit", "Read online", footer link, citation numbers (jump to the sources), each source, both QR codes (scan with a phone) and the tool link.
- [ ] Text is selectable and searchable.

## SEO and sharing

- [ ] Each article has one h1, a unique title under 60 characters and a description under 160.
- [ ] The canonical URL matches the live URL.
- [ ] Google's Rich Results Test finds Article (or Report), BreadcrumbList and FAQPage with no errors.
- [ ] Sharing a link on WhatsApp and LinkedIn shows the right social image and title.
- [ ] `blog/sitemap.xml` is submitted in Search Console; `blog/rss.xml` validates.
- [ ] The PDF view (`pdf.html`) is `noindex`.

## Accessibility

- [ ] Tab order runs top to bottom; every control shows the gold focus ring.
- [ ] "Skip to content" appears on the first Tab and works.
- [ ] VoiceOver or NVDA reads the chips and tabs as selected or not, the pop-over as a dialog, and the newsletter messages.
- [ ] With "reduce motion" on, the page doesn't smooth-scroll and cards don't lift.
- [ ] Lighthouse accessibility score is 95 or more on both page types.

## Content and compliance

- [ ] Every figure matches its cited source as of the date shown.
- [ ] The information-only disclaimer appears on every page and in every PDF.
- [ ] No buy, sell or hold recommendation anywhere.
