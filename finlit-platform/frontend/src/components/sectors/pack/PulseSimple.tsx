// Sector Pulse, Simple view, exactly as the "FinLit final pages" pack draws it (13 Nov 2026, docs/design/finlit-final-pages/05-sector-pulse-simple.jpg): Today in one minute,
// the market's mood, how your industries are doing, the cycle, all industries by state, the industry map, momentum and strength side by side, standout stocks, which stocks
// are counted, too small for a reading and the words on the page. Every figure is the server's; the sentences are worked out in lib/pulsePack.ts. Describes, never advises.
import { SecH } from "./SecHead";
import { IndexMeter, Invite, Notes, TodayCols, TwoSpans, WkBars, splitNote, useBarTips, type WkPart } from "./TodayBrief";
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import { CoLogo } from "../../CoLogo";
import { LockedBlock } from "../Parts";
import { useSectorHistory, type SectorHistory, type StateKey } from "../../../lib/sectorHistory";
import { useIndustryMap } from "../../../lib/sectorExtra";
import type { Board, CornerCode, GroupRow } from "../../../lib/sectors";
import {
  BOX, BOX_ORDER, COLOUR, MEANING, ORDER, WORD, allChip, allSectors, groupsN, groupsSplit, sectorsIn, belowHigh, dayMon, bouncedAgo, byState, headline, isEarly, keyOf, matrix, matrixCards, meansForYou, risingOf, short, statesAt, todayThree, yourCards, yourOrder,
  type Holding,
} from "../../../lib/pulsePack";
import { Wallet, BoxChip, Cards, InsideLine, Scroll, Section, Spark, StateChip, StateIcon, Tip, useAccount, useShowAll } from "./Common";
import { Strip, stateWord, weeksOf } from "./FullParts";
import { coTitle, shortLabel } from "../../../lib/companyLabel";
import { SxFold } from "./PulseLayout";
import { MySectorsAlert, PeerPills, YourShort, usePeerLabels, useShareNames } from "./YourSectors";
import { allValued, yourGroups, yourLead, type HeldShare } from "../../../lib/yourSectors";
import { valueBasis, valueNote } from "../../../lib/rotation449";
import { AlertBell } from "./SectorAlert";
import { StandoutTable } from "./StandoutTable";
import { TwoMarks } from "./Charts537";
import { useWatchlist } from "../../../lib/watchlist";
import { gl, sq, tw, wordsShow } from "../../../lib/groupWords";
import { capFirst } from "../../../lib/dots";
import { BAND_ID, BreadthBand, BreadthLink } from "../../p2/breadth/BreadthBand";
import { above as brAbove, ends as brEnds, type Breadth } from "../../../lib/p2breadth";

const n0 = (v: number) => v.toLocaleString("en-IN");

// ------------------------------------------------------------------------------------------------ Today in one minute
/** Task #448 (02 §1.3, fix 2): "the Nifty 50 is just 50 large companies, 7.3% above their 200-day average. Across all 1,235 stocks, only 48 in 100 are rising."
 *  Only when the Nifty 50 is above its 200-day average and more than half the groups are Sold off or Losing steam. The rising figure is every group's stocks above
 *  their medium trend, weighted by the stocks each group counts. */
export function marketUpLine(b: Board, p2?: { rising: number; counted: number }): string | null {
  const m = b.market, rows = b.rows;
  if (!m || m.above_200d !== true || m.pct_vs_200d == null || !rows.length) return null;
  const weak = rows.filter((r) => keyOf(r) === "sold_off" || keyOf(r) === "losing").length;
  if (weak * 2 <= rows.length) return null;
  const counted = rows.reduce((t, r) => t + (r.stocks_counted || 0), 0);
  const rising = rows.reduce((t, r) => t + ((r.breadth?.above_20 ?? 0) / 100) * (r.stocks_counted || 0), 0);
  if (!counted) return null;
  if (p2) return `the Nifty 50 is just 50 large companies, ${m.pct_vs_200d.toFixed(1)}% above their 200-day average. Across all ${p2.counted.toLocaleString("en-IN")} stocks, only ${p2.rising} in 100 are rising.`;   // Phase 2 pack 01: the breadth count (one place)
  return `the Nifty 50 is just 50 large companies, ${m.pct_vs_200d.toFixed(1)}% above their 200-day average. Across all ${counted.toLocaleString("en-IN")} stocks, only ${Math.round((rising / counted) * 100)} in 100 are rising.`;
}
/** Phase 2 pack 01 (task #632, FINDINGS §1 and §3): with Market breadth on, the page's "N of every 100 stocks rising" is the block's Rising (the 20-day simple average)
 *  for the same close, and "N counted" is the one scanned count the header and the block show. Null (today's figures) when the block is off or is for another close. */
export function p2Meter(b: Board, br: Breadth | undefined): { rising: number; counted: number } | null {
  if (!br || br.counted == null || br.as_of !== b.date) return null;
  const v = brAbove(brEnds(br).last, 0);
  return v == null ? null : { rising: Math.round(v), counted: br.counted };
}
export const TODAY_HELP = "Today in one minute. What changed at the latest close: how many groups are in each state now and a week ago, the index against the stocks, the last 8 weeks, and the few things worth knowing.";
export function TodayMinute({ b, h, mine = new Set<string>(), noShares = false, signedIn = false, forYou, onLabels, yours, breadth, allStep }: { b: Board; h: SectorHistory | undefined; mine?: Set<string>;
  /** Phase 2 pack 01 (flag p2_breadth): the Market breadth answer, or undefined (the step stays as it was) */ breadth?: Breadth; /** the All step's number and name, for the block's "By sector" link */ allStep?: string;
  /** no shares and no watchlist: the market alone, then one invitation */ noShares?: boolean; signedIn?: boolean;
  /** For you this week, the left half (task #537, T1) */ forYou?: React.ReactNode; /** opens "What the labels mean" from the ⋯ menu */ onLabels?: () => void;
  /** the member's groups with their share of the portfolio, for "Yours:" in the bars' cards (K9) */ yours?: Map<string, number> }) {
  // task #537 (dev pack 47: T1, T9, J5, K2, K9): the market half is the verdict, last week against this week, the index against the stocks, the last 8 weeks and
  // the notes, one line each; the sentences these replace move into the i buttons
  const rows = b.rows, now = statesAt(h, 0), week = statesAt(h, 1);
  void now; void mine;
  const p2 = p2Meter(b, breadth);
  const [brOpen, setBrOpen] = useState(false);
  const openBand = () => {
    setBrOpen(true);
    requestAnimationFrame(() => { const el = document.getElementById(BAND_ID); el?.scrollIntoView?.({ behavior: "smooth", block: "start" }); el?.querySelector<HTMLButtonElement>("button")?.focus({ preventScroll: true }); });
  };
  const hd = headline(rows, now, week, sectorsIn(b)), upLine = marketUpLine(b, p2 ?? undefined);
  const tips = useBarTips();
  const noun = wordsShow() === "sectors" ? "sector" : "group", ns = noun + "s";
  const name = new Map(rows.map((r) => [r.slug, short(r.name)]));
  const ends = h?.week_ends ?? [], prev = ends.length >= 2 ? ends[ends.length - 2] : null;
  const wasOf = (slug: string): StateKey | null => (prev == null ? null : h?.groups.find((g) => g.slug === slug)?.states[prev] ?? null);
  const parts: WkPart[] = ORDER.filter((k) => k !== "no_signal" || rows.some((r) => keyOf(r) === k)).map((k) => {
    const nowRows = rows.filter((r) => keyOf(r) === k), wasRows = prev == null ? [] : rows.filter((r) => wasOf(r.slug) === k);
    return { key: k, word: WORD[k], colour: COLOUR[k], ink: INK[k], now: nowRows.length, was: prev == null ? null : wasRows.length,
      namesNow: nowRows.map((r) => short(r.name)), namesWas: wasRows.map((r) => short(r.name)), up: k === "sold_off" || k === "losing" ? "bad" : "good",
      yours: yours ? nowRows.filter((r) => yours.has(r.slug)).map((r) => `${short(r.name)} ${Math.round(yours.get(r.slug)!)}%`) : undefined };
  });
  const wkLabel = `${ns[0].toUpperCase() + ns.slice(1)} by state. ` + parts.map((p) => `${p.word} ${p.now}${p.was != null && p.was !== p.now ? ` (was ${p.was})` : ""}`).join(", ");
  // the index against the stocks: every counted stock above its medium trend, weighted by the stocks each group counts (as the line it replaces)
  const counted = p2 ? p2.counted : rows.reduce((t, r) => t + (r.stocks_counted || 0), 0);
  const risingN = p2 ? p2.rising : counted ? Math.round((rows.reduce((t, r) => t + ((r.breadth?.above_20 ?? 0) / 100) * (r.stocks_counted || 0), 0) / counted) * 100) : null;
  const pctIdx = b.market?.pct_vs_200d ?? null;
  const cards = todayThree(rows).map((c) => splitNote({ ...c, title: tw(c.title), text: tw(c.text) }));   // worded for the view, as Cards did
  const d = b.date ? new Date(b.date + "T00:00:00Z") : null;
  const weekTo = d ? `Week to ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getUTCDay()]} ${dayMon(b.date)}` : null;
  const market = (
    <article className="spx-mkt" aria-labelledby="spx-mkt-h">
      <p className="spx-k" id="spx-mkt-h">The market this week<Tip label="About “The market this week”" text={tw(`${hd.lead}${hd.rest}${hd.sub ? " " + hd.sub : ""}`)} /></p>
      <p className={"spx-verdict spx-verdict-l spx-t-" + hd.tone}><b className={"sx-hl sx-hl-" + hd.tone}>{hd.lead}</b></p>
      <WkBars parts={parts} noun={noun} ns={ns} label={wkLabel} tips={tips} />
      {pctIdx != null && risingN != null && <IndexMeter pct={pctIdx} rising={risingN} counted={counted}
        help={<Tip label="About “The index and the stocks”" text={upLine && risingN < 50 ? `Yet the market is up: ${upLine}` : `The Nifty 50 is just 50 large companies, measured against its 200-day average. The meter counts every one of the ${counted.toLocaleString("en-IN")} stocks above its medium trend, out of every 100.`} />} />}
      {breadth && <BreadthLink onOpen={openBand} />}
      {h && <LastWeeks h={h} name={name} noun={noun} ns={ns} tips={tips} />}
      <Notes cards={cards} />
    </article>
  );
  return (
    <section className="sp-sec spx-brief" aria-labelledby="sx-today">
      <SecH bare id="sx-today" title={<>Today in one minute<Tip text={TODAY_HELP} label="About “Today in one minute”" /></>} sub={<p className="sp-sub">{weekTo ?? tw("What changed in the industries, and what to keep an eye on.")}</p>} />
      <TodayCols you={forYou ?? null} market={market} />
      {!forYou && noShares && <Invite ns={wordsShow() === "sectors" ? "sectors" : "industries"} signedIn={signedIn} />}
      {breadth && <BreadthBand b={breadth} open={brOpen} onToggle={() => setBrOpen((o) => !o)} nifty={b.market?.pct_vs_200d ?? null} allStep={allStep} noun={noun === "sector" ? "sector" : "industry"} />}
      <TwoSpans page="pulse" noun={noun} other={`/sectors/rotation${wordsShow() === "sectors" ? "?show=sectors" : "?show=industries"}`} onLabels={onLabels} />
      {tips.layer}
    </section>
  );
}
/** Text on a state's colour: white on the dark ones. */
export const INK: Record<StateKey, string> = { crash: "var(--ui-on-seg-light)", rising: "var(--ui-on-seg-light)", bouncing: "var(--ui-on-seg-dark)", losing: "var(--ui-on-seg-dark)", sold_off: "var(--ui-on-seg-dark)", no_signal: "var(--ui-on-seg-dark)" };

/** K2: the last 8 weekly closes, turning up (bouncing back or rising together) above the line and not rising (losing steam or below trend) below, the count on
 *  both bars, the current week tinted; each week answers on hover or focus with its groups (K9). "See 6 months →" opens the mood chart. */
function LastWeeks({ h, name, noun, ns, tips }: { h: SectorHistory; name: Map<string, string>; noun: string; ns: string; tips: ReturnType<typeof useBarTips> }) {
  const ends = (h.week_ends ?? []).slice(-8);
  if (ends.length < 2) return null;
  const UP: StateKey[] = ["crash", "bouncing", "rising"], DN: StateKey[] = ["losing", "sold_off"];
  const wk = ends.map((i) => {
    const at = (k: StateKey) => h.groups.filter((g) => name.has(g.slug) && g.states[i] === k).map((g) => name.get(g.slug)!);
    const by = Object.fromEntries([...UP, ...DN].map((k) => [k, at(k)])) as Record<StateKey, string[]>;
    return { i, date: h.dates[i], up: UP.reduce((a, k) => a + by[k].length, 0), dn: DN.reduce((a, k) => a + by[k].length, 0), by };
  });
  const mu = Math.max(1, ...wk.map((w) => w.up)), md = Math.max(1, ...wk.map((w) => w.dn)), unit = Math.min(6, 140 / (mu + md));
  const first = wk[0], last = wk[wk.length - 1], cnt = (n: number) => `${n} ${n === 1 ? noun : ns}`;
  const take = `${cnt(last.up)} turning up this week, ${last.up > first.up ? "up from" : last.up < first.up ? "down from" : "the same as"} ${first.up} ${wk.length === 8 ? "eight" : wk.length} weeks ago; ${last.dn} not rising.`;
  const six = () => document.dispatchEvent(new CustomEvent("finlit:step", { detail: "all" }));
  return (
    <figure className="spx-mm spx-mm2">
      <figcaption><b>The last {wk.length} weeks</b><button type="button" className="spx-mm-more" onClick={() => { six(); setTimeout(() => document.dispatchEvent(new CustomEvent("finlit:box", { detail: { box: "sx-all", tab: "time" } })), 60); }}>See 6 months →</button></figcaption>
      <p className="spx-mm2-take">{take}</p>
      <div className={"spx-mm2-c" + tips.hov("mm")} role="img" aria-label={wk.map((w) => `${dayMon(w.date)}: ${w.up} turning up, ${w.dn} not rising`).join("; ")} style={{ ["--u" as string]: `${Math.round(mu * unit + 18)}px`, ["--d" as string]: `${Math.round(md * unit + 18)}px` }}>
        {wk.map((w, j) => {
          const body = <><b>Week to {dayMon(w.date)}</b><span className="spx-tt-h up">Turning up: {w.up}</span>
            {UP.filter((k) => w.by[k].length).map((k) => <span key={k} className="spx-tt-s"><i className={"spx-sw spx-s-" + SEG[k]} />{WORD[k]} {w.by[k].length}: <span>{names8(w.by[k])}</span></span>)}
            <span className="spx-tt-h dn">Not rising: {w.dn}</span>
            {DN.filter((k) => w.by[k].length).map((k) => <span key={k} className="spx-tt-s"><i className={"spx-sw spx-s-" + SEG[k]} />{WORD[k]} {w.by[k].length}</span>)}</>;
          return (
            <div key={w.i} {...tips.part(`mm:${w.i}`, `Week to ${dayMon(w.date)}: ${w.up} turning up, ${w.dn} not rising`, body, "spx-mm2-w" + (j === wk.length - 1 ? " is-now" : ""))}>
              <div className="u"><b className={w.up ? "" : "z"}>{w.up}</b><i style={{ height: `${Math.round(w.up * unit)}px` }} /></div>
              <div className="d"><i style={{ height: `${Math.round(w.dn * unit)}px` }} /><b>{w.dn}</b></div>
              <span>{dayMon(w.date)}</span>
            </div>);
        })}
      </div>
      <ul className="spx-mm2-key"><li><i className="up" />Turning up: bouncing back or rising together</li><li><i className="dn" />Not rising: losing steam or below trend</li></ul>
    </figure>
  );
}
const SEG: Record<StateKey, string> = { crash: "P", bouncing: "C", rising: "R", losing: "F", sold_off: "W", no_signal: "N" };
const names8 = (xs: string[]) => (xs.length > 8 ? `${xs.slice(0, 8).join(", ")} and ${xs.length - 8} more` : xs.join(", "));

// ------------------------------------------------------------------------------------------------ How your industries are doing
type Membership = { groups: Record<string, { slug: string; name: string }> };
type Src = "hold" | "watch" | "both";
export function YourIndustries({ b, h, symbols, signedIn, heldShares = [] }: { b: Board; h: SectorHistory | undefined; symbols: string[]; signedIn: boolean;
  /** task #448 (06): the member's shares with quantity, last close and group, for value */ heldShares?: HeldShare[] }) {
  // task #333 (file 30, addition 6): the switch My portfolio · My watchlist · Both; every row shown; a bell in its own last column (addition 5); no shares and no
  // watchlist: "Your sectors will show here"
  const wl = useWatchlist();
  const watchSyms = useMemo(() => [...new Set(wl.lists.flatMap((l) => l.symbols.map((x) => x.toUpperCase())))], [wl]);
  const [src, setSrc] = useState<Src>(() => (symbols.length ? "hold" : "watch"));
  const cur = src === "hold" && !symbols.length && watchSyms.length ? "watch" : src;
  const all = useMemo(() => [...new Set([...symbols, ...watchSyms])].sort(), [symbols, watchSyms]);
  const key = all.join(",");
  const q = useQuery<Membership, ApiError>({ queryKey: ["sectors", "membership", key, wordsShow()], queryFn: () => apiGet<Membership>(`/api/sectors/membership?symbols=${encodeURIComponent(key)}` + sq(false)), enabled: all.length > 0, staleTime: 3_600_000, retry: false });
  const pick = cur === "hold" ? symbols : cur === "watch" ? watchSyms : all;
  const own = new Set(symbols);
  const held: Holding[] = pick.flatMap((s) => (q.data?.groups[s] ? [{ symbol: s, slug: q.data.groups[s].slug }] : []));
  const mine = b.rows.filter((r) => held.some((x) => x.slug === r.slug)).sort(yourOrder);
  const spark = (slug: string) => h?.groups.find((g) => g.slug === slug)?.rising ?? [];
  const portfolioHeld: Holding[] = symbols.flatMap((s) => (q.data?.groups[s] ? [{ symbol: s, slug: q.data.groups[s].slug }] : []));
  const empty = !symbols.length && !watchSyms.length;
  // task #448 (02 §2): the short grouped view first, the table one press away; Count by on My portfolio only (Value by default)
  const [by, setBy] = useState<"value" | "count">("value"), [table, setTable] = useState(false), [allRows, setAllRows] = useState(false);
  // the Gold check of 29 Nov 2026: Value only for shares with a real quantity and a last close; with none, Value is off and says why
  const priced = heldShares.some((x) => x.price != null);
  const vNote = valueNote(valueBasis(heldShares.map((x) => ({ symbol: x.symbol, qty: x.qty > 0 ? x.qty : null })), heldShares.some((x) => x.slug) ? new Map(heldShares.flatMap((x) => (x.slug ? [[x.symbol, x.slug] as [string, string]] : []))) : null,
    priced ? new Map(heldShares.flatMap((x) => (x.price != null ? [[x.symbol, x.price] as [string, number]] : []))) : null), wordsShow() === "sectors");
  const count = cur === "hold" && !vNote?.off ? by : "count";
  const bySym = new Map(heldShares.map((x) => [x.symbol, x]));
  const srcShares: HeldShare[] = pick.map((sym) => ({ symbol: sym, qty: cur === "watch" ? 0 : bySym.get(sym)?.qty ?? 0, price: bySym.get(sym)?.price ?? null, slug: q.data?.groups[sym]?.slug ?? null }));
  const labels = usePeerLabels(mine.map((r) => r.slug)), names = useShareNames(mine.map((r) => r.slug));
  const wlOnly = new Set(watchSyms.filter((x) => !own.has(x)));
  const inGroups = srcShares.filter((x) => x.slug && mine.some((r) => r.slug === x.slug)).length;
  const sharesWord = cur === "watch" ? "watchlist shares" : "shares";
  const sharesLine = !mine.length ? undefined : inGroups === pick.length
    ? tw(`${mine.length} ${mine.length === 1 ? "industry holds" : "industries hold"} your ${pick.length} ${pick.length === 1 ? sharesWord.replace("shares", "share") : sharesWord}.`)
    : tw(`${mine.length} ${mine.length === 1 ? "industry holds" : "industries hold"} ${inGroups} of your ${pick.length} ${sharesWord} (${pick.length - inGroups} ${pick.length - inGroups === 1 ? "has" : "have"} no NSE industry).`);
  const tableRows = allRows ? mine : mine.slice(0, 8);
  // task #537 (B11, T11): the verdict is one sentence over the bar; the whole of it, with the rest, is in the title's i
  const nounW = wordsShow() === "sectors" ? "sector" : "industry";
  const lead = mine.length ? yourLead(yourGroups(b.rows, srcShares, h), srcShares, count, nounW, allValued(srcShares)) : null;
  // task #537 (B11): the toolbar row in the header: Sectors of (My portfolio · My watchlist · Both) and Count by (Value · Number of shares)
  const bar = !empty ? <div className="spx-h-bar"><div className="spx-ctl">
    <div className="sx-src" role="group" aria-label="Which shares"><span>{tw("Industries of")}</span>
      <button type="button" aria-pressed={cur === "hold"} onClick={() => setSrc("hold")}>My portfolio <small>{symbols.length} {symbols.length === 1 ? "share" : "shares"}</small></button>
      <button type="button" aria-pressed={cur === "watch"} onClick={() => setSrc("watch")}>My watchlist <small>{watchSyms.length} {watchSyms.length === 1 ? "share" : "shares"}</small></button>
      <button type="button" aria-pressed={cur === "both"} onClick={() => setSrc("both")}>Both</button></div>
    {cur === "hold" && <span className="sx-countby" role="group" aria-label="Count by"><span>Count by<Tip label="About “Count by”" text="Value weighs each share by what you hold in it (quantity × last close). Number of shares counts every share once, whatever its size." /></span>
      <button type="button" aria-pressed={count === "value"} disabled={!!vNote?.off} onClick={() => setBy("value")}>Value</button><button type="button" aria-pressed={count === "count"} onClick={() => setBy("count")}>Number of shares</button></span>}
  </div></div> : undefined;
  return (
    <Section id="sx-yours" title={tw("How your industries are doing")} help={tw("Your industries: the NSE industries of the shares in your portfolio or on your watchlist. Each one's state today, how it compares with other industries (Sector Rotation) and how many of its stocks have been rising over 6 months.") + (lead && !table ? ` ${lead.b}${lead.rest}` : "")}
      sub={sharesLine} right={mine.length ? <MySectorsAlert count={mine.length} short /> : undefined} bar={bar}
      why={tw("A share rarely swims against its whole industry for long. Knowing whether your industries are rising or falling tells you what your shares are up against.")}>
      {empty ? (
        <div className="sx-empty" data-testid="your-empty"><b>{tw("Your industries will show here")}</b>
          <p>{tw("Add the shares you hold, or build a watchlist, and this box shows which of your industries are rising, falling, leading or lagging.")}</p>
          <p><Link className="sx-go" to={signedIn ? "/portfolio" : "/login?next=/portfolio"}>Add my shares</Link><Link className="sx-go2" to="/watchlists">Open my watchlist</Link></p></div>
      ) : <>
        {cur === "hold" && vNote && (vNote.off || count === "value") && <p className="sp-note sx-cbwhy">{vNote.text}{/add quantities|left out/.test(vNote.text) && <> <Link to="/portfolio">Add quantities</Link></>}</p>}
        {q.isLoading ? <div className="sx-skel" style={{ height: 120 }} role="status" aria-label={tw("Loading your industries")} />
          : !pick.length ? <p className="sp-empty">{cur === "hold" ? "Your portfolio has no shares yet." : "Your watchlist has no shares yet."}</p>
          : !mine.length ? <p className="sp-empty">None of these {pick.length} {tw("shares is in an industry with a reading today: NSE has not given them an industry, or their industry has too few counted stocks.")}</p>
          : <>
            {cur === "hold" && <Cards items={yourCards(b.rows, portfolioHeld).slice(0, 1)} />}{/* the callout is about the portfolio, so it shows only on My portfolio */}
            {!table && <YourShort b={b} h={h} held={srcShares} by={count} labels={labels} names={names} labelOf={(k) => WORD[k]} wlSet={wlOnly} />}
            <p className="sx-tbl-toggle"><button type="button" className="sx-tlink" aria-expanded={table} onClick={() => setTable(!table)}>{table ? "Back to the short view ▴" : "See every column, as a table ▾"}</button></p>
            {table && <><Scroll label={tw("your industries")}><table className="sp-tb sp-yours">
              <thead><tr><th scope="col">{tw("Industry and your shares")}</th><th scope="col">Its state today<Tip label="About “Its state today”" text={tw("The industry's state at the latest close: below trend, bouncing back, rising together or losing steam.")} /></th>
                <th scope="col">{tw("Against other industries")}<Tip label={`About “${tw("Against other industries")}”`} text="Its Sector Rotation box and rank: how it has done against the average group over 6 months and over the last month." /></th>
                <th scope="col">Stocks rising · Last 6 months<Tip label="About “Stocks rising · Last 6 months”" text="The line: out of every 100 of its counted stocks, how many were above their medium trend each day for 6 months. Dashed: half." /></th><th scope="col">What it means for you</th>
                <th scope="col" className="sx-alh">Alert</th></tr></thead>
              <tbody>{tableRows.map((r) => {
                const m = meansForYou(r), syms = held.filter((x) => x.slug === r.slug).map((x) => ({ symbol: x.symbol, wl: !own.has(x.symbol) })), up = risingOf(r);
                return (<tr key={r.slug}>
                  <td><Link className="sp-ind" to={gl(r.slug)}>{short(r.name)}</Link><PeerPills syms={syms.map((x) => ({ symbol: x.symbol, wl: x.wl }))} labels={labels} names={names} groupName={short(r.name)} /></td>
                  <td><StateChip k={keyOf(r)} /></td>
                  <td><BoxChip corner={r.rotation?.corner} />{r.rotation?.rank != null && <small className="sp-rank">rank {r.rotation.rank} of {r.rotation.ranked}</small>}</td>
                  <td><span className="sp-sparkc"><Spark values={spark(r.slug)} label={`${short(r.name)}: stocks rising over 6 months`} /><span className="sp-of"><b>{up ?? "–"} of {r.stocks_counted}</b><small>stocks rising</small></span></span></td>
                  <td><span className={"sp-mean sp-" + m.tone}>{m.text}</span></td>
                  <td className="sx-alc"><AlertBell slug={r.slug} name={short(r.name)} compact /></td>
                </tr>);
              })}</tbody>
            </table></Scroll>
            {mine.length > 8 && <button type="button" className="sp-showall" aria-expanded={allRows} onClick={() => setAllRows(!allRows)}>{allRows ? "Show fewer ▴" : tw(`Show all ${mine.length} industries ▾`)}</button>}</>}
          </>}
      </>}
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ The cycle industries move through
/** Task #537 (dev pack 47, the cycle's picture; T11/T13): each stage is its chip, its count and one line; "What to watch next" moves into the stage's i, and the
 *  closing note into the title's i. */
const CYCLE: { k: StateKey; line: string; next: string }[] = [
  { k: "sold_off", line: "Most stocks have fallen; no bounce yet.", next: "Most stocks turning up together." },
  { k: "bouncing", line: `Most stocks turned up together after a fall. Includes ${WORD.crash}.`, next: "Whether the bounce holds for weeks." },
  { k: "rising", line: "Most stocks are above their short, medium and longer trend.", next: "Fewer stocks keeping up." },
  { k: "losing", line: "A bounce or rise is losing support.", next: "A new fall, or a fresh bounce." },
];
export function Cycle({ b }: { b: Board }) {
  const count = (k: StateKey) => b.rows.filter((r) => keyOf(r) === k || (k === "bouncing" && keyOf(r) === "crash")).length;
  return (
    <Section id="sp-cycle" title={tw("The cycle industries move through")} sub={tw("Most industries go round these four stages.")}
      help={tw(`The cycle. Most industries go round four stages: ${WORD.sold_off.toLowerCase()}, bouncing back, rising together and losing steam. The number on each stage is how many groups sit in it today. Many bounces fade before the next stage, so the cycle is a map, not a timetable. From Losing steam an industry usually goes back to ${WORD.sold_off}, or bounces again.`)}>
      <ol className="sp-cycle">{CYCLE.map((c, i) => (
        <li key={c.k} className={"sp-cyc sp-cyc-" + c.k}>
          <div className="sp-cyc-h"><StateChip k={c.k} help more={`What to watch next: ${c.next}`} /><b className="sp-cyc-n">{count(c.k)}</b></div>
          <p>{tw(c.line)}</p>
          {i < CYCLE.length - 1 && <span className="sp-cyc-ar" aria-hidden="true">→</span>}
        </li>))}</ol>
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ All industries, by state
/** Task #537 T (J3, H4): one state's rows with the State as a column (the header row once for the whole list; a darker hairline where the next state starts)
 *  and the last 6 months as 27 small squares, one a week. */
function StateGroup({ k, rows: all, mine, every, h }: { k: StateKey; rows: GroupRow[]; mine: Set<string>; every?: boolean; h?: SectorHistory | null }) {
  const bounce = k === "crash" || k === "bouncing", { shown, button } = useShowAll(all, 5), rows = every ? all : shown;   // a filter that is on shows every matching row
  return (
    <div className={"sp-grp spx-gcol sp-grp-" + k}>
      <div className="sp-grp-h"><StateChip k={k} help /><p>{MEANING[k]}</p><b>{all.length}</b></div>
      <table className="sp-tb sp-grp-t sx-incards spx-statecol">
        <thead><tr><th scope="col">{tw("Industry")}</th><th scope="col" className="spx-th-state">State</th>
          {h && <th scope="col" className="spx-th-strip">Last 6 months<small>one square a week</small></th>}
          <th scope="col">Stocks rising<Tip label="About “Stocks rising”" text={tw("Out of the industry's counted stocks, how many are above their medium trend. The bar fills up as more of them rise; past halfway, most are rising.")} /></th>
          <th scope="col" className="r">{bounce ? "Bounced" : <>Below 1{"\u2011"}yr high</>}<Tip label={`About “${bounce ? "Bounced" : "Below 1-yr high"}”`} text={bounce ? "When most of its stocks turned up together, in trading days." : tw("How far the industry (its stocks averaged equally) is below its highest point of the past year.")} /></th></tr></thead>
        <tbody>{rows.map((r) => { const up = risingOf(r) ?? 0, weeks = h ? weeksOf(h, r.slug) : []; return (
          <tr key={r.slug} className={mine.has(r.slug) ? "sx-mine" : undefined}><td><Link className="sp-ind" to={gl(r.slug)}>{short(r.name)}</Link>{mine.has(r.slug) && <>{"\u2060"}<Wallet /></>}{isEarly(r) && <span className="sp-tag sp-early">Early sign</span>}</td>
            <td className="spx-td-state" data-label="State"><span className="sp-chipw"><span className={"sp-chip sp-st-" + k} title={MEANING[k]}><StateIcon k={k} />{stateWord(k)}</span></span></td>
            {h && <td className="spx-td-strip" data-label="Last 6 months">{weeks.length ? <Strip weeks={weeks} small /> : "–"}</td>}
            <td data-label="Stocks rising"><span className="sp-barw"><span className="sp-bar"><i style={{ width: `${Math.min(100, (r.breadth.above_20 ?? 0))}%`, background: COLOUR[k] }} /></span><b>{up} of {r.stocks_counted}</b></span></td>
            <td className="r" data-label={bounce ? "Bounced" : "Below 1-yr high"}>{bounce ? bouncedAgo(r) ?? "–" : belowHigh(r.index_vs_52w_high) ?? "–"}</td></tr>); })}</tbody>
      </table>
      {!every && button}
    </div>
  );
}
export function ByState({ b, mine, h }: { b: Board; mine: Set<string>; h?: SectorHistory | null }) {
  // task #448 (02 §3 By state): a lead sentence above the state tabs; one state at a time, opening on the largest; Show All · My sectors on the tabs' row; How to
  // read a row folded into a title-row button; the early-sign note is a thing to know (a pill in the title row)
  const [only, setOnly] = useState(false), [how, setHow] = useState(false);
  const g = byState(b.rows.filter((r) => !only || mine.has(r.slug)));
  const all = byState(b.rows);
  const fin = b.rows.find((r) => keyOf(r) === "crash" || keyOf(r) === "bouncing") ?? b.rows[0];
  const early = g.flatMap((x) => x.rows).filter(isEarly);          // in the group's own order (most stocks rising first)
  const order = [...g.filter((x) => x.key !== "sold_off" && x.key !== "no_signal"), ...g.filter((x) => x.key === "sold_off" || x.key === "no_signal")];
  const biggest = [...g].sort((a, c) => c.rows.length - a.rows.length)[0]?.key;
  const [tab, setTab] = useState<StateKey | null>(null);
  const cur = tab && g.some((x) => x.key === tab) ? tab : biggest;
  const ns = tw("industries"), lead = stateLead(all, ns);
  return (
    <Section id="sp-bystate" title={`${allSectors(b.rows.length, sectorsIn(b))}, by state`} help="All groups, by state. Every group with a reading, grouped by its state today. Inside each state the freshest bounce or the most stocks rising comes first; the bar is how many of its counted stocks are above their medium trend." sub={tw("Grouped by state. Inside each industry, the freshest bounce or the most stocks rising comes first. Select an industry to open its page.")}
      right={fin ? <button type="button" className="sx-whyb" aria-expanded={how} aria-controls="sp-howrow" onClick={() => setHow(!how)}>How to read a row {how ? "▴" : "▾"}</button> : undefined}>
      {how && fin && <div className="sp-howrow" id="sp-howrow"><b>How to read a row:</b><span className="sp-howex">{short(fin.name)}<span className="sp-bar"><i style={{ width: `${fin.breadth.above_20}%`, background: COLOUR[keyOf(fin)] }} /></span><b>{risingOf(fin)} of {fin.stocks_counted}</b></span>
        <p>means {risingOf(fin)} of the {fin.stocks_counted} counted {short(fin.name).toLowerCase()} stocks are above their medium-term trend. The bar fills up as more of them rise; past halfway, most are rising.</p></div>}
      {lead && <p className="sx-yr-lead"><b>{lead.b}</b>{lead.rest}</p>}
      <div className="sx-stabrow">
        <div className="sx-fl sx-stabs" role="group" aria-label="State">{order.map((x) => <button key={x.key} type="button" aria-pressed={cur === x.key} onClick={() => setTab(x.key)}><i className="sx-dot" style={{ background: COLOUR[x.key] }} aria-hidden="true" />{WORD[x.key]} <small>{x.rows.length}</small></button>)}</div>
        {mine.size > 0 && <div className="sx-fl" role="group" aria-label="Show"><span>Show</span>
          <button type="button" aria-pressed={!only} onClick={() => setOnly(false)}>{allChip(b.rows.length)}</button>
          <button type="button" aria-pressed={only} onClick={() => setOnly(true)}><Wallet small />{tw("My industries")} <small>{b.rows.filter((r) => mine.has(r.slug)).length}</small></button></div>}
      </div>
      {g.filter((x) => x.key === cur).map((x) => <StateGroup key={x.key} k={x.key} rows={x.rows} mine={mine} every={only} h={h} />)}
      {early.length >= 2 && <Cards items={[{ kind: "insight", title: `Why are ${short(early[0].name)} and ${short(early[1].name)} here, with so many stocks rising?`, text: tw("An industry moves to Bouncing back only when most of its stocks turn up together, quickly. Industries marked EARLY SIGN have been climbing slowly instead: most of their stocks are already above their short trend. Worth watching.") }]} />}
    </Section>
  );
}
/** "16 sectors are below trend. 2 are bouncing back after a deep fall and 1 is losing steam." (05 §7), the largest state first. */
export function stateLead(groups: { key: StateKey; rows: unknown[] }[], ns: string): { b: string; rest: string } | null {
  const list = groups.filter((x) => x.rows.length).sort((a, c) => c.rows.length - a.rows.length);
  if (!list.length) return null;
  const word = (k: StateKey) => (k === "no_signal" ? "show no clear signal" : WORD[k].toLowerCase());
  const [h, ...t] = list, one = ns.replace(/ies$/, "y").replace(/s$/, "");
  const bits = t.map((x) => `${x.rows.length} ${x.rows.length === 1 ? (x.key === "no_signal" ? "shows" : "is") : (x.key === "no_signal" ? "show" : "are")} ${x.key === "no_signal" ? "no clear signal" : WORD[x.key].toLowerCase()}`);
  return { b: `${h.rows.length} ${h.rows.length === 1 ? one : ns} ${h.rows.length === 1 ? (h.key === "no_signal" ? "shows" : "is") : (h.key === "no_signal" ? "show" : "are")} ${h.key === "no_signal" ? "no clear signal" : word(h.key)}.`,
    rest: bits.length ? ` ${bits.length > 1 ? bits.slice(0, -1).join(", ") + " and " + bits[bits.length - 1] : bits[0]}.` : "" };
}

// ------------------------------------------------------------------------------------------------ Industry map
type LabelIn = { id: string; text: string; cx: number; cy: number };
/** Names beside the dots, as many as fit: each tries the right, then the left, then above and below its dot, and is left out (the dot keeps its tooltip and the list below
 *  names it) when every place would cover another name or a dot. Wider dots first, so the crowded middle does not crowd out the edges. */
export function placeLabels(dots: LabelIn[], box: { left: number; right: number; top: number; bottom: number }, cw = 6.4, lh = 14) {
  const placed: { x0: number; x1: number; y0: number; y1: number }[] = dots.map((d) => ({ x0: d.cx - 8, x1: d.cx + 8, y0: d.cy - 8, y1: d.cy + 8 }));
  const hit = (b: { x0: number; x1: number; y0: number; y1: number }) => b.x0 < box.left || b.x1 > box.right || b.y0 < box.top || b.y1 > box.bottom || placed.some((p) => b.x0 < p.x1 && b.x1 > p.x0 && b.y0 < p.y1 && b.y1 > p.y0);
  const out: { id: string; text: string; x: number; y: number; anchor: "start" | "end" | "middle" }[] = [];
  for (const d of [...dots].sort((a, b) => Math.abs(b.cx - (box.left + box.right) / 2) - Math.abs(a.cx - (box.left + box.right) / 2))) {
    const w = d.text.length * cw;
    const tries: [number, number, "start" | "end" | "middle"][] = [[d.cx + 11, d.cy + 4, "start"], [d.cx - 11, d.cy + 4, "end"], [d.cx, d.cy - 12, "middle"], [d.cx, d.cy + 20, "middle"]];
    for (const [tx, ty, a] of tries) {
      const x0 = a === "start" ? tx : a === "end" ? tx - w : tx - w / 2, b = { x0, x1: x0 + w, y0: ty - lh + 3, y1: ty + 3 };
      if (!hit(b)) { placed.push(b); out.push({ id: d.id, text: d.text, x: tx, y: ty, anchor: a }); break; }
    }
  }
  return out;
}

// ------------------------------------------------------------------------------------------------ Momentum and strength, side by side
/** Task #448 (02 §4 Against other sectors): which list a sector falls in. Strong: rising together or bouncing back, and Ahead on Sector Rotation; weak: sold off or
 *  losing steam, and Behind; every other sector with a box reads differently on each page. A sector with no box yet is left out. */
export type MxList = "strong" | "mixed" | "weak";
export function mxList(r: GroupRow): MxList | null {
  const c = r.rotation?.corner;
  if (!c || c === "middle") return null;
  const k = keyOf(r), ahead = c === "ahead_gaining" || c === "ahead_slowing";
  if ((k === "rising" || k === "bouncing" || k === "crash") && ahead) return "strong";
  if ((k === "sold_off" || k === "losing") && !ahead) return "weak";
  return "mixed";
}
/** The group a sector shares with others in its list: "Below trend · Behind and slowing", or "Ahead over 6 months, below trend now". */
export function mxGroup(r: GroupRow, list: MxList): string {
  const c = r.rotation!.corner as Exclude<CornerCode, "middle">, k = keyOf(r);
  if (list !== "mixed") return `${WORD[k]} · ${capFirst(BOX[c].word)}`;
  return `${c.startsWith("ahead") ? "Ahead" : "Behind"} over 6 months, ${k === "no_signal" ? "with no clear signal" : WORD[k].toLowerCase()} now`;
}
const MX_OPEN = new Set<string>();   // the groups opened, kept while the member stays on the page
/** Task #537 (dev pack 47 G1, T13): the three lists are strong on both pages, mixed (the pages disagree) and weak on both; each says what puts a sector there with two
 *  marks (Now · 6 months), the sentence kept as their accessible name. */
const MX_CARDS: { k: MxList; title: string; line: string; tone: string; marks: { k?: string; up: boolean | null; word: string }[] }[] = [
  { k: "strong", title: "Strong on both pages", line: "Its stocks are turning up now, and it has beaten other sectors over 6 months.", tone: "good", marks: [{ k: "Now", up: true, word: "▲ rising" }, { k: "6 months", up: true, word: "▲ ahead" }] },
  { k: "mixed", title: "Mixed: the pages disagree", line: "Strong on one page, weak on the other.", tone: "watch", marks: [{ up: null, word: "▲ on one, ▼ on the other" }] },
  { k: "weak", title: "Weak on both pages", line: "Most of its stocks are not rising, and it has trailed other sectors over 6 months.", tone: "bad", marks: [{ k: "Now", up: false, word: "▼ not rising" }, { k: "6 months", up: false, word: "▼ behind" }] },
];
export function Momentum({ b, mine }: { b: Board; mine: Set<string> }) {
  // G1: Grid first, and the default; then "Strong, mixed, weak"
  const [view, setView] = useState<"grid" | "lists">("grid"), [, bump] = useState(0);
  const ns = tw("industries"), withBox = b.rows.filter((r) => mxList(r));
  const of = (k: MxList) => withBox.filter((r) => mxList(r) === k).sort((a, c) => (a.rotation?.rank ?? 99) - (c.rotation?.rank ?? 99));
  const strong = of("strong"), weak = of("weak"), mixed = of("mixed");
  const yoursWeak = weak.filter((r) => mine.has(r.slug)).length;
  const lead = { b: strong.length ? `${strong.length} ${strong.length === 1 ? tw("industry is") : `${ns} are`} strong on both pages.` : tw("No industry is strong on both pages."),
    rest: ` ${weak.length} ${weak.length === 1 ? tw("industry is") : `${ns} are`} weak on both${weak.length && mine.size ? ` (${yoursWeak === weak.length ? (weak.length === 1 ? "it is yours" : "all of them yours") : `${yoursWeak} of them yours`})` : ""}, and ${mixed.length} read${mixed.length === 1 ? "s" : ""} differently on each.` };
  const toggle = (id: string) => { if (MX_OPEN.has(id)) MX_OPEN.delete(id); else MX_OPEN.add(id); bump((x) => x + 1); };
  return (
    <Section id="sp-momentum" title="Momentum and strength, side by side" help={tw("Each industry on both pages: is its state on Sector Pulse strong (rising together or bouncing back) or weak (below trend or losing steam), and is its box on Sector Rotation ahead of or behind the average group over 6 months? An industry with no box yet is left out.")}
      sub={<>{tw("Each industry, on both pages. Are its stocks turning up now (Sector Pulse)? Has it beaten other industries over 6 months (Sector Rotation)?")}{mine.size > 0 && <> <span className="sx-nowrap"><Wallet spoken /> marks {tw("your industries")}.</span></>}</>}
      why={tw("A bounce in an industry that was already strong has more behind it than a bounce in one that keeps losing ground. Where both views agree, the picture is clearer.")}>
      <Cards items={matrixCards(b.rows).slice(0, 1)} />{/* task #333: one thing to know, now a pill in the title row */}
      <p className="sx-yr-lead"><b>{lead.b}</b>{lead.rest}</p>
      <div className="sx-fl spx-mxview" role="group" aria-label="Show as"><span>Show as</span>
        <button type="button" aria-pressed={view === "grid"} onClick={() => setView("grid")}>Grid</button><button type="button" aria-pressed={view === "lists"} onClick={() => setView("lists")}>Strong, mixed, weak</button></div>
      {view === "grid" ? <MomentumGrid b={b} mine={mine} /> : (
        <div className="sx-mx3">{MX_CARDS.map((card) => {
          const rows = of(card.k), groups = new Map<string, GroupRow[]>();
          for (const r of rows) { const g = mxGroup(r, card.k); groups.set(g, [...(groups.get(g) ?? []), r]); }
          return (
            <section key={card.k} className={"sx-mx3-card sx-mx3-" + card.tone} aria-labelledby={`sx-mx3-${card.k}`}>
              <h3 id={`sx-mx3-${card.k}`} className="sx-mx3-t">{card.title} <span className="sx-cnt">{rows.length}</span></h3>
              <p className="sx-mx3-line"><TwoMarks say={tw(card.line)} marks={card.marks} /></p>
              {!rows.length ? <p className="sp-empty">None right now.</p> : [...groups.entries()].map(([g, list]) => {
                const id = `${card.k}:${g}`, open = MX_OPEN.has(id), m = list.filter((r) => mine.has(r.slug)).length;
                const tip = m === 0 ? "" : m === list.length ? (list.length === 1 ? tw("Includes your industry") : tw("Includes only your industries")) : tw(`Includes ${m} of your ${m === 1 ? "industry" : "industries"}`);
                return (
                  <div key={g} className="sx-dd">
                    <button type="button" className="sx-dd-h" aria-expanded={open} aria-controls={`sx-dd-${card.k}-${slugify(g)}`} onClick={() => toggle(id)}>
                      <span className="sx-dd-w">{g}</span>{m > 0 && <Wallet title={tip} />}<span className="sx-cnt">{list.length}</span><span className="sx-dd-ar" aria-hidden="true">▾</span></button>
                    {open && <ul id={`sx-dd-${card.k}-${slugify(g)}`} className="sx-dd-l">{list.map((r) => <li key={r.slug}><Link className="sx-l-row" to={gl(r.slug)}><span>{short(r.name)}</span>{mine.has(r.slug) && <Wallet />}<span className="sx-l-ar" aria-hidden="true">›</span></Link></li>)}</ul>}
                  </div>);
              })}
            </section>);
        })}</div>)}
    </Section>
  );
}
const slugify = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
/** Task #537 (dev pack 47 I1, T15): the grid as a matrix in four parts. Columns are Sector Rotation's boxes, with a band over the two Ahead boxes and one over the two
 *  Behind boxes and a line between them; rows are Sector Pulse's states, grouped under "Turning up now" and "Not rising now" (and "No clear signal" when it has
 *  sectors), a group with no sectors this week not drawn. Each cell is tinted by the list it belongs to: strong on both pages (turning up and ahead), weak on both
 *  (not rising and behind), mixed otherwise; the key under the grid names the three tints. */
export const MX_GROUPS: { key: "up" | "down" | "none"; title: string; line: string; states: StateKey[] }[] = [
  { key: "up", title: "Turning up now", line: "its stocks rising or bouncing back", states: ["crash", "bouncing", "rising"] },
  { key: "down", title: "Not rising now", line: "losing steam or below trend", states: ["losing", "sold_off"] },
  { key: "none", title: "No clear signal", line: "its stocks not moving together", states: ["no_signal"] },
];
const COL_AT: Record<Exclude<CornerCode, "middle">, number> = { ahead_gaining: 2, ahead_slowing: 3, behind_gaining: 5, behind_slipping: 6 };
export function mxPart(k: StateKey, c: Exclude<CornerCode, "middle">): MxList {
  const up = k === "crash" || k === "bouncing" || k === "rising", down = k === "losing" || k === "sold_off", ahead = c.startsWith("ahead");
  return up && ahead ? "strong" : down && !ahead ? "weak" : "mixed";
}
function MomentumGrid({ b, mine }: { b: Board; mine: Set<string> }) {
  const mx = matrix(b.rows), slugOf = (name: string) => b.rows.find((r) => r.name === name)?.slug ?? "";
  const cells: React.ReactNode[] = [];
  let row = 4;
  const groups = MX_GROUPS.map((g) => ({ ...g, states: mx.states.filter((k) => g.states.includes(k)) })).filter((g) => g.states.length);
  groups.forEach((g, gi) => {
    cells.push(<div key={"gl" + g.key} className={"sp-mx-c spx-mx-gl spx-mx-gl-" + g.key + (gi === 0 ? " is-first" : "")} style={{ gridArea: `${row} / 1 / auto / -1` }}><b>{g.title}</b><span>{g.line}</span></div>);
    row++;
    for (const k of g.states) {
      cells.push(<div key={k} className="sp-mx-c sp-mx-row" style={{ gridArea: `${row} / 1` }}><StateChip k={k} help /></div>);
      for (const c of BOX_ORDER) {
        const cell = mx.cells[k + ":" + c];
        cells.push(
          <div key={k + c} data-label={BOX[c].word} style={{ gridArea: `${row} / ${COL_AT[c]}` }}
            className={"sp-mx-c sp-mx-cell" + (cell.mark ? " sp-mx-" + cell.mark : "") + (cell.names.length ? "" : " sp-mx-none") + " spx-q spx-q-" + mxPart(k, c)}>
            {cell.mark && <p className="sp-mx-mark">{cell.mark === "strongest" ? "Strongest mix" : "Weakest mix"}</p>}
            {/* task #333 (second pass 5): each name is its own chip, and the cell says how many it holds */}
            {cell.names.length ? <><b className="sx-mxn" aria-label={`${cell.names.length} in this cell`}>{cell.names.length}</b>
              <ul className="sx-mxl">{cell.names.map((nm) => <li key={nm}><Link to={gl(slugOf(nm))}>{short(nm)}</Link>{mine.has(slugOf(nm)) && <Wallet />}</li>)}</ul></> : "none"}
          </div>);
      }
      row++;
    }
  });
  return (
    <>
      <div className="spx-mxw">
        <div className="spx-mx-v"><b>Rows · Sector Pulse</b> are its stocks turning up now?</div>
        <Scroll label="momentum and strength"><div className="sp-mx sx-mx spx-mxseg">
          <div className="sp-mx-c spx-mx-h" style={{ gridArea: "1 / 1 / auto / -1" }}><b>Columns · Sector Rotation</b> {tw("has it beaten other industries over 6 months?")}</div>
          <div className="sp-mx-c spx-mx-band" style={{ gridArea: "2 / 2 / auto / 4" }}><span>{tw("Ahead of other industries over 6 months")}</span></div>
          <div className="sp-mx-c spx-mx-band spx-mx-band-b" style={{ gridArea: "2 / 5 / auto / 7" }}><span>{tw("Behind other industries over 6 months")}</span></div>
          <div className="sp-mx-c sp-mx-corner" style={{ gridArea: "3 / 1" }}><span className="spx-mx-k">State now ↓ &nbsp; Box →</span></div>
          {BOX_ORDER.map((c) => <div key={c} className={"sp-mx-c sp-mx-col sp-box-" + BOX[c].tone} style={{ gridArea: `3 / ${COL_AT[c]}` }}><b aria-hidden="true">{BOX[c].arrow}</b> {BOX[c].word}<Tip label={`About “${BOX[c].word}”`} text={tw("A Sector Rotation box: how the industry has done against the average group over 6 months and over the last month.")} /></div>)}
          {cells}
          <div className="sp-mx-c spx-mx-div" style={{ gridArea: `2 / 4 / ${row} / 5` }} aria-hidden="true"><i /></div>
        </div></Scroll>
      </div>
      <p className="sp-note"><span className="spx-q-key"><i className="spx-q-strong" aria-hidden="true" />Strong on both pages <i className="spx-q-mixed" aria-hidden="true" />Mixed <i className="spx-q-weak" aria-hidden="true" />Weak on both pages</span>
        {mine.size > 0 && <><Wallet spoken /> marks {tw("your industries")}. </>}The number is how many are in the cell.</p>{/* task #448 (04 §1): the wallet, not bold with a gold edge */}
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Standout stocks in weak industries
export function Standouts({ b, mine = new Set<string>() }: { b: Board; mine?: Set<string> }) {
  const every = b.leader_flags;   // task #333 (polish 7): All · Strong · Early · In my sectors; task #448: every column sorts (StandoutTable)
  return (
    <Section id="sp-standouts" title={tw("Standout stocks in weak industries")} help={tw("Standout stocks. Stocks at a new 1-year high while their industry is still well below its own high. They are holding up better than their neighbours.")}
      sub={tw("Stocks at a new 1-year high while their own industry is still well below its high.")}
      why={tw("When most of an industry is down, a stock that keeps making new highs is showing strength of its own. It is a place to start your research, not a signal to act on.")}>
      {every == null ? <LockedBlock plan="silver" name="Platinum" title="The standout stocks are part of the Platinum plan">{tw("The industry states and the stocks rising are open to everyone. Platinum lists every stock at a new 1-year high inside a weak industry, with how far its industry is below its own high.")}</LockedBlock>
        : !every.length ? <p className="sp-empty">{tw("No stock is at a new 1-year high inside a weak industry today.")}</p>
        : <StandoutTable b={b} mine={mine} first={8} />}
    </Section>
  );
}

// ------------------------------------------------------------------------------------------------ Which stocks are counted · Too small for a reading
type SmallGroup = { slug: string; name: string; counted: number; listed: number | null; locked?: string; stocks: { symbol: string; name: string; ret_6m: number | null }[] | null };
function SmallList({ slug, name }: { slug: string; name: string }) {
  const q = useQuery<SmallGroup, ApiError>({ queryKey: ["sector-small", slug, wordsShow()], queryFn: () => apiGet<SmallGroup>(`/api/sectors/small/${encodeURIComponent(slug)}` + sq()), staleTime: 300_000, retry: false });
  if (q.isLoading) return <span className="sp-nil">Loading…</span>;
  if (q.data?.locked) return <span className="sp-nil">The stocks are part of the Platinum plan.</span>;
  if (!q.data?.stocks?.length) return <span className="sp-nil">No listed stock carries this group's name in the screener today.</span>;
  return <span className="sp-smalls" aria-label={`Stocks in ${name}`}>{q.data.stocks.map((s) => <Link key={s.symbol} to={`/stocks/${s.symbol}`} className="sp-sym" title={coTitle(s)}><CoLogo symbol={s.symbol} size={16} inline />{shortLabel(s)}</Link>)}</span>;
}
export function CountedAndSmall({ b }: { b: Board }) {
  const u = b.universe, few = b.too_few_stocks ?? [], total = few.reduce((s, x) => s + x.stocks_counted, 0), acc = useAccount(b);
  const day = u ? `${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][new Date(u.date + "T00:00:00Z").getUTCDay()]} ${dayMon(u.date)}` : "";
  return (
    <div className="sp-two sp-two-tight">
      {u && <Section id="sp-counted" title="Which stocks are counted" help="Only actively traded, established stocks are counted, so a few rarely traded names cannot swing the reading." sub="Only actively traded, established stocks, so a few rarely traded names cannot swing the reading.">
        <div className="sp-tiles">
          <div><small>{tw("NSE stocks with an industry")}</small><b>{n0(u.stocks_with_industry_traded)}</b><span>traded on {day}</span></div>
          <div><small>Actively traded and established</small><b>{n0(u.meet_rules)}</b><span>pass our checks</span></div>
          <div><small>{tw("Counted in an industry reading")}</small><b>{n0(u.counted_in_groups_with_reading)}</b><span>in the {groupsN(b.rows.length)} below</span></div>
        </div>
        <p className="sp-note">{tw("The list is reviewed once a month. Stocks left out still appear on each industry's page, marked \"not counted\".")}</p>
      </Section>}
      {few.length > 0 && <Section id="sp-small" title="Too small for a reading" help="Too small for a reading. Groups with too few actively traded stocks for a steady reading: one share moving could flip the whole state. Their stocks still appear on their own pages." sub={`${groupsSplit(few)} have too few counted stocks for a steady reading, ${total} stocks between them.`}>
        <details className="sp-more"><summary>Show the {groupsN(few.length)} ▾</summary>
          <ul className="sp-smalllist">{few.map((g) => <li key={g.slug}><details><summary><b>{short(g.name)}</b> <small>{g.stocks_counted} stocks</small>{g.kind === "sector" && <InsideLine list={acc?.inside[g.slug]} />}</summary><SmallList slug={g.slug} name={g.name} /></details></li>)}</ul>
        </details>
        {acc && <p className="sp-note" data-testid="all-59">{acc.line}</p>}
        {few.some((g) => g.name === "Diversified") && <p className="sp-note"><b>Diversified</b> is NSE's name for conglomerates, companies that run several unrelated businesses. It has nothing to do with diversifying your portfolio.</p>}
      </Section>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ Words on this page
const WORDS: [string, string][] = [
  ["Below trend", tw("Most of this industry's stocks have fallen below their usual price level, and they have not turned up together yet. The industry is out of favour for now.")],
  ["Bouncing back", tw("After a fall, most of the industry's stocks turned up together within a few days. It is the first sign of a recovery, and it can still fade.")],
  ["Bouncing back after a deep fall", tw("The same broad bounce, but after a deep fall in which almost every stock in the industry hit a new low. Bounces after a deep fall can be sharp, and they can also fade.")],
  ["Rising together", tw("Most of the industry's stocks are above their short, medium and longer-term price levels. The rise is broad, not carried by a few names.")],
  ["Losing steam", tw("A bounce or a rise that is losing support: fewer of the industry's stocks are still going up.")],
  ["Stocks rising", tw("Out of every 100 actively traded stocks in the industry, how many are trading above their medium trend. Above 50 means most of them are going up.")],
  ["Short trend", tw("How many of the industry's stocks are above their average price of the last few weeks. It reacts first, so it moves a lot.")],
  ["Medium trend", "How many are above their average price of roughly the last month. The main reading on this page."],
  ["Longer trend", "How many are above their average price over about the last two and a half months. It moves slowly and shows the bigger picture."],
  ["Below its 1-year high", tw("How far the industry (all its stocks averaged equally) is from its highest point of the past year. 0% means it is at the top.")],
  ["Standout stocks", tw("Stocks at a new 1-year high while their industry is still well below its own high. They are holding up better than their neighbours.")],
  ["Box (Sector Rotation)", tw("Each week every industry is compared with the average group over 6 months and over the last month. The two answers put it in one of four boxes: Ahead and gaining, Ahead but slowing, Behind but gaining, Behind and slowing.")],
  ["Market backdrop", "Whether the Nifty 50 is above or below its long-term average price. Above it, the market as a whole is in an uptrend."],
];
/** Task #448 (01 §3): the words alone, for the ⋯ menu's "Words on this page" panel. */
export const WordsList = ({ items = WORDS }: { items?: [string, string][] }) => <dl className="sp-words">{items.map(([t, d]) => <div key={t}><dt>{tw(t)}.</dt><dd>{tw(d)}</dd></div>)}</dl>;
export function Words({ items = WORDS, line }: { items?: [string, string][]; line?: string }) {
  // task #333 (file 30): on the new Sector Pulse it is a closed row with its one line ("Words explained" in the section bar)
  if (line) return <SxFold id="sx-words" title="Words on this page" line={line}><dl className="sp-words">{items.map(([t, d]) => <div key={t}><dt>{tw(t)}.</dt><dd>{tw(d)}</dd></div>)}</dl></SxFold>;
  return (
    <details className="sp-sec sp-fold">
      <summary><span><b className="sp-ft">Words on this page, in plain English</b></span><span className="sp-show">Show ▾</span></summary>
      <dl className="sp-words">{items.map(([t, d]) => <div key={t}><dt>{tw(t)}.</dt><dd>{tw(d)}</dd></div>)}</dl>
    </details>
  );
}

export function useMapData() { return useIndustryMap(); }
export function useHistory() { return useSectorHistory(); }
export { ORDER };
