// @vitest-environment jsdom
// Task #630 (point 10): on the P/E, EPS & PEG calculator the (i) sits outside its <label>, beside the label text (point 20). The explanation keeps clear of
// the whole field it explains (.eps-f: label row, input and message line), not just the label, so it no longer covers its own input (the team saw the
// Weighted average shares tooltip sit on the Weighted average shares box).
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { ownField, placeFloating } from "./floating";

type R = { left: number; top: number; width: number; height: number };
const rect = (el: Element, r: R) => { (el as HTMLElement).getBoundingClientRect = () => ({ ...r, x: r.left, y: r.top, right: r.left + r.width, bottom: r.top + r.height, toJSON: () => ({}) }) as DOMRect; };
const size = (el: HTMLElement, w: number, h: number) => { Object.defineProperty(el, "offsetWidth", { configurable: true, value: w }); Object.defineProperty(el, "offsetHeight", { configurable: true, value: h }); };
const hits = (b: { left: number; top: number }, w: number, h: number, r: R) => b.left < r.left + r.width && b.left + w > r.left && b.top < r.top + r.height && b.top + h > r.top;

beforeEach(() => {
  Object.defineProperty(document.documentElement, "clientWidth", { configurable: true, value: 1150 });
  Object.defineProperty(window, "innerHeight", { configurable: true, value: 900 });
});
afterEach(() => { document.body.innerHTML = ""; });

function epsForm() {
  document.body.innerHTML = `
    <div class="dcf-f eps-f" id="npf"><div class="eps-lab"><label for="np">Net profit (₹ crore)</label><button class="info">i</button></div><input id="np" /></div>
    <div class="dcf-f eps-f" id="shf"><div class="eps-lab"><label for="sh">Weighted average shares (crore)</label>⁠<button class="info" id="i">i</button></div><input id="sh" /><div class="eps-msg"></div></div>
    <div class="pop" id="pop"></div>`;
  const $ = (id: string) => document.getElementById(id)!;
  const input: R = { left: 155, top: 424, width: 250, height: 44 }, above: R = { left: 155, top: 250, width: 310, height: 50 };
  rect($("np"), above);                                            // the field above, a little larger
  rect($("shf"), { left: 155, top: 396, width: 250, height: 90 });
  rect($("i"), { left: 260, top: 400, width: 18, height: 18 });
  rect($("sh"), input);                                            // its own input, right under the (i)
  const pop = $("pop"); size(pop, 310, 228); rect(pop, { left: 0, top: 0, width: 310, height: 228 });
  return { anchor: $("i"), pop, input };
}

describe("task #630 (10): an EPS tooltip keeps off its own input", () => {
  it("the (i)'s own field is the .eps-f round it, input included (it was the <label> alone)", () => {
    const { anchor } = epsForm();
    const own = ownField(anchor)!;
    expect(own.id).toBe("shf");
    expect(own.contains(document.getElementById("sh"))).toBe(true);
  });
  it("placed with that field, the box does not cover the input; without it, it did", () => {
    const { anchor, pop, input } = epsForm();
    const was = placeFloating(anchor, pop, { whole: true });
    expect(hits(was, 310, was.maxH, input)).toBe(true);
    const now = placeFloating(anchor, pop, { whole: true, own: ownField(anchor) });
    expect(hits(now, 310, now.maxH, input)).toBe(false);
    expect(now.side).toBe("above");
    expect(now.maxH).toBe(228);   // whole, not a scrolling strip
  });
});
