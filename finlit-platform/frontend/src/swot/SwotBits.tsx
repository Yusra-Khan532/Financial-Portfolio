// Task #551: the AI summary outside the portfolio pages. SwotStrip: "In your portfolio" on a Fund page or Stock page, the member's own SWOT lines about
// that scheme or stock (nothing when they hold it without a line, or do not hold it). SwotTile: the Dashboard tile, the headline and the top
// "Worth reviewing first" item, linking to the card. Both read the same cached summary as the card; neither shows to a visitor or in the demo.
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { useUIMaybe } from "../lib/ui";
import { PLAN_FOR_FUND_PORTFOLIO, PLAN_FOR_PORTFOLIO } from "../lib/planGates";
import { QUAD_ONE, dayText, pageOf, readGoal, useSwot, type Point, type SwotKind } from "./api";
import { QUAD_ICON, Sentence, useSwotAllowed, useSwotView } from "./AiSummaryCard";
import "./swot.css";

const PAGE: Record<SwotKind, string> = { mf: "/mf-portfolio", eq: "/holdings", combined: "/my-investments", etf: "/etf-portfolio" };

/** The points of a summary about one fund (its code, alone or in a pair) or one stock. */
export function linesFor(points: Record<string, Point[]>, own: { code?: number; symbol?: string }): Point[] {
  const out: Point[] = [];
  for (const q of ["S", "W", "O", "T"]) {
    for (const p of points[q] ?? []) {
      const r = p.ref;
      if (!r) continue;
      if (own.code !== undefined && ((r.kind === "fund" && r.code === own.code) || (r.kind === "pair" && r.codes?.includes(own.code)))) out.push(p);
      if (own.symbol && r.kind === "stock" && r.symbol === own.symbol) out.push(p);
    }
  }
  return out;
}

export function SwotStrip({ code, symbol, wrap }: { code?: number; symbol?: string; /** a class for a box around the strip (the Stock page has no page-width box under its header) */ wrap?: string }) {
  const ui = useUIMaybe();
  const kind: SwotKind = code !== undefined ? "mf" : "eq";
  const plan = ui?.has(kind === "mf" ? PLAN_FOR_FUND_PORTFOLIO : PLAN_FOR_PORTFOLIO) ?? false;
  const allowed = useSwotAllowed() && plan && (code !== undefined || !!symbol);
  const q = useSwot(kind, readGoal(), allowed);
  if (!allowed || !q.data || q.data.status === "empty") return null;
  const lines = linesFor(q.data.points, { code, symbol });
  if (!lines.length) return null;
  const strip = (<section className="card aisw-strip" aria-labelledby="aisw-strip-h">
      <h2 id="aisw-strip-h"><Icon name="spark" />In your portfolio</h2>
      <ul>{lines.map((p) => <li key={p.id}><span className={`aisw-tag aisw-c-${p.quadrant}`}><Icon name={QUAD_ICON[p.quadrant]} />{QUAD_ONE[p.quadrant]}</span>
        <span><Sentence text={p.text} point={p.ref?.kind === "pair" ? p : null} /> <small className="aisw-src">{p.how.source ?? "FinLit"}{dayText(p.asOf) ? `, ${dayText(p.asOf)}` : ""}</small></span></li>)}</ul>
      <p className="aisw-strip-f"><Link to={`${PAGE[kind]}#ai-summary`}>Your full AI summary →</Link> <span>{q.data.disclaimer}</span></p>
    </section>);
  return wrap ? <div className={wrap}>{strip}</div> : strip;
}

export function SwotTile() {
  const ui = useUIMaybe();
  const mf = ui?.has(PLAN_FOR_FUND_PORTFOLIO) ?? false, eq = ui?.has(PLAN_FOR_PORTFOLIO) ?? false;
  const allowed = useSwotAllowed() && (mf || eq);
  const { kind, q } = useSwotView(mf && eq ? "combined" : mf ? "mf" : "eq", allowed);
  if (!allowed || !q.data) return null;
  const s = q.data, top = s.review[0];
  const to = `${PAGE[kind]}#ai-summary`;
  return (
    <section className="card aisw-tile" aria-labelledby="aisw-tile-h">
      <h2 id="aisw-tile-h"><Icon name="spark" />AI portfolio summary</h2>
      {s.status === "empty" ? <p>{s.message ?? "Add your holdings to get a summary."}</p> : <>
        <p className="aisw-hl">{s.headline}</p>
        {top && <p className="aisw-tile-r"><b>Worth reviewing first:</b> <Sentence text={top.text} /> <Link to={pageOf(top.page, top.ref).to}>{pageOf(top.page, top.ref).label} →</Link></p>}
      </>}
      <p className="aisw-strip-f"><Link to={to}>Open the summary →</Link> <span>{s.disclaimer}</span></p>
    </section>
  );
}
