// Task #220 (FinLit Prism report handover, 18 Nov 2026): the parts the Prism report shares with the company report, as this page needs them.
//   PzHead        numbered section heading: number, thin rule, title, one-line description (README 1.1)
//   PzProp        the proprietary note with a lock (README 1.4)
//   (TopDisclaimer, the disclaimer drop-down under the company line (README 2.1), was removed by task #634: the report wrote its Disclaimer twice,
//   at the top and at the foot; it is now once, at the foot, as on the dashboard: ReportView's DiscDrop, the same text.)
//   PrismSecNav   the sticky sections bar: Score · 01 … 05 · Questions, the mini chip once the score card has scrolled away, the selected item kept in
//                 view by scrolling the bar itself (never scrollIntoView), jumps that land just under the bar (README 1.2)
// Styles: styles/prism220.css; the trend cards' boxes (founder, 24 Nov 2026): styles/prism-trend-boxes.css.
import { useEffect, useRef, useState } from "react";
import { Icon } from "../../../lib/icons";
import { PRISM_NAME, score1, type PrismReport } from "../../../lib/prism";
import { LabelChip } from "./Hero";
import "../../../styles/prism220.css";
import "../../../styles/prism-trend-boxes.css";
import { coTitle, shortLabel } from "../../../lib/companyLabel";

/** The disclaimer, in the report's foot (task #634: once); its last sentence is the proprietary one (README 1.4). */
export const PRISM_DISCLAIMER = "This report describes the company's financial health from its filings and market prices, with estimates where information is missing. Prism Fundamental, the 0 to 100 score, is calculated from many parameters, and not all of them are shown in this report. It is not an investment recommendation or a prediction of future returns. The FinLit Prism model, its parameters and how it combines them are proprietary to FinLit Ventures.";

/** The five sections and the colour of each number (README 1.1). */
export const PZ_SECTIONS = [
  { id: "factors", no: "01", nav: "Main factors", color: "var(--p-growth)" },
  { id: "pzr-technical", no: "02", nav: "Technical view", color: "#2a78d6" },
  { id: "history", no: "03", nav: "Financial history", color: "var(--gain)" },
  { id: "valuation", no: "04", nav: "Valuation", color: "var(--p-quality)" },
  { id: "notes", no: "05", nav: "Notes", color: "var(--muted)" },
] as const;

/** `after` (task #726, change 13): grey note dots at the end of the title line; they sit beside the h3, not in it, so the section's name stays its title. */
export function PzHead({ no, title, desc, id, after }: { no: string; title: string; desc?: React.ReactNode; id: string; after?: React.ReactNode }) {
  const color = PZ_SECTIONS.find((s) => s.no === no)?.color ?? "var(--gold)";
  return (
    <header className="pzh" style={{ "--sc": color } as React.CSSProperties}>
      <span className="pzh-n" aria-hidden="true">{no}</span><span className="pzh-rule" aria-hidden="true" />
      <div className="pzh-t">{after ? <div className="pzh-tl"><h3 id={id}>{title}</h3>{after}</div> : <h3 id={id}>{title}</h3>}{desc ? <p>{desc}</p> : null}</div>
    </header>
  );
}

/** The two proprietary notes, as words for their grey dots (task #726, change 13; they were boxed lines of their own). */
export const PZ_PROP_FACTORS = "The score counts more parameters than the ones listed below. The full list, how each one is read, the weights and the way they are combined are FinLit Ventures' own work and are not published.";
export const PZ_PROP_LEAD = "These are the main factors, not the whole model.";
export const PZ_PROP_SIGNALS = "The technical view reads more than the signals listed here. How they are weighted and combined is FinLit Ventures' own work and is not published.";

export function PzProp({ lead, children }: { lead: string; children: React.ReactNode }) {
  return <p className="pz-prop" role="note"><span className="pz-prop-ic" aria-hidden="true"><Icon name="lock" /></span><span><b>{lead}</b> {children}</span></p>;
}

const ITEMS = [{ id: "prism", no: "", nav: "Score" }, ...PZ_SECTIONS, { id: "faq", no: "", nav: "Questions" }];
const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Where the bar's bottom edge sits (the site header's height plus the bar), for jumps and for the frozen tab bars below it. */
function barBottom(bar: HTMLElement | null): number {
  if (!bar) return 0;
  return bar.getBoundingClientRect().bottom;
}

/** Task #726 rework: the section to mark is the one showing the most of the window under the bar (`top` the bar's bottom edge, `vh` the window's
 *  height); on a tie the earlier one. Null when none shows. Each row is a section's top and bottom on screen, in page order. */
export function sectionInView(rows: { id: string; top: number; bottom: number }[], top: number, vh: number): string | null {
  let best: string | null = null, most = 0;
  for (const r of rows) { const shown = Math.min(r.bottom, vh) - Math.max(r.top, top); if (shown > most) { most = shown; best = r.id; } }
  return best;
}

export function PrismSecNav({ report }: { report: PrismReport }) {
  const ref = useRef<HTMLDivElement>(null), navRef = useRef<HTMLElement>(null);
  const [active, setActive] = useState("prism"), [past, setPast] = useState(false);
  // the bar sits under the site header; html's scroll padding = header + bar + 8 px, so keyboard and hash jumps land under it too
  useEffect(() => {
    const bar = ref.current; if (!bar) return;
    const root = document.documentElement, before = root.style.scrollPaddingTop;
    const place = () => {
      const hd = document.querySelector("header.top") as HTMLElement | null;
      const h = hd && /sticky|fixed/.test(getComputedStyle(hd).position) ? hd.getBoundingClientRect().height : 0;
      bar.style.top = h + "px";
      root.style.setProperty("--pzn-top", `${h + bar.offsetHeight + 8}px`);
      root.style.setProperty("--pzn-stick", `${h + bar.offsetHeight + 6}px`);
      root.style.scrollPaddingTop = `${h + bar.offsetHeight + 8}px`;
    };
    place();
    addEventListener("resize", place);
    return () => { removeEventListener("resize", place); root.style.scrollPaddingTop = before; root.style.removeProperty("--pzn-top"); root.style.removeProperty("--pzn-stick"); };
  }, []);
  // the tracker: the bar scrolls itself to keep the selected item in view; the mini chip shows once the score card has gone under the bar.
  // Task #726 rework (Pranjal Jain, 17 Dec 2026: "the bar highlights 02 Technical view while section 03 Financial history is on screen; the highlight
  // must follow the section in view"): a section was marked only once its top reached 24 px under the bar, so 03 could fill the screen while 02 stayed
  // marked. Now the marked section is the one that shows the most of the window under the bar (sectionInView). After a click the clicked item stays
  // marked until the reader scrolls more than 48 px away from where it landed: a short section (02) can leave more of 03 than of itself in view.
  const pin = useRef<{ id: string; y: number; at: number } | null>(null);
  useEffect(() => {
    let raf = 0;
    const track = () => {
      raf = 0;
      const p = pin.current, held = !!p && (performance.now() - p.at < 1500 || Math.abs(scrollY - p.y) <= 48);   // the smooth jump, then the landing
      if (!held) pin.current = null;
      let cur: string;
      if (held) cur = p!.id;
      else {
        const rows = ITEMS.map((it) => ({ id: it.id, el: document.getElementById(it.id) })).filter((t) => t.el && t.el.getClientRects().length)
          .map((t) => { const r = t.el!.getBoundingClientRect(); return { id: t.id, top: r.top, bottom: r.bottom }; });
        cur = sectionInView(rows, barBottom(ref.current), innerHeight) ?? "prism";
        if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4 && document.getElementById("faq")) cur = "faq";
      }
      setActive(cur);
      const card = document.getElementById("prism");
      setPast(!!card && card.getBoundingClientRect().bottom < barBottom(ref.current));
    };
    const on = () => { if (!raf) raf = requestAnimationFrame(track); };
    track();
    addEventListener("scroll", on, { passive: true }); addEventListener("resize", on);
    return () => { removeEventListener("scroll", on); removeEventListener("resize", on); if (raf) cancelAnimationFrame(raf); };
  }, []);
  useEffect(() => {
    const nav = navRef.current, a = nav?.querySelector<HTMLAnchorElement>(`a[data-id="${active}"]`);
    if (!nav || !a || nav.scrollWidth <= nav.clientWidth) return;
    const left = a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2;
    nav.scrollTo({ left: Math.max(0, left), behavior: reduced() ? "auto" : "smooth" });
  }, [active]);
  const jump = (id: string) => (e: React.MouseEvent) => {
    const t = document.getElementById(id); if (!t) return;
    e.preventDefault();
    const y = Math.max(0, Math.min(document.documentElement.scrollHeight - innerHeight, t.getBoundingClientRect().top + scrollY - (barBottom(ref.current) + 8)));
    pin.current = { id, y, at: performance.now() }; setActive(id);   // task #726 rework: the clicked item is the marked one where the jump lands
    window.scrollTo({ top: y, behavior: reduced() ? "auto" : "smooth" });
    history.replaceState(null, "", "#" + id);
  };
  const r = report.rating, rated = r.status !== "NOT RATED" && r.final != null;
  return (
    <div className={"pzn" + (past ? " xcmp" : "")} id="secnav" ref={ref}>
      <div className="pzn-in">
        <a className="pzn-co" href="#prism" onClick={jump("prism")} title="Back to the score card" aria-hidden={!past} tabIndex={past ? 0 : -1}>
          <b title={coTitle(report.company)}>{shortLabel(report.company)}</b><span className="pzn-k">Prism Fundamental</span>
          {rated ? <><span className="pzn-v">{score1(r.final)}</span><LabelChip label={r.label} /></> : <span className="pzn-k">Not rated</span>}
        </a>
        <nav ref={navRef} aria-label={`${PRISM_NAME} report sections`}>
          {ITEMS.map((it) => (
            <a key={it.id} href={"#" + it.id} data-id={it.id} className={active === it.id ? "active" : undefined} aria-current={active === it.id ? "location" : undefined} onClick={jump(it.id)}>
              {it.no && <span className="sx-n">{it.no}</span>}{it.nav}
            </a>))}
        </nav>
      </div>
    </div>
  );
}
