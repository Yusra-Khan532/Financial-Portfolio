/** Keeps a jumped-to section in place while the parts above it load (25 Dec 2026: "News & filings" in the section menu stopped about 1,700 px too early, in the
 *  economy section, because that section's figures arrived after the jump and pushed the news down). Looks again for three and a half seconds, waits while the
 *  page is still scrolling, and lets go at the reader's first wheel, touch, key or press. */
let end: (() => void) | null = null;
export function holdOn(id: string, land: number, ms = 3500) {
  end?.();
  const until = performance.now() + ms, evs = ["wheel", "touchstart", "keydown", "mousedown"] as const;
  let last = -1;
  const iv = window.setInterval(() => {
    const el = document.getElementById(id);
    if (!el || performance.now() > until) { stop(); return; }
    const y = window.scrollY, moving = y !== last; last = y;
    if (moving) return;
    const off = el.getBoundingClientRect().top - land;
    if (Math.abs(off) > 6 && y + window.innerHeight < document.documentElement.scrollHeight - 2) window.scrollTo({ top: y + off, behavior: "auto" });
  }, 120);
  const stop = () => { window.clearInterval(iv); evs.forEach((e) => window.removeEventListener(e, stop)); if (end === stop) end = null; };
  evs.forEach((e) => window.addEventListener(e, stop, { passive: true }));
  end = stop;
}
