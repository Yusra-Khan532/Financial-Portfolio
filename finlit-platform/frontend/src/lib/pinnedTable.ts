// Task #660 (UI/UX pack of 13 Dec 2026, SW-29 / N-07, P1): "Header row lost on scroll – confirmed on 21 tables. What it should be: header row stays
// visible under the site header while the table is on screen. Fix: shared pinned-header component built from the Advanced screener one."
//
// Why those headers were lost: each table sits in a box that scrolls sideways (overflow: auto), and a sticky header inside such a box sticks to the
// box, never to the page. The Advanced screener solved it with a copy of the header (HeadStrip, task #504); this is that copy made shared:
//   - a table opts in with the attribute `data-pin-head`; usePinnedTables (mounted once in Layout) finds every such table as it appears and goes;
//   - while the table's own header row has scrolled up under the bars stuck at the top (the site header, the phone hub, a page's sticky tool bar)
//     and the table is still on screen, a copy of its <thead> is shown fixed just under the lowest of those bars;
//   - the copy has the real header's column widths and looks (each cell's computed style is copied, so styles written for the table's box still
//     apply), follows the box's sideways scroll, keeps a sticky first column in place, and is clipped to the box;
//   - the real <thead> stays for screen readers, keyboard and sorting; the copy is aria-hidden, takes no focus, and passes a click on to the same
//     control in the real header (sorting keeps working from the copy).
// The copy is made only when it first has to show, so a page that never scrolls past a header (or a test page with no layout) gets no extra nodes.

import { BARS_MOVED } from "./stuckBars";

/** The opt-in attribute on a <table>. */
export const PIN_ATTR = "data-pin-head";
/** The attribute on the copy's box (also used to leave it out when finding the bars). */
export const PIN_COPY = "data-pin-copy";

const CONTROLS = "button, input, a, select";
/** The looks copied from each real header element to its copy (position and size are set separately). */
const LOOKS = ["color", "background-color", "background-image", "font-family", "font-size", "font-weight", "font-style", "font-variant-numeric", "line-height",
  "letter-spacing", "text-transform", "text-align", "text-decoration-line", "vertical-align", "white-space", "padding-top", "padding-right", "padding-bottom",
  "padding-left", "border-top-width", "border-top-style", "border-top-color", "border-right-width", "border-right-style", "border-right-color",
  "border-bottom-width", "border-bottom-style", "border-bottom-color", "border-left-width", "border-left-style", "border-left-color", "box-shadow", "display",
  "opacity", "gap", "align-items", "justify-content", "flex-direction", "flex-wrap", "cursor", "fill", "stroke", "border-radius", "visibility"];

const isStuck = (p: string) => p === "fixed" || p === "sticky";
/** The next frame (a timer where there are no frames, as in a test page). */
export const nextFrame = (cb: () => void): number => (typeof requestAnimationFrame === "function" ? requestAnimationFrame(cb) : (setTimeout(cb, 16) as unknown as number));
export const dropFrame = (h: number) => { if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(h); else clearTimeout(h); };

/** The bottom of what is stuck at the top of the window above x: fixed or sticky bars, outside any table and the copies, that do not hold `t`.
 * Read from what is drawn at the top of the window, so any bar counts (the site header, the phone hub, a page's own tool bar). */
export function barLine(x: number, t: Element): number {
  if (typeof document.elementsFromPoint !== "function") return 0;
  const barAt = (yy: number): HTMLElement | null => {
    for (const hit of document.elementsFromPoint(x, yy)) {
      if (hit.closest(`table, [${PIN_COPY}]`)) continue;            // the table's own cells and the copies are not bars
      let e: HTMLElement | null = hit as HTMLElement;
      while (e && e !== document.body && e !== document.documentElement && !isStuck(getComputedStyle(e).position)) e = e.parentElement;
      return e && e !== document.body && e !== document.documentElement && !e.contains(t) ? e : null;   // only the topmost real thing counts
    }
    return null;
  };
  let y = 0;
  for (let i = 0; i < 6; i++) {
    let bar: HTMLElement | null = null;
    for (const gap of [1, 5, 9, 13]) { bar = barAt(y + gap); if (bar) break; }   // a bar may stick a few pixels below the one above it (the fund page: 8 px)
    if (!bar) break;
    const b = bar.getBoundingClientRect().bottom;
    if (b <= y + 1 || b > window.innerHeight / 2) break;
    y = b;
  }
  return y;
}

/** The part of the table that can be seen across (inside every box that clips it and the window), where it ends (a box with a height limit ends it
 * early), and the top of the nearest box that scrolls up and down around it (a tall box or an enlarged view), below which the copy must sit. */
export function visibleBox(t: HTMLElement): { left: number; right: number; top: number; bottom: number } {
  const r = t.getBoundingClientRect();
  let left = Math.max(r.left, 0), right = Math.min(r.right, document.documentElement.clientWidth || window.innerWidth), top = 0, bottom = r.bottom;
  for (let e = t.parentElement; e && e !== document.body; e = e.parentElement) {
    const cs = getComputedStyle(e);
    if (cs.overflowX !== "visible") { const b = e.getBoundingClientRect(); left = Math.max(left, b.left + e.clientLeft); right = Math.min(right, b.left + e.clientLeft + e.clientWidth); }
    if (cs.overflowY !== "visible") bottom = Math.min(bottom, e.getBoundingClientRect().top + e.clientTop + e.clientHeight);   // a box with a height limit ends the table early
    if ((cs.overflowY === "auto" || cs.overflowY === "scroll") && e.scrollHeight > e.clientHeight + 1) top = Math.max(top, e.getBoundingClientRect().top + e.clientTop);
  }
  return { left, right, top, bottom };
}

/** Whether the copy shows: the real header row has gone up past the line, and enough of the table is still below it to read. */
export function shouldPin(headTop: number, headHeight: number, tableBottom: number, line: number): boolean {
  return headTop < line - 1 && tableBottom - line > headHeight + 24;
}

const zOf = (e: Element | null) => { const z = e ? parseInt(getComputedStyle(e).zIndex, 10) : NaN; return Number.isFinite(z) ? z : null; };

/** Pin one table's header; returns the clean-up. */
export function pinTable(t: HTMLTableElement): () => void {
  let wrap: HTMLDivElement | null = null, copy: HTMLTableElement | null = null, cols: HTMLTableColElement | null = null;
  let raf = 0, stale = true, measure = true, natural: number[] = [], sticky: number[] = [];

  const realThs = () => [...(t.tHead?.querySelectorAll<HTMLTableCellElement>("th, td") ?? [])];
  const copyThs = () => [...(copy?.tHead?.querySelectorAll<HTMLTableCellElement>("th, td") ?? [])];

  // the copy's box: fixed, clipped to the visible part of the table, under the bars
  const make = () => {
    wrap = document.createElement("div");
    wrap.setAttribute(PIN_COPY, "");
    wrap.setAttribute("aria-hidden", "true");
    Object.assign(wrap.style, { position: "fixed", top: "0", left: "0", overflow: "hidden", display: "none", pointerEvents: "auto", contain: "paint" });
    copy = document.createElement("table");
    copy.className = t.className;
    copy.setAttribute("role", "presentation");
    const tcs = getComputedStyle(t);
    Object.assign(copy.style, { tableLayout: "fixed", margin: "0", borderCollapse: tcs.borderCollapse, borderSpacing: tcs.borderSpacing, minWidth: "0", maxWidth: "none" });
    cols = document.createElement("colgroup");
    copy.append(cols);
    wrap.append(copy);
    wrap.addEventListener("click", onClick);
    // Task #715 reopen (14 Dec 2026): the copy lives in the same stacking layer as its table. The site's root (#root) is its own layer (z-index 1,
    // styles/luxe.css) and the header with its menus sits inside it at 40; a copy put straight on <body> at 30 beat the whole root, so it painted over
    // the open "My portfolio" menu on /etfs and /ipo/all. Inside #root, 30 stays under the header and its menus. A table outside #root (a dialog
    // drawn on <body>) keeps its copy on <body>, above that dialog as before.
    (t.closest("#root") ?? document.body).append(wrap);
  };

  // the header copy, made again whenever the real header changes (a sort arrow moves, a column is switched on)
  const copyHead = () => {
    stale = false;
    if (!copy || !t.tHead) return;
    const h = t.tHead.cloneNode(true) as HTMLTableSectionElement;
    h.querySelectorAll<HTMLElement>(CONTROLS).forEach((el) => el.setAttribute("tabindex", "-1"));
    h.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));
    const real = [t.tHead, ...t.tHead.querySelectorAll("*")], mine = [h, ...h.querySelectorAll("*")] as (HTMLElement | SVGElement)[];
    mine.forEach((m, i) => {
      const r = real[i];
      if (!r || !m.style) return;
      const cs = getComputedStyle(r);
      // "important": the copy sits outside the page's wrapper, where a site-wide !important rule (styles/finlit-premium.css centres every th) no longer has
      // its exception for name columns, and would move their labels off their columns (task #849's find: "Company" 100 px to the right on /ipo/all)
      for (const p of LOOKS) m.style.setProperty(p, cs.getPropertyValue(p), "important");
      if (m instanceof HTMLElement && /^(TH|TD)$/.test(m.tagName)) { m.style.position = isStuck(cs.position) ? "relative" : "static"; m.style.transform = "none"; }
    });
    // a tick box shows the real one's state (checked is a property, not copied by cloneNode)
    const ri = [...t.tHead.querySelectorAll("input")], mi = [...h.querySelectorAll("input")];
    mi.forEach((m, i) => { const r = ri[i]; if (r) { m.checked = r.checked; m.indeterminate = r.indeterminate; m.disabled = r.disabled; } });
    // the table's own frame (rules written for its box do not reach the copy): border, padding and cell spacing, so the cells line up
    const tcs = getComputedStyle(t);
    for (const p of ["padding-top", "padding-right", "padding-bottom", "padding-left", "border-top-width", "border-top-style", "border-top-color", "border-right-width",
      "border-right-style", "border-right-color", "border-bottom-width", "border-bottom-style", "border-bottom-color", "border-left-width", "border-left-style",
      "border-left-color", "border-collapse", "border-spacing", "font-size", "font-family", "line-height"]) copy.style.setProperty(p, tcs.getPropertyValue(p));
    copy.tHead?.remove();
    copy.append(h);
    // the box behind the copy is the first solid background from the header up (most header cells are see-through over their card)
    let bg = "";
    for (let e: Element | null = t.tHead; e && !bg; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (/^rgb\(/.test(c) || /^rgba\(.*,\s*1\)$/.test(c)) bg = c; }   // solid only: a tint is drawn over it by the cells
    if (wrap) wrap.style.backgroundColor = bg || getComputedStyle(document.body).backgroundColor;
    // the cells that stay put while the box scrolls sideways (a sticky first column): sticky with a left edge set, not only a top
    sticky = realThs().map((c, i) => { const cs = getComputedStyle(c); return cs.position === "sticky" && cs.left !== "auto" ? i : -1; }).filter((i) => i >= 0);
    widths();
  };

  // widths: one <col> per column, from a row with no merged cells; each header row keeps its own height
  const widths = () => {
    if (!copy || !cols || !t.tHead) return;
    const shown = (c: HTMLTableCellElement) => getComputedStyle(c).display !== "none";
    const rows = [...[...t.tHead.rows].reverse(), ...[...(t.tBodies[0]?.rows ?? [])].slice(0, 5)];
    const most = Math.max(0, ...rows.map((r) => [...r.cells].filter(shown).reduce((n, c) => n + c.colSpan, 0)));
    const row = rows.find((r) => { const cs = [...r.cells].filter(shown); return cs.length === most && cs.every((c) => c.colSpan === 1); });
    if (row) cols.replaceChildren(...[...row.cells].filter(shown).map((c) => { const col = document.createElement("col"); col.style.width = `${c.getBoundingClientRect().width}px`; return col; }));
    copy.style.width = `${t.getBoundingClientRect().width}px`;
    const rh = [...t.tHead.rows], mh = [...(copy.tHead?.rows ?? [])];
    mh.forEach((m, i) => { if (rh[i]) m.style.height = `${rh[i].getBoundingClientRect().height}px`; });
    // where each sticky header cell sits when nothing is scrolled sideways (to keep it in place while the box scrolls)
    measure = true;   // read once the copy is laid out (it may be hidden now)
  };
  const readNatural = () => {
    measure = false;
    if (!copy || !sticky.length) return;
    const mine = copyThs();
    for (const i of sticky) if (mine[i]) mine[i].style.left = "0px";
    const cr = copy.getBoundingClientRect();
    natural = mine.map((c) => c.getBoundingClientRect().left - cr.left);
  };

  const place = () => {
    raf = 0;
    const head = t.tHead;
    if (!head || !t.isConnected || t.offsetParent === null) { if (wrap) wrap.style.display = "none"; return; }
    const r = t.getBoundingClientRect(), hr = head.getBoundingClientRect();
    // under 4 px: a header kept only for screen readers (the rows are shown as cards on a phone)
    if (r.width === 0 || hr.height < 4 || r.bottom <= 0 || r.top >= window.innerHeight) { if (wrap) wrap.style.display = "none"; return; }
    const box = visibleBox(t);
    if (box.right - box.left < 40) { if (wrap) wrap.style.display = "none"; return; }
    const line = Math.max(barLine((box.left + box.right) / 2, t), box.top);
    if (!shouldPin(hr.top, hr.height, box.bottom, line)) { if (wrap) wrap.style.display = "none"; return; }
    if (!wrap) make();
    wrap!.style.display = "block";
    if (stale) copyHead();
    const w = wrap!, c = copy!;
    // above the table's own cells, under the bars (so their menus still open over it); in an enlarged view, above that view
    let z = 30;
    for (let e = t.parentElement; e && e !== document.body; e = e.parentElement) if (getComputedStyle(e).position === "fixed") { z = (zOf(e) ?? 30) + 1; break; }
    Object.assign(w.style, { display: "block", top: `${line}px`, left: `${box.left}px`, width: `${box.right - box.left}px`, height: `${Math.min(hr.height, box.bottom - line)}px`, zIndex: String(z) });
    c.style.transform = `translateX(${r.left - box.left}px)`;
    if (sticky.length) {
      if (measure) readNatural();
      const real = realThs(), mine = copyThs();
      for (const i of sticky) if (real[i] && mine[i]) mine[i].style.left = `${real[i].getBoundingClientRect().left - (r.left + (natural[i] ?? 0))}px`;
    }
  };
  const ask = () => { if (!raf) raf = nextFrame(place); };
  const refit = () => { if (copy) widths(); ask(); };

  // a click on the copy goes to the same control in the real header (sorting, select all)
  function onClick(e: MouseEvent) {
    const el = (e.target as HTMLElement).closest<HTMLElement>(CONTROLS), cell = (e.target as HTMLElement).closest("th, td");
    if (!cell || !t.tHead) return;
    const i = copyThs().indexOf(cell as HTMLTableCellElement), real = realThs()[i];
    const target = el ? real?.querySelectorAll<HTMLElement>(CONTROLS)[[...cell.querySelectorAll(CONTROLS)].indexOf(el)] : real?.querySelector<HTMLElement>(CONTROLS);
    if (!target) return;
    e.preventDefault();
    target.click();
  }

  window.addEventListener("scroll", ask, { passive: true, capture: true });   // the page and any box around the table (sideways too)
  window.addEventListener("resize", refit);
  window.addEventListener(BARS_MOVED, ask);   // the phone's bars slid away or came back after this frame's place() (lib/stuckBars.ts)
  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(refit) : null;
  ro?.observe(t);
  const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(() => { stale = true; ask(); }) : null;
  if (t.tHead) mo?.observe(t.tHead, { subtree: true, childList: true, attributes: true, characterData: true });
  const body = typeof MutationObserver !== "undefined" ? new MutationObserver(refit) : null;   // new rows can change the column widths
  if (t.tBodies[0]) body?.observe(t.tBodies[0], { childList: true });
  const onChange = () => { stale = true; ask(); };
  t.addEventListener("change", onChange);
  const theme = typeof MutationObserver !== "undefined" ? new MutationObserver(onChange) : null;   // light / dark: the copied colours are read again
  theme?.observe(document.documentElement, { attributes: true, attributeFilter: ["class", "data-theme", "style"] });
  ask();
  return () => {
    window.removeEventListener("scroll", ask, { capture: true });
    window.removeEventListener("resize", refit);
    window.removeEventListener(BARS_MOVED, ask);
    ro?.disconnect(); mo?.disconnect(); body?.disconnect(); theme?.disconnect();
    t.removeEventListener("change", onChange);
    if (raf) dropFrame(raf);
    wrap?.removeEventListener("click", onClick);
    wrap?.remove();
  };
}
