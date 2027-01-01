// Task #751 E3 (Chinmay Jain, 16 Dec 2026: "Move 'The tone scale' card to the top with a Hide button"): the first block of News & filings under its
// title, open on arrival. Hide folds it to one line, "The tone scale · Show ▾", which opens it again. The four rows, the line under them and Details
// are word for word those of the old News sentiments card (newsSentiments/tone.ts and content.ts, the one place the scale is written). The card was
// live there on 18 Dec 2026 and was lost the same day, when task #752 merged that page into this one.
// A visitor who hid it finds it hidden on the next visit (this browser only), like the page's other choices.
import { useId, useState } from "react";
import { DISCLAIMER, DISCLAIMER_SHORT } from "../newsSentiments/content";
import { TONES, TONE_ORDER, type ToneKey } from "../newsSentiments/tone";
import "./tone-scale751.css";

export const TONE_SCALE_KEY = "finlit-news-tone-scale";
const ORDER: ToneKey[] = ["neg", "neu", "pos"];
const hidden = () => { try { return localStorage.getItem(TONE_SCALE_KEY) === "hidden"; } catch { return false; } };
const keep = (shown: boolean) => { try { if (shown) localStorage.removeItem(TONE_SCALE_KEY); else localStorage.setItem(TONE_SCALE_KEY, "hidden"); } catch { /* a private window: the card works without it */ } };

export function ToneScale() {
  const [shown, setShown] = useState(() => !hidden());
  const [more, setMore] = useState(false);
  const id = useId();
  const turn = (on: boolean) => { setShown(on); keep(on); };
  return (
    <section className={"card nfts" + (shown ? "" : " is-folded")} aria-labelledby={id + "h"}>
      <div className="nfts-head">
        <h2 className="h2" id={id + "h"}>The tone scale</h2>
        <button type="button" className="nfts-act" aria-expanded={shown} aria-controls={id} aria-label={(shown ? "Hide" : "Show") + " the tone scale"} onClick={() => turn(!shown)}>{shown ? "Hide ▴" : "Show ▾"}</button>
      </div>
      <div id={id} hidden={!shown}>
        <div className="nfts-rows">
          {TONE_ORDER.map((k) => (
            <div key={k} className={"nfts-row is-" + k}>
              <span className="nfts-meter" aria-hidden="true">{ORDER.map((o) => <i key={o} className={o === k ? "is-lit" : undefined} />)}</span>
              <span className="nfts-name">{TONES[k].label}</span>
              <span className="nfts-desc">{TONES[k].desc}</span>
            </div>
          ))}
        </div>
        <p className="nfts-foot">
          {DISCLAIMER_SHORT}{" "}
          <button type="button" className="nfts-act" aria-expanded={more} onClick={() => setMore((v) => !v)}>{more ? "Less" : "Details"}</button>
          {more && <span className="nfts-more">{DISCLAIMER}</span>}
        </p>
      </div>
    </section>
  );
}
