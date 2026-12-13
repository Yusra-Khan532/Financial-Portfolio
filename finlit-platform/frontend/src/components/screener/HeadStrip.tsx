// Task #504 (developer file 45, S1): the Advanced screener's column names come down with the page AND with the enlarged view.
// The table box scrolls sideways, so a header inside it can only be sticky to that box, never to the page. A copy of the header sits in its own strip
// right before the box (HScroll's `head` slot, so it moves into the enlarged view with the table): the strip is position: sticky (CSS, so up and down
// cannot lag), lies exactly over the real header (margin-bottom = minus its own height, so at rest nothing moves), takes the table's column widths and
// follows its sideways scroll. The real <thead> stays for screen readers, keyboard and sorting; the copy is aria-hidden, takes no focus and passes a
// click on to the same control in the real header. This replaces the old pin, which moved <thead> with a transform and only followed the page's scroll
// (in the enlarged view it sat 350 px down, then scrolled out of sight).
import { useEffect, useRef, type RefObject } from "react";

const CONTROLS = "button, input, a, select";

export function HeadStrip({ table, bar = ".sx-stick" }: { table: RefObject<HTMLTableElement | null>; /** the sticky filter bar it pins under, in the page */ bar?: string }) {
  const strip = useRef<HTMLDivElement>(null), copy = useRef<HTMLTableElement>(null);
  useEffect(() => {
    const t = table.current, s = strip.current, c = copy.current;
    if (!t || !s || !c || !t.tHead) return;
    const box = t.closest<HTMLElement>(".tw");
    const cols = document.createElement("colgroup");
    c.replaceChildren(cols);
    let raf = 0;
    // 1. the header copy: made again whenever the real header changes (the sort arrow moves, a column set is switched on)
    const copyHead = () => {
      const h = t.tHead!.cloneNode(true) as HTMLTableSectionElement;
      h.querySelectorAll<HTMLElement>(CONTROLS).forEach((el) => el.setAttribute("tabindex", "-1"));
      h.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));
      c.tHead?.remove(); c.append(h);
      syncBoxes();
    };
    // a copied tick box shows the real one's state (checked is a property, not copied by cloneNode)
    const syncBoxes = () => {
      const real = [...t.tHead!.querySelectorAll<HTMLInputElement>("input")], mine = [...(c.tHead?.querySelectorAll<HTMLInputElement>("input") ?? [])];
      mine.forEach((m, i) => { const r = real[i]; if (r) { m.checked = r.checked; m.indeterminate = r.indeterminate; m.disabled = r.disabled; } });
    };
    // 2. widths: one <col> per visible column of the first body row; the strip's own height lets it lie over the real header
    const widths = () => {
      raf = 0;
      const row = t.tBodies[0]?.rows[0];
      if (row) cols.replaceChildren(...[...row.cells].filter((x) => getComputedStyle(x).display !== "none").map((x) => { const col = document.createElement("col"); col.style.width = `${x.getBoundingClientRect().width}px`; return col; }));
      c.style.width = `${t.getBoundingClientRect().width}px`;
      s.style.setProperty("--sxp-h", `${s.offsetHeight}px`);
      if (box) s.scrollLeft = box.scrollLeft;
    };
    // 3. in the page it pins right under the filter bar (which wraps on narrower screens); the enlarged view pins it at its own top (CSS)
    const top = () => {
      const b = document.querySelector<HTMLElement>(bar);
      if (!b) return;
      const cs = getComputedStyle(b);
      s.style.setProperty("--sxp-top", `${(cs.position === "sticky" ? parseFloat(cs.top) || 0 : 0) + b.offsetHeight}px`);
    };
    const ask = () => { if (!raf) raf = requestAnimationFrame(widths); };
    // 4. sideways: the copy follows the table
    const onScroll = () => { if (box) s.scrollLeft = box.scrollLeft; };
    box?.addEventListener("scroll", onScroll, { passive: true });
    // 5. a click on the copy goes to the same control in the real header (sorting, select all)
    const onClick = (e: MouseEvent) => {
      const el = (e.target as HTMLElement).closest<HTMLElement>(CONTROLS);
      const th = (e.target as HTMLElement).closest("th");
      if (!th || !c.tHead) return;
      const ths = [...c.tHead.querySelectorAll("th")], i = ths.indexOf(th as HTMLTableCellElement);
      const realTh = t.tHead!.querySelectorAll("th")[i];
      const target = el ? realTh?.querySelectorAll<HTMLElement>(CONTROLS)[[...th.querySelectorAll(CONTROLS)].indexOf(el)] : realTh?.querySelector<HTMLElement>("button");
      if (!target) return;
      e.preventDefault();
      target.click();
      requestAnimationFrame(syncBoxes);
    };
    s.addEventListener("click", onClick);
    const onChange = () => syncBoxes();
    t.addEventListener("change", onChange);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => { ask(); top(); }) : null;
    ro?.observe(t); if (t.tHead) ro?.observe(t.tHead);
    const b = document.querySelector<HTMLElement>(bar); if (b) ro?.observe(b);
    const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(() => { copyHead(); ask(); }) : null;
    mo?.observe(t.tHead, { subtree: true, childList: true, attributes: true, characterData: true });
    const body = typeof MutationObserver !== "undefined" ? new MutationObserver(ask) : null;   // a new page of rows can change the column widths
    if (t.tBodies[0]) body?.observe(t.tBodies[0], { childList: true });
    copyHead(); widths(); top();
    return () => { ro?.disconnect(); mo?.disconnect(); body?.disconnect(); box?.removeEventListener("scroll", onScroll); s.removeEventListener("click", onClick); t.removeEventListener("change", onChange); if (raf) cancelAnimationFrame(raf); };
  }, [table, bar]);
  return <div className="sxp-head" aria-hidden="true" data-bar-keep="" ref={strip}><table className="scr-t ss-t sx-t sxp-head-t" role="presentation" ref={copy} /></div>;   // task #660 (SW-33): data-bar-keep, the column names stay when the tool bars slide away
}
