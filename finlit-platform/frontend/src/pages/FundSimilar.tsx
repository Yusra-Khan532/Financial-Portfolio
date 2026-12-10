// Task #473: /funds/<code>/similar, "All plans and similar funds": every plan and option of the fund (Same AMC) and every comparable fund of other houses
// (Different AMC; the same rule as the five rows on the fund's page, lib/mfSimilar.ts), every plan and option, with filters (AMC, Same or Different AMC,
// plan, option, name) and sorting. The filters and the order live in the page address, so a view can be shared. Information only: no ranking words.
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { useDocTitle } from "../lib/title";
import { aumText, noReturnsText, useFundDetail } from "../lib/mf";
import { basisText, bySize, noPeersText, useSimilar, type SimItem } from "../lib/mfSimilar";
import { Fig, Foot } from "../mf/Bits";
import { CompareBtn, DateCell, FundCell, NavCell } from "../mf/SimilarFunds";
import { dateIN } from "../lib/format";
import "../styles/mf.css";
import "../styles/task473.css";

type SortKey = "" | "name" | "amc" | "nav" | "aum" | "r1y" | "r3y";
const SORTS: { k: SortKey; label: string }[] = [
  { k: "", label: "Closest in size (this fund first)" }, { k: "name", label: "Fund name, A to Z" }, { k: "amc", label: "AMC, A to Z" },
  { k: "aum", label: "Fund size, largest first" }, { k: "nav", label: "NAV, highest first" }, { k: "r1y", label: "1 year return, highest first" }, { k: "r3y", label: "3 years a year, highest first" },
];
const SORT_SET = new Set(SORTS.map((s) => s.k));
const STEP = 100;

const retWhy = (f: SimItem, years: 1 | 3) => noReturnsText(f.noReturns) || (f.optionClass !== "Growth" ? noReturnsText("idcw") : `No ${years}-year figure on file for this scheme: it may be younger than ${years} year${years > 1 ? "s" : ""}, or its history is not loaded yet.`);

/** Filters and order applied to the rows (pure, tested). */
export function viewRows(rows: SimItem[], f: { rel: string; amc: string; plan: string; opt: string; q: string; sort: SortKey; dir: "asc" | "desc" }, size: number | null): SimItem[] {
  const q = f.q.trim().toLowerCase();
  const out = rows.filter((r) => (!f.rel || r.rel === f.rel) && (!f.amc || r.amc === f.amc) && (!f.plan || r.plan === f.plan) && (!f.opt || r.optionClass === f.opt)
    && (!q || `${r.name} ${r.amc}`.toLowerCase().includes(q)));
  if (!f.sort) return out;   // the given order: this fund's plans, the same house's like funds, then the closest in size
  const sign = f.dir === "asc" ? 1 : -1;
  const val = (r: SimItem): string | number | null => f.sort === "name" ? r.name.toLowerCase() : f.sort === "amc" ? r.amc.toLowerCase() : r[f.sort as "nav" | "aum" | "r1y" | "r3y"];
  return [...out].sort((a, b) => {
    const x = val(a), y = val(b);
    if (x == null || y == null) return x == null && y == null ? bySize(size)(a, b) : x == null ? 1 : -1;   // a blank figure after every figure, either way
    return (x < y ? -1 : x > y ? 1 : 0) * sign || a.name.localeCompare(b.name) || a.code - b.code;
  });
}

export function FundSimilarPage() {
  const { id = "" } = useParams();
  const code = /^\d{1,7}$/.test(id) ? Number(id) : 0;
  const { data: d, isLoading, error } = useFundDetail(code);
  const s = useSimilar(d, "all");
  const [sp, setSp] = useSearchParams();
  const [shown, setShown] = useState(STEP);
  useDocTitle(d ? `All plans and similar funds: ${d.name}` : "All plans and similar funds", d ? `Every plan and option of ${d.name} and comparable funds of other fund houses, with NAVs. Information only.` : undefined);

  const sortRaw = sp.get("sort") || "";
  const f = { rel: ["same", "different"].includes(sp.get("rel") || "") ? sp.get("rel")! : "", amc: sp.get("amc") || "", plan: sp.get("plan") || "", opt: sp.get("option") || "", q: sp.get("q") || "",
    sort: (SORT_SET.has(sortRaw as SortKey) ? sortRaw : "") as SortKey, dir: (sp.get("dir") === "asc" ? "asc" : sp.get("dir") === "desc" ? "desc" : ["name", "amc"].includes(sortRaw) ? "asc" : "desc") as "asc" | "desc" };
  const set = (k: string, v: string) => { const n = new URLSearchParams(sp); if (v) n.set(k, v); else n.delete(k); if (k === "sort") n.delete("dir"); setSp(n, { replace: true }); setShown(STEP); };
  const all = useMemo(() => (s.data ? [...s.data.same, ...s.data.diff] : []), [s.data]);
  const rows = useMemo(() => viewRows(all, f, s.data?.basis.size ?? null), [all, f.rel, f.amc, f.plan, f.opt, f.q, f.sort, f.dir, s.data]);   // eslint-disable-line react-hooks/exhaustive-deps
  const amcs = useMemo(() => [...new Set(all.map((r) => r.amc))].sort((a, b) => (a === d?.amc ? -1 : b === d?.amc ? 1 : a.localeCompare(b))), [all, d?.amc]);
  const plans = useMemo(() => [...new Set(all.map((r) => r.plan))].sort(), [all]);
  const opts = useMemo(() => [...new Set(all.map((r) => r.optionClass))].sort(), [all]);

  if (!code || (error && (error as { status?: number }).status === 404)) return <div className="wrap state" role="alert"><h2>We could not find this scheme</h2><p>No mutual fund scheme has the code “{id}”.</p><Link className="btn primary" to="/funds">Search all schemes</Link></div>;
  if (error && !d) return <div className="wrap state" role="alert"><h2>This scheme is unavailable right now</h2><p>Please try again in a moment.</p><Link className="btn" to="/funds">Back to all schemes</Link></div>;
  if (isLoading || !d) return <div className="wrap mf" aria-busy="true"><div className="skeleton" style={{ height: 120, marginTop: 28 }} /><div className="skeleton" style={{ height: 360, marginTop: 16 }} /></div>;

  const sortBtn = (k: SortKey, label: string) => (
    <button type="button" className="fsim-sort" aria-pressed={f.sort === k} onClick={() => { const n = new URLSearchParams(sp); if (f.sort === k) n.set("dir", f.dir === "asc" ? "desc" : "asc"); else { n.set("sort", k); n.delete("dir"); } setSp(n, { replace: true }); }}>
      {label}{f.sort === k && <span aria-hidden="true">{f.dir === "asc" ? "↑" : "↓"}</span>}</button>);
  const filtered = !!(f.rel || f.amc || f.plan || f.opt || f.q);
  return (
    <div className="wrap mf fsim-page">
      <p className="mf-back"><Link to={`/funds/${d.code}`}>← {d.name}</Link></p>
      <header className="mf-head"><div>
        <span className="eyebrow">{d.categoryGroup}</span>
        <h1 className="ui-title">All plans and similar funds</h1>
        <p className="muted">Every plan and option of <b>{d.name}</b> ({d.amc}), and comparable funds from other fund houses, with their latest NAVs.</p>
      </div></header>
      <div className="card mf-card fsim">
        {s.data && <p className="faint mf-fine" style={{ marginTop: 0 }}>{basisText(s.data.basis).replace(" A list to look at", " Every plan and option of those funds is listed here. A list to look at")}</p>}
        <div className="fsim-filters" role="group" aria-label="Filters">
          <label>Fund house<select value={f.rel} onChange={(e) => set("rel", e.target.value)}><option value="">Both</option><option value="same">Same AMC only</option><option value="different">Different AMC only</option></select></label>
          <label>AMC<select value={f.amc} onChange={(e) => set("amc", e.target.value)}><option value="">Every AMC</option>{amcs.map((a) => <option key={a} value={a}>{a}</option>)}</select></label>
          <label>Plan type<select value={f.plan} onChange={(e) => set("plan", e.target.value)}><option value="">Every plan</option>{plans.map((p) => <option key={p} value={p}>{p === "Unspecified" ? "Not stated (ETF)" : p}</option>)}</select></label>
          <label>Option<select value={f.opt} onChange={(e) => set("option", e.target.value)}><option value="">Every option</option>{opts.map((o) => <option key={o} value={o}>{o}</option>)}</select></label>
          <label>Sort by<select value={f.sort} onChange={(e) => set("sort", e.target.value)}>{SORTS.map((o) => <option key={o.k} value={o.k}>{o.label}</option>)}</select></label>
          <label className="fsim-q">Fund name<input type="search" value={f.q} onChange={(e) => set("q", e.target.value)} placeholder="Type part of a name" autoComplete="off" /></label>
          {filtered && <button type="button" className="mf-linkbtn" onClick={() => { setSp(f.sort ? new URLSearchParams({ sort: f.sort }) : new URLSearchParams(), { replace: true }); setShown(STEP); }}>Clear filters</button>}
        </div>
        {s.loading ? <div className="fsim-skel" aria-busy="true" aria-label="Loading the list">{Array.from({ length: 8 }, (_, i) => <div key={i} className="skeleton" />)}</div> : <>
          <p className="fsim-count" role="status">{rows.length.toLocaleString("en-IN")} of {all.length.toLocaleString("en-IN")} plans and options shown
            {s.data && <> · {s.data.same.length} Same AMC, {s.data.diff.length} Different AMC</>}.</p>
          {rows.length > 0 ? (
            <table className="fsim-t">
              <thead><tr>
                <th scope="col">{sortBtn("name", "Fund / plan")}</th><th scope="col">{sortBtn("amc", "AMC")}</th><th scope="col" className="num">{sortBtn("nav", "NAV")}</th><th scope="col" className="num">NAV date</th>
                <th scope="col" className="num">{sortBtn("aum", "Fund size")}</th><th scope="col" className="num">{sortBtn("r1y", "1 year")}</th><th scope="col" className="num">{sortBtn("r3y", "3 years a year")}</th>
                <th scope="col"><span className="sr-only">Compare</span></th></tr></thead>
              <tbody>{rows.slice(0, shown).map((r) => (
                <tr key={r.code} className={r.rel}>
                  <th scope="row"><FundCell f={r} category={d.category} /></th>
                  <td className="fsim-amc"><span className="fsim-k">AMC </span>{r.amc}</td>
                  <td className="num fsim-nav"><span className="fsim-k">NAV </span><NavCell f={r} /></td>
                  <td className="num fsim-date"><span className="fsim-k">NAV date </span><DateCell f={r} /></td>
                  <td className="num fsim-size"><span className="fsim-k">Fund size </span>{r.aum == null ? <span className="mf-na" title="AMFI lists no size for this fund yet" aria-label="No figure. AMFI lists no size for this fund yet">—</span> : <span title={r.aumAsOf ? `All plans together, as of ${dateIN(r.aumAsOf)}` : "All plans together"}>{aumText(r.aum)}</span>}</td>
                  <td className="num fsim-ret"><span className="fsim-k">1 year </span><Fig v={r.r1y} why={r.r1y == null ? retWhy(r, 1) : null} /></td>
                  <td className="num fsim-ret"><span className="fsim-k">3 years a year </span><Fig v={r.r3y} why={r.r3y == null ? retWhy(r, 3) : null} /></td>
                  <td className="fsim-act">{r.code !== d.code && <CompareBtn d={d} f={r} />}</td>
                </tr>))}</tbody>
            </table>) : <p className="muted fsim-empty">{filtered ? "No plan or fund matches these filters. Clear a filter to see more." : s.failed ? "The list could not be loaded right now." : "This fund has no other plan or option on file, and no comparable fund was found."}</p>}
          {rows.length > shown && <p><button type="button" className="btn" onClick={() => setShown(shown + STEP)}>Show {Math.min(STEP, rows.length - shown)} more</button></p>}
          {s.data && !s.failed && s.data.diff.length === 0 && <p className="faint fsim-note">{noPeersText(s.data.basis)}</p>}
          {s.failed && <p className="faint fsim-note">Funds from other fund houses could not be loaded right now. <button type="button" className="mf-linkbtn" onClick={s.retry}>Try again</button></p>}
          {s.data?.truncated && <p className="faint fsim-note">This category is very large: the list holds its largest funds only. Use the Mutual funds list for every scheme.</p>}
          <p className="faint mf-fine">Returns are NAV to NAV for Growth options (1 year: total change; 3 years: a yearly rate). Fund size is AMFI's figure for all plans of a fund together. Compare Direct with Direct and Regular with Regular.</p>
        </>}
      </div>
      <Foot facts={d} nav={d?.navDate} fold />   {/* tasks #593 / #627: the Disclaimer drop-down, as on every page */}
    </div>
  );
}
