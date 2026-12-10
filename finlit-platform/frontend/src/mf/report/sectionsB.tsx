// Task #546: sections 06 to 09 of the mutual fund report (What it invests in, This month's moves, AMC and Non-AMC, Fund facts and data) and the
// disclaimer. Counts and totals are worked out from the fund house's disclosure (lib/mfReport), never typed. Other funds' scores are Gold's and show the
// Gold lock below it. Describe, never advise.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { dateIN, nf } from "../../lib/format";
import { categoryShort, compareUrl } from "../../lib/mf";
import { fundShort, holdingsModel, KIND_NAME, shortHolding, moveCounts, movesOf, nameGroups, ordinal, pctS, pctU, ptsS, ranked, toneOf, type CmpItem, type HRow, type Move, type MoveKind, type RankKey } from "../../lib/mfReport";
import { Donut, Treemap } from "./charts";
import { fact, type Report } from "./data";
import { figures } from "./FundReport";
import { Dd, GoldLock, HBar, Lead, Fig, Seg, labelCls, tip } from "./ui";
import { DiscDrop } from "../../components/DiscDrop";

/** The fund house as the disclosure names it ("PPFAS Mutual Fund, monthly portfolio disclosure" → "PPFAS Mutual Fund"). */
const house = (p: { source?: string | null }) => (p.source || "Fund house").replace(/,?\s*monthly portfolio disclosure\s*$/i, "").trim() || "Fund house";
const sumPct = (xs: { pct: number }[]) => xs.reduce((a, x) => a + x.pct, 0);
const holdTip = (h: HRow, count: number) => tip(h.name, `Share of the fund\t${nf(h.pct, 2)}%`, h.industry ? `Industry\t${h.industry}` : `Type\t${KIND_NAME[h.kind]}`,
  h.valueLakh != null ? `Value\t₹${nf(h.valueLakh, 2)} lakh` : null, `Size rank\t${h.rank} of ${count}`);
const top10Metric = (r: Report) => (r.score && !r.score.locked ? r.score.metrics?.find((m) => m.id === "TOP10_CONC_REL" && m.peer != null) ?? null : null);
function useNarrow(q = "(max-width: 720px)") {
  const get = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia(q).matches;
  const [n, setN] = useState(get);
  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const m = window.matchMedia(q), on = () => setN(m.matches);
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, [q]);
  return n;
}

// ------------------------------------------------------------------------------------------------ peeks

export function peekHoldings(r: Report) {
  if (!r.portfolio) return r.portfolioLoading ? "" : "Portfolio not on file";
  const m = holdingsModel(r.portfolio);
  return `${m.count} holdings, top 10 are ${nf(m.top10, 2)}%`;
}
export function peekMoves(r: Report) {
  const p = r.portfolio;
  if (!p) return r.portfolioLoading ? "" : "Portfolio not on file";
  if (!p.previousAsOf) return "The month before is not on file";
  const ms = movesOf(p), c = moveCounts(ms);
  const eq = ms.filter((x) => x.hkind !== "debt" && x.hkind !== "cash");
  const nw = eq.filter((x) => x.kind === "New").sort((a, b) => b.now - a.now)[0], ex = eq.filter((x) => x.kind === "Exited").sort((a, b) => (b.before ?? 0) - (a.before ?? 0))[0];
  return nw && ex ? `${shortHolding(nw.name)} in, ${shortHolding(ex.name)} out` : `${c.New} new, ${c.Exited} exited`;
}
export function peekCompare(r: Report) {
  const plans = r.d.family.filter((f) => f.active && f.code !== r.d.code).length;
  const sim = (r.d.plan === "Direct" ? r.sim.Direct : r.sim.Regular).items.length;
  return `${plans} other plan${plans === 1 ? "" : "s"} here${sim ? `, ${Math.min(sim, 5)} similar from other fund houses` : ""}`;
}
export function peekFacts(r: Report) {
  const b = fact(r.facts, "benchmark").v, l = fact(r.facts, "launchDate").v;
  return [typeof b === "string" ? b : null, typeof l === "string" ? `since ${dateIN(l, { month: "short", year: "numeric" })}` : null].filter(Boolean).join(", ") || `AMFI code ${r.d.code}`;
}

// ------------------------------------------------------------------------------------------------ 06 What it invests in

function Names({ rest, count }: { rest: HRow[]; count: number }) {
  const groups = useMemo(() => nameGroups(rest), [rest]);
  const [g, setG] = useState("all");
  const cur = [...groups.size, ...groups.type].find((x) => x.key === g) || groups.size[0];
  const list = rest.filter(cur.test);
  const pill = (x: (typeof groups.size)[number]) => (
    <button type="button" key={x.key} className="msr-pill" aria-pressed={g === x.key} onClick={() => setG(x.key)}>
      {x.kind && <span className={"msr-dot k-" + x.kind} />}{x.label}<span className="msr-pc">{rest.filter(x.test).length}</span></button>);
  return (<>
    <div className="msr-pills" style={{ display: "block" }}>
      <div className="msr-pg" role="group" aria-label="By size"><span className="msr-pl">By size</span>{groups.size.map(pill)}</div>
      {groups.type.length > 1 && <div className="msr-pg" role="group" aria-label="By type"><span className="msr-pl">By type</span>{groups.type.map(pill)}</div>}
    </div>
    <p className="msr-tcount" role="status"><b>{list.length} holding{list.length === 1 ? "" : "s"}</b> in this group, together {nf(sumPct(list), 2)}% of the fund. Point at a name to see its share.</p>
    <ul className="msr-names">{list.map((h) => (
      <li key={h.i} {...holdTip(h, count)} tabIndex={h.symbol ? undefined : 0}><span className={"msr-dot k-" + h.kind} />
        {h.symbol ? <Link className="msr-co" to={`/stocks/${encodeURIComponent(h.symbol)}`}>{h.name}</Link> : <span>{h.name}</span>}</li>))}</ul>
  </>);
}

export function HoldingsSec({ r }: { r: Report }) {
  const p = r.portfolio;
  const m = useMemo(() => (p ? holdingsModel(p) : null), [p]);
  if (r.portfolioLoading) return <div className="msr-skel" style={{ height: 360 }} aria-busy="true" />;
  if (!p || !m) return <p className="msr-empty">{r.portfolioWhy || "The fund house's monthly portfolio for this scheme is not on file yet."}</p>;
  if (!m.count) return <p className="msr-empty">The fund house's disclosure{p.asOf ? ` of ${dateIN(p.asOf)}` : ""} lists no holdings with a share of the fund.</p>;
  const tm = top10Metric(r);
  const indMax = m.industries[0]?.pct || 1;
  const indBar = (x: (typeof m.industries)[number]) => (
    <HBar key={x.name} name={x.name} value={x.pct} max={indMax} text={`${nf(x.pct, 2)}%`} cls={x.name === "Listed abroad" ? "abroad" : ""}
      tipLines={tip(x.name, `Share of the fund\t${nf(x.pct, 2)}%`, `Holdings\t${x.holdings.length}`, ...x.holdings.slice(0, 3).map((h) => `${h.short}\t${nf(h.pct, 2)}%`), x.holdings.length > 3 ? `and ${x.holdings.length - 3} more` : null)} />);
  const other = m.kinds.find((k) => k.kind === "other");
  const src = `${house(p)} monthly portfolio disclosure${p.asOf ? `, as of ${dateIN(p.asOf)}` : ""}`;
  return (<>
    <Lead t={`${m.count} holdings. The 10 largest make up ${nf(m.top10, 2)}% of the fund.`} sub={m.small ? `The ${m.small} smallest, each below 1%, make up ${nf(m.smallPct, 2)}%.` : "Every holding is 1% of the fund or more."} />
    <div className="msr-figs msr-three">
      <Fig label="Holdings" value={String(m.count)} sub={`${m.big} are 1% or more`} />
      <Fig label="10 largest together" value={`${nf(m.top10, 2)}%`} sub={tm ? `similar-fund median ${nf(tm.peer!, 1)}%` : r.score?.locked ? "the similar-fund median is part of Gold" : "of the fund"} />
      <Fig label="Below 1% each" value={String(m.small)} sub={`${nf(m.smallPct, 2)}% of the fund together`} />
    </div>
    <div className="msr-maphead"><h3 className="msr-h3">10 largest holdings</h3><span className="msr-scalekey" aria-hidden="true">Smaller share<i />Bigger share</span></div>
    <p className="msr-small msr-muted">Box size and shade both show the share of the fund. Point at a box to see its industry; boxes in the same industry light up together. Select a box to open the company page.</p>
    <Treemap top={m.top} count={m.count} />
    {m.rest.length > 0 && <>
      <h3 className="msr-h3 msr-mt">The other {m.rest.length} holdings</h3>
      <p className="msr-small msr-muted" style={{ marginBottom: 12 }}>Choose a group. Names only, largest first.</p>
      <Names rest={m.rest} count={m.count} />
    </>}
    <div className="msr-ia">
      <div className="msr-panel msr-ip"><h3 className="msr-h3">By industry</h3>
        {m.industries.length ? <div className="msr-bars">{m.industries.slice(0, 10).map(indBar)}</div> : <p className="msr-empty">The disclosure gives no industry for these holdings.</p>}</div>
      <div className="msr-panel msr-ap"><h3 className="msr-h3">By asset type</h3><Donut kinds={m.kinds} equity={m.equity} />
        <p className="msr-tiny">Equity is Indian shares plus shares listed abroad.{other ? ` REITs, InvITs and fund units are ${other.n} holding${other.n === 1 ? "" : "s"}.` : ""}</p></div>
    </div>
    {m.industries.length > 10 && <Dd title={`Show all ${m.industries.length} industries`} sum={`${m.industries.length - 10} more`}><div className="msr-bars2">{m.industries.slice(10).map(indBar)}</div></Dd>}
    <p className="msr-tiny msr-mt16">{src}. Totals may not add to exactly 100%.{p.sourceUrl && <> <a href={p.sourceUrl} target="_blank" rel="noopener noreferrer">The fund house's file</a></>}</p>
  </>);
}

// ------------------------------------------------------------------------------------------------ 07 This month's moves

const MOVE_KINDS: ("All" | MoveKind)[] = ["All", "New", "Exited", "Increased", "Decreased"];
function MoveRow({ m, max, prev }: { m: Move; max: number; prev: string }) {
  const tag = m.kind === "New" || m.kind === "Exited" ? m.kind : null;
  return (
    <div className="msr-dv" tabIndex={0} {...tip(m.name, `Share now\t${m.now ? nf(m.now, 2) + "%" : "not held"}`, `Share on ${prev}\t${m.before == null ? "not held" : nf(m.before, 2) + "%"}`, `Change\t${ptsS(m.change)} points`)}>
      <span className="n">{shortHolding(m.name)}{tag && <> <span className={"msr-badge" + (m.change < 0 ? " neg" : "")}>{tag}</span></>}</span>
      <span className="msr-ax"><i className={m.change > 0 ? "inc" : "dec"} style={{ width: `${(Math.abs(m.change) / max) * 50}%` }} /></span>
      <span className={"v msr-" + (toneOf(m.change) || "muted")}>{ptsS(m.change)}</span>
    </div>
  );
}
export function MovesSec({ r }: { r: Report }) {
  const p = r.portfolio;
  const ms = useMemo(() => (p ? movesOf(p) : []), [p]);
  const [k, setK] = useState<"All" | MoveKind>("All");
  if (r.portfolioLoading) return <div className="msr-skel" style={{ height: 300 }} aria-busy="true" />;
  if (!p) return <p className="msr-empty">{r.portfolioWhy || "The fund house's monthly portfolio for this scheme is not on file yet."}</p>;
  if (!p.previousAsOf) return <p className="msr-empty">Only one monthly disclosure{p.asOf ? ` (${dateIN(p.asOf)})` : ""} is on file for this scheme, so there is no earlier month to compare with. The moves show once the next month is stored.</p>;
  const prev = dateIN(p.previousAsOf, { day: "numeric", month: "short" }), prevL = dateIN(p.previousAsOf);
  const c = moveCounts(ms);
  if (!c.All) return <p className="msr-empty">No holding came in, went out or changed share between {prevL} and {p.asOf ? dateIN(p.asOf) : "the latest disclosure"}.</p>;
  const eq = ms.filter((x) => x.hkind !== "debt" && x.hkind !== "cash");
  const added = eq.filter((x) => x.change > 0).sort((a, b) => b.change - a.change).slice(0, 5), cut = eq.filter((x) => x.change < 0).sort((a, b) => a.change - b.change).slice(0, 5);
  const mx = Math.max(...[...added, ...cut].map((x) => Math.abs(x.change)), 0.01);
  const nw = eq.filter((x) => x.kind === "New").sort((a, b) => b.now - a.now)[0], ex = eq.filter((x) => x.kind === "Exited").sort((a, b) => (b.before ?? 0) - (a.before ?? 0))[0];
  const lead = nw && ex ? `${shortHolding(nw.name)} came in and ${shortHolding(ex.name)} went out.` : nw ? `${shortHolding(nw.name)} came in; no share holding went out.` : ex ? `${shortHolding(ex.name)} went out; no new share holding came in.`
    : added[0] ? `The largest change was ${shortHolding(added[0].name)}, up ${nf(added[0].change, 2)} points.` : "Debt and cash lines moved; the share holdings stayed the same.";
  const list = k === "All" ? ms : ms.filter((x) => x.kind === k);
  return (<>
    <Lead t={lead} sub={`Compared with ${prevL}: ${c.New} new, ${c.Exited} exited, ${c.Increased} increased, ${c.Decreased} decreased.`} />
    <div className="msr-figs msr-four">
      <Fig label="New" value={String(c.New)} sub={`holding${c.New === 1 ? "" : "s"} added`} />
      <Fig label="Exited" value={String(c.Exited)} sub={`holding${c.Exited === 1 ? "" : "s"} removed`} />
      <Fig label="Increased" value={String(c.Increased)} sub="bigger share" />
      <Fig label="Decreased" value={String(c.Decreased)} sub="smaller share" />
    </div>
    {(added.length > 0 || cut.length > 0) && <div className="msr-panel msr-mt16"><div className="msr-subh"><span>Biggest share changes</span><span className="msr-tiny">percentage points of the fund</span></div>
      {added.length > 0 && <><h4 className="msr-h4">Added most</h4>{added.map((x) => <MoveRow key={"a" + x.name} m={x} max={mx} prev={prev} />)}</>}
      {cut.length > 0 && <><h4 className="msr-h4">Cut most</h4>{cut.map((x) => <MoveRow key={"c" + x.name} m={x} max={mx} prev={prev} />)}</>}
      <p className="msr-tiny msr-mt12">Shares, REITs and fund units. Debt and cash lines change every month and are in the full list below.</p></div>}
    <Dd title={`All ${c.All} changes, including debt and cash items`} sum={`${c.New} new, ${c.Exited} exited`}>
      <div className="msr-pills" role="group" aria-label="Which moves">{MOVE_KINDS.map((x) => <button type="button" key={x} className="msr-pill" aria-pressed={k === x} onClick={() => setK(x)}>{x} ({c[x]})</button>)}</div>
      <div className="msr-tablewrap"><table style={{ minWidth: 440 }}><thead><tr><th>Holding</th><th>Move</th><th className="r">Now</th><th className="r">Before</th><th className="r">Change (points)</th></tr></thead>
        <tbody>{list.map((x, i) => <tr key={i}><td>{x.name}</td><td>{x.kind}</td><td className="r">{x.now ? `${nf(x.now, 2)}%` : "—"}</td><td className="r">{x.before == null ? "—" : `${nf(x.before, 2)}%`}</td><td className={"r msr-" + (toneOf(x.change) || "muted")}>{ptsS(x.change)}</td></tr>)}</tbody></table></div>
    </Dd>
    <p className="msr-tiny msr-mt12">{house(p)} disclosure of {p.asOf ? dateIN(p.asOf) : "the latest month"} compared with {prevL}.</p>
  </>);
}

// ------------------------------------------------------------------------------------------------ 08 AMC and Non-AMC

type Item = CmpItem & { rk?: number | null; of?: number };
const RANKS: [RankKey, string][] = [["r3", "3 years"], ["r1", "1 year"], ["sc", "Score"]];
const RANK_NAME: Record<RankKey, string> = { r3: "3 years", r1: "1 year", sc: "score" };

export function CompareSec({ r }: { r: Report }) {
  const { d } = r;
  const f = figures(r);
  const narrow = useNarrow();
  const twoPlans = d.plan === "Direct" || d.plan === "Regular";
  const [plan, setPlan] = useState<"Regular" | "Direct">(d.plan === "Direct" ? "Direct" : "Regular");
  const [by, setBy] = useState<RankKey>("r3");
  const [focus, setFocus] = useState<"amc" | "non" | null>(null);
  const [added, setAdded] = useState<number[]>([]);
  const locked = r.scoresLocked;
  const scoreOf = (code: number) => r.scores.get(code) ?? null;
  const rowOf = (code: number) => r.own.find((x) => x.code === code) ?? null;
  const base = (code: number, name: string, sub: string, r1: number | null | undefined, r3: number | null | undefined, extra: Partial<Item> = {}): Item => {
    const s = scoreOf(code);
    // this scheme's own score is shown wherever the page shows it (Gold, or the showcase fund every visitor sees); the others follow the list's gate
    const own = code === d.code && !!r.score && !r.score.locked && r.score.final != null;
    if (own) return { key: String(code), code, name, sub, r1: r1 ?? null, r3: r3 ?? null, sc: r.score!.final, scLabel: r.score!.label, locked: false, ...extra };
    return { key: String(code), code, name, sub, r1: r1 ?? null, r3: r3 ?? null, sc: s?.final ?? null, scLabel: s?.label ?? null, locked, ...extra };
  };
  // AMC: this fund's other plans (Growth options) and its payout options
  const fam = [{ code: d.code, plan: d.plan, optionClass: d.optionClass, option: d.option, active: d.active }, ...d.family].filter((x, i, a) => a.findIndex((y) => y.code === x.code) === i);
  const growth = fam.filter((x) => x.optionClass === "Growth" && (x.active || x.code === d.code));
  const idcw = fam.filter((x) => x.optionClass !== "Growth" && (x.active || x.code === d.code));
  const planItem = (x: (typeof fam)[number]) => {
    const row = rowOf(x.code);
    return base(x.code, `${x.plan === "Unspecified" ? "One plan" : x.plan}, ${x.optionClass === "Growth" ? "Growth" : x.option}`, x.code === d.code ? "You are viewing this" : x.optionClass === "Growth" ? "Growth option" : "Score of its Growth plan",
      row?.r1y, row?.r3y, { me: x.code === d.code, aum: row?.aum ?? null });
  };
  const same = growth.map(planItem);
  const payout = idcw.map(planItem);
  // Non-AMC: this fund's Growth option of the chosen plan against the five closest-sized funds of other houses
  const simPlan = twoPlans ? plan : "Regular";
  const sim = r.sim[simPlan];
  const myG = twoPlans ? f.growthRow(plan) : f.growthRow(d.plan);
  const meItem = base(myG?.code ?? d.code, fundShort(d.name), `This fund${twoPlans ? `, ${plan} plan` : ""}, Growth option`,
    myG?.r1y ?? (f.idcw ? null : d.returns["1y"].value), myG?.r3y ?? (f.idcw ? null : d.returns["3y"].value), { me: true });
  const funds: Item[] = [meItem, ...sim.items.slice(0, 5).map((x) => base(x.code, fundShort(x.name), x.aum != null ? `${x.amc.replace(/ Mutual Fund$/i, "")}, ₹${nf(x.aum, 0)} Cr` : x.amc, x.r1y, x.r3y, { aum: x.aum }))];
  const canScore = !locked && (funds.filter((x) => x.sc != null).length > 1 || same.filter((x) => x.sc != null).length > 1);
  const rankBy: RankKey = by === "sc" && !canScore ? "r3" : by;
  const sameR = ranked(same, rankBy).map((x) => ({ ...x, of: same.length }));
  const otherR = ranked(funds, rankBy).map((x) => ({ ...x, of: funds.length }));
  const mineRank = (k: RankKey) => ranked(funds, k).find((x) => x.me)?.rk ?? null;
  const all = [...same, ...payout, ...funds];
  const rmax = { r1: Math.max(...all.map((x) => Math.abs(x.r1 ?? 0)), 0.01), r3: Math.max(...all.map((x) => Math.abs(x.r3 ?? 0)), 0.01) };
  const show = focus || (narrow ? "amc" : null), wide = !!focus && !narrow;
  const g = same.find((x) => x.name.startsWith("Regular")), dg = same.find((x) => x.name.startsWith("Direct"));
  const toggle = (code: number) => setAdded((a) => (a.includes(code) ? a.filter((x) => x !== code) : a.length >= 3 ? a : [...a, code]));
  const scTxt = (x: Item) => (x.locked ? "Gold plan, not shown here" : x.sc == null ? "not scored" : `${x.sc.toFixed(1)}, ${x.scLabel}`);

  const scoreCell = (x: Item) => (x.locked ? <GoldLock /> : x.sc == null ? <span className="msr-muted">—</span> : <span className="msr-score"><b>{x.sc.toFixed(1)}</b><small className={labelCls(x.scLabel)}>{x.scLabel}</small></span>);
  const ret = (x: Item, k: "r1" | "r3", ref: Item | null) => {
    const v = x[k];
    if (v == null) return <span className="msr-muted">—</span>;
    const dv = ref && !x.me && ref[k] != null ? v - (ref[k] as number) : null;
    return <span className="msr-ret"><b className={"msr-" + (toneOf(v) || "muted")}>{pctS(v)}</b><i><u className={v < 0 ? "neg" : ""} style={{ width: `${Math.max(4, (Math.abs(v) / rmax[k]) * 100)}%` }} /></i>{wide && dv != null && <small>{ptsS(dv)} vs this fund</small>}</span>;
  };
  const row = (x: Item & { rk?: number | null; of?: number }, ref: Item | null) => {
    const on = (k: RankKey) => (rankBy === k ? " on" : "");
    const gap = ref && !x.me && x.r3 != null && ref.r3 != null ? ptsS(x.r3 - ref.r3) : null;
    return (
      <li key={x.key} className={"msr-arow" + (x.me ? " me" : "")} tabIndex={0} {...tip(x.name, x.sub, `Mutual Fund Score\t${scTxt(x)}`, `1 year\t${x.r1 == null ? "not worked out" : pctS(x.r1)}`, `3 years, a year\t${x.r3 == null ? "not worked out" : pctS(x.r3)}`,
        x.rk ? `Rank by ${RANK_NAME[rankBy]}\t${x.rk} of ${x.of}` : null, gap ? `3-year gap\t${gap} points` : null)}>
        <span className="msr-rk">{x.rk ?? "—"}</span>
        <span className="msr-nm"><b>{x.me ? x.name : <Link to={`/funds/${x.code}`}>{x.name}</Link>}</b><small>{x.sub}</small></span>
        <span className={"msr-m msr-sc" + on("sc")} data-l="Score">{scoreCell(x)}</span>
        <span className={"msr-m r1" + on("r1")} data-l="1 year">{ret(x, "r1", ref)}</span>
        <span className={"msr-m r3" + on("r3")} data-l="3 yrs a yr">{ret(x, "r3", ref)}</span>
        <span className="msr-act">{x.code === d.code ? <span className="msr-tiny">This one</span>
          : <button type="button" className="msr-add" aria-pressed={added.includes(x.code)} disabled={!added.includes(x.code) && added.length >= 3} onClick={() => toggle(x.code)} aria-label={`${added.includes(x.code) ? "Remove" : "Add"} ${x.name}, ${x.sub}, ${added.includes(x.code) ? "from" : "to"} side by side`}>{added.includes(x.code) ? "Added" : "Add"}</button>}</span>
      </li>);
  };
  const head = (first: string) => {
    const on = (k: RankKey) => (rankBy === k ? "on" : undefined);
    return <div className="msr-arow head" aria-hidden="true"><span className="msr-rk">#</span><span className="msr-nm">{first}</span><span className={on("sc")}>Score</span><span className={on("r1")}>1 year</span><span className={on("r3")}>3 yrs a yr</span><span /></div>;
  };
  const btn = (k: "amc" | "non", t: string, s: string) => (
    <button type="button" className="msr-cmp-btn" aria-pressed={show === k} onClick={() => setFocus(narrow ? k : focus === k ? null : k)}>
      <span><b>{t}</b><small>{s}</small></span><span className="go">{narrow ? (show === k ? "Showing" : "Tap to see") : focus === k ? "Show both" : "Open wide"}</span></button>);
  const amcShort = d.amc.replace(/ Mutual Fund$/i, "");
  const cat = categoryShort(d.category).replace(/ Fund$/i, "");
  const gapLine = (k: "r1" | "r3") => (g && dg && g[k] != null && dg[k] != null ? (dg[k]! - g[k]!) : null);
  const g1 = gapLine("r1"), g3 = gapLine("r3");
  const colA = (
    <div className={"msr-cmp-col" + (wide ? " msr-wide" : "")}>
      <div className="msr-subh msr-colhead"><span>Other plans of this fund</span><span className="msr-badge">Same holdings</span></div>
      {head("Plan")}<ul className="msr-list">{sameR.map((x) => row(x, g ?? null))}</ul>
      {payout.length > 0 && <Dd kind="msr-flat" title={`${payout.length} payout (IDCW) plan${payout.length === 1 ? "" : "s"}`} sum="score only" open={f.idcw}><ul className="msr-list">{payout.map((x) => row({ ...x, rk: null }, null))}</ul></Dd>}
      {g1 != null && g3 != null
        ? <p className="msr-callout">Direct is {g1 >= 0 ? "ahead" : "behind"} by <b>{nf(Math.abs(g1), 2)} points over 1 year</b> and {g3 >= 0 ? "ahead" : "behind"} by <b>{nf(Math.abs(g3), 2)} points a year over 3 years</b>. Both plans own the same shares; the gap is mostly the cost.</p>
        : <p className="msr-callout">{same.length < 2 ? "This fund has one plan with a Growth option on file." : "The 1 and 3-year figures of both plans are needed for the gap between them."}</p>}
    </div>);
  const colB = (
    <div className={"msr-cmp-col" + (wide ? " msr-wide" : "")}>
      <div className="msr-subh msr-colhead"><span>Similar {cat} funds</span>{twoPlans && <Seg value={plan} label="Plan" onChange={setPlan} options={[["Regular", "Regular"], ["Direct", "Direct"]]} />}</div>
      {sim.loading ? <div className="msr-skel" style={{ height: 300 }} />
        : funds.length < 2 ? <p className="msr-empty">{sim.failed ? "Funds from other fund houses could not be loaded right now." : `No fund of another fund house is in this category with a ${simPlan} plan.`}</p>
          : <>{head("Fund")}<ul className="msr-list">{otherR.map((x) => row(x, meItem))}</ul>
            <p className="msr-callout">Among these {funds.length}, this fund is {mineRank("r3") ? <b>{ordinal(mineRank("r3")!)} over 3 years</b> : "not ranked over 3 years"} and {mineRank("r1") ? <b>{ordinal(mineRank("r1")!)} over 1 year</b> : "not ranked over 1 year"} ({simPlan} plans). These are the {funds.length - 1} closest in size.</p></>}
      <Link className="msr-link msr-mt12" to={`/funds/${d.code}/similar`}>See all plans and similar funds</Link>
    </div>);
  // side by side: this fund against up to three added rows
  // a fund added under one plan stays in the side by side when the list switches to the other plan
  const both = (["Regular", "Direct"] as const).flatMap((pl) => r.sim[pl].items.slice(0, 5).map((x) => base(x.code, fundShort(x.name), x.plan, x.r1y, x.r3y)));
  const pick = [...same, ...payout, ...funds, ...both].filter((x, i, a) => added.includes(x.code) && a.findIndex((y) => y.code === x.code) === i);
  const planOf = (code: number) => [...r.sim.Regular.items, ...r.sim.Direct.items].find((x) => x.code === code)?.plan ?? simPlan;
  const sbs = [same.find((x) => x.me) ?? meItem, ...added.map((c) => pick.find((x) => x.code === c)!).filter(Boolean)];
  const panel = (t: string, k: "sc" | "r1" | "r3", max: number) => (
    <div><h4 className="msr-asub">{t}</h4>{sbs.map((x) => (
      <div key={x.key} className={"msr-bar" + (x.me ? " me" : "")} tabIndex={0} {...tip(`${x.name}, ${x.sub}`, k === "sc" ? `Mutual Fund Score\t${scTxt(x)}` : `${t}\t${x[k] == null ? "not worked out" : pctS(x[k])}`)}>
        <span className="l"><b>{fam.some((y) => y.code === x.code) ? "This fund" : x.name}</b><small>{fam.some((y) => y.code === x.code) ? x.name : planOf(x.code)}</small></span>
        <span className="t">{x[k] != null && !(k === "sc" && x.locked) && <u className={(x[k] as number) < 0 ? "neg" : ""} style={{ width: `${Math.max(3, (Math.abs(x[k] as number) / max) * 100)}%` }} />}</span>
        <span className="v">{k === "sc" ? (x.locked ? <GoldLock /> : x.sc == null ? <span className="msr-muted">—</span> : <b>{x.sc.toFixed(1)}</b>) : x[k] == null ? <span className="msr-muted">—</span> : <b>{pctS(x[k])}</b>}</span>
      </div>))}</div>);
  return (<>
    <Lead t="Same fund house or another? Compare returns and the Mutual Fund Score." sub="Returns are for Growth options. Direct is compared with Direct, Regular with Regular." />
    <details className="msr-info" open><summary><span className="msr-i" aria-hidden="true">i</span><span className="msr-dt">What are AMC and Non-AMC?</span><span className="msr-chev" aria-hidden="true" /></summary>
      <div className="msr-infob">
        <div><h4>AMC</h4><p>The Asset Management Company is the fund house that runs the fund. Here it is {amcShort}. The AMC list shows the other plans of this same fund: Regular and Direct, Growth and IDCW payout. They own the same shares, so only cost and returns differ.</p></div>
        <div><h4>Non-AMC</h4><p>Funds of the same kind, {cat}, run by other fund houses. They own different shares, so returns and scores can differ more.</p></div>
        <div><h4>How to read the lists</h4><p>Compare Direct with Direct and Regular with Regular. Returns are for Growth options. The Mutual Fund Score describes the past and is out of 100.</p></div>
      </div></details>
    <div className="msr-rankbar"><span>Rank by</span><Seg value={rankBy} label="Rank by" onChange={setBy} options={RANKS} disabled={(k) => k === "sc" && !canScore} />
      {!canScore && <span className="msr-tiny">{locked ? "Ranking by score needs the Gold plan." : "Ranking by score needs the other scores."}</span>}</div>
    <div className={"msr-cmp-wrap" + (focus ? " one" : "")}>
      <div className="msr-cmp-btns">{btn("amc", "AMC", `Same fund house: ${amcShort}, ${fam.filter((x) => x.code !== d.code && x.active).length} other plans`)}{btn("non", "Non-AMC", `Other fund houses: the ${Math.max(0, funds.length - 1)} closest in size`)}</div>
      <div className="msr-cmp-cols">{show === "amc" ? colA : show === "non" ? colB : <>{colA}{colB}</>}</div>
    </div>
    <div className="msr-h2h" id="h2h">
      <div className="msr-h2hhead"><div><h3 className="msr-h3">Side by side</h3><p className="msr-tiny">This fund against up to 3 plans or funds you add.</p></div>
        {added.length > 0 && <span className="msr-chips"><button type="button" className="msr-btn msr-sm" onClick={() => setAdded([])}>Clear</button><Link className="msr-btn msr-sm primary" to={compareUrl([sbs[0].code, ...added].filter((x, i, a) => a.indexOf(x) === i))}>Open full comparison</Link></span>}</div>
      {added.length === 0 ? <p className="msr-empty">Use <b>Add</b> on a plan or fund above. Its score, 1-year and 3-year returns line up here against this fund.</p>
        : <div className="msr-h2hgrid">{panel("Mutual Fund Score, out of 100", "sc", 100)}{panel("1 year", "r1", rmax.r1)}{panel("3 years, a year", "r3", rmax.r3)}</div>}
    </div>
    <p className="msr-tiny msr-mt12">{locked ? `${r.score && !r.score.locked && r.score.final != null ? "Only this fund’s score is filled in here. The other scores" : "The Mutual Fund Scores of these plans and funds"} are part of the Gold plan, so they show the Gold lock; returns are for every visitor.` : "Scores from the latest weekly run; a dash means the fund is not scored."} Returns: AMFI NAVs{d.retDate ? `, as of ${dateIN(d.retDate)}` : ""}. Fund size: AMFI average AUM.</p>
  </>);
}

// ------------------------------------------------------------------------------------------------ 09 Fund facts and data

const Row = ({ k, v, why, sub }: { k: string; v: React.ReactNode; why?: string | null; sub?: string | null }) => (
  <div className="msr-row"><span>{k}</span><span>{v == null || v === "" ? <><span className="msr-muted">—</span><small>{why || "Not on file."}</small></> : <>{v}{sub && <small>{sub}</small>}</>}</span></div>
);
const FAQ: [string, string][] = [
  ["What is IDCW?", "Income Distribution cum Capital Withdrawal: the old “dividend” option. Each payout lowers the NAV."],
  ["Direct or Regular: what differs?", "Same holdings. Regular includes the distributor’s commission, so its yearly expense is higher."],
  ["What is the Mutual Fund Score?", "A 0 to 100 health score in four parts: Performance, Risk, Cost and Quality. It describes the past and is part of the Gold plan."],
  ["What is an exit load?", "A fee taken from the money you withdraw if you redeem before a set time."],
];
export function FactsSec({ r }: { r: Report }) {
  const { d } = r;
  const f = figures(r);
  const F = (k: string) => fact(r.facts, k);
  const aum = F("aum"), bench = F("benchmark"), rom = F("riskometer"), launch = F("launchDate"), mgr = F("managers"), min = F("minInvestment"), tr = F("terRegular"), td = F("terDirect"), ex = F("exitLoad");
  const asOf = (x: { asOf: string | null }) => (x.asOf ? `as of ${dateIN(x.asOf)}` : null);
  const minV = min.v != null && /^\d+(\.\d+)?$/.test(String(min.v)) ? `₹${nf(Number(min.v), 0)}` : (min.v as string | null);
  const dirT = f.terOf("Direct"), regT = f.terOf("Regular");
  const h = d.history;
  const srcLine = (name: string, x: ReturnType<typeof F>) => (x.v != null && x.source ? `${name}: ${x.source}${x.asOf ? `, as of ${dateIN(x.asOf)}` : ""}.` : null);
  return (<>
    <Lead t="Reference details, sources and dates." />
    <div className="msr-g2 stretch">
      <div className="msr-panel"><h3 className="msr-h3">About the fund</h3>
        <Row k="Type" v={`${d.categoryGroup.replace(/ Scheme$/i, " scheme")}, ${d.schemeType.toLowerCase()}`} />
        <Row k="Category" v={<Link to={`/funds?category=${encodeURIComponent(d.category)}`}>{categoryShort(d.category)}</Link>} sub={d.categoryGroup} />
        <Row k="Fund house" v={d.amc} />
        <Row k="Benchmark" v={bench.v as string | null} why={bench.why} sub={asOf(bench)} />
        <Row k="Risk-o-meter" v={rom.v as string | null} why={rom.why} sub={asOf(rom)} />
        <Row k="Launch date" v={typeof launch.v === "string" ? dateIN(launch.v) : null} why={launch.why} sub={launch.source} />
        <Row k="Fund managers" v={Array.isArray(mgr.v) ? mgr.v.join(", ") : (mgr.v as string | null)} why={mgr.why ? "Not in our data yet: " + mgr.why.charAt(0).toLowerCase() + mgr.why.slice(1) : null} />
      </div>
      <div className="msr-panel"><h3 className="msr-h3">Size, cost and codes</h3>
        <Row k="Fund size (average AUM)" v={f.aum != null ? `₹${nf(f.aum, f.aum >= 100 ? 0 : 2)} Cr` : null} why={aum.why} sub={aum.note || asOf(aum)} />
        <Row k="Expense, Regular / Direct" v={regT != null || dirT != null ? `${pctU(regT)} / ${pctU(dirT)}` : null} why={tr.why || td.why} sub={asOf(tr) || asOf(td)} />
        <Row k="Minimum investment" v={minV} why={min.why} sub={min.note ? "as AMFI lists it" : asOf(min)} />
        <Row k="AMFI scheme code" v={String(d.code)} />
        <Row k={d.isin ? "ISIN" : "Reinvestment ISIN"} v={d.isin || d.isinReinvest} why="AMFI's file gives no ISIN for this scheme." />
        {d.isin && d.isinReinvest && <Row k="Reinvestment ISIN" v={d.isinReinvest} />}
      </div>
    </div>
    <Dd title="About the data" sum={h.points ? `${nf(h.points, 0)} daily NAVs` : undefined}>
      <Row k="Daily NAVs held" v={h.points ? nf(h.points, 0) : null} why={h.note || "No NAV history is loaded yet."} />
      <Row k="From" v={h.from ? dateIN(h.from) : null} why="No NAV history is loaded yet." />
      <Row k="To" v={h.to ? dateIN(h.to) : d.navDate ? dateIN(d.navDate) : null} />
      <Row k="Data date" v={(d.navDate || d.dataDate) ? `${dateIN((d.navDate || d.dataDate)!)} (the NAV in use)` : null} />{/* task #542 (M62): the date of the NAV shown, never the file's later date */}
      <Row k="Last updated" v={d.updatedAt ? new Date(d.updatedAt).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }) : null} />
      <p className="msr-small msr-muted msr-mt12">{h.source === "mirror" ? `NAV history: ${h.note || "a mirror of AMFI's data"}. The latest NAV is from AMFI's NAVAll file.` : "NAV history comes from AMFI's official NAV history; the latest NAV from AMFI's NAVAll file."}{h.earlier ? ` ${h.earlier.note}` : ""}</p>
      {!!d.excludedAmcs?.length && <p className="msr-small msr-muted msr-mt12">Fund houses not listed yet: {d.excludedAmcs.join(", ")}.</p>}
    </Dd>
    <Dd title="Sources and dates" sum={[...new Set([r.facts ? "AMFI" : null, r.portfolio ? house(r.portfolio) : null].filter(Boolean))].join(", ") || undefined}>
      <p className="msr-small msr-muted">{[srcLine("Fund size", aum) && `${srcLine("Fund size", aum)}${aum.note ? ` ${aum.note}` : ""}`, srcLine("Expense", tr) || srcLine("Expense", td), srcLine("Benchmark and risk-o-meter", bench) || srcLine("Risk-o-meter", rom),
        srcLine("Exit load", ex), srcLine("Minimum investment", min), srcLine("Launch date", launch),
        r.portfolio ? `Portfolio: ${house(r.portfolio)} monthly disclosure${r.portfolio.asOf ? `, ${dateIN(r.portfolio.asOf)}` : ""}.` : null,
        `NAV and returns: ${d.source}${d.navDate || d.dataDate ? `, data date ${dateIN((d.navDate || d.dataDate)!)} (the NAV in use)` : ""}.`].filter(Boolean).join(" ")}</p>
      {r.facts === null && !r.factsLoading && <p className="msr-small msr-muted msr-mt12">The scheme's AMFI facts could not be loaded right now.</p>}
    </Dd>
    <h3 className="msr-h3 msr-mt">Common questions</h3>
    {FAQ.map(([q, a]) => <Dd key={q} title={q}><p className="msr-small msr-muted">{a}</p></Dd>)}
  </>);
}

// ------------------------------------------------------------------------------------------------ disclaimer

export function Disclaimer({ r }: { r: Report }) {
  const p = r.portfolio;
  return (
    // tasks #593 / #627: the Disclaimer drop-down of every page (it was an open box): the statutory line stays in view in the closed row, the three
    // notes open below, word for word; printing opens it
    <DiscDrop className="msr-disc" tag="h2" lead="Mutual fund investments are subject to market risks; read all scheme-related documents carefully.">
      <div className="msr-dg">
        <div><h3>Market risk</h3><p>Mutual fund investments are subject to market risks. Read all scheme-related documents carefully. Past returns do not guarantee future returns.</p></div>
        <div><h3>Information only</h3><p>This page gives information, not investment advice. The Mutual Fund Score describes a fund’s past NAVs, costs and holdings. It is not a forecast and not a recommendation.</p></div>
        <div><h3>Sources and dates</h3><p>AMFI official NAV files{p ? ` and the ${house(p)} monthly portfolio disclosure, as of ${p.asOf ? dateIN(p.asOf) : "the latest month"}` : ""}.{r.d.dataDate ? ` Data date ${dateIN(r.d.dataDate)}.` : ""} Check the fund house’s own documents before you decide.</p></div>
      </div>
    </DiscDrop>
  );
}
