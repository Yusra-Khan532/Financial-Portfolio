// Task #709 (pack src/components/HelpSection.jsx): questions about the page, the tone scale and the disclaimer.
import { useState } from "react";
import { DISCLAIMER, DISCLAIMER_SHORT, FAQ } from "./content";
import { ToneMeter } from "./primitives";
import { TONES, TONE_ORDER } from "./tone";

export function HelpSection() {
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const [discOpen, setDiscOpen] = useState(false);
  return (
    <section className="ns-help" aria-label="About this page">
      <div className="ns-card ns-help__card">
        <h2 className="ns-h2">Questions about this page</h2>
        {FAQ.map((f, i) => {
          const open = openFaq === i;
          return (
            <div key={f.q} className="ns-faq">
              <button type="button" className="ns-faq__q" aria-expanded={open} aria-controls={"ns-faq-" + i} onClick={() => setOpenFaq(open ? null : i)}>
                {f.q}<span className="ns-acc ns-faq__sign" aria-hidden="true">{open ? "−" : "+"}</span>
              </button>
              {open && <p className="ns-faq__a" id={"ns-faq-" + i}>{f.a}</p>}
            </div>
          );
        })}
      </div>
      <div className="ns-card ns-help__card ns-scale">
        <h2 className="ns-h2">The tone scale</h2>
        {TONE_ORDER.map((k) => (
          <div key={k} className="ns-scale__row">
            <ToneMeter tone={k} animate={false} />
            <span className="ns-scale__name" style={{ color: TONES[k].color }}>{TONES[k].label}</span>
            <span className="ns-scale__desc">{TONES[k].desc}</span>
          </div>
        ))}
        <div className="ns-disclaimer">
          {DISCLAIMER_SHORT}{" "}
          <button type="button" className="ns-link" aria-expanded={discOpen} onClick={() => setDiscOpen((v) => !v)}>{discOpen ? "Less" : "Details"}</button>
          {discOpen && <span className="ns-disclaimer__more">{DISCLAIMER}</span>}
        </div>
      </div>
    </section>
  );
}
