/** Task #659 (the owner's decision of 18 Dec 2026): screens folded into another keep their old addresses. The two "Uptrend on both views" screens are one,
 *  with a size filter (Large, Mid, Small, Micro): the old Prism views copy (`bothtech`, any size) opens it at all four sizes, and an old "All caps" link
 *  (`chip=all-caps`) is the four sizes too. The server keeps both lists' stored history. */
export const SIZE_CHIPS = ["size-large", "size-mid", "size-small", "size-micro"] as const;
export const MERGED_INTO: Record<string, { to: string; chips: readonly string[] }> = { bothtech: { to: "both-views-positive", chips: SIZE_CHIPS } };
const ALL_CAPS_OF: Record<string, readonly string[]> = { "both-views-positive": SIZE_CHIPS };

/** The address an old screen address now means, or null when it is current. */
export function mergedAddress(params: URLSearchParams): URLSearchParams | null {
  const id = params.get("preset");
  if (!id) return null;
  const m = MERGED_INTO[id];
  const chips = params.getAll("chip");
  if (m) {
    const n = new URLSearchParams(params);
    n.set("preset", m.to);
    n.delete("chip");
    m.chips.forEach((c) => n.append("chip", c));
    return n;
  }
  const four = ALL_CAPS_OF[id];
  if (four && chips.includes("all-caps")) {
    const n = new URLSearchParams(params);
    n.delete("chip");
    [...new Set([...chips.filter((c) => c !== "all-caps"), ...four])].forEach((c) => n.append("chip", c));
    return n;
  }
  return null;
}
