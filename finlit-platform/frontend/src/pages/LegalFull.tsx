import { useEffect } from "react";
import { Link, useLocation } from "react-router";
import docs from "../content/legalDocs.json";

/** The company's own legal documents, in full (the owner, 31 Dec 2026: Terms of Use V2, Privacy Policy V2, Disclaimer and Cookie Policy V1, and the
 *  Refund and Cancellation Policy). content/legalDocs.json holds their words as the company wrote them: change them only from a new version of the
 *  document. In it a section is [heading, blocks]; a block is a paragraph, a list (an array), or a sub-heading ("# ..."). Loaded only on /legal pages. */
type Block = string | string[];
type Doc = [heading: string, blocks: Block[]][];
export type LegalDoc = keyof typeof docs;
const DOCS = docs as unknown as Record<LegalDoc, Doc>;

const anchor = (heading: string) => "s" + heading.split(".")[0];   // "14. Subscriptions, ..." is linked to as #s14

function BlockView({ block }: { block: Block }) {
  if (Array.isArray(block)) return <ul>{block.map((x) => <li key={x}>{x}</li>)}</ul>;
  if (block.startsWith("# ")) return <h4>{block.slice(2)}</h4>;
  return <p>{block}</p>;
}

export default function LegalFull({ doc }: { doc: LegalDoc }) {
  const { hash } = useLocation();
  useEffect(() => { if (hash.length > 1) document.getElementById(decodeURIComponent(hash.slice(1)))?.scrollIntoView(); }, [doc, hash]);   // a link to a clause, once the text is here
  const sections = DOCS[doc];
  const named = sections.filter(([h]) => h);
  return <>
    {named.length > 1 && <details className="legal-toc"><summary>Contents</summary><ol>{named.map(([h]) => <li key={h}><Link to={{ hash: anchor(h) }}>{h}</Link></li>)}</ol></details>}
    {sections.map(([h, blocks]) => <div key={h} id={h ? anchor(h) : undefined}>{h && <h3>{h}</h3>}{blocks.map((b, i) => <BlockView key={i} block={b} />)}</div>)}
  </>;
}
