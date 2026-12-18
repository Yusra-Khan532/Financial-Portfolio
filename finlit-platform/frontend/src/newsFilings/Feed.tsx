// Task #727: the feed (pack src/components/Feed.jsx): its controls (Surprise me, search, Newest / Important first, Comfortable / Compact, the topic
// chips with their counts, Hide routine, Only worth a look, Group by company, My names only, the company filter), the day pills, the "N new filings"
// pill, then each day: its sticky header (count, worth a look, the topic mix, routine hidden, Mark day read), the company cards with their filing
// rows (quick look, save, read), 6 companies then 10 more, then the next 50 from the API. The search, the topic and My names are sent to the server,
// so they cover the whole week; hide routine, worth a look and saved work on the filings loaded, as in the pack.
import type { DayView, View } from "./NewsFilingsPage";
import { GROUPS, TOPICS } from "./content";
import { groupColor, ini, meanOf, PER_DAY, symLabel, toneLabel, type Filing } from "./model";

const nf = (n: number) => n.toLocaleString("en-IN");

export function Feed({ v }: { v: View }) {
  const s = v.ui, c = v.counts.data;
  const src = s.day >= 0 ? v.dayCounts.data : c;   // the topic chips count the week, or the day picked, with the search and My names applied
  const tN = Object.fromEntries((src?.topics || []).map(([k, , n]) => [k, n]));
  const dayN = Object.fromEntries((c?.days || []).map(([d, n]) => [d, n]));
  const allN = src ? src.topics.reduce((a, t) => a + t[2], 0) : null;
  const grps: { id: string; l: string; c: string; d: string; n: number | null }[] = [{ id: "all", l: "All topics", c: "var(--fn-acc)", d: "Every filing and news item of the week, whatever its topic", n: allN },
    ...GROUPS.map((g) => ({ id: g[0], l: g[1], c: g[4], d: g[3], n: src ? g[2].reduce((a, t) => a + (tN[t] || 0), 0) : null }))];
  const rtnN = v.all.filter((f) => f.lv === "rtn" && v.ok(f, { hideRtn: false, keyOnly: false })).length;
  const keyN = v.all.filter((f) => f.lv === "key" && v.ok(f, { keyOnly: false })).length;
  const coName = s.coF ? v.all.find((f) => f.sym === s.coF)?.co || s.coF : "";
  const shown = v.days.map((_x, d) => d).filter((d) => s.day < 0 || s.day === d);
  const noRes = !v.loading && !v.failed && v.list.length === 0 && shown.every((d) => !v.dayViews[d].loading);
  const mineEmpty = s.mine && !v.names.length;
  return (
    <section aria-labelledby="fn-st-h" className="fn-feed">
      <div className="fn-card fn-ctl">
        <div className="fn-wrapr">
          <h2 id="fn-st-h" className="fn-h2" style={{ marginRight: "auto" }}>The feed</h2>
          <button type="button" className={"fn-btn fn-dice" + (s.rolling ? " fn-rolling" : "")} style={{ height: 38 }} onClick={v.roll}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <rect x="3" y="3" width="18" height="18" rx="4" /><circle cx="8" cy="8" r="1.3" fill="currentColor" /><circle cx="16" cy="16" r="1.3" fill="currentColor" />
              <circle cx="12" cy="12" r="1.3" fill="currentColor" /><circle cx="16" cy="8" r="1.3" fill="currentColor" /><circle cx="8" cy="16" r="1.3" fill="currentColor" />
            </svg>
            {s.rolling ? "Rolling…" : "Surprise me"}
          </button>
          <label className="fn-q">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
            <span className="fn-sr">Search a company or filing</span>
            <input className="fn-inp" type="search" placeholder="Search a company or filing" autoComplete="off" value={s.q} onChange={(e) => v.set({ q: e.target.value, more: {} })} />
          </label>
          <div className="fn-seg" role="group" aria-label="Order">
            {([["new", "Newest first"], ["key", "Important first"]] as const).map(([k, l]) => (
              <button key={k} type="button" className={s.sortKey === k ? "fn-on" : ""} aria-pressed={s.sortKey === k} onClick={() => v.set({ sortKey: k })}>{l}</button>))}
          </div>
          <div className="fn-seg" role="group" aria-label="Row size">
            {([[false, "Comfortable"], [true, "Compact"]] as const).map(([k, l]) => (
              <button key={l} type="button" className={s.dense === k ? "fn-on" : ""} aria-pressed={s.dense === k} onClick={() => v.set({ dense: k })}>{l}</button>))}
          </div>
        </div>
        <div className="fn-tchips fn-scr" role="group" aria-label="Topic" aria-describedby="fn-tdesc">
          {grps.map((g) => (
            <button key={g.id} type="button" className={"fn-gchip" + (s.grp === g.id ? " fn-on" : "")} aria-pressed={s.grp === g.id} title={g.d} onClick={() => v.set({ grp: g.id, more: {} })}>
              <i style={{ background: g.c }} />{g.l}{g.n != null && <>{" "}<span className="fn-c fn-num">{nf(g.n)}</span></>}</button>))}
        </div>
        {/* task #660 (28-i): what the chosen topic holds, in one line under the chips (each chip also carries it as its title) */}
        <p className="fn-tdesc" id="fn-tdesc" aria-live="polite"><b>{grps.find((g) => g.id === s.grp)?.l ?? grps[0].l}:</b> {grps.find((g) => g.id === s.grp)?.d ?? grps[0].d}</p>
        <div className="fn-wrapr">
          <button type="button" className={"fn-sw" + (s.hideRtn ? " fn-on" : "")} aria-pressed={s.hideRtn} onClick={() => v.set({ hideRtn: !s.hideRtn })}><span className="fn-k" />Hide routine{" "}<span className="fn-c fn-num">{nf(rtnN)}</span></button>
          <button type="button" className={"fn-sw" + (s.keyOnly ? " fn-on" : "")} aria-pressed={s.keyOnly} onClick={() => v.set({ keyOnly: !s.keyOnly })}><span className="fn-k" />Only worth a look{" "}<span className="fn-c fn-num">{nf(keyN)}</span></button>
          <button type="button" className={"fn-sw" + (s.byCo ? " fn-on" : "")} aria-pressed={s.byCo} onClick={() => v.set({ byCo: !s.byCo })}><span className="fn-k" />Group by company</button>
          <button type="button" className={"fn-sw" + (s.mine ? " fn-on" : "")} aria-pressed={s.mine} onClick={() => v.set({ mine: !s.mine, more: {} })}
            title={v.names.length ? `Your portfolio, watchlists and the names added here (${v.names.length})` : "Add companies to a watchlist or your portfolio, or add one from a filing"}><span className="fn-k" />My names only</button>
          {s.coF && <button type="button" className="fn-gchip fn-on" onClick={() => v.set({ coF: null })} aria-label="Remove company filter">Only {coName} <span aria-hidden="true">×</span></button>}
          <span className="fn-num fn-ml fn-f11 fn-t3">{nf(v.list.length)} loaded filings match</span>
        </div>
      </div>
      <nav aria-label="Jump to a day" className="fn-days fn-scr">
        {[{ d: -1, l: "Whole week", n: c ? c.total : null }, ...v.days.map((x, d) => ({ d, l: `${x.wd} ${x.dm.split(" ")[0]}`, n: c ? dayN[x.iso] || 0 : null }))].map((p) => (
          <button key={p.d} type="button" className={"fn-dpill" + (s.day === p.d ? " fn-on" : "")} aria-pressed={s.day === p.d} onClick={() => v.set({ day: p.d, more: {} })}>
            {p.l}{p.n != null && <>{" "}<span className="fn-c fn-num">{nf(p.n)}</span></>}</button>))}
      </nav>
      {v.newN > 0 && <button type="button" className="fn-newpill" onClick={v.showNew}>
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" aria-hidden="true"><path d="M12 19V5M5 12l7-7 7 7" /></svg>
        {v.newN === 1 ? "1 new filing since you opened" : `${v.newN} new filings since you opened`}</button>}
      {v.failed && <div className="fn-card fn-empty" role="alert"><h3 className="fn-h3">The filings could not be loaded</h3><p className="fn-p fn-f125 fn-t2">Please try again shortly.</p></div>}
      {noRes && <div className="fn-card fn-empty">
        <h3 className="fn-h3">{mineEmpty ? "No names yet" : "No filings match"}</h3>
        <p className="fn-p fn-f125 fn-t2">{mineEmpty ? "Add companies to a watchlist or your portfolio, or add one from a filing’s details, to follow their filings here." : s.savedOnly && !v.prefs.saved.length ? "Nothing saved yet: the bookmark on a filing saves it." : "Try another topic or day, or show routine filings."}</p>
        <button type="button" className="fn-btn" onClick={() => v.set({ q: "", grp: "all", day: -1, keyOnly: false, mine: false, hideRtn: true, coF: null, savedOnly: false })}>Clear all filters</button>
      </div>}
      <div className={"fn-stream" + (s.dense ? " fn-dense" : "")}>
        {shown.map((d) => <DaySection key={d} v={v} day={v.dayViews[d]} />)}
      </div>
    </section>
  );
}

function DaySection({ v, day }: { v: View; day: DayView }) {
  const s = v.ui;
  if (day.loading && !day.items.length) return <div className="fn-dayh"><h3>{day.name}</h3><span className="fn-f115 fn-t2" role="status">Loading the filings…</span></div>;
  if (!day.items.length && (day.total === 0 || day.loaded === 0) && s.day < 0) return null;   // a day with nothing to show is left out of the whole week
  const keyN = day.items.filter((f) => f.lv === "key").length, allRead = day.items.length > 0 && day.items.every((f) => v.prefs.read.includes(f.id));
  const shown = day.groups.slice(0, day.cap), left = day.groups.length - day.cap;
  const notAll = day.total != null && day.loaded < day.total && day.loaded >= v.limits[day.d];   // the server sent all it was asked for, and the day holds more
  return (
    <>
      <div id={"fn-day" + day.d} className="fn-dayh">
        <h3>{day.name}</h3>
        <span className="fn-num fn-f115 fn-t2">{day.total != null ? `${nf(day.total)} ${day.total === 1 ? "filing" : "filings"} · ` : ""}{keyN} worth a look{day.loaded < (day.total ?? 0) ? ` in the ${nf(day.loaded)} loaded` : ""}</span>
        <span className="fn-mixb" aria-hidden="true">{day.mix.map((m) => <i key={m.l} style={{ width: m.w, background: m.c }} title={m.l} />)}</span>
        <span className="fn-dayr">
          {day.rtnHid > 0 && <button type="button" className="fn-lnk fn-t3" onClick={() => v.set({ hideRtn: false })}>{day.rtnHid} routine hidden · show</button>}
          {allRead && <span className="fn-f11 fn-pos">✓ All read</span>}
          <button type="button" className="fn-lnk" onClick={() => v.markDay(day)} disabled={!day.items.length}>Mark day read</button>
        </span>
      </div>
      {!day.items.length && <p className="fn-p fn-f12 fn-t3">{day.failed ? "This day’s filings could not be loaded." : day.total === 0 ? "No filings on this day with these filters." : "None of the filings loaded for this day match the switches above."}</p>}
      {shown.map((g) => <CompanyCard key={g.k} v={v} g={g} />)}
      <div className="fn-dayf">
        {left > 0 && <button type="button" className="fn-btn fn-sm" onClick={() => v.set({ more: { ...s.more, [day.d]: (s.more[day.d] || 0) + 10 } })}>Show {Math.min(10, left)} more · {left} left</button>}
        {notAll && day.total != null && <button type="button" className="fn-lnk fn-t3" onClick={() => v.loadMore(day.d)} disabled={v.lists[day.d].isFetching}>
          {v.lists[day.d].isFetching ? "Loading…" : day.total - day.loaded > PER_DAY ? `Load the next ${PER_DAY} of ${nf(day.total - day.loaded)} →` : `Load all ${nf(day.total - day.loaded)} →`}</button>}
      </div>
    </>
  );
}

function CompanyCard({ v, g }: { v: View; g: DayView["groups"][number] }) {
  const multi = g.items.length > 1, isOpen = !multi || !!v.ui.open[g.k] || g.items.length === 2;
  const rows = isOpen ? g.items : g.items.slice(0, 1);
  return (
    <article className="fn-card fn-cg">
      {multi && <div className="fn-cgh">
        <span className="fn-tile">{ini(g.co)}</span>
        <div className="fn-grow"><div className="fn-cgh__n">{g.co}</div><div className="fn-f10 fn-t3">{symLabel(g.sym)}</div></div>
        <span className="fn-qb fn-num">{g.items.length} filings</span>
        {multi && g.items.length > 2 && v.ui.open[g.k] && <button type="button" className="fn-lnk" onClick={() => v.set({ open: { ...v.ui.open, [g.k]: false } })}>Fold</button>}
      </div>}
      {rows.map((f) => <Row key={f.id} v={v} f={f} />)}
      {!isOpen && <button type="button" className="fn-lnk fn-fold" onClick={() => v.set({ open: { ...v.ui.open, [g.k]: true } })}>Show {g.items.length - 1} more from {g.co} ↓</button>}
    </article>
  );
}

export function Row({ v, f }: { v: View; f: Filing }) {
  const read = v.prefs.read.includes(f.id), saved = v.prefs.saved.includes(f.id), peek = v.ui.peek === f.id, tn = toneLabel(f.tone);
  return (
    <div className={"fn-fx" + (read ? " fn-rd" : "") + (peek ? " fn-pk" : "")}>
      <button type="button" className="fn-fmain" aria-label={`${f.co}: ${f.t}${read ? " (read)" : ""}. Open details`} onClick={() => v.openF(f.id)}>
        <span className="fn-ft">{f.t}</span>
        <span className="fn-fm">
          <span className="fn-fco">{f.co}</span>
          <span className="fn-tdot"><i style={{ background: groupColor(f.g) }} />{TOPICS[f.tp]}</span>
          <span>· {f.cat}</span>
        </span>
      </button>
      <div className="fn-fr">
        {f.lv === "key" && <span className="fn-key">★ Worth a look</span>}
        {f.lv === "rtn" && <span className="fn-tone fn-t-rtn">Routine</span>}
        {tn && f.lv !== "rtn" && <span className={"fn-tone " + tn[1]}><i />{tn[0]}</span>}
        <span className="fn-rk"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg>Read</span>
        <span className="fn-tip">
          <button type="button" className={"fn-ib" + (saved ? " fn-on" : "")} aria-label={saved ? "Remove from saved" : "Save for later"} aria-pressed={saved} onClick={() => v.toggleSave(f)}>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z" /></svg>
          </button>
          <span className="fn-tb fn-rt fn-tl1">{saved ? "Remove from saved" : "Save for later"}</span>
        </span>
        <span className="fn-tip">
          <button type="button" className="fn-ib" aria-label={peek ? "Close quick look" : "Quick look"} aria-expanded={peek} onClick={() => v.set({ peek: peek ? null : f.id })}>
            <svg className="fn-cv" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
          </button>
          <span className="fn-tb fn-rt fn-tl1">{peek ? "Close quick look" : "Quick look"}</span>
        </span>
      </div>
      {peek && <div className="fn-peek">
        <span className="fn-peek__t"><b>In plain words: </b>{meanOf(f)}</span>
        <div className="fn-wrapr">
          <button type="button" className="fn-btn fn-sm fn-bp" onClick={() => v.openF(f.id)}>Full details</button>
          <button type="button" className="fn-btn fn-sm" onClick={() => v.original(f)}>Original filing ↗</button>
          {f.sym && <button type="button" className="fn-btn fn-sm" onClick={() => v.set({ coF: f.sym, peek: null, more: {} })}>Only {f.co}</button>}
          <button type="button" className="fn-btn fn-sm" onClick={() => v.toggleRead(f)}>{read ? "Mark unread" : "Mark read"}</button>
        </div>
      </div>}
    </div>
  );
}
