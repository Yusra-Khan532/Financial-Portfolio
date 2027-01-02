// Task #660 (F5): 915 short notes on the site were title="..." attributes, which only a resting mouse shows. On a touch screen a tap on such an element
// (a figure, a chip, a heading, a cut name) now opens its note in a small box; the next tap, a scroll or Esc closes it. A link, a button or a form control
// keeps its own tap: its note stays with it as before. Nothing here runs with a mouse.
const OWN_TAP = "a,button,input,select,textarea,summary,label,[role=button],[role=tab],[role=link],[role=option],[role=menuitem],[role=slider],[contenteditable]";
const clean = (s: string | null | undefined) => (s ?? "").replace(/\s+/g, " ").trim();

/** The note a tap on `t` opens, or null: no note, the element has a tap of its own, or the note only repeats words already in full view. */
export function noteFor(t: Element | null): { el: HTMLElement; text: string } | null {
  const el = t?.closest<HTMLElement>("[title]");
  if (!el || !t || t.closest(OWN_TAP)) return null;
  const text = clean(el.getAttribute("title"));
  if (!text) return null;
  return text === clean(el.textContent) && el.scrollWidth <= el.clientWidth + 1 && el.scrollHeight <= el.clientHeight + 2 ? null : { el, text };
}

/** Left and top of the box: under the element (above it near the foot of the screen), inside the screen's edges. */
export function place(r: { left: number; top: number; bottom: number; width: number }, box: { w: number; h: number }, vw: number, vh: number): { left: number; top: number } {
  const left = Math.max(8, Math.min(vw - box.w - 8, r.left + r.width / 2 - box.w / 2));
  return { left, top: r.bottom + 8 + box.h > vh - 72 ? Math.max(8, r.top - box.h - 8) : r.bottom + 8 };
}

/** Starts listening; returns the stop. One box for the whole page, read out by a screen reader when it opens. */
export function startTapTitles(): () => void {
  let box: HTMLDivElement | null = null, from: HTMLElement | null = null, touch = false;
  const close = () => { box?.remove(); box = null; from = null; };
  const down = (e: PointerEvent) => { touch = e.pointerType === "touch" || e.pointerType === "pen"; };
  const click = (e: MouseEvent) => {
    const was = from; close();
    if (!touch || e.defaultPrevented) return;
    const n = noteFor(e.target as Element | null);
    if (!n || n.el === was) return;
    from = n.el; box = document.createElement("div"); box.className = "tap-note"; box.setAttribute("role", "status"); box.textContent = n.text;
    document.body.append(box);
    const p = place(n.el.getBoundingClientRect(), { w: box.offsetWidth, h: box.offsetHeight }, document.documentElement.clientWidth, innerHeight);
    box.style.left = `${p.left}px`; box.style.top = `${p.top}px`;
  };
  const key = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
  addEventListener("pointerdown", down, true); addEventListener("click", click); addEventListener("scroll", close, { capture: true, passive: true }); addEventListener("keydown", key);
  return () => { close(); removeEventListener("pointerdown", down, true); removeEventListener("click", click); removeEventListener("scroll", close, { capture: true }); removeEventListener("keydown", key); };
}
