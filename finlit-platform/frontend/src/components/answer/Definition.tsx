import type { Definition as D } from "../../lib/answerDoc";
import { Cites, Words, firstSentences, sourcesOf, useDepth, useDoc, srcOf } from "./Words";

/** What a term is in plain words, its formula in words, and a worked example. A long text shows its first two sentences on Auto, the rest
 *  on "Detailed" (the coordinator, 27 Dec 2026: sector-defence's "What these companies do"). */
export function Definition({ b }: { b: D }) {
  const doc = useDoc();
  const depth = useDepth();
  const short = !depth.detailed && depth.onDetailed ? firstSentences(b.text, 2) : null;
  return <section className="ans-def">{b.term && <h4 className="ans-h">{b.term}</h4>}<p><Words l={short ?? b.text} /><Cites ids={srcOf(b, sourcesOf(doc, [b.text], [b.source]))} /></p>
    {short && <p className="ans-more-rows"><button type="button" onClick={depth.onDetailed}>The rest in Detailed</button></p>}
    {b.formula && <p className="ans-formula"><Words l={b.formula} /></p>}
    {b.example && <p><span className="ans-tag">For example</span> <Words l={b.example} /></p>}</section>;
}
