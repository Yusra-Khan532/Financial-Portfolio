// Task #640: where the Learn docs show up on other pages (spec 8). E1: the company report header's classification line links its sub-industry doc,
// with one line under it (Pulse state, latest change, "Open the 2-minute view"). E2: the Advanced screener's industry gets a Doc link whose hover card
// shows the doc's first line, company count and Pulse state (the same /api/learn/entity answer). Both read nothing when the docs are switched off
// (the API answers 404 and these draw nothing). Styles: styles/learn640e.css (lk-e).
import { onceEach } from "../lib/changeWords";
import { useState } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";
import { StateDot } from "./LiveBlock";
import { day, useLearnEntity, type EntityAnswer } from "./learnApi";
import "../styles/learn640e.css";

type Found = Extract<EntityAnswer, { line: string }>;
export const found = (e: EntityAnswer | null | undefined): e is Found => !!e && !!e.doc;

/** E1, line 2: the doc's Pulse state and latest change, then the link to its quick view. */
export function DocLine({ e }: { e: Found }) {
  return (
    <p className="lk-eline">
      <span className="lk-etag hxr-k">Industry now</span>
      {e.state && <StateDot s={e.state} />}
      {e.change && <span className="lk-echg"><time dateTime={e.change.date}>{day(e.change.date)}</time>: {onceEach(e.change.text)}</span>}
      <Link to={e.doc.to} aria-label="Open the 2-minute view of this industry">2-minute view<span aria-hidden="true"> ›</span></Link>
    </p>
  );
}

/** E1: the doc of a company's sub-industry (or the nearest published doc above it). */
export function useCompanyDoc(symbol: string): { doc: Found | null; waiting: boolean } {
  const q = useLearnEntity({ symbol });
  return { doc: found(q.data) ? q.data : null, waiting: q.isLoading };
}

/** Task #915: the line's room while the doc is read, for a company whose industry has one, so what is under it does not move when it comes. */
export function DocLineRoom() {
  return <p className="lk-eline hx-room" aria-hidden="true"><span className="lk-etag" data-room="Industry now" /><span data-room="Losing steam" />
    <span className="lk-echg" data-room={"30 Nov 2026: " + "a change line of the usual length ".repeat(3)} /><b data-room="2-minute view ›" /></p>;
}

const key = (s: string) => s.toLowerCase().replace(/&/g, "and").replace(/[^a-z0-9]+/g, " ").trim();
/** E2: the published industry and sub-industry docs by name, asked once and shared by every row. */
export function useDocIndex(on = true) {
  return useQuery<Map<string, string>>({
    queryKey: ["learn", "index"], enabled: on, staleTime: 600_000, retry: 0,
    queryFn: () => apiGet<{ docs: { name: string; level: string; to: string | null }[] }>("/api/learn/index")
      .then((r) => new Map(r.docs.filter((d) => d.to).map((d) => [key(d.name), d.to!] as [string, string])))
      .catch(() => new Map<string, string>()),
  });
}

/** E2: a small Doc link beside a screener row's industry; hovering or focusing it shows the doc's card. Draws nothing when the industry has no doc. */
export function DocChip({ industry, index }: { industry: string | null | undefined; index: Map<string, string> | undefined }) {
  const to = industry ? index?.get(key(industry)) : undefined;
  const [show, setShow] = useState(false);
  const e = useLearnEntity({ name: industry }, show && !!to).data;
  if (!to) return null;
  return (
    <span className="lk-echip" onMouseEnter={() => setShow(true)} onMouseLeave={() => setShow(false)} onFocus={() => setShow(true)} onBlur={() => setShow(false)}>
      <Link to={to} className="lk-etag" aria-label={`${industry}: open the doc`}>Doc</Link>
      {show && (
        <span className="lk-ecard" role="tooltip">
          <b>{industry}</b>
          {found(e) ? <>
            <span>{e.line}</span>
            <span className="lk-emeta">{e.companies} companies{e.state && <StateDot s={e.state} />}</span>
          </> : <span className="lk-emeta">Loading the doc…</span>}
        </span>)}
    </span>
  );
}
