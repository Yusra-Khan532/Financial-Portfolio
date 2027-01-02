// 13 Comparison with peers, "Its closest peers" (developer file 54; founder, 29 Nov 2026: "remove the bubble and see how we can improve the boxes beside
// it, content wise"). Where the company ranks among the group on six measures (each with the others' range), then one row a company.
// Task #502 (dev pack 44, C4, C5 and Part C D1, 2 Dec 2026):
//  - The three FinLit Prism scores (Prism, Short term, Long term) come first, as chips, then a line, then the six screener figures; group labels sit above them and
//    the group labels, the header and every row share one 13-column grid, so each heading sits over its numbers (stock/pack/peers502.css).
//  - Fundamental is Prism Fundamental, the figure on each company's own page, to one decimal; its chip is coloured by its word (Strong / Healthy green, Average amber, Weak / Poor red).
//    Short and Long term use the technical bands (+50 strong uptrend, +20 uptrend, above −20 sideways, above −50 downtrend, else strong downtrend).
//  - The figures and scores come WITH the peers (GET /api/stocks/{symbol}/peers: `figures`, `prism`), read when the page opens: no 900 KB screener list, no
//    older copy kept by an open page, no "–" that only meant "not loaded yet" (a chip waits as a grey bar; "–" is a company with no rating, its reason in the title).
//  - "Against Reliance" moves behind a ⌄ button in the row's own last column; the company name is the row's link, stretched over the row.
// The words come from lib/peerCompare. Describes; never advice.
import { NoteDot } from "../../components/DotNote";
import { PrismBadge } from "../../components/ScoreBadge";
import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { prefetchStock, type PeerItem, type PeerPrism, type Peers } from "../../lib/api";
import { dateIN, MINUS } from "../../lib/format";
import { PEER_MEASURES, againstLine, fmtPeer, othersRange, peerTable, rankWord, sortPeers, type PeerCo, type PeerKey } from "../../lib/peerCompare";
import { prismBandWord, prismWordBand } from "../../lib/scoreBands";
import { CoLogo } from "../../components/CoLogo";
import { Tip } from "../../components/sectors/pack/Common";
import { codeText, coTitle, plainName } from "../../lib/companyLabel";
import type { Row } from "../../lib/screener";
import "./peers54.css";
import "./peers502.css";
import { evenWidths } from "../../lib/evenWidths";

type SortBy = PeerKey | "prism" | "st" | "lt" | "list" | "name";
const CHIP_CLASS = { hi: "up", mid: "side", lo: "down", na: "none" } as const;

/** A technical view's band, as on the Prism card: +50 strong uptrend, +20 uptrend, above −20 sideways, above −50 downtrend, else strong downtrend. */
export function trendOf(v: number): { word: string; cls: "up" | "side" | "down" } {
  if (v >= 50) return { word: "strong uptrend", cls: "up" };
  if (v >= 20) return { word: "uptrend", cls: "up" };
  if (v > -20) return { word: "sideways", cls: "side" };
  if (v > -50) return { word: "downtrend", cls: "down" };
  return { word: "strong downtrend", cls: "down" };
}
/** "+23", "−40", "0": a technical score as a whole number with its sign. */
export const signed = (v: number): string => { const r = Math.round(v); return r > 0 ? `+${r}` : r < 0 ? `${MINUS}${Math.abs(r)}` : "0"; };

/** Why a company has no Prism chip. */
function noPrismWhy(e: PeerPrism | null | undefined, err: string | null): string {
  if (err) return err;
  if (e == null) return "FinLit Prism has not rated this company yet.";
  return e.prism_status === "NOT RATED" ? "FinLit Prism could not rate this company: the evidence is too thin." : "FinLit Prism has no score for this company yet.";
}

/** One score chip: the value with its word in the title and for screen readers; a grey bar while the scores are on their way; "–" with its reason. */
function Chip({ label, text, cls, word, why, loading }: { label: string; text: string | null; cls: string; word: string | null; why: string; loading: boolean }) {
  return (
    <span className="pc54-v pc54-tc"><span className="pc54-l">{label}</span>
      {loading ? <b className="tc tc-sk" aria-label={`${label}: loading`} />
        : text == null ? <b className="tc tc-none" title={why}>–<span className="sr-only">, {why}</span></b>
        : <b className={"tc tc-" + cls} title={`${label} ${text}${word ? `: ${word}` : ""}`}>{text}{word && <span className="sr-only">, {word}</span>}</b>}
    </span>
  );
}

function Scores({ e, loading, err }: { e: PeerPrism | null | undefined; loading: boolean; err: string | null }) {
  const final = e?.prism_final ?? null, word = final == null ? null : prismBandWord(final, e?.prism_label);
  const tech = (label: string, v: number | null | undefined) => {
    if (v == null) return <Chip label={label} text={null} cls="none" word={null} why={err ?? (e == null ? noPrismWhy(e, null) : `No ${label.toLowerCase()} view is stored for this company yet.`)} loading={loading} />;
    const t = trendOf(v);
    return <Chip label={label} text={signed(v)} cls={t.cls} word={t.word} why="" loading={loading} />;
  };
  return (
    <>
      {final != null && !loading ? <span className="pc54-v pc54-tc"><span className="pc54-l">Prism Fundamental</span><PrismBadge score={final} label={e?.prism_label} size="sm" /></span>   /* task #542 (item 54): the one score badge */
        : <Chip label="Prism Fundamental" text={null} cls={CHIP_CLASS[prismWordBand(final, e?.prism_label)]} word={word} why={noPrismWhy(e, err)} loading={loading} />}
      {tech("Short term", e?.prism_st_score)}
      {tech("Long term", e?.prism_lt_score)}
      <span className="pc54-sep" aria-hidden="true" />
    </>
  );
}

/** The newest date in a list of ISO dates, or null. */
const newest = (xs: (string | null | undefined)[]): string | null => xs.filter((x): x is string => !!x).sort().pop() ?? null;
/** "2 Dec 2026, 00:39 IST" (the time a Prism score was worked out, in India's time). */
export function istStamp(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const t = new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(d);
  const g = (k: string) => t.find((x) => x.type === k)?.value ?? "";
  return `${g("day")} ${g("month")} ${g("year")}, ${g("hour")}:${g("minute")} IST`;
}

type Props = { self: string; selfName: string; short: string; me: { market_cap: number | null; pe: number | null; roe: number | null }; peers: PeerItem[];
  /** the peers answer: its `figures` and `prism` (task #502) */
  data?: Pick<Peers, "figures" | "prism" | "prismAsOf" | "techAsOf" | "scoresError"> | null;
  /** true for a plan with FinLit Prism (the three score columns); false: the six figures only, as before */
  showScores: boolean };
export function PeerBoxes({ self, selfName, short, me, peers, data, showScores }: Props) {
  const nav = useNavigate(), qc = useQueryClient();
  const [by, setBy] = useState<SortBy>("market_cap");
  // Task #725 (change 31): every heading sorts the peers; pressing the same heading again reverses the order. This company stays on top.
  const [rev, setRev] = useState(false);
  const sortOn = (k: SortBy) => { if (k === by) setRev((r) => !r); else { setBy(k); setRev(false); } };
  const [open, setOpen] = useState<Record<string, boolean>>({}), [every, setEvery] = useState(false);   // on a phone the first five peers, then "Show all"
  const figs = data?.figures, err = data?.scoresError ?? null;
  const rows = useMemo(() => (figs ? Object.entries(figs).filter(([, f]) => f).map(([symbol, f]) => ({ symbol, ...f }) as unknown as Row) : null), [figs]);
  const cos = useMemo(() => peerTable(rows, [{ symbol: self, name: selfName, ...me }, ...peers.map((p) => ({ symbol: p.symbol, name: p.name, market_cap: p.market_cap, pe: p.pe, roe: p.roe }))]), [rows, self, selfName, me, peers]);
  const prism = data?.prism;
  const scoresLoading = showScores && prism === undefined && !err;            // an older answer without the scores: they are on their way
  const pz = (sym: string) => (prism ? prism[sym] : undefined);
  const scoreKey = (c: PeerCo, k: "prism" | "st" | "lt") => { const e = pz(c.symbol); return (k === "prism" ? e?.prism_final : k === "st" ? e?.prism_st_score : e?.prism_lt_score) ?? null; };
  const mine = cos[0], n = cos.length;
  const sorted = by === "prism" || by === "st" || by === "lt" ? cos.slice(1).sort((a, b) => (scoreKey(b, by) ?? -Infinity) - (scoreKey(a, by) ?? -Infinity))
    : by === "name" ? cos.slice(1).sort((a, b) => a.name.localeCompare(b.name)) : sortPeers(cos.slice(1), by);
  const sortVal = (c: PeerCo): number | string | null => (by === "name" ? c.name : by === "prism" || by === "st" || by === "lt" ? scoreKey(c, by) : by === "list" ? 0 : c.v[by]);
  // reversed: the order turned round, a company without the figure still last
  const others = rev && by !== "list" ? [...sorted.filter((c) => sortVal(c) != null).reverse(), ...sorted.filter((c) => sortVal(c) == null)] : sorted;
  const tbl = useRef<HTMLDivElement>(null);
  const order = others.map((c) => c.symbol).join(",");
  // Task #725 (change 31): the Prism labels are one width (the widest one's), so their numbers line up
  useLayoutEffect(() => { const el = tbl.current; if (el) evenWidths(el.querySelectorAll<HTMLElement>(".pc54-row .pc54-tc .sbx")); }, [order, prism, showScores]);
  const MS = PEER_MEASURES.filter((m) => figs === undefined || cos.some((c) => c.v[m.key] != null || (m.key === "pe" && c.loss)));   // banks have no debt/equity: no column of dashes for them
  const waiting = figs === undefined && !err;                                   // an older answer: the three figures beyond the peer list are on their way
  const blank = (v: number | null) => (v == null && waiting ? "…" : null);
  const asOf = newest(Object.values(figs ?? {}).map((f) => f?.as_of));
  const techAsOf = data?.techAsOf ?? null, prismAsOf = data?.prismAsOf ?? null;
  const go = (sym: string) => (e: React.MouseEvent) => { e.preventDefault(); nav(`/stocks/${sym}`); };
  const cols = (c: PeerCo) => MS.map((m) => (
    <span key={m.key} className="pc54-v"><span className="pc54-l">{m.col}</span><b>{blank(c.v[m.key]) ?? (m.key === "pe" && c.loss ? "Loss" : fmtPeer(m.key, c.v[m.key]))}</b></span>));
  const grid = "pc54-list pc54-pz" + (showScores ? "" : " pc54-noz"), style = { "--pc-n": MS.length - 1 } as React.CSSProperties;
  return (
    <div className="pc54">
      <div className="pc54-ranks">
        <h3 className="pc54-h">Where {short} ranks among these {n}<Tip text={`Each measure ranks the ${n} companies, ${short} included, by FinLit's screener figures; a company without a figure is left out of that measure (a loss-making company has no P/E). "Others" is the range of the other ${n - 1}.`} label="About the ranks" /></h3>
        <ul className={"pc54-tiles" + (MS.length < PEER_MEASURES.length ? " pc54-fit" : "")}>
          {MS.map((m) => {
            const r = othersRange(cos, m.key, self);
            return <li key={m.key} className="pc54-t"><span className="pc54-k">{m.col}<Tip text={`${m.col}: ${m.what}.`} label={`About ${m.col}`} /></span>
              <b className="pc54-me">{blank(mine.v[m.key]) ?? (m.key === "pe" && mine.loss ? "Loss" : fmtPeer(m.key, mine.v[m.key]))}</b>
              <span className="pc54-r">{waiting && mine.v[m.key] == null ? "Loading the figures…" : rankWord(cos, m.key, self)}</span>
              {r && <small className="pc54-o">{r}</small>}</li>;
          })}
        </ul>
      </div>
      {/* Task #725 (changes 31, 46, 50): one box. Its top row holds the sort control and the dot that explains the table (the screener figures' date
          moved into it), then the group labels; the header row's headings sort the peers. */}
      <div className={"pc54-tbl" + (MS.length < PEER_MEASURES.length ? " pc54-few" : "")} style={style} ref={tbl}>
      <div className={"pc54-grp pc54-top" + (showScores ? "" : " pc54-noz")}>
        <span className="pc54-about"><label className="pc54-sort">Sort by <select aria-label="Sort the peers by" value={by} onChange={(e) => { setBy(e.target.value as SortBy); setRev(false); }}>
          {showScores && <><option value="prism">Prism Fundamental</option><option value="st">Short term</option><option value="lt">Long term</option></>}
          {MS.map((m) => <option key={m.key} value={m.key}>{m.col}</option>)}<option value="name">Company name</option><option value="list">The data provider's order</option></select></label>
          <NoteDot title="About this table" label="About this table"><p>{asOf ? `FinLit's screener figures of ${dateIN(asOf)}.` : "FinLit's screener figures."}</p>
            <p>The companies the data provider lists as its peers.
            {showScores && <> Fundamental is Prism Fundamental, the figure on each company's own page{prismAsOf ? ` (as of ${istStamp(prismAsOf)})` : ""}. Short term and Long term are FinLit's technical views, {MINUS}100 to +100{techAsOf ? `, as of ${dateIN(techAsOf)}` : ""}.</>}
            {" "}Figures are FinLit's screener figures, the same as on the Screener; a loss-making company has no P/E. Press a heading to sort by it, and again to reverse; {short} stays on top.</p></NoteDot>
          {err && <span className="pc54-err" role="status">{err}</span>}</span>
        {showScores && <><span className="g-sc">Prism Fundamental scores</span><span className="g-fig">Screener figures</span></>}
      </div>
      <div className={"pc54-head pc54-h2" + (showScores ? "" : " pc54-noz")}><span />
        <SortHead k="name" label="Company" by={by} rev={rev} onSort={sortOn} />
        {showScores && <><SortHead k="prism" label="Fundamental" by={by} rev={rev} onSort={sortOn} /><SortHead k="st" label="Short term" by={by} rev={rev} onSort={sortOn} /><SortHead k="lt" label="Long term" by={by} rev={rev} onSort={sortOn} /><span className="pc54-sep" /></>}
        {MS.map((m) => <SortHead key={m.key} k={m.key} label={m.col} by={by} rev={rev} onSort={sortOn} />)}<span /></div>
      <ul className={grid + (every ? "" : " pc54-cut")} aria-label={`${short} and its ${n - 1} peers`}>
        <li className="pc54-li me"><div className="pc54-row me"><CoLogo symbol={self} name={selfName} size={32} /><span className="pc54-nm"><b>{selfName}</b><span className="tk">{codeText(self)} · This company</span></span>
          {showScores && <Scores e={pz(self)} loading={scoresLoading} err={err} />}{cols(mine)}<span aria-hidden="true" /></div></li>
        {others.map((c) => {
          const line = againstLine(cos, c.symbol, self, short, plainName(c)), id = `pc54-vs-${c.symbol}`, isOpen = !!open[c.symbol];
          return (
            <li key={c.symbol} className="pc54-li">
              <div className="pc54-row">
                <CoLogo symbol={c.symbol} name={c.name} size={32} />
                <span className="pc54-nm"><a className="pc54-go" href={`/stocks/${c.symbol}`} onClick={go(c.symbol)} onMouseEnter={() => prefetchStock(qc, c.symbol, 150)} onFocus={() => prefetchStock(qc, c.symbol, 150)}>
                  <b title={coTitle({ symbol: c.symbol, name: c.name })}>{c.name}</b></a><span className="tk">{codeText(c.symbol)} · Open its report</span></span>
                {showScores && <Scores e={pz(c.symbol)} loading={scoresLoading} err={err} />}{cols(c)}
                {line ? <button type="button" className="pc54-x" aria-expanded={isOpen} aria-controls={id} title={`Compare with ${short}`} aria-label={`Compare ${c.name} with ${short}`}
                    onClick={() => setOpen((o) => ({ ...o, [c.symbol]: !o[c.symbol] }))}>
                    <span className="pc54-chev" aria-hidden="true" /></button>
                  : <span aria-hidden="true" />}
              </div>
              {line && <p className="pc54-vs" id={id} hidden={!isOpen}><span className="pc54-vsk">Against {short}</span>{line}</p>}
            </li>);
        })}
      </ul>
      </div>
      {others.length > 6 && !every && <button type="button" className="ui-btn ui-btn--secondary ui-btn--sm pc54-all" onClick={() => setEvery(true)}>Show all {others.length} peers</button>}
      {/* Task #725 (change 29): the source note is behind the grey dot (change 50: in the table's top row); the disclaimer stays in view */}
      <p className="sp-note pc54-foot">Describes; not a recommendation.</p>
    </div>
  );
}

/** A heading of the peers table that sorts by its column (task #725, change 31): the first press sorts as the menu does (largest first, names A to Z),
 *  the next reverses it. */
function SortHead({ k, label, by, rev, onSort }: { k: SortBy; label: string; by: SortBy; rev: boolean; onSort: (k: SortBy) => void }) {
  const on = by === k, down = k === "name" ? rev : !rev;
  return (
    <span>
      <button type="button" className="pc54-sh" data-dir={on ? (down ? "desc" : "asc") : undefined} onClick={() => onSort(k)}
        aria-label={`Sort by ${label.toLowerCase()}${on ? `, now ${k === "name" ? (down ? "Z to A" : "A to Z") : down ? "highest first" : "lowest first"}; press again to reverse` : ""}`}>{label}<i aria-hidden="true" /></button>
    </span>);
}
