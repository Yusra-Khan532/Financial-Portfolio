// Task #635 (team, 10 Dec 2026): "The other N holdings" of section 06 as the team's "FinLit holdings list redesign" PDF draws it: a search, one panel
// with a bar of each type's share and a button per type, Indian shares in cards by sector, the three small types in cards side by side and debt as a
// table of issuers with their papers' maturity dates (those already past struck through). Every count and total comes from lib/mfOtherHoldings.
// Each name and date keeps the report's one tip (share of the fund, value, size rank). Describe, never advise.
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { dateIN, nf } from "../../lib/format";
import { KIND_NAME, type HRow, type Kind } from "../../lib/mfReport";
import { longDate, nameMatches, OH_KIND_NAME, otherHoldings, shortDate, todayIndia, type OhIssuer, type OhPaper } from "../../lib/mfOtherHoldings";
import { tip } from "./ui";
import { useIsPhone } from "../../components/PhoneFold";
import "../../styles/mfOtherHoldings635.css";

/** The tip of one holding: its share of the fund, industry or type, value and size rank. */
export const holdTip = (h: HRow, count: number, ...extra: (string | null)[]) => tip(h.name, `Share of the fund\t${nf(h.pct, 2)}%`,
  h.industry ? `Industry\t${h.industry}` : `Type\t${KIND_NAME[h.kind]}`, ...extra, h.valueLakh != null ? `Value\t₹${nf(h.valueLakh, 2)} lakh` : null,
  h.kind === "cash" ? "Cash line\tnot counted among the holdings" : `Size rank\t${h.rank} of ${count}`, h.raw && h.raw !== h.name ? `As published: ${h.raw}` : null);

const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
/** "The other 52 holdings and 3 cash lines": a cash line is not a holding (27 Dec 2026, the coordinator's ruling), so it is counted on its own. */
export const otherHead = (n: number, cash: number) => `The other ${plural(n, "holding")}${cash ? ` and ${plural(cash, "cash line")}` : ""}`;

function Name({ h, count }: { h: HRow; count: number }) {
  return (<li {...holdTip(h, count)} tabIndex={h.symbol ? undefined : 0}>
    {h.symbol ? <Link to={`/stocks/${encodeURIComponent(h.symbol)}`}>{h.name}</Link> : <span>{h.name}</span>}</li>);
}

function Dates({ x, count, asOf }: { x: OhIssuer; count: number; asOf: string | null }) {
  const one = (p: OhPaper) => (
    <li key={p.row.i} className={p.matured ? "is-past" : undefined} tabIndex={0}
      {...holdTip(p.row, count, p.maturity ? `${p.matured ? "Matured" : "Matures"}\t${longDate(p.maturity)}` : "Maturity\tnot in the disclosure's line",
        p.matured && asOf ? `The disclosure is of ${dateIN(asOf)}` : null)}>
      {p.maturity ? shortDate(p.maturity) : "date not given"}{p.matured && <span className="msr-oh-sr"> (already matured)</span>}</li>);
  return <ul className="msr-oh-dates">{x.papers.map(one)}</ul>;
}

export function OtherHoldings({ rest, count, asOf }: { rest: HRow[]; count: number; asOf: string | null }) {
  const today = todayIndia();
  const all = useMemo(() => otherHoldings(rest, today), [rest, today]);
  const [show, setShow] = useState<"all" | Kind>("all");
  const [q, setQ] = useState("");
  const query = q.trim();
  const keep = (rows: HRow[]) => rows.filter((r) => nameMatches(r, query));
  const sectors = all.india.map((s) => ({ ...s, rows: keep(s.rows) })).filter((s) => s.rows.length);
  const small = (["abroad", "other", "cash"] as const).map((k) => ({ k, rows: keep(all[k]) })).filter((x) => x.rows.length && (show === "all" || show === x.k));
  const debt = all.debt.rows.filter((x) => !query || x.papers.some((p) => nameMatches(p.row, query, x.issuer)));
  const on = (k: Kind) => show === "all" || show === k;
  const nIndia = sectors.reduce((a, s) => a + s.rows.length, 0), nDebt = debt.reduce((a, x) => a + x.papers.length, 0);
  const found = (on("india") ? nIndia : 0) + small.reduce((a, x) => a + x.rows.length, 0) + (on("debt") ? nDebt : 0);
  const pos = all.kinds.reduce((a, k) => a + Math.max(0, k.pct), 0) || 1;
  const dot = (k: Kind) => <span className={"msr-dot k-" + k} aria-hidden="true" />;
  const head = (k: Kind, sub: string) => <h4 className="msr-oh-gh">{dot(k)}{OH_KIND_NAME[k]}<span>{sub}</span></h4>;
  const matured = debt.reduce((a, x) => a + x.papers.filter((p) => p.matured).length, 0);
  const debtIssuers = new Set(debt.map((x) => x.issuer)).size;
  // task #660 part S (31-4: on a phone the page was 17,718 px, 6,999 of them this section, 3,824 of those the Indian-share cards and the debt
  // table): on a phone the two long groups start folded under their heading, with a button to open each; a type button or a search opens them
  const phone = useIsPhone();
  const [unfold, setUnfold] = useState<Kind[]>([]);
  const foldable = phone && show === "all" && !query;
  const folded = (k: Kind) => foldable && !unfold.includes(k);
  const more = (k: Kind, what: string) => foldable && <button type="button" className="msr-btn msr-sm msr-oh-more" aria-expanded={!folded(k)}
    onClick={() => setUnfold((u) => (u.includes(k) ? u.filter((x) => x !== k) : [...u, k]))}>{folded(k) ? `Show all ${what}` : "Show fewer"}</button>;

  return (<div className="msr-oh">
    <div className="msr-oh-top">
      <div><h3 className="msr-h3">{otherHead(all.n - all.cash.length, all.cash.length)}</h3>
        <p className="msr-oh-sub">Together {nf(all.pct, 2)}% of the fund · grouped by type, largest first inside each group</p></div>
      <label className="msr-oh-q"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" strokeWidth="2" /><path d="m20 20-4-4" stroke="currentColor" strokeWidth="2" strokeLinecap="round" /></svg>
        <span className="msr-oh-sr">Search {otherHead(all.n - all.cash.length, all.cash.length).replace(/^The/, "the")} by name</span>
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search a name, e.g. Kotak" autoComplete="off" spellCheck={false} /></label>
    </div>
    <div className="msr-oh-panel">
      <div className="msr-oh-bar" role="img" aria-label={`Share of the fund by type: ${all.kinds.map((k) => `${OH_KIND_NAME[k.kind]} ${nf(k.pct, 2)}%`).join(", ")}`}>
        {all.kinds.filter((k) => k.pct > 0).map((k) => <i key={k.kind} className={"k-" + k.kind} style={{ flexGrow: k.pct / pos }}
          {...tip(OH_KIND_NAME[k.kind], `Share of the fund\t${nf(k.pct, 2)}%`, `Holdings\t${k.n}`)} />)}
      </div>
      <div className="msr-oh-chips" role="group" aria-label="Show one type">
        <button type="button" aria-pressed={show === "all"} onClick={() => setShow("all")}>All {all.n}</button>
        {all.kinds.map((k) => <button key={k.kind} type="button" aria-pressed={show === k.kind} onClick={() => setShow(show === k.kind ? "all" : k.kind)}>
          {dot(k.kind)}{OH_KIND_NAME[k.kind]}<b>{k.n}</b></button>)}
      </div>
    </div>
    <p className="msr-oh-sr" role="status">{query ? `${plural(found, "holding")} with “${query}” in the name` : `${plural(found, "holding")} shown`}</p>
    {query && !found && <p className="msr-empty">No holding {show === "all" ? `among these ${all.n}` : `in ${OH_KIND_NAME[show]}`} has “{query}” in its name.</p>}

    {on("india") && sectors.length > 0 && <section className="msr-oh-grp" aria-label={OH_KIND_NAME.india}>
      {head("india", `${nIndia} · by sector`)}
      {more("india", plural(nIndia, "Indian share"))}
      {!folded("india") && <div className="msr-oh-cards">{sectors.map((s) => (
        <div key={s.name} className="msr-oh-card">
          <h5 {...tip(s.name, `Share of the fund\t${nf(s.pct, 2)}%`, `Holdings\t${s.rows.length}`)}><span>{s.name}</span><span>{s.rows.length}</span></h5>
          <ul>{s.rows.map((h) => <Name key={h.i} h={h} count={count} />)}</ul></div>))}</div>}
    </section>}

    {small.length > 0 && <div className="msr-oh-three">{small.map(({ k, rows }) => (
      <section key={k} className="msr-oh-card" aria-label={OH_KIND_NAME[k]}>{head(k, String(rows.length))}
        <ul>{rows.map((h) => <Name key={h.i} h={h} count={count} />)}</ul></section>))}</div>}

    {on("debt") && debt.length > 0 && <section className="msr-oh-grp" aria-label={OH_KIND_NAME.debt}>
      {head("debt", `${plural(nDebt, "paper")} from ${plural(debtIssuers, "issuer")}${matured ? " · dimmed dates have already matured" : ""}`)}
      {more("debt", plural(nDebt, "debt paper"))}
      {!folded("debt") && <div className="msr-oh-tw"><table data-pin-head className="msr-oh-debt">
        <thead><tr><th scope="col">Issuer</th><th scope="col">Kind</th><th scope="col">Papers</th><th scope="col">Matures</th></tr></thead>
        <tbody>{debt.map((x) => (<tr key={x.issuer + x.kind}>
          <th scope="row" {...tip(x.issuer, `Share of the fund\t${nf(x.pct, 2)}%`, `Papers\t${x.papers.length}`, `Kind\t${x.kind}`)}>{x.issuer}</th>
          <td className="msr-oh-kind">{x.kind}</td><td className="msr-oh-n">{x.papers.length}<span className="msr-oh-sr"> {x.papers.length === 1 ? "paper" : "papers"}</span></td>
          <td><Dates x={x} count={count} asOf={asOf} /></td></tr>))}</tbody>
      </table></div>}
    </section>}
  </div>);
}
