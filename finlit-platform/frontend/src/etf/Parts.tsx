// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026): the ETF page's numbered parts, in the team's new order, and the section strip
// "like SIP Pulse's ('1 Overview · 2 SIP health · 3 Where money moved')": one link per part with its number, kept under the site header while the page
// scrolls, the part on screen marked.
import { useEffect, useRef, useState, type ReactNode } from "react";

export type PartId = "etf-p-overview" | "etf-p-key" | "etf-p-aum" | "etf-p-returns" | "etf-p-tracking" | "etf-p-risk" | "etf-p-nav" | "etf-p-holdings" | "etf-p-facts";
/** `label`: the strip's short word; `title`: the part's heading. */
export const PARTS: { id: PartId; label: string; title: string }[] = [
  { id: "etf-p-overview", label: "Overview", title: "Overview" },
  { id: "etf-p-key", label: "Key numbers", title: "Key numbers" },
  { id: "etf-p-aum", label: "AUM watch", title: "AUM watch" },
  { id: "etf-p-returns", label: "Returns", title: "Returns" },
  { id: "etf-p-tracking", label: "Tracking", title: "Tracking: how closely it follows its index" },
  { id: "etf-p-risk", label: "Risk", title: "Risk, in plain words" },
  { id: "etf-p-nav", label: "NAV and premium", title: "NAV and premium" },
  { id: "etf-p-holdings", label: "What it invests in", title: "What it invests in" },
  { id: "etf-p-facts", label: "Key facts and data", title: "Key facts and data" },
];

/** `end`: what sits at the strip's right end (the page tour's launcher, "the right end of the section strip, as SIP Pulse has it"); it stays put
 *  while the links scroll sideways on a narrow screen. */
export function PartStrip({ parts, end }: { parts: { id: string; label: string }[]; end?: ReactNode }) {
  const [on, setOn] = useState<string | null>(null);
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const seen = new Map<string, boolean>();
    const io = new IntersectionObserver((es) => {
      es.forEach((e) => seen.set(e.target.id, e.isIntersecting));
      setOn(parts.find((p) => seen.get(p.id))?.id ?? null);
    }, { rootMargin: "-120px 0px -55% 0px" });
    parts.forEach((p) => { const el = document.getElementById(p.id); if (el) io.observe(el); });
    return () => io.disconnect();
  }, [parts.map((p) => p.id).join(",")]); // eslint-disable-line react-hooks/exhaustive-deps
  // the marked link is kept in view inside a strip that scrolls sideways (the strip moves, never the page)
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    const s = nav.current, a = s?.querySelector<HTMLElement>("a.on");
    if (!s || !a || s.scrollWidth <= s.clientWidth) return;
    const l = a.offsetLeft - s.offsetLeft, r = l + a.offsetWidth;
    if (l < s.scrollLeft || r > s.scrollLeft + s.clientWidth) s.scrollTo({ left: Math.max(0, l - 24), behavior: "smooth" });
  }, [on]);
  return (
    <div className="etf-stripw" id="etf-strip">
      <nav className="etf-strip" aria-label="Sections of this page" ref={nav}>
        {parts.map((p, i) => (
          <a key={p.id} href={`#${p.id}`} className={on === p.id ? "on" : undefined} aria-current={on === p.id ? "location" : undefined}>
            <span className="etf-sn" aria-hidden="true">{i + 1}</span>{p.label}</a>))}
      </nav>
      {end && <div className="etf-stripe">{end}</div>}
    </div>);
}
