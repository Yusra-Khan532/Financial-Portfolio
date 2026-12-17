// Task #727: the filing drawer (pack src/components/FilingDrawer.jsx: previous / next with "N of M", the plain meaning, the exchange headline and
// category, the FinLit sorting, Original filing, Company report, Add to My names, more from the same company this week) and "Catch me up · 5 to
// know" (pack CatchUp.jsx: 5 cards with a progress bar, then "You're caught up"). Both are dialogs drawn into <body> above the site's header, close
// with Escape, and keep the page's tokens (.fn-root on the layer).
import { useEffect, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { useFeed } from "../lib/feed";
import type { View } from "./NewsFilingsPage";
import { GROUPS, TOPICS } from "./content";
import { dayName, filingOf, groupColor, ini, KIND, levelLabel, meanOf, symLabel, toneLabel, type Filing } from "./model";

export const Layer = ({ children }: { children: ReactNode }) => (typeof document === "undefined" ? null : createPortal(<div className="fn-root fn-layer">{children}</div>, document.body));

/** Focus moves into a dialog when it opens and back to where it was when it closes. */
function useFocusIn<T extends HTMLElement>(on: boolean) {
  const box = useRef<T>(null), back = useRef<Element | null>(null);
  useEffect(() => {
    if (!on) return;
    back.current = document.activeElement;
    box.current?.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => { if (back.current instanceof HTMLElement) back.current.focus(); };
  }, [on]);
  return box;
}

export function FilingDrawer({ v }: { v: View }) {
  const f = v.ui.sel != null ? v.byId.get(v.ui.sel) ?? null : null;
  const box = useFocusIn<HTMLElement>(!!f);
  const more = useFeed(KIND, { symbols: f?.sym ? [f.sym] : [], scoped: true, filed: true, from: v.from, to: v.to, limit: 30 });
  if (!f) return null;
  const others = (more.data || []).map((e) => filingOf(e, v.days)).filter((x): x is Filing => !!x && x.id !== f.id);
  const tn = toneLabel(f.tone), watched = !!f.sym && v.names.includes(f.sym);
  return (
    <Layer>
      <button type="button" className="fn-ov" aria-label="Close details" onClick={() => v.set({ sel: null })} />
      <aside ref={box} className="fn-drawer" role="dialog" aria-modal="true" aria-labelledby="fn-dr-t">
        <div className="fn-drh">
          <span className="fn-lbl" style={{ marginRight: "auto" }}>Filing <span className="fn-num">{v.pos}</span></span>
          <button type="button" className="fn-ic" aria-label="Previous filing" disabled={v.noPrev} onClick={v.prevF}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m15 18-6-6 6-6" /></svg></button>
          <button type="button" className="fn-ic" aria-label="Next filing" disabled={v.noNext} onClick={v.nextF}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m9 18 6-6-6-6" /></svg></button>
          <button type="button" className="fn-ic" aria-label="Close" data-autofocus onClick={() => v.set({ sel: null })}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg></button>
        </div>
        <div className="fn-drb fn-scr">
          <div className="fn-row" style={{ gap: 12 }}>
            <span className="fn-tile fn-tile--40">{ini(f.co)}</span>
            <div style={{ minWidth: 0 }}>
              <div className="fn-h3">{f.co}</div>
              <div className="fn-f11 fn-t3">{f.sym ? symLabel(f.sym) : "No symbol given"} · {dayName(v.days[f.d])} · {f.res ? "Results filing" : "Exchange filing"}</div>
            </div>
          </div>
          <div>
            <h2 id="fn-dr-t" className="fn-drt">{f.t}</h2>
            <div className="fn-wrapr">
              <span className="fn-qb fn-tdot"><i style={{ background: groupColor(f.g) }} />{TOPICS[f.tp]}</span>
              {f.lv === "key" && <span className="fn-key">★ Worth a look</span>}
              {f.lv === "rtn" && <span className="fn-tone fn-t-rtn">Routine</span>}
              {tn && f.lv !== "rtn" && <span className={"fn-tone " + tn[1]}><i />{tn[0]}</span>}
            </div>
          </div>
          <div className="fn-means">
            <span className="fn-lbl">What this kind of filing usually means</span>
            <p>{meanOf(f)}</p>
          </div>
          <dl className="fn-dl">
            <dt>Exchange headline</dt><dd>{f.orig}</dd>
            <dt>Exchange category</dt><dd>{f.cat}</dd>
            <dt>FinLit sorting</dt><dd>{levelLabel(f.lv)} · {GROUPS[f.g][1]}</dd>
          </dl>
          <div className="fn-wrapr">
            <button type="button" className="fn-btn fn-bp" onClick={() => v.original(f)} disabled={!f.link || f.link === "-"} title={!f.link || f.link === "-" ? "The exchange gave no link for this filing" : undefined}>Original filing ↗</button>
            {f.sym && <button type="button" className="fn-btn" onClick={() => v.go(`/stocks/${encodeURIComponent(f.sym!)}`)}>Company report →</button>}
            {f.sym && <button type="button" className="fn-btn" aria-pressed={watched} onClick={() => (watched ? v.rmName(f.sym!, f.co) : v.addName(f.sym!, f.co))}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill={watched ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M12 3l2.5 5 5.5.8-4 3.9.9 5.5L12 15.6 7.1 18.2l.9-5.5-4-3.9 5.5-.8z" /></svg>
              {watched ? "In My names" : "Add to My names"}</button>}
          </div>
          <div>
            <div className="fn-lbl" style={{ marginBottom: 4 }}>More from {f.co} this week</div>
            {more.isLoading && <p className="fn-p fn-f12 fn-t3" role="status">Loading…</p>}
            {!more.isLoading && !others.length && <p className="fn-p fn-f12 fn-t3" style={{ marginTop: 8 }}>{!f.sym ? "The exchange gave no symbol for this company." : more.isError ? "Could not be loaded just now." : "No other filings this week."}</p>}
            {others.map((o) => (
              <button key={o.id} type="button" className={"fn-frow" + (v.prefs.read.includes(o.id) ? " fn-rd" : "")} aria-label={`${o.co}: ${o.t}. Open details`} onClick={() => v.openF(o.id)} disabled={!v.byId.has(o.id)}
                title={v.byId.has(o.id) ? undefined : "Shown on its day in the feed once that day is loaded"}>
                <span className="fn-ft">{o.t}</span>
                <span className="fn-fm"><span className="fn-tdot"><i style={{ background: groupColor(o.g) }} />{TOPICS[o.tp]}</span>· {v.days[o.d].wd} {v.days[o.d].dm}</span>
              </button>))}
          </div>
        </div>
        <div className="fn-drf">As the company filed it with the exchange; the topic and plain headline are FinLit’s. Information only, not investment advice.</div>
      </aside>
    </Layer>
  );
}

export function CatchUp({ v }: { v: View }) {
  const s = v.ui, st = v.story, end = s.story === st.length && st.length > 0, f = s.story >= 0 && s.story < st.length ? st[s.story] : null;
  const box = useFocusIn<HTMLDivElement>(!!f || end);
  if (!f && !end) return null;
  const close = () => v.set({ story: -1 });
  const next = () => { if (f) v.setPrefs((p) => (p.read.includes(f.id) ? p : { ...p, read: [...p.read, f.id] })); v.set({ story: s.story >= st.length ? -1 : s.story + 1 }); };
  const tn = f ? toneLabel(f.tone) : null;
  const burst = Array.from({ length: 14 }, (_x, i) => ({ r: `rotate(${(i * 360) / 14}deg)`, c: ["var(--fn-acc)", "var(--fn-warn)", "var(--fn-g2)", "var(--fn-g3)", "var(--fn-g5)"][i % 5], d: (i % 3) * 60 + "ms" }));
  return (
    <Layer>
      <button type="button" className="fn-ov" aria-label="Close catch-up" onClick={close} />
      <div ref={box} className="fn-story" role="dialog" aria-modal="true" aria-labelledby="fn-st-t">
        <div className="fn-col" style={{ padding: "16px 24px 0", gap: 12 }}>
          <div className="fn-segs" aria-hidden="true">{st.map((x, i) => <i key={x.id} className={end || i < s.story ? "fn-done" : i === s.story ? "fn-cur" : ""} />)}</div>
          <div className="fn-row" style={{ gap: 8 }}>
            <span className="fn-lbl" style={{ color: "var(--fn-acc)" }}>Catch me up</span>
            <span className="fn-lbl fn-num">· {end ? "Done" : `${s.story + 1} of ${st.length}`}</span>
            <button type="button" className="fn-ic" style={{ marginLeft: "auto", width: 30, height: 30 }} aria-label="Close" data-autofocus onClick={close}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg></button>
          </div>
        </div>
        {f && <div key={f.id} className="fn-col fn-rise" style={{ padding: "16px 24px 24px", gap: 16 }}>
          <div className="fn-row" style={{ gap: 12 }}>
            <span className="fn-tile fn-tile--44">{ini(f.co)}</span>
            <div><div className="fn-h3">{f.co}</div><div className="fn-f11 fn-t3">{dayName(v.days[f.d])}</div></div>
          </div>
          <h2 id="fn-st-t" className="fn-stt">{f.t}</h2>
          <div className="fn-wrapr">
            <span className="fn-qb fn-tdot"><i style={{ background: groupColor(f.g) }} />{TOPICS[f.tp]}</span>
            {tn && <span className={"fn-tone " + tn[1]}><i />{tn[0]}</span>}
          </div>
          <p className="fn-p fn-f13 fn-t2" style={{ lineHeight: 1.6 }}>{meanOf(f)}</p>
          <div className="fn-row" style={{ gap: 8 }}>
            <button type="button" className="fn-lnk fn-f12" onClick={() => { v.set({ story: -1 }); v.openF(f.id); }}>Open the filing →</button>
            <span className="fn-ml fn-row" style={{ gap: 8 }}>
              <button type="button" className="fn-btn" disabled={s.story === 0} onClick={() => v.set({ story: Math.max(0, s.story - 1) })}>Back</button>
              <button type="button" className="fn-btn fn-bp" onClick={next}>{s.story >= st.length - 1 ? "Finish" : "Next"}</button>
            </span>
          </div>
        </div>}
        {end && <div className="fn-col fn-rise" style={{ padding: 24, alignItems: "center", gap: 12, textAlign: "center" }}>
          <div className="fn-burst" aria-hidden="true">
            {burst.map((b, i) => <span key={i} style={{ transform: b.r }}><i style={{ background: b.c, animationDelay: b.d }} /></span>)}
            <span className="fn-tile"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg></span>
          </div>
          <h2 id="fn-st-t" className="fn-stt">You’re caught up</h2>
          <p className="fn-p fn-f13 fn-t2" style={{ maxWidth: 400, lineHeight: 1.6 }}>That’s the {st.length} to know this week. <b className="fn-num" style={{ color: "var(--fn-tx)", fontWeight: 600 }}>{v.readL}</b> so far — the rest are one switch away.</p>
          <div className="fn-wrapr" style={{ justifyContent: "center" }}>
            <button type="button" className="fn-btn fn-bp" onClick={() => { v.set({ story: -1, keyOnly: true, hideRtn: true }); v.setDesk("fil"); }}>Show all worth a look</button>
            <button type="button" className="fn-btn" onClick={close}>Back to the feed</button>
          </div>
        </div>}
      </div>
    </Layer>
  );
}
