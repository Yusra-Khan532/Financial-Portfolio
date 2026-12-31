// Task #553 (HEADER-SPEC "Menus (computer)", Header.dc.html): one header menu: its 40 px button (chevron that turns over when open; the section of the
// current page in weight 600 with the 2 px line on the bar's edge) and its panel (columns of groups, rows with their 24 px icon and marks, and, only where
// it tells this reader something, a foot: what the marks mean, the plans, related pages). Hover intent and the click guard live in nav/useMenuIntent ("top:" ids).
import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router";
import { DASHBOARD, type HeaderGroup, type HeaderMenu as Menu, type NavItem } from "../../lib/nav";
import { PAGES } from "../../lib/navMenu";
import { Crown, Row, usePins } from "../nav/Row";
import { PageIcon, PlanIcon } from "../nav/pageIcons";
import { openSearch } from "../nav/parts";
import { ModelMark, OWN_MODEL_LABEL } from "./icons";
import { loadPlans, planLine, planMeta, plansNow, type PlanRow, type PlansInfo } from "./plansMenu";
import { useMenuReader } from "./shared";
import type { PlanKey } from "../../lib/auth";
import { visits } from "../../lib/recentVisits";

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

/** One group: its heading (left out where the menu's own name says it) and its rows, each with the few words that say what the page is for. */
function Group({ g, title = g.title, id, here, counts, onPick }: { g: HeaderGroup; /** a heading for a group the menu's own name says, when another column stands beside it */ title?: string; id: string; here: string | null; counts: Record<string, number>; onPick: () => void }) {
  const { shown } = useMenuReader();
  const items = g.items.filter(shown);
  if (!items.length) return null;
  return <div className="flh-grp" role="group" aria-labelledby={title ? id : undefined}>
    {title && <span role="none" id={id} className="flh-gt">{title}</span>}
    {items.map((it) => <Row key={it.label} it={it} big role="menuitem" current={here === it.to && it.label !== "Mutual Fund Score"} count={counts[it.to]} onPick={onPick} pin={it.label !== "Mutual Fund Score"} />)}
  </div>;
}

/** A plan's row: its icon, its name, the reader's own plan named, the price at the right once prices are on; what it opens is behind the (i). */
const PlanLine = ({ r, info, mine, onPick }: { r: PlanRow; info: PlansInfo; mine: boolean; onPick: () => void }) => {
  const meta = planMeta(r);
  return <Row it={{ to: "/plans", label: r.name, sub: planLine(r, info), icon: "crown" }} big role="menuitem" pin={false} current={mine} onPick={onPick} icon={<PlanIcon plan={r.key} />}
    tail={<>{mine && <em className="nv-t is-new">Your plan</em>}{meta && <em className="nv-t">{meta}</em>}</>} />;
};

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

function PlansCols({ here, myPlan, onPick }: { here: string | null; myPlan: PlanKey | null; onPick: () => void }) {
  const info = usePlans(true);
  const col = (title: string, id: string, rows: PlanRow[]) => <div className="flh-col"><div className="flh-grp" role="group" aria-labelledby={id}>
    <span role="none" id={id} className="flh-gt">{title}</span>
    {info ? rows.map((r) => <PlanLine key={r.key} r={r} info={info} mine={myPlan === r.key} onPick={onPick} />) : <span className="flh-wait" role="none">Loading the plans…</span>}
  </div></div>;
  return <>
    {col("Full plans", "flh-g-std", info?.standard ?? [])}
    {col("Plans for one need", "flh-g-one", info?.oneNeed ?? [])}
    <div className="flh-col"><div className="flh-grp" role="group" aria-labelledby="flh-g-choose"><span role="none" id="flh-g-choose" className="flh-gt">Choose a plan</span>
      {chooseRows(info).map((c) => <Row key={c.label} it={c} big role="menuitem" pin={false} current={(c.label === "Compare all plans" && here === "/plans") || (c.label === "FAQs" && here === "/faq")} onPick={onPick} />)}
    </div></div>
  </>;
}

/** Research: open a company without leaving the menu: the search, then the companies opened last on this device (not the one on screen). */
function OpenCompany({ onPick }: { onPick: () => void }) {
  const { pathname } = useLocation();
  const [list] = useState(() => visits.get().filter((v) => v.k === "stock" && v.name));
  return <div className="flh-recent" role="group" aria-labelledby="flh-g-recent">
    <span role="none" id="flh-g-recent" className="flh-gt">Open a company</span>
    <div className="flh-rl"><button type="button" className="flh-b" role="menuitem" onClick={() => { onPick(); openSearch("all"); }}><PageIcon to="#search" />Search by name</button>
      {list.filter((v) => pathname !== "/stocks/" + v.id).slice(0, 3).map((v) => <Link key={v.id} to={"/stocks/" + encodeURIComponent(v.id)} role="menuitem" onClick={onPick}>{v.name}</Link>)}</div>
  </div>;
}

/** The room each menu's panel takes: its width, kept 12 px inside the window, and its left edge from its button. */
export function panelPlace(m: Pick<Menu, "width" | "left">, btn: HTMLElement, home: HTMLElement) {
  const r = btn.getBoundingClientRect(), h = home.getBoundingClientRect(), vw = document.documentElement.clientWidth || innerWidth, width = Math.min(m.width, vw - 24);
  return { left: Math.round(Math.max(12, Math.min(r.left + m.left, vw - 12 - width))) - h.left, width };   // on a whole pixel, so the icons stay sharp
}

/** What a menu holds: its columns, its pins or its way to a company, and one short line of marks where the reader needs them. */
export function MenuBody({ m, here, counts, onPick, onKeys, myPlan }: { m: Menu; here: string | null; counts: Record<string, number>; onPick: () => void;
  onKeys: (e: React.KeyboardEvent<HTMLDivElement>) => void; myPlan: PlanKey | null }) {
  const { member, lockPill } = useMenuReader();
  const { pins } = usePins();
  const pinned = m.id === "mine" ? pins.map((to) => (to === DASHBOARD.to ? DASHBOARD : PAGES.find((p) => p.to === to))).filter((x): x is NavItem => !!x) : [];
  const items = m.cols.flat().flatMap((g) => g.items), own = items.some((it) => it.model), gold = lockPill && items.some((it) => it.gold);
  return <div className="flh-pnl" data-menu={m.id} onKeyDown={onKeys}>
    <div className="flh-cols" role="menu" aria-label={m.label} data-cols={m.plans ? 3 : m.cols.length + (pinned.length ? 1 : 0)}>
      {m.plans ? <PlansCols here={here} myPlan={myPlan} onPick={onPick} />
        : m.cols.map((gs, ci) => <div className="flh-col" key={ci}>{gs.map((g, gi) => <Group key={gi} g={g} title={pinned.length ? g.title ?? "Your pages" : g.title} id={`flh-g-${m.id}-${ci}-${gi}`} here={here} counts={counts} onPick={onPick} />)}</div>)}
      {m.id === "research" && <OpenCompany onPick={onPick} />}
      {pinned.length > 0 && <div className="flh-col is-pins"><div className="flh-grp" role="group" aria-labelledby="flh-g-pins"><span role="none" id="flh-g-pins" className="flh-gt">Pinned</span>
        {pinned.map((it) => <Row key={"pin:" + it.to} it={it} big role="menuitem" current={false} onPick={onPick} />)}</div></div>}
    </div>
    {m.id === "mine" && !member ? <div className="flh-foot is-in"><Link to="/login?mode=signup" className="flh-btn flh-free" onClick={onPick}>Start free</Link><Link to="/login" className="flh-fl" onClick={onPick}>Sign in</Link></div>
      : (gold || m.movedOut) && <div className="flh-foot">
        {own && gold && <span className="flh-own-key"><ModelMark label={false} />{OWN_MODEL_LABEL}</span>}
        {gold && <span className="flh-own-key"><Crown />Gold plan</span>}
        {gold && <Link to="/plans" className="flh-fl" onClick={onPick}>See the plans</Link>}
        {m.movedOut && <span className="flh-also">Also see <Link to="/sectors" className="flh-fl" onClick={onPick}>Sector Pulse</Link><Link to="/sectors/rotation" className="flh-fl" onClick={onPick}>Sector Rotation</Link></span>}
      </div>}
  </div>;
}
