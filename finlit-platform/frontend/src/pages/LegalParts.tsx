// The building blocks of the legal pages (pages/Legal.tsx): how a part of a document, its clauses and its contact lines are drawn.
import type { ReactNode } from "react";
import { Icon } from "../lib/icons";

/** A block of a document: a paragraph, a list (an array), or a sub-heading ("# ..."). */
export type Block = string | string[];
export type FullDoc = [heading: string, blocks: Block[]][];

const LINK = /(https:\/\/[^\s,]+[^\s,.)]|[\w.]+@[\w-]+\.\w+)/;
/** Web and email addresses in a document's text become links; the words stay as they are. */
export const linked = (text: string): ReactNode[] => text.split(LINK).map((s, i) => i % 2 === 0 ? s
  : <a key={i} href={s.includes("@") ? `mailto:${s}` : s}>{s}</a>);

const CLAUSE = /^(\d+\.\d+)\. ([\s\S]+)$/;
const FIELD = /^(Registered Legal Entity|Entity Name|Registered Office|Postal Address|Email|Website|Contact Page|Grievance Officer|Designation): (.+)$/;
const isShout = (s: string) => s.length > 40 && s === s.toUpperCase();   // the documents' closing notice, all in capitals

/** A run of "Label: value" lines (who runs the site, the grievance officer) as a small card. */
function Fields({ lines }: { lines: string[] }) {
  return <dl className="lgl-fields">{lines.map((l) => { const m = l.match(FIELD)!; return <div key={l}><dt>{m[1]}: </dt><dd>{linked(m[2])} </dd></div>; })}</dl>;
}

export function Blocks({ blocks }: { blocks: Block[] }) {
  const out: ReactNode[] = []; let fields: string[] = [];
  const flush = () => { if (fields.length) out.push(<Fields key={"f" + out.length} lines={fields} />); fields = []; };
  for (const b of blocks) {
    if (Array.isArray(b)) { flush(); out.push(<ul key={out.length}>{b.map((x) => <li key={x}>{linked(x)}</li>)}</ul>); continue; }
    if (b.startsWith("# ")) { flush(); out.push(<h4 key={out.length}>{b.slice(2)}</h4>); continue; }
    for (const line of b.split("\n")) {
      if (FIELD.test(line)) { fields.push(line); continue; }
      flush();
      const m = line.match(CLAUSE);
      if (m) out.push(<p key={out.length} className="lgl-clause"><span className="lgl-no">{m[1]}. </span><span>{linked(m[2])}</span></p>);
      else out.push(<p key={out.length} className={isShout(line) ? "lgl-note" : undefined}>{linked(line)} </p>);
    }
  }
  flush();
  return <>{out}</>;
}

/** One part: its heading opens and closes it. On a computer the parts start open, on a phone they are a list of headings (pages/Legal.tsx). */
export function Part({ id, heading, open, children }: { id: string; heading: string; open: boolean; children: ReactNode }) {
  const m = heading.match(/^(\d+)\. (.+)$/);
  return <details className="lgl-part" id={id} open={open}>
    <summary><h3>{m ? <><span className="lgl-num">{m[1]}. </span><span>{m[2]}</span></> : <span>{heading}</span>}</h3><span className="lgl-sign"><Icon name="plus" /><Icon name="minus" /></span></summary>
    <div className="lgl-part-b">{children}</div>
  </details>;
}
