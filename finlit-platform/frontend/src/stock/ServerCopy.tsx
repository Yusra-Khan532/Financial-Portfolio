import { useEffect, useRef, useState } from "react";
import type { ServerPage } from "../lib/serverPage";

/** Task #758: the server's own text for this company (lib/serverPage), shown when the live report cannot be: a fresh copy of the kept nodes,
 *  never HTML built from strings. `after` holds it back that many ms (while a stored report is still opening, so a quick load does not flash it). */
export function ServerCopy({ page, after = 0 }: { page: ServerPage; after?: number }) {
  const box = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(after <= 0);
  useEffect(() => {
    if (after <= 0) { setShown(true); return; }
    setShown(false);
    const t = setTimeout(() => setShown(true), after);
    return () => clearTimeout(t);
  }, [after]);
  useEffect(() => {
    const el = box.current; if (!el || !shown) return;
    const copy = page.node.cloneNode(true);
    el.appendChild(copy);
    return () => { if (copy.parentNode === el) el.removeChild(copy); };
  }, [page, shown]);
  return <div ref={box} className="server-copy" data-server-copy="" hidden={!shown} />;
}
