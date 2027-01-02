// Task #289: the Tracked investors tab of /superinvestors (the developer file's screenshots 01 to 04): four tiles, the latest moves, stocks they agree on
// and one card per tracked investor. Data: GET /api/superinvestors/tracked (Gold). Describes, never advises.
import { Fragment, useMemo, useState } from "react";
import { Link } from "react-router";
import type { Agree, Move, Size, TrackedCard, TrackedMove, TrackedTab as Tab } from "./types";
import { FollowButton, type useFollows } from "./Follow";
import { Co, MoveTag, PeersTag, PrismTag, Ret, StakeThenNow, TechCell, Who, crore, pct, signed } from "./parts";
import { coTitle, shortLabel } from "../lib/companyLabel";
import { FOLD_ROWS, useFold } from "../components/listpage/Fold";
import { PhoneCard, PhoneSort, SI_TIPS, SortTh, TipTh, useSiPhone, useSiSort } from "./heads";   // task #660: sortable headings, i's and phone cards   // task #246: a chip shows a BSE-only company by its short name, the code in the tooltip
import { TraitsLink, openStyle, panelAfter, useTraitsGrid, type TraitsGrid } from "../p2/traits/TraitsPanel";   // Phase 2 pack 03 (flag p2_traits): an option

const STEP = 15;
/** Task #660 (F3): a phone starts with 8 rows, then the usual 15 more at a time. */
function useRows(phone: boolean): [n: number, more: () => void, reset: () => void] {
  const [extra, setExtra] = useState(0);
  return [(phone ? FOLD_ROWS : STEP) + extra, () => setExtra((x) => x + STEP), () => setExtra(0)];
}
const KINDS: [Move | "all", string][] = [["all", "All"], ["new", "New stakes"], ["added", "Stake up"], ["reduced", "Stake cut"], ["exited", "No longer named"]];
const SIZES: Size[] = ["Large", "Mid", "Small", "Micro"];
// task #660 (12-d3): the columns that sort; the moves load largest value first, as before
const MOVE_SORT = { stake: { kind: "num" as const, get: (m: TrackedMove) => m.stakeNow }, value: { kind: "num" as const, get: (m: TrackedMove) => (m.changeValueCr == null ? null : Math.abs(m.changeValueCr)) } };
const AGREE_SORT = { stake: { kind: "num" as const, get: (a: Agree) => a.stake || null }, ret: { kind: "num" as const, get: (a: Agree) => a.return1y } };

export const sinceWords = (s?: "year" | "quarter") => s === "quarter" ? "since last quarter" : "since a year ago";

export function Tiles({ t, since }: { t: Tab["tiles"]; since?: "year" | "quarter" }) {
  return (
    <div className="si-stats sx-stats">
      <div className="si-stat"><span>Tracked investors</span><b>{t.tracked}</b><small>each under every name they file with</small></div>
      <div className="si-stat"><span>Companies named</span><b>{t.companies.toLocaleString("en-IN")}</b><small>with 1% or more, latest filings</small></div>
      <div className="si-stat"><span>Moves {sinceWords(since)}</span><b>{t.moves.toLocaleString("en-IN")}</b><small>new, up, cut, no longer named</small></div>
      <div className="si-stat"><span>Held by 2 or more</span><b>{t.heldBy2}</b><small>companies</small></div>
    </div>
  );
}

export function LatestMoves({ d, names, onSince }: { d: Tab; names: Record<string, string>; onSince?: (s: "year" | "quarter") => void }) {
  const [kind, setKind] = useState<Move | "all">("all");
  const [size, setSize] = useState<Size | "all">("all");
  const [inv, setInv] = useState("all");
  const phone = useSiPhone(), [n, moreRows, reset] = useRows(phone);
  const rows = useMemo(() => d.moves.filter((m) => (kind === "all" || m.move === kind) && (size === "all" || m.size === size) && (inv === "all" || m.investor === inv)), [d.moves, kind, size, inv]);
  const count = (k: Move | "all") => d.moves.filter((m) => (k === "all" || m.move === k) && (size === "all" || m.size === size) && (inv === "all" || m.investor === inv)).length;
  const sort = useSiSort(rows, MOVE_SORT, { id: "value", dir: -1 });
  const inv1 = (m: TrackedMove) => <Link to={`/superinvestors/${m.investor}`}>{names[m.investor] ?? m.investorName}</Link>;
  const value = (m: TrackedMove) => <>{m.changeAbout && m.changeValueCr != null ? "about " : ""}{crore(m.changeValueCr == null ? null : Math.abs(m.changeValueCr))}</>;
  return (
    <section className="card si-sec sx-sec" aria-labelledby="sx-h-moves">
      <h2 id="sx-h-moves">Latest moves</h2>
      <p className="si-lead">What the tracked investors changed in the latest shareholding filings, largest first. The value is the change in the stake at today's price.</p>
      <div className="sx-bar">
        <span className="sx-chips" role="group" aria-label="Compare with">
          <button type="button" aria-pressed={d.since === "quarter"} disabled={!d.quarterAvailable} onClick={() => { onSince?.("quarter"); reset(); }}
            title={d.quarterAvailable ? (d.quarterReady ? undefined : `Each quarter's filings are stored for ${d.quarterCover ?? 0}% of these holdings so far`) : "Shown once each quarter's filings are stored"}>Since last quarter</button>
          <button type="button" aria-pressed={d.since !== "quarter"} onClick={() => { onSince?.("year"); reset(); }}>Since a year ago</button>
        </span>
        <span className="sx-sp" />
        <label className="sx-lab">Size <select className="sx-sel" value={size} onChange={(e) => { setSize(e.target.value as Size | "all"); reset(); }}>
          <option value="all">All sizes</option>{SIZES.map((z) => <option key={z} value={z}>{z}</option>)}</select></label>
        <label className="sx-lab">Investor <select className="sx-sel" value={inv} onChange={(e) => { setInv(e.target.value); reset(); }}>
          <option value="all">All tracked</option>{d.investors.map((i) => <option key={i.key} value={i.key}>{i.name}</option>)}</select></label>
      </div>
      <div className="sx-bar"><span className="sx-chips" role="group" aria-label="Kind of move">
        {KINDS.map(([k, w]) => <button key={k} type="button" aria-pressed={kind === k} onClick={() => { setKind(k); reset(); }}>{w} <small>{count(k)}</small></button>)}
      </span></div>
      {phone ? <><PhoneSort label="Sort the moves" ids={[["value", "Value of the change"], ["stake", "Stake now"]]} sort={sort} tips={[SI_TIPS.stake, SI_TIPS.value, SI_TIPS.prism]} />
        <ul className="sx-pl" aria-label="Latest moves">{sort.sorted.slice(0, n).map((m) => <PhoneCard key={m.investor + m.symbol} title={<Co symbol={m.symbol} name={m.name} size={m.size} asOf={m.asOf} />} sub={<span className="sx-pc-p"><span className="sr-only">Prism Fundamental: </span><PrismTag p={m.prism} /></span>}
          pairs={[["Investor", inv1(m)], ["Move", <MoveTag key="m" m={m.move} />], ["Stake then → now", <StakeThenNow key="s" then={m.stakeThen} now={m.stakeNow} move={m.move} change={m.changePts} />], ["Value of the change", value(m)]]} />)}</ul></>
      : <div className="si-scroll" tabIndex={0} role="region" aria-label="Latest moves, scrolls sideways">
        <table data-pin-head className="si-t sx-t">
          <thead><tr><th scope="col" className="fp-l">Investor</th><th scope="col">Move</th><th scope="col" className="fp-l">Company</th><SortTh id="stake" label="Stake then → now" className="n" sort={sort} tip={SI_TIPS.stake} /><SortTh id="value" label="Value of the change" className="n" sort={sort} tip={SI_TIPS.value} /><TipTh label="Prism Fundamental" tip={SI_TIPS.prism} /><th scope="col">Size</th></tr></thead>
          <tbody>{sort.sorted.slice(0, n).map((m) => (
            <tr key={m.investor + m.symbol}>
              <td className="sx-inv fp-l">{inv1(m)}</td>
              <td><MoveTag m={m.move} /></td>
              <th scope="row" className="fp-l"><Co symbol={m.symbol} name={m.name} asOf={m.asOf} /></th>
              <td className="n"><StakeThenNow then={m.stakeThen} now={m.stakeNow} move={m.move} change={m.changePts} /></td>
              <td className="n">{value(m)}</td>
              <td><PrismTag p={m.prism} /></td>
              <td><span className="sx-sz">{m.size ?? "—"}</span></td>
            </tr>))}</tbody>
        </table>
      </div>}
      {rows.length === 0 && <p className="si-empty">No move of this kind.</p>}
      <p className="sx-note">Showing {Math.min(n, rows.length)} of {rows.length}.{n < rows.length && <> <button type="button" className="sx-link" onClick={() => moreRows()}>Show {Math.min(STEP, rows.length - n)} more</button></>} “No longer named” means the stake is now under 1% or gone; the filing does not say which.</p>
    </section>
  );
}

const VIEWS = [["held", "Held by most"], ["added", "Added by most this year"], ["cut", "Cut by most this year"]] as const;

export function TheyAgree({ d, names }: { d: Tab; names: Record<string, string> }) {
  const [view, setView] = useState<"held" | "added" | "cut">("held");
  const phone = useSiPhone(), [n, moreRows, reset] = useRows(phone);
  const rows: Agree[] = d.agree[view] ?? [];
  const head = view === "held" ? "Held by" : view === "added" ? "New or up for" : "Cut or out for";
  const sort = useSiSort(rows, AGREE_SORT);
  const who = (a: Agree) => <Who keys={view === "held" ? a.heldBy : view === "added" ? a.addedBy : a.cutBy} names={names} />;
  const year = (a: Agree) => (a.addedBy.length || a.cutBy.length ? <>{a.addedBy.length > 0 && <span className="sx-tu">{a.addedBy.length} new or up</span>}{a.addedBy.length > 0 && a.cutBy.length > 0 && " · "}{a.cutBy.length > 0 && <span className="sx-td">{a.cutBy.length} cut or out</span>}</> : <span className="sx-ts">no change</span>);
  return (
    <section className="card si-sec sx-sec" aria-labelledby="sx-h-agree">
      <h2 id="sx-h-agree">Stocks they agree on</h2>
      <p className="si-lead">Companies where more than one tracked investor is named, with FinLit's own view of each beside it.</p>
      <div className="sx-bar"><span className="sx-chips" role="group" aria-label="Which view">
        {VIEWS.map(([k, w]) => <button key={k} type="button" aria-pressed={view === k} onClick={() => { setView(k); reset(); }}>{w}</button>)}</span></div>
      {rows.length === 0 ? <p className="si-empty">No company has two or more tracked investors in this view.</p> : <>
        {phone ? <><PhoneSort label="Sort the companies" ids={[["stake", "Combined stake"], ["ret", "1-year move"]]} sort={sort} tips={[SI_TIPS.combined, SI_TIPS.prism, SI_TIPS.technical, SI_TIPS.peers, SI_TIPS.ret]} />
          <ul className="sx-pl sx-pl3" aria-label="Stocks they agree on">{sort.sorted.slice(0, n).map((a) => <PhoneCard key={a.symbol} title={<Co symbol={a.symbol} name={a.name} size={a.size} />} sub={<span className="sx-pc-p"><span className="sr-only">Prism Fundamental: </span><PrismTag p={a.prism} /></span>}
            pairs={[[head, who(a), "wide"], ["Combined stake", a.stake ? pct(a.stake) : "—"], ["This year", year(a)], ["Technical", <TechCell key="t" t={a.technical} />],
              ["Peers", <PeersTag key="r" p={a.peers} />], ["1-year move", <Ret key="y" v={a.return1y} />]]} />)}</ul></>
        : <div className="si-scroll" tabIndex={0} role="region" aria-label="Stocks they agree on, scrolls sideways">
          <table data-pin-head className="si-t sx-t">
            <thead><tr><th scope="col" className="fp-l">Company</th><th scope="col">{head}</th><SortTh id="stake" label="Combined stake" className="n" sort={sort} tip={SI_TIPS.combined} /><th scope="col">This year</th><TipTh label="Prism Fundamental" tip={SI_TIPS.prism} /><TipTh label="Technical" tip={SI_TIPS.technical} /><TipTh label="Peers" tip={SI_TIPS.peers} /><SortTh id="ret" label="1-year move" className="n" sort={sort} tip={SI_TIPS.ret} /></tr></thead>
            <tbody>{sort.sorted.slice(0, n).map((a) => (
              <tr key={a.symbol}>
                <th scope="row" className="fp-l"><Co symbol={a.symbol} name={a.name} size={a.size} /></th>
                <td>{who(a)}</td>
                <td className="n">{a.stake ? pct(a.stake) : "—"}</td>
                <td>{year(a)}</td>
                <td><PrismTag p={a.prism} /></td>
                <td><TechCell t={a.technical} /></td>
                <td><PeersTag p={a.peers} /></td>
                <td className="n"><Ret v={a.return1y} /></td>
              </tr>))}</tbody>
          </table>
        </div>}
        <p className="sx-note">{rows.length} {rows.length === 1 ? "company" : "companies"}.{n < rows.length && <> <button type="button" className="sx-link" onClick={() => moreRows()}>Show {Math.min(STEP, rows.length - n)} more</button></>} Combined stake adds up the tracked investors' named stakes in the company.</p>
      </>}
    </section>
  );
}

const SORTS = [["value", "Value today"], ["moves", "Most moves this year"], ["named", "Named stakes, 1 year"], ["name", "Name"]] as const;

/** `traits` (Phase 2 pack 03, flag p2_traits): each card gets "Stocks with similar traits" at its foot and the open panel sits under its row. Without it
 *  the cards are exactly as before. */
export function Cards({ d, f, traits = false }: { d: Tab; f?: ReturnType<typeof useFollows>; traits?: boolean }) {
  const [sort, setSort] = useState<(typeof SORTS)[number][0]>("value");
  const grid = useTraitsGrid(traits), fold = useFold(d.investors.length, "investors");
  const cards = useMemo(() => [...d.investors].sort((a, b) => sort === "name" ? a.name.localeCompare(b.name) : sort === "moves" ? b.movesTotal - a.movesTotal
    : sort === "named" ? (b.namedStakes1y.pct ?? -1e9) - (a.namedStakes1y.pct ?? -1e9) : (b.valueCr ?? 0) - (a.valueCr ?? 0)), [d.investors, sort]);
  return (
    <section className="card si-sec sx-sec" aria-labelledby="sx-h-cards">
      <h2 id="sx-h-cards">Tracked investors</h2>
      <p className="si-lead">Each investor with every name they file under: their own, family members' and their investment companies'. Follow one to get an alert when a new filing shows a change.</p>
      <div className="sx-bar"><label className="sx-lab">Sort by <select className="sx-sel" value={sort} onChange={(e) => setSort(e.target.value as typeof sort)}>
        {SORTS.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select></label><span className="sx-sp" />{f?.state && <span className="sx-lab">Following {f.state.follows.length}</span>}</div>
      <ul className={"sx-grid" + (fold.cls ? " " + fold.cls : "")} ref={traits ? grid.ref : undefined}>{cards.map((c, i) => traits
        ? <Fragment key={c.key}><Card c={c} f={f} traits={grid} />{panelAfter(cards, i, grid)}</Fragment>
        : <Card key={c.key} c={c} f={f} />)}</ul>{fold.more}
      <p className="sx-note">“Named stakes, 1 year” is how the stocks named today moved in price over 12 months, against companies of the same size. It is not the investor's own return.</p>
    </section>
  );
}

function Card({ c, f, traits }: { c: TrackedCard; f?: ReturnType<typeof useFollows>; traits?: TraitsGrid }) {
  const m = c.moves;
  return (
    <li className="sx-card" style={traits ? openStyle(traits.open === c.key) : undefined}>
      <div className="sx-card-h"><Link to={`/superinvestors/${c.key}`}>{c.name}</Link>{f && <FollowButton k={c.key} name={c.name} f={f} />}</div>
      <span className="sx-sub">{c.groupedNames === 1 ? "One filed name" : `${c.groupedNames} filed names grouped`} · {c.companies} {c.companies === 1 ? "company" : "companies"}</span>
      <dl className="sx-kv">
        <div><dt>Value today</dt><dd>{crore(c.valueCr)}</dd></div>
        <div><dt>Named stakes, 1 year</dt><dd>{c.namedStakes1y.pct == null ? <span title={c.namedStakes1y.why ?? undefined}>—</span> : signed(c.namedStakes1y.pct)}
          <small>{c.namedStakes1y.pct == null ? `${c.namedStakes1y.coverPct}% of the value has a 1-year price` : `same-size market ${signed(c.sameSizeMarketPct)}`}</small></dd></div>
      </dl>
      <span className="sx-mini">{c.movesTotal === 0 ? <span className="sx-mv unchanged">no change</span> : (["new", "added", "reduced", "exited"] as const).filter((k) => m[k]).map((k) => (
        <span key={k} className={"sx-mv " + k}>{m[k]} {k === "new" ? "new" : k === "added" ? "up" : k === "reduced" ? "cut" : "out"}</span>))}</span>
      <span className="si-top">{c.top.map((h) => <span key={h.symbol} className="si-chip" title={coTitle(h) ?? h.name}>{shortLabel(h)}{h.weightPct != null && <small> {h.weightPct.toFixed(0)}%</small>}</span>)}</span>
      {traits && <TraitsLink k={c.key} name={c.name} grid={traits} />}
    </li>
  );
}
