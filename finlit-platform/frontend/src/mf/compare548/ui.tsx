// Task #548: the small shared pieces of the compare page (the pack's src/core.js): marker shapes, fund names, i buttons and their notes, one hover tip for
// everything with data-tip, and drop-downs. The i note and the hover tip are one element each, placed by the page's own listeners (useOverlays), as in the
// pack: a note opens on hover and on click (click pins), Esc closes, and it sits 8px under its button, left-aligned with the heading it belongs to.
import { useEffect, type ReactNode } from "react";
import type { Fund, Quick, Shape } from "../../lib/fundCompare548";
import { InfoButton } from "../../components/InfoButton";

/** One marker per fund (circle, square, triangle, diamond), so colour never carries meaning alone. */
export function markPath(shape: Shape, x: number, y: number, color: string, r = 5, fill = true): ReactNode {
  const a = { fill: fill ? color : "var(--mfc-card)", stroke: color, strokeWidth: 2 };
  if (shape === "s") return <rect x={x - r + 0.5} y={y - r + 0.5} width={2 * r - 1} height={2 * r - 1} rx={1} {...a} />;
  if (shape === "t") return <path d={`M${x} ${y - r - 1}L${x + r + 1} ${y + r}L${x - r - 1} ${y + r}Z`} {...a} />;
  if (shape === "d") return <path d={`M${x} ${y - r - 1.5}L${x + r + 1.5} ${y}L${x} ${y + r + 1.5}L${x - r - 1.5} ${y}Z`} {...a} />;
  return <circle cx={x} cy={y} r={r} {...a} />;
}
export const Dot = ({ f, size = 12 }: { f: Pick<Fund, "shape" | "color">; size?: number }) => (
  <svg className="mfc-fdot" width={size} height={size} viewBox="0 0 12 12" aria-hidden="true">{markPath(f.shape, 6, 6, f.color, 4)}</svg>
);
export const FName = ({ f, full }: { f: Fund; full?: boolean }) => (
  <span className="mfc-fn" title={f.name}><Dot f={f} /><span>{full ? f.name : f.short}</span></span>
);

/** Hover text: first line the title, then "label\tvalue" lines (the pack's tp()). */
export const tip = (title: string, ...lines: (string | null | undefined | false)[]) => ({ "data-tip": [title, ...lines.filter(Boolean)].join("\n") });

/** A Quick take card's tip: the schemes in rank order with their figures, then each scheme not counted, on its own row ("not counted" in the figure
 *  column), with the reason as a full-width line under it (said once when the schemes next to each other share it). Task #584: the reason used to sit
 *  in the figure column, where it squeezed the name and ran past the box. */
export const quickTip = (q: Pick<Quick, "title" | "order" | "missing" | "locked">) =>
  tip(q.title, ...q.order.map((o, j) => `${j + 1}. ${o.f.short}\t${o.text}`), q.locked ? "The Mutual Fund Score is part of the Gold plan" : null,
    ...q.missing.flatMap((m, j) => [`${m.f.short}\tnot counted`, q.missing[j + 1]?.why === m.why ? null : m.why]));

// ------------------------------------------------------------------------------------------------ i buttons

export const INFO: Record<string, [string, string]> = {
  how: ["How to use this page", "Pick up to four schemes. The page shows how they grew, how bumpy the ride was, how they score and how much they hold in common. Point at any chart for the figures. It describes the past; it is not advice."],
  pick: ["Pick schemes", "Tick or untick a scheme to add it to or take it out of the comparison. Keep at least two. Add up to four. × takes a scheme off the list; “+ Add a scheme” brings one in."],
  base: ["Compare against", "Tick one or more schemes to highlight them. Tick one, and every other cell shows how far it is from that scheme: green where better, orange where worse. Tick two or more, and ranks and “Leads on” count only between them."],
  growth: ["Growth of ₹100", "Each scheme starts at ₹100 on the same start date and follows its NAV, day by day. The end value is the total change over the period, before tax and exit load. Zoom in and the figures start again at ₹100 on the first day shown."],
  leads: ["Leads on", "How many measures each scheme leads among those compared, counting only the measures where every compared scheme has a figure. It counts past figures only; it is not a ranking or a recommendation."],
  ret: ["Returns", "1 month, 6 months and 1 year are the total NAV change. 3 and 5 years are yearly rates (CAGR). Growth options only, before tax and exit load."],
  vol: ["Volatility", "How much the NAV moves from day to day, as a yearly figure, from daily NAVs. Lower means a steadier ride."],
  rpr: ["Return per 1% of swing", "3-year yearly return divided by 3-year volatility. A higher figure means more return for each unit of ups and downs. A simple reading, not a formal risk ratio."],
  dd: ["Largest fall", "The deepest drop from a high to the following low, from daily NAVs on file. The dates differ by scheme."],
  score: ["Mutual Fund Score", "A 0 to 100 summary of a scheme’s past on Performance, Risk, Cost and Quality, against funds of the same category and plan. Labels: Strong 80–100, Healthy 65–80, Average 50–65, Weak 35–50, Poor 0–35. A higher score does not mean higher future returns."],
  parts: ["Score parts", "The score has four parts, each 0 to 100 against funds of the same category and plan. Higher is better on every part: on Risk it means a calmer ride, on Cost lower costs."],
  hist: ["Score over time", "The Mutual Fund Score as stored at each weekly run, 0 to 100. A move of 2 or 3 points in a week is normal noise."],
  cost: ["Expense ratio", "The yearly fee taken from the fund, already reflected in its NAV, from AMFI’s TER file or the fund house. Regular and Direct are the two plans of the same scheme; Direct is lower."],
  rs: ["Yearly cost on ₹1 lakh", "The expense ratio of the plan compared (Direct, Regular or the ETF’s own) × ₹1,000: what ₹1 lakh held for a year pays in fees, before any change in its value."],
  aum: ["Fund size", "AMFI’s average assets under management for the latest quarter, all plans of the scheme together, in ₹ Cr."],
  overlap: ["Portfolio overlap", "How much of two schemes’ money sits in the same companies, from their latest disclosed shares, matched by ISIN: each shared stock counts at its smaller weight. Low below 30%, moderate 30–60%, high above 60%. A scheme whose holdings are not loaded is left out, never counted as zero."],
  unique: ["Only in this fund", "Shares no other compared scheme holds, and their combined weight in that scheme. The rest is in shares another compared scheme also holds, or in cash, debt and other assets."],
};
export const Info = ({ k }: { k: string }) => <InfoButton className="mfc-ib" data-info={k} label={`About: ${INFO[k]?.[0] ?? k}`} aria-expanded="false" />;
/** Heading row: title, i right after it, optional controls at the right. */
export function Hd({ title, k, right, tag = "h3", id }: { title: ReactNode; k?: string; right?: ReactNode; tag?: "h2" | "h3"; id?: string }) {
  const T = tag;
  return <div className="mfc-hd"><T id={id}>{title}</T>{k && <Info k={k} />}{right && <span className="mfc-hr">{right}</span>}</div>;
}
export function Dd({ title, children, sum }: { title: ReactNode; children: ReactNode; sum?: ReactNode }) {
  return <details className="mfc-dd"><summary><span className="mfc-dt">{title}</span>{sum && <span className="mfc-ds">{sum}</span>}<span className="mfc-chev" aria-hidden="true" /></summary><div className="mfc-ddb">{children}</div></details>;
}
export const Chev = () => <span className="mfc-chev" aria-hidden="true" />;

// ------------------------------------------------------------------------------------------------ the note, the hover tip and the tour (one element each)

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
export type Tour = { sel: string; title: string; text: string }[];
export const TOUR: Tour = [
  { sel: ".mfc-picker .mfc-prw", title: "Pick your funds", text: "Tick the funds you want side by side. Untick one to take it out. You can add up to four." },
  { sel: ".mfc-picker .mfc-prw.mfc-p2", title: "Compare against", text: "Tick one fund and every other fund shows as a difference from it: green is better, orange is worse. Tick two or more to compare just those." },
  { sel: ".mfc-quick", title: "Quick take", text: "Five plain-word answers from past figures: who grew most, who had the smoothest ride, who fell least, who costs least, who scores highest. Tap one to see its chart." },
  { sel: ".mfc-cm tr.mfc-grp", title: "Open a group to see its chart", text: "Click a group such as Returns or Risk. Its rows open, and the chart for them opens beside the table. Click any row, or its → arrow, to chart that row. “Close chart” hides it again." },
];

/** Task #584 (team, 7 Dec 2026, the Quick take's "Highest health score" tip: "bigger name mutual funds have issue kindly adjust the size of the box and
 *  make things uniform"). The hover tip as HTML: the title, then every "label\tvalue" line in one two-column grid, so each name gets the same width and
 *  every figure lines up in one right-hand column (names wrap at word breaks; a figure never does). A value too long for the figure column (a sentence,
 *  such as why a scheme is not counted) goes on its own full-width line under its label instead of pushing the name into a sliver and running past the
 *  box, which is what happened before. Lines without a tab are notes across the full width. */
export const TIP_LONG = 32;
export function tipHtml(data: string): string {
  const [t, ...ls] = data.split("\n");
  const rows = ls.map((l) => {
    const [k, v] = l.split("\t");
    if (v == null) return `<span class="mfc-tnote mfc-tfull">${esc(k)}</span>`;
    if (v.length > TIP_LONG) return `<span class="mfc-tk mfc-tfull">${esc(k)}</span><span class="mfc-tnote mfc-tfull mfc-tlong">${esc(v)}</span>`;
    return `<span class="mfc-tk">${esc(k)}</span><b class="mfc-tv">${esc(v)}</b>`;
  });
  return `<b class="mfc-gt">${esc(t)}</b>` + (rows.length ? `<div class="mfc-tg">${rows.join("")}</div>` : "");
}

/** Installs the page's listeners for the i notes, the hover tip and the tour. `root` holds the page; `pop` and `gtip` are the two floating elements. */
export function useOverlays(root: React.RefObject<HTMLElement | null>, pop: React.RefObject<HTMLDivElement | null>, gtip: React.RefObject<HTMLDivElement | null>) {
  useEffect(() => {
    const R = root.current, P = pop.current, G = gtip.current;
    if (!R || !P || !G) return;
    let btn: HTMLElement | null = null, pinned = false, closeT = 0, gcur: HTMLElement | null = null, tourOn = false;
    const close = () => { if (tourOn) return; if (btn) btn.setAttribute("aria-expanded", "false"); btn = null; pinned = false; P.hidden = true; P.classList.remove("mfc-tour"); };
    const place = (anchor: DOMRect, alignLeft: number, w: number) => {
      P.style.width = w + "px";
      const left = Math.max(12, Math.min(innerWidth - w - 12, alignLeft));
      let top = anchor.bottom + 8;
      if (top + P.offsetHeight > innerHeight - 12) top = Math.max(12, anchor.top - P.offsetHeight - 8);
      P.style.left = left + "px"; P.style.top = top + "px";
      P.style.setProperty("--ax", Math.max(12, Math.min(w - 12, anchor.left + anchor.width / 2 - left)) + "px");
      P.classList.toggle("mfc-up", top < anchor.top);
    };
    const open = (b: HTMLElement) => {
      close(); btn = b; b.setAttribute("aria-expanded", "true");
      const [t, d] = INFO[b.dataset.info || ""] || ["", ""];
      P.innerHTML = `<div class="mfc-ph"><b>${esc(t)}</b><button type="button" class="mfc-px" aria-label="Close">×</button></div><p>${esc(d)}</p>`;
      P.hidden = false;
      const row = (b.closest(".mfc-hd,.mfc-phl,.mfc-rl,.mfc-pl,.mfc-gwh") as HTMLElement) || b, r = row.getBoundingClientRect(), bb = b.getBoundingClientRect();
      place(bb, b.closest(".mfc-rl") ? bb.left - 12 : r.left, Math.min(320, innerWidth - 24));
    };
    const tour = (i: number) => {
      R.querySelectorAll(".mfc-tour-hl").forEach((x) => x.classList.remove("mfc-tour-hl"));
      if (i < 0 || i >= TOUR.length) { tourOn = false; P.hidden = true; P.classList.remove("mfc-tour"); return; }
      const s = TOUR[i], el = R.querySelector(s.sel) as HTMLElement | null;
      if (!el) { tour(i + 1); return; }
      close(); tourOn = true;
      el.classList.add("mfc-tour-hl"); el.scrollIntoView({ block: "center", behavior: "instant" as ScrollBehavior });
      P.classList.add("mfc-tour"); P.hidden = false;
      P.innerHTML = `<div class="mfc-ph"><span class="mfc-tiny">Step ${i + 1} of ${TOUR.length}</span><button type="button" class="mfc-px" data-tour="end" aria-label="Close the tour">×</button></div><b class="mfc-tt2">${esc(s.title)}</b><p>${esc(s.text)}</p><div class="mfc-tnav">${i ? `<button type="button" class="mfc-btn mfc-sm" data-tour="${i - 1}">Back</button>` : "<span></span>"}<button type="button" class="mfc-btn mfc-sm mfc-primary" data-tour="${i + 1}">${i === TOUR.length - 1 ? "Done" : "Next"}</button></div>`;
      const r = el.getBoundingClientRect();
      place(r, r.left + 16, Math.min(320, innerWidth - 24));
      (P.querySelector(".mfc-primary") as HTMLElement)?.focus();
    };
    const gHide = () => { gcur = null; G.classList.remove("mfc-on"); };
    const gPlace = (x: number, y: number) => { const w = G.offsetWidth, h = G.offsetHeight; G.style.left = Math.max(8, Math.min(innerWidth - w - 8, x + 14)) + "px"; G.style.top = Math.max(8, y + 18 + h > innerHeight - 8 ? y - h - 14 : y + 18) + "px"; };
    const gShow = (el: HTMLElement, x: number, y: number) => {
      gcur = el;
      G.innerHTML = tipHtml(el.getAttribute("data-tip") || "");
      G.classList.add("mfc-on"); gPlace(x, y);
    };
    const onClick = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      const tb = t.closest("[data-tour]") as HTMLElement | null;
      if (tb && P.contains(tb)) { e.stopPropagation(); const v = tb.dataset.tour!; tour(v === "end" ? -1 : +v); return; }
      if (t.closest(".mfc-px") && P.contains(t)) { const b = btn; close(); b?.focus(); return; }
      const ib = t.closest("[data-info]") as HTMLElement | null;
      if (ib && R.contains(ib)) { e.preventDefault(); e.stopPropagation(); if (btn === ib && pinned) close(); else { open(ib); pinned = true; } return; }
      if (t.closest("[data-act=tour]") && R.contains(t)) { tour(0); return; }
      if (!P.contains(t) && !tourOn) close();
      // a tap shows the hover tip of what was tapped (phones have no hover)
      const tt = t.closest("[data-tip]") as HTMLElement | null;
      if (tt && R.contains(tt) && (e as PointerEvent).pointerType === "touch") gShow(tt, e.clientX, e.clientY);
    };
    const onOver = (e: PointerEvent) => {
      const t = e.target as HTMLElement;
      if (e.pointerType !== "touch" && !tourOn) {
        const ib = t.closest?.("[data-info]") as HTMLElement | null;
        if (ib && R.contains(ib)) { clearTimeout(closeT); if (btn !== ib) { open(ib); pinned = false; } }
        else if (t.closest?.("#mfc-pop")) clearTimeout(closeT);
        else if (btn && !pinned) { clearTimeout(closeT); closeT = window.setTimeout(() => { if (!pinned) close(); }, 220); }
      }
      const tt = t.closest?.("[data-tip]") as HTMLElement | null;
      if (!tt || !R.contains(tt) || t.closest("[data-info]")) { if (gcur) gHide(); return; }
      if (tt !== gcur && e.pointerType !== "touch") gShow(tt, e.clientX, e.clientY);
    };
    const onMove = (e: PointerEvent) => { if (gcur) gPlace(e.clientX, e.clientY); };
    const onFocus = (e: FocusEvent) => { const t = e.target as HTMLElement; if (t.matches?.("[data-tip]") && R.contains(t)) { const r = t.getBoundingClientRect(); gShow(t, r.left, r.bottom - 10); } };
    const onBlur = (e: FocusEvent) => { if ((e.target as HTMLElement) === gcur) gHide(); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { if (tourOn) tour(-1); close(); gHide(); } };
    const onScroll = () => { if (!tourOn) close(); gHide(); if (tourOn) { const el = R.querySelector(".mfc-tour-hl"); const r = el?.getBoundingClientRect(); if (!r || r.bottom < 0 || r.top > innerHeight) tour(-1); } };
    document.addEventListener("click", onClick, true);
    document.addEventListener("pointerover", onOver);
    document.addEventListener("pointermove", onMove);
    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onBlur);
    document.addEventListener("keydown", onKey);
    addEventListener("scroll", onScroll, { passive: true });
    return () => {
      document.removeEventListener("click", onClick, true); document.removeEventListener("pointerover", onOver); document.removeEventListener("pointermove", onMove);
      document.removeEventListener("focusin", onFocus); document.removeEventListener("focusout", onBlur); document.removeEventListener("keydown", onKey);
      removeEventListener("scroll", onScroll);
      tourOn = false; close();
    };
  }, [root, pop, gtip]);
}
