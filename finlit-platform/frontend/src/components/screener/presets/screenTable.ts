// Task #504 (developer file 45, S15, js/screen-table.js): depth cues for an open screen's table box, in the page and in Expand table.
//   is-x       scrolled sideways (the frozen edge casts a shadow)
//   is-y       scrolled down inside the box (the header casts a shadow)
//   is-more-r  more columns to the right (a soft right edge)
//   --psx-fz   the width of the frozen columns, so a group's name rides along beside them (.psx3-gl)
//   .psx3-hw   on a column heading longer than 176 px (112 px in a screen's slim table, S19): it wraps to two balanced lines instead of widening its column
// The box's table can arrive after the box (the full table loads in Expand table), so a change of the box's children is watched too.
// The classes and --psx-fz go on `mark` (the box itself, or a wrapper React never re-renders): HScroll writes its box's className on every scroll.
import { useEffect, type RefObject } from "react";

const HEAD_MAX = 176, HEAD_MAX_ONE = 112;   // S19: the slim table (.psx3-one) wraps a long heading sooner, so a screen's Table fits 1440 px

export function attachScreenTable(box: HTMLElement | null, mark: HTMLElement | null = box): () => void {
  if (!box || !mark) return () => {};
  const frozenWidth = () => {
    const row = box.querySelector("tbody tr") as HTMLTableRowElement | null;
    if (!row) return 0;
    let w = 0;
    for (const td of Array.from(row.cells)) { if (!td.classList.contains("psx3-stk")) break; w += td.getBoundingClientRect().width; }
    return Math.round(w);
  };
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = box.scrollWidth - box.clientWidth;
    mark.classList.toggle("is-x", box.scrollLeft > 1);
    mark.classList.toggle("is-y", box.scrollTop > 1);
    mark.classList.toggle("is-more-r", max > 1 && box.scrollLeft < max - 1);
  };
  const onScroll = () => { if (!raf) raf = requestAnimationFrame(update); };
  const markLongHeadings = () => {
    const max = box.querySelector("table.psx3-one") ? HEAD_MAX_ONE : HEAD_MAX;
    box.querySelectorAll<HTMLElement>("thead tr.psx3-c th button").forEach((b) => { if (!b.classList.contains("psx3-hw") && b.scrollWidth > max) b.classList.add("psx3-hw"); });
  };
  const measure = () => { markLongHeadings(); mark.style.setProperty("--psx-fz", frozenWidth() + "px"); update(); };
  box.addEventListener("scroll", onScroll, { passive: true });
  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(measure) : null;
  let table: Element | null = null;
  const watchTable = () => {
    const t = box.querySelector("table");
    if (t !== table) { if (table) ro?.unobserve(table); table = t; if (t) ro?.observe(t); }
    measure();
  };
  ro?.observe(box);
  const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(watchTable) : null;
  mo?.observe(box, { childList: true });
  watchTable();
  return () => { box.removeEventListener("scroll", onScroll); ro?.disconnect(); mo?.disconnect(); if (raf) cancelAnimationFrame(raf); };
}

/** Attaches the cues to the box `pick` finds under `wrap` (the HScroll box, or the Expand table body); the classes go on `wrap`. */
export function useScreenTable(wrap: RefObject<HTMLElement | null>, pick: string, on = true) {
  useEffect(() => {
    if (!on) return;
    const el = wrap.current;
    const box = el?.matches(pick) ? el : (el?.querySelector(pick) as HTMLElement | null) ?? null;
    return attachScreenTable(box, el ?? null);
  }, [wrap, pick, on]);
}
