import type { Definition as D } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDoc, srcOf } from "./Words";

/** What a term is in plain words, its formula in words, and a worked example. */
export function Definition({ b }: { b: D }) {
  const doc = useDoc();
  return <section className="ans-def">{b.term && <h4 className="ans-h">{b.term}</h4>}<p><Words l={b.text} /><Cites ids={srcOf(b, sourcesOf(doc, [b.text], [b.source]))} /></p>
    {b.formula && <p className="ans-formula"><Words l={b.formula} /></p>}
    {b.example && <p><span className="ans-tag">For example</span> <Words l={b.example} /></p>}</section>;
}
