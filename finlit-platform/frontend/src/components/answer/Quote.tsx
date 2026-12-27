import type { Quote as Q } from "../../lib/answerDoc";
import { Cite } from "./Cite";

/** The company's own words, exactly, with the speaker, document, date and page. */
export function Quote({ b }: { b: Q }) {
  return <figure className="ans-quote"><blockquote>{b.text}</blockquote>
    <figcaption>{b.speaker}, {b.doc}, {b.date}{b.page ? `, p.${b.page}` : ""}<Cite src={b.src} /></figcaption></figure>;
}
