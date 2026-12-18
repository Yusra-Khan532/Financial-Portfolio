// @vitest-environment jsdom
// Task #660, part W (the site-wide rows of the 13 Dec v2 UI/UX pack). Each block names its row; each would have failed on main.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null, isAdmin: false, ready: true, signOut: vi.fn() }), useAuthMaybe: () => null }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ theme: "light", toggleTheme: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/planGate", () => ({ useIsGold: () => false }));
vi.mock("../components/PageFeedback", () => ({ HelpActions: () => <button type="button">Report a problem</button> }));
vi.mock("../components/SystemControl", () => ({ SystemControl: () => null }));
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title }: { title: string }) => <h1>{title}</h1> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
const idx: { data: unknown } = { data: undefined };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: idx.data, isLoading: false, isError: false }) }));

import { fabCovers, HubChips } from "../components/mobile/MobileApp";
import { OPEN_PHONE_MENU, PhoneMenu } from "../components/header/PhoneMenu";
import { useBackClose } from "../lib/backClose";
import { normalisePrefs, NAV_V } from "../lib/prefs";
import { routeTitle } from "../lib/routeTitle";
import { PageLoading } from "../components/LogoLoader";
import { LoadFailed } from "../components/LoadState";
import { useDisabledWhy, whyOff } from "../components/DisabledWhy";
import { NavToast } from "../components/nav/parts";
import { CompaniesPage } from "../pages/Companies";
import { FaqsPage } from "../pages/Faqs";
import { versionText } from "../lib/worldQuality";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

beforeEach(() => { try { localStorage.clear(); } catch { /* jsdom */ } });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("GS-1, SW-18, 22-g1, 25-g2: the + button never sits over something to read or tap", () => {
  const page = (html: string) => { document.body.innerHTML = html; };
  const box = { x: 300, y: 600, w: 48, h: 48 };
  it("covers a link, a button, a table cell, a picture; not an empty part of the page, and never counts its own list or scrim", () => {
    page(`<a id="a" href="/x">Start free</a><button id="b">Got it</button><table><tbody><tr><td id="td">1,234</td></tr></tbody></table><svg id="s"></svg>
      <div id="empty"></div><button class="ma-fab" id="fab"></button><div class="ma-scrim" id="scrim"></div>`);
    const under = (id: string) => () => [document.getElementById(id)!];
    expect(fabCovers(box, under("a"))).toBe(true);
    expect(fabCovers(box, under("b"))).toBe(true);
    expect(fabCovers(box, under("td"))).toBe(true);
    expect(fabCovers(box, under("s"))).toBe(true);
    expect(fabCovers(box, under("empty"))).toBe(false);
    expect(fabCovers(box, () => [document.getElementById("fab")!, document.getElementById("scrim")!])).toBe(false);
    expect(fabCovers(box, () => [document.getElementById("fab")!, document.getElementById("b")!])).toBe(true);   // the page's button under the + button
    expect(fabCovers(box, () => [document.body, document.documentElement])).toBe(false);
  });
  it("checks the circle's centre and eight points round it, so a link at its edge counts", () => {
    page(`<a id="a" href="/x">Footer link</a><div id="empty"></div>`);
    const seen: [number, number][] = [];
    const hit = fabCovers(box, (x, y) => { seen.push([x, y]); return [document.getElementById(x > 340 ? "a" : "empty")!]; });
    expect(hit).toBe(true);
    expect(seen[0]).toEqual([324, 624]);
    expect(seen.length).toBeGreaterThan(1);
  });
  it("the button takes the hidden class while it covers something (the class the scroll-down hiding uses)", () => {
    const src = readFileSync(join(SRC, "components/mobile/MobileApp.tsx"), "utf8");
    expect(src).toMatch(/\(hid \|\| typing \|\| covers\) && !open \? " hid"/);
  });
});

describe("GS-3, GS-8: Back closes an open sheet instead of leaving the page", () => {
  function Sheet() {
    const [open, setOpen] = useState(false);
    useBackClose(open, () => setOpen(false));
    return <><button type="button" onClick={() => setOpen(true)}>Open</button>{open && <div role="dialog" aria-label="Sheet"><button type="button" onClick={() => setOpen(false)}>Close</button></div>}</>;
  }
  it("opening adds one history entry (the page's own state kept); Back closes the sheet and the address stays", async () => {
    history.replaceState({ usr: null, key: "k1", idx: 0 }, "");
    const before = history.length;
    render(<Sheet />);
    fireEvent.click(screen.getByText("Open"));
    expect(history.length).toBe(before + 1);
    expect(history.state).toMatchObject({ key: "k1", finlitSheet: expect.any(Number) });
    const where = location.href;
    act(() => { history.back(); });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(location.href).toBe(where);
    expect(history.state?.finlitSheet).toBeUndefined();
  });
  it("closing it another way takes its entry off again (history.back), so Back after it goes to the page before", async () => {
    history.replaceState({ key: "k2" }, "");
    const back = vi.spyOn(history, "back");
    render(<Sheet />);
    fireEvent.click(screen.getByText("Open"));
    const mark = history.state?.finlitSheet;
    expect(mark).toBeDefined();
    fireEvent.click(screen.getByText("Close"));
    expect(back).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(history.state?.finlitSheet).toBeUndefined());
    expect(history.state).toMatchObject({ key: "k2" });
  });
  it("the phone Menu sheet closes on Back", async () => {
    history.replaceState({ key: "k3" }, "");
    render(<MemoryRouter initialEntries={["/"]}><PhoneMenu /></MemoryRouter>);
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    expect(screen.getByRole("dialog", { name: "Menu" })).toBeTruthy();
    expect(history.state?.finlitSheet).toBeDefined();
    act(() => { history.back(); });
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull());
  });
  it("the Tools list, the Menu and the FinLit AI panel all use it; their links take the sheet's entry (replace)", () => {
    for (const f of ["components/mobile/MobileApp.tsx", "components/header/PhoneMenu.tsx", "components/Assistant.tsx"]) expect(readFileSync(join(SRC, f), "utf8"), f).toMatch(/useBackClose\(open, /);
    expect(readFileSync(join(SRC, "components/mobile/MobileApp.tsx"), "utf8")).toMatch(/<Link key=\{t\.to\} to=\{t\.to\} replace /);
  });
});

describe("SW-8: a first visit opens with the top bar, not the side menu", () => {
  it("no saved choice, or one saved before this change, reads as the top bar; a choice made now is kept", () => {
    expect(normalisePrefs(null).navPosition).toBe("top");
    expect(normalisePrefs({ navPosition: "side" }).navPosition).toBe("top");             // the old default, saved for everyone
    expect(normalisePrefs({ navPosition: "side", navV: NAV_V }).navPosition).toBe("side");   // picked in the account menu
    expect(normalisePrefs({ navPosition: "top", navV: NAV_V }).navPosition).toBe("top");
  });
});

describe("SW-16: the tab names the page being opened while its code loads", () => {
  it("names a menu page, a company, a page under a menu page, and the home page", () => {
    expect(routeTitle("/faq")).toBe("All FAQs · FinLit");
    expect(routeTitle("/stocks/reliance")).toBe("RELIANCE · FinLit");
    expect(routeTitle("/")).toBe("FinLit Ventures");
    expect(routeTitle("/screener")).toMatch(/ · FinLit$/);
    expect(routeTitle("/screener")).not.toBe("FinLit");
    expect(routeTitle("/no-such-page-xyz")).toBe("FinLit");
  });
  it("the router's loading screen sets it; an in-page loader leaves the title alone", () => {
    document.title = "All FAQs · FinLit";
    history.pushState(null, "", "/stocks/TCS");   // the site's BrowserRouter reads the browser's address
    const { unmount } = render(<MemoryRouter initialEntries={["/stocks/TCS"]}><PageLoading label="Loading the page" route /></MemoryRouter>);
    expect(document.title).toBe("TCS · FinLit");
    unmount();
    document.title = "Kept";
    render(<MemoryRouter initialEntries={["/stocks/TCS"]}><PageLoading label="Loading" /></MemoryRouter>);
    expect(document.title).toBe("Kept");
  });
});

describe("38-2: a failed load points to the site status", () => {
  it("LoadFailed has Retry and a See site status link, inside a router and outside one", () => {
    render(<MemoryRouter><LoadFailed retry={() => undefined} what="the list" /></MemoryRouter>);
    expect(screen.getByRole("link", { name: "See site status" }).getAttribute("href")).toBe("/status");
    cleanup();
    render(<LoadFailed retry={() => undefined} />);
    expect(screen.getByRole("link", { name: "See site status" }).getAttribute("href")).toBe("/status");
    expect(screen.getByRole("button", { name: "Retry" })).toBeTruthy();
  });
  it("every failure line's Retry (the shared RetryButton) is followed by the status link, unless the line asks it not to be", async () => {
    const { RetryButton } = await import("../components/LoadState");
    render(<MemoryRouter><p>Filings could not be loaded. <RetryButton retry={() => undefined} /></p><p>In a cell <RetryButton status={false} /></p></MemoryRouter>);
    expect(screen.getAllByRole("button", { name: "Retry" })).toHaveLength(2);
    expect(screen.getAllByRole("link", { name: "See site status" })).toHaveLength(1);
  });
  it("the link has a 44 px tap area on a phone", () => {
    expect(read("styles/loadstate660.css")).toMatch(/\.ls-status::after\s*\{[^}]*inset:\s*-13px -4px/);
  });
});

describe("20-ph1: the Markets chips row fades at the edge where more chips are", () => {
  it("adds more-r while chips are off to the right, and the sheet fades that edge with the site's mask", () => {
    const sw = vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockReturnValue(900);
    const cw = vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(375);
    render(<MemoryRouter initialEntries={["/markets"]}><HubChips /></MemoryRouter>);
    expect(document.querySelector(".ma-hub-row")!.className).toContain("more-r");
    sw.mockRestore(); cw.mockRestore();
    const css = read("styles/mobile-app.css");
    expect(css).toMatch(/\.ma-hub-row\.more-r\s*\{[^}]*mask-image:\s*var\(--ui-more-right-mask\)/);
    expect(css).toMatch(/\.ma-hub-row\.more-l\.more-r\s*\{[^}]*var\(--ui-more-both-mask\)/);
  });
});

describe("38-d1, SW-15: a letter of Companies A to Z has a find box, and names read Ltd", () => {
  it("narrows the 390-name list by name, code or sector, and says when nothing matches", () => {
    idx.data = { rows: [["MRF", "MRF Limited"], ["MARUTI", "Maruti Suzuki India Limited"], ["M&M", "Mahindra & Mahindra Limited"]], sec: [0, 0, 0], sectors: ["automobiles"] };
    render(<MemoryRouter initialEntries={["/companies/m"]}><Routes><Route path="/companies/:letter" element={<CompaniesPage />} /></Routes></MemoryRouter>);
    expect(screen.getAllByRole("listitem").filter((li) => li.closest("#cx-list"))).toHaveLength(3);
    expect(screen.getByText(/MRF Ltd/)).toBeTruthy();
    expect(screen.queryByText(/MRF Limited/)).toBeNull();
    const box = screen.getByRole("searchbox", { name: "Find a company starting with M" });
    expect(box.getAttribute("placeholder")).toBe("Find among 3 companies");
    fireEvent.change(box, { target: { value: "maruti" } });
    expect(document.querySelectorAll("#cx-list li")).toHaveLength(1);
    expect(screen.getByRole("status").textContent).toBe("1 of 3");
    fireEvent.change(box, { target: { value: "zzz" } });
    expect(screen.getByText(/No company starting with M matches/)).toBeTruthy();
  });
});

describe("SW-7, 38-ph1: on a phone the FAQ is one closed row per page", () => {
  const phone = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on && /max-width/.test(q), media: q, addEventListener: () => undefined, removeEventListener: () => undefined, addListener: () => undefined, removeListener: () => undefined }));
  afterEach(() => { vi.unstubAllGlobals(); });
  it("each set is a closed row with its count; the set a link points to starts open; a search shows every match", () => {
    phone(true);
    render(<MemoryRouter initialEntries={["/faq#faq-dashboard-2"]}><FaqsPage /></MemoryRouter>);
    const rows = [...document.querySelectorAll<HTMLButtonElement>(".pfold-row")];
    expect(rows.length).toBeGreaterThan(10);
    expect(rows.every((r) => /\d+ questions?/.test(r.textContent ?? ""))).toBe(true);
    const open = rows.filter((r) => r.getAttribute("aria-expanded") === "true");
    expect(open.map((r) => r.closest(".pfold")!.getAttribute("data-fold"))).toEqual(["dashboard"]);
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "price" } });
    expect(document.querySelectorAll(".pfold-row")).toHaveLength(0);
  });
  it("a computer sees the page as before (no closed rows)", () => {
    phone(false);
    render(<MemoryRouter initialEntries={["/faq"]}><FaqsPage /></MemoryRouter>);
    expect(document.querySelectorAll(".pfold-b[hidden]")).toHaveLength(0);
  });
});

describe("GS-7: on a touch screen a switched-off button says why", () => {
  it("reads data-why, then the title, then the text aria-describedby names", () => {
    document.body.innerHTML = `<button id="a" disabled data-why="Pick two funds first" title="x"></button><button id="b" disabled title="Sign in to save"></button>
      <p id="n">Gold plan only</p><button id="c" disabled aria-describedby="n"></button><button id="d" disabled></button>`;
    expect(whyOff(document.getElementById("a"))).toBe("Pick two funds first");
    expect(whyOff(document.getElementById("b"))).toBe("Sign in to save");
    expect(whyOff(document.getElementById("c"))).toBe("Gold plan only");
    expect(whyOff(document.getElementById("d"))).toBe("");
  });
  it("a tap (not a mouse) on it shows the reason in the toast", () => {
    function Page() { useDisabledWhy(); return <><button type="button" disabled title="Sign in to save this list">Save</button><NavToast /></>; }
    render(<Page />);
    const btn = screen.getByText("Save");
    (document as unknown as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = () => [btn];
    act(() => { document.dispatchEvent(Object.assign(new MouseEvent("pointerup", { bubbles: true, clientX: 5, clientY: 5 }), { pointerType: "mouse" })); });
    expect(screen.queryByRole("status")).toBeNull();
    act(() => { document.dispatchEvent(Object.assign(new MouseEvent("pointerup", { bubbles: true, clientX: 5, clientY: 5 }), { pointerType: "touch" })); });
    expect(screen.getByRole("status").textContent).toContain("Sign in to save this list");
  });
});

describe("GS-4, GS-5, SW-11, SW-n3, 36-ph1, SW-10, SW-15: the shared sheets", () => {
  it("every enabled button has a hover and a pressed look (one shared rule; a switched-off one has none)", () => {
    const css = read("styles/ui.css");
    const flat = css.replace(/\s+/g, "");
    expect(flat).toContain('@media(hover:hover){:where(button,[role="button"],.btn,.ui-btn):where(:not(:disabled,[aria-disabled="true"])):hover{box-shadow:inset');
    expect(flat).toContain(':where(button,[role="button"],.btn,.ui-btn):where(:not(:disabled,[aria-disabled="true"])):active{box-shadow:inset');
  });
  it("the reading page title is on the scale (32, not 40)", () => {
    expect(read("styles/ui-tokens.css")).toMatch(/--ui-fs-title-read:\s*var\(--fs-32\)/);
  });
  it("the small text links named in the pack have a 44 px tap area on a phone, the look unchanged", () => {
    expect(read("styles/pagefaqs.css")).toMatch(/\.pfq-f a::after/);
    expect(read("styles/pagedisc593.css")).toMatch(/\.mfs-disc > p a::after/);
    expect(read("styles/finlit.css")).toMatch(/\.lock-card \.sub a::after/);
  });
  it("an article title on a phone is 28 px", () => {
    expect(read("styles/blog594-site.css")).toMatch(/\.blg \.blg-hero h1\s*\{[^}]*font-size:\s*var\(--fs-28\)/);
  });
  it("the menu sheet's sizes are on the scale", () => {
    expect(read("styles/nav43.css")).not.toMatch(/font:\s*(\d{3}\s+)?\d+(\.\d+)?(px|rem)/);
  });
  it("money sizes read ₹ Cr, and the data version reads as a date", () => {
    expect(readFileSync(join(SRC, "sippulse/engine.js"), "utf8")).not.toMatch(/₹ crore/);
    expect(versionText("2026-12-10.1")).toBe("10 Dec 2026 (v1)");
    expect(versionText("2026-12-07.1:48735aa798")).toBe("7 Dec 2026 (v1, 48735aa798)");
  });
});

describe("SW-2: a failed load on Discover and Superinvestors offers Retry (it said \"try again in a moment\" with nothing to press)", () => {
  it("every failure line of those pages has a Retry button, and the page-level ones the site status", () => {
    const files = ["components/discover/v715/Shell.tsx", "discovery/Sources.tsx", "discovery/CompanyTable.tsx", "components/discover/v715b/EarningsCalls715.tsx",
      "components/discover/v715b/AllCompanies715.tsx", "pages/Superinvestors.tsx"];
    for (const f of files) {
      const src = readFileSync(join(SRC, f), "utf8");
      expect(src, f).not.toMatch(/Please try again in a moment/);
      for (const line of src.split("\n").filter((l) => /could not be loaded/.test(l) && /role="alert"|className="d7b-mut/.test(l))) expect(line, f).toMatch(/<RetryButton/);
    }
    expect(readFileSync(join(SRC, "components/discover/v715/Shell.tsx"), "utf8")).toMatch(/Discover could not be loaded just now\. <RetryButton \/>/);
  });
  it("Retry with no query named asks again for every failed query on the page", async () => {
    const { QueryClient, QueryClientProvider, useQuery } = await import("@tanstack/react-query");
    const { RetryButton } = await import("../components/LoadState");
    let calls = 0;
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    function Box() { const q = useQuery({ queryKey: ["w660"], queryFn: async () => { calls++; throw new Error("503"); } }); return q.isError ? <p role="alert">Could not load. <RetryButton /></p> : <p>…</p>; }
    render(<QueryClientProvider client={client}><Box /></QueryClientProvider>);
    await waitFor(() => expect(screen.getByRole("alert")).toBeTruthy());
    expect(calls).toBe(1);
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => expect(calls).toBe(2));
  });
});

describe("SW-2 on Results: each failure line offers Retry and the site status, and a count not read yet is \"–\", never 0", () => {
  const RES = ["pages/Results.tsx", "components/results/v710/Top.tsx", "components/results/v710/Companies.tsx", "components/results/v710b/CalendarView710.tsx",
    "components/results/v710b/IndustriesView710.tsx"];
  it("no Results failure line says \"Please try again shortly\" without a Retry button", () => {
    for (const f of RES) {
      const src = readFileSync(join(SRC, f), "utf8");
      expect(src, f).not.toMatch(/Please try again shortly/);
      for (const line of src.split("\n").filter((l) => /could not be loaded|not available just now\. /.test(l))) expect(line, f).toMatch(/<RetryButton retry=/);
    }
  });
  it("the Calendar tab's count is \"–\" until the week ahead is read (it showed \"0 due this week\" while loading and after a failure)", () => {
    const src = readFileSync(join(SRC, "pages/Results.tsx"), "utf8");
    expect(src).toMatch(/const dueWeek = ahead\.data \? dueThisWeek\(/);
    expect(src).toMatch(/calendar: phone \? `\$\{nOrDash\(c\.dueWeek\)\} due` : `\$\{nOrDash\(c\.dueWeek\)\} due this week`/);
    expect(readFileSync(join(SRC, "components/results/v710/Companies.tsx"), "utf8").match(/c\.res\.isError \? "–" : "Loading…"/g)).toHaveLength(2);
  });
  it("the Declared tip does not say \"None is due\" before the week ahead is read", async () => {
    const { dueSentence } = await import("../components/results/v710/tips");
    expect(dueSentence(null, null, null)).not.toMatch(/None/);
    expect(dueSentence(0, null, null)).toMatch(/^None is due/);
  });
  it("the quarter picker says \"–\", not \"Loading…\", once the quarter failed", async () => {
    const { QueryClient, QueryClientProvider } = await import("@tanstack/react-query");
    const { ResultsHead } = await import("../components/results/v710/Top");
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { rerender } = render(<QueryClientProvider client={client}><MemoryRouter><ResultsHead kpi={undefined} onQuarter={() => {}} phone={false} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByRole("combobox", { name: "Quarter" }).textContent).toBe("Loading…");
    rerender(<QueryClientProvider client={client}><MemoryRouter><ResultsHead kpi={undefined} onQuarter={() => {}} phone={false} failed /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByRole("combobox", { name: "Quarter" }).textContent).toBe("–");
  });
});
