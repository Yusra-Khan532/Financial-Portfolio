// Task #665 (search stage S5, the tool template): /calculators and /methodology, two hubs that answered 404 in the audit of 13 Dec 2026.
// Calculators: lib/nav.ts's "calc" group (the menu's own list), each with the method its page writes out (content/hubs.ts). Methodology: the
// public pages that explain how FinLit works something out. The tiles are the All tools tiles (styles/all-tools.css); backend/finlit/seo_pages.py
// gives crawlers the same lines.
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { MENU } from "../lib/nav";
import { useDocTitle } from "../lib/title";
import { usePlanLocked } from "../components/Gate";
import { CALC_METHOD, METHOD_GROUPS, PRISM_NOTE } from "../content/hubs";
import "../styles/all-tools.css";
import "../styles/hubs.css";

const DISCLAIMER = "Information only, not investment advice. FinLit describes companies and markets; it does not recommend.";

export function CalculatorsHubPage() {
  useDocTitle("Calculators", "Every FinLit calculator, from P/E and DCF to SIP, Sharpe and Sortino, with the formula each one uses.");
  const goldLocked = usePlanLocked("gold");
  const calc = MENU.find((g) => g.id === "calc");
  return (
    <div className="atl hub wrap">
      <div className="atl-h"><h1 className="ui-title">Calculators</h1><p>Every FinLit calculator, with the method each one writes out on its page.</p></div>
      <section className="atl-g" aria-label="Calculators">
        <div className="atl-grid hub-grid">
          {(calc?.items ?? []).map((it) => (
            <Link key={it.to} to={it.to} className="atl-t hub-t">
              <span className="atl-i"><Icon name={it.icon} /></span><b>{it.label}</b><small className="atl-s">{it.sub}</small>
              {CALC_METHOD[it.to] && <span className="hub-m">{CALC_METHOD[it.to]}</span>}
              {it.gold && goldLocked ? <em className="atl-tag gold"><Icon name="lock" />Gold</em> : null}
            </Link>
          ))}
        </div>
      </section>
      <p className="hub-more">How FinLit works out its scores, labels and readings: <Link to="/methodology">Methodology</Link>.</p>
      <p className="atl-disc">{DISCLAIMER}</p>
    </div>
  );
}

export function MethodologyHubPage() {
  useDocTitle("Methodology", "How FinLit works things out: the pages that explain its scores, labels, sector readings, Global Desk and calculators.");
  return (
    <div className="atl hub wrap">
      <div className="atl-h"><h1 className="ui-title">Methodology</h1><p>The pages where FinLit explains how it works something out, each open to every visitor.</p></div>
      {METHOD_GROUPS.map((g) => (
        <section key={g.title} className="atl-g" aria-label={g.title}>
          <h2>{g.title}</h2>
          <div className="atl-grid hub-grid">
            {g.items.map((it) => (
              <Link key={it.to} to={it.to} className="atl-t hub-t"><b>{it.name}</b><span className="hub-m">{it.line}</span></Link>
            ))}
          </div>
        </section>
      ))}
      <p className="hub-more">{PRISM_NOTE}</p>
      <p className="atl-disc">{DISCLAIMER}</p>
    </div>
  );
}
