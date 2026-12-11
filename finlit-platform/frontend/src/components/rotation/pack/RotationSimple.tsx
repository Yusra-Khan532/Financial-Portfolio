// Sector Rotation, Simple view, as the "FinLit final pages" pack draws it (docs/design/finlit-final-pages/08): How to read, Today in one minute, How your industries compare,
// the map, Who is ahead, Changed box this week, May change box next week, Biggest rank moves, The four boxes, Words. Figures from GET /api/rotation; the words and the
// choices from lib/rotationPack. Styles: styles/sectors-pack.css (sp-) and styles/rotation-pack.css (rp-). Describes how industries have done; never advice.
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react";
import { playFrames, FOUR_SHOW } from "../../../lib/rotation332";
import { Link, useNavigate } from "react-router";
import { Cards, InsightCard, Scroll, Section, Tip, BoxChip, useShowAll } from "../../sectors/pack/Common";
import { BOX, short, type Card } from "../../../lib/pulsePack";
import { sparkPath, type RotationMap, type RotationRow } from "../../../lib/rotation";
import { leftOff, placeNames, textW, TwoMarks, useBoxWidth, useTT, type Box2 } from "../../sectors/pack/Charts537";
import type { GroupRow } from "../../../lib/sectors";
import {
  BOXES, BOX_HELP, BOX_MEANING, CYCLE, LEVEL, WATCH_NEXT, aheadCards, changeMeaning, lastMonth, mapCards, mayMoveMeaning, mayMoveRows, movedRows, nextBox,
  pc, rankMoveCards, ranked, sixMonths, turned, type Box,
} from "../../../lib/rotationPack";
import { gl, wordsShow } from "../../../lib/groupWords";
import { changedLead, noun, onPulse, type OnPulse } from "../../../lib/rotation449";
import { Wallet } from "./Rotation449";
import { rw, rwCards } from "../../../lib/rotationWords";
import type { Axes } from "../../../lib/p2rotation";

export const BOX_COLOUR: Record<Box, string> = { ahead_gaining: "#0F6B3A", ahead_slowing: "#8F5400", behind_gaining: "#2F5A9E", behind_slipping: "#A8342B" };   // the pack's dot colours
const Yours = () => <Wallet />;   // task #449 (04 §1): the wallet mark, "in your portfolio", in place of the YOURS tag

// ------------------------------------------------------------------------------------------------ Today in one minute
// ------------------------------------------------------------------------------------------------ How your industries compare
function RankLine({ r, w = 100, h = 28 }: { r: RotationRow; w?: number; h?: number }) {
  const hist = r.rank_history, worst = r.ranked || 37, d = sparkPath(hist, w, h, worst, 3);
  const last = [...hist].reverse().find((p) => p.rank != null);
  if (!d || !last) return <span className="sp-nil">too new</span>;
  const n = hist.length, i = hist.lastIndexOf(last), x = 3 + (n > 1 ? (i / (n - 1)) * (w - 6) : 0), y = 3 + ((last.rank! - 1) / Math.max(1, worst - 1)) * (h - 6);
  return (
    <svg className="rp-rankline" viewBox={`0 0 ${w} ${h}`} width={w} height={h} role="img" aria-label={`${short(r.name)}: rank over ${n} weeks, highest ${r.rank_best_26w ?? "–"}, lowest ${r.rank_worst_26w ?? "–"}, now ${last.rank}`}>
      <rect x={0} y={0} width={w} height={(h - 6) / 3 + 3} className="rp-rl-top" /><path d={d} fill="none" className="rp-rl" /><circle cx={x} cy={y} r={2.6} className="rp-rl-dot" />
    </svg>
  );
}
export { RankLine };
// ------------------------------------------------------------------------------------------------ The map
/** One dot of the Rotation map: where it sits (6-month and last-month figures against the average group), its box, rank and 8-week path. */
export type RotPt = { slug: string; name: string; x: number; y: number; box: Box; rank: number | null; of: number; mine: boolean; path: [number, number][]; r?: number };
/** Task #537 (dev pack 47 J6): the Rotation map drawn at its box's real width. Axes fitted to the dots and paths (±5 % steps across, ±2.5 % up and down), a grid,
 *  the four boxes' names in their corners, names placed beside the dots without overlapping (mine first, then by rank; a name with no free place is left off). */
/** Task #632: fixed round ticks across a narrow box: every 2nd (4th…) step while two labels would sit closer than 44 px, keeping 0 and the ends. */
function thinTicks(t: number[], len: number): number[] {
  if (t.length < 3) return t;
  const step = t[1] - t[0];
  let k = 1;
  while (len / ((t.length - 1) / k) < 44 && k < t.length) k *= 2;
  if (k === 1) return t;
  return t.includes(0) ? t.filter((v) => Math.round(v / step) % k === 0) : t.filter((_, i) => i === 0 || i === t.length - 1);
}
export function rotMapLayout(pts: RotPt[], w: number, names: boolean, family?: string, axes?: Axes, label: (name: string) => string = short) {
  const narrow = w < 640, L = narrow ? 40 : 52, R = 14, T = 30, B = 46;
  const H = Math.round(Math.max(narrow ? 320 : 380, Math.min(520, w * 0.42))), pw = w - L - R, ph = H - T - B;
  const allx = [0, ...pts.flatMap((p) => [p.x, ...p.path.map((q) => q[0])])], ally = [0, ...pts.flatMap((p) => [p.y, ...p.path.map((q) => q[1])])];
  const xm = axes ? axes.xm : Math.max(10, Math.ceil((Math.max(...allx.map(Math.abs)) + 1.5) / 5) * 5), ym = axes ? axes.ym : Math.max(2.5, Math.ceil((Math.max(...ally.map(Math.abs)) + 0.6) / 2.5) * 2.5);
  // task #632 (Phase 2 pack 02, stocks): with fixed axes a dot outside them sits on the edge
  const cx = (v: number) => (axes ? Math.max(-xm, Math.min(xm, v)) : v), cy = (v: number) => (axes ? Math.max(-ym, Math.min(ym, v)) : v);
  const sx = (v: number) => L + ((cx(v) + xm) / (2 * xm)) * pw, sy = (v: number) => T + ((ym - cy(v)) / (2 * ym)) * ph;
  let xstep = xm > 20 ? 10 : 5;
  while (pw / ((2 * xm) / xstep) < 44) xstep *= 2;   // a narrow box: fewer ticks, so their labels never touch
  let ystep = ym > 5 ? 2.5 : ym > 2.5 ? 1 : 0.5;
  if (ym / ystep > 8) ystep = 2.5;
  let xTicks: number[] = [], yTicks: number[] = [];
  for (let v = -xm; v <= xm + 1e-9; v += xstep) xTicks.push(+v.toFixed(2));
  for (let v = -ym; v <= ym + 1e-9; v += ystep) yTicks.push(+v.toFixed(2));
  if (axes) { xTicks = thinTicks(axes.xTicks, pw); yTicks = axes.yTicks; }   // a narrow box: every other round step, so the labels never touch
  const taken: Box2[] = [], ql: { box: Box; text: string; lines: string[]; x: number; y: number; anchor: "start" | "end" }[] = [];
  const Q: [Box, number, number, "start" | "end"][] = [["behind_gaining", L + 8, T + 17, "start"], ["ahead_gaining", L + pw - 8, T + 17, "end"], ["behind_slipping", L + 8, T + ph - 9, "start"], ["ahead_slowing", L + pw - 8, T + ph - 9, "end"]];
  // a box's name goes on two lines when one would run into the next box's name (a narrow map)
  for (const [b, x, y, a] of Q) {
    const text = `${BOX[b].arrow} ${BOX[b].word}`, room = (b.startsWith("behind") ? sx(0) - L : L + pw - sx(0)) - 16;
    let lines = [text];
    if (textW(text, 600, family) > room) { const ws = text.split(" "), cut = Math.ceil(ws.length / 2); lines = [ws.slice(0, cut).join(" "), ws.slice(cut).join(" ")]; }
    const top = b.endsWith("gaining") ? y : y - 14 * (lines.length - 1);
    ql.push({ box: b, text, lines, x, y: top, anchor: a });
    lines.forEach((l, i) => { const qw = textW(l, 600, family); taken.push({ x: a === "end" ? x - qw : x, y: top + 14 * i - 12, w: qw, h: 16 }); });
  }
  const r = 6, dots = pts.map((p) => ({ ...p, cx: sx(p.x), cy: sy(p.y) }));
  for (const d of dots) { const rr = d.r ?? r; taken.push({ x: d.cx - rr - 3, y: d.cy - rr - 3, w: 2 * rr + 6, h: 2 * rr + 6 }); }
  const order = [...dots].sort((a, b) => Number(b.mine) - Number(a.mine) || (a.rank ?? 999) - (b.rank ?? 999));
  const placed = names ? placeNames(order.map((d) => ({ id: d.slug, text: label(d.name), cx: d.cx, cy: d.cy, strong: d.mine })), Math.max(r, ...dots.map((d) => d.r ?? r)) + 1, { left: L, right: L + pw, top: T, bottom: T + ph }, taken, family) : { labels: [], hidden: 0 };
  return { w, H, L, T, pw, ph, xm, ym, r, sx, sy, x0: sx(0), y0: sy(0), xTicks, yTicks, ql, dots, labels: placed.labels, hidden: placed.hidden };
}
const sgnPc = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${+Math.abs(v).toFixed(1)}%`;
/** Task #632 (Phase 2 pack 02, switch p2_rotation_sets): what the map takes when the switch is on. `onMap` is the "On the map" row, drawn between the sub-line
 *  and the box chips; with it the chips draw their tick by CSS (state in aria-pressed, no "✓" in their text: FINDINGS 2). `set` draws a new set (Company size or
 *  My stocks) with the same boxes, colours, paths, Play and slider: its own words, no Ring chip, every row a dot, optional fixed axes and dot sizes. Without
 *  `p2` the map is exactly the live map. */
export type MapP2 = {
  onMap: ReactNode;
  set?: {
    words: { title: string; sub: string; help: string; aria: string; noun: string; plural: string };
    label: (name: string) => string; sub: (r: RotationRow) => string; radius?: (r: RotationRow) => number | undefined;
    axes?: (pts: RotPt[]) => Axes; href?: (r: RotationRow) => string | null; cards: Card[]; notes?: ReactNode;
  };
  empty?: { title: string; sub: string; help: string; body: ReactNode };
};
/** The chip's tick, drawn by CSS (styles/p2-rotation.css): a filled circle with a white tick when on, an empty circle when off. */
const P2Tick = ({ tone }: { tone: string }) => <span className="p2-root p2-ck" data-p2="rotation" data-t={tone} aria-hidden="true" />;
export function MapRot({ m, mine, pulse, watched, cards = 99, hover, p2 }: { m: RotationMap; mine: Set<string>; pulse?: Map<string, GroupRow>; watched?: Set<string>; cards?: number; hover?: (slug: string) => ReactNode; p2?: MapP2 }) {
  const set = p2?.set;
  const rows = useMemo(() => (set ? m.rows : ranked(m)), [m, set]);
  const [on, setOn] = useState<Record<Box, boolean>>({ ahead_gaining: true, ahead_slowing: true, behind_gaining: true, behind_slipping: true });
  const [ring, setRing] = useState(true), [paths, setPaths] = useState(false);
  // task #332, playback: 8 weekly closes (the 8-week paths' weeks); the slider opens on the latest close; labels hide while it is off the latest week
  const frames = useMemo(() => playFrames(m), [m]);
  const lastF = frames.length - 1;
  const [wk, setWk] = useState(lastF), [playing, setPlaying] = useState(false);
  useEffect(() => { setWk(lastF); }, [lastF]);
  useEffect(() => {
    if (!playing) return;
    const t = window.setInterval(() => setWk((w) => { if (w >= lastF) { setPlaying(false); return lastF; } return w + 1; }), 700);
    return () => window.clearInterval(t);
  }, [playing, lastF]);
  const atLast = wk >= lastF, frame = frames[wk];
  const [tip, setTip] = useState<string | null>(null);
  const [boxRef, W, boxEl] = useBoxWidth<HTMLDivElement>(1000);
  // second polish pass 1: pressing a dot (or Enter on it) still opens the sector's or industry's page
  const navigate = useNavigate();
  void pulse; void watched; void hover;   // J6: the map's own hover card (name, box and rank, the two figures, in your portfolio) replaces the page's card
  const byslug = new Map(rows.map((r) => [r.slug, r]));
  const pts: RotPt[] = rows.filter((r) => on[r.corner as Box]).map((r) => {
    const f = atLast ? null : frame?.dots[r.slug];
    if (!atLast && !f) return null;                                          // no reading at that weekly close
    const x = f ? f.strength : r.strength_pts ?? 0, y = f ? f.change : r.change_pts ?? 0, box = ((f ? f.corner : r.corner) as Box) in BOX ? ((f ? f.corner : r.corner) as Box) : (r.corner as Box);
    const path: [number, number][] = paths ? [...r.tail.slice(-8).filter((p) => p.strength != null && p.change != null).map((p) => [p.strength as number, p.change as number] as [number, number]), [x, y]] : [];
    const pt: RotPt = { slug: r.slug, name: r.name, x, y, box, rank: r.rank, of: r.ranked, mine: !set && ring && mine.has(r.slug), path };
    const rad = set?.radius?.(r);
    if (rad != null) pt.r = rad;
    return pt;
  }).filter((p): p is RotPt => !!p);
  const family = boxEl && typeof getComputedStyle === "function" ? getComputedStyle(boxEl).fontFamily || undefined : undefined;
  const g = set ? rotMapLayout(pts, W, atLast, family, set.axes?.(pts), set.label) : rotMapLayout(pts, W, atLast, family);
  const f1 = (n: number) => n.toFixed(1);
  const count = (b: Box) => rows.filter((r) => r.corner === b).length;
  const cur = tip ? g.dots.find((d) => d.slug === tip) : undefined;
  const tipAt = cur ? { left: cur.cx + 14 + 250 > W ? Math.max(0, cur.cx - 14 - 250) : cur.cx + 14, top: Math.max(0, cur.cy - 50) } : null;
  const tick = (tone: string) => (p2 ? <P2Tick tone={tone} /> : <span className="rp-tick" aria-hidden="true">✓</span>);
  const words = set?.words;
  if (p2?.empty) return (
    <Section id="rp-map" title={p2.empty.title} help={p2.empty.help} sub={p2.empty.sub}>
      {p2.onMap}
      {p2.empty.body}
    </Section>
  );
  return (
    <Section id="rp-map" title={words ? words.title : rw("The map: where every industry stands")}
      help={words ? words.help : rw("The map. Each dot is an industry. Across: how far it is ahead of or behind the average group over 6 months. Up: whether it has been gaining on the average group over the last month. The four boxes are the four parts of the map. Right of the middle line: ahead of the average group over 6 months. Above the middle line: gaining on it over the last month. So the top-right box holds the leaders still pulling ahead; bottom-left, the laggards still falling back. A path is the route over the last 8 weeks; industries usually move round the boxes clockwise: up-left, up-right, down-right, down-left. Point at a dot for its name and rank; the buttons above the map hide or show each box.")}
      sub={words ? words.sub : rw("Each dot is an industry. Choose which boxes to show.")}>
      {p2?.onMap}
      <div className="rp-toggles" role="group" aria-label="What the map shows">
        {BOXES.map((b) => <button key={b} type="button" className={"rp-tg rp-tg-" + BOX[b].tone + (on[b] ? " on" : "")} aria-pressed={on[b]} onClick={() => setOn({ ...on, [b]: !on[b] })}>{tick(BOX[b].tone)}{BOX[b].word}<span className="r49-tn"> {count(b)}</span></button>)}
        <span className="rp-sep" aria-hidden="true" />
        {!set && <button type="button" className={"rp-tg rp-tg-mine" + (ring ? " on" : "")} aria-pressed={ring} onClick={() => setRing(!ring)}>{tick("mine")}{rw("Ring my industries")}</button>}
        <button type="button" className={"rp-tg rp-tg-path" + (paths ? " on" : "")} aria-pressed={paths} onClick={() => setPaths(!paths)}>{tick("path")}Show 8-week paths</button>
      </div>
      <div className="rp-mapwrap spx-rmapw">
        <div className="rp-mapbox" role="region" aria-label="the map">
          <div className="spx-map9 spx-rmap9">
            <div className="spx-map9-c" ref={boxRef}>
              <svg className="spx-map9-svg" width={g.w} height={g.H} viewBox={`0 0 ${g.w} ${g.H}`} role="group" data-testid="rot-map"
                aria-label={(words ? words.aria : rw("Each dot is an industry: across, how it did against the average group over 6 months; up, over the last month")) + (atLast ? "" : `, at the close of ${frame?.label ?? ""}`)}>
                <rect className="rp-q rp-q-behind_gaining" x={g.L} y={g.T} width={f1(g.x0 - g.L)} height={f1(g.y0 - g.T)} />
                <rect className="rp-q rp-q-ahead_gaining" x={f1(g.x0)} y={g.T} width={f1(g.L + g.pw - g.x0)} height={f1(g.y0 - g.T)} />
                <rect className="rp-q rp-q-behind_slipping" x={g.L} y={f1(g.y0)} width={f1(g.x0 - g.L)} height={f1(g.T + g.ph - g.y0)} />
                <rect className="rp-q rp-q-ahead_slowing" x={f1(g.x0)} y={f1(g.y0)} width={f1(g.L + g.pw - g.x0)} height={f1(g.T + g.ph - g.y0)} />
                {g.xTicks.map((v) => <g key={"x" + v}><line className="spx-mg" x1={f1(g.sx(v))} x2={f1(g.sx(v))} y1={g.T} y2={g.T + g.ph} />
                  <text className="spx-mt" x={f1(g.sx(v))} y={g.T + g.ph + 17} textAnchor={v <= -g.xm ? "start" : v >= g.xm ? "end" : "middle"}>{sgnPc(v)}</text></g>)}
                {g.yTicks.map((v) => <g key={"y" + v}><line className="spx-mg" x1={g.L} x2={g.L + g.pw} y1={f1(g.sy(v))} y2={f1(g.sy(v))} />
                  <text className="spx-mt" x={g.L - 8} y={f1(g.sy(v) + 4)} textAnchor="end">{sgnPc(v)}</text></g>)}
                <line className="spx-rmx" x1={g.L} x2={g.L + g.pw} y1={f1(g.y0)} y2={f1(g.y0)} /><line className="spx-rmx" x1={f1(g.x0)} x2={f1(g.x0)} y1={g.T} y2={g.T + g.ph} />
                <text className="spx-mat" x={g.L - 8} y={g.T - 12}>{g.w < 480 ? "Last month: ↑ gaining · ↓ slowing" : "Last month against the average: ↑ gaining · ↓ slowing"}</text>
                <text className="spx-mat" x={f1(g.L + g.pw / 2)} y={g.H - 6} textAnchor="middle">{g.w < 480 ? "← Behind · Over 6 months · Ahead →" : "← Behind the average · Over 6 months · Ahead of the average →"}</text>
                {g.ql.map((q) => <text key={q.box} className={"rp-ql rp-ql-" + q.box + " spx-rql"} x={q.x} y={q.y} textAnchor={q.anchor} aria-label={q.lines.length > 1 ? q.text : undefined}>{q.lines.length > 1 ? q.lines.map((l, i) => <tspan key={i} x={q.x} dy={i ? 14 : 0}>{l}</tspan>) : q.text}</text>)}
                {g.dots.filter((d) => d.path.length > 1).map((d) => <path key={"p" + d.slug} className="spx-rpath" d={d.path.map((q, i) => `${i ? "L" : "M"}${f1(g.sx(q[0]))} ${f1(g.sy(q[1]))}`).join("")} style={{ stroke: BOX_COLOUR[d.box] }} />)}
                {g.labels.map((l) => <text key={"l" + l.id} className={"spx-ml" + (l.strong ? " is-mine" : "") + (tip === l.id ? " is-on" : "")} x={f1(l.x)} y={f1(l.y)} textAnchor={l.anchor}>{l.text}</text>)}
                {[...g.dots].sort((a, b) => Number(a.mine) - Number(b.mine)).map((d) => {
                  if (set) {
                    const r = byslug.get(d.slug)!, href = set.href?.(r) ?? null, rr = d.r ?? g.r;
                    const label = `${set.label(d.name)}: ${BOX[d.box].word}, ${set.sub(r) ? set.sub(r) + ", " : ""}${pc(d.x)} over 6 months, ${pc(d.y)} over the last month`;
                    const ev = { onMouseEnter: () => setTip(d.slug), onMouseLeave: () => setTip(null), onFocus: () => setTip(d.slug), onBlur: () => setTip(null) };
                    const inner = <><circle className="spx-md-hit" cx={f1(d.cx)} cy={f1(d.cy)} r={Math.max(12, rr + 2)} /><circle className="spx-md-d" cx={f1(d.cx)} cy={f1(d.cy)} r={f1(rr)} style={{ fill: BOX_COLOUR[d.box] }} /></>;
                    return href
                      ? <a key={d.slug} className={"spx-md" + (tip === d.slug ? " is-on" : "")} href={href} data-slug={d.slug} data-box={BOX[d.box].word} aria-label={"Open " + label} onClick={(e) => { e.preventDefault(); navigate(href); }} {...ev}>{inner}</a>
                      : <g key={d.slug} className={"spx-md" + (tip === d.slug ? " is-on" : "")} data-slug={d.slug} data-box={BOX[d.box].word} tabIndex={0} role="img" aria-label={label} {...ev}>{inner}</g>;
                  }
                  return (
                  <a key={d.slug} className={"spx-md" + (d.mine ? " is-mine" : "") + (tip === d.slug ? " is-on" : "")} href={gl(d.slug)} data-slug={d.slug} data-box={BOX[d.box].word}
                    aria-label={`Open ${short(d.name)}: ${BOX[d.box].word}, rank ${d.rank ?? "–"} of ${d.of}, ${pc(d.x)} over 6 months, ${pc(d.y)} over the last month${mine.has(d.slug) ? ", in your portfolio" : ""}`}
                    onClick={(e) => { e.preventDefault(); navigate(gl(d.slug)); }} onMouseEnter={() => setTip(d.slug)} onMouseLeave={() => setTip(null)} onFocus={() => setTip(d.slug)} onBlur={() => setTip(null)}>
                    <circle className="spx-md-hit" cx={f1(d.cx)} cy={f1(d.cy)} r={12} />
                    {d.mine && <circle className="spx-md-ring sx-mdot" cx={f1(d.cx)} cy={f1(d.cy)} r={g.r + 3.5} />}
                    <circle className="spx-md-d" cx={f1(d.cx)} cy={f1(d.cy)} r={g.r} style={{ fill: BOX_COLOUR[d.box] }} />
                  </a>);
                })}
              </svg>
            </div>
            {cur && tipAt && (set ? <div className="spx-map9-tip" role="tooltip" style={tipAt}>
              <b>{set.label(cur.name)}</b>{set.sub(byslug.get(cur.slug)!) && <span>{set.sub(byslug.get(cur.slug)!)}</span>}
              <span className="spx-mtip-st"><i className="spx-sw" style={{ background: BOX_COLOUR[cur.box] }} aria-hidden="true" />{BOX[cur.box].word}</span>
              <span>{sgnPc(cur.x)} against the average over 6 months</span><span>{sgnPc(cur.y)} over the last month</span></div>
              : <div className="spx-map9-tip" role="tooltip" style={tipAt}>
              <b>{short(cur.name)}</b><span className="spx-mtip-st"><i className="spx-sw" style={{ background: BOX_COLOUR[cur.box] }} aria-hidden="true" />{BOX[cur.box].word} · Rank {cur.rank ?? "–"} of {cur.of}</span>
              <span>{sgnPc(cur.x)} against the average over 6 months</span><span>{sgnPc(cur.y)} over the last month</span>
              {mine.has(cur.slug) && <span className="spx-mtip-me">In your portfolio</span>}</div>)}
            {g.hidden > 0 && <p className="spx-map9-note">{leftOff(g.hidden)}</p>}
          </div>
          {set?.notes}
        </div>
        <aside className="rp-howmap spx-howmap-l">
          <p className="spx-mk-a"><b>→</b> ahead of the average over 6 months <b>↑</b> gaining on it over the last month <b>↻</b> {words ? `${words.plural} usually go round clockwise` : rw("industries usually go round clockwise")}</p>
        </aside>
      </div>
      {frames.length > 1 && <div className="sx-play">
        <button type="button" className="sx-pb" aria-label={playing ? "Pause" : "Play the weeks"} onClick={() => { if (!playing && atLast) setWk(0); setPlaying(!playing); }}>{playing ? "❚❚ Pause" : "▶ Play"}</button>
        <label>Week <input type="range" min={0} max={lastF} step={1} value={wk} aria-valuetext={frame?.label} onChange={(e) => { setPlaying(false); setWk(Number(e.target.value)); }} /></label>
        <b className="sx-pd" aria-live="polite">{frame?.label}</b>
        <span className="sx-pn">{words ? `Drag to see where every ${words.noun} stood at each of the last ${frames.length} weekly closes.` : rw(`Drag to see where every industry stood at each of the last ${frames.length} weekly closes.`)}{!atLast && " Names come back at the latest week."}</span>
      </div>}
      <Cards items={set ? set.cards : rwCards(mapCards(m).slice(0, cards))} />
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ Who is ahead, and which way they are moving
export function AheadRot({ m, cards = 99, wal = new Set<string>() }: { m: RotationMap; cards?: number; wal?: Set<string> }) {
  // task #449 (02 §3): a filter row above the list; choosing a filter opens the list's Show all first
  const [f, setF] = useState<"all" | "mine" | Box>("all");
  const every = m.rows.filter((r) => sixMonths(r) != null).sort((a, b) => sixMonths(b)! - sixMonths(a)!);
  const rows = every.filter((r) => f === "all" || (f === "mine" ? wal.has(r.slug) : r.corner === f));
  const max = Math.max(1, ...rows.map((r) => Math.max(Math.abs(sixMonths(r)!), Math.abs(lastMonth(r) ?? 0))));
  const left = Math.max(1, ...rows.map((r) => Math.max(-(sixMonths(r) ?? 0), -(lastMonth(r) ?? 0), 0)));
  const right = Math.max(1, ...rows.map((r) => Math.max(sixMonths(r) ?? 0, lastMonth(r) ?? 0, 0)));
  const zero = (left / (left + right)) * 100, at = (v: number) => zero + (v / (left + right)) * 100;
  // 05 §1: the long list's button never counts the ranked sectors as all of NSE's ("Show all 19"): "Show every sector ▾"
  const [allBars, setAllBars] = useState(false);
  const turnedRows = every.filter(turned), bars = f === "all" && !allBars ? rows.slice(0, 10) : rows;
  const barsMore = f === "all" && rows.length > 10 ? <button type="button" className="sp-showall" aria-expanded={allBars} onClick={() => setAllBars(!allBars)}>{allBars ? "Show fewer ▴" : `Show every ${wordsShow() === "sectors" ? "sector" : "group"} ▾`}</button> : null;
  void max;
  return (
    <Section id="rp-ahead" title="Who is ahead, and which way they are moving" help={rw("Who is ahead. Each industry's return over 6 months against the average group (the thick bar) and over the last month (the thin bar), in %.")}
      sub={rw("Each industry's 6-month return against the average group, in % (+ ahead, − behind).")}>
      <div className="sx-fl r49-fl" role="group" aria-label="Show"><span>Show</span>
        <button type="button" aria-pressed={f === "all"} onClick={() => setF("all")}>All</button>
        {wal.size > 0 && <button type="button" aria-pressed={f === "mine"} onClick={() => setF("mine")}><Wallet small />{rw("My industries")}<span className="r49-n"> {every.filter((r) => wal.has(r.slug)).length}</span></button>}
        {BOXES.map((b) => <button key={b} type="button" aria-pressed={f === b} onClick={() => setF(b)}><i className="r49-dot" style={{ background: BOX_COLOUR[b] }} aria-hidden="true" />{BOX[b].word}<span className="r49-n"> {every.filter((r) => r.corner === b).length}</span></button>)}</div>
      <ul className="sp-lgd"><li><i className="rp-lg rp-lg-up" />ahead over 6 months</li><li><i className="rp-lg rp-lg-dn" />behind over 6 months</li><li><i className="r49-lg-thin" />thin bar: last month</li><li>↺ last month went the other way</li></ul>
      <div className="rp-ahead" role="img" aria-label={rw("Ranked industries, by their 6-month return against the average group, with last month's")}>
        <div className="rp-ah-head" aria-hidden="true"><span /><span className="rp-ah-axis" style={{ ["--z" as string]: zero + "%" }}><small>average group</small><em className="dn">◀ behind</em><em className="up">ahead ▶</em></span><b>6 months</b><b>Last month</b></div>
        {bars.map((r) => { const s = sixMonths(r)!, l = lastMonth(r); return (
          <div key={r.slug} className="rp-ah-row">
            <span className="rp-ah-n">{short(r.name)}{wal.has(r.slug) && <Wallet />}</span>
            <span className="rp-ah-track" style={{ ["--z" as string]: zero + "%" }}>
              <i className={"rp-ah-bar " + (s >= 0 ? "up" : "dn")} style={s >= 0 ? { left: zero + "%", width: at(s) - zero + "%" } : { left: at(s) + "%", width: zero - at(s) + "%" }} />
              {l != null && <i className={"r49-thin " + (l >= 0 ? "up" : "dn")} style={l >= 0 ? { left: zero + "%", width: at(l) - zero + "%" } : { left: at(l) + "%", width: zero - at(l) + "%" }} />}
            </span>
            <b className={s >= 0 ? "sp-good" : "sp-red"}>{pc(s)}</b>
            <span className={(l ?? 0) > 0 ? (turned(r) ? "sp-good rp-b" : "sp-good") : (l ?? 0) < 0 ? (turned(r) ? "sp-red rp-b" : "sp-red") : ""}>{pc(l)}{turned(r) && <span aria-label=" (changed direction)"> ↺</span>}</span>
          </div>); })}
      </div>
      {barsMore}
      <p className="sp-note">↺ marks a change of direction: a leader that slipped last month, or a laggard that gained.</p>
      <Cards items={rwCards(aheadCards(m).slice(0, cards))} />
      {turnedRows.length > 0 && <details className="sp-more"><summary>{rw("Industries that changed direction (")}{turnedRows.length}) ▾</summary>
        <ul className="sp-changed">{turnedRows.map((r) => <li key={r.slug}><Link to={gl(r.slug)}>{short(r.name)}</Link>: {pc(sixMonths(r))} over 6 months, {pc(lastMonth(r))} last month</li>)}</ul></details>}
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ Changed box this week · May change box next week
const KIND_IC: Record<Card["kind"], ReactNode> = {
  good: <path d="M4 14l4-4 3 3 5-6M12 7h4v4" />, watch: <><path d="M10 3l8 14H2z" /><path d="M10 8v4M10 14.5v.5" /></>,
  insight: <><path d="M10 3a5 5 0 0 0-3 9v2h6v-2a5 5 0 0 0-3-9z" /><path d="M8 17h4" /></>, warning: <><circle cx="10" cy="10" r="7" /><path d="M10 6v5M10 13.5v.5" /></>,
};
/** Task #449 (05 §6): "On Sector Pulse" says what Sector Pulse shows, in plain words (was "Does Sector Pulse agree?" with one-word answers). */
function AgreeCell({ a }: { a: OnPulse | null }) {
  if (!a) return <span className="sp-nil">No Sector Pulse reading</span>;
  // task #537 (dev pack 47 T14): the short verdict; what it rests on ("most of its stocks are not rising") is its title
  return <span className="rp-agree" title={`${a.chip}: ${a.line}`}><span className={"rp-ag rp-ag-" + a.tone}>{a.chip}</span></span>;
}
/** "This week": the box chip now, with "was …" under it; "Now": the chip, with "may move to …" under it (02 §4). */
const FromTo = ({ from, to, may = false }: { from: Box; to: Box; may?: boolean }) => <span className="r49-ft">{may ? <><BoxChip corner={from} /><small className="r49-sm">may move to {BOX[to].word}</small></> : <><BoxChip corner={to} /><small className="r49-sm">was {BOX[from].word}</small></>}</span>;
const AGREE_HELP = ("On Sector Pulse. Sector Pulse counts how many of the industry's stocks are rising. This says what it shows today, in plain words, beside the change of box.");
/** "What it means": the headline stays; the explanation opens below it from "Why ▾" ("Less ▴" when open). */
function Meaning({ kind, lead, text }: { kind: Card["kind"]; lead: string; text: string }) {
  const [open, setOpen] = useState(false);
  return <div className={"rp-mean sp-" + kind}><span className="sp-card-ic" aria-hidden="true"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{KIND_IC[kind]}</svg></span>
    <p><b>{lead}</b> <button type="button" className="r49-why" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Less ▴" : "Why ▾"}</button>{open && <span className="r49-why-x">{text}</span>}</p></div>;
}
export function ChangedRot({ m, mine, pulse, wal = mine, sectors = true }: { m: RotationMap; mine: Set<string>; pulse: Map<string, GroupRow>; wal?: Set<string>; sectors?: boolean }) {
  const mv = movedRows(m), { shown: mvShown, button: mvMore } = useShowAll(mv, 4), lead = changedLead(m, wal, sectors);
  const title = `Changed box this week: ${noun(mv.length, sectors)}`;
  return (
    <Section id="rp-changed" title={title} help={rw("Changed box this week. Industries whose box at this weekly close is different from last week's.")} sub="What changed, and what each change means.">
      {lead && <p className="r49-lead"><b>{lead.lead}</b> {lead.rest}</p>}
      {!mv.length ? <p className="sp-empty">{rw("No industry changed box this week.")}</p> :
        <Scroll label={rw("industries that changed box this week")}><table className="sp-tb rp-chg">
          <thead><tr><th scope="col">{sectors ? "Sector" : "Group"}</th><th scope="col">This week<Tip text="The box at this week's close; under it, the box at last week's close." label="About “This week”" /></th><th scope="col">Rank<Tip text="Its place among all ranked groups this week, 1 the strongest." label="About “Rank”" /></th><th scope="col">What it means</th><th scope="col" className="r49-div">On Sector Pulse<Tip text={rw(AGREE_HELP)} label="About “On Sector Pulse”" /></th></tr></thead>
          <tbody>{mvShown.map((x) => <tr key={x.r.slug} className={mine.has(x.r.slug) ? "sx-mine" : undefined}><td><Link to={gl(x.r.slug)} className="rp-ind" title={short(x.r.name)}><b>{short(x.r.name)}</b></Link>{wal.has(x.r.slug) && <Yours />}</td><td data-l="This week"><FromTo from={x.from} to={x.to} /></td>
            <td data-l="Rank"><b>{x.r.rank ?? "–"}</b> of {x.r.ranked}</td><td data-l="What it means"><Meaning {...changeMeaning(x.from, x.to, x.r)} /></td><td className="r49-div" data-l="On Sector Pulse"><AgreeCell a={onPulse(x.from, x.to, pulse.get(x.r.slug))} /></td></tr>)}</tbody>
        </table></Scroll>}
      {mvMore}
    </Section>
  );
}
export function MayMoveRot({ m, mine, pulse, sub = rw("Industries whose latest reading is already in another box. If next week's close agrees, they move."), why = true, wal = mine, sectors = true }: { m: RotationMap; mine: Set<string>; pulse: Map<string, GroupRow>; sub?: string; why?: boolean; wal?: Set<string>; sectors?: boolean }) {
  const mm = mayMoveRows(m), { shown: mmShown, button: mmMore } = useShowAll(mm, 4);
  return (
    <Section id="rp-next" title={`May change box next week: ${noun(mm.length, sectors)}`} help={rw("May change box next week. An industry changes box only after a weekly close confirms it. These industries' latest reading is already in another box.")} sub={sub}
      why={why ? "This is an early look, not a forecast. Some readings flip back the next week." : undefined}>
      {!mm.length ? <p className="sp-empty">{rw("No industry's newest reading sits in another box.")}</p> :
        <Scroll label={rw("industries that may change box next week")}><table className="sp-tb rp-chg">
          <thead><tr><th scope="col">{sectors ? "Sector" : "Group"}</th><th scope="col">Now<Tip text="Its box now; under it, the box its latest reading is already in." label="About “Now”" /></th><th scope="col">Rank<Tip text="Its place among all ranked groups this week, 1 the strongest." label="About “Rank”" /></th><th scope="col">What it means</th><th scope="col" className="r49-div">On Sector Pulse<Tip text={rw(AGREE_HELP)} label="About “On Sector Pulse”" /></th></tr></thead>
          <tbody>{mmShown.map((x) => <tr key={x.r.slug} className={mine.has(x.r.slug) ? "sx-mine" : undefined}><td><Link to={gl(x.r.slug)} className="rp-ind" title={short(x.r.name)}><b>{short(x.r.name)}</b></Link>{wal.has(x.r.slug) && <Yours />}</td><td data-l="Now"><FromTo from={x.from} to={x.to} may /></td>
            <td data-l="Rank"><b>{x.r.rank}</b> of {x.r.ranked}</td><td data-l="What it means"><Meaning {...mayMoveMeaning(x.from, x.to)} /></td><td className="r49-div" data-l="On Sector Pulse"><AgreeCell a={onPulse(x.from, x.to, pulse.get(x.r.slug))} /></td></tr>)}</tbody>
        </table></Scroll>}
      {mmMore}
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ Biggest rank moves in 4 weeks
/** Task #537 (dev pack 47 4.3d): one row of Rank moves: its rank 4 weeks ago and now, placed on one scale (the weakest on the left, rank 1 on the right). */
export type MoveRow = { slug: string; name: string; mv: number; then: number; now: number; pos: [number, number]; box: string };
export function rankMoveRows(m: RotationMap, up: boolean): { rows: MoveRow[]; of: number } {
  const of = m.rows.filter((r) => r.rank != null).length || Math.max(0, ...m.rows.map((r) => r.ranked ?? 0)) || 1;
  const pos = (r: number) => (of > 1 ? ((of - r) / (of - 1)) * 100 : 100);
  const by = new Map(m.rows.map((r) => [r.slug, r]));
  const list = (up ? m.climbers_4w : m.fallers_4w).slice(0, 5);
  return { of, rows: list.map((x) => {
    const mv = Math.abs(x.change), now = x.rank, then = up ? now + mv : now - mv, r = by.get(x.slug), c = r?.corner as Box | undefined;
    return { slug: x.slug, name: x.name, mv, then, now, pos: [pos(then), pos(now)] as [number, number], box: c && c in BOX ? BOX[c].word : "" };
  }) };
}
export function RankMovesRot({ m, mine, cards = 99, wal = mine }: { m: RotationMap; mine: Set<string>; cards?: number; wal?: Set<string> }) {
  const labels = m.rank_weeks_labels ?? m.rank_weeks, day = (s?: string) => (s ? s.replace(/ \d{4}$/, "") : "");
  const since = day(labels[labels.length - 5]), nowD = day(labels[labels.length - 1]);
  const up = rankMoveRows(m, true), dn = rankMoveRows(m, false), N = up.of;
  const nav = useNavigate(), tt = useTT();
  const col = (c: { rows: MoveRow[] }, isUp: boolean) => (
    <div className={"spx-rmv-col " + (isUp ? "is-up" : "is-dn")}>
      <p className="spx-rmv-cap">{isUp ? "Climbed most" : "Fell most"}<small>{isUp ? "places gained" : "places lost"}</small></p>
      <div className="spx-rmv-ax" aria-hidden="true"><span>{N}</span><span>weaker</span><span>stronger</span><span>1</span></div>
      {c.rows.map((r) => {
        const me = wal.has(r.slug), [a, b] = r.pos;
        const card = <><b>{short(r.name)}</b><span className="spx-tt-n">Rank {r.then} → {r.now} of {N} <em className={isUp ? "up" : "dn"}>{isUp ? "▲" : "▼"}{r.mv}</em></span>
          <span className="spx-tt-l">{since && nowD ? `${since} → ${nowD} · ` : ""}now {r.box}</span>{me && <span className="spx-tt-me">In your portfolio</span>}<span className="spx-tt-go">Opens the {rw("industry")} page →</span></>;
        return (
          <div key={r.slug} className={"spx-rmv-r" + (me || mine.has(r.slug) ? " is-me" : "")} tabIndex={0} aria-label={`${short(r.name)}: rank ${r.then} to ${r.now}, ${isUp ? "up" : "down"} ${r.mv}`}
            onMouseEnter={(e) => tt.show(e.currentTarget, card)} onMouseLeave={tt.hide} onFocus={(e) => tt.show(e.currentTarget, card)} onBlur={tt.hide}
            onKeyDown={(e) => { if (e.key === "Enter" && e.target === e.currentTarget) nav(gl(r.slug)); }}>
            <Link className="spx-rmv-n" to={gl(r.slug)} tabIndex={-1}>{short(r.name)}{me && <Wallet />}</Link>
            <span className="spx-rmv-t" aria-hidden="true"><s style={{ left: Math.min(a, b).toFixed(2) + "%", width: Math.abs(b - a).toFixed(2) + "%" }} /><i className="from" style={{ left: a.toFixed(2) + "%" }} /><i className="to" style={{ left: b.toFixed(2) + "%" }} /></span>
            <span className="spx-rmv-v"><b>{isUp ? "▲" : "▼"}{r.mv}</b><small>{r.then} → {r.now}</small></span>
          </div>);
      })}
    </div>
  );
  return (
    <Section id="rp-moves" title="Biggest rank moves in 4 weeks" help={rw("Biggest rank moves. The industries that climbed or fell the most places in the ranking over the last 4 weekly closes. Each line runs from its rank 4 weeks ago (the hollow dot) to its rank now (the filled dot), on one scale: the weakest on the left, rank 1 on the right.")}
      sub={<>{rw(`Places climbed or fallen in the ranking since ${since || "4 weeks ago"}.`)}{wal.size > 0 && " The wallet mark shows your " + rw("industries") + "."}</>}>
      <div className="rp-moves spx-rmv-host">
        {up.rows.length || dn.rows.length ? <div className="spx-rmv">
          <div className="spx-rmv-cols">{col(up, true)}{col(dn, false)}</div>
          <p className="spx-rmv-key"><span><i className="from" /> 4 weeks ago{since ? ` (${since})` : ""}</span><span><i className="to" /> now ({nowD || "this week"}) · Rank 1 is the strongest, on the right</span></p>
        </div> : <p className="sp-empty">{rw("No industry moved in the ranking over the last 4 weeks.")}</p>}
        <div className="rp-mvcards">{rwCards(rankMoveCards(m).slice(0, cards)).map((c) => <InsightCard key={c.title} c={c} />)}</div>
      </div>
      {tt.node}
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ The four boxes
export function FourBoxes({ m, mine, wal = mine }: { m: RotationMap; mine: Set<string>; wal?: Set<string> }) {
  const [open, setOpen] = useState<Set<Box>>(new Set());
  const nRanked = m.rows.filter((r) => r.rank != null).length;
  return (
    <Section id="rp-four" title={rw("The four boxes, in the order industries usually move")} help={rw(`The four boxes. Industries tend to move from Behind but gaining to Ahead and gaining, then Ahead but slowing, then ${BOX.behind_slipping.word}, and round again. The order is typical, not fixed: industries can skip a box or turn back, and after ${BOX.behind_slipping.word} the cycle starts again.`)}
      sub={<>{rw(`The number is each industry's rank, 1 to ${nRanked}.`)}{wal.size > 0 && <> <span className="r49-nb"><Wallet spoken /> marks your {rw("industries")}.</span></>}</>}>
      <div className="rp-four">{CYCLE.map((b, i) => { const rows = m.rows.filter((r) => r.corner === b).sort((x, y) => (x.rank ?? 999) - (y.rank ?? 999)), all = open.has(b); return (
        <Fragment key={b}>
          {i > 0 && <span className="rp-four-arrow" aria-hidden="true">→</span>}
          <div className={"rp-fb rp-fb-" + BOX[b].tone}>
            <p className="rp-fb-h"><span className={"rp-fb-t rp-t-" + BOX[b].tone}>{BOX[b].arrow} {BOX[b].word}</span><Tip text={`${BOX_MEANING[b]} ${BOX_HELP[b]} What to watch next: ${WATCH_NEXT[b]}`} label={`About “${BOX[b].word}”`} /><b>{rows.length}</b></p>
            {/* task #537 (dev pack 47 T13): the box's two time spans as two marks; its sentence is their accessible name, and joins the i with What to watch next */}
            <p className="rp-fb-x spx-fb-l"><TwoMarks say={BOX_MEANING[b]} marks={[{ k: "6 months", up: b.startsWith("ahead"), word: b.startsWith("ahead") ? "▲ ahead" : "▼ behind" }, { k: "Last month", up: b.endsWith("gaining"), word: b.endsWith("gaining") ? "▲ gaining" : "▼ losing" }]} /></p>
            <ul className="rp-fb-l">{(all ? rows : rows.slice(0, FOUR_SHOW)).map((r) => <li key={r.slug}><Link to={gl(r.slug)}><span className={"rp-fb-n rp-n-" + BOX[b].tone}>{r.rank ?? "–"}</span><span className="r49-fbn">{short(r.name)}{wal.has(r.slug) && <Wallet />}</span></Link></li>)}</ul>
            {rows.length > FOUR_SHOW && <button type="button" className="sx-fbmore" aria-expanded={all} onClick={() => { const n = new Set(open); if (all) n.delete(b); else n.add(b); setOpen(n); }}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>}
          </div>
        </Fragment>); })}</div>
    </Section>
  );
}

export const ROT_WORDS: [string, string][] = [
  ["The average group", ("All the industry groups counted equally, in both views. Every figure on this page is how far an industry is ahead of (+) or behind (−) it")],
  ["Box", ("Where an industry sits on the map: ahead or behind the average group over 6 months, and gaining or slowing against it over the last month")],
  ["Ahead and gaining", BOX_MEANING.ahead_gaining.replace(/\.$/, "")], ["Ahead but slowing", BOX_MEANING.ahead_slowing.replace(/\.$/, "")],
  ["Behind but gaining", BOX_MEANING.behind_gaining.replace(/\.$/, "")], ["Behind and slowing", BOX_MEANING.behind_slipping.replace(/\.$/, "")],
  ["Rank", ("An industry's place on one list of all ranked groups each week, 1 the strongest")],
  ["May change box", "Its latest reading is already in another box; if next week's close agrees, it moves"],
  ["Taking part", ("How many of the industry's stocks are above their medium-term trend: Most, Some or Few. A lead most stocks share is broad")],
  ["Path", ("The route an industry's dot took on the map over the last 8 weekly closes")],
  ["% ahead or behind", ("+5% means the industry did 5% better than the average group over that time; −5%, 5% worse")],
  ["Sector Pulse", ("Our other sector page: it counts how many of each industry's stocks are rising, updated every morning")],
];
export { LEVEL, nextBox };
