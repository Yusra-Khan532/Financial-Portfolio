// Task #715 (01 §3, §4, d02, p02): the slim "Your names in Discover" bar (Portfolio | Watchlist, the sentence for both lists, Only these, Show / Hide with
// one box per theme and the names not placed yet) and the one Gold note for signed-out and Free readers. Signed out, the bar keeps live's sign-in line.
import { useMemo } from "react";
import { Link } from "react-router";
import { useDsc } from "../../../discovery/ctx";
import { companiesLink, inGroup, yourNames } from "./figures";
import { useFigs, useOpenTheme } from "./data";
import { useGoldNote, usePhone, useUiStore } from "./store";
import { Tip } from "./Tip";

/** The chosen list (Portfolio or Watchlist) as a set, for "N of yours" and "Only these"; null when signed out. */
export function useMine(): { set: Set<string> | null } {
  const c = useDsc(), [ui] = useUiStore();
  const list = ui.mset === "watch" ? c.watched : c.held;
  return useMemo(() => ({ set: c.signedIn ? new Set(list) : null }), [c.signedIn, list]);
}

export function NamesBar() {
  const c = useDsc(), f = useFigs(), [ui, set] = useUiStore(), phone = usePhone(), openTheme = useOpenTheme();
  const nameOf = (s: string) => c.d.uni.get(s)?.name ?? s;
  const port = useMemo(() => yourNames(c.held, c.by, f.labelOf, nameOf), [c.held, c.by, f]); // eslint-disable-line react-hooks/exhaustive-deps
  const watch = useMemo(() => yourNames(c.watched, c.by, f.labelOf, nameOf), [c.watched, c.by, f]); // eslint-disable-line react-hooks/exhaustive-deps
  const icon = <span className="d7-nb-ic" aria-hidden="true">♡</span>;
  if (!c.signedIn) return <section className="d7-names out" aria-label="Your names in Discover">
    {icon}<b>Your names in Discover</b><Tip k="mine" />
    <span className="d7-nb-s"><Link to="/login?next=%2Fdiscover">Sign in</Link> to see where your portfolio and watchlist names sit in these themes.</span></section>;
  const cur = ui.mset === "watch" ? watch : port, which = ui.mset === "watch" ? "watchlist" : "portfolio";
  const sentence = `${inGroup(port.placed)} of your ${inGroup(port.total)} portfolio holdings and ${inGroup(watch.placed)} of your ${inGroup(watch.total)} watchlist names are placed in a theme.`;
  const sw = <div className="d7-seg" role="group" aria-label="Which list">
    <button type="button" aria-pressed={ui.mset === "port"} className={ui.mset === "port" ? "on" : ""} onClick={() => set({ mset: "port" })}>Portfolio {inGroup(port.total)}</button>
    <button type="button" aria-pressed={ui.mset === "watch"} className={ui.mset === "watch" ? "on" : ""} onClick={() => set({ mset: "watch" })}>Watchlist {inGroup(watch.total)}</button></div>;
  const only = <label className="d7-only"><input type="checkbox" role="switch" checked={ui.only} onChange={(e) => set({ only: e.target.checked })} /><i aria-hidden="true" />Only these</label>;
  const show = <button type="button" className={"d7-btn d7-sec d7-sm" + (ui.namesOpen ? " on" : "")} aria-expanded={ui.namesOpen} onClick={() => set({ namesOpen: !ui.namesOpen })}>{ui.namesOpen ? "Hide ▴" : "Show ▾"}</button>;
  return <section className={"d7-names" + (ui.namesOpen ? " open" : "")} aria-label="Your names in Discover">
    {phone ? <>
      <div className="d7-nb-row">{icon}<b>Your names in Discover</b><Tip k="mine" />{show}</div>
      <div className="d7-nb-row">{sw}{only}</div>
      <p className="d7-nb-s">{sentence}</p>
    </> : <div className="d7-nb-row">{icon}<b>Your names in Discover</b><Tip k="mine" />{sw}<span className="d7-nb-s">{sentence}</span>{only}{show}</div>}
    {ui.namesOpen && <div className="d7-nb-body">
      <p className="d7-nb-sum"><b>Your {which}: {inGroup(cur.placed)} of {inGroup(cur.total)} placed, in {inGroup(cur.themes)} {cur.themes === 1 ? "theme" : "themes"}</b>
        <span className="d7-muted">Open a theme, or a name for its row in All companies.</span></p>
      {cur.boxes.length ? <div className="d7-nb-grid">{cur.boxes.map((b) => <div key={b.theme} className="d7-nb-box">
        <div className="d7-nb-bh"><button type="button" className="d7-link" onClick={() => openTheme(b.theme)}>{b.label}</button><b>{b.names.length}</b></div>
        <div className="d7-chips">{b.names.map((x) => <Link key={x.s} className="d7-chip" title={x.f} to={companiesLink({ open: x.s })}>{x.n}</Link>)}</div></div>)}</div>
        : <p className="d7-muted">{cur.total ? "None of these names is placed in a theme yet." : ui.mset === "port" ? "Your portfolio has no shares yet." : "Your watchlist is empty."}</p>}
      {cur.notPlaced.length > 0 && <p className="d7-nb-np"><b>Not placed yet ({inGroup(cur.notPlaced.length)}):</b> {cur.notPlaced.join(", ")}. <span className="d7-muted">No investor presentation in the last 12 months, or no theme’s keywords in it.</span></p>}
    </div>}
  </section>;
}

export function GoldNote() {
  const f = useFigs(), [shut, close] = useGoldNote(), phone = usePhone();
  if (f.gold || shut) return null;
  return <aside className="d7-gnote" aria-label="Part of Gold">
    <span className="d7-goldl">Gold</span>
    <span className="d7-gn-t">{phone ? "Uptrend share, Prism and trends are part of Gold." : "Long-term uptrend share, FinLit Prism and the short- and long-term trend are part of Gold. They show one lock in the heading here, not a lock on every card and row."}</span>
    <Link className="d7-gn-l" to="/plans">{phone ? "Plans" : "See plans →"}</Link>
    <button type="button" className="d7-x" aria-label="Close the Gold note" onClick={close}>×</button>
  </aside>;
}
