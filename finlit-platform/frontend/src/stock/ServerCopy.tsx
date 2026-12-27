import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { ServerPage } from "../lib/serverPage";

/** Task #758: the server's own text for this company (lib/serverPage), shown when the live report cannot be: a fresh copy of the kept nodes,
 *  never HTML built from strings. */
export function ServerCopy({ page }: { page: ServerPage }) {
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {   // before the paint: where the text is on screen already (task #666) it never blinks
    const el = box.current; if (!el) return;
    const copy = document.createElement("div");   // the page already has its <main>: a second one inside it would be two "main" landmarks
    for (const a of page.node.attributes) copy.setAttribute(a.name, a.value);
    for (const n of page.node.childNodes) copy.appendChild(n.cloneNode(true));
    el.appendChild(copy);
    return () => { if (copy.parentNode === el) el.removeChild(copy); };
  }, [page]);
  return <div ref={box} className="server-copy" data-server-copy="" />;
}

/** The waiting card with the server's text right under it. `after` holds the text back that many ms (while a stored report is still opening, so a
 *  quick load does not flash it). `card` is told whether the text is on screen: the card then leaves out its empty placeholder boxes, which stood
 *  between the card and the text and filled the first screen (Search Console's live test, 22 Dec 2026). */
export function WaitingWithText({ page, after = 0, card }: { page: ServerPage; after?: number; card: (textShown: boolean) => ReactNode }) {
  const [shown, setShown] = useState(after <= 0);
  useEffect(() => {
    if (after <= 0) { setShown(true); return; }
    setShown(false);
    const t = setTimeout(() => setShown(true), after);
    return () => clearTimeout(t);
  }, [after]);
  return <>{card(shown)}{shown && <ServerCopy page={page} />}</>;
}

/** Task #666: the page opened with the server's text, so the text stays exactly where it is until the page has its data. Nothing is put above it: what the
 *  wait is about is said to screen readers, and shown over the foot of the screen once it lasts (`note` after `after` ms). */
export function TextWhileLoading({ page, note, after = 4000 }: { page: ServerPage; note: ReactNode; after?: number }) {
  const [late, setLate] = useState(after <= 0);
  useEffect(() => { if (after <= 0) { setLate(true); return; } const t = setTimeout(() => setLate(true), after); return () => clearTimeout(t); }, [after]);
  return <><ServerCopy page={page} /><div className={late ? "prep-toast text-late" : "ll-sr"} role="status">{late && <i aria-hidden="true" />}{note}</div></>;
}
