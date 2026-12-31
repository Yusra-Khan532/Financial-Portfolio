// /fund-score-screener (Gold): every scored fund with the Mutual Fund Score, its four parts and the facts beside them; filters, quick views,
// sorting, CSV, compare tick-boxes, and a category leaderboard tab. Task #656: the filters are the shared filter bar above the table (mf/ScoreBar.tsx). Plans below Gold get the upgrade page and no request is made for any score.
import { FundScoreBadge } from "../components/ScoreBadge";
import { viewAsHeader } from "../lib/adminView";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Gate } from "../components/Gate";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import { apiUrl } from "../lib/api";
import { fmtDate, nf } from "../lib/format";
import { MF_METHOD_URL, MF_SCORE_COMPLIANCE, MF_SCORE_NAME, MF_SCORE_NOTE, scoreText, wordBand, wordPos } from "../lib/mfScore";
import { bandVar } from "../lib/scoreBands";
import { PAGE, PILLARS, csvUrl, paramsToQuery, queryToParams, useFacets, useLeaderboard, useScreener, type ScreenerItem, type SQuery } from "../lib/mfScoreUp";
import { HScroll } from "../components/HScroll";
import { SortMenu } from "../components/screener/PageParts";
import { FundTools } from "../components/filterbar/FundTools";
import { ScoreBar } from "../mf/ScoreBar";
import { useFundFilters } from "../lib/mf";
import { dataChip } from "../lib/fundChip";
import { PageHeader } from "../components/PageHeader";
import { ListHead, ListRow, SortList } from "../components/listpage/ListPage";
import { useMedia } from "../components/header/shared";
import { OwnModelMark } from "../components/OwnModelMark";   // task #542 item 56: beside the Score column's heading (it sat in the old score panel)
import "../styles/fgx.css";
import "../styles/scorescreen.css";
import "../styles/mf.css";
import "../styles/mfup.css";
import { displayName, fundListName } from "../lib/displayName";   // task #624 (MF-28): names from data in capitals, in title case as on /funds
import { planLabel } from "../mf/Bits";
import { Info } from "../components/Info";
import { MF_TIP, partTip } from "../lib/mfTips";
import type { Glossary } from "../lib/api";
import "../styles/scorescreen660s.css";   // task #660 part S: the headings' i, the phone's fewer columns, 44 px sort taps, the Compare reason

/** Task #624 (the Mutual funds QA audit, MF-28): a fund's Direct and Regular plans read as two different rows (the plan under the name, beside the fund
 *  house, as on /funds); an ETF has no plan. */
const planOf = (it: { kind: string; plan: string }): string => (it.kind === "etf" ? "ETF" : planLabel(it.plan));


const POINTS = ["The Mutual Fund Score of every scored fund, with its four parts", "Filters by category, plan, score, each part, cost, size and age", "Category leaderboards, compare and a CSV download"];
const MAX_COMPARE = 4;

export function FundScoreScreenerPage() {
  const { has } = useUI();
  useDocTitle("Mutual Fund Score screener", "Every scored mutual fund with the Mutual Fund Score, its four parts, cost, size and returns. Gold plan.");
  return has("gold") ? <Screener /> : <Upgrade />;
}

function Upgrade() {
  return (
    <div className="wrap mf mfu-page">
      <p className="mf-back"><Link to="/funds">← All mutual fund schemes</Link></p>
      <PageHeader plan="gold" title="Mutual Fund Score screener" art="funds" learn={{ to: MF_METHOD_URL, label: "What the score means" }}
        description={<>Every scored fund's {MF_SCORE_NAME}, with its four parts.</>} meta={MF_SCORE_NOTE}><FundTools /></PageHeader>
      <Gate tier="gold" title="Mutual Fund Score screener" points={POINTS}>
        <section className="card mf-card" aria-label="Example of the fund score screener">
          <p className="faint">Layout only. Example rows with no real fund or figure.</p>
          <div className="tw"><table className="mf-cmp"><thead><tr><th scope="col">Fund</th><th scope="col">Score</th><th scope="col">Performance</th><th scope="col">Risk</th><th scope="col">Cost</th><th scope="col">Quality</th></tr></thead>
            <tbody>{["A", "B", "C"].map((n) => <tr key={n}><th scope="row">Example fund {n}</th><td>—</td><td>—</td><td>—</td><td>—</td><td>—</td></tr>)}</tbody></table></div>
        </section>
      </Gate>
      <p className="faint mf-fine">{MF_SCORE_COMPLIANCE} <Link to={MF_METHOD_URL}>What the score means</Link></p>
    </div>
  );
}

const SORTS: [string, "asc" | "desc", string][] = [["final", "desc", "Score (high to low)"], ["final", "asc", "Score (low to high)"], ["name", "asc", "Fund name (A to Z)"], ["name", "desc", "Fund name (Z to A)"],
  ["perf", "desc", "Performance (high to low)"], ["risk", "desc", "Risk (high to low)"], ["cost", "desc", "Cost (high to low)"], ["quality", "desc", "Quality (high to low)"],
  ["aum", "desc", "AUM (high to low)"], ["age", "desc", "Age (old to young)"], ["ter", "asc", "Expense % (low to high)"], ["r1y", "desc", "1Y return (high to low)"], ["r3y", "desc", "3Y return (high to low)"], ["r5y", "desc", "5Y return (high to low)"]];

/** Task #656 ("New layout, top to bottom", 1. Header card): the fund tools' tabs and the data status chip, here led by the scores' date. */
function scoreChip(runDate: string | null | undefined, navs: string | null): string | null {
  const parts = [runDate ? `Scores of ${fmtDate(runDate)}` : null, navs].filter(Boolean);
  return parts.length ? parts.join(" · ") : null;
}

function Screener() {
  const [sp, setSp] = useSearchParams();
  const nav = useNavigate();
  const q = paramsToQuery(sp);
  const set = (patch: Partial<SQuery>) => setSp(queryToParams({ ...q, page: 1, view: "", ...patch }), { replace: !("page" in patch) });
  const facets = useFacets(true);
  const filt = useFundFilters();
  const list = useScreener(q, q.tab === "table");
  const [picked, setPicked] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const tick = (it: ScreenerItem) => setPicked((p) => (p.includes(it.key) ? p.filter((x) => x !== it.key) : p.length >= MAX_COMPARE ? p : [...p, it.key]));
  const total = list.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE));
  const cats = (facets.data?.categories || []).filter((c) => q.plan === "all" || (c.n[q.plan] ?? 0) > 0);
  const sortBy = (k: string) => set({ sort: k, dir: q.sort === k && q.dir === "desc" ? "asc" : k === "name" || k === "category" ? "asc" : "desc" });
  const compareCodes = picked.map((k) => k.replace("mf:", "")).filter((k) => /^\d+$/.test(k));
  const download = async () => {
    setBusy(true);
    try {
      const r = await fetch(apiUrl(csvUrl(q)), { credentials: "include", headers: viewAsHeader() });
      if (r.ok) { const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = "finlit-fund-scores.csv"; a.click(); URL.revokeObjectURL(a.href); }
    } finally { setBusy(false); }
  };
  const clearAll = () => setSp(new URLSearchParams());
  // task #660 part S (34-i1, 34-i2): a heading may carry the shared i (the same words as the Mutual funds list); 34-ph1: `later` columns wait for
  // "All columns" on a phone (styles/scorescreen660s.css)
  const th = (k: string, label: React.ReactNode, num = true, cls = "", g?: Glossary, later = false) => <th scope="col" className={[num ? "num" : cls, later && !wide ? "scr-later" : ""].filter(Boolean).join(" ") || undefined} aria-sort={q.sort === k ? (q.dir === "asc" ? "ascending" : "descending") : "none"}><span className="mfu-hw"><button className="mf-sort" onClick={() => sortBy(k)}>{label}{q.sort === k && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button>{g && <Info g={g} />}</span></th>;
  const [wide, setWide] = useState(false);
  // the class sits on the cells themselves (not the table), so the pinned header copy, which follows the real header's cells, hides and shows them too
  const lt = wide ? "" : "scr-later";
  const sortVal = `${q.sort}:${q.dir}`;
  const link = (it: ScreenerItem) => (it.kind === "mf" ? `/funds/${it.code}` : `/etfs/${it.symbol}`);
  const runDate = list.data?.runDate ?? facets.data?.runDate;
  // task #660 (F1): the phone's list pattern (components/listpage): title and count, one bar that stays, rows of name and score; the rest under the list
  const phone = useMedia("(max-width: 767px)");
  const tools = <FundTools chip={scoreChip(runDate, dataChip(filt.data))} />;
  const views = (
      <div className="seg" role="tablist" aria-label="View">
        <button role="tab" aria-selected={q.tab === "table"} onClick={() => set({ tab: "table" })}>All funds</button>
        <button role="tab" aria-selected={q.tab === "board"} onClick={() => set({ tab: "board", subs: q.subs.slice(0, 1) })}>Category leaderboard</button>
      </div>);
  return (
    <div className="wrap mf mfu-page scr-wrap">
      {phone ? <ListHead title="Mutual Fund Score screener" about={`Every scored fund's ${MF_SCORE_NAME}, with its four parts. ${MF_SCORE_NOTE}`}
        line={<span role="status" aria-live="polite">{list.data ? `${total.toLocaleString("en-IN")} ${total === 1 ? "fund" : "funds"}` : q.tab === "board" ? "Category leaderboard" : list.isError ? "Could not load the funds" : "Loading the funds"}{runDate ? ` · scores of ${fmtDate(runDate)}` : ""}</span>} /> : <>
      <p className="mf-back"><Link to="/funds">← All mutual fund schemes</Link></p>
      {/* task #656 (layout item 1): the header card carries the fund tools' tabs (All funds · Mutual Fund Score screener · Compare · ETFs · SIP Pulse) and
          the data status chip under them, in place of its three quick links */}
      <PageHeader plan="gold" title="Mutual Fund Score screener" art="funds" learn={{ to: MF_METHOD_URL, label: "What the score means" }}
        stats={[{ icon: "layers", value: facets.data ? cats.length : null, label: "Categories" }, { icon: "calendar", value: runDate ? fmtDate(runDate) : null, label: "Scores worked out" }]}
        description={<>Every scored fund's {MF_SCORE_NAME}, with its four parts.</>} meta={MF_SCORE_NOTE}>
        {tools}
      </PageHeader></>}
      {(!phone || q.tab === "board") && views}
      {q.tab === "board" ? <Board q={q} cats={cats} set={set} /> : (<>
        {/* task #656 ("Filters on top, presets reworked"): the left filter panel, the summary strip's Filters button and the search toolbar became the
            shared filter bar above the table (mf/ScoreBar.tsx): the preset screens as quick screen chips, the score filters in the filter row, the match
            count with the applied filters */}
        <ScoreBar q={q} set={set} setQ={(n) => setSp(queryToParams(n), { replace: true })} facets={facets.data} total={list.data ? total : null} onReset={clearAll}
          list={{ show: list.data ? `Show ${total.toLocaleString("en-IN")} funds` : "Show the funds", sort: <SortList value={sortVal} dir={q.dir} items={SORTS.map(([k, d, l]) => ({ v: `${k}:${d}`, label: l }))} plain
            onPick={(v) => { const [k, d] = v.split(":"); set({ sort: k, dir: d as "asc" | "desc" }); }} /> }} />
        <section className="mfu-main card scr-main scr-full" aria-label="Results">
          <div className="sx-bulk">
            {/* "Table toolbar and table. Sort dropdown on the left" */}
            {!phone && <SortMenu value={sortVal} options={SORTS.map(([k, d, l]) => ({ v: `${k}:${d}`, label: l }))} onPick={(v) => { const [k, d] = v.split(":"); set({ sort: k, dir: d as "asc" | "desc" }); }} />}
            <p className="sr-only" role="status" aria-live="polite">{list.isLoading ? "Loading funds…" : list.isError ? "Could not load the funds." : `${total.toLocaleString("en-IN")} fund${total === 1 ? "" : "s"}`}</p>
            {list.isError && <p className="mf-count">Could not load the funds.</p>}
            <span className="sx-bulkb">
              <button type="button" className="btn sm" disabled={busy || !total} onClick={download}><Icon name="download" /> Download CSV</button>
              {/* task #660 part S (34-g1): a disabled Compare says why, in words beside it, tied to the button */}
              <button type="button" className="btn sm" disabled={compareCodes.length < 2} aria-describedby={compareCodes.length < 2 ? "scr-cmp-why" : undefined} onClick={() => nav(`/funds/compare?ids=${compareCodes.join(",")}`)}>Compare {compareCodes.length || ""} selected</button>
              {compareCodes.length < 2 && <span className="scr-cmp-why" id="scr-cmp-why">{compareCodes.length ? "Tick one more fund to compare" : "Tick two or more funds to compare"}</span>}
              {!phone && <button type="button" className="btn sm scr-cols660" aria-pressed={wide} onClick={() => setWide((w) => !w)}>{wide ? "Fewer columns" : "All columns (8 more)"}</button>}
            </span>
          </div>
            {phone ? <ul className="pl660 lp660-list" aria-label="Funds">{(list.data?.items || []).map((it) => (
              <ListRow key={it.key} to={link(it)} name={fundListName(it.name)} value={it.final != null ? <FundScoreBadge score={it.final} label={it.label} provisional={it.status === "PROVISIONAL"} size="sm" /> : scoreText(it.final)}
                small={[planOf(it), it.categoryLabel, `Expense ${it.ter == null ? "–" : it.ter.toFixed(2) + "%"}`].filter(Boolean).join(" · ")}
                right={<>3Y {it.r3y == null ? "–" : nf(it.r3y, 1) + "%"}</>}
                lead={<label className="lp660-cb"><input type="checkbox" checked={picked.includes(it.key)} disabled={it.kind !== "mf" || (!picked.includes(it.key) && picked.length >= MAX_COMPARE)} onChange={() => tick(it)} aria-label={`Compare ${displayName(it.name)}, ${planOf(it)}`} /></label>} />))}
              {list.data && list.data.items.length === 0 && <li className="pl660-call">No scored fund matches these filters.</li>}</ul>
            : <HScroll className="scr-tw" label="results table"><table data-pin-head className="mf-table mfu-table scr-t sx-t">
              <caption className="sr-only">Funds with their Mutual Fund Score</caption>
              <thead><tr><th scope="col"><span className="sr-only">Compare</span></th><th scope="col" className="sx-n">#</th>{th("name", "Fund", false, "fp-l")}{th("final", <>Score<OwnModelMark /></>, true, "", MF_TIP.score)}{th("perf", "Performance", true, "", partTip("performance"))}{th("risk", "Risk", true, "", partTip("risk"))}{th("cost", "Cost", true, "", partTip("cost"))}{th("quality", "Quality", true, "", partTip("quality"))}{th("category", "Category", false, "", undefined, true)}{th("plan", "Plan", false, "", MF_TIP.plan, true)}{th("aum", "AUM ₹ Cr", true, "", MF_TIP.aum, true)}{th("age", "Age", true, "", MF_TIP.age, true)}{th("ter", "Expense %", true, "", undefined, true)}{th("r1y", "1Y %", true, "", undefined, true)}{th("r3y", "3Y %", true, "", undefined, true)}{th("r5y", "5Y %", true, "", undefined, true)}<th scope="col"><span className="sr-only">Open</span></th></tr></thead>
              <tbody>{(list.data?.items || []).map((it, i) => (
                <tr key={it.key} className={picked.includes(it.key) ? "sx-sel" : ""}>
                  <td><input type="checkbox" checked={picked.includes(it.key)} disabled={it.kind !== "mf" || (!picked.includes(it.key) && picked.length >= MAX_COMPARE)} onChange={() => tick(it)} aria-label={`Compare ${displayName(it.name)}, ${planOf(it)}`} /></td>
                  <td className="sx-n">{(q.page - 1) * PAGE + i + 1}</td>
                  <th scope="row" className="mf-name stick fp-l"><Link to={link(it)} title={displayName(it.name)}>{fundListName(it.name)}</Link><small>{[it.amc?.replace(/\s*mutual fund\s*$/i, ""), planOf(it)].filter(Boolean).join(" · ")}</small></th>
                  <td className="num">{it.final != null ? <FundScoreBadge score={it.final} label={it.label} provisional={it.status === "PROVISIONAL"} size="sm" /> : <b className="mfs-pv b-na">{scoreText(it.final)}</b>}</td>
                  {PILLARS.map(([k]) => <td className="num" key={k}><b className={"mfs-pv b-" + wordBand(it.pillars[k])}>{it.pillars[k] || "—"}</b></td>)}
                  <td className={lt || undefined}>{it.categoryLabel}</td><td className={lt || undefined}>{it.plan}</td>
                  <td className={"num" + (lt ? " " + lt : "")}>{it.aumCr == null ? "—" : nf(it.aumCr, 0)}</td><td className={"num" + (lt ? " " + lt : "")}>{it.ageYears == null ? "—" : it.ageYears.toFixed(1)}</td><td className={"num" + (lt ? " " + lt : "")}>{it.ter == null ? "—" : it.ter.toFixed(2)}</td>
                  <td className={"num" + (lt ? " " + lt : "")}>{it.r1y == null ? "—" : nf(it.r1y, 1)}</td><td className={"num" + (lt ? " " + lt : "")}>{it.r3y == null ? "—" : nf(it.r3y, 1)}</td><td className={"num" + (lt ? " " + lt : "")}>{it.r5y == null ? "—" : nf(it.r5y, 1)}</td>
                  <td className="fgx-go"><Link to={link(it)} aria-label={`Open ${it.name}`} tabIndex={-1}><Icon name="chevronRight" size={16} /></Link></td>
                </tr>))}
                {list.data && list.data.items.length === 0 && <tr><td colSpan={17} className="faint">No scored fund matches these filters.</td></tr>}
              </tbody></table></HScroll>}
            {pages > 1 && <nav className="mfu-pages" aria-label="Pages"><button className="btn sm" disabled={q.page <= 1} onClick={() => set({ page: q.page - 1 })}>Previous</button><span>Page {q.page} of {pages}</span><button className="btn sm" disabled={q.page >= pages} onClick={() => set({ page: q.page + 1 })}>Next</button></nav>}
            <p className="faint mf-fine">Blank cells are figures the fund house has not reported. {MF_SCORE_COMPLIANCE}</p>
          </section>
          {phone && <div className="lp660-after">{views}<div className="card lp660-which"><h2>More fund tools</h2>{tools}<Link className="sp-link" to={MF_METHOD_URL}>What the score means →</Link></div></div>}</>)}
    </div>
  );
}


function Board({ q, cats, set }: { q: SQuery; cats: { sub: string; label: string; n: Record<string, number> }[]; set: (p: Partial<SQuery>) => void }) {
  const sub = q.subs[0] || cats[0]?.sub || "";
  const plan = q.plan === "all" ? "Direct" : q.plan;
  const b = useLeaderboard(sub, plan, true);
  const d = b.data;
  return (
    <section className="card mf-card mfu-board" aria-label="Category leaderboard">
      <div className="mfu-bar">
        <label className="mfu-f">Category<select value={sub} onChange={(e) => set({ subs: [e.target.value] })}>{cats.map((c) => <option key={c.sub} value={c.sub}>{c.label}</option>)}</select></label>
        <label className="mfu-f">Plan<select value={plan} onChange={(e) => set({ plan: e.target.value })}><option>Direct</option><option>Regular</option></select></label>
      </div>
      {b.isLoading ? <div className="skeleton" style={{ height: 220 }} /> : !d || d.locked ? <p className="faint">The leaderboard is not available right now.</p> : (
        <>
          {d.stats && <p className="mfu-stats" data-testid="board-stats">{d.stats.n} scored fund{d.stats.n === 1 ? "" : "s"} in {d.categoryLabel} ({plan} plan). Median score <b>{scoreText(d.stats.median)}</b>, middle half between <b>{scoreText(d.stats.p25)}</b> and <b>{scoreText(d.stats.p75)}</b>, range {scoreText(d.stats.min)} to {scoreText(d.stats.max)}.{d.stats.notRated > 0 ? ` ${d.stats.notRated} more not rated.` : ""}</p>}
          {d.nearIdentical && <p className="mf-note" role="note"><Icon name="info" /><span>{d.nearIdenticalText}</span></p>}
          <ol className="mfu-lb-list">{d.items.map((it, i) => (
            <li key={it.key}>
              <span className="mfu-pos" aria-label={`Ranks ${i + 1} of ${d.items.length} on this score`}>{i + 1}</span>
              <Link to={it.kind === "mf" ? `/funds/${it.code}` : `/etfs/${it.symbol}`} className="mfu-ln">{fundListName(it.name)}</Link>
              <span className="mfu-mini" aria-hidden="true">{PILLARS.map(([k, n]) => <i key={k} title={`${n} ${it.pillars[k] || "Not scored"}`} style={{ height: `${wordPos(it.pillars[k]) ?? 6}%`, background: bandVar(wordBand(it.pillars[k])) }} />)}</span>
              {it.final != null ? <FundScoreBadge score={it.final} label={it.label} size="sm" /> : <b className="mfs-pv b-na">{scoreText(it.final)}</b>}
            </li>))}</ol>
          <p className="faint mf-fine">Order is by this score only: a fund higher in the list ranks higher on this score. {MF_SCORE_COMPLIANCE}</p>
        </>)}
    </section>
  );
}
