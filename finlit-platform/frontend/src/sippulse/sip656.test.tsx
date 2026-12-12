// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), SIP Pulse part, the team's words:
// "In 'Equity and hybrid net inflow, 13 months', the bottom axis label '−₹20.0k Cr' runs past the card's left edge" / "Add left padding sized to the
// longest label" / "the end labels 'Equity' and 'Hybrid' touch when the two lines end close together" / "Move end labels apart when they would overlap"
// / "the 'Share of every ₹100 of equity buying' chart shows '−124.1% All others' far below the other labels; check that figure, and keep the label
// inside the card." The figure: the shares were taken of the equity NET inflow, so when some categories had outflows the shown ones added up to more
// than 100% (Nov 2026: 224%). They are now taken of the money that went into the categories with a net inflow, and the outflows are named under it.
// In jsdom there is no canvas, so the engine measures text with its per-letter estimate; these checks use the same estimate.
import { afterEach, describe, expect, it } from "vitest";
import { mountSipPulse, type SipPulseData } from "./engine.js";
import fixture from "./fixture550.json";

const data = fixture as unknown as SipPulseData;
let host: HTMLDivElement | null = null;
let page: { destroy: () => void } | null = null;
const mount = (d: SipPulseData = data) => { host = document.createElement("div"); document.body.appendChild(host); page = mountSipPulse(host, d, { tour: false }); return host; };
afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; });
const est = (t: string, bold = false) => Math.ceil(t.length * 12 * (bold ? 0.66 : 0.62));
const num = (t: string) => Number(t.replace("−", "-").replace(/[^0-9.-]/g, ""));
const clone = () => JSON.parse(JSON.stringify(data)) as SipPulseData & { flows: { cats: { id: string; v: (number | null)[] }[]; equity: (number | null)[]; metrics: Record<string, number> } };

/** every label of an svg starts at x >= 0 and ends at x <= the svg's width */
function inside(svg: SVGSVGElement) {
  const w = Number(svg.getAttribute("width"));
  const bad: string[] = [];
  svg.querySelectorAll("text").forEach((t) => {
    const x = Number(t.getAttribute("x")), tw = est(t.textContent || "", t.classList.contains("spl-end")), a = t.getAttribute("text-anchor");
    const [l, r] = a === "end" ? [x - tw, x] : a === "middle" ? [x - tw / 2, x + tw / 2] : [x, x + tw];
    if (l < -0.5 || r > w + 0.5) bad.push(`${t.textContent} [${Math.round(l)}, ${Math.round(r)}] of ${w}`);
  });
  return bad;
}

describe("task #656: the equity and hybrid chart keeps its labels inside the card", () => {
  it("a negative axis label such as −₹20.0k Cr gets a left margin sized to it", () => {
    const d = clone();
    d.flows.equity = d.flows.equity.map((v, i) => (i === 3 ? -20000 : v));
    const svg = mount(d).querySelector("#spl-ch-eh svg") as SVGSVGElement;
    const ticks = [...svg.querySelectorAll("text[text-anchor=end]")].map((t) => t.textContent);
    expect(ticks).toContain("−₹20.0k Cr");
    expect(inside(svg)).toEqual([]);
  });
  it("the end labels Equity and Hybrid sit at least 18 px apart even when the lines end at the same value", () => {
    const d = clone();
    const last = d.flows.equity.length - 1;
    (d.flows as unknown as { hybrid: (number | null)[] }).hybrid[last] = d.flows.equity[last];
    const ends = [...mount(d).querySelectorAll("#spl-ch-eh text.spl-end")].map((t) => Number(t.getAttribute("y")));
    expect(ends).toHaveLength(2);
    expect(Math.abs(ends[0] - ends[1])).toBeGreaterThanOrEqual(18);
  });
});

describe("task #656: share of every ₹100 of equity buying", () => {
  it("the shares are of the money into categories with a net inflow: none is negative and they add up to 100%", () => {
    const svg = mount().querySelector("#spl-ch-sl svg") as SVGSVGElement;
    const right = [...svg.querySelectorAll("text:not([text-anchor]) tspan.spl-sv")].map((t) => num(t.textContent || ""));
    const left = [...svg.querySelectorAll("text[text-anchor=end] tspan.spl-sv")].map((t) => num(t.textContent || ""));
    expect(right.length).toBeGreaterThan(2);
    for (const v of [...left, ...right]) expect(v).toBeGreaterThanOrEqual(0);
    expect(Math.abs(right.reduce((a, b) => a + b, 0) - 100)).toBeLessThan(0.5);
    expect(Math.abs(left.reduce((a, b) => a + b, 0) - 100)).toBeLessThan(0.5);
  });
  it("the note names the categories with outflows and their total, and the equity net inflow", () => {
    const cap = mount().querySelector("#spl-sl-cap")!.textContent!;
    // fixture, Oct 2026: ELSS −₹577.88 Cr and Dividend Yield −₹92.82 Cr
    expect(cap).toContain("2 categories had more taken out than put in (−₹671 Cr together: ELSS (tax saver) −₹578 Cr, Dividend Yield −₹93 Cr)");
    expect(cap).toMatch(/so equity funds' net inflow was ₹32,994 Cr\.$/);
    expect(cap).toMatch(/^Shares of the ₹[\d,]+ Cr that went into the equity categories with a net inflow in October \(₹[\d,]+ Cr in September\)\./);
  });
  it("November 2026's case: the old way gave All others −124.1%; now every share is between 0 and 100", () => {
    const d = clone();
    // the live November figures for the six picked categories (₹15,527 Cr together) against an equity net inflow of ₹6,929 Cr
    const nov: Record<string, number> = { sc: 4200, mc: 3800, fc: 3300, lmc: 2000, mlc: 1300, foc: 927, lc: -3521, thm: -2245, elss: -1283, val: 200, con: 150, dy: -50, sec: -2049 };
    d.flows.cats.forEach((c) => { if (c.id in nov) c.v[c.v.length - 1] = nov[c.id]; });
    d.flows.metrics.equity = 6929;
    const h = mount(d);
    const all = [...h.querySelectorAll("#spl-ch-sl tspan.spl-sv")].map((t) => num(t.textContent || ""));
    for (const v of all) { expect(v).toBeGreaterThanOrEqual(0); expect(v).toBeLessThanOrEqual(100); }
    expect(h.querySelector("#spl-sl-cap")!.textContent).toContain("5 categories had more taken out than put in");
  });
  it("every label stays inside the card, at a phone width too (names shortened on one side only)", () => {
    const h = mount();
    const svg = h.querySelector("#spl-ch-sl svg") as SVGSVGElement;
    expect(Number(svg.getAttribute("width"))).toBe(280);          // jsdom has no layout: the chart's smallest width, narrower than a phone card
    expect(inside(svg)).toEqual([]);
    // the names are on the right; the left shows the shares only
    expect([...svg.querySelectorAll("text[text-anchor=end]")].every((t) => /^[\d.]+%$/.test(t.textContent || ""))).toBe(true);
  });
});
