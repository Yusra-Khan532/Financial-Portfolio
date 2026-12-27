import type { Sources } from "../../lib/answerDoc";
import { SourceName } from "./Words";

/** The answer's sources at its foot, numbered, each name a working link. */
export function SourceFoot({ b }: { b: Sources }) {
  return <div className="ans-src"><b>{b.items.length > 1 ? "Sources" : "Source"}</b>
    <ol>{b.items.map((s) => <li key={s.id}><span className="ans-n" aria-hidden="true">{s.n}</span> <SourceName s={s} /></li>)}</ol></div>;
}
