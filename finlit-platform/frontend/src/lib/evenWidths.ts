// Task #725 (company report pack of 14 Dec 2026): labels in one list made one width, the widest one's, so their edges line up (change 34, the
// shareholding change labels; change 31, the Prism labels in the peers table). The widths are measured in the page; an empty list does nothing.
export function evenWidths(els: Iterable<HTMLElement>): number {
  const bs = Array.from(els);
  bs.forEach((b) => b.style.removeProperty("min-width"));
  const w = Math.ceil(Math.max(0, ...bs.map((b) => b.getBoundingClientRect().width)));
  if (w > 0 && bs.length > 1) bs.forEach((b) => b.style.setProperty("min-width", w + "px"));
  return w;
}
