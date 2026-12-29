// @vitest-environment jsdom
// Task #660 part Z (the UI/UX pack of 13 Dec 2026): the Dashboard rows still open on the live site after task #748 (measured 18 Dec 2026, live 0abe85c).
// One block per row; each test fails on the code before this change.
//   01-1   the "Results and IPO" tile said "Loading results…" for ever: after 10 s it adds "Taking longer than usual." and Retry, as the boxes do
//   01-g1  a phone held sideways: header + section bar + bottom bar covered 48.9% of 740 x 360 on scroll up; the section bar no longer sticks there
//   01-n2  GET /api/me/companies was asked twice on one open (a second hook mounted after an error answer asked again)
//   01-n3  the tab counts (3.68:1) and the All table's second lines (4.14:1) reach 4.5:1
//   01-5   "Share of total" centred, as the #748 preview
//   01-6   the phone door said "Welcome back, dash" for a name typed "dash check"
//   01-ab4 Customise: the section's name toggles its switch; the switch has a 44 px tall tap area
//   01-ph4 the five figures' lines wrap instead of "…"; the name · industry line keeps its cut with the full words as a title
//   01-ph5 Funds 0 / ETFs 0 (disabled, "None added yet") while the books load: no count, aria-busy, until the answer
//   01-4   (rest) the setup chip 28 px tall, its × with a 28 px tap area (44 px on a phone)
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { classRow, upDown, withShares, type EqRow, type Item } from "../../../lib/fdMoney";
import type { DashPick } from "../../../lib/dashPick";
import { FD_DEFAULT } from "../../../lib/fdLayout";
import { firstName as personFirst } from "../../../lib/personName";
import { firstName as dashFirst } from "../../../lib/dashboard";

vi.mock("../../../lib/features", async (orig) => ({ ...(await orig<typeof import("../../../lib/features")>()), useFeature: () => true }));
vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ user: { id: "u1", email: "dash@finlit.example", name: "dash check", role: "investor", plan: "gold", verified: true }, ready: true, seesAll: false }) }));
import { FiveFigures, type TileMoney } from "./Frame";
import { MoneyBody, type MoneyData } from "./Money";
import { FdCustomise } from "./Sections";
import { useMyCompanies } from "../../../lib/mycompanies";

afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); });
const SRC = join(__dirname, "..", "..", "..");
const read = (f: string) => readFileSync(join(SRC, f), "utf8");
const css = () => read("styles/dash660z.css");

// ------------------------------------------------------------------------------------------------ 01-1
describe("01-1 the Results and IPO tile never stays on Loading with no end", () => {
  const M: TileMoney = { today: 1200, todayPct: 0.1, rose: 3, shares: 4, known: 4, loading: false };
  it("after 10 s it says it is taking longer and offers Retry, which asks for the results again", async () => {
    vi.useFakeTimers();
    const fetch = vi.fn((_u: RequestInfo | URL) => new Promise<Response>(() => undefined));   // every answer held, as in the hang test
    vi.stubGlobal("fetch", fetch);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter><FiveFigures money={M} alerts={{ unread: 0, own: 0, month: 0, ready: true }} follow={["TCS"]} shown={() => true} onGo={() => undefined} /></MemoryRouter></QueryClientProvider>);
    const tile = () => screen.getByText("Results and IPO").closest(".fd-bt") as HTMLElement;
    expect(tile().textContent).toContain("Loading results…");
    expect(tile().textContent).not.toContain("Taking longer");
    act(() => { vi.advanceTimersByTime(10_000); });
    expect(tile().textContent).toContain("Loading results… Taking longer than usual.");
    const mine = () => fetch.mock.calls.filter(([u]) => /\/api\/feed\?kind=result.*symbol=TCS/.test(String(u))).length;
    const before = mine();
    await act(async () => { fireEvent.click(within(tile()).getByRole("button", { name: "Retry" })); await vi.advanceTimersByTimeAsync(50); });
    expect(mine()).toBe(before + 1);
    expect(tile().textContent).toContain("Trying again…");
  });
  it("Retry sits above the tile's own go-to-section button (it can be pressed)", () => {
    expect(css()).toContain(".fd .fd-bt .ls-note { position: relative; z-index: 2; }");
    expect(read("components/dashboard/fd/fd.css")).toMatch(/\.fd \.fd-bt-go \{ position: absolute; inset: 0; z-index: 1;/);
  });
});

// ------------------------------------------------------------------------------------------------ Your money (01-5, 01-ph4, 01-ph5)
type Held = EqRow & { qty: number | null; value: number | null; todayRs: number | null; held: boolean };
const R = (o: Partial<Held> & { sym: string }): Held => ({ qty: null, value: null, todayRs: null, held: true, name: null, ind: null, size: null, price: null, today: null, prism: null, band: null, st: null, lt: null, peer: null, rev: null, prof: null, ...o });
const ROWS: EqRow[] = [
  R({ sym: "SUNPHARMA", name: "Sun Pharmaceutical Industries Ltd", ind: "Pharmaceuticals & Biotechnology", price: 1800, today: 0.4, qty: 10, value: 18000, todayRs: 72 }),
  R({ sym: "TCS", name: "Tata Consultancy Services Ltd", ind: "IT - Software", price: 3400, today: -0.4, qty: 10, value: 34000, todayRs: -137 }),
];
const item = (key: string, value: number | null, chg: number | null): Item => ({ key, value, chg, w: null, m: null, y: null });
const PICK = { accounts: { equity: [], mf: [], etf: [] }, choice: { equity: "all", mf: "all", etf: "all" }, param: { equity: "all", mf: "all", etf: "all" }, holdings: [], showing: null, heldIn: {}, set: vi.fn() } as unknown as DashPick;
const D = (o: Partial<MoneyData> = {}): MoneyData => ({
  model: "prism", eq: ROWS, wl: [], watch: new Set<string>(), mfRows: [], etfRows: [],
  ud: { eq: upDown(ROWS.map((r) => r.today)), mf: upDown([]), etf: upDown([]) }, nifty1y: 1.2,
  classes: withShares([classRow("eq", ROWS.map((r) => item(r.sym, r.value ?? null, r.today)), { score: { kind: "prism", value: null, label: null, locked: false, why: null } }),
    classRow("mf", [], { score: { kind: "mfs", value: null, label: null, locked: false, why: null } }), classRow("etf", [], { score: { kind: "none", value: null, label: null, locked: false, why: "" } })]),
  failed: { eq: false, mf: false, etf: false }, missing: null, mfHold: [], etfItems: [], periods: undefined, priced: "2026-12-17", navOn: null, quarter: null, loading: false,
  fundsLoading: false, booksLoading: { mf: false, etf: false }, counts: { all: 2, eq: 2, mf: 0, etf: 0, watch: 0, etfHeld: 0 }, ...o,
} as unknown as MoneyData);
const money = (d: MoneyData, tab: "all" | "eq" = "all") => render(<MemoryRouter><MoneyBody d={d} tab={tab} onTab={vi.fn()} compact={false} pick={PICK} /></MemoryRouter>);

describe("01-ph5 the fund and ETF tabs while their books load", () => {
  it("show no count and say they are loading (aria-busy), and stay usable; All, which counts them, too", () => {
    money(D({ fundsLoading: true, booksLoading: { mf: true, etf: true } } as Partial<MoneyData>));
    for (const name of [/Mutual funds/, /^ETFs/, /^All/]) {
      const t = screen.getByRole("tab", { name }) as HTMLButtonElement;
      expect(t.getAttribute("aria-busy")).toBe("true");
      expect(t.disabled).toBe(false);
      expect(t.title).toBe("Loading");
      expect(t.querySelector("small")!.textContent).toBe("…");
      expect(t.textContent).not.toMatch(/\d/);
    }
    expect(screen.getByRole("tab", { name: /Equity/ }).getAttribute("aria-busy")).toBeNull();
  });
  it("say \"None added yet\" (disabled, 0) only once the answer says none", () => {
    money(D());
    const t = screen.getByRole("tab", { name: /Mutual funds/ }) as HTMLButtonElement;
    expect(t.disabled).toBe(true);
    expect(t.title).toBe("None added yet");
    expect(t.getAttribute("aria-busy")).toBeNull();
    expect(t.querySelector("small")!.textContent).toBe("0");
  });
  it("the loading flag is each book's own first load, for a book the picked portfolios include", () => {
    expect(read("components/dashboard/fd/Money.tsx")).toContain("booksLoading: { mf: has.mf && mf.isLoading, etf: has.etf && etf.isLoading }");
  });
});

describe("01-5 Share of total is centred, as the #748 preview", () => {
  it("its heading and cells (the Total row's 100% too) carry the column's class, and the sheet centres it", () => {
    const { container } = money(D());
    expect(screen.getByRole("columnheader", { name: "Share of total" }).classList.contains("fd-shc")).toBe(true);
    const cells = [...container.querySelectorAll("tbody td.fd-shc")];
    expect(cells.length).toBe(2);   // Equity and Total (an empty fund or ETF row is not drawn)
    expect(cells[0].querySelector(".fd-share")).toBeTruthy();
    expect(cells[1].textContent).toBe("100%");
    expect(css()).toContain(".fd .fd-atbl :is(th, td).fd-shc { text-align: center !important; }");
    expect(css()).toContain(".fd .fd-atbl .fd-shc .fd-share { justify-content: center; }");
  });
});

describe("01-ph4 cut lines", () => {
  it("the name · industry line under a share keeps its one-line cut and carries its full words as a title", () => {
    money(D(), "eq");
    // task #748 (team, 18 Dec 2026, point 3): the name leads (no Ltd, the full name on hover); the small line is the code · industry, still cut to one line with its words as a title
    const small = screen.getAllByText("SUNPHARMA · Pharmaceuticals & Biotechnology")[0];
    expect(small.tagName).toBe("SMALL");
    expect(small.getAttribute("title")).toBe("SUNPHARMA · Pharmaceuticals & Biotechnology");
    expect(screen.getByRole("link", { name: "Sun Pharmaceutical Industries" }).getAttribute("title")).toBe("Sun Pharmaceutical Industries Ltd");
  });
  it("the five figures' label, value and line wrap (no \"…\")", () => {
    expect(css()).toContain(".fd .fd-bv, .fd .fd-bs { white-space: normal; overflow: visible; text-overflow: clip;");
    expect(css()).toContain(".fd .fd-blab { white-space: normal;");
    expect(css()).toContain(".fd .fd-blab > span:first-child { overflow: visible; text-overflow: clip; }");
  });
});

// ------------------------------------------------------------------------------------------------ 01-n3
const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const lum = (c: number[]) => { const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
const ratio = (a: string, b: string) => { const x = lum(hex(a)), y = lum(hex(b)); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
describe("01-n3 contrast in light", () => {
  const fd = read("components/dashboard/fd/fd.css");
  const tok = (name: string) => fd.match(new RegExp(`--${name}: (#[0-9a-f]{6})`))![1];   // the first (light) value
  it("the tab counts and the All table's second lines are drawn at full strength", () => {
    expect(css()).toContain(".fd .fd-mtabs button small { opacity: 1; }");
    expect(css()).toContain(".fd .fd-tbl .s2 { opacity: 1; }");
  });
  it("which gives 4.5:1 or more on the tab row's background (it was 3.68:1 and 4.14:1 with opacity .7 and .85)", () => {
    const tabBg = "#efe8d7";   // rgb(239, 232, 215), measured behind the tab counts on live
    expect(ratio(tok("ink-2"), tabBg)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("faint"), tabBg)).toBeGreaterThanOrEqual(4.5);
    expect(ratio(tok("faint"), tok("surface"))).toBeGreaterThanOrEqual(4.5);
  });
});

// ------------------------------------------------------------------------------------------------ 01-6
describe("01-6 the home page's phone door greets with a capital first letter", () => {
  it("\"dash check\" is \"Dash\"; other letters stay as typed; the Dashboard uses the same helper", () => {
    expect(personFirst("dash check")).toBe("Dash");
    expect(personFirst("deSilva ray")).toBe("DeSilva");
    expect(personFirst("", "asha.rao@example.com")).toBe("Asha");
    expect(dashFirst).toBe(personFirst);
  });
  it("Home.tsx reads it, not the raw first word", () => {
    const home = read("pages/Home.tsx");
    expect(home).toContain("member={user ? firstName(user.name) : null}");   // task #926: the page writes "Welcome back, <name>" (landing/r926/Landing926.tsx)
    expect(read("landing/r926/Landing926.tsx")).toContain("member ? `Welcome back, ${member}`");
    expect(home).not.toContain('user.name.split(" ")[0]');
  });
});

// ------------------------------------------------------------------------------------------------ 01-ab4
describe("01-ab4 the Customise switches", () => {
  it("a tap on the section's name turns it on or off; the switch is named by the section", () => {
    const onChange = vi.fn();
    render(<FdCustomise layout={FD_DEFAULT} onChange={onChange} onDone={() => undefined} />);
    const sw = screen.getByRole("switch", { name: "Show Alerts" });
    const label = document.querySelector<HTMLLabelElement>(`label[for="${sw.id}"]`)!;
    expect(label.textContent).toBe("02 Alerts");
    fireEvent.click(label);
    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange.mock.calls[0][0].hidden).toEqual(["alerts"]);
  });
  it("the 38 x 22 switch has a 44 px tall tap area", () => {
    expect(css()).toContain(".fd-tok .fd-cust .fd-sw::before { content: \"\"; position: absolute; inset: -11px -3px; }");   // 22 + 11 + 11 = 44
    expect(read("components/dashboard/fd/fd.css")).toMatch(/\.fd-tok \.fd-sw \{ appearance: none; width: 38px; height: 22px;[^}]*position: relative;/);
  });
});

// ------------------------------------------------------------------------------------------------ 01-g1
describe("01-g1 a phone held sideways", () => {
  it("the section bar scrolls with the page on a short screen (the site's short mode: under 500 px tall, 1024 px wide or less)", () => {
    expect(css()).toMatch(/@media \(max-height: 499\.98px\) and \(max-width: 1024px\) and \(orientation: landscape\) \{\n {2}\.fd \.fd-sbar \{ position: static; \}\n\}/);
  });
  it("a jump to a section counts the bar only while it sticks", () => {
    expect(read("pages/Dashboard.tsx")).toContain('(bar && getComputedStyle(bar).position === "sticky" ? bar.getBoundingClientRect().height : 0)');
  });
  it("everywhere else the bar stays sticky (#748 C9)", () => {
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-sbar { position: sticky;");
  });
});

// ------------------------------------------------------------------------------------------------ 01-n2
describe("01-n2 GET /api/me/companies once per open", () => {
  function Two() { const a = useMyCompanies(); return <p>{a.isLoading ? "wait" : "done"}</p>; }
  it("a second reader that mounts after an error answer does not ask again", async () => {
    const fetch = vi.fn(async (_u: RequestInfo | URL) => new Response(JSON.stringify({ detail: "no" }), { status: 401, headers: { "content-type": "application/json" } }));
    vi.stubGlobal("fetch", fetch);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { rerender } = render(<QueryClientProvider client={qc}><Two /></QueryClientProvider>);
    await waitFor(() => expect(screen.getByText("done")).toBeTruthy());
    rerender(<QueryClientProvider client={qc}><Two /><Two /></QueryClientProvider>);   // the Dashboard's own reader mounts after the layout's
    await new Promise((r) => setTimeout(r, 30));
    expect(fetch.mock.calls.filter(([u]) => String(u).includes("/api/me/companies")).length).toBe(1);
  });
});

// ------------------------------------------------------------------------------------------------ 01-4 (rest)
describe("01-4 the setup chip and its × reach #748's floor (C8)", () => {
  it("Continue gets a 28 px tap area (26 px inside the 28 px chip's border); the × 28 x 28, 44 px tall on a phone, never over Continue", () => {
    const c = css();
    expect(read("components/dashboard/fd/fd.css")).toContain(".fd .fd-h-act > :not(.fd-tourb) { height: 28px; min-height: 28px; }");   // the chip, #748 E2
    expect(c).toContain(".fd .fd-setup-go { position: relative; }");
    expect(c).toContain(".fd .fd-setup-go::before { content: \"\"; position: absolute; inset: -1px 0; }");   // 26 + 1 + 1 = 28
    expect(c).toContain(".fd .fd-setup-x { position: relative; }");
    expect(c).toContain(".fd .fd-setup-x::before { content: \"\"; position: absolute; inset: -5px -6px -4px 0; }");   // 19 + 5 + 4 = 28 tall, 22 + 6 = 28 wide
    expect(c).toMatch(/@media \(max-width: 640px\) \{\n {2}\.fd \.fd-setup-x::before \{ inset: -13px -14px -13px 0; \}/);   // 19 + 13 + 13 = 45 tall
    for (const m of c.matchAll(/\.fd-setup-x::before \{[^}]*inset: (-?\d+)px (-?\d+)px (-?\d+)px (-?\d+)px/g)) expect(m[4]).toBe("0");   // the left edge stays put
  });
});
