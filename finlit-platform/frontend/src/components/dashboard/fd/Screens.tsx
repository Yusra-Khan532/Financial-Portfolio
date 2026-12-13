// Task #616 (pack 12): 12 Your screens and baskets, a full-width card, off by default except for "Researches stocks". One row per ready-made list the
// member follows ("+0 joined · 1 left since 4 Dec", from the screener's saved lists) and per saved basket (its change chip). Each row opens its Changes
// view. Sample baskets, marked as samples, until the member saves one. Describes; never advice.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import { useFeature } from "../../../lib/features";
import { basketHot, basketHref, basketMeta, basketPill, closeChip, listHot, listHref, listMeta, listPill, SAMPLE_BASKETS, type ScreensData } from "../../../lib/fdScreens";
import { Waiting, RetryButton } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

export const SCREENS_NOTE = "What changed in the lists you follow, after the last close";

/** The header's chip (the close the figures are from; "Sample baskets" while only samples show) and ⋯ menu. */
export function ScreensTools({ d, menu }: { d: ScreensData; menu: ReactNode }) {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!open) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const chip = closeChip(d), sample = d.basketsState === "ok" && !d.baskets.length && !d.lists.length;
  return (
    <div className="fd-m-tools fd-w-tools">
      {sample ? <span className="fd-asof" title="Generic sample baskets: save a basket on the Query builder to see your own">Sample baskets</span>
        : chip && <span className="fd-asof" title="The latest close the joined and left figures are from">{chip}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Your screens and baskets" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="more" size={16} /></button>
        {open && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setOpen(false)}>{menu}</div>}
      </div>
    </div>
  );
}

function Row({ to, name, meta, pill, hot, title }: { to: string; name: string; meta: string; pill: string; hot: boolean; title: string }) {
  return (
    <li><Link to={to} className="fd-sb-r" title={title}>
      <span className="fd-wn"><b>{name}</b><small>{meta}</small></span>
      <em className={"fd-pill fd-sb-p" + (hot ? " fd-hot" : "")}>{pill}</em>
    </Link></li>
  );
}

/** The card's body. `gold`: the ready-made screens are on the member's plan. */
export function ScreensBody({ d, gold }: { d: ScreensData; gold: boolean }) {
  const track = useFeature("p1_track"), log = useFeature("p1_baskets_log");
  if (d.listsState === "loading" && d.basketsState === "loading") return <Waiting className="fd-wnone">Loading your screens and baskets…</Waiting>;
  const sample = d.basketsState === "ok" && !d.baskets.length;
  const rows = [
    ...d.lists.map((l) => <Row key={"l" + l.id + l.chips.join(",")} to={l.locked ? "/plans" : listHref(l, track)} name={l.name} meta={listMeta(l)} pill={listPill(l)} hot={listHot(l)}
      title={l.locked ? "Ready-made screens are part of the Gold plan" : track ? "Open this list's Changes on the screener" : "Open this list on the screener"} />),
    ...d.baskets.map((b) => <Row key={"b" + b.id} to={basketHref(b, log)} name={b.name} meta={basketMeta(b)} pill={basketPill(b)} hot={basketHot(b)}
      title={log ? "Open this basket's Changes tab" : "Open this basket on the Query builder"} />),
    ...(sample ? SAMPLE_BASKETS.map((s) => <Row key={"s" + s.name} to="/query-builder" name={s.name} meta={`Your basket · ${s.count} companies · sample basket`} pill={s.pill} hot={s.hot}
      title="A sample: save a basket on the Query builder to see your own" />) : []),
  ];
  return (
    <div className="fd-sb">
      {rows.length > 0 && <ul className="fd-sb-l">{rows}</ul>}
      {d.listsState === "failed" ? <p className="fd-fp">The ready-made lists you follow could not be loaded. <RetryButton /></p>
        : d.listsState === "ok" && !d.lists.length && <p className="fd-fp">{gold
          ? <>You follow no ready-made list yet. On a ready-made screen, open <b>Changes</b> and turn on “Tell me when this list changes” to see its joined and left here.</>
          : <>Ready-made screens, and following their changes, are part of the Gold plan. <Link to="/plans">See plans →</Link></>}</p>}
      {d.basketsState === "failed" && <p className="fd-fp">Your baskets could not be loaded. <RetryButton /></p>}
      {sample && <p className="fd-wfine">Sample baskets: save a basket on the Query builder to see its own joined and left here after each close. <Link to="/query-builder">Make a basket →</Link></p>}
      <div className="fd-ft"><Link to="/advanced-score-screener">Ready-made screens →</Link><Link to="/query-builder?view=baskets">Your baskets →</Link></div>
    </div>
  );
}
