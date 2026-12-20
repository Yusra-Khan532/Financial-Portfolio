// Task #679 (search pipeline S11): the trust pages of a money site. /editorial-policy, /corrections and /data-sources answered 404 on 12 Dec 2026.
// Each page is written from how FinLit really works (the code and docs named in content/trust.json's notes) and follows the About page's design: the
// page head with its art, then cards. The words live once in content/trust.json; backend/finlit/trust_pages.json is a byte-for-byte copy that gives
// crawlers and the Markdown copies the same words (backend/tests/test_trust_pages_679.py keeps the two equal). Describe, never advise.
import { Link } from "react-router";
import { PageArt } from "../components/PageArt";
import { Reveal } from "../components/Reveal";
import { useDocTitle } from "../lib/title";
import { panel } from "../lib/pageFeedback";
import { Icon } from "../lib/icons";
import TRUST from "../content/trust.json";
import "../styles/markethead660.css";
import "../styles/trust679.css";

export type TrustKey = "editorial-policy" | "corrections" | "data-sources";
type TrustPage = { eyebrow: string; h1: string; lead: string; title: string; description: string; sections: { heading: string; lines: string[] }[]; see: { to: string; label: string }[] };

export const TRUST_PAGES = TRUST.pages as Record<TrustKey, TrustPage>;
export const TRUST_LINKS: { to: string; label: string }[] = TRUST.links;
export const TRUST_NOTE: string = TRUST.note;
export const TRUST_ABOUT: { to: string; label: string; text: string }[] = TRUST.about;   // the About page's "How we publish" cards
const ART: Record<TrustKey, "about" | "contact" | "research"> = { "editorial-policy": "about", corrections: "contact", "data-sources": "research" };

function TrustPageView({ k }: { k: TrustKey }) {
  const pg = TRUST_PAGES[k];
  useDocTitle(pg.title, pg.description);
  return (
    <div className="tr679">
      <section className="pagehead mh660"><div className="aurora" style={{ opacity: 0.6 }} /><div className="wrap"><PageArt kind={ART[k]} /><div className="eyebrow">{pg.eyebrow}</div><h1 className="ui-title ui-title--marketing">{pg.h1}</h1><p>{pg.lead}</p></div></section>
      <section className="sec" style={{ paddingTop: 16 }}><div className="wrap">
        {k === "corrections" && (
          <div className="tr679-act">
            <button type="button" className="btn primary" aria-haspopup="dialog" onClick={() => panel.set("query")}><Icon name="bubble" />Raise a Query</button>
            <Link className="btn" to="/contact">Contact the team</Link>
          </div>
        )}
        <div className="tr679-grid">
          {pg.sections.map((s, i) => (
            <Reveal key={s.heading} delay={Math.min(i, 3) * 60}>
              <section className="feat tr679-card" aria-labelledby={`tr679-${k}-${i}`} style={{ "--ac": `var(--c${(i % 4) + 1})` } as React.CSSProperties}>
                <h2 id={`tr679-${k}-${i}`}>{s.heading}</h2>
                {s.lines.map((x) => <p key={x}>{x}</p>)}
              </section>
            </Reveal>
          ))}
        </div>
        <p className="tr679-see">See also: {pg.see.map((l, i) => <span key={l.to}>{i ? " · " : ""}<Link to={l.to}>{l.label}</Link></span>)}</p>
      </div></section>
      <section className="sec alt"><div className="wrap">
        <nav className="tr679-more" aria-label="How FinLit works">
          <div className="eyebrow">How FinLit works</div>
          <ul>{TRUST_LINKS.filter((l) => l.to !== `/${k}`).map((l) => <li key={l.to}><Link to={l.to}>{l.label}</Link></li>)}</ul>
        </nav>
        <p className="tr679-note">{TRUST_NOTE}</p>
      </div></section>
    </div>
  );
}

export const EditorialPolicyPage = () => <TrustPageView k="editorial-policy" />;
export const CorrectionsPage = () => <TrustPageView k="corrections" />;
export const DataSourcesPage = () => <TrustPageView k="data-sources" />;
