// Task #660 (SW-29 / N-07): mounted once in Layout. Every <table data-pin-head> on the page gets its header row pinned under the bars stuck at the top
// while the table is on screen (see lib/pinnedTable.ts); tables are picked up as they appear and let go as they leave.
import { useEffect } from "react";
import { PIN_ATTR, dropFrame, nextFrame, pinTable } from "../lib/pinnedTable";
import "../styles/pinned660.css";

export function PinnedTables() {
  useEffect(() => {
    if (typeof MutationObserver === "undefined") return;
    const live = new Map<HTMLTableElement, () => void>();
    let raf = 0;
    const scan = () => {
      raf = 0;
      for (const [t, stop] of live) if (!t.isConnected || !t.hasAttribute(PIN_ATTR) || !t.tHead) { stop(); live.delete(t); }
      document.querySelectorAll<HTMLTableElement>(`table[${PIN_ATTR}]`).forEach((t) => { if (!live.has(t) && t.tHead) live.set(t, pinTable(t)); });
    };
    const mo = new MutationObserver(() => { if (!raf) raf = nextFrame(scan); });
    mo.observe(document.body, { childList: true, subtree: true });
    scan();
    return () => { mo.disconnect(); if (raf) dropFrame(raf); live.forEach((stop) => stop()); live.clear(); };
  }, []);
  return null;
}
