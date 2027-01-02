// 14 Industry analysis, its first two tabs (developer file 54; founder, 29 Nov 2026: "the Sector Pulse and Rotation are leaving a lot of black/white space
// and don't feel impressive"). Each tab was one 760 px card of a chip, a sentence and four rows, the rest of the width empty. Now each is two halves.
// Industry now (Sector Pulse): the reading, its four figures as tiles, and beside it six months of the industry drawn as the industry page draws a year
// (how many of every 100 stocks were above their medium trend each day, with the state Sector Pulse gave it on a strip) and where it is in the cycle.
// Against other industries (Sector Rotation): the box, its four figures as tiles, and beside it the industry's path on the rotation map over the last weeks
// and its rank over 26 weeks. Every figure is the server's (the industry page, the rotation card); the words are lib/industryPack's and lib/standsPack's.
// Describes past prices and breadth; never advice.
import { fixOwn } from "../../lib/changeWords";
import { useMemo } from "react";
import { Link } from "react-router";
import { BoxChip, Cards, StateChip, Tip } from "../../components/sectors/pack/Common";
import { BOX, COLOUR, OF_CODE, STATE_HELP, WORD, keyOf } from "../../lib/pulsePack";
import { BOX_HELP, CYCLE, WATCH_NEXT, type Box } from "../../lib/rotationPack";
import { CORNER_WORD, type RotationCard, type TailPoint } from "../../lib/rotation";
import { chartGeometry, type GroupRow, type IndustryPage } from "../../lib/sectors";
import { CAN_COME_NEXT, CYCLE_STEPS, STATE_LEGEND, cycleNotes, cycleStep, dm, tiles } from "../../lib/industryPack";
import { ordinal, rotationLine } from "../../lib/standsPack";
import type { StateKey } from "../../lib/sectorHistory";
import { ChartZoom } from "../../components/ChartZoom";

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const sp = (x: number | null | undefined, dp = 1, unit = "%") => (x == null ? "–" : `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(dp)}${unit}`);
const Tile = ({ k, help, v, sub }: { k: string; help: string; v: string; sub?: string }) => (
  <div className="ws54-tile"><span className="ws54-k">{k}<Tip text={help} label={`About “${k}”`} /></span><b>{v}</b>{sub ? <small>{sub}</small> : null}</div>);

/** The last six months (126 sessions) of an industry page's history, its bands and events cut to them, for chartGeometry. */
export function lastSix(page: Pick<IndustryPage, "history" | "bands" | "events">, n = 126): Pick<IndustryPage, "history" | "bands" | "events"> {
  const h = page.history, a = Math.max(0, h.dates.length - n), first = h.dates[a];
  const cut = <T,>(xs: T[]) => xs.slice(a);
  return {
    history: { ...h, dates: cut(h.dates), above_9: cut(h.above_9), above_20: cut(h.above_20), above_50: cut(h.above_50), state_code: cut(h.state_code), index_vs_52w_high: cut(h.index_vs_52w_high), stocks_counted: cut(h.stocks_counted) },
    bands: first == null ? [] : page.bands.filter((b) => b.to >= first).map((b) => (b.from < first ? { ...b, from: first } : b)),
    events: first == null ? [] : page.events.filter((e) => e.date >= first),
  };
}

/** The weekly readings run by run, oldest first: each box the industry's reading sat in, from which week to which ("Ahead and gaining, 1 Oct to 13 Nov,
 *  7 weeks"). */
export function boxRuns(tail: Pick<TailPoint, "date" | "corner">[]): { corner: TailPoint["corner"]; from: string; to: string; weeks: number }[] {
  const out: { corner: TailPoint["corner"]; from: string; to: string; weeks: number }[] = [];
  for (const p of tail) { const l = out[out.length - 1]; if (l && l.corner === p.corner) { l.to = p.date; l.weeks += 1; } else out.push({ corner: p.corner, from: p.date, to: p.date, weeks: 1 }); }
  return out;
}
/** Each box's note in the usual order: where it is now, the box it came from, and the box industries usually move to next. */
export function orderNotes(corner: Box, previous: string | null | undefined): Record<Box, string> {
  const next = CYCLE[(CYCLE.indexOf(corner) + 1) % CYCLE.length];
  return Object.fromEntries(CYCLE.map((b) => [b, b === corner ? "here now" : b === previous ? "came from here" : b === next ? CAN_COME_NEXT : ""])) as Record<Box, string>;
}
const BoxMark = ({ c }: { c: string }) => { const b = BOX[c as Box]; return <span className={"ws54-boxm" + (b ? " sp-box-" + b.tone : " mid")} aria-hidden="true">{b ? b.arrow : "·"}</span>; };

// ------------------------------------------------------------------------------------------------ Industry now
export function PulseView({ g, page, ind }: { g: GroupRow; page: IndustryPage | null; ind: string }) {
  const k = keyOf(g), f = page ?? g;
  const six = useMemo(() => (page && page.history?.dates?.length ? lastSix(page) : null), [page]);
  const W = 600, H = 236, L = 30, R = 66, T = 10, B = 46;
  const geo = six ? chartGeometry(six, L, W - R, T, H - B) : null;
  const ser = six?.history.above_20 ?? [], n = ser.length, last = n ? ser[n - 1] : null;
  const months = six ? six.history.dates.map((d, i) => ({ d, i })).filter((o, i, a) => (i === 0 ? +o.d.slice(8, 10) <= 7 : o.d.slice(5, 7) !== a[i - 1].d.slice(5, 7))) : [];
  // task #542 (item 59e): the legend in the cycle's order (Sector Pulse's), not in the order the states first appear on the strip
  const seen = six ? new Set(six.bands.map((b) => OF_CODE[b.state_code])) : new Set<StateKey>(), present = STATE_LEGEND.filter((s) => seen.has(s));
  // task #542 (item 59c, d): the stage it is on (the deep fall is a kind of Bouncing back; No clear signal is between stages), on the date of the reading
  const here = cycleStep(k), notes = page ? cycleNotes(page) : {}, on = f.date ? dm(f.date) : null;
  const hereNote = (on ? `here on ${on}` : "here") + (k === "crash" ? " · After a deep fall" : "");
  const row = (lab: string, help: string, v: string) => <div className="ws-row"><span>{lab}<Tip text={help} label={`About “${lab}”`} /></span><b>{v}</b></div>;
  return (
    <div className="ws54" id="ws-now">
      <div className="sp-sec ws-box ws54-read">
        <p className="ws-cap">Sector Pulse · The last few days</p>
        <p className="ws-chiprow"><StateChip k={k} /><Tip text={STATE_HELP[k]} label="About the industry's state" />{page?.since_label && <span className="ws54-since">since {page.since_label}</span>}</p>
        {page?.summary && <p className="ws-txt">{fixOwn(page.summary)}</p>}
        {page ? <div className="ws54-tiles">{tiles(page).map((t) => <Tile key={t.k} k={t.k} help={t.help} v={t.v} sub={t.sub} />)}</div>
          : row("Stocks above their short trend", "Short trend. How many of the industry's stocks are above their average price of the last few weeks. It reacts first, so it moves a lot.", f.breadth?.above_9 == null ? "–" : `${Math.round(f.breadth.above_9)} of 100`)}
        {row("Stocks that held up at the last low", "Held up at the low. When the industry last made a low, how many of its stocks did NOT make a new low with it. A low number means the fall hit almost everyone, which is what a deep fall looks like.", f.held_up == null ? (f.higher_low_note ? "–" : "No recent low") : `${Math.round(f.held_up)} of 100`)}
        {row("Stocks counted", "Stocks counted. Only actively traded, established stocks are counted, so a few rarely traded names cannot swing the reading.", f.stocks_counted == null ? "–" : `${f.stocks_counted} of ${f.stocks_listed}`)}
        <Link className="sp-link" to={`/sectors/${g.slug}`}>Open the {ind} page →</Link>
      </div>
      {geo && n > 1 && <div className="sp-sec ws-box ws54-viz">
        <p className="ws-cap">Six months of {ind}</p>
        <p className="ws54-sub">Out of every 100 counted stocks in {ind}, how many were above their medium trend each day. The strip under the line is the state Sector Pulse gave the industry that day.</p>
        <ChartZoom label={`Six months of ${ind}`}><svg className="ws54-chart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${ind}: stocks above their medium trend out of 100 each day for six months${last == null ? "" : `, ${Math.round(last)} at the latest close`}; now ${WORD[k]}`}>
          <rect x={L} y={geo.y(100)} width={W - L - R} height={geo.y(70) - geo.y(100)} className="ws54-up" /><rect x={L} y={geo.y(30)} width={W - L - R} height={geo.y(0) - geo.y(30)} className="ws54-dn" />
          {[0, 50, 100].map((v) => <text key={v} x={L - 6} y={geo.y(v) + 4} className="ws54-tk" textAnchor="end">{v}</text>)}
          <line x1={L} x2={W - R} y1={geo.y(50)} y2={geo.y(50)} className="ws54-half" /><text x={W - R + 6} y={geo.y(50) + 4} className="ws54-tk">half</text>
          <text x={W - R + 6} y={geo.y(88)} className="ws54-tk ws54-tup ws54-bl-out">Most</text><text x={W - R + 6} y={geo.y(88) + 13} className="ws54-tk ws54-tup ws54-bl-out">rising</text>
          <text x={W - R + 6} y={geo.y(15)} className="ws54-tk ws54-tdn ws54-bl-out">Most</text><text x={W - R + 6} y={geo.y(15) + 13} className="ws54-tk ws54-tdn ws54-bl-out">falling</text>
          {/* task #725 (change 19): on a phone the two labels sit inside their green and red bands, one line each (in the right margin they were cut off) */}
          <text x={L + 6} y={geo.y(88) + 6} className="ws54-tk ws54-tup ws54-bl-in">Most rising</text><text x={L + 6} y={geo.y(15) + 6} className="ws54-tk ws54-tdn ws54-bl-in">Most falling</text>
          <path d={geo.path(ser)} className="ws54-line" fill="none" />
          {last != null && <><circle cx={geo.x(n - 1)} cy={geo.y(last)} r={4} className="ws54-dot" /><text x={geo.x(n - 1) - 8} y={geo.y(last) + (last > 80 ? 16 : -10)} textAnchor="end" className="ws54-now">{Math.round(last)} now</text></>}
          {geo.bandRects.map((b) => <rect key={b.from} x={Math.max(L, b.x)} y={H - B + 6} width={Math.max(1, Math.min(W - R, b.x + b.w) - Math.max(L, b.x))} height={12} fill={COLOUR[OF_CODE[b.code] ?? "no_signal"]}><title>{`${WORD[OF_CODE[b.code] ?? "no_signal"]}: ${dm(b.from)} to ${dm(b.to)}`}</title></rect>)}
          {months.map((o) => <text key={o.d} x={geo.x(o.i)} y={H - 8} className="ws54-tk" textAnchor="middle">{MON[+o.d.slice(5, 7) - 1]}</text>)}
        </svg></ChartZoom>
        {present.length > 0 && <ul className="ws54-lgd" aria-label="The strip's states">{present.map((s) => <li key={s}><i style={{ background: COLOUR[s] }} />{WORD[s]}</li>)}</ul>}
        <p className="ws-cap ws54-cyc-cap">Where it is in the cycle<Tip text="Most industries go round these stages: below trend, a bounce, rising together, then losing steam, and back to below trend. Many bounces fade before the next stage; this describes, it does not forecast." label="About the cycle" /></p>
        <ol className="ws54-cycle">{CYCLE_STEPS.map((s) => <li key={s} className={s === here ? "on" : ""} aria-current={s === here ? "step" : undefined}><span className="ws54-dotc" style={{ background: COLOUR[s] }} /><b>{WORD[s]}</b><small>{s === here ? hereNote : notes[s] || " "}</small></li>)}</ol>
        {/* task #542 (item 59a): the cycle is a loop, so the way back from Losing steam to Below trend is drawn */}
        <p className="ws54-loop"><span>back to {WORD.sold_off.toLowerCase()}, and round again</span></p>
        {!here && <p className="ws54-btw"><b>Between stages{on ? ` on ${on}` : ""}</b>: {WORD[k]}. {ind} is in none of the four stages at the moment.</p>}
      </div>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ Against other industries
/** The rotation map for one industry: x = its six-month return against the average industry, y = the last month's; one dot a week, oldest faintest. The
 *  middle is the average industry; each axis has its own scale (at least ±6 and ±3 points), so a path that moves mostly sideways still shows its turns. */
export function tailGeometry(tail: { strength: number; change: number }[], size = 300, pad = 30) {
  const sx = Math.max(6, ...tail.map((p) => Math.abs(p.strength))) * 1.2, sy = Math.max(3, ...tail.map((p) => Math.abs(p.change))) * 1.3, c = size / 2;
  return { c, sx, sy, x: (v: number) => c + (v / sx) * (c - pad), y: (v: number) => c - (v / sy) * (c - pad) };
}
export function RotationView({ rot, ind }: { rot: RotationCard | undefined; ind: string }) {
  const corner = rot && rot.corner && rot.corner !== "middle" ? rot.corner : null;
  const tail = (rot?.tail ?? []).slice().sort((a, b) => a.date.localeCompare(b.date));
  const hist = rot?.rank_history ?? [], worst = rot?.ranked || 37;
  const S = 300, tg = tailGeometry(tail, S);
  const RW = 600, RH = 124, rx = (i: number) => 30 + (i / Math.max(1, hist.length - 1)) * (RW - 70), ry = (r: number) => 8 + ((r - 1) / Math.max(1, worst - 1)) * (RH - 26);
  const rpts = hist.map((q, i) => (q.rank == null ? null : ([rx(i), ry(q.rank)] as [number, number])));
  const rd = rpts.map((q, i) => (q ? `${i && rpts[i - 1] ? "L" : "M"}${q[0].toFixed(1)},${q[1].toFixed(1)}` : "")).join("");
  const lastR = [...rpts].reverse().find(Boolean);
  const rank = rot?.rank == null ? "Not ranked yet" : `${rot.rank} of ${rot.ranked}${rot.rank_change_1w ? ` ${rot.rank_change_1w > 0 ? "▲" : "▼"}${Math.abs(rot.rank_change_1w)}` : ""}`;
  const take = rot?.breadth === "broad" ? "Most" : rot?.breadth === "between" ? "Some" : rot?.breadth === "narrow" ? "Few" : "–";
  const prev = rot?.previous_corner ?? CYCLE.find((b) => BOX[b].word === rot?.previous_corner_name) ?? null;   // the code, or the box named
  const runs = boxRuns(tail), notes = corner ? orderNotes(corner, prev) : null;
  return (
    <div className="ws54" id="ws-rot">
      <div className="sp-sec ws-box ws54-read">
        <p className="ws-cap">Sector Rotation · The last few months</p>
        {rot && corner ? <>
          <p className="ws-chiprow"><BoxChip corner={corner} /><Tip text={BOX_HELP[corner]} label={`About “${BOX[corner].word}”`} />{rot.weeks_in_corner != null && <span className="ws54-since">{rot.weeks_in_corner} {rot.weeks_in_corner === 1 ? "week" : "weeks"} in this box{rot.previous_corner_name ? `, after ${rot.previous_corner_name}` : ""}</span>}</p>
          <p className="ws-txt">{rotationLine(ind, rot)}</p>
          {rot.corner_meaning && <p className="ws54-mean"><span>This box</span>{rot.corner_meaning}.</p>}
          <div className="ws54-tiles">
            <Tile k="Rank" help={`Rank. The industry's place among the ${rot.ranked ?? "ranked"} ranked industries this week, by how it has done against the average industry. 1 is the strongest.`} v={rank} sub={rot.rank_best_26w != null && rot.rank_worst_26w != null ? `best ${rot.rank_best_26w}, lowest ${rot.rank_worst_26w} in 26 weeks` : undefined} />
            <Tile k="6 months, against the average industry" help="6 months. How many percentage points better (+) or worse (−) the industry did than the average industry over the last six months." v={sp(rot.strength_pts, 1, " pts")} />
            <Tile k="Last month, against the average" help="1 month. How many percentage points better (+) or worse (−) the industry's stocks did than the average industry over the last month." v={sp(rot.change_pts, 1, " pts")} />
            <Tile k="Stocks taking part" help="How many of its stocks are above their longer (50-day) average: Most, Some or Few. A lead most stocks share is broad." v={take} sub={rot.breadth_above_50 == null ? undefined : `${Math.round(rot.breadth_above_50)} of 100 above their longer trend`} />
          </div>
          {notes && <>
            <p className="ws-cap ws54-cyc-cap">Where it is in the usual order<Tip text="Industries tend to move from Behind but gaining to Ahead and gaining, then Ahead but slowing, then Behind and slowing, and round again. The order is typical, not fixed: an industry can skip a box or turn back." label="About the usual order" /></p>
            <ol className="ws54-cycle ws54-order">{CYCLE.map((b) => <li key={b} className={b === corner ? "on" : ""}><BoxMark c={b} /><b>{BOX[b].word}</b><small>{notes[b] || "\u00a0"}</small></li>)}</ol>
            <p className="ws54-loop"><span>back to {BOX[CYCLE[0]].word.toLowerCase()}, and round again</span></p>
            <p className="ws54-mean ws54-watch"><span>What to watch next</span>{WATCH_NEXT[corner!]}</p>
          </>}
          {rot.this_week_reading_name && rot.this_week_reading_name !== rot.corner_name && <Cards items={[{ kind: "watch", title: "May change box next week", text: `This week's reading is ${rot.this_week_reading_name}. The box changes only if the next weekly reading agrees.` }]} />}
          <Link className="sp-link" to="/sectors/rotation">Open Sector Rotation →</Link>
        </> : <p className="sp-note">{rot?.note ?? "No rotation reading for this industry yet: it has too few counted stocks, or this week's files are not in."}</p>}
      </div>
      {rot && corner && (tail.length > 1 || rd) && <div className="sp-sec ws-box ws54-viz">
        {tail.length > 1 && <>
          <p className="ws-cap">Its path on the rotation map<Tip text="Right of the middle: ahead of the average industry over six months; left: behind. Above the middle: gaining on it over the last month; below: slowing. One dot a week, the newest largest." label="About the map" /></p>
          <ChartZoom className="cz-r" label={`${ind} on the rotation map`}><div className="ws54-map">
            <svg className="ws54-quad" viewBox={`0 0 ${S} ${S}`} role="img" aria-label={`${ind} on the rotation map, ${tail.length} weeks from ${dm(tail[0].date)} to ${dm(tail[tail.length - 1].date)}: now ${CORNER_WORD[corner]}`}>
              <rect x={tg.c} y={0} width={tg.c} height={tg.c} className="ws54-q ag" /><rect x={tg.c} y={tg.c} width={tg.c} height={tg.c} className="ws54-q as" />
              <rect x={0} y={tg.c} width={tg.c} height={tg.c} className="ws54-q bs" /><rect x={0} y={0} width={tg.c} height={tg.c} className="ws54-q bg" />
              <line x1={tg.c} x2={tg.c} y1={0} y2={S} className="ws54-ax" /><line x1={0} x2={S} y1={tg.c} y2={tg.c} className="ws54-ax" /><text x={8} y={tg.c - 5} className="ws54-tk">average</text>
              <text x={S - 8} y={16} textAnchor="end" className="ws54-ql">Ahead and gaining</text><text x={S - 8} y={S - 8} textAnchor="end" className="ws54-ql">Ahead but slowing</text>
              <text x={8} y={S - 8} className="ws54-ql">Behind and slowing</text><text x={8} y={16} className="ws54-ql">Behind but gaining</text>
              <polyline points={tail.map((p) => `${tg.x(p.strength).toFixed(1)},${tg.y(p.change).toFixed(1)}`).join(" ")} className="ws54-trail" fill="none" />
              {tail.map((p, i) => { const on = i === tail.length - 1; return <circle key={p.date} cx={tg.x(p.strength)} cy={tg.y(p.change)} r={on ? 7 : 2.5 + (i / tail.length) * 2.5} className={on ? "ws54-tnow" : "ws54-tdot"} style={on ? undefined : { opacity: 0.35 + (0.6 * i) / tail.length }}><title>{`${dm(p.date)}: ${sp(p.strength, 1, " pts")} over 6 months, ${sp(p.change, 1, " pts")} last month`}</title></circle>; })}
              <text x={tg.x(tail[0].strength) + (tg.x(tail[0].strength) > S - 60 ? -8 : 8)} y={tg.y(tail[0].change) + 4} textAnchor={tg.x(tail[0].strength) > S - 60 ? "end" : "start"} className="ws54-tk">{dm(tail[0].date)}</text>
              {(() => { const lx = tg.x(tail[tail.length - 1].strength), ly = tg.y(tail[tail.length - 1].change), right = lx < S - 60; return <text x={lx + (right ? 12 : -12)} y={ly + 4} textAnchor={right ? "start" : "end"} className="ws54-now">now</text>; })()}
            </svg>
            <div className="ws54-mapside">
              <p className="ws54-mapnote">{`${tail.length} weeks, ${dm(tail[0].date)} to ${dm(tail[tail.length - 1].date)}. It moved from ${CORNER_WORD[tail[0].corner] ?? "the middle"} to ${CORNER_WORD[corner]}.`}</p>
              <p className="ws54-runs-h">Weekly readings<Tip text="The box each week's reading fell in. The industry's box changes only when two weekly readings in a row agree, so the readings can be a week ahead of the box." label="About the weekly readings" /></p>
              <ol className="ws54-runs">{runs.map((r) => <li key={r.from}><BoxMark c={r.corner} /><span><b>{CORNER_WORD[r.corner] ?? r.corner}</b><small>{r.from === r.to ? dm(r.from) : `${dm(r.from)} to ${dm(r.to)}`} · {r.weeks} {r.weeks === 1 ? "week" : "weeks"}</small></span></li>)}</ol>
            </div>
          </div></ChartZoom>
        </>}
        {rd && <>
          <p className="ws-cap ws54-cyc-cap">Rank over {hist.length} weeks<Tip text={`Its place among the ${worst} ranked industries each week; 1, the strongest, is at the top.`} label="About the rank chart" /></p>
          <ChartZoom className="cz-r" label={`${ind}: rank over ${hist.length} weeks`}><svg className="ws54-rank" viewBox={`0 0 ${RW} ${RH}`} role="img" aria-label={`Rank over ${hist.length} weeks: now ${rot.rank ?? "not ranked"} of ${worst}; best ${rot.rank_best_26w ?? "–"}, lowest ${rot.rank_worst_26w ?? "–"}`}>
            <text x={24} y={ry(1) + 4} textAnchor="end" className="ws54-tk">1</text><text x={24} y={ry(worst) + 4} textAnchor="end" className="ws54-tk">{worst}</text>
            <line x1={30} x2={RW - 40} y1={ry(Math.ceil(worst / 2))} y2={ry(Math.ceil(worst / 2))} className="ws54-half" />
            <path d={rd} className="ws54-line" fill="none" />
            {lastR && <><circle cx={lastR[0]} cy={lastR[1]} r={4} className="ws54-dot" /><text x={lastR[0] + 8} y={lastR[1] + 4} className="ws54-now">{rot.rank != null ? ordinal(rot.rank) : ""}</text></>}
            {hist.length > 1 && <><text x={30} y={RH - 2} className="ws54-tk">{dm(hist[0].date)}</text><text x={RW - 40} y={RH - 2} textAnchor="end" className="ws54-tk">{dm(hist[hist.length - 1].date)}</text></>}
          </svg></ChartZoom>
        </>}
      </div>}
    </div>
  );
}
