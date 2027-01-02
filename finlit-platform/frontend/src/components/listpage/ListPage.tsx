// Task #660 (F1, the preview approved on 29 Dec 2026): one pattern for the list pages of a phone, so the first company comes on the first screen.
//   ListHead   the title and one line (how many, of which day); the explanation is behind the i
//   ListBar    the bar that stays on screen: Filters, Sort, Columns; each opens the page's one bottom sheet at that tab
//   SheetTabs  the same three names at the top of that sheet
//   ListRow    a row of at least 64 px: name and price, then a small line with the figures and the day's change; a tap opens the report
// Computers do not use these: the page's own header, filters and table stay there. Styles: styles/phoneLists660.css.
import { useRef, type ReactNode } from "react";
import { Link } from "react-router";
import { useInfoPop } from "../Info";
import { InfoButton } from "../InfoButton";
import { nf } from "../../lib/format";
import "../../styles/phoneLists660.css";

export const LIST_PHONE = "(max-width: 720px)";

export function ListHead({ title, line, about, id }: { title: string; line: ReactNode; about: string; id?: string }) {
  const show = useInfoPop(), touch = useRef(false);
  const g = { key: "list-" + title, label: title, what: about };
  return (
    <header className="lp660-head">
      <h1 id={id} className="ui-title">{title}</h1>
      <InfoButton label={`About ${title}`} onPointerDown={(e) => { touch.current = e.pointerType !== "mouse"; }} onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)}
        onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)} onClick={(e) => show(g, e.currentTarget, touch.current)} />
      <p>{line}</p>
    </header>);
}

/** What a page puts under its list on a phone: its links to the pages beside it. */
export function ListLinks({ title, links }: { title: string; links: [to: string, label: string][] }) {
  return <nav className="card lp660-which" aria-label={title}><h2>{title}</h2><div className="pl660-bt">{links.map(([to, l]) => <Link key={to} className="pl660-b" to={to}>{l}</Link>)}</div></nav>;
}

export type SheetTab = "filters" | "sort" | "columns";
const NAMES: Record<SheetTab, string> = { filters: "Filters", sort: "Sort", columns: "Columns" };

export function ListBar({ tabs = ["filters", "sort", "columns"], on = 0, open, controls, onOpen }: { tabs?: SheetTab[]; /** filters in use */ on?: number; open: SheetTab | null; controls: string; onOpen: (t: SheetTab) => void }) {
  return (
    <div className="lp660-bar" role="group" aria-label="Filter, sort and columns">
      {tabs.map((t) => <button key={t} type="button" aria-haspopup="dialog" aria-expanded={open === t} aria-controls={controls} onClick={() => onOpen(t)}>{NAMES[t]}{t === "filters" && on > 0 ? <b aria-label={`${on} on`}>{on}</b> : null}</button>)}
    </div>);
}

export function SheetTabs({ tabs = ["filters", "sort", "columns"], tab, onTab, onClose }: { tabs?: SheetTab[]; tab: SheetTab; onTab: (t: SheetTab) => void; onClose: () => void }) {
  return (
    <div className="lp660-tabs">
      {tabs.map((t) => <button key={t} type="button" aria-pressed={tab === t} onClick={() => onTab(t)}>{NAMES[t]}</button>)}
      <button type="button" className="lp660-x" aria-label="Close" onClick={onClose}>×</button>
    </div>);
}

/** The choices of the Sort tab: one tap sorts, a second tap on the same one turns the order round. */
export function SortList({ items, value, dir, onPick, plain }: { /** the labels already say the order */ plain?: boolean; items: { v: string; label: string }[]; value: string; dir: "asc" | "desc"; onPick: (v: string) => void }) {
  return (
    <ul className="lp660-opts" aria-label="Sort by">
      {items.map((o) => { const on = o.v === value; return <li key={o.v}><button type="button" aria-pressed={on} onClick={() => onPick(o.v)}><span>{o.label}</span>{on && !plain && <small>{o.v === "name" ? (dir === "asc" ? "A to Z" : "Z to A") : dir === "desc" ? "highest first" : "lowest first"}</small>}</button></li>; })}
    </ul>);
}

/** "▲ +1.24%"; a dash with its reason when there is none. */
export function DayMove({ v, none = "No change figure yet" }: { v: number | null | undefined; none?: string }) {
  if (v == null) return <span title={none}>–</span>;
  return <span className={v > 0 ? "pl660-buy" : v < 0 ? "pl660-sell" : undefined}>{v > 0 ? "▲ +" : v < 0 ? "▼ −" : ""}{nf(Math.abs(v), 2)}%</span>;
}

export function ListRow({ to, name, value, small, right, lead }: { to: string; name: string; value: ReactNode; small: ReactNode; right?: ReactNode; /** a tick box before the row (Compare) */ lead?: ReactNode }) {
  return (
    <li className={"pl660-it" + (lead ? " lp660-ticked" : "")}>{lead}
      <Link className="pl660-row lp660-row" to={to}>
        <span className="pl660-l"><b>{name}</b><b className="pl660-n">{value}</b></span>
        <span className="pl660-l pl660-s"><span>{small}</span>{right != null && <span className="pl660-n">{right}</span>}</span>
      </Link>
    </li>);
}
