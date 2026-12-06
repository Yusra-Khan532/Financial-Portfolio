// Task #315: "Word of the Day" in the site header: a book icon with a gold dot until today's word is opened. It opens the panel of picture 2
// (WordOfDayPanel), which loads the glossary only when it opens. Free on every plan and for visitors.
// Task #553 (HEADER-SPEC "Word of the Day"): one look on every page: on a computer a 40 x 40 tile with a --line border and a green icon; on a phone a
// 40 x 40 solid green tile; both with the 9 px gold unread dot (2 px ring in the bar colour) at the top-right corner. The header no longer measures its
// row (the words, the compact book and the "More" item of task #315 are gone with the old bar). The phone menu opens the same panel (OPEN_WOD).
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router";
import { usePrefs } from "../lib/prefs";
import { istDate, markWordSeen } from "../lib/wordOfDay";
import "../styles/word-of-day.css";

const Panel = lazy(() => import("./WordOfDayPanel"));
export const OPEN_WOD = "finlit:open-wod";

/** The India date, refreshed each minute, so the dot comes back at midnight IST on a page left open. */
function useIstDate() {
  const [d, setD] = useState(() => istDate());
  useEffect(() => { const t = window.setInterval(() => setD(istDate()), 60_000); return () => clearInterval(t); }, []);
  return d;
}

/** Is today's word still unread? (the gold dot) */
export function useWordFresh(): boolean {
  const p = usePrefs();
  return p.wordSeen !== useIstDate();
}

export function WordOfDayButton({ phone = false }: { phone?: boolean }) {
  const fresh = useWordFresh();
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const loc = useLocation();
  useEffect(() => { setOpen(false); }, [loc.pathname]);
  useEffect(() => { const o = () => { markWordSeen(); setOpen(true); }; addEventListener(OPEN_WOD, o); return () => removeEventListener(OPEN_WOD, o); }, []);
  const close = () => { setOpen(false); btn.current?.focus(); };
  const label = fresh ? "Word of the Day: a new word is waiting" : "Word of the Day";
  return (
    <>
      <button ref={btn} type="button" className={"flh-b flh-tile flh-wod" + (phone ? " is-phone" : "")} aria-label={label} title="Word of the Day"
        aria-haspopup="dialog" aria-expanded={open} onClick={() => { if (open) { close(); return; } markWordSeen(); setOpen(true); }}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 21V5M8 7h7M8 11h5" /></svg>
        {fresh && <i className="flh-dotu" aria-hidden="true" data-testid="wod-dot" />}
      </button>
      {open && <Suspense fallback={null}><Panel anchor={btn} onClose={close} /></Suspense>}
    </>
  );
}
