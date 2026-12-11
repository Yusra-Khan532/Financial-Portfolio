// @vitest-environment jsdom
// Task #616 (dashboard packs of 8 Dec 2026), pack 00 "Overview": the page frame. One test (or more) per point of the pack that can be checked without a browser;
// the sticky bar, sideways scroll, clipping and console errors at 1440 / 1280 / 1024 / 390 px are checked in a real browser (screenshots in the pull request).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { FD_BLOCKS, FD_DEFAULT, FD_IDS, FD_PEOPLE, FD_SLOTS, fdPreOpen, fdPreset, fdRows, normaliseFdLayout, type FdLayout } from "../../../lib/fdLayout";
import { prefs } from "../../../lib/prefs";
import { SectionBar, Tour } from "./Frame";
import { FdCustomise, FdSection } from "./Sections";

vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ user: { id: "u1", email: "asha@example.com", name: "Asha Rao", role: "investor", plan: "gold", verified: true }, ready: true, seesAll: false }) }));
vi.mock("../../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../../lib/ui")>()), useUI: () => ({ plan: "gold", has: () => true, theme: "light", toggleTheme: () => {} }) }));
// The page now draws The market's chart (pack 07): jsdom has no canvas or matchMedia, so the chart library is stood in for, as in the other chart tests.
vi.mock("lightweight-charts", () => ({ CandlestickSeries: "candles", BarSeries: "bars", LineSeries: "line", ColorType: { Solid: "solid" }, CrosshairMode: { Normal: 0 }, LineStyle: { Dashed: 2 },
  createChart: () => ({ addSeries: () => ({ setData: () => undefined }), timeScale: () => ({ fitContent: () => undefined }), subscribeCrosshairMove: () => undefined, unsubscribeCrosshairMove: () => undefined, remove: () => undefined }) }));

const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
function* walk(d: string): Generator<string> { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name); if (e.isDirectory()) yield* walk(p); else yield p; } }
const fresh = (l: Partial<FdLayout> = {}) => prefs.set({ dashLayout: { ...fdPreset("long"), ...l } }, true);
beforeEach(() => { localStorage.clear(); fresh(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); });

describe("the 14 sections and the six personas (README: Personas; plan: the 14 blocks)", () => {
  it("has the 14 sections of the pack, in the pack's words, half cards marked", () => {
    expect(FD_IDS).toEqual(["money", "alerts", "news", "market", "sectors", "flows", "global", "heat", "week", "funds", "income", "screens", "learn", "tools"]);
    expect(FD_BLOCKS.filter((b) => b.half).map((b) => b.id)).toEqual(["flows", "global", "funds", "income", "learn"]);
    expect(FD_BLOCKS.find((b) => b.id === "tools")?.title).toBe("Shortcuts");
  });
  it("has the six personas, Long-term investor by default, each with its order, hidden cards, density and tab (PEOPLE in partA.js)", () => {
    expect(Object.values(FD_PEOPLE).map((p) => p.name)).toEqual(["Starting out", "Long-term investor", "Follows the market daily", "Mostly mutual funds", "Researches stocks", "Invests for income"]);
    expect(FD_DEFAULT.person).toBe("long");
    expect(FD_PEOPLE.long.hide).toEqual(["learn", "tools", "screens"]);
    expect(fdPreset("daily")).toMatchObject({ order: ["market", "sectors", "flows", "global", "heat", "alerts", "money", "week", "news", "screens", "income", "funds", "tools", "learn"], density: "detailed", tab: "eq" });
    expect(fdPreset("start")).toMatchObject({ density: "compact", explain: true, hidden: ["flows", "global", "screens", "income"] });
    expect(fdPreset("funds").tab).toBe("mf");
    expect(fdPreset("research").order[0]).toBe("screens");   // Screens and baskets: on only for "Researches stocks"
    for (const k of Object.keys(FD_PEOPLE) as (keyof typeof FD_PEOPLE)[]) expect(new Set(FD_PEOPLE[k].order).size, k).toBe(14);
  });
  it("cleans a saved layout: unknown sections dropped, a missing one joins at the end hidden, an older save opens as Long-term investor", () => {
    expect(normaliseFdLayout(null)).toEqual(fdPreset("long"));
    const l = normaliseFdLayout({ person: "own", order: ["market", "nope", "money", "market"], hidden: [], wide: ["flows", "money"], density: "x", tour: true });
    expect(l.order.slice(0, 2)).toEqual(["market", "money"]);
    expect(l.order).toHaveLength(14);
    expect(l.hidden).toEqual(FD_IDS.filter((x) => x !== "market" && x !== "money"));
    expect(l.wide).toEqual(["flows"]);   // only a half section can be made full width
    expect(l.density).toBe("detailed");
    expect(l.tour).toBe(true);
  });
  it("puts half sections two to a row; a half section without a partner takes the whole row", () => {
    const all = () => true;
    const rows = fdRows({ ...fdPreset("long"), hidden: [] }, all);
    const w = Object.fromEntries(rows.map((r) => [r.id, r.w]));
    expect([w.income, w.funds]).toEqual(["half", "half"]);
    expect([w.flows, w.global]).toEqual(["half", "half"]);
    expect(w.learn).toBe("full");   // last, alone
    expect(rows.map((r) => r.n)).toEqual(rows.map((_, i) => i + 1));
    const lone = fdRows({ ...fdPreset("long"), hidden: ["global"] }, all);
    expect(lone.find((r) => r.id === "flows")?.w).toBe("full");
    expect(fdRows({ ...fdPreset("long"), hidden: [], wide: ["flows"] }, all).find((r) => r.id === "global")?.w).toBe("full");
  });
  it("leaves out a section with nothing to show yet; today's cards all have a section (nothing disappears)", () => {
    const rows = fdRows({ ...fdPreset("long"), hidden: [] }, (id) => FD_SLOTS[id].length > 0);
    expect(rows.map((r) => r.id)).not.toContain("week");
    const placed = Object.values(FD_SLOTS).flat();
    for (const id of ["mystocks", "say", "portfolio", "mfglance", "etfglance", "movers", "second", "buckets", "market", "worldbrief", "globalmarkets", "marketread", "snapshot", "sectors",
      "flows", "heatmap", "resultstoday", "filings", "results", "ipos", "alerts", "stress", "dcf", "learn", "commodities"]) expect(placed, id).toContain(id);
  });
});

describe("before the open (README; qa: only 6:00 to 9:15 IST weekdays)", () => {
  const at = (iso: string) => new Date(iso);
  it("shows on weekdays from 6:00 to 9:15 a.m. India time only", () => {
    expect(fdPreOpen(at("2026-12-07T03:15:00Z"))).toBe(true);    // Monday 8:45 IST
    expect(fdPreOpen(at("2026-12-07T00:30:00Z"))).toBe(true);    // Monday 6:00 IST
    expect(fdPreOpen(at("2026-12-07T00:29:00Z"))).toBe(false);   // 5:59
    expect(fdPreOpen(at("2026-12-07T03:45:00Z"))).toBe(false);   // 9:15
    expect(fdPreOpen(at("2026-12-05T03:15:00Z"))).toBe(false);   // Saturday 8:45
    expect(fdPreOpen(at("2026-12-06T03:15:00Z"))).toBe(false);   // Sunday
  });
});

describe("the section bar (README: Section bar; qa)", () => {
  const list = [{ id: "money" as const, n: 1 }, { id: "week" as const, n: 2 }, { id: "alerts" as const, n: 3 }];
  it("reads All sections, then numbered pills with short names; a pill shows that section alone and All sections brings the rest back", () => {
    const on = vi.fn();
    const { rerender } = render(<SectionBar list={list} only={null} onOnly={on} />);
    const bar = screen.getByRole("navigation", { name: "On this page" });
    expect(within(bar).getByRole("button", { name: "All sections" }).getAttribute("aria-pressed")).toBe("true");
    expect(within(bar).getAllByRole("button").map((b) => b.textContent)).toEqual(["All sections", "‹", "1Your money", "2Week ahead", "3Alerts", "›"]);
    fireEvent.click(within(bar).getByRole("button", { name: /Week ahead/ }));
    expect(on).toHaveBeenLastCalledWith("week");
    rerender(<SectionBar list={list} only="week" onOnly={on} />);
    expect(screen.getByRole("button", { name: /Week ahead/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(/One section/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "All sections" }));
    expect(on).toHaveBeenLastCalledWith(null);
  });
  it("is sticky under the site header, and fades with arrows only when it overflows (styles)", () => {
    const css = read("components/dashboard/fd/fd.css");
    expect(css).toMatch(/\.fd \.fd-sbar \{ position: sticky; top: var\(--fd-stick, 66px\)/);
    expect(css).toMatch(/\.fd \.fd-sbi\.fd-edl \.fd-sb-ar\.l, \.fd \.fd-sbi\.fd-edr \.fd-sb-ar\.r \{ display: inline-grid/);
    expect(css).toMatch(/\.fd \.fd-sbt button\.here \{ background: color-mix\(in srgb, var\(--gain\) 18%/);   // the section in view: a green tint
    expect(css).toMatch(/\.fd \.fd-sbt button\[aria-pressed="true"\] \{ background: var\(--text\)/);        // a chosen single section: dark
  });
});

describe("the numbered card (COMMON-RULES 1)", () => {
  it("puts the gold number before the serif title, its line under it, and the plain-words line when switched on", () => {
    render(<FdSection id="week" n={2} w="full" explain>body</FdSection>);
    const h = screen.getByRole("heading", { level: 2 });
    expect(h.textContent).toBe("02Your week ahead");
    expect(h.querySelector(".fd-no")?.textContent).toBe("02");
    expect(screen.getByText("Results, analyst meets and record dates for what you hold and follow")).toBeTruthy();
    expect(screen.getByText(/In plain words\./).parentElement?.textContent).toMatch(/Nothing here tells you what to do/);
    expect(document.getElementById("fd-week")?.className).toBe("fd-card full");
  });
  it("uses only the site's colour variables, new class names prefixed fd- (the stk clash)", () => {
    const css = read("components/dashboard/fd/fd.css");
    const hex = css.replace(/\/\*[\s\S]*?\*\//g, "").match(/#[0-9a-f]{3,8}\b/gi) || [];
    expect(hex.filter((h) => !/^#000/i.test(h))).toEqual([]);   // only the shadows' and scrim's black
    const classes = [...new Set((css.replace(/\/\*[\s\S]*?\*\//g, "").match(/\.[a-z][a-z0-9-]*/g) || []).map((c) => c.slice(1)))];
    const own = classes.filter((c) => !c.startsWith("fd") && !["dsh-card", "dsh-ch", "dsh-cell", "here", "l", "r", "full", "half", "pri", "closed", "off",
      // pack 01 (Your money): state and part names used only together with an fd- class, and the Hide amounts eye placed in the section
      "n", "cv", "on", "open", "nm", "tp", "up", "down", "flat", "leader", "laggard", "p1-eye", "g-co", "g-px", "g-fl", "g-qt", "g-al"].includes(c));
    expect(own).toEqual([]);
  });
  it("uses no bare class name that another stylesheet styles on its own (the live .cr clash squashed the section bar on phones)", () => {
    const css = read("components/dashboard/fd/fd.css").replace(/\/\*[\s\S]*?\*\//g, "");
    const bare = [...new Set((css.match(/\.[a-z][a-z0-9-]*/g) || []).map((c) => c.slice(1)))].filter((c) => !c.startsWith("fd"));
    const sheets = [...walk(join(__dirname, "..", "..", ".."))].filter((f) => f.endsWith(".css") && !f.includes(join("dashboard", "fd"))).map((f) => [f, readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\([^()]*\)/g, "()").replace(/\([^()]*\)/g, "()")] as const);   // a class inside :is() / :not() sits under its own scope
    // the shared tone colours (.up gain, .down loss) and the shared Hide amounts eye are meant to apply here
    const shared = new Set(["up", "down", "p1-eye", "dsh-card", "dsh-cell", "dsh-ch"]);   // and the dashboard cells the old cards sit in
    const clash: string[] = [];
    for (const c of bare) {
      if (shared.has(c)) continue;
      const lead = new RegExp(`(?:^|[,}])\\s*(?:span|div|button|a|li|ul|ol|td|th|tr|table|p|b|small|section|nav|header)?\\.${c.replace(/[.*+?^${}()|[\]\\-]/g, "\\$&")}(?![\\w-])`, "m");
      for (const [f, t] of sheets) if (lead.test(t)) clash.push(`${c} in ${f.split("src")[1]}`);
    }
    expect(clash).toEqual([]);
  });
});

describe("Customise (README; qa: personas reorder and hide; saved per account)", () => {
  function open(l: FdLayout = fdPreset("long")) {
    const changes: FdLayout[] = [];
    render(<FdCustomise layout={l} has={() => true} onChange={(x) => changes.push(x)} onDone={() => {}} />);
    return changes;
  }
  it("a persona chip lays the page out for it", () => {
    const c = open();
    fireEvent.click(screen.getByRole("button", { name: "Follows the market daily" }));
    expect(c.at(-1)).toEqual(fdPreset("daily"));
  });
  it("switching a section off, moving it or changing its width makes it My own layout", () => {
    const c = open();
    fireEvent.click(screen.getByRole("switch", { name: "Alerts: on" }));
    expect(c.at(-1)?.hidden).toContain("alerts");
    expect(c.at(-1)?.person).toBe("own");
    fireEvent.click(screen.getByRole("button", { name: "Move Your week ahead up" }));
    expect(c.at(-1)?.order.slice(0, 2)).toEqual(["week", "money"]);
    fireEvent.click(screen.getByRole("button", { name: "FII / DII flows: make full width" }));
    expect(c.at(-1)?.wide).toEqual(["flows"]);
    fireEvent.click(screen.getByRole("switch", { name: "In plain words" }));
    expect(c.at(-1)?.explain).toBe(true);
  });
  it("is saved with the account (prefs.dashLayout, which the account layer sends to /api/me/prefs)", () => {
    expect(read("lib/prefs.ts")).toContain("dashLayout: normaliseFdLayout(raw?.dashLayout)");
    expect(read("lib/account.ts")).toContain('apiSend("PUT", "/api/me/prefs", p)');
  });
});

describe("the tour (README: Tour; qa: starts once, Esc / Skip ends, replay)", () => {
  function host() {
    for (const id of ["fd-brief", "fd-sbar", "fd-money", "fd-density", "fd-customise"]) { const d = document.createElement("div"); d.id = id; document.body.appendChild(d); }
  }
  afterEach(() => { for (const id of ["fd-brief", "fd-sbar", "fd-money", "fd-density", "fd-customise"]) document.getElementById(id)?.remove(); });
  it("walks five steps with Back and Next, and Done ends it", () => {
    host(); const end = vi.fn();
    render(<Tour onEnd={end} />);
    expect(screen.getByText("1 of 5")).toBeTruthy();
    expect(screen.getByText("Today in five figures")).toBeTruthy();
    for (const t of ["Sections", "Your money", "Compact or Detailed", "Make it yours"]) { fireEvent.click(screen.getByRole("button", { name: /Next|Done/ })); expect(screen.getByText(t)).toBeTruthy(); }
    fireEvent.click(screen.getByRole("button", { name: "Back" }));
    expect(screen.getByText("Compact or Detailed")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(end).toHaveBeenCalled();
  });
  it("Esc or Skip ends it", () => {
    host(); const end = vi.fn();
    render(<Tour onEnd={end} />);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(end).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: "Skip the tour" }));
    expect(end).toHaveBeenCalledTimes(2);
  });
});

// ------------------------------------------------------------------------------------------------ the whole page
const json = (b: unknown) => Promise.resolve(new Response(JSON.stringify(b), { status: 200, headers: { "content-type": "application/json" } }));
function stubApi() {
  vi.stubGlobal("fetch", vi.fn((u: string) => {
    const p = new URL(String(u), "https://finlitventures.com").pathname;
    if (p === "/api/indices") return json({ items: [{ code: "NIF50", name: "Nifty 50", close: 25719.45, changePct: -0.94 }], key: [], asOf: "2026-12-10", marketOpen: false });
    if (p === "/api/ipos") return json({ ipos: [] });
    if (p.startsWith("/api/indices/NIF50/history")) return json({ rows: [{ d: "2026-12-09", c: 25963.35 }, { d: "2026-12-10", c: 25719.45 }] });
    return Promise.resolve(new Response(JSON.stringify({ status: "not_found" }), { status: 404, headers: { "content-type": "application/json" } }));   // the rest: as if not there
  }));
}
async function page(l: Partial<FdLayout> = {}) {
  stubApi(); fresh(l);
  const { Dashboard } = await import("../../../pages/Dashboard");
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/dashboard"]}><Dashboard /></MemoryRouter></QueryClientProvider>);
  await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
}

describe("the page (the test that would have caught the old frame)", () => {
  it("draws the header, Today in five figures, the numbered section bar and the sections in the persona's order", async () => {
    await page({ tour: true });
    expect(screen.getByText("Dashboard", { selector: ".fd-eb" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening), Asha$/);
    expect(screen.getByRole("button", { name: /Set up for\s*Long-term investor/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Detailed" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("navigation", { name: "Today in five figures" })).toBeTruthy();
    const bar = screen.getByRole("navigation", { name: "On this page" });
    const pills = within(within(bar).getByRole("group", { name: "Show one section" })).getAllByRole("button").map((b) => b.textContent);
    expect(pills[0]).toBe("1Your money");
    expect(pills).not.toContain(expect.stringMatching(/Learn|Shortcuts|Screens/));   // hidden for a Long-term investor
    const ids = [...document.querySelectorAll("section.fd-card")].map((s) => s.id);
    expect(ids[0]).toBe("fd-money");
    expect(ids).not.toContain("fd-learn");
    expect(screen.getByText(/Market closed/)).toBeTruthy();
  });
  it("Set up for reorders and hides sections; the choice is saved with the account", async () => {
    await page({ tour: true });
    fireEvent.click(screen.getByRole("button", { name: /Set up for/ }));
    fireEvent.click(screen.getByRole("menuitemradio", { name: /Follows the market daily/ }));
    const ids = [...document.querySelectorAll("section.fd-card")].map((s) => s.id);
    expect(ids[0]).toBe("fd-market");
    expect(prefs.get().dashLayout.person).toBe("daily");
    fireEvent.click(screen.getByRole("button", { name: "Compact" }));
    expect(prefs.get().dashLayout).toMatchObject({ density: "compact", person: "own" });
    expect(document.querySelector(".fd")?.getAttribute("data-density")).toBe("compact");
  });
  it("a numbered pill shows that section alone; All sections brings the rest back", async () => {
    await page({ tour: true });
    const group = within(screen.getByRole("navigation", { name: "On this page" })).getByRole("group", { name: "Show one section" });
    fireEvent.click(within(group).getAllByRole("button")[1]);
    expect(document.querySelectorAll("section.fd-card")).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "All sections" }));
    expect(document.querySelectorAll("section.fd-card").length).toBeGreaterThan(5);
  });
  it("starts the tour once on a first visit and remembers it on the account", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await page({ tour: false });
    await act(async () => { vi.advanceTimersByTime(1600); });
    expect(screen.getByTestId("fd-tour")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Skip the tour" }));
    expect(prefs.get().dashLayout.tour).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Take the 30-second tour" }));   // replay from the header
    expect(screen.getByTestId("fd-tour")).toBeTruthy();
  });
});
