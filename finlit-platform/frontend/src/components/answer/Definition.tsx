import type { Definition as D } from "../../lib/answerDoc";

/** What a term is in plain words, its formula in words, and a worked example whose round numbers are marked as made up. */
export function Definition({ b }: { b: D }) {
  return <section className="ans-def"><h4 className="ans-h">{b.term}</h4><p>{b.text}</p>
    {b.formula && <p className="ans-formula">{b.formula}</p>}
    {b.example && <p className="ans-example"><span className="ans-tag">Example, made-up numbers</span> {b.example.text}</p>}</section>;
}
