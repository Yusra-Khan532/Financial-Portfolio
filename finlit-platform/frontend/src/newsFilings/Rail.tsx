// Task #727: the rail beside the feed (pack src/components/Rail.jsx): "Decode the filing" (the pack's questions, each on a real filing of the
// same kind loaded this week, with a streak), the Bulk & block deals snapshot (GET /api/deals/summary, the last 7 days), My names (tap to filter,
// × to take a name off this page's list, "Busy this week · add one") and "How the feed is sorted".
import type { View } from "./NewsFilingsPage";
import { cr0, ini } from "./model";
import { stampIn } from "./DealsDesk";

export function Rail({ v }: { v: View }) {
  return (
    <aside className="fn-rail" aria-label="Decode the filing, deals and My names">
      <Quiz v={v} />
      <DealsSnap v={v} />
      <MyNames v={v} />
      <div className="fn-card fn-rc fn-rc--8">
        <h2 className="fn-h3">How the feed is sorted</h2>
        <span><span className="fn-key" style={{ marginRight: 6 }}>★ Worth a look</span>orders, deals, results, ratings, buybacks, top-level exits, regulator actions and disruptions.</span>
        <span><span className="fn-tone fn-t-rtn" style={{ marginRight: 6 }}>Routine</span>stock options, trading plans, shareholding notices and filings with no detail. Hidden unless you show them.</span>
        <span>A sorting aid from the filing type, not advice.</span>
      </div>
    </aside>
  );
}

function Quiz({ v }: { v: View }) {
  const s = v.ui, Q = v.quiz[s.qi], n = v.quiz.length, ans = s.qp >= 0;
  const pick = (i: number) => {
    if (s.qp >= 0 || !Q) return;
    const ok = i === Q.right, st = ok ? s.qs + 1 : 0;
    v.set({ qp: i, qr: s.qr + (ok ? 1 : 0), qs: st });
    if (st > v.prefs.qb) v.setPrefs((p) => ({ ...p, qb: st }));
  };
  const msg = s.qr === n ? "Perfect. You read filings like a pro." : s.qr >= 4 ? "Nicely done. Most of the jargon is decoded." : "Good start. The feed’s plain headlines will help.";
  return (
    <div className="fn-card fn-rc">
      <div className="fn-row" style={{ gap: 8 }}>
        <h2 className="fn-h3" style={{ marginRight: "auto" }}>Decode the filing</h2>
        <span className={"fn-streak" + (s.qs >= 2 ? " fn-hot" : "")} title={`Best streak ${v.prefs.qb}`}>
          <svg width="11" height="11" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M13 2 4 14h7l-1 8 9-12h-7z" /></svg>
          <span className="fn-num">{s.qs}</span>{" "}streak
        </span>
      </div>
      {!n && <p className="fn-p fn-f12 fn-t2">{v.loading ? "Finding this week’s filings to decode…" : "None of this week’s loaded filings is of a kind the quiz explains yet (stake changes, stock options, results queries, trading plans, price queries, bonus record dates)."}</p>}
      {n > 0 && !s.qdone && Q && <>
        <div className="fn-col" style={{ gap: 6 }}>
          <span className="fn-lbl">Exchange headline · <span className="fn-num">{s.qi + 1} of {n}</span></span>
          <p className="fn-quote">“{Q.h}”</p>
          <span className="fn-f11 fn-t3">Filed this week by {Q.co}. What does it mean?</span>
        </div>
        <div role="group" aria-label="Pick a meaning" className="fn-col" style={{ gap: 6 }}>
          {Q.opts.map((o, i) => (
            <button key={o} type="button" className={"fn-qo" + (!ans ? "" : i === Q.right ? " fn-ok" : i === s.qp ? " fn-bad" : " fn-dim")} disabled={ans} onClick={() => pick(i)}>{o}</button>))}
        </div>
        {ans && <div aria-live="polite" className="fn-col fn-rise" style={{ gap: 8 }}>
          {s.qp === Q.right ? <b className="fn-f125 fn-pos fn-b6">Correct!</b> : <b className="fn-f125 fn-warn fn-b6">Not quite — the green one is right.</b>}
          <span className="fn-f12 fn-t2" style={{ lineHeight: 1.55 }}>{Q.why}</span>
          <div className="fn-wrapr">
            <button type="button" className="fn-btn fn-sm" onClick={() => (s.qi === n - 1 ? v.set({ qdone: true }) : v.set({ qi: s.qi + 1, qp: -1 }))}>{s.qi === n - 1 ? "See my score" : "Next filing →"}</button>
            <button type="button" className="fn-lnk" onClick={() => v.openF(Q.id)}>Open this filing</button>
          </div>
        </div>}
      </>}
      {n > 0 && s.qdone && <div className="fn-col fn-rise" style={{ alignItems: "center", gap: 8, textAlign: "center", padding: "8px 0" }}>
        <span className="fn-lbl">You decoded</span>
        <b className="fn-num fn-score">{s.qr} of {n}</b>
        <span className="fn-f12 fn-t2">{msg} Best streak <b className="fn-num">{v.prefs.qb}</b>.</span>
        <button type="button" className="fn-btn fn-sm" onClick={() => v.set({ qi: 0, qp: -1, qr: 0, qs: 0, qdone: false })}>Play again</button>
      </div>}
    </div>
  );
}

function DealsSnap({ v }: { v: View }) {
  const d = v.dealSum.data, t = d?.totals;
  const sum = t ? ([["Bulk deals", t.byKind.bulk], ["Block deals", t.byKind.block]] as const) : [];
  return (
    <div className="fn-card fn-rc">
      <div className="fn-rch" style={{ alignItems: "baseline" }}>
        <h2 className="fn-h3">Bulk &amp; block deals</h2>
        <button type="button" className="fn-lnk" onClick={() => v.setDesk("deals")}>{t ? `All ${t.trades.toLocaleString("en-IN")} →` : "All deals →"}</button>
      </div>
      {v.dealSum.isLoading && <p className="fn-p fn-f12 fn-t3" role="status">Loading the deals…</p>}
      {v.dealSum.isError && <p className="fn-p fn-f12 fn-t2">The deals could not be loaded just now.</p>}
      {sum.map(([l, k]) => {
        const tot = k.buyCr + k.sellCr;
        return (
          <div key={l} className="fn-col" style={{ gap: 6 }}>
            <div className="fn-rch fn-f12"><b className="fn-b6">{l}</b><span className="fn-num fn-t3">{k.trades.toLocaleString("en-IN")} trades</span></div>
            <span className="fn-bar2">{tot > 0 ? <><i style={{ width: (k.buyCr / tot) * 100 + "%", background: "var(--fn-pos)" }} /><i style={{ width: (k.sellCr / tot) * 100 + "%", background: "var(--fn-neg)" }} /></> : null}</span>
            <div className="fn-num fn-rch fn-f11"><span className="fn-pos">Bought {cr0(k.buyCr)}</span><span className="fn-neg">Sold {cr0(k.sellCr)}</span></div>
          </div>);
      })}
      {d && <div className="fn-sep">
        <span className="fn-lbl">Largest this week</span>
        {d.largest.slice(0, 3).map((x) => (
          <button key={x.id} type="button" className="fn-mnr fn-mnr--60" onClick={() => v.setDesk("deals")}>
            <span className={"fn-side " + (x.side === "buy" ? "fn-s-buy" : "fn-s-sell")}>{x.side === "buy" ? "Buy" : x.side === "sell" ? "Sell" : "—"}</span>
            <span className="fn-grow"><b className="fn-ell fn-f12 fn-b6">{x.symbol}</b><span className="fn-ell fn-f10 fn-t3">{x.client ?? "Client not published"}</span></span>
            <b className="fn-num fn-f125 fn-b6">{x.valueCr != null ? cr0(x.valueCr) : "—"}</b>
          </button>))}
        {!d.largest.length && <span className="fn-f12 fn-t3">No deals in the last 7 days.</span>}
      </div>}
      {d && <span className="fn-f10 fn-t3">NSE · updated {stampIn(d.coverage.lastUpdated)}</span>}
    </div>
  );
}

function MyNames({ v }: { v: View }) {
  const s = v.ui;
  const busy = new Map<string, { co: string; n: number }>();
  v.all.forEach((f) => { if (!f.sym || /^\d+$/.test(f.sym)) return; const b = busy.get(f.sym) || { co: f.co, n: 0 }; b.n += 1; busy.set(f.sym, b); });
  const sugg = [...busy.entries()].filter(([sym]) => !v.names.includes(sym)).sort((a, b) => b[1].n - a[1].n).slice(0, 3);
  return (
    <div className="fn-card fn-rc fn-rc--4">
      <div className="fn-rch" style={{ alignItems: "baseline", marginBottom: 4 }}>
        <h2 className="fn-h3">My names</h2>
        <span className="fn-num fn-f11 fn-t3">{v.names.length} {v.names.length === 1 ? "company" : "companies"}</span>
      </div>
      {!v.names.length && <p className="fn-p fn-f12 fn-t2">Your portfolio and watchlist companies show here. Add one below or from a filing’s details.</p>}
      {v.names.slice(0, 12).map((sym) => {
        const fs = v.all.filter((f) => f.sym === sym), f0 = fs[0], co = f0 ? f0.co : sym;
        return (
          <div key={sym} className={"fn-mnx" + (s.coF === sym ? " fn-on" : "")}>
            <button type="button" className="fn-mnr" aria-label={`Show only ${co} in the feed`} onClick={() => v.set({ coF: sym, more: {} })}>
              <span className="fn-tile">{ini(co)}</span>
              <span className="fn-grow"><b className="fn-ell fn-f12 fn-b6">{co}</b><span className="fn-ell fn-f10 fn-t3">{f0 ? f0.t : "No filings in the days loaded"}</span></span>
              <span className="fn-qb fn-num">{fs.length === 1 ? "1 filing" : `${fs.length} filings`}</span>
            </button>
            <button type="button" className="fn-ib fn-x" aria-label={`Remove ${co} from My names`} onClick={() => v.rmName(sym, co)}>
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18" /></svg>
            </button>
          </div>);
      })}
      {v.names.length > 12 && <span className="fn-f11 fn-t3">and {v.names.length - 12} more: “My names only” covers them all.</span>}
      {sugg.length > 0 && <div className="fn-sep" style={{ marginTop: 8 }}>
        <span className="fn-lbl">Busy this week · add one</span>
        <div className="fn-wrapr" style={{ gap: 6 }}>{sugg.map(([sym, b]) => <button key={sym} type="button" className="fn-gchip" onClick={() => v.addName(sym, b.co)}>+ {b.co}</button>)}</div>
      </div>}
    </div>
  );
}
