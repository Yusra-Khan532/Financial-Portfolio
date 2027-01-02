// Task #546 (the team, 6 Dec 2026: "this report shall be applied to everything that is opened via mutual fund and mutual fund screener"): the mutual
// fund scheme report of the FinLit-MF-Report pack, at /funds/<code>, the page every row of the Mutual Funds list, the MF screener and every other fund
// link opens. Top to bottom: the header card (fund house, name, chips, NAV and its day change, actions, codes, NAV since launch), the band (score, 1, 3
// and 5 years, expense, fund size, risk-o-meter), at a glance, the AUM watch (task #497, unchanged), the numbered section bar and the nine sections,
// then the disclaimer. Every figure is the site's own data with its source and date; a blank says why; the score is Gold's and is never estimated.
import { NavDate } from "../NavDate";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, Navigate, useLocation, useParams } from "react-router";
import { Icon } from "../../lib/icons";
import { useUI } from "../../lib/ui";
import { useAuthMaybe } from "../../lib/auth";
import { visits } from "../../lib/recentVisits";
import { useDocTitle } from "../../lib/title";
import { useKeptText } from "../../components/KeptText";
import { dateIN, nf } from "../../lib/format";
import { categoryShort, etfAddress, navFull, navText, rememberName } from "../../lib/mf";
import { displayName } from "../../lib/displayName";
import { useFundWishlist, WISH_MAX } from "../../lib/fundWishlist";
import { croreOfText, croreText, glancePoints, ordinal, pctOfText, pctS, pctU, romLevel, toneOf } from "../../lib/mfReport";
import { AumWatchPanel, useAumWatch } from "../AumWatch";
import { SwotStrip } from "../../swot/SwotBits";
import { AiSwotCard } from "./AiSwot751";
import { AmcMark } from "../SimilarFunds";
import { HouseLink } from "../FundHouses";
import { planLabel } from "../Bits";
import { ScoreAlertButton } from "../ScoreAlertButton";
import { AreaChart } from "./charts";
import { fact, useReport, type Report } from "./data";
import { GTip, LockIcon, Ring, Seg, BAND_COLOR, labelCls, tip } from "./ui";
import { ScoreSec, TrendSec, ReturnsSec, RiskSec, CostSec, peekScore, peekTrend, peekReturns, peekRisk, peekCost } from "./sectionsA";
import { GlobalLinksSlot } from "../../components/world/GlobalLinksSlot";
import { HoldingsSec, MovesSec, CompareSec, FactsSec, Disclaimer, FundFaqLine, peekHoldings, peekMoves, peekCompare, peekFacts } from "./sectionsB";
import "../../styles/mfreport546.css";
import "../../styles/mfaudit624b.css";   // task #624 (MF-21): the glance points fill their row
import "../../styles/mfaudit624c.css";   // task #624 part 3 (MF-19, MF-20): the NAV chart tip and the stats strip
import "../../styles/mfreport660s.css";   // task #660 part S: the figures' i, the selected chip black, pinned first columns and one-row chips on a phone
import "../../styles/mfreport751.css";   // task #751: the section bar dark in light mode (A2), the questions block at the foot (A3)
import { Info } from "../../components/Info";
import { AddAlertButton, useAlertsV2 } from "../../alerts2/AddAlert";   // task #958
import { MF_TIP } from "../../lib/mfTips";
import type { Glossary } from "../../lib/api";

/** The figures of the report that several parts share. */
export function figures(r: Report) {
  const { d, me, own } = r;
  const idcw = d.optionClass !== "Growth";
  const ret = (k: "1y" | "3y" | "5y") => (idcw ? d.growthReturns?.[k === "1y" ? "r1y" : k === "3y" ? "r3y" : "r5y"] ?? null : d.returns[k].value);
  const retWhy = (k: "1y" | "3y" | "5y") => (idcw ? (d.growthReturns ? "Not worked out for the Growth option yet." : d.growthReturnsWhy || "No Growth option of this fund and plan is on file.") : d.returns[k].why || d.returnsNote || "Not enough NAV history.");
  const growthRow = (plan: string) => own.find((x) => x.plan === plan && x.optionClass === "Growth" && x.active) || own.find((x) => x.plan === plan && x.optionClass === "Growth");
  const terOf = (plan: string) => growthRow(plan)?.ter ?? own.find((x) => x.plan === plan && x.ter != null)?.ter ?? pctOfText(String(fact(r.facts, plan === "Direct" ? "terDirect" : "terRegular").v ?? "")) ?? null;
  const ter = me?.ter ?? terOf(d.plan);
  const aum = me?.aum ?? croreOfText(String(fact(r.facts, "aum").v ?? ""));
  const rom = fact(r.facts, "riskometer");
  // how much it fell in similar funds' falling months, as a share of their fall: the score's own figure where the score is shown (so the glance, the peek
  // and section 04 agree), else the list's public figure (last 3 years, month-end NAVs)
  const mDown = r.score && !r.score.locked ? r.score.metrics?.find((m) => m.id === "DOWN_CAPTURE" && m.own != null && m.peer != null && m.peer !== 0) ?? null : null;
  const dc = mDown ? Math.abs((mDown.own as number) / (mDown.peer as number)) * 100 : me?.x?.risk?.downCapture ?? null;
  return { idcw, ret, retWhy, ter, terOf, growthRow, aum, dc, rom: typeof rom.v === "string" ? rom.v : null, romWhy: rom.why, level: romLevel(typeof rom.v === "string" ? rom.v : null) };
}

const SECS = [
  { k: "score", short: "Score", title: "Mutual Fund Score" },
  { k: "trend", short: "Trend", title: "What changed" },
  { k: "returns", short: "Returns", title: "Returns" },
  { k: "risk", short: "Risk", title: "Risk" },
  { k: "cost", short: "Cost", title: "Cost and exit load" },
  { k: "portfolio", short: "Holdings", title: "What it invests in" },
  { k: "moves", short: "Changes", title: "This month’s moves" },
  { k: "compare", short: "Compare", title: "AMC and Non-AMC" },
  { k: "facts", short: "Facts", title: "Fund facts and data" },
] as const;
type SecKey = (typeof SECS)[number]["k"];
const OPEN: SecKey[] = ["score", "trend", "returns", "portfolio", "compare"];

export function FundReportPage() {
  const { id = "" } = useParams();
  const code = /^\d{1,7}$/.test(id) ? Number(id) : 0;
  const { q, report: r } = useReport(code);
  const d = q.data;
  const loc = useLocation();
  const kept = useKeptText(q, "this scheme");   // task #922: the server's own text until the data is in
  useDocTitle(d ? displayName(d.name) : kept.title ?? "Mutual fund", d ? `${displayName(d.name)}: NAV, returns, risk, cost, holdings and the Mutual Fund Score, from AMFI and the fund house's disclosure. Information only.` : undefined, d?.pageTitle);
  useEffect(() => { if (d?.code && !d.etfSymbol) visits.add({ k: "mf", id: String(d.code), name: d.name.replace(/\s*[-–(]\s*(direct|regular)\b.*$/i, ""), sub: d.amc }); }, [d?.code]); // eslint-disable-line react-hooks/exhaustive-deps

  if (d?.etfSymbol) return <Navigate replace to={etfAddress(d.etfSymbol, loc.search, loc.hash)} />;   // task #542 (item 14): an ETF has one page
  if (!code || (q.error && q.error.status === 404)) return <div className="msr"><div className="msr-state" role="alert"><h2>We could not find this scheme</h2><p className="msr-muted">No mutual fund scheme has the code “{id}”.</p><p className="msr-mt16"><Link className="msr-btn primary" to="/funds">Search all schemes</Link></p></div></div>;
  if (kept.view) return kept.view;
  if (q.error && !d) return <div className="msr"><div className="msr-state" role="alert"><h2>This scheme is unavailable right now</h2><p className="msr-muted">Please try again in a moment.</p><p className="msr-mt16"><button type="button" className="msr-btn" onClick={() => q.refetch()}>Try again</button></p></div></div>;
  if (q.isLoading || !r) return <div className="msr" aria-busy="true"><div className="msr-skel" style={{ height: 320 }} /><div className="msr-skel msr-mt16" style={{ height: 92 }} /><div className="msr-skel msr-mt16" style={{ height: 420 }} /></div>;
  return <Report r={r} key={r.d.code} />;
}

/** Task #922: every other live plan of the fund, each a link, under the fund's own lines (the server's page has the same list). The Growth options come first and the
 *  discontinued ones last; the first four show, the rest open. */
const PLANS_SHOWN = 4;
export function OtherPlans({ family }: { family: Report["d"]["family"] }) {
  const rank = (x: Report["d"]["family"][number]) => (/discontinued/i.test(x.option) ? 2 : x.optionClass === "Growth" ? 0 : 1);
  const live = family.filter((x) => x.active).sort((a, b) => rank(a) - rank(b)), words = live.map((x) => x.words || "");
  if (!live.length) return null;
  const said = live.map((x, i) => (words[i] ? words[i] + (words.filter((w) => w === words[i]).length > 1 ? ` (${x.code})` : "") : x.words === undefined ? `${x.plan} ${x.option}` : `Scheme code ${x.code}`));
  const link = (i: number) => <li key={live[i].code}><Link to={`/funds/${live[i].code}`}>{said[i]}</Link></li>;
  const rest = live.slice(PLANS_SHOWN).map((_, i) => link(i + PLANS_SHOWN));
  return (
    <nav className="msr-plans" aria-label="Other plans of this fund">
      <span>Other plans of this fund:</span><ul>{live.slice(0, PLANS_SHOWN).map((_, i) => link(i))}</ul>
      {rest.length > 0 && <details><summary>Show {rest.length} more</summary><ul>{rest}</ul></details>}
    </nav>);
}

function Report({ r }: { r: Report }) {
  const root = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState<Record<string, boolean>>(() => Object.fromEntries(SECS.map((s) => [s.k, OPEN.includes(s.k)])));
  const [on, setOn] = useState<SecKey>("score");
  const loc = useLocation();
  // task #624 (the Mutual funds QA audit, MF-23): the picked section is marked at once and kept marked until the reader scrolls; while charts and
  // tables above it finish drawing (they grow after the jump, which left the section 130px lower and the one above it marked), it is put back in place
  const hold = useRef<string | null>(null);
  const go = useCallback((k: string) => {
    setOpen((o) => ({ ...o, [k]: true }));
    if (SECS.some((s) => s.k === k)) { hold.current = k; setOn(k as SecKey); }
    const until = Date.now() + 1200;
    const place = () => {
      const el = document.getElementById("s-" + k); if (!el) return;
      const off = el.getBoundingClientRect().top - (parseFloat(getComputedStyle(el).scrollMarginTop) || 0);
      if (Math.abs(off) > 4 && !(off > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 2)) el.scrollIntoView({ block: "start" });
      if (hold.current === k && Date.now() < until) requestAnimationFrame(place);
    };
    requestAnimationFrame(place);
  }, []);
  // an address with a section (#fd-score from older links, or #s-score) opens that section
  useEffect(() => {
    const h = loc.hash.replace(/^#(fd-|s-)?/, "");
    const k = h === "chart" ? "returns" : h === "plans" ? "compare" : h === "holdings" ? "portfolio" : h === "about" ? "facts" : h;
    if (SECS.some((s) => s.k === k)) go(k);
  }, [loc.hash, go]);
  // the section bar follows the reader (scroll-spy)
  useEffect(() => {
    const spy = () => {
      if (hold.current) return;   // MF-23: a picked section stays marked until the reader scrolls
      let cur: SecKey = "score";
      for (const s of SECS) { const el = document.getElementById("s-" + s.k); if (el && el.getBoundingClientRect().top < 180) cur = s.k; }
      if (innerHeight + scrollY >= document.body.scrollHeight - 4) cur = "facts";
      setOn(cur);
    };
    const mine = () => { hold.current = null; };   // the reader's own wheel, touch or key ends the hold
    addEventListener("scroll", spy, { passive: true });
    for (const t of ["wheel", "touchstart", "keydown"] as const) addEventListener(t, mine, { passive: true });
    return () => { removeEventListener("scroll", spy); for (const t of ["wheel", "touchstart", "keydown"] as const) removeEventListener(t, mine); };
  }, []);
  const barRef = useRef<HTMLElement>(null);
  useEffect(() => { const b = barRef.current?.querySelector<HTMLElement>(".on"); const p = barRef.current; if (b && p && p.scrollWidth > p.clientWidth) p.scrollLeft = b.offsetLeft - p.clientWidth / 2 + b.offsetWidth / 2; }, [on]);

  const aumWait = useAumWatch(r.d.code).isPending;   // task #918: the panel's room is kept while it loads (mfreport546.css .is-wait)
  const avg = fact(r.facts, "aum");
  const f = figures(r);
  const peeks: Record<SecKey, string> = {
    score: peekScore(r), trend: peekTrend(r), returns: (f.idcw ? "Growth option: " : "") + peekReturns(r), risk: peekRisk(r), cost: peekCost(r),
    portfolio: peekHoldings(r), moves: peekMoves(r), compare: peekCompare(r), facts: peekFacts(r),
  };
  const body: Record<SecKey, ReactNode> = {
    score: <ScoreSec r={r} />, trend: <TrendSec r={r} />, returns: <ReturnsSec r={r} />, risk: <RiskSec r={r} />, cost: <CostSec r={r} />,
    portfolio: <><HoldingsSec r={r} /><GlobalLinksSlot kind="fund" id={String(r.d.code)} /></>,   // task #647: Global Desk Part 18 (D115)
    moves: <MovesSec r={r} />, compare: <CompareSec r={r} />, facts: <FactsSec r={r} />,
  };
  return (
    <div className="msr" ref={root} data-report="mf">
      <p className="msr-back"><Link to="/funds">← All mutual fund schemes</Link><HouseLink amc={r.d.amc} /></p>
      <Header r={r} go={go} />
      <Notes r={r} />
      <Glance r={r} go={go} />
      <div className={"msr-aum" + (aumWait ? " is-wait" + (r.me?.aumWatch ? " row961" : "") : "")}><AumWatchPanel code={r.d.code} avg={avg.v != null ? { value: String(avg.v), note: avg.note || undefined } : undefined} /></div>{/* task #497; #961, fix 8: an unusual move is one closed row, here under the glance notes */}
      <SwotStrip code={r.d.code} />{/* task #551: "In your portfolio", the member's own AI summary lines about this fund */}
      <AiSwotCard code={r.d.code} />{/* task #751 A1: the AI summary (SWOT), read from the nightly job's store; hidden when there is none */}
      <nav className="msr-secbar" aria-label="All sections" ref={barRef}>
        {SECS.map((s, i) => <button type="button" key={s.k} className={on === s.k ? "on" : ""} aria-current={on === s.k ? "true" : undefined} onClick={() => go(s.k)}><i>{String(i + 1).padStart(2, "0")}</i>{s.short}</button>)}
      </nav>
      <select className="msr-jump" aria-label="Jump to a section" value={on} onChange={(e) => { if (e.target.value) go(e.target.value); }}>
        {SECS.map((s, i) => <option key={s.k} value={s.k}>{String(i + 1).padStart(2, "0")} {s.title}</option>)}
      </select>
      <div className="msr-toolbar"><span className="msr-tiny">Tap a heading to open or close that section.</span>
        <span className="msr-chips"><button type="button" className="msr-btn msr-sm" onClick={() => setOpen(Object.fromEntries(SECS.map((s) => [s.k, true])))}>Open all</button><button type="button" className="msr-btn msr-sm" onClick={() => setOpen(Object.fromEntries(SECS.map((s) => [s.k, false])))}>Close all</button></span></div>
      <div>
        {SECS.map((s, i) => (
          <section className="msr-sec" id={"s-" + s.k} key={s.k} aria-labelledby={"h-" + s.k}>
            <details className="msr-secd" open={open[s.k]} onToggle={(e) => { const v = (e.currentTarget as HTMLDetailsElement).open; setOpen((o) => (o[s.k] === v ? o : { ...o, [s.k]: v })); }}>
              <summary><span className="msr-num">{String(i + 1).padStart(2, "0")}</span><h2 id={"h-" + s.k}>{s.title}</h2><span className="msr-peek">{peeks[s.k]}</span><span className="msr-chev" aria-hidden="true" /></summary>
              {open[s.k] && <div className="msr-secb" data-block={"sec-" + s.k}>{body[s.k]}</div>}
            </details>
          </section>))}
      </div>
      <Disclaimer r={r} />
      <FundFaqLine />{/* task #751 A3: the questions, apart from the nine sections, at the foot of the page */}
      <GTip root={root} />
    </div>
  );
}

function Header({ r, go }: { r: Report; go: (k: string) => void }) {
  const { d, score: s } = r;
  const f = figures(r);
  const { toast, upgrade } = useUI();
  const v2 = useAlertsV2();   // task #958
  const auth = useAuthMaybe();
  const wish = useFundWishlist();
  const bench = fact(r.facts, "benchmark");
  // the header chart: this option's NAV since its first NAV; a payout (IDCW) option shows its Growth option's (payouts lower the NAV)
  const src = f.idcw ? r.g : d;
  const all = src?.series.MAX;
  const since = all && all.t[0] > "2006-04-15" ? "since launch" : "since 2006";
  // task #624 MF-19: period chips on the header chart (1Y, 3Y, 5Y, All), only for the ranges on file; All (the whole history) is the default
  const hks = (["1Y", "3Y", "5Y", "MAX"] as const).filter((k) => src?.series[k] && src.series[k]!.v.length > 1);
  const [hk, setHk] = useState<(typeof hks)[number]>("MAX");
  const k = hks.includes(hk) ? hk : "MAX";
  const max = src?.series[k];
  const span = k === "MAX" ? since : `over ${({ "1Y": "1 year", "3Y": "3 years", "5Y": "5 years" } as const)[k]}`;
  const total = max && max.v.length > 1 ? (max.v[max.v.length - 1] / max.v[0] - 1) * 100 : null;
  const ch = d.change;
  const shown = !!s && !s.locked && s.final != null;
  const lockRoom = !s && r.scoreLoading && auth?.plan !== "gold";   // task #666: the Gold mark's room, so the buttons do not wrap again when the score's answer comes
  const med = s?.categoryMedian?.final ?? null;
  // task #660 part S (31-i3 to 31-i5): a figure's name may carry the shared i (tap, focus or hover; the hover-only data-tip stays for a missing figure's reason)
  const cell = (l: string, v: ReactNode, sub: ReactNode, cls = "", why?: string | null, g?: Glossary) => (
    <div {...(why ? tip(l, why) : {})}><span className="msr-fl">{l}{g && <Info g={g} />}</span>{v == null ? <b className="msr-muted" aria-label={`No figure. ${why || ""}`}>—</b> : <b className={cls}>{v}</b>}<span className="msr-fs">{v == null ? "no figure" : sub}</span></div>);
  const dirTer = f.terOf("Direct"), regTer = f.terOf("Regular");
  return (
    <div className="msr-hero">
      <div className="msr-htop">
        <div className="msr-hid">
          <div className="msr-who"><AmcMark amc={d.amc} /><span><Link to={`/funds?amc=${encodeURIComponent(d.amc)}`}>{d.amc}</Link><small>{d.categoryGroup}, {categoryShort(d.category)}</small></span></div>
          <h1 className="ui-title">{d.heading ?? displayName(d.name)}</h1>
          <ul className="msr-chips" aria-label="About this scheme" style={{ listStyle: "none" }}>
            <li><span className="msr-chip">{d.plan === "Unspecified" ? planLabel(d.plan, d.category) : `${d.plan} plan`}</span></li>
            <li><span className="msr-chip on">{d.option}</span></li>
            <li><span className="msr-chip">{d.schemeType}</span></li>
            <li><Link className="msr-chip" to={`/funds?category=${encodeURIComponent(d.category)}`}>{categoryShort(d.category)}</Link></li>
            {typeof bench.v === "string" && <li className="msr-chipline"><span className="msr-chip" {...tip("Benchmark", bench.source ? `Source\t${bench.source}` : null, bench.asOf ? `As of\t${dateIN(bench.asOf)}` : null)}>Benchmark: {bench.v}</span></li>}
            {!r.factsLoading && typeof bench.v !== "string" && <li className="msr-chipline"><span className="msr-chip" {...tip("Benchmark", bench.why)}>{r.facts ? "Benchmark: not on file" : "Benchmark: could not be loaded"}</span></li>}
            {r.factsLoading && <li className="msr-chipline room-kept" aria-hidden="true"><span className="msr-chip">Benchmark: NIFTY 500 TRI</span></li>}{/* task #918: its own line, last, from the first paint: a short, long or missing name moves nothing above it and no other chip */}
          </ul>
          <div className="msr-price"><b title={navFull(d.nav)}>{navText(d.nav)}</b><span>NAV{d.navDate ? <>, <NavDate as="span" date={d.navDate} latest={d.navLatest} active={d.active} /></> : ""}</span></div>
          {ch ? <span className="msr-chg"><b className={"msr-" + (toneOf(ch.pct) || "muted")}>{ch.abs > 0 ? "+" : ch.abs < 0 ? "−" : ""}₹{nf(Math.abs(ch.abs), 4)} ({pctS(ch.pct)})</b> <span>on {d.navDate ? dateIN(d.navDate) : "the latest NAV"}, against {ch.since ? dateIN(ch.since, { day: "numeric", month: "short" }) : "the NAV before it"}</span></span>
            : <span className="msr-chg"><span>{d.active ? "The previous NAV is not on file yet, so no day change is shown." : "This scheme has stopped publishing NAVs."}</span></span>}
          <div className="msr-actions">
            {/* task #660 (31-g1): opens Mutual fund compare with this fund in slot 1 (it used to scroll to "AMC and Non-AMC" far down the page) */}
            <Link className="msr-btn primary" to={`/funds/compare?ids=${d.code}`} onClick={() => rememberName(d.code, displayName(d.name))}>Compare mutual funds</Link>
            {shown ? <ScoreAlertButton code={s?.inherited?.code ?? d.code} name={displayName(d.name)} />
              : <button type="button" className="msr-btn" onClick={() => (s?.locked ? upgrade("gold", "Following the Mutual Fund Score is part of Gold.") : toast("This fund has no Mutual Fund Score to follow yet."))}>Follow score{s?.locked ? <span className="msr-lock"><LockIcon />Gold</span>
                : lockRoom && <span className="msr-lock room-kept" aria-hidden="true"><LockIcon />Gold</span>}</button>}
            <button type="button" className="msr-btn" aria-pressed={wish.has(d.code)} onClick={() => {
              const res = wish.toggle(d.code);
              toast(res === "added" ? "In your wishlist: see it under Mutual funds, Wishlist." : res === "removed" ? "Out of your wishlist." : res === "full" ? `Your wishlist keeps up to ${WISH_MAX} schemes. Remove one to add another.` : auth?.user ? "Could not change the wishlist right now." : "Sign in to keep a wishlist: it is free, and it follows you to every device.");
            }}><Icon name="star" />{wish.has(d.code) ? "In your wishlist" : "Add to wishlist"}</button>
            {v2 && <AddAlertButton kind="fund" code={String(d.code)} name={displayName(d.name)} className="msr-btn" />}{/* task #958 */}
          </div>
          <OtherPlans family={d.family} />
          <p className="msr-codes">{d.isin && <span>ISIN {d.isin}</span>}{d.isinReinvest && <span>Reinvestment ISIN {d.isinReinvest}</span>}<span>AMFI code {d.code}</span></p>
        </div>
        <figure className="msr-hchart">
          <figcaption><span>{f.idcw ? `NAV of the Growth option ${span}` : `NAV ${span}`}</span>{total != null && <b className={"msr-" + (toneOf(total) || "muted")}>{pctS(total)} in total</b>}
            {hks.length > 1 && <Seg value={k} label="Chart period" onChange={setHk} options={hks.map((x) => [x, x === "MAX" ? "All" : x] as [typeof x, string])} />}</figcaption>
          {max && max.v.length > 1
            ? <AreaChart t={max.t} v={max.v} hero zero={k === "MAX"} height={typeof window !== "undefined" && innerWidth < 720 ? 180 : typeof window !== "undefined" && innerWidth < 1100 ? 220 : 270}
              aria={`NAV ${span}, from ₹${nf(max.v[0], 2)} on ${dateIN(max.t[0])} to ₹${nf(max.v[max.v.length - 1], 2)} on ${dateIN(max.t[max.t.length - 1])}`} />
            : <p className="msr-empty">{f.idcw && !r.g ? "The Growth option of this fund and plan is not on file, so no NAV line is drawn for this payout option." : d.history.note || d.returnsNote || "No NAV history is loaded for this scheme yet."}</p>}
        </figure>
      </div>
      <div className="msr-band">
        {/* task #660 part S (31-i1): the score's i (what it is, one line per part) sits beside the score's button, not inside it */}
        <div className="msr-bsw">
        {shown ? (
          <button type="button" className="msr-bscore" onClick={() => go("score")}>
            <Ring score={s!.final} label={s!.label} size={76} stroke={8} color={BAND_COLOR[s!.label || ""] || "var(--msr-mint)"} />
            <span><span className="msr-fl">Mutual Fund Score</span><b className={labelCls(s!.label)}>{s!.label}</b>
              <span className="msr-fs">{s!.rank ? `${ordinal(s!.rank.rank)} of ${s!.rank.of}` : "Not ranked"}{med != null ? `, median ${med.toFixed(1)}` : ""}</span></span>
          </button>)
          : (
          <button type="button" className="msr-bscore" onClick={() => (s?.locked ? upgrade("gold", "The Mutual Fund Score is part of Gold.") : go("score"))}>
            <Ring score={null} label={null} size={76} stroke={8} color="var(--msr-mint)" />
            <span><span className="msr-fl">Mutual Fund Score</span>
              {s?.locked ? <><b><span className="msr-lock"><LockIcon />Gold</span></b><span className="msr-fs">Part of the Gold plan</span></>
                : r.scoreLoading ? <b className="msr-muted">…</b> : <><b className="msr-muted">Not scored</b><span className="msr-fs">{s?.reason ? "See section 01" : "No score for this fund"}</span></>}</span>
          </button>)}
          <Info g={MF_TIP.scoreParts} />
        </div>
        <div className="msr-bgrid">
          {cell("1 year", f.ret("1y") == null ? null : pctS(f.ret("1y")), f.idcw ? "Growth option" : "total", "msr-" + (toneOf(f.ret("1y")) || "muted"), f.ret("1y") == null ? f.retWhy("1y") : null)}
          {cell("3 years", f.ret("3y") == null ? null : pctS(f.ret("3y")), f.idcw ? "Growth option, a year" : "a year", "msr-" + (toneOf(f.ret("3y")) || "muted"), f.ret("3y") == null ? f.retWhy("3y") : null)}
          {cell("5 years", f.ret("5y") == null ? null : pctS(f.ret("5y")), f.idcw ? "Growth option, a year" : "a year", "msr-" + (toneOf(f.ret("5y")) || "muted"), f.ret("5y") == null ? f.retWhy("5y") : null)}
          {cell("Expense ratio", f.ter == null ? null : pctU(f.ter), d.plan === "Regular" && dirTer != null ? `Direct plan ${pctU(dirTer)}` : d.plan === "Direct" && regTer != null ? `Regular plan ${pctU(regTer)}` : "this plan", "", f.ter == null ? fact(r.facts, d.plan === "Direct" ? "terDirect" : "terRegular").why || "Not in AMFI's TER file for this scheme." : null, MF_TIP.ter)}
          {cell("Fund size", f.aum == null ? null : <>{croreText(f.aum)}<small> Cr</small></>, "average AUM", "", f.aum == null ? fact(r.facts, "aum").why || "Not in AMFI's AUM file for this scheme." : null, MF_TIP.fundSize)}
          <div {...(f.rom ? tip("SEBI risk-o-meter", `Level\t${f.level ?? "—"} of 6`, f.rom) : tip("SEBI risk-o-meter", f.romWhy || "Not in AMFI's file for this scheme."))}>
            <span className="msr-fl">Risk-o-meter<Info g={MF_TIP.riskometer} /></span>{f.rom ? <b>{f.rom}</b> : <b className="msr-muted">—</b>}
            {f.level ? <span className="msr-rommini" aria-hidden="true">{[1, 2, 3, 4, 5, 6].map((k) => <i key={k} className={k === f.level ? "on" : ""} />)}</span> : <span className="msr-fs">no figure</span>}
          </div>
        </div>
      </div>
    </div>
  );
}

function Notes({ r }: { r: Report }) {
  const { d } = r;
  const f = figures(r);
  const g = f.idcw ? d.family.find((x) => x.optionClass === "Growth" && x.plan === d.plan && x.active) || d.family.find((x) => x.optionClass === "Growth" && x.active) : null;
  return (<>
    {!d.active && <p className="msr-note warn msr-mt12" role="note"><span>This scheme has stopped publishing NAVs{d.navDate ? `; its last NAV is dated ${dateIN(d.navDate)}` : ""}. Matured, merged and closed schemes stay in AMFI's file.</span></p>}
    {d.history.source === "mirror" && <p className="msr-note msr-mt12" role="note"><span>{d.history.note}. AMFI's own history for this scheme is not loaded yet; the mirror's newest NAV was checked against AMFI's.</span></p>}
    {f.idcw && <div className="msr-note msr-mt16" role="note"><span>You are viewing a <b>payout (IDCW)</b> option. The score and the 1 to 5 year returns come from the Growth option of the same fund and plan, before payouts.</span>
      {g && <Link className="msr-btn msr-sm" to={`/funds/${g.code}`}>See the Growth option</Link>}</div>}
  </>);
}

function Glance({ r, go }: { r: Report; go: (k: string) => void }) {
  const f = figures(r);
  const sim = r.d.plan === "Direct" ? r.sim.Direct : r.sim.Regular;
  const pts = useMemo(() => glancePoints({
    downCapture: f.dc, ter: f.ter, terMedian: r.peers?.ter ?? null, plan: r.d.plan, fall: r.me?.fall3y ?? null, fallMedian: r.peers?.fall ?? null,
    r3: f.ret("3y"), r3Median: r.peers?.r3y ?? null, r5: f.ret("5y"), r5Median: r.peers?.r5y ?? null, r1: f.ret("1y"), r1Peers: sim.items.slice(0, 5).map((x) => x.r1y),
  }), [r, f, sim.items]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #918: while the medians load, one row of tiles keeps the room (a fund has one to three; the row is as tall with one)
  if (!pts.length && (r.ownLoading || sim.loading)) return <div className="msr-glance room-kept" aria-hidden="true"><button type="button" tabIndex={-1}><span className="msr-ic">✓</span><span><b>Expense ratio</b><small>Below the median of similar funds, by the same plan</small></span></button></div>;
  if (!pts.length) return <p className="msr-tiny msr-mt12">At a glance: none of this fund's figures stands far from similar funds' medians.</p>;
  return (
    <div className="msr-glance" aria-label="At a glance">
      {pts.map((p) => (
        <button type="button" key={p.title} className={p.tone === "watch" ? "w" : ""} onClick={() => go(p.go)}>
          <span className={"msr-ic" + (p.tone === "watch" ? " w" : "")} aria-hidden="true">{p.tone === "watch" ? "!" : "✓"}</span><span><b>{p.title}</b><small>{p.text}</small></span>
        </button>))}
    </div>
  );
}
