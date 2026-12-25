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
