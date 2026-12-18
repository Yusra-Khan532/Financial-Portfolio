// Task #709 (pack src/components/HelpSection.jsx): questions about the page, the tone scale and the disclaimer.
// Task #751 E3 (Chinmay Jain, 16 Dec 2026: "Move 'The tone scale' card to the top with a Hide button"): the tone scale is its own card, the first block
// under the page's header (NewsSentimentsPage), open on arrival; Hide folds it to one line, "The tone scale · Show ▾", which opens it again. Its four
// rows, the line under them and Details are word for word as before. The questions stay at the foot, now the whole width.
import { useId, useState } from "react";
import { DISCLAIMER, DISCLAIMER_SHORT, FAQ } from "./content";
import { ToneMeter } from "./primitives";
import { TONES, TONE_ORDER } from "./tone";

export function HelpSection() {
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  return (
    <section className="ns-help ns-help751" aria-label="About this page">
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
    </section>
  );
}

/** Task #751 E3: the tone scale card at the top, with Hide (default: shown). */
export function ToneScaleCard() {
  const [shown, setShown] = useState(true);
  const [discOpen, setDiscOpen] = useState(false);
  const id = useId();
  if (!shown) return (
    <div className="ns-card ns-scale751 is-folded">
      <button type="button" className="ns-scale751__bar" aria-expanded={false} aria-controls={id} onClick={() => setShown(true)}>
        <span className="ns-h2">The tone scale</span><span className="ns-scale751__act">Show ▾</span>
      </button>
    </div>
  );
  return (
    <section id={id} className="ns-card ns-help__card ns-scale ns-scale751" aria-labelledby={id + "h"}>
      <div className="ns-scale751__head">
        <h2 className="ns-h2" id={id + "h"}>The tone scale</h2>
        <button type="button" className="ns-scale751__act" aria-expanded={true} aria-controls={id} onClick={() => setShown(false)}>Hide ▴</button>
      </div>
      <div className="ns-scale751__rows">
        {TONE_ORDER.map((k) => (
          <div key={k} className="ns-scale__row">
            <ToneMeter tone={k} animate={false} />
            <span className="ns-scale__name" style={{ color: TONES[k].color }}>{TONES[k].label}</span>
            <span className="ns-scale__desc">{TONES[k].desc}</span>
          </div>
        ))}
      </div>
      <div className="ns-disclaimer">
        {DISCLAIMER_SHORT}{" "}
        <button type="button" className="ns-link" aria-expanded={discOpen} onClick={() => setDiscOpen((v) => !v)}>{discOpen ? "Less" : "Details"}</button>
        {discOpen && <span className="ns-disclaimer__more">{DISCLAIMER}</span>}
      </div>
    </section>
  );
}
