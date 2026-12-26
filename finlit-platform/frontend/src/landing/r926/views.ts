// Task #926: which of the three views an address of the landing page opens. They are one page (the pack's), told apart by the part after "#":
// /#pricing (and the parts of it) is the plans view, /#compare-hub the Compare page, everything else the landing page.
export type View = "home" | "pricing" | "cmp";
const PRICING = ["pricing", "begin", "compare", "business"];
export function viewOf(hash: string): { view: View; id: string } {
  let id = hash.replace(/^#/, "");
  try { id = decodeURIComponent(id); } catch { /* a broken address: the landing page */ }
  if (id === "compare-hub") return { view: "cmp", id: "" };
  if (id === "pricing") return { view: "pricing", id: "" };
  return { view: PRICING.includes(id) ? "pricing" : "home", id: id === "home" ? "" : id };
}

/** The address inside the site that a click on one of the page's plain links asks for; null for any other click (another button, a modifier key, a link to
 *  a new tab, one already handled). The same rule as landing/golive.js, for the moments before that script runs: until then a quick tap on "See a sample
 *  company report" or "Start free" loaded the whole site again (task #666). */
export function siteLink(e: MouseEvent): string | null {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return null;
  const a = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>('.hh a[href^="/"]') : null;
  return !a || a.target || a.dataset.notify != null ? null : a.getAttribute("href");
}
