// All my investments, tabs 2-4 (task #137, README "Tab 2: Equity", "Tab 3: Mutual funds", "Tab 4: ETFs"): each kind sums up its own portfolio page, from the
// same answer as All together, and ends with a link to that page. Every figure comes from the server; the words here only describe them. Descriptive only.
// Task #391 PR B (developer file 35, the other views): the page-wide words ("moves 0.91×", the range words by the server's key, "Mutual Fund Score"),
// company names first with the code under them (lib/holdingName holdingShort), "A, B and C" lists (andList), a holding without a quantity said as such
// (it weighs 0 in the split: fault 1), each kind's swing window said (fault 12), and one section at a time when the page gives a step (StepCtx, as the
// MF and ETF pages); without a step every section shows, as before. No other redesign.
import { useContext, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { HScroll } from "../components/HScroll";
import { nf } from "../lib/format";
import { SCORE_NAME, betaWindowTxt, chg, pctOf, rupees, type AllInvestments, type Kind } from "../lib/myInvest";
import { GoLink, Notes, ScoreWord, SecHead, ShowAll, Stack, type Note } from "./parts";
import { isBseCode } from "../lib/companyLabel";
import { holdingShort } from "../lib/holdingName";
import { andList, betaRangeWord, times } from "../portfolio/shared";
import { Step, StepCtx, type StepDef } from "../portfolio/pack/EqSteps385";
import { KeyFiguresSection } from "./KeyFigures277";
import { SortBar, SortHead, sortedCol, useTableSort, type Col } from "./sort438";
import { afterDot, capFirst } from "../lib/dots";

/** Task #391 PR B: the optional fields PR B's server adds (the page works with or without them). */
type Opt391 = { bandKey?: string | null; noQuantity?: boolean };
type KindRisk391 = { swingWindow?: { grain: string; years: number; label: string } | null; bandKey?: string | null };
/** A company's name first ("Bank of Maharashtra"), its code under it ("MAHABANK"; "BSE 526433" for a BSE-only company). */
export const coName = (x: { symbol?: string | null; name?: string | null }) => holdingShort(x.name, x.symbol ?? "") || x.symbol || "";
export const coCode = (x: { symbol?: string | null; name?: string | null }) => (!x.symbol ? null : isBseCode(x.symbol) ? `BSE ${x.symbol}` : x.symbol);
/** "moves 0.91×" (the page-wide word for a beta); a dash without one. */
export const movesTxt = (b: number | null | undefined) => (b == null ? "—" : `moves ${times(b)}`);
/** The range word from the server's key (task #391), else from its stored word (old answers: "Defensive" reads "Less sensitive"). */
export const rangeWord = (key: string | null | undefined, word: string | null | undefined) => (key ? betaRangeWord(key, word ?? "") : word === "Less sensitive" ? "Much less sensitive" : betaRangeWord(null, word ?? ""));
const KIND_PLURAL: Record<Kind, string> = { shares: "shares", funds: "funds", etfs: "ETFs" };
const NO_QTY = "No quantity";
const NO_QTY_TIP = "No quantity yet, so it is not in the money split; it is still listed here.";
/** " 12 of 13 counted in the money split; 1 share has no quantity yet and is still listed." (task #391, fault 1: say how many are counted); empty when
 *  every one is counted. */
export const noQtyLine = (n: number, of: number, noun: string, what = "quantity") =>
  !n ? "" : ` ${of - n} of ${of} counted in the money split; ${n === 1 ? `1 ${noun} has` : `${n} ${noun}s have`} no ${what} yet and ${n === 1 ? "is" : "are"} still listed.`;
const ofCell = (x: { of: number }, noQty: boolean) => (noQty ? <span className="mi-muted" title={NO_QTY_TIP}>{NO_QTY}</span> : pctOf(x.of, 2));

export const EQ_SECTIONS = [{ id: "mi-eq-list", label: "Your shares" }, { id: "mi-eq-spread", label: "Spread" }, { id: "mi-eq-risk", label: "Risk" }, { id: "mi-eq-also", label: "Also in funds and ETFs" }];
export const MF_SECTIONS = [{ id: "mi-mf-list", label: "Your funds" }, { id: "mi-mf-inside", label: "Inside" }, { id: "mi-mf-risk", label: "Risk" }];
export const ETF_SECTIONS = [{ id: "mi-etf-list", label: "Your ETFs" }, { id: "mi-etf-inside", label: "Inside" }, { id: "mi-etf-risk", label: "Risk" }];
/** Task #391 PR B: each tab's steps for step mode (one section at a time). Step 1 holds the list and Key figures (mi-kf); each later step one section.
 *  The page wraps a tab in <StepCtx.Provider value={{ step, firstStep: XX_STEPS[0].id }}>; "all" shows every section. */
/** A section of a tab in step mode: only when the page gives a step (a StepCtx provider with its firstStep, and eq385.css for the phone folds); without one
 *  every section shows open, exactly as before (the shared Step would fold every section on a phone, since no first step is named). */
function KStep({ id, title, line, children }: { id: string; title: string; line: string; children: ReactNode }) {
  const { firstStep } = useContext(StepCtx);
  return firstStep ? <Step id={id} title={title} line={line}>{children}</Step> : <>{children}</>;
}
const stepsOf = (secs: { id: string; label: string }[]): StepDef[] => secs.map((s, i) => ({ id: s.id, label: s.label, secs: i === 0 ? [s.id, "mi-kf"] : [s.id] }));
export const EQ_STEPS = stepsOf(EQ_SECTIONS), MF_STEPS = stepsOf(MF_SECTIONS), ETF_STEPS = stepsOf(ETF_SECTIONS);
/** Task #391 PR A: a link to a section asks the page to open the step that holds it (one section at a time), then go to it; with no page listening it scrolls. */
const go = (id: string) => { const e = new CustomEvent("mi-open", { detail: id, cancelable: true }); if (window.dispatchEvent(e)) document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" }); };
const TOP = 10;
const tone = (v: number | null | undefined) => (v == null ? "" : v > 0 ? "mi-up" : v < 0 ? "mi-down" : "");
const MIX_CLS: Record<string, string> = { indian: "m-in", abroad: "m-ab", gold: "m-au", debt: "m-dc", other: "m-ot", notLoaded: "m-nl" };

/** A kind's risk block: beta and its band word, swing and worst fall against the Nifty 500, and the kind's part of all market risk. */
function KindRisk({ d, kind, id, n, extra }: { d: AllInvestments; kind: Kind; id: string; n: number; extra?: React.ReactNode }) {
  const x = d.risk.kinds[kind] as (AllInvestments["risk"]["kinds"][Kind] & KindRisk391) | undefined, p = d.risk.parts.find((q) => q.kind === kind) as (AllInvestments["risk"]["parts"][number] & Opt391) | undefined, b = d.risk.bench;
  const name = { shares: "your shares", funds: "your funds", etfs: "your ETFs" }[kind];
  const word = rangeWord(p?.bandKey ?? x?.bandKey, p?.band);
  // task #391 (fault 12): the window each figure is worked out over, from the server when it sends it (shares weekly over 2 years, funds and ETFs daily over 3)
  const win = x?.swingWindow?.label ?? (kind === "shares" ? `weekly prices${x?.years ? `, ${x.years} years` : ""}` : "daily NAVs and prices, 3 years");
  const missing = d.missing ?? [];
  return (
    <section className="sp-sec mi-step">
      <SecHead id={id} n={n} title={`How risky ${name} are`} line={`How much they move with the Nifty 500: weekly, past year${kind === "shares" ? "" : ", as on the portfolio page"}. Swing and worst fall: ${win}${kind === "shares" ? ", beside the Nifty 500 over the same weeks" : ""}.`}
        info={[`How ${name} have moved with the market: how much they move with the Nifty 500, the yearly swing and the worst fall from a high.`, "Above 1.00× moved more than the Nifty 500, below 1.00× less. Past moves only."]} />
      <div className="mi-three">
        <article className="mi-hc"><p className="mi-cap">Moves with the Nifty 500</p><p className="mi-hv"><b>{x?.beta == null ? "—" : times(x.beta)}</b>{word ? <span className="mi-chip">{word}</span> : null}</p><p className="mi-small">{x?.beta == null ? x?.why ?? "No figure yet." : <>{name[0].toUpperCase() + name.slice(1)} move {times(x.beta)} as much as the Nifty 500 ({betaWindowTxt(x.betaWindow).replace(/^vs Nifty 500 · /, "")}). {kind === "shares" ? "Against the Nifty 500, like the fund and ETF pages; the Equity portfolio's Risk analytics measures each share against the Nifty 50 and its own size index, so its figures differ." : `The same figure as the ${kind === "funds" ? "MF" : "ETF"} portfolio page.`}{x.cover != null && x.cover < 100 ? ` (${pctOf(x.cover, 0)} of them have a year of prices)` : ""}</>}</p></article>
        <article className="mi-hc"><p className="mi-cap">Swing a year</p><p className="mi-hv"><b>{pctOf(x?.swing)}</b></p><p className="mi-small">{kind === "shares" ? `Nifty 500, same weeks: ${pctOf(x?.benchSwing)}` : `Nifty 500, daily over three years: ${pctOf(b?.swing)}`}. Worst fall from a high: <b className="mi-down">{pctOf(x?.worstFall)}</b>{kind === "shares" ? ` (Nifty 500 ${pctOf(x?.benchWorstFall)})` : ` (Nifty 500 ${pctOf(b?.worstFall)})`}.</p></article>
        <article className="mi-hc"><p className="mi-cap">Part of all market risk</p><p className="mi-hv"><b className={p?.red ? "mi-down" : ""}>{pctOf(p?.riskShare)}</b></p><p className="mi-small">On {pctOf(p?.money)} of the money{d.byValue || !missing.length ? "" : ` (your ${andList(missing.map((k) => KIND_PLURAL[k]))} have no quantities yet, so ${missing.length === 1 ? "it counts" : "each counts"} an equal part)`}.</p></article>
      </div>
      {extra}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ Equity
export function EquityTab({ d }: { d: AllInvestments }) {
  const [all, setAll] = useState(false);
  const s = d.shares, model = SCORE_NAME, scored = d.plan === "gold", peers = d.cards.shares.peers ?? {};
  const byMacro = Object.entries(s.reduce<Record<string, number>>((a, x) => { a[x.macro] = (a[x.macro] ?? 0) + 1; return a; }, {})).sort((a, b) => b[1] - a[1]);
  const also = s.filter((x) => x.alsoIn);
  const risky = [...s].filter((x) => x.beta != null).sort((a, b) => (b.beta! * b.of) - (a.beta! * a.of)).slice(0, 5);
  const noQty = (x: { qty: number | null; price: number | null }) => d.cards.shares.valued && !((x.qty ?? 0) > 0 && (x.price ?? 0) > 0);
  // task #438: each heading sorts the whole list, then "Show all" decides how many show
  type Sh = AllInvestments["shares"][number];
  const sort = useTableSort<Sh>("mi-eq-shares", [
    { key: "share", label: "Share", text: "Share", type: "text", get: (x) => coName(x) },
    { key: "macro", label: "Macro sector", text: "Macro sector", type: "text", get: (x) => x.macro },
    { key: "size", label: "Size", text: "Size", type: "size", get: (x) => x.size },
    ...(scored ? [{ key: "prism", label: model, text: model, type: "prism", get: (x) => x.score } as Col<Sh>] : []),
    { key: "peer", label: "Against peers", text: "Against peers", type: "peer", get: (x) => x.peer },
    { key: "1d", label: "1 day", text: "1 day", type: "num", r: true, get: (x) => x.chg1d },
    { key: "1y", label: "1 year", text: "1 year", type: "num", r: true, get: (x) => x.chg1y },
    ...(d.byValue ? [{ key: "value", label: "Value", text: "Value", type: "num", r: true, get: (x) => x.value } as Col<Sh>] : []),
    { key: "of", label: "Of everything", text: "Of everything", type: "num", r: true, get: (x) => (noQty(x) ? null : x.of) },
  ]);
  const sorted = sort.sort(s), shown = all ? sorted : sorted.slice(0, TOP);
  const alsoSort = useTableSort<Sh>("mi-eq-also", [
    { key: "share", label: "Share", text: "Share", type: "text", get: (x) => coName(x) },
    { key: "direct", label: "Direct", text: "Direct", type: "num", r: true, get: (x) => (noQty(x) ? null : x.of) },
    { key: "funds", label: "Through funds", text: "Through funds", type: "num", r: true, get: (x) => x.alsoIn?.funds || null },
    { key: "etfs", label: "Through ETFs", text: "Through ETFs", type: "num", r: true, get: (x) => x.alsoIn?.etfs || null },
    { key: "all", label: "All together", text: "All together", type: "num", r: true, get: (x) => x.alsoIn?.all },
    { key: "by", label: "Held by", text: "Held by", type: "text", get: (x) => x.alsoIn?.via[0] },
  ]);
  const nNo = s.filter(noQty).length;
  const notes: Note[] = [
    { kind: (peers.Laggard ?? 0) > (peers.Leader ?? 0) ? "watch" : "insight", title: `${peers.Leader ?? 0} ${peers.Leader === 1 ? "leads" : "lead"} their peers, ${peers.Laggard ?? 0} ${peers.Laggard === 1 ? "lags" : "lag"}`, text: <>Against peers compares each company's past year of price with its own industry group. {peers["Not compared"] ? `${peers["Not compared"]} ${peers["Not compared"] === 1 ? "is" : "are"} not compared this week.` : ""}</> },
    ...(byMacro[0] ? [{ kind: "insight" as const, title: `${byMacro[0][0]} has the most shares: ${byMacro[0][1]} of ${s.length}`, text: <>Your shares sit in {byMacro.length} macro sectors.</> }] : []),
    { kind: also.length ? "insight" : "good", title: also.length ? `${also.length} of your shares are also inside your funds or ETFs` : "None of your shares is inside your funds or ETFs", text: also.length ? <>{also.length > 4 ? `${also.slice(0, 4).map(coName).join(", ")} and ${also.length - 4} more` : andList(also.map(coName))}: see "Also inside your funds and ETFs" below.</> : "Each company you hold directly is held only once." },
  ];
  return (
    <>
      <KStep id="mi-eq-list" title="Your shares" line=""><section className="sp-sec mi-step">
        <SecHead id="mi-eq-list" n={1} title="Your shares" line={(scored ? `${s.length} shares from your Equity portfolio, read with ${model}.` : `${s.length} shares from your Equity portfolio. ${model} · See plans.`) + noQtyLine(nNo, s.length, "share")} info={["Each share on your Equity portfolio with its score, peers, moves and part of everything.", "Of everything is the share's direct part only; step 4 of All together adds what your funds and ETFs hold."]} />
        <SortBar s={sort} />
        <HScroll label="Your shares" className="mi-freeze">
          <table className="mi-tb" {...sortedCol(sort)}>
            <SortHead s={sort} />
            <tbody>{shown.map((x) => <tr key={x.symbol}><th scope="row"><Link to={`/stocks/${encodeURIComponent(x.symbol)}`}><b title={x.name ?? x.symbol}>{coName(x)}</b></Link><small>{coCode(x)}</small>{x.alsoIn && <span className="mi-tag">Also in funds/ETFs</span>}</th>
              <td>{x.macro}</td><td>{x.size ?? <span className="mi-muted">Not sized</span>}</td>{scored && <td><ScoreWord v={x.score} label={x.label} /></td>}<td><span className={"mi-peer p-" + x.peer.replace(/\s/g, "").toLowerCase()}>{x.peer}</span></td>
              <td className={"r " + tone(x.chg1d)}>{chg(x.chg1d, 2)}</td><td className={"r " + tone(x.chg1y)}>{chg(x.chg1y)}</td>{d.byValue && <td className="r">{x.value != null ? rupees(x.value) : "—"}</td>}<td className="r">{ofCell(x, noQty(x))}</td></tr>)}</tbody>
          </table>
        </HScroll>
        <ShowAll n={s.length} shown={shown.length} noun="shares" onClick={() => setAll(true)} />
        <Notes scope="eq" items={notes} />
      </section>
      {/* task #277 (change 9): Key figures after Step 1; task #391: inside step 1 */}
      <KeyFiguresSection d={d} view="equity" go={go} /></KStep>
      <KStep id="mi-eq-spread" title="How your shares are spread" line=""><section className="sp-sec mi-step">
        <SecHead id="mi-eq-spread" n={2} title="How your shares are spread" line="By macro sector and by company size, your shares only (by count)." info={["How your own shares split across NSE's macro sectors and company sizes.", "Counted by number of shares; All together step 3 counts through funds and ETFs too."]} />
        <div className="mi-two">
          <ul className="mi-hbars">{byMacro.map(([k, n]) => <li key={k}><span className="mi-hb-l">{k}</span><span className="mi-hb-b"><i className="k-shares" style={{ width: `${(n / byMacro[0][1]) * 100}%` }} /></span><b>{n}</b></li>)}</ul>
          <ul className="mi-hbars">{(["Large", "Mid", "Small", "Micro"] as const).map((z) => { const n = s.filter((x) => x.size === z).length; return <li key={z}><span className="mi-hb-l">{z}</span><span className="mi-hb-b"><i className="k-shares" style={{ width: `${(n / Math.max(1, s.length)) * 100}%` }} /></span><b>{n}</b></li>; })}
            {s.some((x) => !x.size) && <li><span className="mi-hb-l">Not sized</span><span className="mi-hb-b" /><b>{s.filter((x) => !x.size).length}</b></li>}</ul>
        </div>
      </section></KStep>
      <KStep id="mi-eq-risk" title="How risky your shares are" line=""><KindRisk d={d} kind="shares" id="mi-eq-risk" n={3} extra={risky.length > 0 && <>
        <p className="mi-cap">The 5 largest parts of the shares' market risk</p>
        <ul className="mi-pills">{risky.map((x) => <li key={x.symbol}>{coName(x)} · {capFirst(movesTxt(x.beta))} · {capFirst(pctOf(x.of, 1))} of everything</li>)}</ul>
        <p className="mi-small"><Link to="/holdings?view=risk">Open Risk analytics on the Equity portfolio →</Link></p></>} /></KStep>
      <KStep id="mi-eq-also" title="Also inside your funds and ETFs" line=""><section className="sp-sec mi-step">
        <SecHead id="mi-eq-also" n={4} title="Also inside your funds and ETFs" line="Shares you hold directly that a fund or ETF holds too: your real part of each, all ways added." info={["Each share you hold directly that also sits inside one of your funds or ETFs.", "All together adds the direct part and what comes through funds and ETFs."]} />
        {also.length ? <><SortBar s={alsoSort} /><HScroll label="Also inside your funds and ETFs"><table className="mi-tb" {...sortedCol(alsoSort)}>
          <SortHead s={alsoSort} />
          <tbody>{alsoSort.sort(also).map((x) => <tr key={x.symbol}><th scope="row"><b title={x.name ?? x.symbol}>{coName(x)}</b><small>{coCode(x)}</small></th><td className="r">{ofCell(x, noQty(x))}</td><td className="r">{x.alsoIn!.funds ? pctOf(x.alsoIn!.funds, 2) : "—"}</td><td className="r">{x.alsoIn!.etfs ? pctOf(x.alsoIn!.etfs, 2) : "—"}</td>
            <td className="r"><b>{pctOf(x.alsoIn!.all, 2)}</b>{x.of > 0 ? <small> ({nf(x.alsoIn!.all / x.of, 2)}× direct)</small> : null}</td><td><span className="mi-chips">{x.alsoIn!.via.map((v) => <i key={v}>{v}</i>)}</span></td></tr>)}</tbody></table></HScroll></>
          : <p className="mi-small">None of your shares sits inside your funds or ETFs.</p>}
      </section></KStep>
      <GoLink to="/holdings" title="Open the full Equity portfolio" line="Scores, peers, diversification and risk analytics of each share" />
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Mutual funds
export function MfTab({ d }: { d: AllInvestments }) {
  const f = d.funds, card = d.cards.funds;
  const noQty = (x: { units: number | null; nav: number | null }) => card.valued && !((x.units ?? 0) > 0 && (x.nav ?? 0) > 0);
  const nNo = f.filter(noQty).length;
  const types = Object.entries(f.reduce<Record<string, string[]>>((a, x) => { if (x.type) (a[x.type] ??= []).push(x.short); return a; }, {})).filter(([, v]) => v.length > 1);
  type Fd = AllInvestments["funds"][number];
  const sort = useTableSort<Fd>("mi-mf-funds", [
    { key: "fund", label: "Fund", text: "Fund", type: "text", get: (x) => x.short },
    { key: "type", label: "Type", text: "Type", type: "text", get: (x) => x.type },
    { key: "score", label: "Mutual Fund Score", text: "Mutual Fund Score", type: "prism", get: (x) => (d.plan === "gold" ? x.score : null) },
    { key: "1y", label: "1 year", text: "1 year", type: "num", r: true, get: (x) => x.chg1y },
    { key: "ter", label: "Cost a year", text: "Cost a year", type: "num", r: true, get: (x) => x.ter },
    { key: "beta", label: "Moves with the Nifty 500", text: "Moves with the Nifty 500", type: "num", r: true, get: (x) => x.beta },
    ...(d.byValue ? [{ key: "value", label: "Value", text: "Value", type: "num", r: true, get: (x) => x.value } as Col<Fd>] : []),
    { key: "of", label: "Of everything", text: "Of everything", type: "num", r: true, get: (x) => (noQty(x) ? null : x.of) },
  ]);
  const notes: Note[] = [
    card.overlap ? { kind: "insight", title: `${card.overlap.a} and ${card.overlap.b} overlap ${pctOf(card.overlap.pct, 0)}`, text: <>{card.overlap.n} companies sit in both; the overlap is the part of each fund's money in the same companies.</> } : { kind: "good", title: "No two funds hold the same companies", text: "Or there is only one fund with a loaded file." },
    d.plan === "gold" && f.some((x) => x.score != null) ? { kind: "insight", title: `Lowest Mutual Fund Score: ${[...f].filter((x) => x.score != null).sort((a, b) => a.score! - b.score!)[0].short}`, text: "Mutual Fund Score reads performance, risk, cost and quality against the fund's own category." } : { kind: "insight", title: "Mutual Fund Score is part of Gold", text: <>It reads each fund's performance, risk, cost and quality. <Link to="/plans">Compare plans</Link></> },
    { kind: types.length ? "watch" : "good", title: types.length ? `${types.length} ${types.length === 1 ? "type is" : "types are"} held twice` : "No fund type is held twice", text: types.length ? types.map(([t, v]) => `${t}: ${andList(v)}`).join("; ") + "." : "Each fund is of a different type." },
  ];
  return (
    <>
      <KStep id="mi-mf-list" title="Your funds" line=""><section className="sp-sec mi-step">
        <SecHead id="mi-mf-list" n={1} title="Your funds" line={`${f.length} funds from your MF portfolio.${noQtyLine(nNo, f.length, "fund", "units")}`} info={["Each fund on your MF portfolio with its type, Mutual Fund Score, 1-year change, cost and how much it moves with the Nifty 500.", "Mutual Fund Score carries the fund's own band word; 1.00× moves with the Nifty 500."]} />
        <SortBar s={sort} />
        <HScroll label="Your funds" className="mi-freeze"><table className="mi-tb" {...sortedCol(sort)}>
          <SortHead s={sort} />
          <tbody>{sort.sort(f).map((x) => { const tw = types.find(([t]) => t === x.type); return <tr key={x.code}><th scope="row"><Link to={`/funds/${x.code}`}><b>{x.short}</b></Link>{tw && <span className="mi-tag">{x.type} ×{tw[1].length}</span>}</th><td>{x.type ?? "—"}</td>
            <td>{d.plan === "gold" ? <ScoreWord v={x.score} label={x.label} why={x.scoreWhy} /> : <span className="mi-muted">Gold</span>}</td><td className={"r " + tone(x.chg1y)}>{chg(x.chg1y)}</td><td className="r">{x.ter != null ? pctOf(x.ter, 2) : "—"}</td><td className="r">{x.beta == null ? "—" : times(x.beta)}</td>
            {d.byValue && <td className="r">{x.value != null ? rupees(x.value) : "—"}</td>}<td className="r">{ofCell(x, noQty(x))}</td></tr>; })}</tbody></table></HScroll>
        <Notes scope="mf" items={notes} />
      </section>
      {/* task #277 (change 9): Key figures after Step 1; task #391: inside step 1 */}
      <KeyFiguresSection d={d} view="mf" go={go} /></KStep>
      <KStep id="mi-mf-inside" title="What is inside your funds" line=""><Inside d={d} kind="funds" id="mi-mf-inside" title="What is inside your funds" /></KStep>
      <KStep id="mi-mf-risk" title="How risky your funds are" line=""><KindRisk d={d} kind="funds" id="mi-mf-risk" n={3} /></KStep>
      <GoLink to="/mf-portfolio" title="Open the full MF portfolio" line="Gains, Mutual Fund Score parts, mix, overlap and risk of each fund" />
    </>
  );
}

/** What sits inside a kind: one split bar per fund or ETF (marked when its file is not loaded), and the stocks inside. */
function Inside({ d, kind, id, title }: { d: AllInvestments; kind: "funds" | "etfs"; id: string; title: string }) {
  const each = d.madeOf.each.filter((x) => x.kind === kind);
  // QA of 21 Nov (item 8): largest first by this kind's own share (the list comes sorted by the share of everything, which mixed the order here)
  const inside = d.companies.filter((c) => (kind === "funds" ? c.funds : c.etfs) > 0).sort((a, b) => (kind === "funds" ? b.funds - a.funds : b.etfs - a.etfs));
  const shared = inside.filter((c) => c.via.filter((v) => (kind === "funds" ? d.funds.some((f) => f.short === v) : d.etfs.some((e) => e.symbol === v))).length > 1);
  return (
    <section className="sp-sec mi-step">
      <SecHead id={id} n={2} title={title} line="Each one's latest monthly file: where its money sits." info={["How each one's money splits: Indian shares, shares abroad, gold and silver, debt and cash.", "A grey bar means its file is not loaded yet."]} />
      <ul className="mi-each">{each.map((x) => <li key={x.name}><span className="mi-each-n"><b>{x.name}</b><small>{x.how === "file" ? `file of ${x.asOf ?? "—"}` : x.how === "type" ? "by its type" : "file not loaded yet"}</small></span>
        <Stack label={x.name} keyed={false} segs={d.madeOf.rows.map((r) => ({ key: r.key, label: r.label, v: x.mix[r.key] ?? 0, cls: MIX_CLS[r.key] }))} /></li>)}</ul>
      <ul className="mi-key">{d.madeOf.rows.map((r) => <li key={r.key}><i className={MIX_CLS[r.key]} aria-hidden="true" />{r.label}</li>)}</ul>
      <div className="mi-three">
        <article className="mi-hc"><p className="mi-cap">Stocks inside</p><p className="mi-hv"><b>{inside.length}</b></p><p className="mi-small">{shared.length} held by two or more of your {kind === "funds" ? "funds" : "ETFs"}.</p></article>
        {kind === "funds" ? <article className="mi-hc"><p className="mi-cap">Most overlapping pair</p><p className="mi-hv"><b>{d.cards.funds.overlap ? pctOf(d.cards.funds.overlap.pct, 0) : "—"}</b></p><p className="mi-small">{d.cards.funds.overlap ? `${d.cards.funds.overlap.a} and ${d.cards.funds.overlap.b}` : "Needs two funds with files."}</p></article>
          : <article className="mi-hc"><p className="mi-cap">Same index twice</p><p className="mi-hv"><b>{d.cards.etfs.repeats?.length ?? 0}</b></p><p className="mi-small">{d.cards.etfs.repeats?.length ? d.cards.etfs.repeats.map((r) => `${r.label}: ${andList(r.symbols)}`).join("; ") : "Each ETF follows a different index."}</p></article>}
        <article className="mi-hc"><p className="mi-cap">Largest inside</p><p className="mi-small">{inside.slice(0, 3).map((c) => `${coName(c)} ${pctOf(kind === "funds" ? c.funds : c.etfs, 2)}`).map(afterDot).join(" · ") || "—"}</p></article>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ ETFs
export function EtfTab({ d }: { d: AllInvestments }) {
  const e = d.etfs, rep = d.cards.etfs.repeats ?? [];
  const noQty = (x: { qty: number | null; price: number | null }) => d.cards.etfs.valued && !((x.qty ?? 0) > 0 && (x.price ?? 0) > 0);
  type Et = AllInvestments["etfs"][number];
  const sort = useTableSort<Et>("mi-etfs", [
    { key: "etf", label: "ETF", text: "ETF", type: "text", get: (x) => x.symbol },
    { key: "tracks", label: "Tracks", text: "Tracks", type: "text", get: (x) => x.tracks ?? x.categoryLabel },
    { key: "price", label: "Price", text: "Price", type: "num", r: true, get: (x) => x.price },
    { key: "1d", label: "1 day", text: "1 day", type: "num", r: true, get: (x) => x.chg1d },
    { key: "1y", label: "1 year", text: "1 year", type: "num", r: true, get: (x) => x.chg1y },
    { key: "ter", label: "Cost a year", text: "Cost a year", type: "num", r: true, get: (x) => x.ter },
    { key: "premium", label: "Price vs value", text: "Price vs value", type: "num", r: true, get: (x) => x.premium },
    ...(d.byValue ? [{ key: "value", label: "Value", text: "Value", type: "num", r: true, get: (x) => x.value } as Col<Et>] : []),
    { key: "of", label: "Of everything", text: "Of everything", type: "num", r: true, get: (x) => (noQty(x) ? null : x.of) },
  ]);
  if (!e.length) return (
    <section className="sp-sec mi-step mi-empty-k" id="mi-etf-list"><h2>No ETFs yet</h2><p>Your ETF portfolio is empty, so the other tabs leave ETFs out. Add an ETF there and it is counted here after a refresh.</p><Link className="btn primary" to="/etf-portfolio">Add ETF</Link></section>);
  const far = [...e].filter((x) => x.premium != null).sort((a, b) => Math.abs(b.premium!) - Math.abs(a.premium!))[0];
  const nNo = e.filter(noQty).length;
  const h = d.health.etfs;
  const notes: Note[] = [
    { kind: rep.length ? "watch" : "good", title: rep.length ? `${rep.length} ${rep.length === 1 ? "index is" : "indices are"} followed twice` : "No index is followed twice", text: rep.length ? rep.map((r) => `${r.label}: ${andList(r.symbols)}`).join("; ") + "." : "Each ETF follows a different index or price." },
    far ? { kind: Math.abs(far.premium!) >= 1 ? "watch" : "good", title: `${far.symbol} trades ${chg(far.premium, 2)} against its value`, text: "Price against value compares the last price with the NAV of the same day; 1% or more is shown in red." } : { kind: "insight", title: "No price against value yet", text: "No NAV was published for the day of the last close." },
    { kind: "insight", title: h?.ter != null ? `Yearly cost ${pctOf(h.ter, 2)}` : "Yearly cost not published", text: h?.costPerLakh != null ? `About ₹${nf(h.costPerLakh, 0)} a year on ₹1 lakh, weighted across your ETFs.` : "The fund houses have not published a yearly cost for these ETFs in the files loaded." },
  ];
  return (
    <>
      <KStep id="mi-etf-list" title="Your ETFs" line=""><section className="sp-sec mi-step">
        <SecHead id="mi-etf-list" n={1} title="Your ETFs" line={`${e.length} ETFs from your ETF portfolio.${noQtyLine(nNo, e.length, "ETF")}`} info={["Each ETF on your ETF portfolio: what it tracks, its price, moves, cost and price against value.", "Price against value in red at 1% or more."]} />
        <SortBar s={sort} />
        <HScroll label="Your ETFs" className="mi-freeze"><table className="mi-tb" {...sortedCol(sort)}>
          <SortHead s={sort} />
          <tbody>{sort.sort(e).map((x) => <tr key={x.symbol}><th scope="row"><Link to={`/etfs/${encodeURIComponent(x.symbol)}`}><b>{x.symbol}</b></Link><small>{x.name}</small></th><td>{x.tracks ?? x.categoryLabel ?? "—"}{x.twice && <span className="mi-tag">Twice</span>}</td>
            <td className="r">{x.price != null ? "₹" + nf(x.price, 2) : "—"}</td><td className={"r " + tone(x.chg1d)}>{chg(x.chg1d, 2)}</td><td className={"r " + tone(x.chg1y)}>{chg(x.chg1y)}</td><td className="r">{x.ter != null ? pctOf(x.ter, 2) : "—"}</td>
            <td className={"r" + (x.premium != null && Math.abs(x.premium) >= 1 ? " mi-down" : "")}>{chg(x.premium, 2)}</td>{d.byValue && <td className="r">{x.value != null ? rupees(x.value) : "—"}</td>}<td className="r">{ofCell(x, noQty(x))}</td></tr>)}</tbody></table></HScroll>
        <Notes scope="etf" items={notes} />
      </section>
      {/* task #277 (change 9): Key figures after Step 1; task #391: inside step 1 */}
      <KeyFiguresSection d={d} view="etf" go={go} /></KStep>
      <KStep id="mi-etf-inside" title="What is inside your ETFs" line=""><Inside d={d} kind="etfs" id="mi-etf-inside" title="What is inside your ETFs" /></KStep>
      <KStep id="mi-etf-risk" title="How risky your ETFs are" line=""><KindRisk d={d} kind="etfs" id="mi-etf-risk" n={3} /></KStep>
      <GoLink to="/etf-portfolio" title="Open the full ETF portfolio" line="Trading against value, tracking, overlap, company sizes and risk of each ETF" />
    </>
  );
}
