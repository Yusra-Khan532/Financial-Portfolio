// @vitest-environment jsdom
// Task #636 (team, 10 Dec 2026): "for unusual changes in AUM it shall look like this in list, only the red dot change anything else; when hover over it
// just give a brief about, and light shall blink; and the html file shows the fund page: don't change anything in page, just see the alert pop up, how it
// comes and hides". (The fund page's dot and pop-up went with task #961, fix 8: aumRow961.test.tsx.) The list's red dot moves from the fund size to right after the fund's name and blinks; hover, focus or tap shows a brief note.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { EMPTY_QUERY, type AumWatch, type FundRow } from "../lib/mf";
import { UIProvider } from "../lib/ui";
import { FundTable } from "./FundTable";
import { AumDot, AumWatchView, aumWord, type AumWatchFull } from "./AumWatch";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));

// the live figures of Parag Parikh Flexi Cap Fund (/api/mf/122639/aum-watch, 10 Dec 2026): AUM rose, by less than similar funds', so `dir` is "down"
const TEXT = "AUM rose ₹32,596 Cr (+25.3%) since Apr 2026 while similar funds (Flexi Cap) moved +27.7%; its usual month is within ±2.0%. Moved, then held.";
const W: AumWatch = { dir: "down", sinceLabel: "Apr 2026", months: 8, changeCrore: 32595.62, changePct: 25.27, peerPct: 27.74, group: "Flexi Cap", band: 2.0, status: "moved, then held", asOfLabel: "Nov 2026", text: TEXT };
const FULL: AumWatchFull = {
  status: "flag", asOf: "2026-11-01", asOfLabel: "Nov 2026", group: "Flexi Cap", source: "AMFI fund performance (Daily AUM, month end)", sourceUrl: "https://www.amfiindia.com/otherdata/fund-performance",
  series: [["2026-02-01", 120000, 100, 100], ["2026-03-01", 128966, 107.5, 104], ["2026-07-01", 150000, 125, 128], ["2026-11-01", 161562, 134.6, 135]].map(([month, crore, index, peerIndex]) => ({ month: month as string, crore: crore as number, index: index as number, peerIndex: peerIndex as number })),
  figures: { month: "2026-11-01", monthLabel: "Nov 2026", aumCrore: 161562.1, chg1: 10.07, chg3: 9.6, chg12: 24.49, unusualSince: "Apr 2026" },
  flag: { ...W, since: "2026-04-01", fromMonth: "2026-03-01", aumFrom: 128966.48, aumNow: 161562.1, peers: 38 },
};

beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ items: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.restoreAllMocks(); });

const row = (code: number, over: Partial<FundRow> = {}) => ({ code, name: `Parag Parikh Flexi Cap Fund ${code}`, amc: "PPFAS Mutual Fund", category: "Equity Scheme - Flexi Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth",
  nav: 97.05, navDate: "2026-12-08", change: null, active: true, r1y: 2.37, noReturns: null, aum: 147064, aumAsOf: "2026-09-30", ...over }) as unknown as FundRow;

describe("task #636: in the Mutual funds list the red dot sits right after the fund's name, blinks, and gives a brief note", () => {
  it("a flagged fund: the dot after its name (not beside its size); a fund in line: no dot; the name keeps its link", () => {
    const { container } = render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><UIProvider>
      <FundTable rows={[row(1, { aumWatch: W }), row(2)]} cols={["aum"]} q={EMPTY_QUERY} onSort={() => {}} picked={[]} onPick={() => {}} wish={{ has: () => false, toggle: () => {} }} />
    </UIProvider></QueryClientProvider></MemoryRouter>);
    const [r1, r2] = container.querySelectorAll("tbody tr");
    const nm = r1.querySelector(".mf-nm > .mf-awn")!;
    expect(nm.firstElementChild!.tagName).toBe("A");
    expect(nm.firstElementChild!.getAttribute("href")).toBe("/funds/1");
    const dot = within(nm as HTMLElement).getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    expect(dot.querySelector(".mf-aw-blink")).toBeTruthy();
    expect(r1.querySelector("td .mf-aw")).toBeNull();                                            // no longer beside the fund size
    expect(r1.querySelector("td .mf-aum")!.textContent).toBe("₹1,47,064 Cr");
    expect(r2.querySelector(".mf-aw, .mf-awn")).toBeNull();
    expect(r2.querySelector(".mf-nm > a")).toBeTruthy();                                           // rows without an alert are drawn as before
    fireEvent.mouseEnter(dot);
    const tip = document.querySelector(".mf-awt")!;
    expect(tip.textContent).toBe("Unusual AUM move since Apr 2026Since Apr 2026 its AUM is up 25.3% (₹32,596 Cr); similar funds (Flexi Cap) +27.7%. Its usual month stays within ±2.0%. Moved, then held."
      + "Month-end AUM from AMFI, to Nov 2026. The fund's page has the chart and figures.");
  });
  it("a tap opens the note and keeps it through the phone's made-up mouse leave and blur, until a tap elsewhere", () => {
    // jsdom has no PointerEvent: a stand-in that carries pointerType (as globalMarkets294.test.tsx does)
    vi.stubGlobal("PointerEvent", class extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? ""; } });
    render(<AumDot w={W} />);
    const dot = screen.getByRole("button", { name: `Unusual AUM move. ${TEXT}` });
    fireEvent.pointerDown(dot, { pointerType: "touch" }); fireEvent.mouseEnter(dot); fireEvent.focus(dot); fireEvent.click(dot);
    fireEvent.mouseLeave(dot); fireEvent.blur(dot);                                               // what a phone's browser fires right after the tap
    expect(document.querySelector(".mf-awt")).toBeTruthy();
    fireEvent.pointerDown(document.body, { pointerType: "touch" });
    expect(document.querySelector(".mf-awt")).toBeNull();
  });
});

describe("task #636: the alert's title says the real direction of the change (the design file: 'set the wording from the real direction')", () => {
  it("rise or fall only when the AUM change and the move against similar funds agree; else move", () => {
    expect(aumWord("up", 55.8)).toBe("rise");
    expect(aumWord("down", -12)).toBe("fall");
    expect(aumWord("down", 25.27)).toBe("move");   // the live case: AUM rose ₹32,596 Cr, but by less than similar funds; it read "Unusual AUM fall"
    expect(aumWord("up", -3)).toBe("move");
    render(<AumWatchView w={FULL} hideAll />);
    expect(screen.getByRole("region", { name: "Unusual AUM move since Apr 2026" })).toBeTruthy();
  });
});

describe("task #636: the styles (the light blinks, stops for reduced motion, 44px tap area on touch screens)", () => {
  const css = readFileSync(resolve(__dirname, "aumWatch.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  it("blinks, and does not for readers who ask for reduced motion", () => {
    expect(css).toMatch(/\.mf-aw-blink\s*\{\s*animation:\s*mf-aw-blink 1\.1s ease-in-out infinite/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{\s*\.mf-aw-blink\s*\{\s*animation:\s*none;/);
  });
  it("a touch screen's tap area is 44px (24px button + 10px each side)", () => {
    expect(css).toMatch(/@media \(pointer: coarse\)\s*\{\s*\.mf-aw::before\s*\{[^}]*inset:\s*-10px/);
    expect(css).toMatch(/\.mf-aw\s*\{[^}]*width:\s*24px;\s*height:\s*24px/);
  });
});
