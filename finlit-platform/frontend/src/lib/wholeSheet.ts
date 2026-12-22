// S6 (task #666): the landing page draws from its own small style sheet; the site's whole sheet waits, switched off, in <link data-css-later>
// (scripts/critical-css.mjs LATER says why and when it is fetched). These two bring it in when the visitor leaves for another page. On every other
// page the whole sheet is there from the start and there is no such link: both do nothing.
type Later = HTMLLinkElement & { ready?: boolean };
const later = () => (typeof document === "undefined" ? null : document.querySelector<Later>("link[data-css-later]"));
const WAIT_MS = 5000;
const landing = typeof location === "undefined" ? "/" : location.pathname;   // the address the page with such a link was opened at

function ask(l: Later): void {
  if (l.getAttribute("href")) return;
  l.addEventListener("load", () => { l.ready = true; });
  l.href = l.dataset.href || "";
}

/** The whole sheet is in (switched on or not): another page's code waits for it, so that page is never drawn without its styles. 5 s at most, and a
 *  sheet that fails holds nothing back. */
export function sheetIn(): Promise<void> {
  const l = later();
  // what opens over the landing page itself (search, FinLit AI) is in its own sheet and waits for nothing
  if (!l || l.ready || l.media === "all" || location.pathname === landing) return Promise.resolve();
  return new Promise((done) => {
    l.addEventListener("load", () => done());
    l.addEventListener("error", () => done());
    setTimeout(done, WAIT_MS);
    ask(l);
  });
}

/** Switch it on. Called as the landing page is taken away, once it is hidden (pages/Home.tsx leaveHome) and before the next page is laid out: the browser then styles the new page once, and never the old
 *  one again (which froze a slow phone for 0.7 to 1 s inside the tap). */
export function sheetOn(): void {
  const l = later();
  if (!l || l.media === "all") return;
  if (l.ready) { l.media = "all"; return; }
  l.addEventListener("load", () => { l.media = "all"; });
  ask(l);
}
