// @vitest-environment jsdom
// Task #531 (team, 5 Dec 2026): in the landing page's "Six areas" explorer, replace the small play icon with a compact "▶ Video" pill badge:
// transparent background, a 1px green border, dark green text; light mint (#E5F3EC) on hover with a smooth transition; solid dark green when
// pressed; opens the tool's walkthrough video; vertically centred at the right of the name, the same in every row, no taller rows; dark mode too.
// The look is checked in the browser (4 views); these tests hold the markup, the click and the rules.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { GoLiveMarkup } from "./GoLiveMarkup";
import { initGoLive } from "./golive";
import { AREAS } from "./goliveData";

const css = readFileSync(join(__dirname, "golive.css"), "utf8");
const TOUR = { src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" };
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: async () => null, pricesLive: true };

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  HTMLMediaElement.prototype.load = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
});
afterEach(() => cleanup());

function landing() {
  const { container } = render(<main><GoLiveMarkup tour={TOUR} /></main>);
  let stop = () => {};
  act(() => { stop = initGoLive(noop); });
  return { container, stop: () => stop() };
}
const rows = (c: HTMLElement) => [...c.querySelectorAll<HTMLButtonElement>("#lp-ex .lp-ex-t > button[data-tool]")];

describe("task #531: the explorer's video badge", () => {
  it("every row with a recording shows a ▶ Video pill after the name (play icon, then the word), still a keyboard button that names the tool", () => {
    const { container, stop } = landing();
    const areas = () => [...container.querySelectorAll<HTMLButtonElement>("#lp-ex .lp-ex-a button")];   // the list is redrawn on each pick
    expect(areas()).toHaveLength(AREAS.length);
    let seen = 0;
    const badged: string[] = [];
    for (let k = 0; k < AREAS.length; k++) {
      act(() => { fireEvent.click(areas()[k]); });
      expect(container.querySelector(".lp-ex-k")!.textContent).toMatch(new RegExp(`^${AREAS[k].name} · ${AREAS[k].tools.length} tools`));
      for (const r of rows(container)) {
        const name = r.querySelector("span")!.textContent!.replace(/\s*New$/, "").trim();
        const b = r.lastElementChild as HTMLElement;
        seen++;
        if (!b.classList.contains("has")) {                                            // no recording yet: the (i) stays, no badge
          expect([b.className, b.textContent, b.getAttribute("aria-label")], name).toEqual(["lp-i", "i", `About ${name}`]);
          continue;
        }
        badged.push(name);
        expect(b.matches(".lp-i.has.lp-vb"), name).toBe(true);                       // the badge sits last in the row, right of the name
        expect(b.firstElementChild!.tagName.toLowerCase(), name).toBe("svg");          // ▶ first ...
        expect(b.querySelector(".lp-vb-t")!.textContent, name).toBe("Video");          // ... then "Video"
        expect(b.textContent, name).toBe("Video");                                     // no stray "i"
        expect([b.getAttribute("role"), b.getAttribute("tabindex"), b.dataset.rec], name).toEqual(["button", "0", name]);
        expect(b.getAttribute("aria-label"), name).toBe(`Watch ${name} in a short video`);
      }
    }
    expect(seen).toBe(AREAS.reduce((s, a) => s + a.tools.length, 0));
    expect(badged.length).toBeGreaterThanOrEqual(40);                                  // 40 of the 42 tools had a recording on 5 Dec (not yet Sharpe, Sortino)
    expect(badged).toEqual(expect.arrayContaining(["Advanced stock screener", "Company report", "FinLit Prism", "Sector Pulse", "Sector Rotation", "Mutual Fund Score", "Stress Lab"]));
    stop();
  });

  it("clicking the badge, or its word, opens that tool's walkthrough video; Enter does too", () => {
    const { container, stop } = landing();
    const dlg = document.querySelector<HTMLElement>(".lp-rec")!;
    const withVideo = rows(container).filter((x) => x.querySelector(".lp-vb"));       // rows with a recording, in the area shown first
    expect(withVideo.length).toBeGreaterThanOrEqual(3);
    for (const [i, how] of [[0, "badge"], [1, "word"], [2, "enter"]] as const) {
      const r = withVideo[i];
      const name = r.querySelector(".lp-vb")!.getAttribute("data-rec")!;
      const b = r.querySelector<HTMLElement>(".lp-vb")!;
      act(() => {
        if (how === "badge") fireEvent.click(b);
        else if (how === "word") fireEvent.click(b.querySelector(".lp-vb-t")!);
        else { b.focus(); fireEvent.keyDown(b, { key: "Enter" }); }
      });
      expect(dlg.hidden, how).toBe(false);
      expect(dlg.querySelector("h3")!.textContent, how).toMatch(new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\&]/g, "\\$&")} `));
      expect(dlg.querySelector(".lp-rec-v video"), how).not.toBeNull();
      act(() => { fireEvent.keyDown(document, { key: "Escape" }); });
      expect(dlg.hidden).toBe(true);
    }
    stop();
  });

  it("the look: a pill with a 1px green border and dark green text; mint #E5F3EC on hover with a fade; solid green when pressed; dark mode; same size, no taller row", () => {
    expect(css).toMatch(/--lpg-55: #e5f3ec;/);
    const rule = (sel: string) => { const i = css.indexOf(`${sel}{`); expect(i, sel).toBeGreaterThan(-1); return css.slice(i + sel.length + 1, css.indexOf("}", i)); };
    const base = rule(".lp-ex-t .lp-i.has");
    expect(base).toContain("background:transparent!important");
    expect(base).toContain("color:var(--gain)!important");
    expect(base).toMatch(/border:1px solid color-mix\(in srgb,var\(--gain\) \d+%,transparent\)!important/);
    expect(base).toMatch(/transition:background-color \.18s ease/);
    const pill = rule(".lp-ex-t>button>.lp-i.has.lp-vb");
    expect(pill).toContain("border-radius:var(--ui-r-pill)!important");
    expect(pill).toContain("display:inline-flex!important;align-items:center");      // vertically centred
    expect(pill).toContain("width:auto!important");
    expect(pill).toContain("height:24px!important");                                // inside the 46px desktop row
    expect(css).toContain("@media (max-width:760px){.lp-ex-t>button>.lp-i.has.lp-vb{height:26px!important}}");   // inside the 48px phone row
    expect(rule(".lp-ex-t>button:hover .lp-i.has,.lp-ex-t>button[aria-pressed=true] .lp-i.has,.lp-ex-t .lp-i.has:hover,.lp-ex-t .lp-i.has:focus-visible")).toContain("background:var(--lpg-55)!important");
    expect(rule(".lp-ex-t>button .lp-i.has:active")).toContain("background:var(--gain)!important;color:var(--lpg-25)!important");
    expect(rule(":root[data-theme=dark] .lp-ex-t>button:hover .lp-i.has,:root[data-theme=dark] .lp-ex-t>button[aria-pressed=true] .lp-i.has,:root[data-theme=dark] .lp-ex-t .lp-i.has:hover,:root[data-theme=dark] .lp-ex-t .lp-i.has:focus-visible"))
      .toContain("background:color-mix(in srgb,var(--gain) 16%,transparent)!important");
    expect(rule(":root[data-theme=dark] .lp-ex-t>button .lp-i.has:active")).toContain("background:var(--gain)!important;color:var(--bg)!important");
    expect(css).toContain("@media (prefers-reduced-motion:reduce){.lp-ex-t .lp-i.has{transition:none}}");
  });
});
