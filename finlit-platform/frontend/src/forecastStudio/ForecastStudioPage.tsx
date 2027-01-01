// Task #722 (Chinmay Jain, 13 Dec 2026): "make this the new Ui for revenue and profit forecasting we will incluide eps in it too". The /outlook page
// rebuilt to the "Forecast studio" design pack (Gold), with EPS. Every figure is the site's own: the tested statistical models and their measured
// ranges (GET /api/forecast/{symbol}, which also gives EPS and each method's own estimate) and the FinLit growth model (POST /api/outlook/{symbol});
// the pack's own demo model and sample company are not used. The site's header, menu, plan gate, company picker (now the pack's switcher), URL
// parameters (?model=stat), scenario planner and questions stay. Information only, not investment advice.
import { FoldSection } from "../components/listpage/Fold";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router";
import { Gate } from "../components/Gate";
import { usePlanLocked } from "../components/Gate";
import { ScenarioPlanner } from "../components/ScenarioPlanner";
import { FaqAnswer } from "../components/PageFaqs";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { capFirst } from "../lib/dots";
import { useForecast } from "../lib/forecast2";
import { changedValues, companyValues, useOutlook, type Kind, type Values } from "../lib/outlook";
import { QUICK_PICKS, pushRecent, readRecent } from "../lib/outlookPick";
import { faqForPath } from "../lib/pageFaqs";
import { useDocTitle } from "../lib/title";
import { useUI } from "../lib/ui";
import "../styles/outlook.css";   // the scenario planner (kept as it was) draws with the page's earlier ol- classes
import "../styles/scenario.css";
import { chartGeometry } from "./chart";
import { StudioChart } from "./Chart";
import { GATE_POINTS, GATE_TITLE, LEAD, MODES, SHORT_DISCLAIMER, SWITCHED_ALL, SWITCHED_ALL_HERE, SWITCHED_OWN, TITLE, horizonFor, type Mode } from "./content";
import { Estimate } from "./Estimate";
import { buildStudio, forecastDate, missText, finlitLine, ownCases, ownRows, ownWhy, shareDrift, studioCsv, type Own, type Studio } from "./data";
import { cagr, fyEnd, fySpan, metricsFor, METRIC_KEYS, monthName, pc, yearsWord, type MetricKey } from "./format";
import { GrowthModel } from "./GrowthModel";
import { loadError } from "./reportCard";
import { AssumptionsPanel, EpsFormula, GuessEps, MethodsPanel, ModelNote, YearTable, YearToYear } from "./Panels";
import { Switcher, initials } from "./Switcher";
import { Select, Tip } from "./ui";
import "./studio.css";
import { touchWords } from "../lib/touchWords";

const LINKS = (sym?: string): [string, string][] => [["Company report", sym ? `/stocks/${encodeURIComponent(sym)}` : "/research"], ["Compare", "/compare"], ["DCF calculator", "/dcf-calculator"]];

function Intro({ sym, name }: { sym?: string; name?: string | null }) {
  const locked = usePlanLocked("platinum");   // the server answers Platinum only (outlook/router.py is_platinum; goliveData: Platinum)
  return (
    <section className="fcs-intro">
      <div>
        <div className="fcs-intro-co"><Switcher current={sym} name={name} />{locked && <Tip text="Forecasting is part of the Platinum plan." right><span className="fcs-gold" tabIndex={0}>PLATINUM</span></Tip>}</div>
        <h1 className="ui-title fcs-h1">{TITLE}</h1>
        <p className="fcs-lead">{LEAD}</p>
      </div>
      <div className="fcs-lnks">{LINKS(sym).map(([l, to]) => <Link key={l} to={to} className="fcs-btn fcs-sm">{l} →</Link>)}</div>
    </section>
  );
}

/** The pack's "Questions" card, with the page's own questions (content/pageFaqs.ts); the layout's copy skips /outlook (PageFaqs OWN_PLACE). */
function Questions() {
  const { pathname } = useLocation();
  const faq = faqForPath(pathname);
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set());   // task #660 (M16): each question opens on its own, so the one you tap never moves
  if (!faq) return null;
  return (
    <div className="fcs-card fcs-pad24 fcs-faqs" id="faq">
      <h2 className="fcs-h2 fcs-mb8">Questions</h2>
      {faq.items.map((it, n) => (
        <div key={it.q} className="fcs-faq">
          <button type="button" className="fcs-acc" aria-expanded={open.has(n)} aria-controls={`fcs-faq-${n}`} onClick={() => setOpen((s) => { const k = new Set(s); if (!k.delete(n)) k.add(n); return k; })}>{it.q}<span aria-hidden="true">{open.has(n) ? "−" : "+"}</span></button>
          {open.has(n) && <div id={`fcs-faq-${n}`} className="fcs-faq-a"><FaqAnswer text={it.a} /></div>}
        </div>
      ))}
      <p className="fcs-hint fcs-mt8"><Link to={`/faq#${faq.id}`} className="fcs-lnk">All FAQs</Link></p>
    </div>
  );
}

function Disclaimer({ text }: { text: string }) {
  const [disc, setDisc] = useState(false);
  return <div className="fcs-card fcs-discl">{SHORT_DISCLAIMER} <button type="button" className="fcs-lnk" aria-expanded={disc} onClick={() => setDisc(!disc)}>{disc ? "Less" : "Source & disclaimer"}</button>{disc && <span className="fcs-disc">{text}</span>}</div>;
}

// ---------------------------------------------------------------------------------------------------------- /outlook (no company yet)
export function OutlookIndexPage() {
  useDocTitle("Profit and revenue forecasting", "Revenue and net profit estimates for a listed company over the next 1, 3 or 5 years, from its own reported history and its sector's.");
  return (
    <div className="fcs">
      <main className="fcs-main">
        <Intro />
        <section className="fcs-card fcs-empty-card" aria-labelledby="fcs-pick-h">
          <h2 id="fcs-pick-h" className="fcs-h2">Choose a company</h2>
          <p className="fcs-muted125">Open the company switcher above and search by name or NSE symbol, or pick one of the quick picks. The page then shows its reported revenue, net profit and EPS by year and estimates for the next 1 to 5 years.</p>
          <div className="fcs-picks">{[...QUICK_PICKS.map((p) => [p.symbol, p.name]), ...readRecent().filter((r) => !QUICK_PICKS.some((p) => p.symbol === r)).map((r) => [r, r])].map(([s, n]) => (
            <Link key={s} to={`/outlook/${encodeURIComponent(s)}`} className="fcs-pk fcs-pick"><span className="fcs-tile fcs-tile24" aria-hidden="true">{initials(n)}</span>{n}</Link>))}</div>
        </section>
        <div className="fcs-lf"><Questions /></div>
        <Disclaimer text="Built from the company's reported annual results. Estimates are statistical and can differ widely from later results. Information only, not investment advice." />
      </main>
    </div>
  );
}

// ---------------------------------------------------------------------------------------------------------- /outlook/:symbol
export function OutlookPage() {
  const { symbol = "" } = useParams();
  const sym = symbol.toUpperCase();
  useDocTitle(`${sym} profit and revenue forecasting`, "Revenue and net profit estimates for the next 1, 3 or 5 years, from the company's own reported history and its sector's. Not a prediction, not advice.");
  const { has } = useUI();
  const { user } = useAuth();
  const gold = has("platinum") && !!user && !DEMO;   // Platinum: a Gold member was shown an open page whose every request the server refused (403)
  const [params] = useSearchParams();
  // ?model=stat (the company report's link, forecasting v2 part 6) opens on the tested estimates, which is "Our statistical model" here
  const [mode, setMode] = useState<Mode>(() => { const m = params.get("model"); return m === "all" ? "all" : m === "own" || m === "custom" ? "own" : "model"; });
  const [H, setH] = useState(3);
  const [metric, setMetric] = useState<MetricKey>("eps");
  const [hoverYear, setHoverYear] = useState<string | null>(null);
  const [hoverMethod, setHoverMethod] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [scenario, setScenario] = useState<"low" | "mid" | "high">("mid");
  const [own, setOwn] = useState<Own | null>(null);
  const [from, setFrom] = useState<string | null>(null);
  const [to, setTo] = useState<string | null>(null);
  const [guess, setGuess] = useState<number | null>(null);
  const [revealed, setRevealed] = useState(false);
  const [log, setLog] = useState<{ inside: boolean; miss: number }[]>([]);
  const [switched, setSwitched] = useState<string | null>(null);   // the note shown when an edit switched "Estimate with" (known issue "cz")
  const timer = useRef<number | undefined>(undefined);

  const fc = useForecast(sym, null, gold);
  const studio = useMemo<Studio | null>(() => (fc.data ? buildStudio(fc.data) : null), [fc.data]);
  useEffect(() => { if (studio?.name) pushRecent(sym); }, [studio?.name, sym]);
  useEffect(() => { setFrom(null); setTo(null); setOwn(null); setGuess(null); setRevealed(false); setLog([]); setSwitched(null); }, [sym]);

  // the FinLit growth model (the fifth method): its weights depend on the years ahead; the reader's own rates per measure
  const horizon = horizonFor(H);
  const [rates, setRates] = useState<Record<Kind, Values>>({ profit: {}, revenue: {} });
  const [sent, setSent] = useState<Record<Kind, Values>>({ profit: {}, revenue: {} });
  useEffect(() => { const h = window.setTimeout(() => setSent(rates), 400); return () => window.clearTimeout(h); }, [rates]);
  const modelOf = { revenue: useOutlook(sym, "revenue", horizon, null, gold), profit: useOutlook(sym, "profit", horizon, null, gold) };
  const ownOf = (k: Kind): Values | null => { const c = changedValues(companyValues(modelOf[k].data), sent[k]); return Object.keys(c).length ? c : null; };
  const mineOf = { revenue: useOutlook(sym, "revenue", horizon, ownOf("revenue"), gold && !!ownOf("revenue")), profit: useOutlook(sym, "profit", horizon, ownOf("profit"), gold && !!ownOf("profit")) };
  const pickO = (k: Kind) => (ownOf(k) ? mineOf[k].data : modelOf[k].data);

  // Play the years: FY+1 to FY+5, 900 ms a step (the pack's rule)
  useEffect(() => {
    if (!playing) return undefined;
    if (H >= 5) { setPlaying(false); return undefined; }
    timer.current = window.setTimeout(() => { setH((h) => h + 1); setRevealed(false); }, 900);
    return () => window.clearTimeout(timer.current);
  }, [playing, H]);
  const togglePlay = () => { if (playing) { setPlaying(false); return; } setH(1); setHoverYear(null); setRevealed(false); setPlaying(true); };

  const metrics = metricsFor(!!studio?.isLender);
  const M = metrics[metric];
  const cases = studio ? ownCases(studio) : null;
  const ownValues = own ?? cases?.[scenario] ?? null;               // the assumption boxes show these in every mode
  const values = mode === "own" ? ownValues : null;
  // Known issue "cz" (the owner's decision of 15 Dec 2026, "Yes, switch automatically"): an edited parameter shows its effect at once. Your own
  // growth, margin or share change (or a case) switches to Your assumptions; a rate typed in the FinLit growth model switches to All five methods,
  // where that model's line is drawn. Each says so in a note; choosing in "Estimate with" clears it.
  const toMode = (to: Mode, note: string) => { if (mode !== to) { setMode(to); setHoverMethod(null); setHoverYear(null); setSwitched(note); } };
  const methods = useMemo(() => (studio ? [...studio.methods, finlitLine(studio, pickO("revenue"), pickO("profit"), 5, !!(ownOf("revenue") || ownOf("profit")))] : []),
    [studio, modelOf.revenue.data, modelOf.profit.data, mineOf.revenue.data, mineOf.profit.data]);   // eslint-disable-line react-hooks/exhaustive-deps
  const base = useMemo(() => studio?.est.slice(0, H) ?? [], [studio, H]);
  const rows = useMemo(() => (studio && values ? ownRows(studio, values, H) : base), [studio, values, H, base]);
  const latest = studio?.history[studio.history.length - 1];
  const last = rows[rows.length - 1];
  const all5 = useMemo(() => (studio ? [...studio.history, ...studio.est] : []), [studio]);
  const g = studio ? chartGeometry({ history: studio.history, rows, metric, short: M.short, methods, showAll: mode === "all", hoverMethod: mode === "own" ? null : hoverMethod }) : null;

  const page = (body: React.ReactNode) => (
    <div className="fcs">
      <main className="fcs-main">
        <Intro sym={sym} name={studio?.name} />
        <Gate tier="platinum" title={GATE_TITLE} points={GATE_POINTS}>{body}</Gate>
        {!gold && <><div className="fcs-lf"><Questions /></div><Disclaimer text="Built from the company's reported annual results. Estimates are statistical and can differ widely from later results. Information only, not investment advice." /></>}
      </main>
    </div>
  );
  const controls = (disabled: boolean) => {
    const yearOpts: [string, string][] = [1, 2, 3, 4, 5].map((h) => { const y = studio?.est[h - 1]?.y; return [String(h), y ? `${y} (${fySpan(y, studio?.fyEnd)}) · ${yearsWord(h)} ahead` : `${yearsWord(h)} ahead`]; });
    return (
      <section className="fcs-card fcs-controls" aria-label="What the chart shows">
        <Select label="Estimate with" value={mode} onChange={(v) => { setMode(v as Mode); setHoverYear(null); setHoverMethod(null); setSwitched(null); }} options={MODES} minWidth={240} />
        <Select label="Up to year" value={String(H)} onChange={(v) => { setH(parseInt(v, 10)); setPlaying(false); setRevealed(false); setHoverYear(null); }} options={yearOpts} minWidth={190} />
        <Select label="Show" value={metric} onChange={(v) => { setMetric(v as MetricKey); setHoverYear(null); }} options={METRIC_KEYS.map((k) => [k, metrics[k].label])} minWidth={140} />
        <Tip text={`Watch the estimate grow year by year${studio?.est.length ? `, ${studio.est[0].y} to ${studio.est[studio.est.length - 1].y}` : ""}.`} className="fcs-self-end">
          <button type="button" className={`fcs-play${playing ? " on" : ""}`} onClick={togglePlay} aria-pressed={playing} disabled={disabled}>
            <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d={playing ? "M8 5h3v14H8zM13 5h3v14h-3z" : "M7 4l13 8-13 8z"} /></svg>{playing ? "Pause" : "Play the years"}
          </button>
        </Tip>
        <span className="fcs-basis">{studio ? `${capFirst(studio.statement)} · FY ends ${monthName(studio.fyEnd)} · latest year ${studio.latestFY ?? "not stored"}` : "Consolidated where filed, else standalone"}</span>
      </section>
    );
  };

  // a visitor without the plan: the studio's frame under the lock card, as tall as the card, with no figures (the server sends none)
  if (!gold) return page(<>{controls(true)}<section className="fcs-m3">{METRIC_KEYS.map((k) => <div key={k} className="fcs-card fcs-mt"><span className="fcs-lbl">{metrics[k].label}</span><span className="fcs-mt-v"><span className="fcs-num">—</span></span></div>)}</section>
    <section className="fcs-mg fcs-locked-frame" aria-hidden="true"><div className="fcs-card fcs-chart-card" /><div className="fcs-card fcs-panel" /></section></>);
  if (fc.isLoading) return page(<div className="fcs-card fcs-empty-card" aria-busy="true"><p className="fcs-muted125">Loading the estimate…</p></div>);
  if (fc.error || !studio) {
    return page(<div className="fcs-card fcs-empty-card" role="alert"><h2 className="fcs-h2">No forecast to show</h2><p className="fcs-muted125">{loadError(fc.error)}</p></div>);
  }
  if (!studio.history.length || studio.why.rev && studio.why.np && studio.why.eps) {
    return page(<>{controls(true)}<div className="fcs-card fcs-empty-card" role="note"><h2 className="fcs-h2">Not enough history to estimate</h2><p className="fcs-muted125">{studio.why.rev ?? studio.why.np ?? "No reported years are stored for this company."}</p></div></>);
  }

  const showing = last ? `Showing ${H} of 5 years ahead · ${rows[0]?.y}${H > 1 ? ` → ${last.y}` : ""} (to ${fyEnd(last.y, studio.fyEnd)})` : `No estimate years`;
  const lastH = studio.est[H - 1];
  const hints = {
    g: cases ? `Our estimate: ${pc(cases.mid.g)} in ${studio.est[0]?.y} · last ${yearsWord(studio.history.length - 1)}: ${pc(cagr(studio.history[0]?.rev, latest?.rev, studio.history.length - 1))}` : "",
    m: cases ? `${studio.est[0]?.np == null ? "Starts from the latest year" : "Our estimate"}: ${(cases.mid.m * 100).toFixed(1)}% · ${latest?.y}: ${latest?.mar == null ? "not reported" : `${(latest.mar * 100).toFixed(1)}%`}` : "",
    s: `Buybacks lower it; new shares, ESOPs and conversions raise it. Last 3 years: ${shareDrift(studio) == null ? "not enough share history (0% used)" : pc(shareDrift(studio))}`,
  };
  const noRange = rows.filter((r) => r[metric] != null && r[`${metric}Lo` as const] == null);
  const noteFor = metric === "rev" ? studio.notes.rev ?? studio.method.rev : metric === "np" ? studio.notes.np ?? studio.method.np : studio.notes.eps ?? studio.method.eps;
  const download = () => {
    const blob = new Blob([studioCsv(studio, rows, mode === "own" ? "your assumptions" : "FinLit's tested statistical model")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `${sym}-revenue-profit-eps.csv`; a.click(); URL.revokeObjectURL(a.href);
  };

  return page(<>
    {controls(false)}
    {switched && <p className="fcs-switched" role={switched === SWITCHED_OWN ? "status" : undefined}>{switched}</p>}
    <section className="fcs-m3" aria-label="The three measures">
      {METRIC_KEYS.map((k) => {
        const X = metrics[k], a = latest?.[k] ?? null, b = last?.[k] ?? null, gr = cagr(a, b, H), on = metric === k;
        return (
          <button key={k} type="button" className={`fcs-card fcs-mt${on ? " on" : ""}`} aria-pressed={on} onClick={() => { setMetric(k); setHoverYear(null); }}>
            <span className="fcs-lbl">{X.label}{last ? ` in ${last.y}` : ""}</span>
            {mode !== "own" && b != null
              ? <Estimate X={X} k={k} row={last!} from={`${X.fmt(a)} in ${latest?.y}`} rate={k === "rev" && gr != null ? `${pc(gr)} a year over ${yearsWord(H)}` : null} past={missText(studio, k, H)?.own ?? null} months={fySpan(last!.y, studio.fyEnd)} />
              : <><span className="fcs-mt-v"><span className="fcs-num">{b == null ? "Not shown" : X.fmt(b)}</span></span>
            <span className="fcs-num fcs-mt-s">{last ? fySpan(last.y, studio.fyEnd) : ""}</span>
            <span className="fcs-num fcs-mt-s">{b == null ? `No forecast: ${(mode === "own" ? null : studio.why[k]) ?? last?.[`${k}Why` as const] ?? "not available."}`
              : <>From {X.fmt(a)} in {latest?.y} · <b style={{ color: gr == null ? "var(--fcs-tx3)" : gr >= 0 ? "var(--fcs-pos)" : "var(--fcs-neg)" }}>{gr == null ? "no yearly rate (a loss or zero at one end)" : `${pc(gr)} a year over ${yearsWord(H)}`}</b></>}</span></>}
            <span className="fcs-arrow">{on ? "Showing on the chart" : "Show on the chart →"}</span>
            <span className="fcs-bar" />
          </button>
        );
      })}
    </section>

    <section className="fcs-mg">
      <div className="fcs-card fcs-chart-card">
        <div className="fcs-chart-h">
          <div>
            <h2 className="fcs-h2">{M.label} · {mode === "own" ? "your assumptions" : mode === "all" ? "all five methods" : "our statistical model"}</h2>
            <div className="fcs-hint fcs-mt2">{M.what} ({M.unit})</div>
            {mode !== "own" && (() => { const t = missText(studio, metric, H), on = forecastDate(studio); return (
              <p className="fcs-hint fcs-mt2 fcs-miss961">{t && <>{t.own}{t.ahead ? ` ${t.ahead}` : ""} </>}{on ? `Forecast worked out on ${on}, from results up to ${studio.latestFY}. ` : ""}{studio.estimateLine}</p>); })()}
            <div className="fcs-showing"><span className="fcs-num">{showing}</span><span className="fcs-dots" aria-hidden="true">{[1, 2, 3, 4, 5].map((h) => <i key={h} className={h < H ? "on" : h === H ? "cur" : ""} />)}</span></div>
          </div>
          <div className="fcs-legend"><span><i className="fcs-lg-solid" />Reported</span><span><i className="fcs-lg-dash" />{mode === "own" ? "Your estimate" : "Middle figure"}</span>{g?.band && <span><i className="fcs-lg-band" />80% range</span>}</div>
        </div>
        {g && <StudioChart g={g} M={M} hoverYear={hoverYear} onHoverYear={setHoverYear} playing={playing} playLabel={`Year ${H} of 5`} playSub={last ? `${last.y} · ${fySpan(last.y, studio.fyEnd)}` : ""}
          ariaLabel={`${M.label} of ${studio.name ?? sym} from ${studio.history[0]?.y} to ${last?.y ?? studio.latestFY}, reported then ${mode === "own" ? "your assumptions" : "estimated"}`} mine={mode === "own"} />}
        {mode === "all" && (
          <div className="fcs-lgs">{methods.map((m) => (
            <button key={m.key} type="button" className={`fcs-lg${hoverMethod === m.key ? " on" : ""}`} onMouseEnter={() => setHoverMethod(m.key)} onMouseLeave={() => setHoverMethod(null)} onFocus={() => setHoverMethod(m.key)} onBlur={() => setHoverMethod(null)}><i style={{ background: m.color }} />{m.label}</button>
          ))}</div>
        )}
        <div className="fcs-hint fcs-mt8">{touchWords("Hover the chart to read any year.")} {mode === "own" ? "Change your numbers in the “Your assumptions” boxes." : touchWords("Hover a method to see its own line.")}</div>
        {mode !== "own" && g && g.clipped.length > 0 && <div className="fcs-hint fcs-mt4">The range for {g.clipped.join(", ")} goes beyond the chart; see the table.</div>}
        {mode !== "own" && noRange.length > 0 && <div className="fcs-hint fcs-mt4">No range for {noRange.map((r) => r.y).join(", ")}: {noRange[0][`${metric}Why` as const]}</div>}
      </div>
      <FoldSection title="How it is built, and your assumptions" line={mode === "own" ? "Your own growth, margin and shares" : `${methods.length} methods, and your own numbers`}>
      <div className="fcs-side-col">
        {mode !== "own" && <MethodsPanel methods={methods} H={H} row={base[H - 1]} metric={metric} M={M} hoverMethod={hoverMethod} onHoverMethod={setHoverMethod} note={noteFor}
          why={studio.why[metric]} />}
        <AssumptionsPanel values={ownValues} scenario={own ? "custom" : scenario} compact={mode !== "own"} hints={hints} why={ownWhy(studio)}
          onScenario={(k) => { setScenario(k); setOwn(null); toMode("own", SWITCHED_OWN); }}
          onChange={(k, v) => { if (ownValues) { setOwn({ ...ownValues, [k]: v }); toMode("own", SWITCHED_OWN); } }} />
      </div>
      </FoldSection>
    </section>

    <FoldSection title="Year to year, guess the EPS and how it is worked out" line={rows[0]?.eps != null ? `EPS ${metrics.eps.fmt(rows[0].eps)} estimated in ${rows[0].y}` : "Compare two years; try your own guess"}>
    <section className="fcs-l3">
      <YearToYear years={all5} from={from ?? studio.latestFY ?? ""} to={to ?? lastH?.y ?? studio.latestFY ?? ""} onFrom={setFrom} onTo={setTo} metrics={metrics} fyEnd={studio.fyEnd} />
      <GuessEps base={latest?.eps ?? null} baseYear={latest?.y ?? null} target={lastH} guess={guess} onGuess={(v) => { setGuess(v); setRevealed(false); }} revealed={revealed}
        onReveal={(r) => { setRevealed(true); setLog((l) => [...l, r]); }} onAgain={() => { setRevealed(false); setGuess(null); }} log={log} />
      <EpsFormula row={rows[0]} latest={studio.eps?.latest ?? null} mine={mode === "own"} />
    </section>
    </FoldSection>

    <FoldSection title="Year by year" line={`${rows.length} estimated ${rows.length === 1 ? "year" : "years"} beside the reported ones`}>
    <YearTable s={studio} d={fc.data!} rows={rows} hoverYear={hoverYear} onHoverYear={setHoverYear} mine={mode === "own"} onCsv={download} />
    </FoldSection>

    <FoldSection title="Growth model" line="How revenue and profit growth fade over the years">
    <GrowthModel horizon={horizon} model={{ revenue: modelOf.revenue.data, profit: modelOf.profit.data }} mine={{ revenue: ownOf("revenue") ? mineOf.revenue.data : undefined, profit: ownOf("profit") ? mineOf.profit.data : undefined }}
      own={rates} loading={modelOf.revenue.isLoading || modelOf.profit.isLoading} note={mode === "all" && switched === SWITCHED_ALL ? SWITCHED_ALL_HERE : null}
      onRate={(k, key, v) => { if ((rates[k][key] ?? null) !== v) toMode("all", SWITCHED_ALL); setRates((r) => { const n = { ...r[k] }; if (v == null) delete n[key]; else n[key] = v; return { ...r, [k]: n }; }); }}
      onReset={(k) => setRates((r) => ({ ...r, [k]: {} }))} />
    </FoldSection>

    <FoldSection title="Scenario planner" line="Work out your own case, line by line">
    <div className="olv fcs-sp"><ScenarioPlanner sym={sym} isLender={studio.isLender} name={studio.name} statement={studio.statement} /></div>
    </FoldSection>

    <FoldSection title="About the model, and questions" line="The method, its limits and its record">
    <section className="fcs-lf">
      <ModelNote s={studio} d={fc.data!} metric={metric} H={H} />
      <Questions />
    </section>
    </FoldSection>
    <Disclaimer text={`Built from the company’s reported annual results (${studio.statement}). ${studio.disclaimer} Information only, not investment advice.`} />
  </>);
}
