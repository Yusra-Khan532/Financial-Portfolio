import { axisUnit, cfScale, niceTicks, trimZeros } from "../lib/chartUnits";
import { useRef } from "react";
import { css as cssAt, drawIn, el, vgrad } from "../lib/svg";
import { MINUS, cr, nf, num, rs } from "../lib/format";
import { useChart } from "./useChart";
import type { Series, Table } from "../lib/api";
import { ChartZoom } from "../components/ChartZoom";
import { capFirst } from "../lib/dots";

// a line the company does not report (an insurer's borrowings) is a row of blanks, not an empty list: an empty one made every height after it "not a number" and the bars vanished
const get = (t: Table, k: string): Series => (t.rows[k]?.length ? t.rows[k] : t.periods.map(() => null));
/** "FY19" where it fits, "'19" where the years would run into each other (a phone). */
const yl = (lab: string, step: number) => (step < 40 ? lab.replace(/^FY/, "'") : lab);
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
      (el("text", { x, y, fill, "font-size": 12, "text-anchor": anchor, "font-weight": weight, "font-family": "Inter Variable, Inter, monospace" }, s).textContent = t);

    if (kind === "pl" || kind === "q") {
      const t = kind === "pl" ? pl : ql, labels = t.periods, n = labels.length;
      // one value per period even when a line is missing (a row the provider does not report would otherwise draw NaN)
      const rev = labels.map((_, i) => v0(get(t, "revenue")[i])), np = labels.map((_, i) => v0(get(t, "net_profit")[i]));
      // tasks #940 and #944: a period whose revenue is not known (or is nil) has no bar, no margin and a dash, never "0" and "0.0%"
      const known = labels.map((_, i) => get(t, "revenue")[i] != null);
      const margin = rev.map((r, i) => (r > 0 && get(t, "net_profit")[i] != null ? (np[i] / r) * 100 : null)), margins = margin.map((m) => m ?? 0);
      const H = Math.max(small ? 320 : 360, fill ?? 0); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.style.height = H + "px";
      const pl_ = 50, pr = 46, step = (W - pl_ - pr) / n, bw = Math.min(54, step * 0.52), topH = H * 0.44, botT = topH + 40, botH = H - botT - 28;
      const rmx = niceTicks(Math.max(...rev, 1)).top, nice = (x: number) => (x > 0 ? niceTicks(x).top : 0);
      // 25 Dec 2026: a loss is drawn below the zero line and so is its margin (a loss stood up as a red bar and every negative margin sat at zero). Profit and
      // margin share one zero line: each side takes the larger of the two shares it needs, so the scales still fit their own figures.
      // each side has the same number of round steps on both scales, so every label is a round figure (one read "−33,333")
      const stepOf = (lo: number, hi: number) => nice(Math.max((hi - lo) / 3, 1e-9)), nMax = Math.max(...np, 0), nMin = Math.min(...np, 0), mMax = Math.max(...margins, 0), mMin = Math.min(...margins, 0);
      const pick = () => { let a = stepOf(nMin, nMax), b = stepOf(mMin, mMax); for (let k = 0; k < 6; k++) { const up = Math.max(Math.ceil(nMax / a - 1e-9), Math.ceil(mMax / b - 1e-9)), dn = Math.max(Math.ceil(-nMin / a - 1e-9), Math.ceil(-mMin / b - 1e-9)); if (up + dn <= 4) return { a, b, up: up || (dn ? 0 : 1), dn }; a = nice(a * 1.01); b = nice(b * 1.01); } return { a, b, up: Math.max(1, Math.ceil(nMax / a)), dn: Math.max(Math.ceil(-nMin / a), Math.ceil(-mMin / b)) }; };
      const g = pick(), below = g.dn / (g.up + g.dn), nTop = g.a * g.up, nBot = g.a * g.dn, mTop = g.b * g.up, mBot = g.b * g.dn;
      // developer file 45: revenue and net profit are this company, so both are blue (the latest period full, earlier ones light); the margin line is the
      // palette's second colour (they were orange, green and violet)
      const gRev = vgrad(s, css("--c1"), 0.45, 0.18), gGold = vgrad(s, css("--c1"), 1, 0.55), gNp = gRev, gLoss = vgrad(s, css("--loss"), 0.9, 0.4);
      const ru = axisUnit(rmx), nu = axisUnit(Math.max(nTop, nBot));   // round tops (5,000 not 4,873); each panel in its own unit, named beside it (a ₹4,743 Cr profit read "0.05" on a lakh-crore axis)
      const zero = botT + botH * (1 - below), yn = (v: number) => zero - (v >= 0 ? (nTop ? (v / nTop) * (zero - botT) : 0) : -((-v) / nBot) * (botT + botH - zero)), ym = (v: number) => zero - (v >= 0 ? (mTop ? (v / mTop) * (zero - botT) : 0) : -((-v) / mBot) * (botT + botH - zero));
      axisText(0, 10, `REVENUE · ${capFirst(ru.label)}`, "start", css("--muted"), 600); axisText(0, botT - 10, `NET PROFIT · ${capFirst(nu.label)}`, "start", css("--muted"), 600); axisText(W, botT - 10, "NET MARGIN %", "end", `color-mix(in srgb, ${css("--c2")} 70%, ${css("--text")})`, 600);
      [0, 0.5, 1].forEach((f) => { const yy = 20 + (1 - f) * (topH - 20); el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: css("--border"), "stroke-dasharray": "3 5" }, s); if (known.some(Boolean)) axisText(pl_ - 8, yy + 4, trimZeros(nf((rmx * f) / ru.div, ru.digits)), "end"); });
      const room = (a: number, b: number) => Math.abs(a - b) >= 16;   // two labels never sit on each other
      Array.from({ length: g.up + g.dn + 1 }, (_, k) => [(g.up - k) * g.a, (g.up - k) * g.b]).forEach(([nv, mv], i, all) => {
        const yy = yn(nv), z = nv === 0; el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: z && below ? css("--border-strong") : css("--border"), "stroke-dasharray": z && below ? "" : "3 5" }, s);
        if (!z && !room(yy, zero) && i < all.length) return;
        axisText(pl_ - 8, yy + 4, (nv < 0 ? MINUS : "") + trimZeros(nf(Math.abs(nv) / nu.div, nu.digits)), "end"); if (margin.some((m) => m != null)) axisText(W - pr + 8, yy + 4, (mv < 0 ? MINUS : "") + trimZeros(nf(Math.abs(mv), 1)), "start", css("--faint"));
      });
      let ml = "";
      labels.forEach((lab, i) => {
        const cx = pl_ + step * (i + 0.5), last = i === n - 1, rh = (rev[i] / rmx) * (topH - 20);
        if (known[i]) el("rect", { x: cx - bw / 2, y: topH - rh, width: bw, height: Math.max(0, rh), rx: 6, fill: last ? gGold : gRev }, s);
        if (!small || last || !known[i]) axisText(cx, topH - rh - 7, known[i] ? nf(rev[i] / ru.div, ru.digits) : "—", "middle", last ? css("--gold") : css("--muted"), 600);
        const ny = yn(np[i]), nh = Math.abs(ny - zero);
        el("rect", { x: cx - bw / 2, y: Math.min(ny, zero), width: bw, height: Math.max(0, nh), rx: Math.min(6, nh / 2), fill: np[i] < 0 ? gLoss : last ? gGold : gNp }, s);
        if (margin[i] != null) ml += `${i && margin[i - 1] != null ? "L" : "M"}${cx},${ym(margins[i])}`;
        axisText(cx, H - 6, yl(lab.replace(/^(\w{3}) 20(\d\d)$/, "$1 $2"), step), "middle", last ? css("--gold") : css("--faint"), last ? 700 : 400);
      });
      if (ml) drawIn(el("path", { d: ml, fill: "none", stroke: css("--c2"), "stroke-width": 2.4, "stroke-linejoin": "round" }, s), first);
      labels.forEach((_, i) => margin[i] != null && el("circle", { cx: pl_ + step * (i + 0.5), cy: ym(margins[i]), r: 4.5, fill: css("--c2"), stroke: css("--s1"), "stroke-width": 2 }, s));
      hoverBands(n, pl_, step, H, (i, d) => { line(d, labels[i], "faint"); line(d, known[i] ? `Revenue ₹${cr(rev[i])} Cr` : "Revenue —", "", "b"); line(d, `${np[i] < 0 ? "Net loss" : "Net profit"} ${rs(np[i])} Cr · Margin ${margin[i] == null ? "—" : num(margins[i], 1) + "%"}`, "muted"); });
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
        axisText(cx, base - 8, nf(ta[i] / bu.div, bu.digits), "middle", i === n - 1 ? css("--gold") : css("--muted"), 600); axisText(cx, H - 6, yl(lab, step), "middle");
      });
      hoverBands(n, pl_, step, H, (i, d) => { line(d, `${labels[i]} · Funded by`, "faint"); line(d, `₹${cr(ta[i])} Cr`, "", "b"); parts.forEach(([nm, arr]) => line(d, `${nm} ₹${cr(arr[i])} Cr`, "muted", "div")); });
    } else {
      // task #725 (change 25): the cash-flow chart redrawn: a tighter scale with a grid line at every round step (every whole number in ₹ L Cr), wider
      // bars in one colour per stream (a bar below zero keeps its colour), and the value on every bar and on every free-cash-flow point where it fits
      const labels = cf.periods, n = labels.length, H = Math.max(340, fill ?? 0); s.setAttribute("viewBox", `0 0 ${W} ${H}`); s.style.height = H + "px";
      const pl_ = 50, pr = 16, pt = 30, pb = 30, step = (W - pl_ - pr) / n, bw = Math.max(6, Math.min(36, step * 0.16)), gap = Math.max(3, bw * 0.18), wide = step >= 120;
      const op = get(cf, "operating").map(v0), inv = get(cf, "investing").map(v0), fin = get(cf, "financing").map(v0), fcfN = get(cf, "free_cash_flow"), fcf = fcfN.map(v0);   // fcfN: a year without the figure has no point (it was drawn as 0)
      const all = [...op, ...inv, ...fin, ...fcf], cu = axisUnit(Math.max(...all.map(Math.abs), 1));
      const sc = cfScale(Math.min(...all, 0) / cu.div, Math.max(...all, 0) / cu.div), pad = wide ? 16 : 4;
      const y = (v: number) => pt + pad + ((sc.hi - v / cu.div) / (sc.hi - sc.lo)) * (H - pt - pb - pad * 2);
      const val = (v: number) => (v < 0 ? MINUS : "") + nf(Math.abs(v) / cu.div, cu.digits);
      axisText(0, 10, `CASH FLOW · ${capFirst(cu.label)}`, "start", css("--muted"), 600);
      sc.ticks.forEach((t) => { const yy = y(t * cu.div), zero = Math.abs(t) < 1e-9; el("line", { x1: pl_, x2: W - pr, y1: yy, y2: yy, stroke: zero ? css("--border-strong") : css("--border"), "stroke-dasharray": zero ? "" : "3 5" }, s); axisText(pl_ - 8, yy + 4, zero ? "0" : trimZeros((t < 0 ? MINUS : "") + nf(Math.abs(t), sc.digits)), "end"); });
      const keys: [string, number[], string][] = [["Operating", op, "--c3"], ["Investing", inv, "--c2"], ["Financing", fin, "--c4"]];
      const z = y(0);
      // 25 Dec 2026: the free cash flow's figures come first; a bar's figure is drawn only where it touches no other figure and no point (the rest is in the tip and the table)
      const taken: [number, number, number, number][] = [], free = (b: [number, number, number, number]) => taken.every((t) => b[1] < t[0] - 3 || b[0] > t[1] + 3 || b[3] < t[2] - 1 || b[2] > t[3] + 1);
      if (wide) fcfN.forEach((f, i) => { if (f == null) return; const cx = pl_ + step * (i + 0.5), cy = y(fcf[i]), w = (val(fcf[i]).length * 7.2) / 2; taken.push([cx - w, cx + w, cy - 22, cy - 8], [cx - 7, cx + 7, cy - 7, cy + 7]); });
      labels.forEach((lab, i) => {
        const cx = pl_ + step * (i + 0.5), x0 = cx - (keys.length * bw + (keys.length - 1) * gap) / 2;
        keys.forEach(([, arr, c], j) => {
          if (get(cf, ["operating", "investing", "financing"][j])[i] == null) return;
          const v = arr[i], bx = x0 + j * (bw + gap), top = Math.min(y(v), z), hh = Math.max(1, Math.abs(y(v) - z));
          el("rect", { x: bx, y: top, width: bw, height: hh, rx: 3, fill: css(c) }, s);
          const ly = v >= 0 ? top - 5 : top + hh + 13, w = (val(v).length * 7) / 2, bc = bx + bw / 2, spot: [number, number, number, number] = [bc - w, bc + w, ly - 10, ly + 3];
          if (wide && free(spot)) { taken.push(spot); axisText(bc, ly, val(v), "middle", css("--muted"), 600); }
        });
        axisText(cx, H - 6, yl(lab, step), "middle", i === n - 1 ? css("--gold") : css("--faint"), i === n - 1 ? 700 : 400);
      });
      const fl = labels.map((_, i) => (fcfN[i] == null ? "" : `${i && fcfN[i - 1] != null ? "L" : "M"}${(pl_ + step * (i + 0.5)).toFixed(1)},${y(fcf[i]).toFixed(1)}`)).join("");
      el("path", { d: fl, fill: "none", stroke: css("--s1"), "stroke-width": 6, "stroke-linejoin": "round", "stroke-linecap": "round" }, s);
      drawIn(el("path", { d: fl, fill: "none", stroke: css("--c1"), "stroke-width": 2.4, "stroke-linejoin": "round" }, s), first);
      labels.forEach((_, i) => {
        if (fcfN[i] == null) return;
        const cx = pl_ + step * (i + 0.5), cy = y(fcf[i]);
        el("path", { d: `M${cx},${cy - 6}L${cx + 6},${cy}L${cx},${cy + 6}L${cx - 6},${cy}Z`, fill: css("--c1"), stroke: css("--s1"), "stroke-width": 1.5 }, s);
        if (wide) { const t = el("text", { x: cx, y: cy - 11, fill: css("--c1"), "font-size": 12, "font-weight": 700, "text-anchor": "middle", "paint-order": "stroke", stroke: css("--s1"), "stroke-width": 4, "stroke-linejoin": "round", "font-family": "Inter Variable, Inter, sans-serif" }, s); t.textContent = val(fcf[i]); }
      });
      hoverBands(n, pl_, step, H, (i, d) => { line(d, labels[i], "faint"); line(d, fcfN[i] == null ? "Free cash flow: not reported" : `Free cash flow ${rs(fcf[i])} Cr`, "", "b"); keys.forEach(([nm, arr]) => line(d, `${nm} ${rs(arr[i])} Cr`, "muted", "div")); });
    }
  }, [kind, pl, bs, cf, ql]);
  return <ChartZoom label="Financial statement chart"><div className="chart" ref={wrap}><svg ref={svg} role="img" aria-label="Financial statement chart" /><div className="tip" ref={tip} hidden /></div></ChartZoom>;
}
