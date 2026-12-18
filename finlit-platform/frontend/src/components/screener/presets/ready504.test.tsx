// @vitest-environment jsdom
// Task #504 (developer file 45): the Ready-made screens block on the Advanced stock screener. S5 even rows and 54 px cards with the "Top 10" tag (and its
// crown) starting the count line and NEW ending it; S9 no "Updated after" pill; S11 the category row scrolls sideways up to 760 px; S16 / S18 in the stylesheet.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../../../lib/ui", () => ({ useUI: () => ({ upgrade: vi.fn(), has: () => true, toast: vi.fn() }) }));
import { Card, PHONE_MAX, ScreensStrip, balancedCols } from "./ScreensStrip";
import { usePresetRoute } from "./usePresetRoute";
import type { Preset, PresetGroup } from "../../../lib/presets";

const P = (id: string, name: string, o: Partial<Preset> = {}) => ({ id, name, group: "top-rated", cardText: name, count: 34, asOf: "2026-12-02", status: "live", blockedReason: null, chips: [], howItWorks: [], locked: false, ...o }) as Preset;
const G = { id: "top-rated", name: "Top rated", featured: true, presets: [] } as unknown as PresetGroup;
const LIST = { asOf: "2026-12-02", tab: "advanced", groups: [{ id: "top-rated", name: "Top rated", featured: true, presets: [P("hl", "Highest-rated large caps", { top10: true, listText: "34 pass · The top 10 first" }), P("sr", "Strong results, sound rating", { count: 155, joined: 1, isNew: true })] },
  { id: "safety", name: "Safety", presets: [P("cl", "Caution list", { count: 219 })] }] };
const W = window.innerWidth;
beforeEach(() => vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, headers: new Headers(), json: async () => LIST }) as unknown as Response)));
afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.innerWidth = W; });
const Strip = () => { const r = usePresetRoute(); return <ScreensStrip route={r} />; };
const mount = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={["/advanced-score-screener"]}><Strip /></MemoryRouter></QueryClientProvider>);

describe("task #542 (items 9, 42 and 46): the card is its name and →", () => {
  it("no count line, Top 10 tag or crown on a card ('NN pass' is back, task #659 A5); the name and its pill are the card's text and its own text stays in its title", () => {
    render(<Card p={P("hl", "Highest-rated large caps", { top10: true, listText: "34 pass · The top 10 first", isNew: true })} group={G} on={false} planName="Gold" onPick={() => {}} />);
    const b = screen.getByRole("button");
    expect(b.querySelector(".rms-m, .rms-tag, .rms-crown")).toBeNull();
    // task #555 (B1.1): a new screen's card has its NEW badge again; (A2) the pill under the name says what a click does
    // task #659 (A5): then one line with "NN pass" and the pill
    expect(b.textContent).toBe("Highest-rated large capsNew34 passOpen listShowing→");   // task #659 (fault 35): New in sentence case
    expect(b.querySelector(".fl-cline")!.textContent).toBe("34 passOpen listShowing→");
    expect(b.querySelector(".rms-t")!.textContent).toBe("Highest-rated large capsNew");
    expect(b.getAttribute("title")).toBe("Highest-rated large caps");
  });
  it("the card's CSS: one row (the arrow no longer spans a second, empty row), the name 15 px bold on a 52 px card, the featured cards in the tabs' gold frame with a gold arrow, 44 px on a phone", () => {
    const base = readFileSync(resolve(__dirname, "../../../styles/readyScreens.css"), "utf8");
    expect(base).toMatch(/\.rms-go \{ grid-column: 2; color/);
    expect(base).not.toMatch(/grid-row: 1 \/ 3/);
    const css = readFileSync(resolve(__dirname, "../../../styles/rms45.css"), "utf8");
    expect(css).toMatch(/\.sx-root \.rms-card \{ min-height: 52px; align-content: center; \}/);
    expect(css).toMatch(/\.sx-root \.rms-t \{ font-size: var\(--ui-fs-15\); font-weight: 700;/);
    expect(css).toMatch(/\.sx-root \.rms-card\.is-feat:not\(\.is-on\) \{ border: 1\.5px solid transparent; background: linear-gradient\(var\(--s1\), var\(--s1\)\) padding-box, var\(--ui-rms-frame\) border-box;/);
    expect(css).toMatch(/\.sx-root \.rms-card\.is-feat \.rms-go \{ color: var\(--gold\); \}/);
    expect(css).toMatch(/@media \(max-width: 760px\) \{\s*\.sx-root \.rms-tab, \.sx-root \.rms-card \{ min-height: 44px; \}/);
  });
});

describe("S5: even rows", () => {
  it("columns = ceil(n / ceil(n / fit))", () => {
    expect(balancedCols(12, 1100, 174, 6)).toBe(6);    // 6 + 6
    expect(balancedCols(12, 860, 174, 6)).toBe(4);     // 4 + 4 + 4
    expect(balancedCols(2, 1190, 236, 8)).toBe(2);     // halves
    expect(balancedCols(3, 1190, 236, 8)).toBe(3);     // thirds
    expect(balancedCols(5, 1300, 236, 8)).toBe(5);     // one row
    expect(balancedCols(5, 1190, 236, 8)).toBe(3);     // 3 + 2 below about 1,250 px
    expect(balancedCols(6, 1190, 236, 8)).toBe(3);     // 3 + 3
    expect(balancedCols(12, 1190, 236, 8)).toBe(4);    // 4 x 3
    expect(balancedCols(0, 1190, 236, 8)).toBe(1);
    expect(balancedCols(4, 100, 236, 8)).toBe(1);      // narrower than one card
  });
});

describe("the block", () => {
  it("S9: no 'Updated after' pill; tabs and cards laid out in even rows on a wide screen", async () => {
    window.innerWidth = 1440;
    mount();
    fireEvent.click((await screen.findAllByRole("tab"))[0]);   // task #555 (A1): no group is open until one is picked
    const s = screen.getByRole("region", { name: "Ready-made screens" });
    expect(s.querySelector(".rms-upd")).toBeNull();
    expect(s.textContent).not.toMatch(/Updated after/);
    expect(s.querySelector(".rms-tabs")!.className).toContain("is-bal");
    expect(s.querySelector(".rms-cards")!.className).toContain("is-bal");
    expect(s.querySelector(".rms-tabs")!.className).not.toContain("is-scroll");
  });
  it(`S11: up to ${PHONE_MAX} px the category row scrolls sideways and the cards leave the even rows`, async () => {
    window.innerWidth = 390;
    mount();
    fireEvent.click((await screen.findAllByRole("tab"))[0]);
    expect(document.querySelector(".rms-tabs")!.className).toContain("is-scroll");
    expect(document.querySelector(".rms-tabs")!.className).not.toContain("is-bal");
    expect(document.querySelector(".rms-cards")!.className).not.toContain("is-bal");
  });
});

describe("rms45.css", () => {
  const css = readFileSync(resolve(__dirname, "../../../styles/rms45.css"), "utf8");
  it("every rule is under .sx-root", () => {
    const sels = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/@media[^{]+\{/g, "").split("}").map((b) => b.split("{")[0].trim()).filter((x) => x && !x.startsWith("@"));
    for (const sel of sels) for (const one of sel.split(",")) expect(one, one).toMatch(/\.sx-root/);
  });
  it("S18: a featured tab not picked is the page's background in a gold frame (the tokens of the old Top 10 tag stay defined); reduced motion: no lift", () => {
    expect(css).toMatch(/\.sx-root \.rms-tab\.is-feat:not\(\.is-on\) \{[^}]*background: linear-gradient\(var\(--s1\), var\(--s1\)\) padding-box, var\(--ui-rms-frame\) border-box/);
    const tok = readFileSync(resolve(__dirname, "../../../styles/ui-tokens.css"), "utf8");
    expect(tok).toMatch(/--ui-rms-tag-top: rgb\(251, 224, 138\); --ui-rms-tag-bot: rgb\(238, 189, 69\)/);      // the selected "Top rated" tab's gradient
    expect(tok).toMatch(/--ui-rms-tag-top: rgb\(243, 210, 114\); --ui-rms-tag-bot: rgb\(227, 178, 60\)/);      // and its dark-theme gradient
    expect(css).toMatch(/prefers-reduced-motion: reduce\) \{[^}]*\}[^}]*:hover \{ transform: none; \}/);
  });
});
