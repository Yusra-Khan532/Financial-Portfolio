// Task #714 (the pack's components/CallModal.jsx): the centred call window, deck on the left and the call brief on the right.
// Keyboard: Esc closes, ← → move between the calls shown on the page, Tab stays inside, focus starts on Close and returns to the card on close; the page
// behind does not scroll. Drawn into <body> (with the page's .cdw class, so its colours follow) to sit above the site's header.
// Real data only: the deck opens in place from FinLit's own copy of the PDF (the exchange's archive refuses to be shown inside another site), the
// NSE letter is the company's own, "Follow" is the site's watchlist (the plan's limits as on the company report), Company report and News sentiments
// are the site's pages, and the other calls are the server's own for that symbol.
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { fileUrl, type CallList } from "../lib/concalls";
import { Icon, ExtMark } from "../lib/icons";
import { TIER, useUIMaybe } from "../lib/ui";
import { watch as wl, useWatchlist } from "../lib/watchlist";
import { PLAN_FOR_WATCHLIST } from "../lib/planGates";
import { limitsFor } from "../lib/auth";
import { CALL_TYPES } from "./content";
import { dayLong, dayShort, filedOn, initials, toDeckCall, type DeckCall } from "./calls";
import { Tile, TypeBadge } from "./parts";
import { AiSummaryBox } from "./AiSummary";

/** The company's other calls, from the server (search by its symbol, then the exact symbol kept). */
function useOtherCalls(symbol: string) {
  return useQuery<CallList>({
    queryKey: ["concalls-other", symbol],
    queryFn: () => apiGet<CallList>(`/api/concalls?${new URLSearchParams({ scope: "all", tab: "latest", limit: "30", offset: "0", q: symbol })}`),
    staleTime: 300_000, retry: 1,
  });
}

function useNarrow(px = 640) {
  const q = `(max-width: ${px}px)`;
  const [n, setN] = useState(() => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(q).matches);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(q);
    const on = () => setN(m.matches);
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, [q]);
  return n;
}

/** Follow = the site's watchlist, with the plan's gate and limit as on the company report (stock/useReportHeader). */
function Follow({ c }: { c: DeckCall }) {
  const ui = useUIMaybe();
  useWatchlist();
  const on = wl.has(c.symbol);
  const toggle = () => {
    if (ui && !ui.has(PLAN_FOR_WATCHLIST)) { ui.upgrade(PLAN_FOR_WATCHLIST, `Watchlist and portfolio tracking come with the ${TIER[PLAN_FOR_WATCHLIST].n} plan.`); return; }
    if (!on) {
      if (ui && !ui.has("gold") && wl.total() >= limitsFor("silver").watchlist_symbols) { ui.upgrade("gold", `Your plan keeps up to ${limitsFor("silver").watchlist_symbols} stocks in watchlists.`); return; }
      wl.add(c.symbol);
    } else wl.remove(c.symbol);
    ui?.toast(on ? `${c.symbol} removed from your watchlist.` : `${c.symbol} added to your watchlist.`);
  };
  return (
    <button type="button" className="cdw-btn cdw-btn--sm" aria-pressed={on} onClick={toggle} title={on ? `${c.symbol} is on your watchlist` : `Add ${c.symbol} to your watchlist`}>
      {on ? "★ Following" : "☆ Follow"}
    </button>
  );
}

function Brief({ c, onOpenOther }: { c: DeckCall; onOpenOther: (c: DeckCall) => void }) {
  const t = CALL_TYPES[c.type];
  const narrow = useNarrow();
  const [deck, setDeck] = useState(false);
  const others = useOtherCalls(c.symbol);
  const more = useMemo(() => (others.data?.items ?? []).filter((x) => x.symbol === c.symbol && x.id !== c.id).map(toDeckCall), [others.data, c.symbol, c.id]);
  const when = dayLong(c.date) + (c.time ? ` · ${c.time} IST` : "");
  const letterDesc = c.letterKind === "schedule" ? "The company’s letter to NSE announcing the call" : c.letterKind === "recording" ? "The company’s letter to NSE about the call’s recording"
    : "No letter about this call is in the filings FinLit read.";
  return (
    <div className="cdw-modal__grid">
      <div className="cdw-modal__deck">
        {deck && c.deckUrl ? (
          <iframe className="cdw-frame" src={fileUrl(c.deckUrl)} title={`Investor presentation of ${c.company}`} loading="lazy" />
        ) : (
          <div className={`cdw-cover cdw-cover--${t.key}`}>
            <span className="cdw-cover__bar" />
            <span className="cdw-slide__type cdw-cover__type">{t.label} · {c.quarter || "Quarter not stated"}</span>
            <span>
              <span className="cdw-cover__name">{c.company}</span>
              <span className="cdw-cover__cap">{c.hasDeck ? "Investor presentation filed with NSE" : "No presentation filed"}</span>
            </span>
          </div>
        )}
        {c.hasDeck && c.deckUrl
          ? narrow
            ? <a className="cdw-btn cdw-btn--primary" href={c.deckUrl} target="_blank" rel="noopener noreferrer">Open investor presentation<ExtMark /></a>
            : <button type="button" className="cdw-btn cdw-btn--primary" aria-expanded={deck} onClick={() => setDeck(!deck)}>{deck ? "Show the cover again" : "Open investor presentation"}</button>
          : <div className="cdw-nodeck">No deck filed for this call yet.<span className="cdw-nodeck__why">{c.deckWhy}</span></div>}
        {deck && c.deckUrl ? <p className="cdw-src">The investor presentation filed {filedOn(c.deckFiled)} · <a className="cdw-ext" href={c.deckUrl} target="_blank" rel="noopener noreferrer">Open the PDF<ExtMark /></a></p> : null}
        {c.intimationUrl
          ? <a className="cdw-btn" href={c.intimationUrl} target="_blank" rel="noopener noreferrer">Open NSE intimation letter<ExtMark /></a>
          : <button type="button" className="cdw-btn" disabled aria-disabled="true" title={letterDesc}>Open NSE intimation letter</button>}
      </div>

      <div className="cdw-modal__brief">
        <div className="cdw-brief__head">
          <Tile>{initials(c.company)}</Tile>
          <div className="cdw-brief__id">
            <h2 id="cdw-modal-title" className="cdw-brief__title">{c.company}</h2>
            <div className="cdw-meta cdw-num">{c.symbol}{c.mine ? ` · In your ${c.mine}` : ""}</div>
          </div>
          <Follow c={c} />
        </div>
        <div className="cdw-row"><TypeBadge type={c.type} />{c.quarter && <span className="cdw-tag">{c.quarter}</span>}{c.upcoming && <span className="cdw-tag">Upcoming</span>}</div>
        <div className="cdw-facts">
          <div className="cdw-fact">
            <div className="cdw-lbl">When</div>
            <div className="cdw-fact__val cdw-num">{when}</div>
            <div className="cdw-fact__sub">{c.time ? "Time as stated in the company’s letter (IST)." : "The company’s letter does not state a time."}</div>
          </div>
          <div className="cdw-fact">
            <div className="cdw-lbl">Call type</div>
            <div className="cdw-fact__val">{t.label}</div>
            <div className="cdw-fact__sub">{t.desc}</div>
          </div>
        </div>
        {c.note && <div className="cdw-note" role="note">{c.note}</div>}

        <div>
          <div className="cdw-lbl cdw-lbl--gap">What’s filed for this call</div>
          <div className="cdw-files">
            <div className="cdw-file">
              <Tile><Icon name="monitor" size={16} /></Tile>
              <div className="cdw-file__id"><div className="cdw-file__t">Investor presentation</div>
                <div className="cdw-file__d">{c.hasDeck ? `Filed with NSE${c.deckFiled ? ` ${filedOn(c.deckFiled)}` : ""} · PDF${c.deckPages ? `, ${c.deckPages} pages` : ""}` : c.deckWhy}</div></div>
              {c.hasDeck && c.deckUrl ? <a className="cdw-btn cdw-btn--sm" href={c.deckUrl} target="_blank" rel="noopener noreferrer">Open deck<ExtMark /></a> : null}
            </div>
            <div className="cdw-file">
              <Tile><Icon name="notes" size={16} /></Tile>
              <div className="cdw-file__id"><div className="cdw-file__t">Exchange intimation</div>
                <div className="cdw-file__d">{letterDesc}{c.letterFiled ? ` · filed ${filedOn(c.letterFiled)}` : ""}</div></div>
              {c.intimationUrl ? <a className="cdw-btn cdw-btn--sm" href={c.intimationUrl} target="_blank" rel="noopener noreferrer">Open letter<ExtMark /></a> : null}
            </div>
          </div>
        </div>

        <AiSummaryBox c={c} />

        {more.length > 0 && (
          <div>
            <div className="cdw-lbl cdw-lbl--gap">Other calls from {c.symbol}</div>
            {more.map((o) => (
              <button key={o.id} type="button" className="cdw-btn cdw-other" onClick={() => onOpenOther(o)}>
                <span>{dayShort(o.date)} · {CALL_TYPES[o.type].label}</span><span>Open →</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export function CallWindow({ call: c, position, total, onPrev, onNext, onClose, onOpenOther }: {
  call: DeckCall; position: number; total: number; onPrev: () => void; onNext: () => void; onClose: () => void; onOpenOther: (c: DeckCall) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    ref.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => { document.body.style.overflow = prev; };
  }, []);
  // a new call (← →, or another call of the company) starts at the top of the window
  useEffect(() => { if (ref.current) ref.current.scrollTop = 0; }, [c.id]);

  const onKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const tag = (e.target as HTMLElement).tagName;
    const typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
    if (e.key === "Escape") { e.stopPropagation(); onClose(); }
    else if (e.key === "ArrowLeft" && !typing) { e.preventDefault(); onPrev(); }
    else if (e.key === "ArrowRight" && !typing) { e.preventDefault(); onNext(); }
    else if (e.key === "Tab" && ref.current) {
      const f = [...ref.current.querySelectorAll<HTMLElement>("button:not(:disabled), [href], input, textarea, select, iframe")];
      if (!f.length) return;
      const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  };

  return createPortal(
    <div className="cdw cdw-layer">
      <button type="button" className="cdw-overlay" aria-label="Close call" tabIndex={-1} onClick={onClose} />
      <div ref={ref} className="cdw-modal" role="dialog" aria-modal="true" aria-labelledby="cdw-modal-title" onKeyDown={onKeyDown}>
        <div className="cdw-modal__bar">
          <span className="cdw-lbl">Call · <span className="cdw-num">{position} of {total}</span></span>
          <button type="button" className="cdw-ic cdw-ic--sm" aria-label="Previous call" onClick={onPrev} disabled={position <= 1}><Icon name="chevronLeft" size={16} /></button>
          <button type="button" className="cdw-ic cdw-ic--sm" aria-label="Next call" onClick={onNext} disabled={position >= total}><Icon name="chevronRight" size={16} /></button>
          <button type="button" className="cdw-ic cdw-ic--sm" aria-label="Close" onClick={onClose} data-autofocus><Icon name="close" size={16} /></button>
        </div>
        <Brief key={c.id} c={c} onOpenOther={onOpenOther} />
        <div className="cdw-modal__foot">
          <Link className="cdw-btn cdw-btn--sm cdw-btn--primary" to={`/stocks/${encodeURIComponent(c.symbol)}`}>Company report →</Link>
          <Link className="cdw-btn cdw-btn--sm" to={`/timeline/${encodeURIComponent(c.symbol)}`}>News sentiments</Link>
        </div>
      </div>
    </div>,
    document.body,
  );
}
