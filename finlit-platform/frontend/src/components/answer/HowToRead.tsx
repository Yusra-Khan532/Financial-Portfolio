import type { HowToRead as H } from "../../lib/answerDoc";
import { Cites, Words, sourcesOf, useDoc, srcOf } from "./Words";

/** The method behind the answer, so the reader learns it. */
export function HowToRead({ b }: { b: H }) {
  const doc = useDoc();
  return <aside className="ans-how"><h4 className="ans-h">{b.title || "How to read this"}</h4><p><Words l={b.text} /><Cites ids={srcOf(b, sourcesOf(doc, [b.text], [b.source]))} /></p></aside>;
}
