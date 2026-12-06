// @vitest-environment jsdom
// Task #542 (dev pack 5.4.2), item 59 a to f: the company report's Industry section, "Where it is in the cycle" (and the industry page's wording, 59b).
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import ferrous from "../../lib/__fixtures__/sectors/ferrous-metals.json";
import type { GroupRow, IndustryPage } from "../../lib/sectors";
import { CAN_COME_NEXT, STATE_LEGEND, cycleNotes, cycleStep } from "../../lib/industryPack";
import { WORD } from "../../lib/pulsePack";
import { PulseView, lastSix, orderNotes } from "./IndustryNow";

const SRC = resolve(__dirname, "../..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const code = (p: string) => read(p).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
afterEach(cleanup);
const P = { ...(ferrous as unknown as IndustryPage), date: "2026-11-20" } as IndustryPage;
const at = (code: string) => ({ ...P, state_code: code }) as IndustryPage;
const view = (p: IndustryPage) => { render(<MemoryRouter><PulseView g={p as unknown as GroupRow} page={p} ind="Ferrous Metals" /></MemoryRouter>); return document.getElementById("ws-now")!; };
const steps = (v: HTMLElement) => [...v.querySelectorAll(".ws54-cycle li")].map((li) => li.textContent);

describe("59a: the cycle is a loop", () => {
  it("the way back from Losing steam to Below trend is drawn under the four stages, with its words", () => {
    const v = view(P);
    const loop = v.querySelector(".ws54-cycle + .ws54-loop")!;
    expect(loop.textContent).toBe("back to below trend, and round again");
    const css = read("stock/pack/stands.css");
    expect(css).toMatch(/\.ws54-loop \{ position: relative; height: 12px; margin: 0 12\.5% 22px; border: 1\.5px solid var\(--sp-faint\); border-top: 0;/);   // from the last stage's middle to the first's
    expect(css).toMatch(/\.ws54-loop::before \{[^}]*border-bottom: 7px solid/);                                                                            // its arrow points up at Below trend
  });
});

describe("59b: 'can come next', the same words on the company page and the industry page", () => {
  it("the stage after the current one says can come next; no page says 'next in the cycle' or 'usually next'", () => {
    expect(cycleNotes(P).bouncing).toBe("can come next");
    expect(steps(view(P))[1]).toBe("Bouncing backcan come next");
    expect(orderNotes("behind_slipping", null).behind_gaining).toBe(CAN_COME_NEXT);
    const sp = read("components/sectors/pack/SectorPage.tsx");
    expect(sp).toContain("<em>{CAN_COME_NEXT}</em>");
    for (const f of ["components/sectors/pack/SectorPage.tsx", "stock/pack/IndustryNow.tsx", "lib/industryPack.ts"]) expect(code(f), f).not.toMatch(/"usually next"|"next in the cycle"|<em>usually next<\/em>/);
  });
});

describe("59c: 'here on <the date of the reading>', from the data", () => {
  it("the current stage says here on 20 Nov, the reading's date, not 'here now'", () => {
    expect(steps(view(P))[0]).toBe("Below trendhere on 20 Nov");
    cleanup();
    expect(steps(view({ ...P, date: "2026-10-29" } as IndustryPage))[0]).toBe("Below trendhere on 29 Oct");
  });
});

describe("59d: the deep fall is a kind of Bouncing back; No clear signal is between stages", () => {
  it("Bouncing back after a deep fall sits on Bouncing back, and says so", () => {
    expect(cycleStep("crash")).toBe("bouncing");
    const v = view(at("thrust_cap"));
    expect(v.querySelector(".ws54-cycle li.on")!.textContent).toBe("Bouncing backhere on 20 Nov · after a deep fall");
    expect(steps(v)[2]).toBe("Rising togethercan come next");
  });
  it("No clear signal: the cycle still shows, no stage is lit, and a line says it is between stages", () => {
    expect(cycleStep("no_signal")).toBeNull();
    const v = view(at("neutral"));
    expect(v.querySelectorAll(".ws54-cycle li")).toHaveLength(4);
    expect(v.querySelector(".ws54-cycle li.on")).toBeNull();
    expect(v.querySelector(".ws54-btw")!.textContent).toBe("Between stages on 20 Nov: No clear signal. Ferrous Metals is in none of the four stages at the moment.");
    expect(v.textContent).not.toContain("can come next");
  });
});

describe("59e: the legend in the cycle's order", () => {
  it("Below trend, (the deep fall,) Bouncing back, Rising together, Losing steam, then No clear signal: Sector Pulse's order, whatever order the strip shows them in", () => {
    expect(STATE_LEGEND).toEqual(["sold_off", "crash", "bouncing", "rising", "losing", "no_signal"]);
    const v = view(P);
    const got = [...v.querySelectorAll(".ws54-lgd li")].map((li) => li.textContent);
    expect(got.length).toBeGreaterThan(2);
    expect(got).toEqual(STATE_LEGEND.map((s) => WORD[s]).filter((w) => got.includes(w)));
    expect(got[0]).toBe(WORD.sold_off); expect(got[got.length - 1]).toBe(WORD.no_signal);
    expect(lastSix(P).bands[0].state_code).not.toBe("washout");   // the strip starts with another state, so the order is the legend's own
    expect(read("components/sectors/pack/SectorPage.tsx")).toContain('<ul className="spx-yk">{STATE_LEGEND.map(');
  });
});

describe("59f: the arrows are centred between the stages", () => {
  it("each arrow is as wide as the gap and sits in it (it sat half under the next stage), and in the middle of the stage's height", () => {
    const css = read("stock/pack/stands.css");
    expect(css).toMatch(/\.ws54-cycle \{ --ws54-gap: 16px;[^}]*gap: 8px var\(--ws54-gap\);/);
    expect(css).toMatch(/\.ws54-cycle li:not\(:last-child\)::after \{ content: "→"; position: absolute; right: calc\(-1 \* var\(--ws54-gap\) - 1px\); width: var\(--ws54-gap\); top: 50%; transform: translateY\(-50%\); text-align: center;/);
  });
});
