import { PageArt } from "../components/PageArt";
import { Link } from "react-router";
import { COFOUNDERS, COMPANY, FOUNDER, PILLARS, PRINCIPLES, REGISTERED } from "../content/site";
import { Icon } from "../lib/icons";
import { Reveal } from "../components/Reveal";
import { useDocTitle } from "../lib/title";
import "../styles/markethead660.css";   // task #660 (37-ph1): the title is 32 px on a phone
import { FaqAccordion } from "../components/PageFaqs";
import type { PageFaq } from "../content/pageFaqs";
import ASKED from "../content/aboutQuestions.json";   // task #784: what people ask about the company itself, the same words crawlers get
import TRUST from "../content/trust.json";   // task #679 (S11): the three trust pages, linked from About ("How we publish")

const QUESTIONS: PageFaq = { id: "about", title: "FinLit Ventures", section: "Company", routes: ["/about"], items: ASKED.questions };

export function About() {
  useDocTitle("About", "FinLit Ventures is a small Indian research and planning company. Meet Nishant Jain (IIT Kanpur, CFA Level I, NISM Research Analyst certificate) and read how we think.");
  return (
    <>
      <section className="pagehead mh660"><div className="aurora" style={{ opacity: 0.6 }} /><div className="wrap"><PageArt kind="about" /><div className="eyebrow">About FinLit</div><h1 className="ui-title ui-title--marketing">A small team that likes explaining things.</h1><p>FinLit is an Indian stock and mutual fund research platform: company filings explained in plain English.</p></div></section>
      <section className="sec" style={{ paddingTop: 16 }}><div className="wrap founder">
        <Reveal><img src={FOUNDER.photo} alt={`Portrait of ${FOUNDER.name}`} width="560" height="700" /></Reveal>
        <Reveal delay={100}><div className="eyebrow">Who leads the research</div><div className="sec-h" style={{ margin: "8px 0 0" }}><h2 className="ui-h2--marketing">{FOUNDER.name}</h2><p>{FOUNDER.role}</p></div><div className="cred">{FOUNDER.credentials.map((c) => <span className="chip gold" key={c}>{c}</span>)}</div><p className="muted">{FOUNDER.bio}</p><a className="btn" href={FOUNDER.linkedin} target="_blank" rel="noopener noreferrer">LinkedIn</a></Reveal>
      </div></section>
      <section className="sec" id="team"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">Our team</div><h2 className="ui-h2--marketing">The co-founders</h2></Reveal>
        <div className="cards3">{COFOUNDERS.map((p, i) => <Reveal key={p.name} delay={i * 60}><div className="feat" style={{ "--ac": `var(--c${i + 1})`, height: "100%" } as React.CSSProperties}><h3>{p.name}</h3><p>{p.role}</p><p className="muted">{p.background}</p></div></Reveal>)}</div>
      </div></section>
      <section className="sec alt"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">Our work</div><h2 className="ui-h2--marketing">What we work on</h2></Reveal>
        <div className="cards4">{PILLARS.map((p, i) => <Reveal key={p.title} delay={i * 60}><div className="feat" style={{ "--ac": `var(--c${i + 1})`, height: "100%" } as React.CSSProperties}><div className="fi"><Icon name={p.icon} /></div><h3>{p.title}</h3><p>{p.text}</p></div></Reveal>)}</div>
      </div></section>
      <section className="sec"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">How we work</div><h2 className="ui-h2--marketing">Three habits</h2></Reveal>
        <div className="cards3">{PRINCIPLES.map((p, i) => <Reveal key={p.title} delay={i * 70}><div className="feat" style={{ "--ac": "var(--gold)" } as React.CSSProperties}><span className="num">0{i + 1}</span><h3>{p.title}</h3><p>{p.text}</p></div></Reveal>)}</div>
        <div style={{ marginTop: 32, textAlign: "center" }}><Link className="btn primary lg" to="/why-we-exist">Why we started FinLit <Icon name="arrow" /></Link></div>
      </div></section>
      <section className="sec alt"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">How we publish</div><h2 className="ui-h2--marketing">Our standards</h2></Reveal>
        <div className="cards3">{TRUST.about.map((t, i) => <Reveal key={t.to} delay={i * 70}><Link className="feat" to={t.to} style={{ "--ac": `var(--c${i + 1})`, height: "100%", display: "block", color: "inherit", textDecoration: "none" } as React.CSSProperties}><h3>{t.label}</h3><p>{t.text}</p></Link></Reveal>)}</div>
      </div></section>
      {/* task #961 fix 6: who runs the site, from the one place that holds it (content/site.ts REGISTERED) */}
      <section className="sec"><div className="wrap"><div className="feat" style={{ "--ac": "var(--gold)" } as React.CSSProperties}>
        <h3 aria-level={2}>Who runs FinLit</h3>
        <p>{COMPANY.name} is run by {REGISTERED.name}. CIN {REGISTERED.cin}. Registered office: {REGISTERED.office}. Contact: <a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a>.</p>
      </div></div></section>
      <section className="sec"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">People ask</div><h2 className="ui-h2--marketing">Questions about FinLit Ventures</h2></Reveal>
        <FaqAccordion faq={QUESTIONS} openFirst bulk={false} />
      </div></section>
    </>
  );
}
