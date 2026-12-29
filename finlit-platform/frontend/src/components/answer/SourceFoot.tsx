// The answer's sources at its foot, numbered, each name a working link. A long list shows its first four and "All 8 sources" (the coordinator,
// 27 Dec 2026), which opens the rest in place.
import { useState } from "react";
import type { Sources } from "../../lib/answerDoc";
import { SourceName, useDepth, useNarrow } from "./Words";

const SHOWN = 4;

export function SourceFoot({ b }: { b: Sources }) {
  const [all, setAll] = useState(false);
  // a narrow answer on Auto: the sources folded to one line with their count, opened in place (each badge opens its own source too)
  const narrow = useNarrow(), depth = useDepth();
  const [open, setOpen] = useState(false);
  if (narrow && !depth.detailed && b.items.length > 1 && !open)
    return <div className="ans-src ans-src-folded"><b>Sources</b><button type="button" className="ans-src-open" aria-expanded={false} onClick={() => setOpen(true)}>{b.items.length === 2 ? "Show both" : `Show all ${b.items.length}`}</button>
      <ol hidden>{b.items.map((s) => <li key={s.id}><SourceName s={s} /></li>)}</ol></div>;
  const long = b.items.length > SHOWN + 1;
  const items = long && !all ? b.items.slice(0, SHOWN) : b.items;
  return <div className="ans-src"><b>{b.items.length > 1 ? "Sources" : "Source"}</b>
    <ol>{items.map((s) => <li key={s.id}><span className="ans-n" aria-hidden="true">{s.n}</span> <SourceName s={s} /></li>)}
      {long && <li className="ans-more"><button type="button" aria-expanded={all} onClick={() => setAll((a) => !a)}>{all ? "Fewer sources" : `All ${b.items.length} sources`}</button></li>}</ol></div>;
}
