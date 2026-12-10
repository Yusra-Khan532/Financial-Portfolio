// @vitest-environment jsdom
// Task #621, pack 04 (Hide amounts): the mask. Every rupee amount of the member's money inside a data-p1-hide part reads "₹ ••••" (text, title,
// aria-label), percentages, counts, scores and marked prices stay, illustrations stay, and Show amounts puts back the exact text.
import { afterEach, describe, expect, it } from "vitest";
import { MASK, holdMask, maskText, readHidden, setHidden } from "./mask";

const tick = () => new Promise((r) => setTimeout(r, 0));
afterEach(() => { document.body.innerHTML = ""; localStorage.clear(); });

describe("maskText", () => {
  it("masks each amount with its sign and unit, and leaves percentages and counts", () => {
    expect(maskText("▲ ₹7.32 L +17.7%")).toBe(`▲ ${MASK} +17.7%`);
    expect(maskText("−₹28,507 (−16.1%) on ₹1.77 L invested")).toBe(`${MASK} (−16.1%) on ${MASK} invested`);
    expect(maskText("+₹1,23,060 · 138 holdings · ₹1.20 Cr")).toBe(`${MASK} · 138 holdings · ${MASK}`);
    expect(maskText("Score 71 · 22.3% · 114 shares")).toBe("Score 71 · 22.3% · 114 shares");
  });
  it("leaves FinLit's size scale and the cost on ₹1 lakh as written", () => {
    expect(maskText("About ₹425 a year on ₹1 lakh. AMFI, 6 Nov.")).toBe("About ₹425 a year on ₹1 lakh. AMFI, 6 Nov.");
    expect(maskText("Large above ₹75,000 Cr, Mid ₹25,000 to 75,000 Cr, Small ₹10,000 to 25,000 Cr, Micro below ₹10,000 Cr")).toMatch(/^Large above ₹75,000 Cr, Mid ₹25,000 to 75,000 Cr/);
    expect(maskText("₹4,620 on ₹1 lakh; your ₹8.58 L")).toBe(`₹4,620 on ₹1 lakh; your ${MASK}`);
  });
  it("inside a rupee chart axis (data-p1-amt) masks every figure but not percentages", () => {
    expect(maskText("40k 3.2 L 12.5%", true)).toBe("•••• •••• 12.5%");
  });
});

describe("the mask on the page", () => {
  it("masks amounts in data-p1-hide parts only, keeps data-p1-keep, titles and aria too, and restores the exact text", async () => {
    document.body.innerHTML = `<main><div data-p1-hide><p id="big">₹48.62 L</p><b id="split">₹<!---->3,89,302</b><span id="px" data-p1-keep>₹1,210.50</span>
      <span id="t" title="Value now ₹3,76,640" aria-label="All together: ₹8.86 L. You are here">x</span><input id="i" value="₹500"><p id="pc">+17.7% · 6 shares</p></div>
      <p id="market">FII +₹4,986 Cr</p></main>`;
    const before = document.body.innerHTML;
    const release = holdMask();
    const $ = (id: string) => document.getElementById(id)!;
    expect($("big").textContent).toBe(MASK);
    expect($("split").textContent).toBe("₹ ••••");
    expect($("px").textContent).toBe("₹1,210.50");
    expect($("t").getAttribute("title")).toBe(`Value now ${MASK}`);
    expect($("t").getAttribute("aria-label")).toBe(`All together: ${MASK}. You are here`);
    expect(($("i") as HTMLInputElement).value).toBe("₹500");
    expect($("pc").textContent).toBe("+17.7% · 6 shares");
    expect($("market").textContent).toBe("FII +₹4,986 Cr");
    // a figure drawn later (new data, an opened row, a tooltip) is masked too
    const late = document.createElement("span"); late.textContent = "Gain +₹13,228"; $("big").after(late);
    $("big").firstChild!.nodeValue = "₹49.10 L";
    await tick();
    expect(late.textContent).toBe(`Gain ${MASK}`);
    expect($("big").textContent).toBe(MASK);
    release();
    expect($("big").textContent).toBe("₹49.10 L");   // the newest text, not the first
    expect(late.textContent).toBe("Gain +₹13,228");
    late.remove(); $("big").firstChild!.nodeValue = "₹48.62 L";
    expect(document.body.innerHTML).toBe(before);
  });
  it("masks a tooltip drawn at the end of the page when the button that opened it sits in a masked part", async () => {
    document.body.innerHTML = `<div data-p1-hide><button aria-describedby="tp1">i</button></div><div data-p1-keep><button aria-describedby="tp2">i</button></div>`;
    const release = holdMask();
    const t1 = document.createElement("div"); t1.id = "tp1"; t1.setAttribute("role", "tooltip"); t1.textContent = "Your ₹3,76,640 across 6 shares";
    const t2 = document.createElement("div"); t2.id = "tp2"; t2.setAttribute("role", "tooltip"); t2.textContent = "A price of ₹1,210.50";
    document.body.append(t1, t2);
    await tick();
    expect(t1.textContent).toBe(`Your ${MASK} across 6 shares`);
    expect(t2.textContent).toBe("A price of ₹1,210.50");
    release();
  });
  it("runs while any part holds it", () => {
    document.body.innerHTML = `<div data-p1-hide><p id="a">₹10,000</p></div>`;
    const r1 = holdMask(), r2 = holdMask();
    r1();
    expect(document.getElementById("a")!.textContent).toBe(MASK);
    r2();
    expect(document.getElementById("a")!.textContent).toBe("₹10,000");
  });
});

describe("the setting", () => {
  it("is one per device, in p1-hide, and tells every switch", () => {
    let n = 0; const f = () => { n += 1; }; window.addEventListener("p1-hide", f);
    expect(readHidden()).toBe(false);
    setHidden(true);
    expect(localStorage.getItem("p1-hide")).toBe("1"); expect(readHidden()).toBe(true); expect(n).toBe(1);
    setHidden(false);
    expect(readHidden()).toBe(false);
    window.removeEventListener("p1-hide", f);
  });
});
