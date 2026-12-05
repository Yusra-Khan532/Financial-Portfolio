// What a plan below Gold sees at /advanced-score-screener: an explanation, a static example (sample markup, no real figures) and the benefits.
// Nothing here reads the universe, so no Prism value reaches the browser of a plan that does not include it.
import { Gate } from "../Gate";
import { Icon } from "../../lib/icons";
import { useUI } from "../../lib/ui";
import { LockedPresets } from "./presets/LockedPresets";
import { MINUS } from "../../lib/format";
import "../../styles/scorescreen.css";
import { ADVANCED_DESC, ScreenerHead } from "./ScreenerHead";
import { useScreenerDateLine } from "../../lib/proscreen";
import { FUND_PART_NAME } from "../../lib/prismNames";
import { PLAN_FOR_PRISM } from "../../lib/planGates";

const POINTS = [
  "The FinLit Prism score with its rating word for every listed company",
  "Four financial-health parts, each 0 to 100: Growth & Profitability, Valuation, Quality, Risk",
  "Short-term and long-term technical views, from " + MINUS + "100 to +100",
  "Filters, quick views, compare and watchlist",
];
/** Invented companies and numbers, only to show the shape of the page. */
const SAMPLE: { n: string; sector: string; z: number; w: string; p: [number, number, number, number]; st: [string, string]; lt: [string, string] }[] = [
  { n: "Example Company A", sector: "Sector one", z: 82, w: "Strong", p: [78, 64, 85, 71], st: ["Uptrend", "+31"], lt: ["Uptrend", "+24"] },
  { n: "Example Company B", sector: "Sector two", z: 68, w: "Healthy", p: [66, 52, 74, 80], st: ["Sideways", "+6"], lt: ["Uptrend", "+22"] },
  { n: "Example Company C", sector: "Sector one", z: 54, w: "Average", p: [58, 45, 60, 49], st: ["Downtrend", MINUS + "28"], lt: ["Sideways", MINUS + "4"] },
  { n: "Example Company D", sector: "Sector three", z: 41, w: "Weak", p: [40, 70, 38, 35], st: ["Sideways", MINUS + "9"], lt: ["Downtrend", MINUS + "33"] },
];
const tone = (v: number) => (v >= 70 ? "hi" : v >= 50 ? "mid" : "lo");

export function AdvancedUpgrade() {
  const { upgrade } = useUI();
  const date = useScreenerDateLine();
  return (
    <>
      <div className="wrap scr-wrap" style={{ paddingTop: 22 }}>
        {/* task #542 (item 18): the screener family's header, as on the Gold view: the three screener pills and the one date line. Task #327: the
            same one line as the Gold view, plus the plan it is part of; "Unlock with Gold" and "Compare plans" are in the card below. */}
        <ScreenerHead title="Advanced stock screener" tier={PLAN_FOR_PRISM} desc={<>{ADVANCED_DESC} Part of the Gold plan.</>} date={date} />
        <div className="sx-up">
          <div className="sx-ex-h"><span className="tier gold">Example</span><span className="muted">Sample companies and figures, only to show the layout. Not real data.</span></div>
          <Gate tier={PLAN_FOR_PRISM} title="Advanced stock screener" points={POINTS}>
            <section className="card sx-ex" aria-label="Example of the advanced stock screener">
              <div className="scr-tw"><table className="scr-t ss-t sx-t">
                <caption className="sr">Example of the advanced stock screener with invented companies</caption>
                <thead><tr><th scope="col">Company</th><th scope="col">Prism</th><th scope="col">{FUND_PART_NAME}</th><th scope="col">Valuation</th><th scope="col">Quality</th><th scope="col">Risk</th><th scope="col">Short-term technical</th><th scope="col">Long-term technical</th></tr></thead>
                <tbody>{SAMPLE.map((r) => (
                  <tr key={r.n}>
                    <td className="stick"><span className="co"><span><b>{r.n}</b><small>{r.sector}</small></span></span></td>
                    <td className="pzs-c"><span className="pzs"><span className={"ssp pzs-n " + tone(r.z)}>{r.z}</span><span className="pzs-l"><b className={tone(r.z)}>{r.w}</b></span></span></td>
                    {r.p.map((v, i) => <td key={i} className="ss-pc"><span className={"ssp pzs-n " + tone(v)}>{v}</span></td>)}
                    <td><span className="pzs-w"><b>{r.st[0]}</b><small>{r.st[1]}</small></span></td><td><span className="pzs-w"><b>{r.lt[0]}</b><small>{r.lt[1]}</small></span></td>
                  </tr>))}</tbody>
              </table></div>
            </section>
          </Gate>
          <LockedPresets />
          <section className="card sx-ben">
            <h2>What Gold adds</h2>
            <ul>{POINTS.map((p) => <li key={p}><Icon name="check" /><span>{p}</span></li>)}</ul>
            <p className="muted">It describes financial health and price trend from filings and prices. Information only, not advice.</p>
            <button type="button" className="btn primary" onClick={() => upgrade(PLAN_FOR_PRISM, "The Advanced stock screener is part of Gold.")}>Unlock with Gold <Icon name="arrow" /></button>
          </section>
        </div>
      </div>
    </>
  );
}
