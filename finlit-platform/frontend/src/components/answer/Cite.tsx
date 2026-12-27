// A figure's sources as small numbers (ANSWER-PRESENTATION.md section 3, `sources`): a tap opens the source in full under the line, a second tap
// closes it; each number is a button, so the keyboard reaches it. Never a web address in the text: a link is drawn as "Open".
import { createContext, useContext, useId, useState } from "react";
import type { Source } from "../../lib/answerDoc";
import { SourceLink } from "./SourceList";

export const SourcesCtx = createContext<Map<number, Source>>(new Map());

export function Cite({ src }: { src?: number[] }) {
  const all = useContext(SourcesCtx);
  const [open, setOpen] = useState<number | null>(null);
  const id = useId();
  const ns = [...new Set(src ?? [])].filter((n) => all.has(n));
  if (!ns.length) return null;
  const s = open != null ? all.get(open) : undefined;
  return <span className="ans-cite">
    {ns.map((n) => <button key={n} type="button" className={"ans-cn" + (open === n ? " on" : "")} aria-expanded={open === n} aria-controls={id}
      aria-label={`Source ${n}: ${all.get(n)!.name}`} onClick={() => setOpen((o) => (o === n ? null : n))}>{n}</button>)}
    {s && <span className="ans-srccard" id={id} role="note"><b>{s.n}</b> {s.name}{s.date ? `, ${s.date}` : ""}{s.page ? `, p.${s.page}` : ""}
      {s.link && <> <SourceLink to={s.link} /></>}</span>}
  </span>;
}
