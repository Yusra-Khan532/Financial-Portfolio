// Task #660 (GS-3, GS-8; the 13 Dec v2 UI/UX pack): "Push a history entry when a sheet opens and close the sheet on Back." On a phone the Back button
// (and the back swipe) moved to the previous page while the Menu sheet, the Tools list or the FinLit AI panel was open; now it closes the sheet.
//
//   useBackClose(open, close)
//     open   while true, one entry is added to the browser's history (same address, the router's own state kept, plus a mark)
//     Back   takes that entry off: the sheet closes and the page stays where it was
//     closed another way (its button, Escape, a tap outside) the entry is taken off again with history.back(), so history is as before
//     a link inside the sheet should navigate with `replace`: the new page then takes the sheet's entry, and Back goes to the page before
//
// The back() a close sends arrives later as a popstate of its own. Those are counted here, so that pop never closes a sheet opened in between
// (the Menu's "Ask FinLit AI" closes the Menu and opens the panel in the same moment), and a sheet opened meanwhile adds its entry after it.
import { useEffect, useRef } from "react";

const MARK = "finlitSheet";
let ours = 0;                       // history.back() calls sent by a close and not yet arrived
let popIsOurs = false;              // the popstate being handled now is one of them
const after: (() => void)[] = [];   // entries to add once those have arrived

if (typeof window !== "undefined") {
  // registered before any sheet's listener, so the sheets can tell their own returns apart
  window.addEventListener("popstate", () => {
    popIsOurs = ours > 0;
    if (popIsOurs) { ours--; if (!ours) after.splice(0).forEach((f) => f()); }
  });
}

let seq = 0;
export function useBackClose(open: boolean, close: () => void): void {
  const shut = useRef(close);
  shut.current = close;
  useEffect(() => {
    if (!open || typeof history === "undefined") return;
    const id = ++seq;
    let added = false, popped = false;
    const add = () => { added = true; history.pushState({ ...(history.state ?? {}), [MARK]: id }, ""); };
    if (ours) after.push(add); else add();
    const onPop = () => {
      if (popIsOurs || !added || popped) return;
      if ((history.state as Record<string, unknown> | null)?.[MARK] === id) return;   // a later sheet's entry was taken off, not ours
      popped = true;
      shut.current();
    };
    addEventListener("popstate", onPop);
    return () => {
      removeEventListener("popstate", onPop);
      const i = after.indexOf(add);
      if (i >= 0) { after.splice(i, 1); return; }
      if (added && !popped && (history.state as Record<string, unknown> | null)?.[MARK] === id) { ours++; history.back(); }
    };
  }, [open]);
}
