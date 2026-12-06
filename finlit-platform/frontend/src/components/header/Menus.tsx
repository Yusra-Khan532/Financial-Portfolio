// Task #553 (HEADER-SPEC "Menus (computer)", Header.dc.html): one header menu: its 40 px button (chevron that turns over when open; the section of the
// current page in weight 600 with the 2 px gold underline) and its panel (columns of groups, rows with their 32 px icon tile and badges, and the footer
// line: the menu's one-liner, or the hovered or focused row's description). Hover intent and the click guard live in nav/useMenuIntent ("top:" ids).
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { isNew, type HeaderGroup, type HeaderMenu as Menu, type NavItem } from "../../lib/nav";
import { HIcon, ModelMark, OWN_MODEL_LABEL } from "./icons";
import { loadPlans, planLine, planMeta, plansLine, plansNow, type PlanRow, type PlansInfo } from "./plansMenu";
import { useMenuReader } from "./shared";
import type { PlanKey } from "../../lib/auth";

export type Foot = { label: string; sub: string } | null;

/** The rows of a panel, in reading order, for the arrow keys. */
const rowsOf = (el: HTMLElement | null) => [...(el?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])];

/** Arrow keys inside an open panel: Up / Down move row by row, Left / Right to the next column's row at the same place, Home / End; Esc is the header's. */
export function panelKeys(e: React.KeyboardEvent<HTMLElement>, panel: HTMLElement | null) {
  const rows = rowsOf(panel), at = rows.indexOf(document.activeElement as HTMLElement);
  if (!rows.length) return;
  const go = (n: number) => { e.preventDefault(); rows[(n + rows.length) % rows.length]?.focus(); };
  if (e.key === "ArrowDown") go(at + 1);
  else if (e.key === "ArrowUp") go(at < 0 ? rows.length - 1 : at - 1);
  else if (e.key === "Home") go(0);
  else if (e.key === "End") go(rows.length - 1);
  else if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    const cols = [...(panel?.querySelectorAll<HTMLElement>(".flh-col") ?? [])];
    if (cols.length < 2) return;
    const ci = Math.max(0, cols.findIndex((c) => c.contains(document.activeElement)));
    const inCol = rowsOf(cols[ci]).indexOf(document.activeElement as HTMLElement);
    const next = cols[(ci + (e.key === "ArrowRight" ? 1 : -1) + cols.length) % cols.length];
    const r = rowsOf(next);
    if (r.length) { e.preventDefault(); r[Math.min(Math.max(inCol, 0), r.length - 1)].focus(); }
  }
}

function Badges({ it, lockPill, count }: { it: NavItem; lockPill: boolean; count?: number }) {
  return <>
    {it.model && <ModelMark />}
    {it.gold && lockPill && <span className="flh-pill flh-pill-gold" title="Gold plan">GOLD</span>}
    {isNew(it) && <span className="flh-pill flh-pill-new">NEW</span>}
    {!!count && count > 0 && <span className="flh-count" aria-label={`${count} new`}>{count > 99 ? "99+" : count}</span>}
  </>;
}

/** One row: a real link (middle-click and "open in a new tab" work), aria-current on the current page's row. */
export function MenuRow({ it, current, onFoot, onPick, count }: { it: NavItem; current: boolean; onFoot: (f: Foot) => void; onPick: () => void; count?: number }) {
  const { lockPill } = useMenuReader();
  const foot = () => onFoot({ label: it.label, sub: it.sub });
  return <Link to={it.to} role="menuitem" className={"flh-i" + (current ? " is-cur" : "")} aria-current={current ? "page" : undefined} onMouseEnter={foot} onFocus={foot}
    onClick={(e) => { if (!(e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1)) onPick(); }}>
    <span className="flh-it" aria-hidden="true"><HIcon name={it.icon} size={16} /></span>
    <span className="flh-il">{it.label}<Badges it={it} lockPill={lockPill} count={count} /></span>
    <span className="flh-sr">{it.sub}</span>
  </Link>;
}

function Group({ g, id, here, counts, onFoot, onPick }: { g: HeaderGroup; id: string; here: string | null; counts: Record<string, number>; onFoot: (f: Foot) => void; onPick: () => void }) {
  const { shown } = useMenuReader();
  const items = g.items.filter(shown);
  if (!items.length) return null;
  const hid = g.title ? id : undefined;
  return <div className={"flh-grp" + (g.highlight ? " is-hl" : "")} role="group" aria-labelledby={hid} aria-label={g.title ? undefined : "Dashboard"}>
    {g.title && <span role="none" id={hid} className="flh-gt">{g.title}{g.badge && <span className="flh-move">{g.badge}</span>}</span>}
    {items.map((it) => <MenuRow key={it.label} it={it} current={here === it.to && it.label !== "Mutual Fund Score"} onFoot={onFoot} onPick={onPick} count={counts[it.to]} />)}
  </div>;
}

/** The Plans menu's rows: a 10 px dot in the plan's colour, the member's own plan highlighted with YOUR PLAN, the price at the right with prices on. */
function PlanRowLink({ r, info, mine, onFoot, onPick }: { r: PlanRow; info: PlansInfo; mine: boolean; onFoot: (f: Foot) => void; onPick: () => void }) {
  const sub = planLine(r, info), meta = planMeta(r);
  const foot = () => onFoot({ label: r.name, sub });
  return <Link to="/plans" role="menuitem" className={"flh-i" + (mine ? " is-mine" : "")} onMouseEnter={foot} onFocus={foot} onClick={onPick} data-plan={r.key}>
    <span className="flh-it" aria-hidden="true"><span className="flh-dot" data-plan={r.key} /></span>
    <span className="flh-il">{r.name}{mine && <span className="flh-pill flh-pill-new">YOUR PLAN</span>}</span>
    {meta && <span className="flh-meta">{meta}</span>}
    <span className="flh-sr">{sub}</span>
  </Link>;
}

export const CHOOSE: NavItem[] = [
  // task #553: the tool total is the plan data's (PLANS.n), never a typed number; until the data is in, the line names no number
  { to: "/plans", label: "Compare all plans", sub: "Every plan against every tool, side by side", icon: "table" },
  { to: "/plans", label: "Add-ons", sub: "Buy just the one tool you need, on any plan", icon: "spark" },
  { to: "/faq", label: "FAQs", sub: "Prices, GST, billing and switching plans", icon: "notes" },
];
/** "Compare all plans" names the total from the plan data once it is in. */
export const chooseRows = (info: PlansInfo | null): NavItem[] => CHOOSE.map((c, n) => (n === 0 && info ? { ...c, sub: `Every plan against all ${info.total} tools, side by side` } : c));

export function usePlans(on: boolean): PlansInfo | null {
  const [info, setInfo] = useState<PlansInfo | null>(plansNow);
  useEffect(() => { if (on && !info) { let live = true; loadPlans().then((p) => { if (live) setInfo(p); }).catch(() => undefined); return () => { live = false; }; } }, [on, info]);
  return info;
}

function PlansCols({ here, myPlan, onFoot, onPick }: { here: string | null; myPlan: PlanKey | null; onFoot: (f: Foot) => void; onPick: () => void }) {
  const info = usePlans(true);
  const col = (title: string, id: string, rows: PlanRow[]) => <div className="flh-col"><div className="flh-grp" role="group" aria-labelledby={id}>
    <span role="none" id={id} className="flh-gt">{title}</span>
    {info ? rows.map((r) => <PlanRowLink key={r.key} r={r} info={info} mine={myPlan === r.key} onFoot={onFoot} onPick={onPick} />) : <span className="flh-wait" role="none">Loading the plans…</span>}
  </div></div>;
  return <>
    {col("Standard plans", "flh-g-std", info?.standard ?? [])}
    {col("Plans for one need", "flh-g-one", info?.oneNeed ?? [])}
    <div className="flh-col"><div className="flh-grp" role="group" aria-labelledby="flh-g-choose"><span role="none" id="flh-g-choose" className="flh-gt">Choose a plan</span>
      {chooseRows(info).map((c) => <MenuRow key={c.label} it={c} current={(c.label === "Compare all plans" && here === "/plans") || (c.label === "FAQs" && here === "/faq")} onFoot={onFoot} onPick={onPick} />)}
    </div></div>
  </>;
}

/** The panel: kept inside the window (12 px from each edge) when its json placement would cross it. */
export function MenuPanel({ m, btn, here, counts, onPick, onKeys, myPlan }: { m: Menu; btn: HTMLElement | null; here: string | null; counts: Record<string, number>; onPick: () => void;
  onKeys: (e: React.KeyboardEvent<HTMLDivElement>) => void; myPlan: PlanKey | null }) {
  const box = useRef<HTMLDivElement>(null);
  const [place, setPlace] = useState<{ left: number; width: number } | null>(null);
  const [foot, setFoot] = useState<Foot>(null);
  useLayoutEffect(() => {
    const wrap = btn?.parentElement;
    if (!wrap) return;
    const r = wrap.getBoundingClientRect(), vw = document.documentElement.clientWidth || innerWidth;
    const width = Math.min(m.width, vw - 24);
    const left = Math.max(12, Math.min(r.left + m.left, vw - 12 - width));
    setPlace({ left: left - r.left, width });
  }, [btn, m]);
  const own = m.cols.flat().some((g) => g.items.some((it) => it.model));
  const line = m.plans ? plansLine() : m.line;
  const shownFoot = foot ?? { label: m.label, sub: line };
  return <div ref={box} className="flh-pnl" data-menu={m.id} style={place ? { left: place.left, width: place.width } : { visibility: "hidden", width: m.width }} onKeyDown={onKeys}
    onMouseLeave={() => setFoot(null)}>
    <div className="flh-cols" role="menu" aria-label={m.label} style={{ gridTemplateColumns: `repeat(${m.plans ? 3 : m.cols.length}, minmax(0, 1fr))` }}>
      {m.plans ? <PlansCols here={here} myPlan={myPlan} onFoot={setFoot} onPick={onPick} />
        : m.cols.map((gs, ci) => <div className="flh-col" key={ci}>{gs.map((g, gi) => <Group key={gi} g={g} id={`flh-g-${m.id}-${ci}-${gi}`} here={here} counts={counts} onFoot={setFoot} onPick={onPick} />)}</div>)}
    </div>
    <div className="flh-foot">
      <p aria-live="off"><strong>{shownFoot.label}:</strong> {shownFoot.sub}</p>
      {own && <span className="flh-own-key"><ModelMark label={false} />{OWN_MODEL_LABEL}</span>}
      {m.movedOut && <MovedOut />}
    </div>
  </div>;
}

/** Markets' footer button (screenshot 08): opens Research, where the two sector pages now sit. */
export const OPEN_RESEARCH = "finlit:hdr-open-research";
function MovedOut() {
  return <button type="button" className="flh-b flh-moved" onClick={() => dispatchEvent(new Event(OPEN_RESEARCH))}>Sector Pulse and Sector Rotation are now in Research →</button>;
}
