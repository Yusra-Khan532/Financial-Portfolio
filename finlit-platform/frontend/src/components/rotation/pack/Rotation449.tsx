// Sector Rotation, developer file 43 (task #449, 28 Nov 2026): the simpler page. The step bar (01 §1), the ⋯ menu and its panel (01 §3), What the labels mean
// (04 §4), the wallet mark (04 §1), things to know as a quiet list or a pill (01 §4), the first-visit line, For you this week and the no-shares row (02 §1), the
// short Your sectors view (02 §2), What happened next one box at a time (02 §5), the technical chips and the sector list (04 §3, §5). Rules and sentences:
// lib/rotation449.ts. Styles: styles/rotation-449.css (r49- prefix, scoped to the page). Describes past prices; never advice.
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent as RKE, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router";
import { prefs, usePrefs } from "../../../lib/prefs";
import { BOX, keyOf, short, type Card } from "../../../lib/pulsePack";
import { bothPages, rankLine, stayWords } from "../../../lib/yourSectors";
import type { RotationMap, RotationRow } from "../../../lib/rotation";
import type { GroupRow } from "../../../lib/sectors";
import { BOXES, lastMonth, lastWeekBox, type Box } from "../../../lib/rotationPack";
import { useBarTips } from "../../sectors/pack/TodayBrief";
import { useMoreToTheRight } from "../../sectors/pack/Steps";
import type { WhatNext } from "../../../lib/rotation332";
import { gl } from "../../../lib/groupWords";
import {
  boxStay, forYouSentence, nextSentence, noun, pctText, peerLine, yourLead, yourParts, type CountBy, pulseWord, stepsFor, techBand, typicalStay, type ForYou, type Step, type StepId,
  valueNote, type ValueBasis,
} from "../../../lib/rotation449";
import { BoxChip, MoreText, SECTOR_KIND_WORD, Tip } from "../../sectors/pack/Common";
import { capFirst } from "../../../lib/dots";

// ------------------------------------------------------------------------------------------------ the wallet mark (04 §1)
/** "In your portfolio": a 20 px gold circle with the side menu's Portfolio icon, an inline box after the name (it can never sit alone on a line).
 *  Mid-sentence it is spoken as "The wallet mark". `small`: the 13 px icon before a "My sectors" filter label. */
export function Wallet({ spoken = false, small = false }: { spoken?: boolean; small?: boolean }) {
  if (small) return <span className="r49-wal-s" aria-hidden="true" />;
  return <span className="r49-wal" role="img" aria-label={spoken ? "The wallet mark" : "In your portfolio"} title="In your portfolio" />;
}

/** "**bold**" markers in a sentence as <b>. */
export const Bold = ({ text }: { text: string }) => <>{text.split(/\*\*/).map((x, i) => (i % 2 ? <b key={i}>{x}</b> : x))}</>;

// ------------------------------------------------------------------------------------------------ the ⋯ menu and its panel (01 §3)
const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';
export type MoreItem = { key: string; label: string; content: ReactNode };

function Panel({ title, onClose, children, back }: { title: string; onClose: () => void; children: ReactNode; back: HTMLElement | null }) {
  const box = useRef<HTMLDivElement>(null), id = "r49-pn-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";                                      // the page behind does not scroll
    (box.current?.querySelector<HTMLElement>(FOCUSABLE) ?? box.current)?.focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); onClose(); return; }
      if (e.key !== "Tab" || !box.current) return;
      const f = [...box.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      if (!f.length) return;
      const a = f[0], z = f[f.length - 1];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
      else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
    };
    addEventListener("keydown", key);
    return () => { removeEventListener("keydown", key); document.body.style.overflow = prev; back?.focus(); };
  }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  return createPortal(
    <div className="r49-bg" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={box} className="r49-panel sx sp rp sx-new" role="dialog" aria-modal="true" aria-labelledby={id} tabIndex={-1}>
        <div className="r49-panel-h"><h2 id={id}>{title}</h2><button type="button" className="r49-x" aria-label="Close" onClick={onClose}>×</button></div>
        <div className="r49-panel-b">{children}</div>
      </div>
    </div>, document.body);
}

/** The round ⋯ button after Find; `ask` opens an item from elsewhere on the page (the first-visit line opens What the labels mean). */
export function MoreMenu({ items, ask, onAsked }: { items: MoreItem[]; ask?: string | null; onAsked?: () => void }) {
  const [menu, setMenu] = useState(false), [cur, setCur] = useState<string | null>(null);
  const btn = useRef<HTMLButtonElement>(null), list = useRef<HTMLUListElement>(null), back = useRef<HTMLElement | null>(null);
  const id = "r49-m-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => { if (ask && items.some((i) => i.key === ask)) { back.current = document.activeElement as HTMLElement; setCur(ask); onAsked?.(); } }, [ask]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!menu) return;
    list.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus();
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !list.current?.contains(t)) setMenu(false); };
    addEventListener("mousedown", away);
    return () => removeEventListener("mousedown", away);
  }, [menu]);
  const onKey = (e: RKE) => {
    const f = [...(list.current?.querySelectorAll<HTMLElement>("[role=menuitem]") ?? [])], i = f.indexOf(document.activeElement as HTMLElement);
    if (e.key === "Escape") { e.preventDefault(); setMenu(false); btn.current?.focus(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); f[(i + 1) % f.length]?.focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); f[(i - 1 + f.length) % f.length]?.focus(); }
    else if (e.key === "Home") { e.preventDefault(); f[0]?.focus(); }
    else if (e.key === "End") { e.preventDefault(); f[f.length - 1]?.focus(); }
    else if (e.key === "Tab") setMenu(false);
  };
  const item = items.find((i) => i.key === cur);
  return (
    <div className="r49-more">
      <button type="button" ref={btn} className="r49-more-b" aria-haspopup="menu" aria-expanded={menu} aria-controls={id}
        aria-label={`More on this page: ${items.map((i) => i.label).join(", ")}`} title="More on this page" onClick={() => setMenu((v) => !v)}>⋯</button>
      {menu && <ul ref={list} id={id} className="r49-more-l" role="menu" aria-label="More on this page" onKeyDown={onKey}>
        {items.map((i) => <li key={i.key} role="none"><button type="button" role="menuitem" onClick={() => { back.current = btn.current; setMenu(false); setCur(i.key); }}>{i.label}</button></li>)}
      </ul>}
      {item && <Panel title={item.label} onClose={() => setCur(null)} back={back.current ?? btn.current}>{item.content}</Panel>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ What the labels mean (04 §4; Rotation's two main parts first)
export function LabelsCard({ sectors }: { sectors: boolean }) {
  const n = sectors ? "sector" : "group", ns = sectors ? "sectors" : "groups", an = (w: string) => (/^[aeiou]/i.test(w) ? "an " : "a ") + w;
  const T = ({ rows }: { rows: [ReactNode, string][] }) => <table className="r49-lt"><thead><tr><th scope="col">Label</th><th scope="col">Meaning</th></tr></thead><tbody>{rows.map(([k, v], i) => <tr key={i}><td>{k}</td><td>{v}</td></tr>)}</tbody></table>;
  return (
    <div className="r49-labels">
      <p className="r49-lead">Every label on Sector Pulse and Sector Rotation, in plain words. They describe past prices, not what to buy or sell.</p>
      <h3 aria-level={3}>Sector Rotation: 6 months and the last month.</h3>
      <p>Is the {n} ahead of the average group (all {ns} with a reading, counted equally)? Each {n} sits in one of four boxes.</p>
      <T rows={[
        [<BoxChip corner="ahead_gaining" />, "Ahead of the average group over 6 months, and still gaining on it over the last month."],
        [<BoxChip corner="ahead_slowing" />, "Ahead of the average group over 6 months, but behind it over the last month."],
        [<BoxChip corner="behind_gaining" />, "Behind the average group over 6 months, but ahead of it over the last month."],
        [<BoxChip corner="behind_slipping" />, "Behind the average group over 6 months, and still losing ground over the last month."],
        [<b>Most · Some · Few</b>, "Taking part: how many of its stocks are above their medium-term trend. A lead most stocks share is broad."],
        [<b>+5% / −5%</b>, "How much better (+) or worse (−) than the average group over that time."],
      ]} />
      <h3 aria-level={3}>Sector Pulse: the last few weeks.</h3>
      <p>Are most of {an(n)}'s stocks rising? Each {n} has one of these states.</p>
      <T rows={[
        [<b>Rising together</b>, `Most of the ${n}'s stocks are above their short, medium and longer-term price levels. The rise is broad, not carried by a few names.`],
        [<b>Bouncing back</b>, `After a fall, most of the ${n}'s stocks turned up together within a few days. It is the first sign of a recovery, and it can still fade.`],
        [<b>Bouncing back after a deep fall</b>, `The same broad bounce, but after a deep fall in which almost every stock in the ${n} hit a new low.`],
        [<b>Losing steam</b>, `A bounce or a rise that is losing support: fewer of the ${n}'s stocks are still going up.`],
        [<b>Below trend</b>, `Most of the ${n}'s stocks have fallen below their usual price level, and they have not turned up together yet.`],
        [<b>Early sign</b>, "Still below trend, but most of its stocks are already above their short trend: a bounce may be forming."],
      ]} />
      <h3 aria-level={3}>Your shares against their own {n}.</h3>
      <p>Each share is compared with the other stocks in its own {n} over 6 months.</p>
      <T rows={[[<span className="r49-peer r49-peer-leader">Leader</span>, "Ahead of most of them."], [<span className="r49-peer r49-peer-inline">In line</span>, "In the middle."],
        [<span className="r49-peer r49-peer-laggard">Laggard</span>, "Behind most of them."], [<span className="r49-peer r49-peer-none">No label</span>, "Too few comparable stocks to say."]]} />
      <h3 aria-level={3}>Other labels</h3>
      <T rows={[
        [<><Wallet /> In your portfolio</>, `${an(n)[0].toUpperCase() + an(n).slice(1)} or a stock you hold shares in.`],
        [<b>Strong · Early</b>, `Standout stocks: at a new 1-year high while their ${n} is still well below its own high. Strong: the ${n} is far below its high. Early: a little less far.`],
        [<b>Results: Ahead · In line · Behind</b>, "How the companies' latest quarter compares with the typical listed company: Ahead when both revenue and profit grew faster, Behind when both grew slower, else In line."],
        [<b>Prism</b>, "FinLit's rating of a company's business. It is about the business, not the share price."],
      ]} />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ things to know (01 §4)
// the sector pages' calmer note kinds (dev-47 G7, task #537): Worth watching and Heads-up; the dots (colours) stay
const KIND: Record<Card["kind"], { dot: string; word: string }> = { good: { dot: "good", word: SECTOR_KIND_WORD.good }, watch: { dot: "watch", word: SECTOR_KIND_WORD.watch }, insight: { dot: "info", word: SECTOR_KIND_WORD.insight }, warning: { dot: "bad", word: SECTOR_KIND_WORD.warning } };
/** On Today: one row per card (dot, kind in small capitals, title, ▸); a row opens its text; "Open all" / "Close all" with two or more. */
export function QuietList({ items, label = "Things to know" }: { items: Card[]; label?: string }) {
  const [open, setOpen] = useState<Set<number>>(() => new Set());
  if (!items.length) return null;
  const all = open.size === items.length;
  const flip = (i: number) => setOpen((o) => { const n = new Set(o); if (n.has(i)) n.delete(i); else n.add(i); return n; });
  return (
    <div className="r49-ql" role="group" aria-label={label}>
      {items.length > 1 && <div className="r49-ql-top"><button type="button" className="r49-ql-all" onClick={() => setOpen(all ? new Set() : new Set(items.map((_, i) => i)))}>{all ? "Close all" : "Open all"}</button></div>}
      <ul>{items.map((c, i) => (
        <li key={c.title} className={"r49-ql-r r49-k-" + KIND[c.kind].dot}>
          <button type="button" className="r49-ql-b" aria-expanded={open.has(i)} onClick={() => flip(i)}>
            <i className="r49-dot" aria-hidden="true" /><span className="r49-ql-k">{KIND[c.kind].word}</span><b className="r49-ql-t">{c.title.replace("{more}", "")}</b><span className="r49-ql-ar" aria-hidden="true">{open.has(i) ? "▾" : "▸"}</span>
          </button>
          {open.has(i) && <p className="r49-ql-x"><MoreText text={c.text} more={c.more} /></p>}
        </li>))}</ul>
    </div>
  );
}
/** Everywhere else: "N things to know" with one dot per card; a small popover with the same list, titled, with a ×. */
export function TtkPill({ items }: { items: Card[] }) {
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null), pop = useRef<HTMLDivElement>(null), id = "r49-t-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !pop.current?.contains(t)) setOpen(false); };
    addEventListener("keydown", key); addEventListener("mousedown", away);
    return () => { removeEventListener("keydown", key); removeEventListener("mousedown", away); };
  }, [open]);
  if (!items.length) return null;
  const word = items.length === 1 ? "One thing to know" : `${items.length} things to know`;
  return (
    <span className="r49-ttk">
      <button type="button" ref={btn} className="r49-ttk-b" aria-expanded={open} aria-controls={id} onClick={() => setOpen((v) => !v)}>
        <span className="r49-ttk-dots" aria-hidden="true">{items.map((c, i) => <i key={i} className={"r49-dot r49-k-" + KIND[c.kind].dot} />)}</span>{items.length === 1 ? "1 thing to know" : word}
      </button>
      {open && <div ref={pop} id={id} className="r49-ttk-pop" role="dialog" aria-label={word}>
        <div className="r49-ttk-h"><b>{word}</b><button type="button" className="r49-x" aria-label="Close" onClick={() => { setOpen(false); btn.current?.focus(); }}>×</button></div>
        <QuietList items={items} label={word} />
      </div>}
    </span>
  );
}

// ------------------------------------------------------------------------------------------------ the step bar (01 §1)
export function StepBar({ steps, cur, all, dots, onGo, onAll }: { steps: Step[]; cur: StepId; all: boolean; dots: Set<StepId>; onGo: (s: StepId) => void; onAll: () => void }) {
  const ol = useRef<HTMLOListElement>(null);
  const i = Math.max(0, steps.findIndex((s) => s.id === cur));
  // phones: the bar scrolls sideways; keep the current step in the middle
  useEffect(() => { const b = ol.current?.querySelector<HTMLElement>('[aria-current="step"]'); const l = ol.current; if (b && l && l.scrollWidth > l.clientWidth) l.scrollTo({ left: b.offsetLeft - (l.clientWidth - b.offsetWidth) / 2 }); }, [cur]);
  const key = (e: RKE) => {
    let n = -1;
    if (e.key === "ArrowRight") n = Math.min(steps.length - 1, i + 1); else if (e.key === "ArrowLeft") n = Math.max(0, i - 1);
    else if (e.key === "Home") n = 0; else if (e.key === "End") n = steps.length - 1;
    if (n < 0) return;
    e.preventDefault(); onGo(steps[n].id);
    requestAnimationFrame(() => ol.current?.querySelector<HTMLElement>(`[data-step="${steps[n].id}"]`)?.focus());
  };
  const more = useMoreToTheRight(ol, steps.length);   // task #542 (item 48): fade the right edge while steps are out of view
  const skip = () => { const h = document.querySelector<HTMLElement>(`[data-r49-step="${cur}"] h2`); if (h) { h.tabIndex = -1; h.focus(); } };
  return (
    <div className="r49-bar-w">
      <nav className="r49-bar" aria-label="Steps on this page">
        <a href={`#r49-${cur}`} className="r49-skip" onClick={(e) => { e.preventDefault(); skip(); }}>Skip to this step</a>
        <ol ref={ol} className={"r49-steps" + (more ? " is-ovf" : "")} onKeyDown={key}>
          {steps.map((s, k) => { const on = s.id === cur, nw = dots.has(s.id), first = k > 0 && !s.quick && steps[k - 1].quick; return (
            <li key={s.id} className="r49-st-li">
              {k > 0 && (first ? <span className="r49-deeper" aria-hidden="true">Go deeper</span> : <span className="r49-ar" aria-hidden="true">→</span>)}
              <button type="button" data-step={s.id} className={"r49-st" + (on ? " on" : "")} aria-current={on ? "step" : undefined} tabIndex={s.id === cur ? 0 : -1}
                aria-label={`${k + 1} ${s.label}${nw ? ", new since your last visit" : ""}`} title={nw ? "New since your last visit" : undefined} onClick={() => onGo(s.id)}>
                <span className="r49-st-n" aria-hidden="true">{k + 1}</span><span aria-hidden="true">{s.label}</span>{nw && <i className="r49-new" aria-hidden="true" />}
              </button></li>); })}
        </ol>
        <button type="button" className="r49-allb" aria-pressed={all} onClick={onAll}>{all ? "One section at a time" : "All sections"}</button>
      </nav>
      {dots.size > 0 && <p className="r49-legend"><i className="r49-new" aria-hidden="true" /> New since your last visit</p>}
    </div>
  );
}
/** The previous and next row at the end of a step. */
export function StepFoot({ steps, id, onGo }: { steps: Step[]; id: StepId; onGo: (s: StepId) => void }) {
  const k = steps.findIndex((s) => s.id === id);
  if (k < 0) return null;
  const prev = steps[k - 1], next = steps[k + 1], lastQuick = steps[k].quick && next && !next.quick;
  return (
    <div className="r49-foot">
      {prev ? <button type="button" className="r49-fb" onClick={() => onGo(prev.id)}>← {k} {prev.label}</button> : <span />}
      {lastQuick && <p className="r49-quick"><b>That's the quick check.</b> The steps after this cover the whole market, for when you have more time.</p>}
      {next ? <button type="button" className="r49-fb r49-fb-n" onClick={() => onGo(next.id)}>{lastQuick ? "Go deeper: " : "Next: "}{k + 2} {next.label} →</button>
        : <button type="button" className="r49-fb r49-fb-n" onClick={() => onGo(steps[0].id)}>Back to 1 {steps[0].label} ↑</button>}
    </div>
  );
}
export { stepsFor };

// task #537 (T1, T9): the first-visit line and the no-shares row became TwoSpans and Invite (components/sectors/pack/TodayBrief.tsx)

// ------------------------------------------------------------------------------------------------ share pills with peer labels (04 §2)
/** `name` (task #537, J4): the company's short name, shown on hover; the chip itself is the ticker only. */
export type ShareInfo = { sym: string; peer: string | null; name?: string };
const PEER_ORDER: Record<string, number> = { Leader: 0, "In line": 1, Laggard: 2 };
export function SharePills({ list, max = 4 }: { list: ShareInfo[]; max?: number }) {
  const [all, setAll] = useState(false);
  const sorted = [...list].sort((a, b) => (PEER_ORDER[a.peer ?? ""] ?? 3) - (PEER_ORDER[b.peer ?? ""] ?? 3) || a.sym.localeCompare(b.sym));
  const shown = all ? sorted : sorted.slice(0, max);
  const cls = (p: string | null) => "r49-peer r49-peer-" + (p ? p.toLowerCase().replace(" ", "") : "none");
  return <span className="r49-pills">{shown.map((x) => <Link key={x.sym} to={`/stocks/${x.sym}`} className={cls(x.peer)} data-sym={x.sym} aria-label={`${x.sym}, ${x.peer ?? "no label"}`}
    title={`${x.name ?? x.sym} · ${x.peer ? `${x.peer} in its sector` : "No label in its sector"}`}>{x.sym}</Link>)}
    {sorted.length > max && <button type="button" className="r49-pmore" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `+${sorted.length - max} more ▾`}</button>}</span>;
}

// ------------------------------------------------------------------------------------------------ the one alert for all your sectors (02 §1)
/** The one alert for all your sectors (02 §1; file 42 line 86): a small dialog, "One alert for all 16 of your sectors", with two ticked boxes, "When one changes
 *  state on Sector Pulse" and "When one changes box on Sector Rotation". It is the same single setting as on Sector Pulse: each choice is the group's own alert in
 *  the member's preferences (prefs.sectorAlerts, `state|box:<view>:<slug>`), which the server sends after the Friday update and counts towards the weekly alert
 *  limit (finlit/sector_alerts.py). */
/** `short` (task #537, B11): in a toolbar the button reads "Alert me" ("Alert set ✓" once on); its accessible name keeps the whole sentence. */
export function AllAlert({ slugs, signedIn, sectors, short: inBar = false }: { slugs: string[]; signedIn: boolean; sectors: boolean; short?: boolean }) {
  const list = usePrefs().sectorAlerts ?? [], view = sectors ? "sectors" : "industries";
  const has = (k: "state" | "box") => slugs.length > 0 && slugs.every((s) => list.includes(`${k}:${view}:${s}`));
  const [open, setOpen] = useState(false), [pick, setPick] = useState({ state: true, box: true });
  const btn = useRef<HTMLButtonElement>(null), box = useRef<HTMLDivElement>(null), id = "r49-al-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  useEffect(() => {
    if (!open) return;
    box.current?.querySelector<HTMLElement>("input")?.focus();
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !box.current?.contains(t)) setOpen(false); };
    addEventListener("keydown", key); addEventListener("mousedown", away);
    return () => { removeEventListener("keydown", key); removeEventListener("mousedown", away); };
  }, [open]);
  const word = sectors ? "sectors" : "groups", on = has("state") || has("box");
  if (!signedIn) return <Link className="r49-alert" to="/login?next=/sectors/rotation" aria-label={inBar ? `Sign in to get an alert when your ${word} change` : undefined}><Bell />{inBar ? "Alert me" : `Sign in to get an alert when your ${word} change`}</Link>;
  const save = () => {
    const mine = new Set(slugs.flatMap((s) => [`state:${view}:${s}`, `box:${view}:${s}`]));
    const keep = list.filter((e) => !mine.has(e));
    const add = slugs.flatMap((s) => [...(pick.state ? [`state:${view}:${s}`] : []), ...(pick.box ? [`box:${view}:${s}`] : [])]);
    prefs.set({ sectorAlerts: [...keep, ...add] });
    setOpen(false); btn.current?.focus();
  };
  return (
    <span className="r49-al">
      <button type="button" ref={btn} className={"r49-alert" + (on ? " on" : "")} aria-expanded={open} aria-controls={id} disabled={!slugs.length}
        aria-label={inBar ? (on ? `Alert set for your ${word}` : `Get an alert when your ${word} change`) : undefined}
        onClick={() => { setPick({ state: on ? has("state") : true, box: on ? has("box") : true }); setOpen(!open); }}><Bell />{inBar ? (on ? "Alert set ✓" : "Alert me") : on ? `Alert set for your ${word}` : `Get an alert when your ${word} change`}</button>
      {open && <div ref={box} id={id} className="r49-al-pop" role="dialog" aria-labelledby={id + "-t"}>
        <p className="r49-al-t" id={id + "-t"}><b>One alert for all {slugs.length} of your {slugs.length === 1 ? word.slice(0, -1) : word}</b></p>
        <label><input type="checkbox" checked={pick.state} onChange={(e) => setPick({ ...pick, state: e.target.checked })} /> When one changes state on Sector Pulse</label>
        <label><input type="checkbox" checked={pick.box} onChange={(e) => setPick({ ...pick, box: e.target.checked })} /> When one changes box on Sector Rotation</label>
        <p className="r49-sm">Sent after the Friday update. It counts towards your weekly alert limit.</p>
        <span className="r49-al-b"><button type="button" className="r49-go" onClick={save}>Save</button><button type="button" className="r49-go2" onClick={() => { setOpen(false); btn.current?.focus(); }}>Cancel</button></span>
      </div>}
    </span>
  );
}
/** M8: one drawn bell. */
export const Bell = () => <svg className="r49-bell" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" /></svg>;

// ------------------------------------------------------------------------------------------------ For you this week (02 §1)
export function ForYouCard({ f, m, pulse, shares, nShares, alert, sectors, onAll, basis }: { f: ForYou; m: RotationMap; pulse: Map<string, GroupRow>; shares: Map<string, ShareInfo[]>; nShares: number; alert: ReactNode; sectors: boolean; onAll: () => void; basis?: ValueBasis }) {
  // task #537 (dev pack 47: T1, T9, J5, K9): the left half of Today. The verdict, the share of the portfolio in groups ahead of the average a week ago and now
  // (each bar answers on hover), the groups that changed box as rows (name, weight, was → now, your shares) and every group at a glance by weight.
  // The Gold check of 29 Nov 2026: with some shares missing a quantity, the figures say which shares they cover
  const tips = useBarTips();
  const whole = !basis || basis.counted === basis.of;
  const ofWhat = whole ? "of your portfolio" : `of the value of the ${basis!.counted} of your ${basis!.of} shares with a quantity and a last close`, ofShort = whole ? "of your portfolio" : "of the value counted";
  const s = forYouSentence(f, sectors), ns = sectors ? "sectors" : "groups";
  const held = m.rows.filter((r) => f.share.has(r.slug)).sort((a, b) => (f.share.get(b.slug) ?? 0) - (f.share.get(a.slug) ?? 0) || (a.rank ?? 999) - (b.rank ?? 999));
  const maxS = Math.max(0, ...held.map((r) => f.share.get(r.slug) ?? 0)) || 1, valued = held.some((r) => (f.share.get(r.slug) ?? 0) > 0);
  const rows = f.changed.map((x) => x.r).sort((a, b) => (f.share.get(b.slug) ?? 0) - (f.share.get(a.slug) ?? 0));
  const ahead = (b: string | null | undefined) => b === "ahead_gaining" || b === "ahead_slowing";
  const valueLine = f.aheadNow != null ? `${f.aheadNow}% ${ofWhat} is in ${ns} ahead of the average group${f.aheadWeekAgo != null ? `, against ${f.aheadWeekAgo}% a week ago` : ""}.` : null;
  const help = [s.rest, valueLine, `Ahead of the average group means it did better over the last 6 months than the average ${sectors ? "sector" : "group"}.`].filter(Boolean).join(" ");
  const pf2 = (key: "was" | "now", label: string, p: number | null) => {
    if (p == null) return null;
    const list = held.filter((r) => ahead(key === "now" ? r.corner : lastWeekBox(m, r)) && (f.share.get(r.slug) ?? 0) > 0);
    const body = <><b>{label} · {p}% {ofShort}</b><span className="spx-tt-l">{list.length ? list.map((r) => `${short(r.name)} ${pctText(f.share.get(r.slug)!)} (${BOX[(key === "now" ? r.corner : lastWeekBox(m, r)) as Box].word})`).join("; ") : `None of your ${ns} was ahead.`}</span></>;
    return <div {...tips.part(`pf2:${key}`, `${label}: ${p}% ${ofShort}`, body, "spx-pf2-r" + (key === "now" ? " is-now" : ""))}><span>{label}</span><div className="spx-pf2-t"><i style={{ width: `${p}%` }} /></div><b>{p}%</b></div>;
  };
  const tk = (list: ShareInfo[]) => <span className="spx-tk" aria-label="Your shares">{list.slice(0, 4).map((x, i) => <span key={x.sym}>{i > 0 && <i aria-hidden="true">·</i>}{x.sym}</span>)}{list.length > 4 && <><i aria-hidden="true">·</i><small>+{list.length - 4} more</small></>}</span>;
  void pulse;
  return (
    <article className="spx-you spx-you-l spx-you9" aria-labelledby="spx-you-h" data-testid="for-you">
      <p className="spx-k" id="spx-you-h">For you this week<span className="spx-k-sub">Your {nShares} {nShares === 1 ? "share" : "shares"}, in {noun(f.n, sectors)}</span><Tip label="About “For you this week”" text={help} /></p>
      <p className="spx-verdict spx-verdict-l"><b>{s.lead}</b></p>
      {f.aheadNow != null && <figure className={"spx-pf spx-pf2" + tips.hov("pf2")} aria-label={valueLine ?? undefined}>
        <figcaption>Your portfolio in {ns} ahead of the average group</figcaption>
        {pf2("was", "A week ago", f.aheadWeekAgo)}{pf2("now", "Now", f.aheadNow)}
      </figure>}
      {rows.length > 0 && <ul className="spx-rows" aria-label={`Your ${ns} that changed box this week`}>{rows.map((r) => {
        const x = f.changed.find((c) => c.r.slug === r.slug)!, pw = pulseWord(pulse.get(r.slug)), sh = f.share.get(r.slug) ?? 0;
        return (
          <li key={r.slug} className="spx-row spx-row-l"><Link to={gl(r.slug)} title={pw ? `On Sector Pulse: ${pw}` : undefined}>
            <span className="spx-nm">{short(r.name)}</span>
            {valued && <span className="spx-w" aria-label={`${pctText(sh)} ${ofShort}`}><i style={{ width: `${Math.max(2, Math.round((sh / maxS) * 56))}px` }} />{sh > 0 ? pctText(sh) : "–"}</span>}
            <span className="spx-chg">{x.from && <><span className="spx-was"><span className="spx-vh">was </span>{BOX[x.from].word}</span><i className="spx-to" aria-label="now">→</i></>}<BoxChip corner={r.corner} /></span>
            {tk(shares.get(r.slug) ?? [])}
          </Link></li>);
      })}</ul>}
      <div className="spx-glance is-rot"><p className="spx-glance-h">All your {ns} now{valued && <small>by share {ofShort}</small>}</p>
        <ul>{held.map((r) => {
          const chg = f.changed.some((c) => c.r.slug === r.slug), sh = f.share.get(r.slug) ?? 0;
          return (
            <li key={r.slug} className={chg ? "is-chg" : undefined}><span className="spx-g-nm">{short(r.name)}{chg && <em>changed</em>}</span>
              {valued && <span className="spx-g-w" aria-label={`${pctText(sh)} ${ofShort}`}><i><s style={{ width: `${Math.round((sh / maxS) * 100)}%` }} /></i><b>{sh > 0 ? pctText(sh) : "–"}</b></span>}
              <BoxChip corner={r.corner} /></li>);
        })}</ul></div>
      <p className="spx-foot spx-acts"><button type="button" className="r49-lnk r49-seeall" onClick={onAll}>See all your {ns} →</button><span className="spx-alert">{alert}</span></p>
      {tips.layer}
    </article>
  );
}

// ------------------------------------------------------------------------------------------------ Your sectors, the short view (02 §2)
/** `count` (My portfolio only): Count by Value / Number of shares, the lead, the stacked bar and the peer line (02 §2, as on Sector Pulse). */
export type CountData = { value: Map<string, number>; held: Map<string, string[]>; none: { value: number; count: number }; peers: Map<string, string | null>;
  /** the Gold check of 29 Nov 2026: which shares Value can count (a real quantity and a last close); without it every share is taken as counted */ basis?: ValueBasis };
/** Task #537 (B11): Count by sits in the section's header now, so its figures are worked out where the header is drawn. Value only for shares with a real
 *  quantity and a last close; with none, Value is off and says why (never a made-up 1 share as "portfolio value"). */
export function countFigures(count: CountData | undefined, rows: RotationRow[], sectors: boolean, cb: CountBy) {
  const nShares = new Map(rows.map((r) => [r.slug, (count?.held.get(r.slug) ?? []).length]));
  const note = count?.basis ? valueNote(count.basis, sectors) : null;
  const priced = !!count && (count.basis ? count.basis.counted > 0 : [...count.value.values()].some((v) => v > 0));
  const whole = !note;
  const mode: CountBy = priced ? cb : "number";
  const parts = count ? yourParts(mode, rows, count.value, nShares, count.none) : [];
  const lead = count ? yourLead(mode, rows, parts, sectors, whole) : null;
  const pl = count ? peerLine(rows, count.held, count.peers, sectors) : null;
  return { nShares, note, priced, whole, mode, parts, lead, pl };
}
export type CountView = ReturnType<typeof countFigures>;
/** The Count by pills, for the header's toolbar row (B11). */
export function CountByPills({ v, onPick }: { v: CountView; onPick: (c: CountBy) => void }) {
  return (
    <div className="r49-cb" role="group" aria-label="Count by"><span>Count by<Tip label="About “Count by”" text="Value weighs each share by what you hold in it (quantity × last close). Number of shares counts every share once, whatever its size." /></span>
      <button type="button" aria-pressed={v.mode === "value"} disabled={!v.priced} onClick={() => onPick("value")}>Value</button>
      <button type="button" aria-pressed={v.mode === "number"} onClick={() => onPick("number")}>Number of shares</button></div>
  );
}
/** Task #537 (dev pack 47 v4.4: B11, H2, J3, D7, T12): the verdict, the bar by box, the label line, then ONE table for all your sectors: one column header, the box
 *  as a column, one body per box (a darker hairline where the next box starts), time in a box in words, the rank line, "Pulse: …" with "Both pages, read
 *  together", last month against the average as a small bar, and your shares as outline chips. `v`: the Count by figures (My portfolio only). */
export function YourShort({ m, rows, pulse, shares, share, sectors, table, count, v }: { m: RotationMap; rows: RotationRow[]; pulse: Map<string, GroupRow>; shares: Map<string, ShareInfo[]>; share: Map<string, number>; sectors: boolean; table: ReactNode; count?: CountData; v?: CountView }) {
  const [open, setOpen] = useState(false);
  const usual = useMemo(() => typicalStay(m), [m]);
  const tips = useBarTips();
  const one = sectors ? "Sector" : "Group", nounW = sectors ? "sector" : "group";
  const by = BOXES.map((b) => ({ b, rows: rows.filter((r) => r.corner === b).sort((x, y) => (x.rank ?? 999) - (y.rank ?? 999)) })).filter((g) => g.rows.length);
  const nShares = v?.nShares ?? new Map(rows.map((r) => [r.slug, (count?.held.get(r.slug) ?? []).length]));
  const mode: CountBy = v?.mode ?? "number", whole = v?.whole ?? true, note = v?.note ?? null;
  const parts = v?.parts ?? [], lead = v?.lead ?? null, pl = v?.pl ?? null;
  const ofP = whole ? "of portfolio" : "of the value counted", ofBar = mode === "value" ? (whole ? "of your portfolio" : "of the value counted") : "of your shares";
  const colour = (k: Box | "none") => (k === "none" ? "var(--border-strong)" : `var(--ui-r49-${BOX[k].tone})`);
  const partName = (k: Box | "none") => (k === "none" ? `no NSE ${sectors ? "sector" : "industry"}` : BOX[k].word);
  const maxLm = Math.max(0.1, ...rows.map((r) => Math.abs(lastMonth(r) ?? 0)));
  const pb = pl ? { lead: pl.count.Leader, line: pl.count["In line"], lag: pl.count.Laggard } : null;
  return (
    <div className="r49-ys spx-yrcol">
      {count && <>
        {lead && <p className="r49-lead spx-lead-l"><b>{lead.lead}</b></p>}
        {mode === "value" && note && !note.off && <p className="r49-sm r49-cbwhy">{note.text} <Link to="/portfolio" className="r49-lnk">Add quantities</Link></p>}
        {v && !v.priced && <p className="r49-sm r49-cbwhy">{note?.off ? note.text : "Value needs each share's last close; it is not loaded yet."}{note?.off && note.text.includes("add quantities") && <> <Link to="/portfolio" className="r49-lnk">Add quantities</Link></>}</p>}
        {parts.length > 0 && <div className={"r49-stack spx-pbar" + tips.hov("rb")} role="group" aria-label={mode === "value" ? (whole ? "Your portfolio by box" : "The value counted, by box") : "Your shares by box"}>
          {parts.map((p) => { const inBox = p.key === "none" ? [] : rows.filter((r) => r.corner === p.key).sort((a, b) => (share.get(b.slug) ?? 0) - (share.get(a.slug) ?? 0)); return (
            <i key={p.key} style={{ flex: `${p.share} 1 0`, background: colour(p.key), color: "var(--ui-on-seg-light)" }}
              {...tips.part(`rb:${p.key}`, `${partName(p.key)} ${pctText(p.share)} ${ofBar}`, <><b>{partName(p.key)} · {capFirst(pctText(p.share))} {ofBar}</b>{inBox.length > 0 && <span className="spx-tt-l">{inBox.map((r, i) => <span key={r.slug}>{i > 0 && <br />}{short(r.name)}{mode === "value" && share.get(r.slug) ? <em> {pctText(share.get(r.slug)!)}</em> : null}</span>)}</span>}</>)}>{p.share >= 8 ? pctText(p.share) : ""}</i>); })}</div>}
        {pl && pb && <p className="r49-peerline">Your shares vs their {nounW}<Tip label="About “Against its own sector”" text={`Each share is compared with the other stocks in its own ${nounW} over 6 months. Leader: ahead of most of them. In line: in the middle. Laggard: behind most of them. No label: too few comparable stocks.${pl.more ? " " + pl.more : ""}`} />{" "}
          {pb.lead + pb.line + pb.lag > 0 && <span className="spx-peerbar" aria-hidden="true">{pb.lead > 0 && <i className="spx-pb-lead" style={{ flex: `${pb.lead} 1 0` }} />}{pb.line > 0 && <i className="spx-pb-line" style={{ flex: `${pb.line} 1 0` }} />}{pb.lag > 0 && <i className="spx-pb-lag" style={{ flex: `${pb.lag} 1 0` }} />}</span>}
          <span className="r49-peer r49-peer-leader">{pl.count.Leader} {pl.count.Leader === 1 ? "Leader" : "Leaders"}</span> <span className="r49-peer r49-peer-inline">{pl.count["In line"]} In line</span> <span className="r49-peer r49-peer-laggard">{pl.count.Laggard} {pl.count.Laggard === 1 ? "Laggard" : "Laggards"}</span>{pl.count.none > 0 && <> <span className="r49-peer r49-peer-none">{pl.count.none} No label</span></>}</p>}
      </>}
      <div className="r49-yc spx-ycol">
        <div className="r49-scroll" role="region" aria-label={`your ${sectors ? "sectors" : "groups"}, by box`} tabIndex={0}><table className="r49-t r49-yt spx-boxcol">
          <thead><tr><th scope="col">{one}<Tip label="About “Time in this box”" text={`Time in this box. Weeks the ${nounW} has spent in the box it is in now, against how long ${sectors ? "sectors" : "groups"} usually stayed in that box over the last year. A stay twice the usual or more is tinted.`} /></th>
            <th scope="col" className="spx-th-box">Box<small>Sector Rotation, this week</small></th>
            <th scope="col">Rank · 4-week move<Tip label="About “Rank · 4-week move”" text={`Its place among all ranked this week, 1 the strongest, on a line with the best rank at the right: the hollow dot is where it was 4 weeks ago, the filled dot where it is now. Under it, Sector Pulse's reading this week, and the two pages read together: Sector Pulse is the last few weeks, Sector Rotation 6 months. A turn in a ${nounW} that is already ahead is a trend carrying on; a turn in a ${nounW} still behind is early and less proven.`} /></th>
            <th scope="col">Last month vs average · {capFirst(count && mode === "number" ? "Your shares" : `% ${whole ? "of your portfolio" : "of the value counted"}`)}<Tip label="About “Last month vs average”" text={`Last month: how much better (+) or worse (−) it did than the average group over the last month, drawn either side of the average. Below it, ${count && mode === "number" ? "how many of your shares are in it." : `the share of ${whole ? "your portfolio's value" : "the value counted (the shares with a quantity and a last close)"} in it (quantity times last close).`}`} /></th>
            <th scope="col">Your shares<Tip label="About “Your shares”" text="Your shares in it, each coloured by its label in its own sector over 6 months: Leader, In line or Laggard. Point at one for the company's name." /></th></tr></thead>
          {by.map((g, gi) => (
            <tbody key={g.b} data-box={g.b} aria-label={`${BOX[g.b].word}: ${noun(g.rows.length, sectors)}`}>{g.rows.map((r, ri) => {
              const st = stayWords(boxStay(r), usual[g.b], "box"), c = r.rank_change_4w, pg = pulse.get(r.slug), pw = pulseWord(pg), lm = lastMonth(r), sh = share.get(r.slug);
              const rl = rankLine(r.rank, r.ranked, c), bo = pg?.state_code ? bothPages(keyOf(pg), r.corner, sectors ? "sector" : "group") : null;
              const rankText = r.rank != null ? `rank ${r.rank} of ${r.ranked}${c ? ` · ${c > 0 ? "▲" : "▼"} ${Math.abs(c)} in 4 weeks` : " · Same in 4 weeks"}` : "not ranked yet";
              const lmText = lm == null ? "–" : `${lm >= 0 ? "+" : "−"}${Math.abs(lm).toFixed(1)}%`;
              return (
                <tr key={r.slug} className={gi > 0 && ri === 0 ? "spx-gfirst" : undefined}>
                  <td><Link to={gl(r.slug)} className="r49-name">{short(r.name)}</Link>{st && <small className={"r49-sm spx-dur" + (st.tint ? " is-long is-long2" : "")} title={st.label}><span className="spx-dur-w">{st.now}</span>{st.usual && <span className="spx-dur-u">{st.usual}</span>}</small>}</td>
                  <td className="spx-td-box"><BoxChip corner={r.corner} /></td>
                  <td>{rl ? <span className="r49-nw spx-rk" title={rankText}><span className="spx-rk-t" aria-hidden="true">{rl.dir && <s className={rl.dir} style={{ left: `${rl.left}%`, width: `${rl.width}%` }} />}{rl.dir && <em style={{ left: `${rl.was}%` }} />}<i style={{ left: `${rl.now}%` }} /></span>
                      <span aria-hidden="true"><b>{r.rank}</b><small> of {r.ranked}</small>{c ? <> <small className={"spx-d spx-d-" + rl.dir}>{c > 0 ? "▲" : "▼"}{Math.abs(c)}</small></> : null}</span><span className="spx-vh">{rankText}</span></span>
                    : <span className="r49-nw">{rankText}</span>}
                    {pw && <small className="r49-sm">Pulse: <b>{pw}</b></small>}
                    {bo && <small className={"spx-both spx-both-" + bo.tone}><i aria-hidden="true" /><b>{bo.b}:</b> {bo.text}</small>}</td>
                  <td><span className="r49-nw spx-dv" title={lm == null ? undefined : `last month ${lmText} against the average group`}>{lm != null && <span className="spx-dv-t" aria-hidden="true"><i className={lm >= 0 ? "up" : "dn"} style={lm >= 0 ? { left: "50%", width: `${Math.round((lm / maxLm) * 500) / 10}%` } : { right: "50%", width: `${Math.round((-lm / maxLm) * 500) / 10}%` }} /></span>}
                      <span className="spx-vh">last month </span><b className={(lm ?? 0) > 0 ? "sp-good" : (lm ?? 0) < 0 ? "sp-red" : ""}>{lmText}</b></span>
                    {count && mode === "number" ? <small className="r49-sm">{nShares.get(r.slug) ?? 0} of your shares</small> : sh != null && sh > 0 && <small className="r49-sm">{pctText(sh)} {ofP}</small>}</td>
                  <td><SharePills list={shares.get(r.slug) ?? []} /></td></tr>);
            })}</tbody>))}
        </table></div>
      </div>
      <button type="button" className="r49-lnk r49-tbl" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Hide the table ▴" : "See them as a table ▾"}</button>
      {open && table}
      {tips.layer}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ What happened next, one box at a time (02 §5)
export function NextTabs({ m, sectors, value, onChange }: { m: RotationMap; sectors: boolean; value: Box | null; onChange: (b: Box) => void }) {
  const wn = (m as RotationMap & { what_next?: WhatNext | null }).what_next;
  const cards = wn?.cards ?? [];
  const cur = value, setCur = onChange;
  const c = cards.find((x) => x.box === cur) ?? cards[0];
  if (!wn || !c) return null;
  const s = nextSentence(c, sectors);
  const key = (e: RKE, i: number) => { const n = e.key === "ArrowRight" ? (i + 1) % cards.length : e.key === "ArrowLeft" ? (i - 1 + cards.length) % cards.length : -1; if (n >= 0) { e.preventDefault(); setCur(cards[n].box); (e.currentTarget.parentElement?.children[n] as HTMLElement | undefined)?.focus(); } };
  return (
    <div className="r49-nx">
      <div className="r49-nx-tabs" role="tablist" aria-label="Pick a box">{cards.map((x, i) => <button key={x.box} type="button" role="tab" aria-selected={x.box === c.box} tabIndex={x.box === c.box ? 0 : -1} className={"r49-nx-t" + (x.box === c.box ? " on" : "")} onClick={() => setCur(x.box)} onKeyDown={(e) => key(e, i)}>{x.box_name}</button>)}</div>
      <p className="r49-nx-s" role="tabpanel"><b>{s.box}</b><Bold text={s.text} /></p>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ technical chips (04 §3)
export function TechChip({ score, which }: { score: number | null | undefined; which: "Short" | "Long" }) {
  const t = techBand(score);
  if (!t) return <span className="sp-nil">–</span>;
  return <span className={"r49-tech r49-tech-" + t.tone} title={`${which} term technical score ${t.score} on a scale from minus 100 to plus 100: ${t.word.toLowerCase()}. It describes past prices only.`}><b aria-hidden="true">{t.mark}</b> {t.word} {t.score}</span>;
}

// ------------------------------------------------------------------------------------------------ the sector list (04 §5)
export function SectorPicker({ label, rows, value, held, onPick }: { label: string; rows: { slug: string; name: string }[]; value: string | null; held: Set<string>; onPick: (slug: string) => void }) {
  const [open, setOpen] = useState(false), [act, setAct] = useState(0);
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, ""), lab = "r49-pl-" + uid, btnId = "r49-pb-" + uid, lst = "r49-pk-" + uid;
  const btn = useRef<HTMLButtonElement>(null), list = useRef<HTMLUListElement>(null), typed = useRef({ s: "", t: 0 });
  const cur = rows.find((r) => r.slug === value);
  useEffect(() => {
    if (!open) return;
    setAct(Math.max(0, rows.findIndex((r) => r.slug === value)));
    requestAnimationFrame(() => list.current?.focus());
    const away = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !list.current?.contains(t)) setOpen(false); };
    addEventListener("mousedown", away);
    return () => removeEventListener("mousedown", away);
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { list.current?.querySelector<HTMLElement>(`[data-i="${act}"]`)?.scrollIntoView({ block: "nearest" }); }, [act]);
  const choose = (i: number) => { const r = rows[i]; if (r) onPick(r.slug); setOpen(false); btn.current?.focus(); };
  const key = (e: RKE) => {
    const n = rows.length;
    const mv: Record<string, number> = { ArrowDown: act + 1, ArrowUp: act - 1, Home: 0, End: n - 1, PageDown: act + 10, PageUp: act - 10 };
    if (e.key in mv) { e.preventDefault(); setAct(Math.min(n - 1, Math.max(0, mv[e.key]))); }
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(act); }
    else if (e.key === "Escape") { e.preventDefault(); setOpen(false); btn.current?.focus(); }
    else if (e.key === "Tab") setOpen(false);
    else if (e.key.length === 1 && /\S/.test(e.key)) {
      const now = Date.now(), t = typed.current; t.s = (now - t.t < 700 ? t.s : "") + e.key.toLowerCase(); t.t = now;
      const i = rows.findIndex((r) => short(r.name).toLowerCase().startsWith(t.s)); if (i >= 0) setAct(i);
    }
  };
  return (
    <span className="r49-pick">
      <span id={lab} className="r49-pick-l">{label}</span>
      <button type="button" id={btnId} ref={btn} className="r49-pick-b" aria-haspopup="listbox" aria-expanded={open} aria-controls={lst} aria-labelledby={`${lab} ${btnId}`}
        onClick={() => setOpen(!open)} onKeyDown={(e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setOpen(true); } }}>
        <span>{cur ? short(cur.name) : "Pick one"}</span>{cur && held.has(cur.slug) && <> <Wallet /></>}
      </button>
      {open && <ul ref={list} id={lst} className="r49-pick-ls" role="listbox" aria-labelledby={lab} tabIndex={-1} aria-activedescendant={`${lst}-${act}`} onKeyDown={key}>
        {rows.map((r, i) => <li key={r.slug} id={`${lst}-${i}`} data-i={i} role="option" aria-selected={r.slug === value} className={(i === act ? "act" : "") + (r.slug === value ? " on" : "")}
          onMouseDown={(e) => e.preventDefault()} onClick={() => choose(i)} onMouseMove={() => setAct(i)}>
          <span className="r49-tick" aria-hidden="true">{r.slug === value ? "✓" : ""}</span>{short(r.name)}{held.has(r.slug) && <Wallet />}</li>)}
      </ul>}
    </span>
  );
}
