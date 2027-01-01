// Sector Rotation, developer file 31 (task #332, 23 Nov 2026): the shorter page and its six additions. The section bar (nav.sp-secbar.sx-nav), Today in one minute
// (headline chip, tiles, two callouts), Your sectors (portfolio / watchlist / both, Alert me, the no-shares prompt), the boxes with a switch (the Results and IPOs
// "views" bar, TabGroup), Price against results, What happened next, Inside a sector, the hover card and the Alert me card. Rules and figures: lib/rotation332.ts;
// styles: styles/sector-pages.css (task #333) and styles/rotation-332.css. Describes what happened and what is on file; never advice.
import { PrismBadge } from "../../ScoreBadge";
import { SecH } from "../../sectors/pack/SecHead";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../../lib/api";
import { usePrismScores } from "../../../lib/prismScores";
import { useGold } from "../../../lib/premium";
import { BOX, dayMon, keyOf, short, type Card } from "../../../lib/pulsePack";
import { Invite, Notes, TodayCols, TwoSpans, WkBars, splitNote, useBarTips, type WkPart } from "../../sectors/pack/TodayBrief";
import type { RotationMap, RotationRow } from "../../../lib/rotation";
import type { GroupRow, IndustryPage, RankedStock } from "../../../lib/sectors";
import { BOXES, LEVEL, lastMonth, lastWeekBox, mayMoveRows, movedRows, meansForYou, pc, rotationHeadline, rotationTodayCards, sixMonths, yourRotationCards, type Box } from "../../../lib/rotationPack";
import {
  READ_SENTENCE, READ_SHORT, RES_FILTERS, headlineTone, inInside, inResFilter, insideStart, insideTop, pickTwo, readTogether, resultsFor,
  sharesFor, type InsideFilter, type MemberShares, type ReadKey, type ResFilter, type ResultsGroup, type Source, type WhatNext,
} from "../../../lib/rotation332";
import { gl, sq } from "../../../lib/groupWords";
import { rw, rwCards } from "../../../lib/rotationWords";
import { BoxChip, Scroll, StateChip, Tip } from "../../sectors/pack/Common";
import { AlertBell } from "../../sectors/pack/SectorAlert";
import { BOX_COLOUR, RankLine } from "./RotationSimple";
import { AllAlert, CountByPills, NextTabs, SectorPicker, SharePills, TechChip, TtkPill, Wallet, YourShort, countFigures, type CountData } from "./Rotation449";
import { aboutWeeks, noun, pctText, risingOnBoth, type CountBy } from "../../../lib/rotation449";
import { InsideTabs, insideCols } from "../../sectors/pack/InsideParts";
import { Rb, maxAbs, useSort, type XTab } from "../../sectors/pack/FullParts";
import { Ticker } from "../../sectors/pack/Stock537";
import { usePinnedHead } from "../../../lib/pinnedHead";
import { newSince } from "../../../lib/nav";
import { capFirst } from "../../../lib/dots";

const READ_TONE: Record<ReadKey, string> = { weak_ahead: "sx-rd-info", strong_ahead: "sx-rd-good", weak_behind: "sx-rd-bad", strong_behind: "sx-rd-watch", mixed: "", inline: "", none: "" };

// ------------------------------------------------------------------------------------------------ the section bar
export type NavItem = { id: string; label: string };
/** "On this page" bar: sticks under the site header; the section in view turns black; pressing a closed row's name scrolls to it and opens it. */
/** The day the three new sections (Price against results, What happened next, Inside a sector) were added: task #542 item 17: NEW for 14 days from the day added (lib/nav newSince). */
const SECTIONS_ADDED = "2026-11-23";
export function RotNav({ items }: { items: NavItem[] }) {
  const [on, setOn] = useState<string | null>(items[0]?.id ?? null);
  const key = items.map((i) => i.id).join(",");
  useEffect(() => {
    let raf = 0;
    const pick = () => { raf = 0; let cur = items[0]?.id ?? null; for (const it of items) { const e = document.getElementById(it.id); if (e && e.getBoundingClientRect().top <= 180) cur = it.id; } setOn(cur); };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(pick); };
    pick(); addEventListener("scroll", onScroll, { passive: true }); addEventListener("resize", onScroll);
    return () => { removeEventListener("scroll", onScroll); removeEventListener("resize", onScroll); if (raf) cancelAnimationFrame(raf); };
  }, [key]);   // eslint-disable-line react-hooks/exhaustive-deps
  const go = (id: string) => {
    const el = document.getElementById(id);
    if (!el) return;
    const d = el.matches("details") ? el : el.querySelector("details");
    if (d instanceof HTMLDetailsElement) d.open = true;
    el.scrollIntoView({ behavior: "smooth", block: "start" }); setOn(id);
  };
  return (
    <nav className="sp-secbar sx-nav" aria-label="On this page">
      <span className="sx-nav-k">On this page</span>
      <ol className="sp-secbar-l">{items.map((it, i) => (
        <li key={it.id}>{i > 0 && <span className="sp-secbar-ar" aria-hidden="true">→ </span>}
          <a href={"#" + it.id} className={"sp-secbar-c" + (on === it.id ? " on" : "")} aria-current={on === it.id ? "location" : undefined} onClick={(e) => { e.preventDefault(); go(it.id); }}>
            <span className="sp-secbar-n">{i + 1}</span>{it.label}</a></li>))}</ol>
    </nav>
  );
}

/** "Why it matters" as a small button that opens the line (details.sx-why); open on a member's first visit to the page, closed after. */
export function Why({ text, open }: { text: string; open: boolean }) {
  return <details className="sx-why" open={open}><summary>Why it matters</summary><p>{text}</p></details>;
}

// ------------------------------------------------------------------------------------------------ Today in one minute
/** Task #449 (02 §1): `top` holds the first-visit line and For you this week (or the no-shares row); the headline is one tinted box; the tiles say "N more / fewer
 *  than last week"; the callout cards are one quiet list. */
export function TodayNew({ m, mine, pulse, you, sectors = true, noShares = false, signedIn = false, share, onLabels, onFour }: { m: RotationMap; mine: Set<string>; pulse: Map<string, GroupRow>;
  /** For you this week, the left half (task #537, T1) */ you?: ReactNode; sectors?: boolean; /** no shares: the market alone, then one invitation */ noShares?: boolean; signedIn?: boolean;
  /** each of the member's groups with its share of the portfolio (K9: "In your portfolio: 18%") */ share?: Map<string, number>; onLabels?: () => void; /** opens the four boxes */ onFour?: () => void }) {
  // task #537 (dev pack 47: T1, T9, J5, K9, 4.3c): the market half is the verdict, the moves (better, weaker, may move), last week against this week by box,
  // this week's ranking as one square per group and the notes; the sentences they replace move into the i buttons
  const h = rotationHeadline(m, mine), tone = headlineTone(m);
  const tips = useBarTips();
  const navigate = useNavigate();
  const noun1 = sectors ? "sector" : "group", ns = noun1 + "s";
  const cards = pickTwo(rotationTodayCards(m, mine, pulse)).map((c) => splitNote(rwCard(c)));
  const mv = movedRows(m), up = mv.filter((x) => LEVEL[x.to] > LEVEL[x.from]).length, down = mv.filter((x) => LEVEL[x.to] < LEVEL[x.from]).length, next = mayMoveRows(m).length;
  const parts: WkPart[] = BOXES.map((b) => {
    const nowRows = m.rows.filter((r) => r.corner === b), wasRows = m.rows.filter((r) => lastWeekBox(m, r) === b);
    return { key: b, word: BOX[b].word, colour: BOX_COLOUR[b], ink: "var(--ui-on-seg-light)", now: nowRows.length, was: wasRows.length, namesNow: nowRows.map((r) => short(r.name)), namesWas: wasRows.map((r) => short(r.name)),
      up: b === "ahead_gaining" || b === "behind_gaining" ? "good" : "bad", yours: share?.size ? nowRows.filter((r) => share.has(r.slug)).map((r) => `${short(r.name)} ${pctText(share.get(r.slug)!)}`) : undefined };
  });
  const wkLabel = `${ns[0].toUpperCase() + ns.slice(1)} by box. ` + parts.map((p) => `${p.word} ${p.now}${p.was != null && p.was !== p.now ? ` (was ${p.was})` : ""}`).join(", ");
  const ranked = m.rows.filter((r) => r.rank != null && r.corner !== "middle").sort((a, b) => a.rank! - b.rank!);
  const ends = (xs: RotationRow[]) => xs.map((r, i) => <span key={r.slug}>{i > 0 && (i === xs.length - 1 ? " and " : ", ")}<Link to={gl(r.slug)}>{short(r.name)}</Link></span>);
  const mvTxt = (n: number) => (n > 0 ? n : 0);
  const d = m.date ? new Date(m.date + "T00:00:00Z") : null;
  const weekTo = d ? `Week to ${["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getUTCDay()]} ${dayMon(m.date)}` : null;
  const pts = (v: number | null) => (v == null ? <em>–</em> : <em className={v > 0 ? "up" : v < 0 ? "dn" : undefined}>{v > 0 ? "+" : v < 0 ? "−" : ""}{Math.abs(v).toFixed(1)}</em>);
  const mvb = (v: number | null, cap = false) => (v == null ? <em>–</em> : <em className={v > 0 ? "up" : v < 0 ? "dn" : undefined}>{v > 0 ? `▲${v}` : v < 0 ? `▼${-v}` : cap ? "Same" : "same"}</em>);   // cap: after a " · " (task #599)
  const market = (
    <article className="spx-mkt" aria-labelledby="spx-mkt-h">
      <p className="spx-k" id="spx-mkt-h">The market this week<Tip label="About “The market this week”" text={rw(`${h.lead} ${h.rest}`.trim())} /></p>
      <p className={"spx-verdict spx-verdict-l spx-t-" + tone}><b className={"sx-hl sx-hl-" + tone}>{h.lead}</b></p>
      <ul className="spx-mv" aria-label={rw(h.line)}>
        <li className="spx-mv-up"><b>▲ {mvTxt(up)}</b><span>to a better box</span></li>
        <li className="spx-mv-dn"><b>▼ {mvTxt(down)}</b><span>to a weaker box</span></li>
        <li className="spx-mv-nx"><b>◌ {next}</b><span>may move next week</span></li>
        <li className="spx-i-li"><Tip label="About “Moves this week”" text={rw(h.line) + " A box changes when a group's 6 months or its last month against the average group crosses the line."} /></li>
      </ul>
      <WkBars parts={parts} noun={noun1} ns={ns} label={wkLabel} tips={tips} />
      {ranked.length > 0 && <figure className="spx-ladder">
        <figcaption><b>This week's ranking</b><small>1 is the strongest; each square coloured by its box</small>{onFour && <button type="button" className="spx-mm-more" onClick={onFour}>See the four boxes →</button>}</figcaption>
        <div className={"spx-lad" + tips.hov("lad")} role="group" aria-label={`Ranking this week: ${ranked.map((r) => `${r.rank} ${short(r.name)} (${BOX[r.corner as Box].word})`).join(", ")}`}>
          {ranked.map((r) => {
            const sh = share?.get(r.slug), b = r.corner as Box;
            const body = <><b>{r.rank} · {capFirst(short(r.name))}</b><span className="spx-tt-n">{BOX[b].word}, for {r.weeks_in_corner} {r.weeks_in_corner === 1 ? "week" : "weeks"}</span>
              <span className="spx-tt-l">Against the average {noun1}: {pts(sixMonths(r))} pts over 6 months, {pts(lastMonth(r))} last month</span>
              <span className="spx-tt-l">Rank {mvb(r.rank_change_1w)} on the week · {mvb(r.rank_change_4w, true)} in 4 weeks</span>
              {sh != null && sh > 0 && <span className="spx-tt-me">In your portfolio: {pctText(sh)}</span>}<span className="spx-tt-go">Opens the {noun1} page →</span></>;
            const p = tips.part(`lad:${r.slug}`, `${r.rank}, ${short(r.name)}, ${BOX[b].word}`, body, mine.has(r.slug) ? "is-mine" : "");
            return <i key={r.slug} {...p} role="link" style={{ background: `var(--ui-r49-${BOX[b].tone})`, cursor: "pointer" }}
              onClick={() => navigate(gl(r.slug))} onKeyDown={(e) => { if (e.key === "Enter") navigate(gl(r.slug)); }}>{r.rank}</i>;
          })}
        </div>
        <div className="spx-lad-ends"><span><b>Top</b> {ends(ranked.slice(0, 3))}</span><span><b>Bottom</b> {ends(ranked.slice(-3))}</span></div>
        {[...mine].some((s) => ranked.some((r) => r.slug === s)) && <p className="spx-lad-k"><i className="is-mine" />underlined: in your portfolio</p>}
      </figure>}
      <Notes cards={cards} />
    </article>
  );
  return (
    <section className="sp-sec sx-today spx-brief" aria-labelledby="sx-today-h" id="sx-today">
      <SecH bare id="sx-today-h" title={<>Today in one minute<Tip text="Today in one minute. What changed at the latest weekly close: the moves between boxes, how many sit in each box now and a week ago, this week's ranking, and the few moves worth knowing." label="About “Today in one minute”" /></>}
        sub={<p className="sp-sub">{weekTo ?? rw("Which industries are leading, which are fading, and what changed this week.")}</p>} />
      <TodayCols you={you ?? null} market={market} />
      {!you && noShares && <Invite ns={ns} signedIn={signedIn} rotation />}
      <TwoSpans page="rotation" noun={noun1} other={`/sectors${sectors ? "?show=sectors" : "?show=industries"}`} onLabels={onLabels} />
      {tips.layer}
    </section>
  );
}
/** The note's words for the view (as QuietList did with rwCards). */
const rwCard = (c: Card): Card => rwCards([c])[0];

// ------------------------------------------------------------------------------------------------ Your sectors
/** Task #449 (04 §2): the member's shares as peer-label pills, Leaders first, 4 then "+N more ▾" (3 on phones, by CSS). */
function Pills({ list, peers, names }: { list: { sym: string; watch: boolean }[]; peers: Map<string, string | null>; names?: Map<string, string> }) {
  return <SharePills list={list.map((x) => ({ sym: x.sym, peer: peers.get(x.sym) ?? null, name: names?.get(x.sym) }))} />;
}
/** 05 §5: "16 sectors hold 105 of your 108 shares (3 have no NSE sector)." With every share counted: "16 sectors hold your 108 shares." */
function holdLine(groups: number, inGroups: number, all: number, watch: boolean, sectors: boolean): string {
  const what = watch ? "watchlist shares" : "shares", g = noun(groups, sectors), left = Math.max(0, all - inGroups);
  return left > 0 ? `${g} ${groups === 1 ? "holds" : "hold"} ${inGroups} of your ${all} ${what} (${left} ${left === 1 ? "has" : "have"} no NSE ${sectors ? "sector" : "industry"}).`
    : `${g} ${groups === 1 ? "holds" : "hold"} your ${inGroups} ${what}.`;
}
/** Task #449 (02 §2): the short grouped view (YourShort) with the table one press away (8 rows, then Show all); the sentence says how many of the member's shares
 *  the groups hold (05 §5); a watchlist-only member opens on My watchlist; peer labels on the share pills; % of the portfolio by value. */
export function YourNew({ m, ms, pulse, signedIn, whyOpen, sectors, peers, share, total, count, names }: { m: RotationMap; ms: MemberShares; pulse: Map<string, GroupRow>; signedIn: boolean; sectors: boolean; whyOpen: boolean;
  peers: Map<string, string | null>; share: Map<string, number>; total: { held: number; watched: number }; count?: CountData;
  /** task #537 (J4): the short company names of the member's shares, for the chips' hover */ names?: Map<string, string> }) {
  const [allRows, setAllRows] = useState(false), [cb, setCb] = useState<CountBy>("value");
  // task #537 (B11): Why it matters is a button in the toolbar, as on Sector Pulse; open, its words sit under the header (a panel would cover Count by)
  const [why, setWhy] = useState(whyOpen);
  const nHeld = new Set([...ms.held.values()].flat()).size, nWatch = new Set([...ms.watched.values()].flat()).size;
  const [picked, setSrc] = useState<Source | null>(null);
  const src: Source = picked ?? (nHeld ? "portfolio" : "watchlist");      // My portfolio first; the watchlist when there are no shares
  const shares = sharesFor(src, ms);
  const rows = m.rows.filter((r) => shares.has(r.slug)).sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999));
  const plain = new Map([...shares].map(([k, v]) => [k, v.map((x) => x.sym)]));
  const empty = !nHeld && !nWatch;
  // task #537 (B11): Count by moves into the header's toolbar row, so its figures are worked out here; the verdict is one sentence over the bar and the whole of
  // it, with the rest, is in the title's i (T11)
  const cnt = src === "portfolio" ? count : undefined;
  const v = cnt ? countFigures(cnt, rows, sectors, cb) : undefined;
  const lead = v?.lead;
  const alertSlugs = [...ms.held.keys()].sort();
  const tools = !empty ? <div className="sx-tools spx-tools">
    <button type="button" className="sx-whyb" aria-expanded={why} aria-controls="sx-yours-why" onClick={() => setWhy(!why)}>Why it matters {why ? "▴" : "▾"}</button>
    {alertSlugs.length > 0 && <AllAlert slugs={alertSlugs} signedIn={signedIn} sectors={sectors} short />}
    {src === "portfolio" && <TtkPill items={rwCards(yourRotationCards(rows, ms.held, plain, pulse).slice(0, 2))} />}</div> : undefined;
  const bar = !empty ? <div className="spx-h-bar"><div className="spx-ctl">
    <div className="sx-src" role="group" aria-label="Which shares"><span>{rw("Industries of")}</span>
      <button type="button" aria-pressed={src === "portfolio"} onClick={() => setSrc("portfolio")}>My portfolio <small>{total.held} {total.held === 1 ? "share" : "shares"}</small></button>{/* every share, as the line above counts them (the Gold check of 29 Nov 2026) */}
      <button type="button" aria-pressed={src === "watchlist"} onClick={() => setSrc("watchlist")}>My watchlist <small>{total.watched} {total.watched === 1 ? "share" : "shares"}</small></button>
      <button type="button" aria-pressed={src === "both"} onClick={() => setSrc("both")}>Both</button></div>
    {v && rows.length > 0 && <CountByPills v={v} onPick={setCb} />}
  </div></div> : undefined;
  return (
    <section className="sp-sec sx-yours" aria-labelledby="sx-yours-h" id="sx-yours">
      <SecH id="sx-yours-h" title={<>{rw("How your industries compare")}<Tip label={rw("About “How your industries compare”")} text={rw("How your industries compare. The industries your shares belong to, each with its box, its rank and how it has done against the average group.") + (lead ? ` ${lead.lead}${lead.rest ? " " + lead.rest : ""}` : "")} /></>}
        sub={!empty && <p className="sp-sub">{holdLine(rows.length, new Set([...plain.values()].flat()).size, src === "watchlist" ? total.watched : src === "both" ? Math.max(total.watched, total.held) : total.held, src === "watchlist", sectors)}</p>} tools={tools} after={bar} />
      {!empty && why && <p className="sx-why-x" id="sx-yours-why">{rw("A share in a leading industry has the wind behind it; a share in a lagging one is swimming against the current. This shows which of your shares have which.")}</p>}
      {empty ? <div className="sx-empty" style={{ display: "block" }}><b>{rw("Your industries will show here")}</b>
        <p>{rw("Add the shares you own, or build a watchlist, and this box shows which of your industries are rising, falling, leading or lagging.")}</p>
        <p>{signedIn ? <><Link className="sx-go" to="/portfolio">Add my shares</Link><Link className="sx-go2" to="/watchlists">Open my watchlist</Link></> : <><Link className="sx-go" to="/login?next=/sectors/rotation">Sign in to add my shares</Link></>}</p></div> : <>
        {!rows.length ? <p className="sp-empty">{src === "watchlist" ? rw("None of your watchlist shares is in an industry with a reading.") : rw("None of your shares is in an industry with a reading.")}</p> :
          <YourShort m={m} rows={rows} pulse={pulse} sectors={sectors} share={src === "watchlist" ? new Map() : share} count={cnt} v={v}
            shares={new Map([...shares].map(([k, xs]) => [k, xs.map((x) => ({ sym: x.sym, peer: peers.get(x.sym) ?? null, name: names?.get(x.sym) }))]))} table={<>
          <Scroll label={rw("your industries")}><table className="sp-tb rp-yourt">
            <thead><tr><th scope="col">{rw("Industry and your shares")}</th><th scope="col">Its box<Tip label="About “Its box”" text={rw("Its box: how the industry has done against the average group over 6 months and over the last month.")} /></th>
              <th scope="col">Rank<Tip label="About “Rank”" text="Its place among all ranked this week, 1 the strongest; below it, the places moved in 4 weeks." /></th><th scope="col">Rank, 26 weeks<Tip label="About “Rank, 26 weeks”" text="Its rank at each of the last 26 weekly closes: higher on the line is a better rank. The shaded band is the top third." /></th>
              <th scope="col">Vs the average group<Tip label="About “Vs the average group”" text={rw("How much better (+) or worse (−) the industry did than the average group over the last month and the last 6 months.")} /></th><th scope="col">What it means for you</th><th scope="col" className="sx-alh">Alert</th></tr></thead>
            <tbody>{(allRows ? rows : rows.slice(0, 8)).map((r) => { const mf = meansForYou(r), c = r.rank_change_4w; return (
              <tr key={r.slug} className="sx-mine"><td><Link to={gl(r.slug)} className="rp-ind"><b>{short(r.name)}</b></Link><Pills list={shares.get(r.slug) ?? []} peers={peers} names={names} /></td>
                <td><BoxChip corner={r.corner} /></td>
                <td><span className="rp-rank"><span><b>{r.rank ?? "–"}</b>{r.rank != null && <> of {r.ranked}</>}</span><small className={c == null ? "" : c > 0 ? "up" : c < 0 ? "dn" : ""}>{c == null ? "" : c > 0 ? `▲ ${c} in 4 weeks` : c < 0 ? `▼ ${-c} in 4 weeks` : "same in 4 weeks"}</small></span></td>
                <td><RankLine r={r} /></td>
                <td className="rp-vsavg"><span>last month <b className={(lastMonth(r) ?? 0) > 0 ? "sp-good" : (lastMonth(r) ?? 0) < 0 ? "sp-red" : ""}>{pc(lastMonth(r))}</b></span><span>6 months <b className={(sixMonths(r) ?? 0) > 0 ? "sp-good" : (sixMonths(r) ?? 0) < 0 ? "sp-red" : ""}>{pc(sixMonths(r))}</b></span></td>
                <td>{mf && <span className={"sp-mean rp-mean-" + mf.tone}>{mf.text}</span>}</td>
                <td className="sx-alc"><AlertBell slug={r.slug} name={short(r.name)} compact /></td></tr>); })}</tbody>
          </table></Scroll>
          {rows.length > 8 && <button type="button" className="sp-showall" aria-expanded={allRows} onClick={() => setAllRows(!allRows)}>{allRows ? "Show fewer ▴" : `Show all ${noun(rows.length, sectors)} ▾`}</button>}</>} />}
      </>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ the hover card (map dots)
export function hoverCard(m: RotationMap, pulse: Map<string, GroupRow>, mine: Set<string>, watched: Set<string>) {
  const by = new Map(m.rows.map((r) => [r.slug, r]));
  return (slug: string): ReactNode => {
    const r = by.get(slug), g = pulse.get(slug);
    if (!r) return null;
    const rising = g?.breadth?.above_20 != null ? Math.round((g.breadth.above_20 / 100) * g.stocks_counted) : null;
    return <>
      <b>{short(r.name)}{mine.has(slug) ? <em>{watched.has(slug) ? "Watchlist" : "Yours"}</em> : null}</b>
      <span className="sx-hcc">{g && <StateChip k={keyOf(g)} />}<BoxChip corner={r.corner} /></span>
      <dl>
        <div><dt>Stocks rising</dt><dd>{rising != null && g ? `${rising} of ${g.stocks_counted}` : "no reading"}</dd></div>
        <div><dt>Below its 1-year high</dt><dd>{g?.index_vs_52w_high != null ? `${Math.abs(g.index_vs_52w_high).toFixed(1)}%` : "–"}</dd></div>
        <div><dt>Rank</dt><dd>{r.rank != null ? `${r.rank} of ${r.ranked}` : "not ranked yet"}</dd></div>
        <div><dt>6 months vs average</dt><dd>{pc(sixMonths(r))}</dd></div>
      </dl>
      <small>Press to open its page.</small>
    </>;
  };
}

// ------------------------------------------------------------------------------------------------ Price against results
type QInd = { quarter?: { fiscal?: string }; industries?: ResultsGroup[]; locked?: boolean | string[] | null; plan?: string };
export function PriceResults({ m, mine, sectors, wal = mine }: { m: RotationMap; mine: Set<string>; sectors: boolean; wal?: Set<string> }) {
  const q = useQuery<QInd, ApiError>({ queryKey: ["quarter-results", "view=industries"], queryFn: () => apiGet<QInd>("/api/results/quarter?view=industries&limit=1"), staleTime: 300_000, retry: false });
  const [f, setF0] = useState<ResFilter>("all"), [all, setAll] = useState(false);
  const setF = (k: ResFilter) => { setF0(k); setAll(false); };   // the Gold check of 29 Nov 2026: one fold rule for every filter, each starts folded
  const groups = q.data?.industries ?? [];
  const locked = groups.length > 0 && groups.every((g) => g.vsMarket == null && g.medianRevenueYoY == null);
  const rows = useMemo(() => m.rows.map((r) => { const lines = resultsFor(r, groups, sectors); return { r, lines, key: readTogether(r.corner, lines.map((l) => l.g.vsMarket)) }; })
    .sort((a, b) => Number(mine.has(b.r.slug)) - Number(mine.has(a.r.slug)) || (a.r.rank ?? 999) - (b.r.rank ?? 999)), [m, groups, sectors, mine]);
  const hit = rows.filter((x) => inResFilter(f, x.key, mine.has(x.r.slug)));
  const shown = all ? hit : hit.slice(0, 6);
  const mk = groups.find((g) => g.market)?.market;
  const sig = (v: number | null | undefined) => (v == null ? "–" : `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`);
  const one = sectors ? "Sector" : "Industry";
  return (
    <section className="sp-sec sx-add" aria-labelledby="sx-res-h">
      <SecH id="sx-res-h" title={<>Price against results{q.data?.quarter?.fiscal ? `, ${q.data.quarter.fiscal}` : ""}{newSince(SECTIONS_ADDED) && <span className="sx-new-b">New</span>}</>} sub={<p className="sp-sub">{rw("Each industry's box today beside how its companies' latest quarter compares with the market. They do not always agree.")}</p>} />
      {q.isLoading ? <div className="sx-skel" style={{ height: 120 }} role="status" aria-label="Loading the results groups" />
        : q.isError ? <p className="sp-empty">The results groups could not be loaded just now, so this check is blank. Please try again shortly.</p>
        : locked ? <p className="sp-empty">The results figures of each group are part of every paid plan, as on the Results page. <Link to="/results?view=industries">Open Results</Link></p>
        : <>
          <div className="sx-fl" role="group" aria-label="Filter"><span>Show</span>{RES_FILTERS.filter(([k]) => k !== "mine" || mine.size).map(([k, l]) =>
            <button key={k} type="button" aria-pressed={f === k} onClick={() => setF(k)}>{k === "all" ? <>All{!sectors && <span className="r49-n"> {rows.length}</span>}</> : k === "mine" ? <><Wallet small />{sectors ? "My sectors" : "My groups"}<span className="r49-n"> {mine.size}</span></> : l}</button>)}</div>
          {mk && <p className="sx-cap"><b>Results summary.</b> Market{q.data?.quarter?.fiscal ? `, ${q.data.quarter.fiscal}` : ""}: typical revenue growth {sig(mk.medianRevenueYoY)}, typical profit growth {sig(mk.medianProfitYoY)} on a year ago. “Typical” is the middle company.</p>}
          <Scroll label="price against results"><table className="sp-tb sx-t">
            <thead><tr><th scope="col">{one}</th><th scope="col">Price: its box today</th><th scope="col" className="r49-div">Results: {sectors ? "its industries" : "its group"} against the market</th><th scope="col" className="r49-div">Read together</th></tr></thead>
            <tbody>{shown.map(({ r, lines, key }) => (
              <tr key={r.slug} className={mine.has(r.slug) ? "sx-mine" : undefined}>
                <td><Link to={gl(r.slug)} className="sp-ind" title={short(r.name)}>{short(r.name)}</Link>{wal.has(r.slug) && <Wallet />}</td>
                <td data-l="Price: its box today"><BoxChip corner={r.corner} /><span className="sx-sm">{r.rank != null ? `rank ${r.rank} of ${r.ranked}` : "not ranked yet"}</span></td>
                <td className="r49-div" data-l="Results">{lines.length ? <ul className="sx-inds">{lines.slice(0, 3).map((l) => <li key={l.label}><b>{l.label}</b> <span>revenue {sig(l.g.medianRevenueYoY)} · Profit {sig(l.g.medianProfitYoY)}</span> {l.g.vsMarket ? <i className={"sx-vs sx-vs-" + l.g.vsMarket.toLowerCase().replace(" ", "")}>{l.g.vsMarket}</i> : <i className="sx-vs">Too few results</i>}</li>)}
                  {lines.length > 3 && <li className="sx-more">and {lines.length - 3} more</li>}</ul> : <span className="sp-nil">No results group with enough results this quarter</span>}</td>
                <td className="r49-div" data-l="Read together"><span className={"sx-rd " + READ_TONE[key]} title={READ_SENTENCE[key]}>{READ_SHORT[key]}</span></td>
              </tr>))}</tbody>
          </table></Scroll>
          {hit.length > 6 && <button type="button" className="sp-showall" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${hit.length} ▾`}</button>}
          <p className="sp-note">{rw("Your industries come first.")} {sectors ? "Each sector shows up to three of its industries, largest first; “Other …” groups its smaller ones" : "Each group shows its results group from the Results page"}. Ahead / In line / Behind compares their typical growth with the market's.</p>
        </>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ What happened next
export function WhatNextCards({ m, sectors }: { m: RotationMap; sectors: boolean }) {
  const wn = (m as RotationMap & { what_next?: WhatNext | null }).what_next;
  // task #449 (02 §5): one box at a time, with its sentence
  const [nb, setNb] = useState<Box | null>(null), pickBox = nb ?? wn?.cards[0]?.box ?? null;
  return (
    <section className="sp-sec sx-add" aria-labelledby="sx-next-h">
      {/* task #537 (dev pack 47, What happened next's picture; T10/T11): one short line; how it is counted moves into the title's i */}
      <SecH id="sx-next-h" title={<>What happened next{newSince(SECTIONS_ADDED) && <span className="sx-new-b">New</span>}{wn && wn.cards.length > 0 && <Tip label="About “What happened next”" text={`What happened next. Counted from ${wn.weeks} weekly readings of every ${sectors ? "sector" : "group"} with a reading, ${wn.from_label} to ${wn.to_label}: how often each box began, how long it usually lasted and where the ${sectors ? "sector" : "group"} went when it ended. It shows what did happen, not what will.`} />}</>}
        sub={<p className="sp-sub">{rw("Where industries went next, counted week by week.")}</p>} />
      {!wn || !wn.cards.length ? <p className="sp-empty">Not counted yet: the weekly readings behind this check are not in the current data set. They are added at the next weekly close.</p> : <>
        <p className="sx-cap">What happened next, {wn.from_label} to {wn.to_label}.</p>
        <NextTabs m={m} sectors={sectors} value={pickBox} onChange={setNb} />
        <div className="sx-nx r49-nx1">{wn.cards.filter((c) => c.box === pickBox).map((c) => (
          <article key={c.box} className={"sx-nxc" + (c.now ? " sx-nxnow" : "")}>
            <header><BoxChip corner={c.box} />{c.now > 0 && <span className="sx-nxtag">{c.now} in it now</span>}</header>
            <dl className="sx-nxs"><div><dt>Times entered</dt><dd>{c.entered}</dd></div><div><dt>Typical stay</dt><dd>{aboutWeeks(c.typical_weeks) ?? "–"}</dd></div><div><dt>Stays that ended</dt><dd>{c.ended}</dd></div></dl>
            {c.next.length ? <><p className="sx-nxk">Where it went next</p>
              <ul className="sx-nxl">{c.next.map((x) => <li key={x.box}><span className="sx-nxw"><BoxChip corner={x.box} /></span><span className="sx-nb"><i style={{ width: `${(x.n / Math.max(1, c.ended)) * 100}%` }} /></span><b>{x.n}</b><small>of {c.ended}</small></li>)}</ul></>
              : <p className="sx-sm">No stay that began in this window has ended yet.</p>}
          </article>))}</div>
      </>}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ Inside a sector
/** Inside a sector: rows shown before "Show all N", the same for every filter. */
export const INSIDE_FOLD = 5;
export function Inside({ m, held, watched, pulse, sectors, syms }: { m: RotationMap; held: string[]; watched: string[]; pulse: Map<string, GroupRow>; sectors: boolean; syms: Set<string> }) {
  const start = insideStart(m.rows, held, watched);
  // the member's first sector once their shares are known; their own pick after that
  const [picked, setSlug] = useState<string | null>(null);
  const slug = picked && m.rows.some((r) => r.slug === picked) ? picked : start;
  const [f, setF0] = useState<InsideFilter>("all"), [all, setAll] = useState(false), [tech, setTech] = useState(false);
  // task #449 (04 §3): any of the site's own pills turns "Technical: rising on both" off; each filter starts folded (the Gold check of 29 Nov 2026)
  const setF = (k: InsideFilter) => { setF0(k); setTech(false); setAll(false); };
  const gold = useGold();
  const q = useQuery<IndustryPage, ApiError>({ queryKey: ["sector", slug, sectors ? "sectors" : "industries"], queryFn: () => apiGet<IndustryPage>(`/api/sectors/${encodeURIComponent(slug!)}` + sq()), enabled: !!slug, staleTime: 300_000, retry: false });
  const stocks = (q.data?.stocks as RankedStock[] | null) ?? [];
  const t = insideTop(stocks);
  const prism = usePrismScores(t.top.map((s) => s.symbol), gold && t.top.length > 0, 0);
  const r = m.rows.find((x) => x.slug === slug), g = slug ? pulse.get(slug) : undefined;
  const one = sectors ? "sector" : "industry";
  const label = (s: string) => { const p = prism[s]; return p && p !== "error" && p.rated ? p.label : null; };
  const both = (sym: string) => { const p = prism[sym]; return !!p && p !== "error" && risingOnBoth(p.shortTerm?.score, p.longTerm?.score); };
  const nBoth = t.top.filter((s) => both(s.symbol)).length;
  const hit = t.top.filter((s) => inInside(f, s.peer_label, label(s.symbol)) && (!tech || both(s.symbol)));
  // task #537 K8: every column sorts (the first press puts the best first, the second reverses, the third goes back)
  const cols = useMemo(() => insideCols((sym) => { const p = prism[sym]; return p && p !== "error" ? p : null; }), [prism]);
  const so = useSort(hit, cols);
  // the Gold check of 29 Nov 2026: one fold rule for every filter (All, Leaders, Prism, Technical): the first 5 rows, then "Show all N"
  const shown = all ? so.rows : so.rows.slice(0, INSIDE_FOLD);
  const max = maxAbs(t.top.map((s) => s.return_6m_pct));               // J7: the bar is scaled to the column's largest move
  const [tab, setTab] = useState<XTab>("stocks");                      // J2: the last tab stays while the page is open
  const tbl = useRef<HTMLTableElement>(null);
  usePinnedHead(tbl, [shown.length, so.rows, tab, slug]);              // K7: the header stays under the bars at the top
  return (
    <section className="sp-sec sx-add" aria-labelledby="sx-inside-h" id="sx-inside">
      <SecH id="sx-inside-h" title={<>{sectors ? "Inside a sector" : "Inside an industry"}: its strongest stocks, with FinLit Prism{newSince(SECTIONS_ADDED) && <span className="sx-new-b">New</span>}</>} sub={<p className="sp-sub">Pick {sectors ? "a sector" : "an industry"} to see its 12 strongest stocks over 6 months, how each compares with its peers, and its Prism Fundamental score. A list to start research from, not a recommendation.</p>} />
      <div className="sx-inh">
        <SectorPicker label={sectors ? "Sector" : "Industry"} rows={m.rows} value={slug} held={new Set(held)} onPick={(s) => { setSlug(s); setAll(false); setTech(false); }} />
        {r && <span className="sx-inst">{g && <StateChip k={keyOf(g)} />}<BoxChip corner={r.corner} /></span>}
        {q.data && stocks.length > 0 && <span className="sx-peers"><b>{t.counted}</b> counted stocks{gold ? <> · <b className="sx-p-l">{t.leaders}</b> Leaders · <b>{t.inline}</b> In line · <b className="sx-p-g">{t.laggards}</b> Laggards</> : null}</span>}
        {r && <AlertBell slug={r.slug} name={short(r.name)} />}
      </div>
      {q.isLoading ? <div className="sx-skel" style={{ height: 160 }} role="status" aria-label={`Loading the stocks of this ${one}`} />
        : q.isError ? <p className="sp-empty">{`The stocks of this ${one} could not be loaded just now. Please try again shortly.`}</p>
        : q.data && q.data.stocks == null ? <p className="sp-empty">{`The stocks of each ${one} are part of every paid plan; the Leader / Laggard tags and FinLit Prism are part of Gold and Platinum.`} <Link to="/plans">See the plans</Link></p>
        : !t.top.length ? <p className="sp-empty">{`No counted stock with a 6-month return in this ${one} right now.`}</p> : <>
          <InsideTabs id={"sx-in-" + slug} name={short(r?.name ?? "")} unit={sectors ? "sector" : "industry"} stocks={stocks} tab={tab} onTab={setTab}>
          <div className="sx-fl" role="group" aria-label="Filter"><span>Show</span>
            {([["all", `All ${t.top.length}`], ["leaders", "Leaders"], ["prism", "Prism: Healthy or Strong"]] as [InsideFilter, string][]).filter(([k]) => k === "all" || gold).map(([k, l]) =>
              <button key={k} type="button" aria-pressed={!tech && f === k} onClick={() => setF(k)}>{l}</button>)}
            {gold && <button type="button" aria-pressed={tech} aria-disabled={nBoth === 0 || undefined} onClick={() => { if (nBoth === 0) return; setAll(false); if (tech) setTech(false); else { setF0("all"); setTech(true); } }}><b>Technical: rising on both</b><span className="r49-n"> {nBoth}</span></button>}</div>
          <Scroll label={`the strongest stocks of this ${one}`}><table ref={tbl} className="sp-tb sx-t spx-sortable spx-intb">
            <thead><tr>{so.th("stock")}{so.th("r6", { className: "num" })}{so.th("peer")}{so.th("prism")}{so.th("st")}{so.th("lt")}</tr></thead>
            <tbody>{shown.map((s) => { const p = prism[s.symbol], ps = p && p !== "error" ? p : null; return (
              <tr key={s.symbol} className={syms.has(s.symbol) ? "sx-mine" : undefined}>
                <td><Ticker s={s} />{syms.has(s.symbol) && <Wallet />}</td>
                <td className={"num spx-rbc " + ((s.return_6m_pct ?? 0) >= 0 ? "sp-good" : "sp-red")}>{s.return_6m_pct == null ? "–" : `${s.return_6m_pct >= 0 ? "+" : "−"}${Math.abs(s.return_6m_pct).toFixed(1)}%`}<Rb v={s.return_6m_pct} max={max} /></td>
                <td>{!gold ? <span className="sp-nil">Gold</span> : s.peer_label ? <span className={"sx-peer sx-peer-" + s.peer_label.toLowerCase().replace(" ", "")}>{s.peer_label}</span> : <span className="sp-nil">no label</span>}</td>
                <td>{!gold ? <span className="sp-nil">Gold</span> : p === undefined ? <span className="sp-nil">…</span> : p === "error" ? <span className="sp-nil">could not load</span> : !ps || !ps.rated || ps.final == null ? <span className="sp-nil">not rated yet</span>
                  : <PrismBadge score={ps.final} label={ps.label} size="sm" />}</td>
                <td>{!gold ? <span className="sp-nil">Gold</span> : <TechChip score={ps?.shortTerm?.score} which="Short" />}</td>
                <td>{!gold ? <span className="sp-nil">Gold</span> : <TechChip score={ps?.longTerm?.score} which="Long" />}</td>
              </tr>); })}</tbody>
          </table></Scroll>
          {hit.length > INSIDE_FOLD && <button type="button" className="sp-showall" aria-expanded={all} onClick={() => setAll(!all)}>{all ? "Show fewer ▴" : `Show all ${hit.length} ▾`}</button>}
          {(f !== "all" || tech) && !hit.length && <p className="sp-empty">No stock of these {t.top.length} matches this filter.</p>}
          <p className="sp-note">{`Strongest ${t.top.length} of its counted stocks by 6-month return. Leader / In line / Laggard compares a stock with its peers. Each ticker opens its company report in a new tab.`}{r && <> <Link to={gl(r.slug)} className="sp-link">{`Open the ${short(r.name)} page →`}</Link></>}</p>
          </InsideTabs>
        </>}
    </section>
  );
}
export { BOXES };
export type { Box, RotationRow };
