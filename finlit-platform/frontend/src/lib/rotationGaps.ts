// Sector Rotation, developer file 43 (task #449), 03 §1: the same gap between every pair of columns. Each column is as wide as its widest content on one line
// (header included); the room left over is shared as one equal gap between neighbouring columns, up to 128 px, half of it as each cell's left and right
// padding, with 16 px at the table's edges; room left after that goes to the name column. When a table is tight the long sentences and names wrap (names down
// to 210 px on laptops, 150 px on phones) at a gap of 28 px with 8 or more columns and 36 px with fewer; if it still cannot fit, it scrolls sideways at a
// comfortable 24 px gap. The plan is a pure function (tested in rotationGaps.test.ts); installEvenGaps measures each table on the page and applies it, again
// whenever the page's content or width changes. Used only by Sector Rotation (pages/SectorRotation.tsx); its CSS hook is styles/rotation-449.css (r49-gm).

export const EDGE = 16, MAX_GAP = 128, MIN_GAP = 20, SCROLL_GAP = 24;
export type GapPlan = { gap: number; tight: boolean; nameExtra: number; width: number | null };

/** `natural`: each visible column's width on one line, padding excluded; `avail`: the width of the table's box. */
export function planGaps(natural: number[], avail: number, nameIdx = 0, nameMin = 210): GapPlan {
  const n = natural.length, sum = natural.reduce((a, b) => a + b, 0);
  if (n < 2) return { gap: 0, tight: false, nameExtra: 0, width: null };
  const room = avail - 2 * EDGE - sum, even = room / (n - 1);
  if (even >= MIN_GAP) {
    const gap = Math.min(MAX_GAP, Math.floor(even));
    const nameExtra = Math.max(0, Math.floor(room - gap * (n - 1)));
    return { gap, tight: false, nameExtra: nameIdx >= 0 ? nameExtra : 0, width: Math.floor(sum + 2 * EDGE + gap * (n - 1) + nameExtra) };
  }
  // tight: names wrap down to `nameMin`, the gap shrinks from 28 (8+ columns) or 36 towards 20; below 20 the table scrolls at a comfortable 24
  const capped = sum - (nameIdx >= 0 ? Math.max(0, natural[nameIdx] - nameMin) : 0);
  const fit = (avail - 2 * EDGE - capped) / (n - 1);
  if (fit >= MIN_GAP) return { gap: Math.min(n >= 8 ? 28 : 36, Math.floor(fit)), tight: true, nameExtra: 0, width: null };
  return { gap: SCROLL_GAP, tight: true, nameExtra: 0, width: null };
}

const COLS = (t: HTMLTableElement) => { const h = t.tHead?.rows[t.tHead.rows.length - 1]; return h ? [...h.cells] : []; };
const visible = (c: HTMLElement) => getComputedStyle(c).display !== "none";

function clear(t: HTMLTableElement) {
  t.style.removeProperty("width");
  for (const r of t.rows) for (const c of r.cells) { c.style.removeProperty("padding-left"); c.style.removeProperty("padding-right"); c.style.removeProperty("min-width"); }
}

/** Measures one table and applies the plan. A table drawn as phone cards, hidden, or without a header row is left as it is (and cleared). */
export function evenTable(t: HTMLTableElement, phone = false): GapPlan | null {
  clear(t);
  const head = COLS(t), body = t.tBodies[0];
  if (!head.length || !body || !t.offsetParent) return null;
  const first = [...body.rows].find((r) => r.cells.length === head.length);
  if (!first || getComputedStyle(first).display !== "table-row" || getComputedStyle(t.tHead!).display === "none") return null;
  const idx = head.map((_, i) => i).filter((i) => visible(head[i]));
  if (idx.length < 2 || head.some((c) => c.colSpan > 1)) return null;
  // natural widths: the table at max-content with nothing wrapping and no padding
  t.classList.add("r49-gm");
  const natural = idx.map((i) => head[i].getBoundingClientRect().width);
  t.classList.remove("r49-gm");
  const box = t.closest<HTMLElement>(".r49-scroll, .sp-scroll") ?? t.parentElement!;
  const avail = box.clientWidth;
  const nameIdx = Math.max(0, idx.findIndex((i) => first.cells[i]?.querySelector(".rp-name, a:not(.r49-peer)")));
  let plan = planGaps(natural, avail, nameIdx, phone ? 150 : 210);
  const apply = (p: GapPlan) => {
    const half = p.gap / 2;
    for (const r of t.rows) {
      if (r.cells.length !== head.length) continue;                                // group rows span the table
      idx.forEach((i, k) => {
        const c = r.cells[i]; if (!c) return;
        c.style.paddingLeft = `${k === 0 ? EDGE : half}px`; c.style.paddingRight = `${k === idx.length - 1 ? EDGE : half}px`;
        if (p.tight && k === nameIdx) c.style.minWidth = `${phone ? 150 : 210}px`;
      });
    }
    if (!p.tight && p.nameExtra > 0) head[idx[nameIdx]].style.minWidth = `${Math.ceil(natural[nameIdx] + p.nameExtra)}px`;
    t.style.width = p.width != null ? `${p.width}px` : "auto";   // tight: no column grows past its own content, so the gaps stay even
  };
  apply(plan);
  // everything wraps down to its longest word with a gap of at least 20; if it still cannot fit, it scrolls at the comfortable 24
  if (plan.tight && box.scrollWidth > box.clientWidth + 1 && plan.gap > MIN_GAP) { plan = { ...plan, gap: MIN_GAP }; apply(plan); }
  if (plan.tight && box.scrollWidth > box.clientWidth + 1) { plan = { gap: SCROLL_GAP, tight: true, nameExtra: 0, width: null }; apply(plan); }
  return plan;
}

/** Keeps every table under `root` (matching `selector`) on even gaps; returns the function that stops it and clears what it set. */
export function installEvenGaps(root: HTMLElement, selector = "table"): () => void {
  let raf = 0;
  const run = () => { raf = 0; const phone = innerWidth <= 620; root.querySelectorAll<HTMLTableElement>(selector).forEach((t) => evenTable(t, phone)); };
  const ask = () => { if (!raf) raf = requestAnimationFrame(run); };
  const mo = new MutationObserver(ask);
  mo.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden", "aria-selected", "aria-pressed", "aria-expanded"] });
  const ro = typeof ResizeObserver === "function" ? new ResizeObserver(ask) : null;
  ro?.observe(root);
  addEventListener("resize", ask);
  ask();
  return () => { mo.disconnect(); ro?.disconnect(); removeEventListener("resize", ask); if (raf) cancelAnimationFrame(raf); root.querySelectorAll<HTMLTableElement>(selector).forEach(clear); };
}
