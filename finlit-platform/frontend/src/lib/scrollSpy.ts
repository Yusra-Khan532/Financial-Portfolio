// Which section a sticky section bar marks as "on screen" (task #398 re-check, 29 Nov 2026).
// The founder saw Reverse valuation's bar mark the section BEFORE the one in view: "Weighted" while the Sensitivity grid filled the screen, "Drivers"
// while the Weighted outcome did. The bar marked the last section whose top had passed under the bar itself, so a section only lit up once its top
// reached the bar, long after it filled the view, and the previous one stayed marked while just its last few pixels showed under the bar.
// Now a section is marked once its top passes a reading line a little below the bar: 30% of the visible height under the bar (at least 24px, at most
// 240px). A button click still lands the section's top just under the bar, which is above the line, so the clicked section is the one marked.

/** The reading line, in viewport pixels from the top: `land` is where a click lands a section's top (header + bar + gap), `vh` the viewport height. */
export function readingLine(land: number, vh: number): number {
  return land + Math.max(24, Math.min(240, (vh - land) * 0.3));
}

/** The section to mark: the last one (in page order) whose top is at or above the reading line; null when none has reached it yet. */
export function activeSection(tops: { id: string; top: number }[], land: number, vh: number): string | null {
  const line = readingLine(land, vh);
  let cur: string | null = null;
  for (const t of tops) if (t.top <= line) cur = t.id;
  return cur;
}
