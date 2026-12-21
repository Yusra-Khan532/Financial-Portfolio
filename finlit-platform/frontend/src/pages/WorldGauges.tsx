// FinLit gauges (/world/gauges; Global Desk Part 26, task #581, docs/WORLD.md D45-D48): one tile per gauge FinLit works out itself from public
// sources (overnight India signal, Indian ADR premium, the dollar gauge, the India import basket, shipping-lane stress and the Nifty 50's realised
// volatility), each with its figure, as-of date, "Computed by FinLit from <sources>", the latest day's sum and, opened by the reader, every input,
// the method and the history. The gauges not built yet are listed with the reason. Public, for every plan (D4). The address /world/gauges#<id>
// opens that gauge's method (the link every tile carries). Data: lib/gauges.ts. Tile: components/world/GaugeTile.tsx. Styles: styles/world.css.
import { useEffect } from "react";
import { Link, useLocation } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { GaugeTile } from "../components/world/GaugeTile";
import { COMPANY } from "../content/site";
import { useGauges } from "../lib/gauges";
import { useDocTitle } from "../lib/title";
import { withFixed } from "../lib/pageDisclaimer";
import "../styles/world.css";

export const GAUGES_LINE = "Gauges FinLit works out itself from public sources: how India's shares traded overnight in New York, the dollar, India's import prices, shipping lanes and how much the Nifty 50 moves. Each shows its inputs, so any day can be checked by hand.";
export const GAUGES_HEAD = "Gauges FinLit works out from public sources, each with its inputs to check.";   // task #631: the header's line, two lines on a phone; the full sentence above stays the page's search description

export function WorldGaugesPage() {
  useDocTitle("FinLit gauges", GAUGES_LINE);
  const q = useGauges();
  const { hash } = useLocation();
  const target = decodeURIComponent(hash.replace(/^#/, ""));
  const gauges = q.data?.gauges || [];
  const shown = gauges.filter((g) => g.value != null).length;
  useEffect(() => {
    if (!target || !gauges.length) return;
    const el = document.getElementById(target);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [target, gauges.length]);

  return (
    <div className="wrap wd">
      <PageHeader plan="free" title="FinLit gauges" art="macro" description={GAUGES_HEAD} links={["/world/sources", "/markets", "/macro"]} learn={false} />
      {q.isLoading ? <div className="skeleton" style={{ height: 320 }} />
        : q.isError ? <div className="formerr" role="alert">The gauges could not be loaded. Please try again shortly.</div>
        : (
          <div className="wd-grid">
            <div className="wd-main">
              <div className="wd-sec-head">
                <h2>The gauges</h2>
                <p>{shown} of {gauges.length} have a figure now. Each is worked out by FinLit, not published by the sources it names; a blank one says why.</p>
              </div>
              <div className="wd-g-list">
                {gauges.map((g) => <GaugeTile key={g.id} g={g} open={target === g.id} />)}
              </div>
              {!!q.data?.planned.length && (
                <section className="card wd-box wd-g-planned" aria-labelledby="wd-gp-h">
                  <h2 id="wd-gp-h">Coming</h2>
                  <ul>
                    {q.data.planned.map((p) => <li key={p.id}><span className="wd-pill wd-pill-s wd-t-idle"><i aria-hidden="true" />Coming</span><b>{p.label}</b><span>{p.why}</span></li>)}
                  </ul>
                </section>)}
            </div>
            <aside className="wd-side">
              <section className="card wd-box" aria-labelledby="wd-gh-h">
                <h2 id="wd-gh-h">How to read a gauge</h2>
                <p>The large figure is the latest one; beside it, the change from the figure before. "As of" is the day the inputs describe, not the day FinLit worked it out.</p>
                <p>"How it is computed" writes the sum out with that day's inputs. Open it for each input, the method, the sources and the history; any stored day can be worked out again.</p>
                <p>A dash means an input is missing or too old; the reason is shown, and nothing is filled in.</p>
              </section>
              <section className="card wd-box" aria-labelledby="wd-gs-h">
                <h2 id="wd-gs-h">Where the inputs come from</h2>
                <p>Every source a gauge reads is in the Global Desk's register, with its delay, its credit line and whether it is working now.</p>
                <Link className="wd-mail" to="/world/sources">Global Desk sources</Link>
              </section>
              <section className="card wd-box" aria-labelledby="wd-gr-h">
                <h2 id="wd-gr-h">Report a problem</h2>
                <p>If a figure, an input or a credit line looks wrong, write to us with the gauge and the day. A person reads every message; we usually reply within one working day.</p>
                <a className="wd-mail" href={`mailto:${COMPANY.email}?subject=${encodeURIComponent("FinLit gauges: report a problem")}`}>{COMPANY.email}</a>
              </section>
              <p className="wd-disc">{withFixed(q.data?.disclaimer)}</p>
            </aside>
          </div>)}
    </div>
  );
}
