/** Writes the sorted column's number on its table (data-sorted="3"), so the stylesheet can tint that column without :has() (styles/finlit-premium.css).
 *  Only a table whose columns line up one to one: no heading cell over two columns in the last heading row, none over two rows. */
export function sortedColumnOf(t: HTMLTableElement): string | null {
  const head = t.tHead; if (!head || !head.rows.length || head.querySelector("th[rowspan]")) return null;
  const cells = [...head.rows[head.rows.length - 1].cells]; if (cells.some((c) => c.tagName === "TH" && c.hasAttribute("colspan"))) return null;
  const i = cells.findIndex((c) => /^(ascending|descending)$/.test(c.getAttribute("aria-sort") ?? ""));
  return i < 0 || i > 15 ? null : String(i + 1);
}
export function installSortedColumns(root: Document = document) {
  if (typeof MutationObserver === "undefined" || typeof requestAnimationFrame === "undefined") return;
  let due = 0;
  const run = () => { due = 0; root.querySelectorAll("table").forEach((t) => { const n = sortedColumnOf(t); if (n == null) { if (t.hasAttribute("data-sorted")) t.removeAttribute("data-sorted"); } else if (t.getAttribute("data-sorted") !== n) t.setAttribute("data-sorted", n); }); };
  const soon = () => { due ||= requestAnimationFrame(run); };
  new MutationObserver((ms) => { if (ms.some((m) => m.type === "attributes" || [...m.addedNodes].some((n) => n.nodeType === 1))) soon(); })
    .observe(root.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ["aria-sort"] });
  soon();
}
