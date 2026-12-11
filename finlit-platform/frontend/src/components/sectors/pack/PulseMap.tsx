// Sector Pulse, the map and the mood chart (task #333, developer file 30: addition 4 and polish 3, 4, second pass 1, final check 4 and 6).
//  - HoverCard: pointing at (or focusing) a square or a dot shows its name, "Yours", its state and box chips, stocks rising (N of M), how far below its 1-year high, its
//    rank and 6 months against the average. Pressing still opens the group's page.
//  - SectorMap: a key of the states above the map, one per state with its count (always in the order deep fall, bouncing, rising, no signal, losing, below trend),
//    and apart from it "Show: Only my sectors · Names"; the member's own dots have a ring. Task #537 (J6): drawn at its box's real width, axes fitted to the data,
//    names placed without overlaps. Under it a slider and a Play button: the slider's last stop is the latest close
//    and where it opens; moving it places every dot where its group stood at that weekly close (GET /api/sector-playback), coloured by its reading then, with the
//    date beside; names hide while off the latest week. Play runs the year in about 14 seconds. Filters keep working during playback.
//  - MoodWeeks: "The market's mood, week by week": one column per weekly close (week_ends of /api/sector-history). Opens on Simple: 3 groups; a switch shows all
//    6 states. Pointing at or pressing a column shows that week's counts and the change on the week before in a line under the chart.
// Describes, never advises. Styles: styles/sector-pages.css.
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import type { Board, GroupRow, StateCode } from "../../../lib/sectors";
import type { IndustryMap } from "../../../lib/sectorExtra";
import type { SectorHistory, StateKey } from "../../../lib/sectorHistory";
import { COLOUR, MEANING, OF_CODE, WORD, belowHigh, dayMon, groupsN, keyOf, risingOf, short } from "../../../lib/pulsePack";
import { gl, sq, tw, wordsShow } from "../../../lib/groupWords";
import { Wallet, BoxChip, Cards, Scroll, Section, StateChip } from "./Common";
import { LETTER, leftOff, placeNames, textW, useBoxWidth, type Box2 } from "./Charts537";
import { afterDot, capFirst } from "../../../lib/dots";

// ------------------------------------------------------------------------------------------------ the hover card
export function HoverCard({ r, mine, at }: { r: GroupRow; mine: boolean; at: { x: number; y: number } }) {
  const up = risingOf(r), pts = r.rotation?.strength_pts;
  return (
    <div className="sx-hc" role="tooltip" style={{ left: at.x, top: at.y }}>
      <b>{short(r.name)}{mine && <Wallet />}</b>
      <div className="sx-hcc"><StateChip k={keyOf(r)} /><BoxChip corner={r.rotation?.corner} /></div>
      <dl>
        <div><dt>Stocks rising</dt><dd>{up ?? "–"} of {r.stocks_counted}</dd></div>
        <div><dt>Below its 1-year high</dt><dd>{belowHigh(r.index_vs_52w_high) ?? "–"}</dd></div>
        <div><dt>Rank</dt><dd>{r.rotation?.rank != null ? `${r.rotation.rank} of ${r.rotation.ranked}` : "–"}</dd></div>
        <div><dt>6 months against the average</dt><dd>{pts == null ? "–" : `${pts > 0 ? "+" : pts < 0 ? "−" : ""}${Math.abs(pts).toFixed(1)} pts`}</dd></div>
      </dl>
      <small>Press to open its page.</small>
    </div>
  );
}
/** A card shown beside the element the pointer or focus is on, placed inside `box` (a positioned wrapper). */
export function useHover(box: React.RefObject<HTMLElement | null>) {
  const [h, setH] = useState<{ slug: string; x: number; y: number } | null>(null);
  const show = (slug: string, el: Element) => {
    const b = box.current?.getBoundingClientRect(), e = el.getBoundingClientRect();
    if (!b) return;
    const w = 270, x = Math.min(Math.max(0, e.right - b.left + 8), Math.max(0, b.width - w));
    setH({ slug, x: e.right - b.left + 8 + w > b.width ? Math.max(0, e.left - b.left - w - 8) : x, y: Math.max(0, e.top - b.top - 4) });
  };
  return { h, show, hide: () => setH(null) };
}

// ------------------------------------------------------------------------------------------------ the map
const MAP_ORDER: StateKey[] = ["crash", "bouncing", "rising", "no_signal", "losing", "sold_off"];
type Play = { weeks: string[]; groups: { slug: string; name: string; rising: (number | null)[]; below_high: (number | null)[]; state: (StateCode | null)[] }[] };
const PLAY_MS = 14_000;
export type MapPt = { slug: string; name: string; rising: number; below: number; state: StateKey; mine: boolean };

/** Task #537 (dev pack 47 J6): the sector map drawn at its box's width `w`. The down axis fits the data (0 to the next 5% past the furthest dot, at least 20%), the two
 *  zones keep the site's thresholds (half rising; 15% below the high), names are placed beside their dots and never over a dot, a name or a zone label (a name with no
 *  room is left off and counted), the axis titles sit outside the ticks. Pure, so a test can read the geometry. */
export function sectorMapLayout(pts: MapPt[], w: number, names: boolean, family?: string) {
  const narrow = w < 640, L = narrow ? 40 : 48, R = 14, T = 30, B = 48;
  const H = Math.round(Math.max(narrow ? 300 : 340, Math.min(460, w * 0.36))), pw = w - L - R, ph = H - T - B;
  const far = Math.max(0, ...pts.map((p) => -Math.min(0, p.below)));
  const ymax = Math.max(20, Math.ceil((far + 2) / 5) * 5);
  const sx = (v: number) => L + (Math.max(0, Math.min(100, v)) / 100) * pw, sy = (v: number) => T + (Math.min(Math.max(0, v), ymax) / ymax) * ph;   // v: % below the high, 0 at the top
  const r = pts.length > 25 ? 5 : 6.5;
  const yTicks: number[] = []; for (let v = 0; v <= ymax; v += 5) yTicks.push(v);
  const zoneUp = "Rising and near highs", zoneDn = "Falling and far from highs";
  const taken: Box2[] = [{ x: sx(50), y: T - 24, w: 70, h: 16 }];
  const zuW = textW(zoneUp, 600, family), zdW = textW(zoneDn, 600, family);
  taken.push({ x: sx(100) - 8 - zuW, y: sy(0) + 4, w: zuW, h: 15 }, { x: sx(0) + 8, y: sy(ymax) - 20, w: zdW, h: 15 });
  const dots = pts.map((p) => ({ ...p, cx: sx(p.rising), cy: sy(-p.below) }));
  for (const d of dots) taken.push({ x: d.cx - r - 2, y: d.cy - r - 2, w: 2 * r + 4, h: 2 * r + 4 });
  const order = [...dots].sort((a, b) => Number(b.mine) - Number(a.mine) || a.cy - b.cy || b.cx - a.cx);
  const placed = names ? placeNames(order.map((d) => ({ id: d.slug, text: short(d.name), cx: d.cx, cy: d.cy, strong: d.mine })), r, { left: L, right: L + pw, top: T, bottom: T + ph }, taken, family) : { labels: [], hidden: 0 };
  return { w, H, L, T, pw, ph, ymax, r, sx, sy, yTicks, dots, labels: placed.labels, hidden: placed.hidden, zoneUp, zoneDn };
}

export function SectorMap({ m, b, mine }: { m: IndustryMap; b: Board; mine: Set<string> }) {
  const nav = useNavigate();
  const view = wordsShow();
  void b;   // the board: the map reads its own data (m)
  const pq = useQuery<Play, ApiError>({ queryKey: ["sector-playback", view], queryFn: () => apiGet<Play>("/api/sector-playback" + sq()), staleTime: 3_600_000, retry: false });
  const weeks = pq.data?.weeks ?? [], last = Math.max(0, weeks.length - 1);
  const [wk, setWk] = useState<number | null>(null), [playing, setPlaying] = useState(false);
  const at = wk == null ? last : wk, latest = wk == null || at === last;
  const [off, setOff] = useState<Set<StateKey>>(new Set()), [onlyMine, setOnlyMine] = useState(false), [names, setNames] = useState(true);
  const [boxRef, W, boxEl] = useBoxWidth<HTMLDivElement>(1000);
  const [tip, setTip] = useState<string | null>(null);
  useEffect(() => {
    if (!playing || !weeks.length) return;
    const step = Math.max(60, Math.round(PLAY_MS / weeks.length));
    const t = setInterval(() => setWk((v) => Math.min(last, (v == null ? last : v) + 1)), step);
    return () => clearInterval(t);
  }, [playing, weeks.length, last]);
  useEffect(() => { if (playing && wk != null && wk >= last) setPlaying(false); }, [playing, wk, last]);   // Play stops at the latest close
  const pg = useMemo(() => new Map((pq.data?.groups ?? []).map((g) => [g.slug, g])), [pq.data]);
  const pts: MapPt[] = m.rows.map((r) => {
    if (latest) return { slug: r.slug, name: r.name, rising: r.rising, below: r.below_high, state: r.state, mine: mine.has(r.slug) };
    const g = pg.get(r.slug), s = g?.state[at];
    return g && g.rising[at] != null && g.below_high[at] != null && s ? { slug: r.slug, name: r.name, rising: g.rising[at]!, below: g.below_high[at]!, state: OF_CODE[s] ?? "no_signal", mine: mine.has(r.slug) } : null;
  }).filter((d): d is MapPt => !!d).filter((d) => !off.has(d.state) && (!onlyMine || d.mine));
  const family = boxEl && typeof getComputedStyle === "function" ? getComputedStyle(boxEl).fontFamily || undefined : undefined;
  const g = sectorMapLayout(pts, W, names && latest, family);
  const counts = (k: StateKey) => m.rows.filter((r) => r.state === k).length;
  const near = m.rows.filter((r) => r.rising >= 50 && r.below_high > -15);
  const tog = (k: StateKey) => setOff((s) => { const n = new Set(s); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  const f1 = (n: number) => n.toFixed(1);
  const on = tip ? g.dots.find((d) => d.slug === tip) : undefined;
  const tipAt = on ? { left: on.cx + 14 + 240 > W ? Math.max(0, on.cx - 14 - 240) : on.cx + 14, top: Math.max(0, on.cy - 46) } : null;
  const unit = wordsShow() === "sectors" ? "sector" : "industry";
  return (
    <Section id="sp-map" title={tw("Industry map")} help={tw("Industry map. Each dot is one industry. Across: out of every 100 of its stocks, how many are rising. Down: how far its typical stock is below its 1-year high. The colour is its state. The corners are a way to read the map, not a ranking.")}
      sub={tw("Each dot is an industry, coloured by its state.")}>
      {/* J6: the controls read as a key (no tick boxes; an empty dot when a state is off; states with none this week dimmed), and the two display options sit apart */}
      <div className="sx-fl sx-mapf spx-mapf9" role="group" aria-label="Show on the map">
        {MAP_ORDER.map((k) => <button key={k} type="button" className={"rp-tg" + (off.has(k) ? "" : " on") + (counts(k) ? "" : " spx-zero")} aria-pressed={!off.has(k)} onClick={() => tog(k)}><span className="rp-tick" aria-hidden="true">✓</span><i className="sx-dot" style={{ background: COLOUR[k] }} aria-hidden="true" />{WORD[k]} <small>{counts(k)}</small></button>)}
        {mine.size > 0 && <span className="sx-mapkey"><i className="sx-ring" aria-hidden="true" />Ringed dot: in your portfolio</span>}{/* task #448 (02 §3 Map, 04 §1) */}
        <span className="spx-mapopt"><span className="spx-mapopt-k">Show</span>
          {mine.size > 0 && <button type="button" className={"rp-tg" + (onlyMine ? " on" : "")} aria-pressed={onlyMine} onClick={() => setOnlyMine(!onlyMine)}><span className="rp-tick" aria-hidden="true">✓</span>{tw("Only my industries")}</button>}
          <button type="button" className={"rp-tg" + (names ? " on" : "")} aria-pressed={names} onClick={() => setNames(!names)}><span className="rp-tick" aria-hidden="true">✓</span>Names</button></span>
      </div>
      <div className="spx-map9">
        <div className="spx-map9-c" ref={boxRef}>
          <svg className="spx-map9-svg" width={g.w} height={g.H} viewBox={`0 0 ${g.w} ${g.H}`} role="group" data-testid="map-chart"
            aria-label={`Each dot is ${unit === "sector" ? "a sector" : "an industry"}: across, how many of its stocks are rising; down, how far it is below its 1-year high${latest ? "" : `, at the close of ${weeks[at] ? dayMon(weeks[at]) : ""}`}.`}>
            <rect className="spx-mz-up" x={f1(g.sx(50))} y={f1(g.sy(0))} width={f1(g.sx(100) - g.sx(50))} height={f1(g.sy(15) - g.sy(0))} />
            {g.ymax > 15 && <rect className="spx-mz-dn" x={f1(g.sx(0))} y={f1(g.sy(15))} width={f1(g.sx(50) - g.sx(0))} height={f1(g.sy(g.ymax) - g.sy(15))} />}
            {[0, 25, 50, 75, 100].map((v) => <g key={"x" + v}><line className={v === 50 ? "spx-mg-mid" : "spx-mg"} x1={f1(g.sx(v))} x2={f1(g.sx(v))} y1={g.T} y2={g.T + g.ph} />
              <text className="spx-mt" x={f1(g.sx(v))} y={g.T + g.ph + 17} textAnchor={v === 0 ? "start" : v === 100 ? "end" : "middle"}>{v}</text></g>)}
            {g.yTicks.map((v) => <g key={"y" + v}><line className="spx-mg" x1={g.L} x2={g.L + g.pw} y1={f1(g.sy(v))} y2={f1(g.sy(v))} /><text className="spx-mt" x={g.L - 8} y={f1(g.sy(v) + 4)} textAnchor="end">{v ? `−${v}` : 0}%</text></g>)}
            <text className="spx-mat" x={g.L - 8} y={g.T - 12} textAnchor="start">↓ Below its 1-year high</text>
            <text className="spx-mat" x={g.L + g.pw} y={g.H - 6} textAnchor="end">{g.w < 480 ? "Of every 100 stocks, how many are rising →" : "Out of every 100 of its stocks, how many are rising now →"}</text>
            <text className="spx-mat spx-mat-mid" x={f1(g.sx(50) + 6)} y={g.T - 12} textAnchor="start">half rising</text>
            <text className="spx-mzt up" x={f1(g.sx(100) - 8)} y={f1(g.sy(0) + 16)} textAnchor="end">{g.zoneUp}</text>
            {g.ymax > 15 && <text className="spx-mzt dn" x={f1(g.sx(0) + 8)} y={f1(g.sy(g.ymax) - 8)} textAnchor="start">{g.zoneDn}</text>}
            {g.labels.map((l) => <text key={"l" + l.id} className={"spx-ml" + (l.strong ? " is-mine" : "") + (tip === l.id ? " is-on" : "")} x={f1(l.x)} y={f1(l.y)} textAnchor={l.anchor}>{l.text}</text>)}
            {[...g.dots].sort((a, c) => Number(a.mine) - Number(c.mine)).map((d) => (
              <a key={d.slug} className={"spx-md" + (d.mine ? " is-mine" : "") + (tip === d.slug ? " is-on" : "")} href={gl(d.slug)} data-slug={d.slug}
                aria-label={`${short(d.name)}: ${Math.round(d.rising)} of 100 stocks rising, ${Math.abs(d.below).toFixed(1)}% below its 1-year high, ${WORD[d.state]}${d.mine ? ", in your portfolio" : ""}`}
                onClick={(e) => { e.preventDefault(); nav(gl(d.slug)); }} onMouseEnter={() => setTip(d.slug)} onMouseLeave={() => setTip(null)} onFocus={() => setTip(d.slug)} onBlur={() => setTip(null)}>
                <circle className="spx-md-hit" cx={f1(d.cx)} cy={f1(d.cy)} r={12} />
                {d.mine && <circle className="spx-md-ring sx-mdot" cx={f1(d.cx)} cy={f1(d.cy)} r={g.r + 3.5} />}
                <circle className={"spx-md-d spx-s-" + LETTER[d.state]} data-state={d.state} cx={f1(d.cx)} cy={f1(d.cy)} r={g.r} />
              </a>))}
          </svg>
        </div>
        {on && tipAt && <div className="spx-map9-tip" role="tooltip" style={tipAt}>
          <b>{short(on.name)}</b><span className="spx-mtip-st"><i className={"spx-sw spx-s-" + LETTER[on.state]} aria-hidden="true" />{WORD[on.state]}</span>
          <span>{Math.round(on.rising)} of every 100 stocks rising</span><span>{Math.abs(on.below).toFixed(1)}% below its 1-year high</span>
          {on.mine && <span className="spx-mtip-me">In your portfolio</span>}</div>}
        {g.hidden > 0 && <p className="spx-map9-note">{leftOff(g.hidden)}</p>}
      </div>
      {weeks.length > 1 && (
        <div className="sx-play">
          <button type="button" className="sx-pb" onClick={() => { if (!playing && at >= last) setWk(0); setPlaying(!playing); }}>{playing ? "Pause" : "Play"}</button>
          <label>Week<input type="range" min={0} max={last} value={at} aria-valuetext={weeks[at]} onChange={(e) => { setPlaying(false); setWk(+e.target.value); }} /></label>
          <span className="sx-pd" aria-live="polite">{weeks[at] ? `${dayMon(weeks[at])} ${weeks[at].slice(0, 4)}` : ""}</span>
          <span className="sx-pn">{latest ? "The latest close. Move the slider or press Play to see where each group stood at every weekly close of the last year." : "Names are hidden while the slider is off the latest week; they come back at the latest week."}</span>
        </div>)}
      <Cards items={[{ kind: "good", title: `${groupsN(near.length)} rising and near their highs`, text: "Top-right corner: half or more of their stocks are rising and the typical stock is close to its 1-year high." }]} />
      <details className="sp-more"><summary>{tw("Every industry on the map (")}{m.rows.length}) ▾</summary>
        <Scroll label={tw("every industry on the map")}><table className="sp-tb"><thead><tr><th scope="col">{tw("Industry")}</th><th scope="col">State</th><th scope="col" className="r">Stocks rising of 100</th><th scope="col" className="r">Below its 1-year high</th><th scope="col">Box</th></tr></thead>
          <tbody>{m.rows.map((r) => <tr key={r.slug} className={mine.has(r.slug) ? "sx-mine" : undefined}><td><Link to={gl(r.slug)}>{short(r.name)}</Link></td><td>{r.state_word}</td><td className="r">{Math.round(r.rising)}</td><td className="r">{belowHigh(r.below_high)}</td><td>{r.corner ?? "–"}</td></tr>)}</tbody></table></Scroll>
      </details>
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ the mood, week by week
/** Task #537 (dev pack 47 H3 + J6): "The market's mood, week by week". One column per weekly close, drawn in the page's six state colours: above the line the
 *  states whose stocks are turning up (Bouncing back after a deep fall, Bouncing back, Rising together), below it those not rising (Losing steam, Below trend); No
 *  clear signal is not drawn and the key says so. Drawn at the box's real width: the axis fits the data each way (gridlines every 5 sectors, 10 industries), the unit
 *  at the top of the axis, each bar's outer end rounded and its baseline end square, 2 px between segments, months ticked where they start, this week dated in bold
 *  and shaded. The chart is one slider (role="slider"): ← → / Home / End or the pointer pick a week; a card shows its counts and the line under it reads it out. */
const UP: StateKey[] = ["crash", "bouncing", "rising"], DOWN: StateKey[] = ["losing", "sold_off"], ALL6: StateKey[] = ["crash", "bouncing", "rising", "losing", "sold_off", "no_signal"];
const MONTH = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** The bold lead and the sentence that moved into the title's i (T11): "More sectors are below trend than rising." */
export function moodLead(up: number, down: number, up4: number | null, down4: number | null, ns: string): { b: string; rest: string } {
  const b = up < down ? `More ${ns} are below trend than rising.` : up > down ? `More ${ns} are rising than below trend.` : `As many ${ns} are rising as below trend.`;
  return { b, rest: ` This week ${up} ${up === 1 ? "is" : "are"} turning up (rising or bouncing back) and ${down} ${down === 1 ? "is" : "are"} not rising (losing steam or below trend)${up4 != null && down4 != null ? `; four weeks ago it was ${up4} and ${down4}` : ""}.` };
}
/** A bar segment with its outer corners rounded (the data end) and the baseline end square. */
function seg(x: number, y: number, w: number, h: number, roundTop: boolean, roundBot: boolean): string {
  const r = Math.min(3, w / 2, h), x1 = x + w, y1 = y + h, f = (n: number) => n.toFixed(1);
  let d = `M${f(x)} ${f(roundTop ? y + r : y)}`;
  d += roundTop ? ` Q${f(x)} ${f(y)} ${f(x + r)} ${f(y)} H${f(x1 - r)} Q${f(x1)} ${f(y)} ${f(x1)} ${f(y + r)}` : ` H${f(x1)}`;
  d += roundBot ? ` V${f(y1 - r)} Q${f(x1)} ${f(y1)} ${f(x1 - r)} ${f(y1)} H${f(x + r)} Q${f(x)} ${f(y1)} ${f(x)} ${f(y1 - r)} Z` : ` V${f(y1)} H${f(x)} Z`;
  return d;
}
export function MoodWeeks({ h }: { h: SectorHistory }) {
  const ends = h.week_ends ?? [], n = ends.length;
  const [on, setOn] = useState(n - 1), [tipOn, setTipOn] = useState(false);
  const [boxRef, w] = useBoxWidth<HTMLDivElement>(1000);
  const cols = useMemo(() => (h.week_ends ?? []).map((i) => {
    const c = Object.fromEntries(ALL6.map((k) => [k, 0])) as Record<StateKey, number>;
    for (const g of h.groups) { const s = g.states[i]; if (s) c[s]++; }
    return { date: h.dates[i], c, up: UP.reduce((a, k) => a + c[k], 0), down: DOWN.reduce((a, k) => a + c[k], 0) };
  }), [h]);
  if (!n) return <div className="sp-sec"><p className="sp-empty">The history is not available right now.</p></div>;
  const ns = tw("industries"), last = cols[n - 1], four = n >= 5 ? cols[n - 5] : null;
  const lead = moodLead(last.up, last.down, four?.up ?? null, four?.down ?? null, ns);
  const step = h.groups.length > 24 ? 10 : 5;
  const top = Math.max(step, Math.ceil(Math.max(...cols.map((c) => c.up)) / step) * step), bot = Math.max(step, Math.ceil(Math.max(...cols.map((c) => c.down)) / step) * step);
  const narrow = w < 640, L = narrow ? 30 : 40, R = 6, T = 18, B = 28;
  const ph = Math.round(Math.max(150, Math.min(narrow ? 220 : 280, (top + bot) * (narrow ? 6 : 8))));
  const Hh = T + ph + B, pw = w - L - R, col = pw / n, bw = Math.max(3, Math.min(18, col * 0.6)), ppu = ph / (top + bot), MID = T + top * ppu, GAP = 2;
  const grid: { v: number; y: number }[] = [];
  for (let v = step; v <= top; v += step) grid.push({ v, y: MID - v * ppu });
  for (let v = step; v <= bot; v += step) grid.push({ v, y: MID + v * ppu });
  const xNow = L + (n - 1) * col + col / 2, months: { x: number; label: string }[] = [];
  let lastM = -1;
  // J6: the date of this week ends at the chart's right edge when it would run past it; a month name is left off where it would touch the one before or the date
  const nowLabel = dayMon(last.date), nowW = textW(nowLabel, 600), nowEnd = xNow + nowW > w - 2;
  const nowLeft = nowEnd ? w - 2 - nowW : xNow;
  cols.forEach((c, j) => { const mo = Number(c.date.slice(5, 7)); if (mo !== lastM) { lastM = mo; const x = L + j * col + col / 2, prev = months[months.length - 1];
    if (!(xNow - x < 40 && j !== n - 1) && x + textW(MONTH[mo - 1]) + 6 < nowLeft && (!prev || x - prev.x > textW(prev.label) + 6)) months.push({ x, label: MONTH[mo - 1] }); } });
  const read = (j: number) => ALL6.filter((k) => cols[j].c[k]).map((k) => `${cols[j].c[k]} ${WORD[k].toLowerCase()}`);
  const pick = (j: number, tipShow = true) => { setOn(Math.max(0, Math.min(n - 1, j))); setTipOn(tipShow); };
  const key = (e: React.KeyboardEvent) => {
    const j = e.key === "ArrowRight" || e.key === "ArrowUp" ? Math.min(n - 1, on + 1) : e.key === "ArrowLeft" || e.key === "ArrowDown" ? Math.max(0, on - 1) : e.key === "Home" ? 0 : e.key === "End" ? n - 1 : -1;
    if (j >= 0) { e.preventDefault(); pick(j); }
  };
  const c = cols[on] ?? last, f = (v: number) => v.toFixed(1);
  const cx = L + on * col + col / 2, tipLeft = Math.max(0, cx + 14 + 220 > w ? cx - 14 - 220 : cx + 14);
  return (
    <Section id="sp-mood" title="The market's mood, week by week" help={tw(`The market's mood. At every weekly close each industry with a reading has one state. Above the line: how many were turning up (bouncing back after a deep fall, bouncing back or rising together); below it: how many were not rising (losing steam or below trend). No clear signal is not drawn.${lead.rest}`)}
      sub="One column a week: rising above the line, falling below.">
      <p className="sx-yr-lead"><b>{lead.b}</b></p>
      <figure className="spx-mood">
        <ul className="spx-mood-key">
          <li className="spx-mood-kh">Above the line, its stocks turning up</li>
          {UP.map((k) => <li key={k}><i className={"spx-sw spx-s-" + LETTER[k]} aria-hidden="true" />{WORD[k]}</li>)}
          <li className="spx-mood-kh">Below the line, not rising</li>
          {DOWN.map((k) => <li key={k}><i className={"spx-sw spx-s-" + LETTER[k]} aria-hidden="true" />{WORD[k]}</li>)}
          <li className="spx-mood-kn"><i className="spx-sw spx-s-N" aria-hidden="true" />{WORD.no_signal}: not drawn</li>
        </ul>
        <div ref={boxRef} className="spx-mood-box" role="slider" tabIndex={0} aria-label="The market's mood, week by week: choose a week" aria-valuemin={0} aria-valuemax={n - 1} aria-valuenow={on}
          aria-valuetext={`${dayMon(c.date)}: ${read(on).join(", ")}`} onKeyDown={key} onBlur={() => setTipOn(false)} onMouseLeave={() => pick(n - 1, false)}>
          <svg width={w} height={Hh} viewBox={`0 0 ${w} ${Hh}`} role="img" aria-label={`Each week from ${dayMon(cols[0].date)} to ${dayMon(last.date)}: ${ns} turning up above the line, the rest below`}>
            <text className="spx-mood-u" x={Math.max(L - 8, textW(ns) + 2)} y={T - 8}>{ns}</text>
            {grid.map((g) => <g key={g.y}><line className="spx-mood-g" x1={L} x2={w - R} y1={f(g.y)} y2={f(g.y)} /><text className="spx-mood-y" x={L - 8} y={f(g.y + 4)}>{g.v}</text></g>)}
            <text className="spx-mood-y" x={L - 8} y={f(MID + 4)}>0</text>
            {cols.map((k, j) => {
              const x = L + j * col + (col - bw) / 2, ups = UP.filter((s) => k.c[s]), dns = DOWN.filter((s) => k.c[s]);
              let y = MID - GAP / 2;
              const parts: React.ReactNode[] = [];
              ups.forEach((s, i) => { const hh = Math.max(1, k.c[s] * ppu - GAP); y -= hh; parts.push(<path key={s} className={"spx-s-" + LETTER[s]} d={seg(x, y, bw, hh, i === ups.length - 1, false)} />); y -= GAP; });
              y = MID + GAP / 2;
              dns.forEach((s, i) => { const hh = Math.max(1, k.c[s] * ppu - GAP); parts.push(<path key={s} className={"spx-s-" + LETTER[s]} d={seg(x, y, bw, hh, false, i === dns.length - 1)} />); y += hh + GAP; });
              return (
                <g key={j} className={"spx-mood-col" + (j === n - 1 ? " is-now" : "") + (j === on ? " is-on" : "")} data-i={j} onMouseMove={() => { if (j !== on || !tipOn) pick(j); }}>
                  <rect className="spx-mood-hit" x={f(L + j * col)} y={T} width={f(col)} height={ph} />{parts}
                </g>);
            })}
            <line className="spx-mood-mid" x1={L} x2={w - R} y1={f(MID)} y2={f(MID)} />
            {months.map((mo) => <g key={mo.x}><line className="spx-mood-t" x1={f(mo.x)} x2={f(mo.x)} y1={T + ph + 2} y2={T + ph + 6} /><text className="spx-mood-x" x={f(mo.x)} y={T + ph + 18}>{mo.label}</text></g>)}
            <text className="spx-mood-x is-now" x={f(nowEnd ? w - 2 : xNow)} y={T + ph + 18} style={nowEnd ? { textAnchor: "end" } : undefined}>{nowLabel}</text>
          </svg>
          {tipOn && <div className="spx-mood-tip" role="tooltip" style={{ left: tipLeft, top: T }}>
            <b>Week to {dayMon(c.date)}</b>{ALL6.filter((k) => c.c[k]).map((k) => <span key={k}><i className={"spx-sw spx-s-" + LETTER[k]} aria-hidden="true" />{WORD[k]}<em>{c.c[k]}</em></span>)}</div>}
        </div>
        <p className="spx-mood-read" aria-live="polite"><b>{dayMon(c.date)}</b> · {capFirst(read(on).map(afterDot).join(" · "))}</p>
      </figure>
    </Section>
  );
}
export { MEANING };
