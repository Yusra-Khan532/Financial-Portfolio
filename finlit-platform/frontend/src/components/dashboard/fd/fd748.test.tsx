// @vitest-environment jsdom
// Task #748 (the Dashboard developer pack of 16 Dec 2026): the page frame. One test or more per point of the pack that can be checked without a
// browser (docs/design/dashboard-748/CHECKLIST.md); the sticky bar, sideways scroll, clipping and console errors at 1440 / 1024 / 390 px, light and
// dark, are checked in a real browser (the screenshots in the pull request).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { FD_BLOCKS, FD_DEFAULT, FD_IDS, FD_PEOPLE, FD_TOUR, FD_V, fdNo, fdPreOpen, fdPreset, fdRows, normaliseFdLayout, type FdLayout } from "../../../lib/fdLayout";
import { prefs } from "../../../lib/prefs";
import { AllSections, SectionBar, Tour } from "./Frame";
import { FdDrawer, FdInfo, SeeAll } from "./Kit";
import { FdCustomise, FdSection } from "./Sections";

vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ user: { id: "u1", email: "asha@example.com", name: "Asha Rao", role: "investor", plan: "gold", verified: true }, ready: true, seesAll: false }) }));
vi.mock("../../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../../lib/ui")>()), useUI: () => ({ plan: "gold", has: () => true, theme: "light", toggleTheme: () => {} }) }));
vi.mock("lightweight-charts", () => ({ CandlestickSeries: "candles", BarSeries: "bars", LineSeries: "line", ColorType: { Solid: "solid" }, CrosshairMode: { Normal: 0 }, LineStyle: { Dashed: 2 },
  createChart: () => ({ addSeries: () => ({ setData: () => undefined, createPriceLine: () => undefined }), timeScale: () => ({ fitContent: () => undefined }), subscribeCrosshairMove: () => undefined, unsubscribeCrosshairMove: () => undefined, remove: () => undefined }) }));

const SRC = join(__dirname, "..", "..", "..");
const read = (f: string) => readFileSync(join(SRC, f), "utf8");
const pack = (f: string) => readFileSync(join(SRC, "..", "..", "docs", "design", "dashboard-748", f), "utf8");
function* walk(d: string): Generator<string> { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name); if (e.isDirectory()) yield* walk(p); else yield p; } }
const fresh = (l: Partial<FdLayout> = {}) => prefs.set({ dashLayout: { ...FD_DEFAULT, ...l } }, true);
beforeEach(() => { localStorage.clear(); fresh(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.useRealTimers(); vi.restoreAllMocks(); });

describe("the 11 sections in a fixed order, with fixed numbers (01 §0, C: order)", () => {
  it("has the pack's sections, in its order and words; FII / DII and Global markets are the two halves", () => {
    expect(FD_IDS).toEqual(["money", "alerts", "week", "news", "brief", "market", "sectors", "income", "flows", "global", "heat"]);
    expect(FD_BLOCKS.map((b) => b.title)).toEqual(["Your money", "Alerts", "Your week ahead", "News, results and IPO",   // the site writes IPO, never IPOs (task #544)
      "Market brief", "The market", "Sectors and industries",
      "Dividends", "FII / DII flows", "Global markets", "Heatmap"]);
    expect(FD_BLOCKS.filter((b) => b.half).map((b) => b.id)).toEqual(["flows", "global"]);
    expect(fdNo("money")).toBe("01"); expect(fdNo("heat")).toBe("11");
  });
  it("keeps every number when a section is off (05 stays 05 even with 04 hidden), and pairs the halves only when both are on", () => {
    const rows = fdRows({ ...FD_DEFAULT, hidden: ["news"] });
    expect(rows.find((r) => r.id === "brief")?.n).toBe(5);
    expect(rows.map((r) => r.id)).not.toContain("news");
    expect(rows.filter((r) => r.w === "half").map((r) => r.id)).toEqual(["flows", "global"]);
    expect(fdRows({ ...FD_DEFAULT, hidden: ["global"] }).find((r) => r.id === "flows")?.w).toBe("full");
  });
  it("the AI summary, the Watchlist section, Your funds this week, Screens, Learn and Shortcuts are not sections", () => {
    for (const gone of ["ai", "aisummary", "watch", "watchlist", "funds", "screens", "learn", "tools"]) expect(FD_IDS as string[]).not.toContain(gone);
  });
});

describe("layouts (the preview's PRESET): which sections start open and which start folded", () => {
  it("has the three presets with the pack's open and fold lists, and My own layout by default", () => {
    expect(FD_PEOPLE.long).toMatchObject({ open: ["money", "alerts", "sectors", "income"], fold: ["flows", "global", "heat"] });
    expect(FD_PEOPLE.funds).toMatchObject({ open: ["money", "income", "brief"], fold: ["flows", "global", "heat", "sectors"], tab: "mf" });
    expect(FD_PEOPLE.active).toMatchObject({ open: ["market", "brief", "heat", "flows", "global", "sectors"], fold: ["income"], tab: "eq" });
    expect(FD_DEFAULT).toMatchObject({ v: FD_V, person: "own", hidden: [], collapsed: [] });
  });
  it("a preset folds its fold list and opens its open list, keeping the order fixed", () => {
    const l = fdPreset("long", { ...FD_DEFAULT, collapsed: ["money", "news"] });
    expect(l.person).toBe("long");
    expect(l.collapsed.sort()).toEqual(["flows", "global", "heat", "news"].sort());   // money opened; news untouched
    expect(l.order).toEqual(FD_IDS);
  });
  it("moves a layout saved before the pack once: the old personas become the nearest new one, My own layout keeps what was off", () => {
    expect(normaliseFdLayout(null)).toEqual(FD_DEFAULT);
    expect(normaliseFdLayout({ person: "daily", hidden: ["heat"] }).person).toBe("active");
    expect(normaliseFdLayout({ person: "long" }).collapsed.sort()).toEqual(["flows", "global", "heat"].sort());
    const own = normaliseFdLayout({ person: "own", hidden: ["heat", "learn", "nope"], density: "compact", tour: true });
    expect(own).toMatchObject({ v: FD_V, person: "own", hidden: ["heat"], density: "compact", tour: true });
    expect(normaliseFdLayout({ person: "research", hidden: ["money"] })).toMatchObject({ person: "own", hidden: [] });
    const v2 = normaliseFdLayout({ v: 2, person: "own", hidden: ["news"], collapsed: ["market", "x"] });
    expect(v2).toMatchObject({ hidden: ["news"], collapsed: ["market"] });
  });
  it("is saved with the account (prefs.dashLayout, sent to /api/me/prefs), folds included", () => {
    expect(read("lib/prefs.ts")).toContain("dashLayout: normaliseFdLayout(raw?.dashLayout)");
    expect(read("lib/account.ts")).toContain('apiSend("PUT", "/api/me/prefs", p)');
    const be = readFileSync(join(SRC, "..", "..", "backend", "finlit", "auth", "routes.py"), "utf8");
    expect(be).toMatch(/collapsed: List\[FdId\]/);
  });
});

describe("before the open (only 6:00 to 9:15 IST on weekdays)", () => {
  it("shows on weekdays from 6:00 to 9:15 a.m. India time only", () => {
    expect(fdPreOpen(new Date("2026-12-07T03:15:00Z"))).toBe(true);
    expect(fdPreOpen(new Date("2026-12-07T00:29:00Z"))).toBe(false);
    expect(fdPreOpen(new Date("2026-12-07T03:45:00Z"))).toBe(false);
    expect(fdPreOpen(new Date("2026-12-05T03:15:00Z"))).toBe(false);
  });
});

describe("the section bar (01 §0: sticky; the spy moves only the bar)", () => {
  const list = [{ id: "money" as const, n: 1 }, { id: "alerts" as const, n: 2 }, { id: "week" as const, n: 3 }];
  it("reads All sections, then the numbered pills with short names; a pill jumps, All sections opens the panel", () => {
    const jump = vi.fn(), all = vi.fn();
    render(<SectionBar list={list} onJump={jump} onAll={all} />);
    const bar = screen.getByRole("navigation", { name: "Sections on this page" });
    const names = within(bar).getAllByRole("button").map((b) => b.textContent).filter((t) => t);
    expect(names).toEqual(["All sections", "1Your money", "2Alerts", "3Week ahead"]);
    fireEvent.click(within(bar).getByRole("button", { name: /Alerts/ }));
    expect(jump).toHaveBeenLastCalledWith("alerts");
    fireEvent.click(within(bar).getByRole("button", { name: "All sections" }));
    expect(all).toHaveBeenCalled();
  });
  it("never calls scrollIntoView (that moved the whole page); the active pill is brought in with the bar's own scroll", () => {
    const into = vi.fn(); Element.prototype.scrollIntoView = into;
    for (const s of list) { const d = document.createElement("section"); d.id = "fd-" + s.id; document.body.appendChild(d); }
    render(<SectionBar list={list} onJump={() => {}} onAll={() => {}} />);
    act(() => { window.dispatchEvent(new Event("scroll")); });
    expect(into).not.toHaveBeenCalled();
    for (const s of list) document.getElementById("fd-" + s.id)?.remove();
    expect(read("components/dashboard/fd/Frame.tsx").replace(/\/\/.*$/gm, "")).not.toMatch(/scrollIntoView/);
  });
  it("is sticky under the site header inside its own box, with fades and arrows only when it overflows (styles)", () => {
    const css = read("components/dashboard/fd/fd.css");
    expect(css).toMatch(/\.fd \.fd-sbar \{ position: sticky; top: var\(--fd-stick, 58px\)/);
    expect(css).toMatch(/\.fd \.fd-navbox \{ position: relative; background: var\(--surface\); border: 1px solid var\(--border\); --r-ctl: 16px; border-radius: var\(--r-ctl\)/);
    expect(css).toMatch(/\.fd \.fd-navbox\.fl \.fd-nvarr\.l, \.fd \.fd-navbox\.fr \.fd-nvarr\.r \{ display: grid; \}/);
    expect(css).toMatch(/\.fd \.fd-sbt button\.on \{ background: var\(--ink\); border-color: var\(--ink\); color: var\(--surface\); \}/);
  });
});

describe("All sections (the jump list with what each section says now)", () => {
  it("lists each section with its number and line; Fold all, Open all and Customise → at the foot", () => {
    const jump = vi.fn(), fold = vi.fn(), cust = vi.fn();
    render(<AllSections list={[{ id: "money", n: 1 }, { id: "brief", n: 5 }]} sums={{ money: "43 of 114 up" }} onJump={jump} onFoldAll={fold} onCustomise={cust} />);
    const rows = document.querySelectorAll(".fd-jump");
    expect([...rows].map((r) => r.textContent)).toEqual(["01Your money43 of 114 up›", "05Market brief›"]);
    fireEvent.click(rows[1]); expect(jump).toHaveBeenCalledWith("brief");
    fireEvent.click(screen.getByRole("button", { name: "Fold all" })); expect(fold).toHaveBeenLastCalledWith(true);
    fireEvent.click(screen.getByRole("button", { name: "Open all" })); expect(fold).toHaveBeenLastCalledWith(false);
    fireEvent.click(screen.getByRole("button", { name: /Customise/ })); expect(cust).toHaveBeenCalled();
  });
});

describe("the numbered section (03 Components: section head, folding)", () => {
  it("puts the gold number before the serif title and the pack's line under it; the head folds and unfolds the body", () => {
    const fold = vi.fn();
    const { rerender } = render(<FdSection id="week" w="full" folded={false} onFold={fold} sum="3 results · 1 meet">body</FdSection>);
    const h = screen.getByRole("heading", { level: 2 });
    expect(h.textContent).toBe("03Your week ahead");
    expect(screen.getByText(FD_BLOCKS.find((b) => b.id === "week")!.sub)).toBeTruthy();
    const head = document.querySelector(".fd-hdt")!;
    expect(head.getAttribute("aria-expanded")).toBe("true");
    expect(document.querySelector(".fd-sum")).toBeNull();   // the summary chips show only when folded
    fireEvent.click(head); expect(fold).toHaveBeenCalledTimes(1);
    fireEvent.keyDown(head, { key: "Enter" }); expect(fold).toHaveBeenCalledTimes(2);
    rerender(<FdSection id="week" w="full" folded onFold={fold} sum="3 results · 1 meet">body</FdSection>);
    expect(head.getAttribute("aria-expanded")).toBe("false");
    expect((document.getElementById("fd-b-week") as HTMLElement).hidden).toBe(true);
    expect([...document.querySelectorAll(".fd-sum span")].map((s) => s.textContent)).toEqual(["3 results", "1 meet"]);
    expect(document.getElementById("fd-week")?.className).toBe("fd-card full fd-folded");
  });
});

describe("Customise (the side panel: on/off and Starts open / Starts folded per section)", () => {
  function open(l: FdLayout = FD_DEFAULT) {
    const changes: FdLayout[] = [], done = vi.fn();
    render(<FdCustomise layout={l} onChange={(x) => changes.push(x)} onDone={done} />);
    return { changes, done };
  }
  it("lists the 11 sections with their numbers, a Starts open button and a switch", () => {
    open();
    expect(document.querySelectorAll(".fd-tgl")).toHaveLength(11);
    expect(screen.getAllByRole("switch")).toHaveLength(11);
    expect(screen.getAllByRole("button", { name: "Starts open" })).toHaveLength(11);
  });
  it("a switch turns a section off; Starts open becomes Starts folded; Reset to default and Done", () => {
    const { changes } = open();
    fireEvent.click(screen.getByRole("switch", { name: "Show Alerts" }));
    expect(changes.at(-1)).toMatchObject({ hidden: ["alerts"], person: "own" });
    fireEvent.click(within(document.querySelector('.fd-tgl[data-id="heat"]') as HTMLElement).getByRole("button", { name: "Starts open" }));
    expect(changes.at(-1)?.collapsed).toEqual(["heat"]);
    cleanup();
    const r = open({ ...FD_DEFAULT, hidden: ["news"], collapsed: ["heat"], density: "compact", tour: true });
    fireEvent.click(screen.getByRole("button", { name: "Reset to default" }));
    expect(r.changes.at(-1)).toMatchObject({ hidden: [], collapsed: [], density: "compact", tour: true });
    fireEvent.click(screen.getByRole("button", { name: "Done" })); expect(r.done).toHaveBeenCalled();
  });
});

describe("the kit: (i), See all and the side panel (03 Components)", () => {
  it("the (i) dot opens a popover with the title in small gold capitals, and Escape closes it", () => {
    render(<FdInfo about="Your money today" title="Your money" text="Shares and ETFs at live prices." />);
    const dot = screen.getByRole("button", { name: "About “Your money today”" });
    expect(dot.className).toBe("fd-i");
    fireEvent.click(dot);
    const tip = screen.getByRole("tooltip", { hidden: true });   // hidden until it is placed beside the dot (jsdom has no layout)
    expect(tip.className).toBe("fd-tok fd-pop");
    expect(tip.querySelector(".fd-pop-t")?.textContent).toBe("Your money");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("tooltip", { hidden: true })).toBeNull();
  });
  it("See all reads 'See all N noun →' and opens a panel, never grows the list in place", () => {
    const on = vi.fn();
    render(<SeeAll n={12} noun="alerts" onClick={on} />);
    const b = screen.getByRole("button", { name: /See all 12 alerts/ });
    expect(b.getAttribute("aria-haspopup")).toBe("dialog");
    fireEvent.click(b); expect(on).toHaveBeenCalled();
  });
  it("the side panel is #drawer, a dialog with a title and Close ✕; Escape and the scrim close it, focus goes back", () => {
    const opener = document.createElement("button"); document.body.appendChild(opener); opener.focus();
    const close = vi.fn();
    const { unmount } = render(<FdDrawer title="All sections" onClose={close}><p>inside</p></FdDrawer>);
    const d = screen.getByRole("dialog", { name: "All sections" });
    expect(d.id).toBe("drawer");
    // drawn on document.body, it carries .fd so a section's own rules style what it shows in the panel (the fund checks were unstyled before)
    expect(screen.getByTestId("fd-drawer").className.split(" ")).toEqual(expect.arrayContaining(["fd", "fd-tok"]));
    expect(within(d).getByRole("button", { name: /Close/ }).textContent).toBe("Close ✕");
    fireEvent.keyDown(document, { key: "Escape" }); expect(close).toHaveBeenCalledTimes(1);
    fireEvent.click(document.querySelector(".fd-drw-scrim")!); expect(close).toHaveBeenCalledTimes(2);
    unmount(); expect(document.activeElement).toBe(opener); opener.remove();
  });
});

describe("the tour (4 steps: five figures, Your money, Market brief, the bar)", () => {
  const ids = ["fd-five", "fd-money", "fd-brief", "fd-sbar"];   // task #748 P4: the five figures are #fd-five, so the Market brief section keeps #fd-brief (the two shared one id before)
  beforeEach(() => { for (const id of ids) { const d = document.createElement("div"); d.id = id; document.body.appendChild(d); } });
  afterEach(() => { for (const id of ids) document.getElementById(id)?.remove(); });
  it("walks the pack's four steps with Next, and Done ends it", () => {
    expect(FD_TOUR.map((s) => s.at)).toEqual(ids.map((x) => "#" + x));
    const end = vi.fn();
    render(<Tour onEnd={end} />);
    expect(screen.getByText("1 of 4")).toBeTruthy();
    for (const t of ["Your money", "Market brief", "Jump anywhere"]) { fireEvent.click(screen.getByRole("button", { name: "Next" })); expect(screen.getByText(t)).toBeTruthy(); }
    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(end).toHaveBeenCalled();
  });
});

describe("tokens and styles (03 Design tokens; F: no raw colour, fd- classes)", () => {
  const css = read("components/dashboard/fd/fd.css");
  const vars = (block: string) => Object.fromEntries([...block.matchAll(/--([a-z0-9-]+)\s*:\s*([^;]+);/gi)].map((m) => [m[1], m[2].trim().toLowerCase().replace(/\s+/g, "")]));
  const packTok = pack("reference/design_tokens.css");
  const light = vars(packTok.slice(0, packTok.indexOf(":root[data-theme=\"dark\"]"))), dark = vars(packTok.slice(packTok.indexOf(":root[data-theme=\"dark\"]")));
  const ourLight = vars(css.slice(css.indexOf(".fd-tok {"), css.indexOf(":root[data-theme=\"dark\"] .fd-tok {")));
  const ourDark = vars(css.slice(css.indexOf(":root[data-theme=\"dark\"] .fd-tok {"), css.indexOf("\n}", css.indexOf(":root[data-theme=\"dark\"] .fd-tok {"))));
  it("carries every colour token of the pack, light and dark, with the pack's value", () => {
    const colour = (v: string) => /^(#|rgba?\()/.test(v);
    // task #660 (G6, 28 Dec 2026): three heatmap colours of the pack read below 4.5 to 1 with their words (3.3 to 3.9), so these three differ from it
    const L = { ...light, hmf3: "#04150c", hmf7: "#240806" }, D = { ...dark, hm1: "#1d7c4c" };
    for (const [k, v] of Object.entries(L)) if (colour(v)) expect(ourLight[k], "light --" + k).toBe(v);
    for (const [k, v] of Object.entries(D)) if (colour(v)) expect(ourDark[k], "dark --" + k).toBe(v);
    expect(Object.keys(light).filter((k) => colour(light[k])).length).toBeGreaterThanOrEqual(60);
  });
  it("points the site's own names at the pack's inside the dashboard, so older cards draw in the pack's palette", () => {
    for (const [k, v] of Object.entries({ s1: "var(--surface)", s2: "var(--surface-2)", text: "var(--ink)", gain: "var(--green)", loss: "var(--red)" })) expect(ourLight[k], k).toBe(v.replace(/\s/g, ""));
  });
  it("writes no colour outside the two token blocks", () => {
    const body = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|\n)(:root\[data-theme="dark"\] )?\.fd-tok \{[\s\S]*?\n\}/g, "");
    expect(body.match(/#[0-9a-f]{3,8}\b/gi) ?? []).toEqual([]);
  });
  it("the page root, the panels and the popovers all carry .fd-tok (the side panel and popovers are drawn on document.body)", () => {
    expect(read("pages/Dashboard.tsx")).toContain('className="wrap dsh fd fd-tok"');
    const kit = read("components/dashboard/fd/Kit.tsx");
    expect(kit).toContain('className="fd-tok fd-pop"');
    expect(kit).toContain('className="fd fd-tok fd-drw-w"');
  });
  it("uses no bare class name that another stylesheet styles on its own (the .cr clash once squashed the section bar on phones)", () => {
    const own = css.replace(/\/\*[\s\S]*?\*\//g, "");
    const bare = [...new Set((own.match(/\.[a-z][a-z0-9-]*/g) || []).map((c) => c.slice(1)))].filter((c) => !c.startsWith("fd"));
    const sheets = [...walk(SRC)].filter((f) => f.endsWith(".css") && !f.includes(join("dashboard", "fd"))).map((f) => [f, readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\([^()]*\)/g, "()").replace(/\([^()]*\)/g, "()")] as const);
    const shared = new Set(["up", "down", "p1-eye", "dsh-card", "dsh-cell", "dsh-ch"]);
    const clash: string[] = [];
    for (const c of bare) {
      if (shared.has(c)) continue;
      const lead = new RegExp(`(?:^|[,}])\\s*(?:span|div|button|a|li|ul|ol|td|th|tr|table|p|b|small|section|nav|header)?\\.${c.replace(/[.*+?^${}()|[\]\\-]/g, "\\$&")}(?![\\w-])`, "m");
      for (const [f, t] of sheets) if (lead.test(t)) clash.push(`${c} in ${f.split("src")[1]}`);
    }
    expect(clash).toEqual([]);
  });
  it("the pack's tap targets: 17 px (i) with a bigger hit area, 36 px See all and buttons, 28 px links", () => {
    expect(css).toMatch(/\.fd-tok \.fd-i \{[^}]*width: 17px; height: 17px;/);
    expect(css).toMatch(/\.fd-tok \.fd-i::before \{ content: ""; position: absolute; inset: -6px; \}/);
    expect(css).toMatch(/\.fd-tok \.fd-seeall \{[^}]*height: 36px; min-height: 36px;/);
    expect(css).toMatch(/\.fd-tok \.fd-btn \{[^}]*height: 36px;/);
    expect(css).toMatch(/\.fd \.fd-lk \{[^}]*min-height: 28px; \}/);
  });
  it("the side panel is 430 px wide on a desktop and the full width on a phone", () => {
    expect(css).toMatch(/\.fd-drw \{[^}]*width: min\(430px, 100%\);/);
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
    return Promise.resolve(new Response(JSON.stringify({ status: "not_found" }), { status: 404, headers: { "content-type": "application/json" } }));
  }));
}
async function page(l: Partial<FdLayout> = {}, at = "/dashboard") {
  stubApi(); fresh(l);
  const { Dashboard } = await import("../../../pages/Dashboard");
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes>
    <Route path="/dashboard" element={<Dashboard />} /><Route path="/glossary" element={<p>the glossary</p>} /></Routes></MemoryRouter></QueryClientProvider>);
  await act(async () => { await new Promise((r) => setTimeout(r, 50)); });
}

describe("the page", () => {
  it("draws the top box, Today in five figures, the numbered bar and the sections in the fixed order", async () => {
    await page({ tour: true });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toMatch(/^Good (morning|afternoon|evening), Asha$/);
    expect(screen.getByText("Market closed")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Layout\s*My own layout/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Detailed" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("navigation", { name: "Today in five figures" })).toBeTruthy();
    const ids = [...document.querySelectorAll("section.fd-card")].map((s) => s.id.slice(3));
    expect(ids).toEqual(FD_IDS.filter((id) => ids.includes(id)));   // whatever has something to show, in the pack's order
    expect(ids[0]).toBe("money");
    const pills = [...document.querySelectorAll("#fd-sbar [data-sec]")].map((b) => b.getAttribute("data-sec"));
    expect(pills).toEqual(ids);
  });
  it("a layout opens and folds sections, and folding by the head is saved with the account", async () => {
    await page({ tour: true });
    fireEvent.click(screen.getByRole("button", { name: /Layout/ }));
    fireEvent.click(screen.getByRole("menuitemradio", { name: /Long-term investor/ }));
    expect(prefs.get().dashLayout).toMatchObject({ person: "long" });
    expect(prefs.get().dashLayout.collapsed).toEqual(expect.arrayContaining(["flows", "global", "heat"]));
    expect(document.getElementById("fd-heat")?.classList.contains("fd-folded")).toBe(true);
    fireEvent.click(document.querySelector("#fd-money .fd-hdt")!);
    expect(prefs.get().dashLayout.collapsed).toContain("money");
    fireEvent.click(screen.getByRole("button", { name: "Compact" }));
    expect(document.querySelector(".fd")?.getAttribute("data-density")).toBe("compact");
  });
  it("All sections and Customise open in the side panel; ?edit=1 opens Customise", async () => {
    await page({ tour: true });
    fireEvent.click(screen.getByRole("button", { name: "All sections" }));
    expect(screen.getByRole("dialog", { name: "All sections" })).toBeTruthy();
    fireEvent.click(within(screen.getByRole("dialog", { name: "All sections" })).getByRole("button", { name: "Customise" }));
    expect(screen.getByRole("dialog", { name: "Customise your dashboard" })).toBeTruthy();
    cleanup();
    await page({ tour: true }, "/dashboard?edit=1");
    expect(screen.getByRole("dialog", { name: "Customise your dashboard" })).toBeTruthy();
  });
  it("an old link to the Learn section lands on Your bookmark in the glossary", async () => {
    await page({ tour: true }, "/dashboard#dsh-learn");
    expect(screen.getByText("the glossary")).toBeTruthy();
  });
  it("starts the tour once on a first visit and remembers it on the account", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await page({ tour: false });
    await act(async () => { vi.advanceTimersByTime(1600); });
    expect(screen.getByTestId("fd-tour")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Skip the tour" }));
    expect(prefs.get().dashLayout.tour).toBe(true);
  });
});

describe("Your bookmark in the glossary (moved from the dashboard)", () => {
  it("the glossary's sticky side column scrolls by itself, so the bookmark box at its foot is always reachable on a short desktop window", () => {
    const css = readFileSync(join(__dirname, "../../../styles/glossary-pack.css"), "utf8");
    expect(css).toMatch(/\.gp-side \{ max-height: calc\(100vh - 92px\); overflow-y: auto;/);
    expect(css).toMatch(/@media \(max-width: 900px\) \{[^\n]*\.gp-side \{ position: static; max-height: none; overflow: visible; \}/);
  });
});
