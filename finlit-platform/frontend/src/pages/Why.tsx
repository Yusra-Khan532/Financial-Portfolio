import { PageArt } from "../components/PageArt";
import { WHY } from "../content/site";
import { Icon } from "../lib/icons";
import { Reveal } from "../components/Reveal";
import { useDocTitle } from "../lib/title";
import "../styles/markethead660.css";   // task #660 (37-ph1): the title is 32 px on a phone

export function Why() {
  useDocTitle("Why we exist", "Many Indian investors have SIPs and stocks but no plan. Here is why we started FinLit and what we are trying to fix.");
  return (
    <>
      <section className="pagehead mh660"><div className="aurora" style={{ opacity: 0.6 }} /><div className="wrap"><PageArt kind="why" /><div className="eyebrow">Why we exist</div><h1 className="ui-title ui-title--marketing">Many people invest. Few have a plan.</h1><p>Here is why we started FinLit, in a few short paragraphs.</p></div></section>
      <section className="sec" style={{ paddingTop: 16 }}><div className="wrap">
        <Reveal><div className="hp-story">{WHY.story.map((t) => <p key={t}>{t}</p>)}</div></Reveal>
      </div></section>
      <section className="sec alt"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">Who we meet</div><h2 className="ui-h2--marketing">Three kinds of investor</h2></Reveal>
        <div className="cards3">{WHY.people.map((p, i) => <Reveal key={p.title} delay={i * 70}><div className="feat" style={{ "--ac": `var(--c${i + 1})` } as React.CSSProperties}><span className="num">{p.n}</span><div className="fi"><Icon name={p.icon} /></div><h3>{p.title}</h3><p>{p.text}</p></div></Reveal>)}</div>
      </div></section>
      <section className="sec"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">What we offer</div><h2 className="ui-h2--marketing">Four things we do</h2></Reveal>
        <div className="cards4">{WHY.suite.map((p, i) => <Reveal key={p.title} delay={i * 60}><div className="feat" style={{ "--ac": `var(--c${i + 1})` }as React.CSSProperties}><span className="num">{p.n}</span><h3>{p.title}</h3><p>{p.text}</p></div></Reveal>)}</div>
      </div></section>
      <section className="sec alt"><div className="wrap">
        <Reveal className="sec-h"><div className="eyebrow">How it usually goes</div><h2 className="ui-h2--marketing">Six steps, repeated</h2></Reveal>
        <div className="steps six">{WHY.loop.map((l, i) => <Reveal key={l} delay={i * 60} className="step"><div className="dot" style={{ fontFamily: "var(--serif)", fontSize: "var(--fs-20)" }}>{i + 1}</div><div><b>{l}</b></div></Reveal>)}</div>
        <div className="cards3" style={{ marginTop: 40 }}>{WHY.principles.map((p, i) => <Reveal key={p.title} delay={i * 70}><div className="feat" style={{ "--ac": "var(--gold)" } as React.CSSProperties}><h3>{p.title}</h3><p>{p.text}</p></div></Reveal>)}</div>
      </div></section>
    </>
  );
}
