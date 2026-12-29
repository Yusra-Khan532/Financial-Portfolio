import { axisUnit, cfScale, niceTicks, trimZeros } from "../lib/chartUnits";
import { useRef } from "react";
import { css as cssAt, drawIn, el, vgrad } from "../lib/svg";
import { MINUS, cr, nf, num } from "../lib/format";
import { useChart } from "./useChart";
import type { Series, Table } from "../lib/api";
import { ChartZoom } from "../components/ChartZoom";
import { capFirst } from "../lib/dots";

const get = (t: Table, k: string): Series => t.rows[k] || [];
const v0 = (x: number | null | undefined) => (x == null ? 0 : x);

export type FinKind = "pl" | "bs" | "cf" | "q";
export { axisUnit };

/** Statement charts: P&L (revenue bars, profit bars, margin line), balance-sheet funding stack, cash-flow groups. */
export function FinChart({ kind, pl, bs, cf, ql }: { kind: FinKind; pl: Table; bs: Table; cf: Table; ql: Table }) {
  const tip = useRef<HTMLDivElement>(null);
  const { wrap, svg } = useChart((s, W, first, fill) => {
    const css = (v: string) => cssAt(v, s);   // developer file 45: colours are read where the chart sits, so the report's palette (styles/report45.css) applies
      // fill (task #167): the full-screen view's room, used by every chart below
    const small = W < 560;
    const showTip = (html: (d: HTMLElement) => void, i: number, step: number, x0: number, H: number) => {
      const t = tip.current; if (!t) return;
      const r = s.getBoundingClientRect(); t.hidden = false; t.replaceChildren(); html(t);
      t.style.left = Math.min(Math.max(((x0 + step * (i + 0.5)) / W) * r.width, 90), r.width - 90) + "px"; t.style.top = (H > 0 ? 60 : 60) + "px";
    };
    const hoverBands = (n: number, x0: number, step: number, H: number, render: (i: number, d: HTMLElement) => void) => {
      for (let i = 0; i < n; i++) {
        const r = el("rect", { x: x0 + step * i, y: 0, width: step, height: H, fill: "transparent", rx: 8 }, s);
        r.addEventListener("pointerenter", () => { r.setAttribute("fill", css("--gold-soft")); showTip((d) => render(i, d), i, step, x0, H); });
        r.addEventListener("pointerleave", () => { r.setAttribute("fill", "transparent"); if (tip.current) tip.current.hidden = true; });
      }
    };
    const line = (d: HTMLElement, text: string, cls = "", tag = "span") => { const e = document.createElement(tag); e.className = cls; e.textContent = text; d.appendChild(e); };
    const axisText = (x: number, y: number, t: string, anchor = "middle", fill = css("--faint"), weight = 400) =>
      (el("text", { x, y, fill, "font-size": 11, "text-anchor": anchor, "font-weight": weight, "font-family": "Inter Variable, Inter, monospace" }, s).textContent = t);

    if (kind === "pl" || kind === "q") {
      const t = kind === "pl" ? pl : ql, labels = t.periods, n = labels.length;
      // one value per period even when a line is missing (a row the provider does not report would otherwise draw NaN)
      const rev = labels.map((_, i) => v0(get(t, "revenue")[i])), np = labels.map((_, i) => v0(get(t, "net_profit")[i]));
      // tasks #940 and #944: a period whose revenue is not known (or is nil) has no bar, no margin and a dash, never "0" and "0.0%"
      const known = labels.map((_, i) => get(t, "revenue")[i] != null);
      const margin = rev.map((r, i) => (r > 0 && get(t, "net_profit")[i] != null ? (np[i] / r) * 100 : null)), margins = margin.map((m) => m ?? 0);
      const H = Math.max(small ? 320 : 360, fill ?? 0); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.style.height = H + "px";
      const pl_ = 50, pr = 46, step = (W - pl_ - pr) / n, bw = Math.min(54, step * 0.52), topH = H * 0.44, botT = topH + 40, botH = H - botT - 28;
      const rmx = niceTicks(Math.max(...rev, 1)).top, nmx = niceTicks(Math.max(...np.map(Math.abs), 1)).top, mmx = Math.max(...margins.map(Math.abs), 1) * 1.2;
      // developer file 45: revenue and net profit are this company, so both are blue (the latest period full, earlier ones light); the margin line is the
      // palette's second colour (they were orange, green and violet)
      const gRev = vgrad(s, css("--c1"), 0.45, 0.18), gGold = vgrad(s, css("--c1"), 1, 0.55), gNp = gRev, gLoss = vgrad(s, css("--loss"), 0.9, 0.4);
      const ru = axisUnit(Math.max(rmx, nmx)), nu = ru;   // round tops (5,000 not 4,873); one unit for both panels, rupees crore until a lakh crore
      axisText(0, 10, `REVENUE · ${capFirst(ru.label)}`, "start", css("--muted"), 600); axisText(0, botT - 10, `NET PROFIT · ${capFirst(nu.label)}`, "start", css("--muted"), 600); axisText(W, botT - 10, "NET MARGIN %", "end", css("--c2"), 600);
      [0, 0.5, 1].forEach((f) => { const yy = 20 + (1 - f) * (topH - 20); el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: css("--border"), "stroke-dasharray": "3 5" }, s); if (known.some(Boolean)) axisText(pl_ - 8, yy + 4, trimZeros(nf((rmx * f) / ru.div, ru.digits)), "end"); });
      [0, 0.5, 1].forEach((f) => { const yy = botT + (1 - f) * botH; el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: css("--border"), "stroke-dasharray": "3 5" }, s); axisText(pl_ - 8, yy + 4, trimZeros(nf((nmx * f) / nu.div, nu.digits)), "end"); });
      if (margin.some((m) => m != null)) [0, 0.5, 1].forEach((f) => axisText(W - pr + 8, botT + (1 - f) * botH + 4, trimZeros(nf(mmx * f, 1)), "start", css("--faint")));
      let ml = "";
      labels.forEach((lab, i) => {
        const cx = pl_ + step * (i + 0.5), last = i === n - 1, rh = (rev[i] / rmx) * (topH - 20);
        if (known[i]) el("rect", { x: cx - bw / 2, y: topH - rh, width: bw, height: Math.max(0, rh), rx: 6, fill: last ? gGold : gRev }, s);
        if (!small || last || !known[i]) axisText(cx, topH - rh - 7, known[i] ? nf(rev[i] / ru.div, ru.digits) : "—", "middle", last ? css("--gold") : css("--muted"), 600);
        const nh = (Math.abs(np[i]) / nmx) * botH;
        el("rect", { x: cx - bw / 2, y: botT + botH - nh, width: bw, height: Math.max(0, nh), rx: 6, fill: np[i] < 0 ? gLoss : last ? gGold : gNp }, s);
        if (margin[i] != null) ml += `${i && margin[i - 1] != null ? "L" : "M"}${cx},${botT + (1 - Math.max(0, margins[i]) / mmx) * botH}`;
        axisText(cx, H - 6, lab.replace(/^(\w{3}) 20(\d\d)$/, "$1 $2"), "middle", last ? css("--gold") : css("--faint"), last ? 700 : 400);
      });
      if (ml) drawIn(el("path", { d: ml, fill: "none", stroke: css("--c2"), "stroke-width": 2.4, "stroke-linejoin": "round" }, s), first);
      labels.forEach((_, i) => margin[i] != null && el("circle", { cx: pl_ + step * (i + 0.5), cy: botT + (1 - Math.max(0, margins[i]) / mmx) * botH, r: 4.5, fill: css("--c2"), stroke: css("--s1"), "stroke-width": 2 }, s));
      hoverBands(n, pl_, step, H, (i, d) => { line(d, labels[i], "faint"); line(d, known[i] ? `Revenue ₹${cr(rev[i])} Cr` : "Revenue —", "", "b"); line(d, `Net profit ₹${num(np[i], 0)} Cr · Margin ${margin[i] == null ? "—" : nf(margins[i], 1) + "%"}`, "muted"); });
    } else if (kind === "bs") {
      const labels = bs.periods, n = labels.length, H = Math.max(320, fill ?? 0); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.style.height = H + "px";
      const pl_ = 50, pr = 16, pt = 22, pb = 28, step = (W - pl_ - pr) / n, bw = Math.min(64, step * 0.56);
      const eq = get(bs, "total_equity").map(v0), bo = get(bs, "borrowings").map(v0), ta = get(bs, "total_assets").map(v0);
      const oth = ta.map((a, i) => Math.max(0, a - eq[i] - bo[i])), mx = niceTicks(Math.max(...ta, 1)).top, bu = axisUnit(mx);
      const parts: [string, number[], string][] = [["Equity + reserves", eq, "--c1"], ["Borrowings", bo, "--c2"], ["Other liabilities", oth, "--c4"]];
      const fills = parts.map(([, , c]) => vgrad(s, css(c), 0.95, 0.6));
      [0, 0.5, 1].forEach((f) => { const yy = pt + (1 - f) * (H - pt - pb); el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: css("--border"), "stroke-dasharray": "3 5" }, s); axisText(pl_ - 8, yy + 4, trimZeros(nf((mx * f) / bu.div, bu.digits)), "end"); });
      axisText(0, 10, `TOTAL FUNDING · ${capFirst(bu.label)}`, "start", css("--muted"), 600);
      labels.forEach((lab, i) => {
        const cx = pl_ + step * (i + 0.5); let base = H - pb;
        parts.forEach(([, arr], k) => { const h = (arr[i] / mx) * (H - pt - pb); el("rect", { x: cx - bw / 2, y: base - h, width: bw, height: Math.max(0, h - 2), rx: k === 2 ? 6 : 3, fill: fills[k] }, s); base -= h; });
        axisText(cx, base - 8, nf(ta[i] / bu.div, bu.digits), "middle", i === n - 1 ? css("--gold") : css("--muted"), 600); axisText(cx, H - 6, lab, "middle");
      });
      hoverBands(n, pl_, step, H, (i, d) => { line(d, `${labels[i]} · Funded by`, "faint"); line(d, `₹${cr(ta[i])} Cr`, "", "b"); parts.forEach(([nm, arr]) => line(d, `${nm} ₹${cr(arr[i])} Cr`, "muted", "div")); });
    } else {
      // task #725 (change 25): the cash-flow chart redrawn: a tighter scale with a grid line at every round step (every whole number in ₹ L Cr), wider
      // bars in one colour per stream (a bar below zero keeps its colour), and the value on every bar and on every free-cash-flow point where it fits
      const labels = cf.periods, n = labels.length, H = Math.max(340, fill ?? 0); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.style.height = H + "px";
      const pl_ = 50, pr = 16, pt = 30, pb = 30, step = (W - pl_ - pr) / n, bw = Math.max(6, Math.min(36, step * 0.16)), gap = Math.max(3, bw * 0.18), wide = step >= 120;
      const op = get(cf, "operating").map(v0), inv = get(cf, "investing").map(v0), fin = get(cf, "financing").map(v0), fcf = get(cf, "free_cash_flow").map(v0);
      const all = [...op, ...inv, ...fin, ...fcf], cu = axisUnit(Math.max(...all.map(Math.abs), 1));
      const sc = cfScale(Math.min(...all, 0) / cu.div, Math.max(...all, 0) / cu.div), pad = wide ? 16 : 4;
      const y = (v: number) => pt + pad + ((sc.hi - v / cu.div) / (sc.hi - sc.lo)) * (H - pt - pb - pad * 2);
      const val = (v: number) => (v < 0 ? MINUS : "") + nf(Math.abs(v) / cu.div, cu.digits);
      axisText(0, 10, `CASH FLOW · ${capFirst(cu.label)}`, "start", css("--muted"), 600);
      sc.ticks.forEach((t) => { const yy = y(t * cu.div), zero = Math.abs(t) < 1e-9; el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: zero ? css("--border-strong") : css("--border"), "stroke-dasharray": zero ? "" : "3 5" }, s); axisText(pl_ - 8, yy + 4, zero ? "0" : trimZeros((t < 0 ? MINUS : "") + nf(Math.abs(t), sc.digits)), "end"); });
      const keys: [string, number[], string][] = [["Operating", op, "--c3"], ["Investing", inv, "--c2"], ["Financing", fin, "--c4"]];
      const z = y(0);
      labels.forEach((lab, i) => {
        const cx = pl_ + step * (i + 0.5), x0 = cx - (keys.length * bw + (keys.length - 1) * gap) / 2;
        keys.forEach(([, arr, c], j) => {
          const v = arr[i], bx = x0 + j * (bw + gap), top = Math.min(y(v), z), hh = Math.max(1, Math.abs(y(v) - z));
          el("rect", { x: bx, y: top, width: bw, height: hh, rx: 3, fill: css(c) }, s);
          if (wide) axisText(bx + bw / 2, v >= 0 ? top - 5 : top + hh + 13, val(v), "middle", css("--muted"), 600);
        });
        axisText(cx, H - 6, lab, "middle", i === n - 1 ? css("--gold") : css("--faint"), i === n - 1 ? 700 : 400);
      });
      const fl = labels.map((_, i) => `${i ? "L" : "M"}${(pl_ + step * (i + 0.5)).toFixed(1)},${y(fcf[i]).toFixed(1)}`).join("");
      el("path", { d: fl, fill: "none", stroke: css("--s1"), "stroke-width": 6, "stroke-linejoin": "round", "stroke-linecap": "round" }, s);
      drawIn(el("path", { d: fl, fill: "none", stroke: css("--c1"), "stroke-width": 2.4, "stroke-linejoin": "round" }, s), first);
      labels.forEach((_, i) => {
        const cx = pl_ + step * (i + 0.5), cy = y(fcf[i]);
        el("path", { d: `M${cx},${cy - 6}L${cx + 6},${cy}L${cx},${cy + 6}L${cx - 6},${cy}Z`, fill: css("--c1"), stroke: css("--s1"), "stroke-width": 1.5 }, s);
        if (wide) { const t = el("text", { x: cx, y: cy - 11, fill: css("--c1"), "font-size": 11, "font-weight": 700, "text-anchor": "middle", "paint-order": "stroke", stroke: css("--s1"), "stroke-width": 4, "stroke-linejoin": "round", "font-family": "Inter Variable, Inter, sans-serif" }, s); t.textContent = val(fcf[i]); }
      });
      hoverBands(n, pl_, step, H, (i, d) => { line(d, labels[i], "faint"); line(d, `Free cash flow ₹${num(fcf[i], 0)} Cr`, "", "b"); keys.forEach(([nm, arr]) => line(d, `${nm} ₹${num(arr[i], 0)} Cr`, "muted", "div")); });
    }
  }, [kind, pl, bs, cf, ql]);
  return <ChartZoom label="Financial statement chart"><div className="chart" ref={wrap}><svg ref={svg} role="img" aria-label="Financial statement chart" /><div className="tip" ref={tip} hidden /></div></ChartZoom>;
}
