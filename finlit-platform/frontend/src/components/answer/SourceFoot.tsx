// The answer's sources at its foot, numbered, each name a working link. A long list shows its first three and "All 8 sources" (the coordinator,
// 27 Dec 2026), which opens the rest in place.
import { useState } from "react";
import type { Sources } from "../../lib/answerDoc";
import { SourceName } from "./Words";

const SHOWN = 3;

export function SourceFoot({ b }: { b: Sources }) {
  const [all, setAll] = useState(false);
  const long = b.items.length > SHOWN + 1;
  const items = long && !all ? b.items.slice(0, SHOWN) : b.items;
  return <div className="ans-src"><b>{b.items.length > 1 ? "Sources" : "Source"}</b>
    <ol>{items.map((s) => <li key={s.id}><span className="ans-n" aria-hidden="true">{s.n}</span> <SourceName s={s} /></li>)}
      {long && <li className="ans-more"><button type="button" aria-expanded={all} onClick={() => setAll((a) => !a)}>{all ? "Fewer sources" : `All ${b.items.length} sources`}</button></li>}</ol></div>;
}
