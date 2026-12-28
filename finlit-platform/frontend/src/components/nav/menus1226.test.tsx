// @vitest-environment jsdom
// The menus of 26 Dec 2026 (the owner: "remove this yellow glow ... make it more premium", "do not write anything below the tool or header", "why is every
// where diamond?", "are these white enough"): what is new in them and not tested elsewhere: pinned pages, a drawing of its own for every page and plan, the arrow
// to the rest of the side menu, one brightness for every name, and the folded menu that scrolled under a still pointer.
// The bar, the panels and the phone: header/header553.test.tsx. The side menu: nav43.test.tsx. Pages and words: header/menusJson553.test.ts.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ me: { user: null as null | { id: string; email: string; name: string; role: string }, planKey: "free" } }));
vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ ...st.me, isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined, signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../../lib/ui", async (orig) => { const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "basic", setPlan: () => undefined, has: () => false }); return { ...(await orig<typeof import("../../lib/ui")>()), useUI: ui, useUIMaybe: ui }; });
vi.mock("../../lib/planGate", async (orig) => ({ ...(await orig<typeof import("../../lib/planGate")>()), useIsGold: () => st.me.planKey === "gold" }));
vi.mock("../../lib/alerts", async (orig) => ({ ...(await orig<typeof import("../../lib/alerts")>()), useNotices: () => ({ items: [], unread: 0, markRead: () => undefined, clear: () => undefined }), useBrowserNotify: () => undefined }));

import { HEADER_ITEMS } from "../../lib/nav";
import { ALL_PAGES_KEY, RAIL, TIMING } from "../../lib/navMenu";
import { normalisePrefs, prefs } from "../../lib/prefs";
import { AppShell } from "../AppShell";
import { OPEN_PHONE_MENU, PhoneMenu } from "../header/PhoneMenu";
import { SiteHeader } from "../header/SiteHeader";
import { PAGE_ICON, PageIcon, PlanIcon, SECTION_PIC } from "./pageIcons";
import { NavToast } from "./parts";
import { PIN_MAX } from "./Row";

class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;
const css = (f: string) => readFileSync(join(__dirname, "..", "..", "styles", f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const member = () => { st.me = { user: { id: "u1", email: "member@example.com", name: "Member", role: "investor" }, planKey: "gold" }; };
const show = (path = "/dashboard") => render(<MemoryRouter initialEntries={[path]}><SiteHeader /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes><PhoneMenu /><NavToast /></MemoryRouter>);
const openMenu = () => { fireEvent.click(document.querySelector('.flh-mb[data-menu="mine"]')!, { detail: 1 }); return document.querySelector<HTMLElement>('.flh-pnl[data-menu="mine"]')!; };
const names = (el: Element, sel = ".nv-row-t") => [...el.querySelectorAll(sel)].map((e) => e.textContent);

beforeEach(() => { st.me = { user: null, planKey: "free" }; prefs.set({ navPosition: "top", navPins: [] }, true); });
afterEach(() => { cleanup(); vi.useRealTimers(); localStorage.clear(); sessionStorage.clear(); });

describe("pinned pages", () => {
  it("a member pins a page from its row; it stands in its own column in My portfolio, at the top of the side menu and of the phone menu; the toast can undo it", () => {
    member(); show();
    fireEvent.click(document.querySelector('.flh-mb[data-menu="research"]')!, { detail: 1 });
    fireEvent.click(screen.getByRole("button", { name: "Pin Compare companies" }));
    expect(prefs.get().navPins).toEqual(["/compare"]);
    expect(screen.getByRole("status").textContent).toContain("Compare companies is pinned");
    expect(screen.getByRole("button", { name: "Unpin Compare companies" }).getAttribute("aria-pressed")).toBe("true");
    const p = openMenu();
    expect(names(p.querySelector(".flh-col.is-pins")!)).toEqual(["Compare companies"]);
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    expect([...document.querySelectorAll(".flh-pm .is-pins .flh-pmi")].map((e) => e.textContent)).toEqual(["Compare companies"]);
    cleanup(); prefs.set({ navPosition: "side" }, true); localStorage.setItem(ALL_PAGES_KEY, "open"); show();
    expect(names(document.querySelector(".nv-all .nv-pins")!)).toEqual(["Compare companies"]);
  });
  it("Undo takes the pin back", () => {
    member(); show();
    openMenu(); fireEvent.click(screen.getByRole("button", { name: "Pin Watchlists" }));
    fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(prefs.get().navPins).toEqual([]);
  });
  it(`at most ${PIN_MAX}: one more is refused and says why`, () => {
    member(); const pins = HEADER_ITEMS.map((i) => i.to).filter((t) => t !== "/alerts").slice(0, PIN_MAX);
    prefs.set({ navPins: pins }, true); show();
    const p = openMenu(); fireEvent.click(within(p).getByRole("button", { name: "Pin Alerts" }));
    expect(prefs.get().navPins).toEqual(pins);
    expect(screen.getByRole("status").textContent).toBe(`You can pin ${PIN_MAX} pages. Unpin one first.`);
  });
  it("a visitor has no pins and no pin buttons; My portfolio says how to begin", () => {
    prefs.set({ navPins: ["/compare"] }, true); show();
    const p = openMenu();
    expect(p.querySelector(".nv-pin, .is-pins")).toBeNull();
    expect([...p.querySelectorAll(".flh-foot a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Start free", "/login?mode=signup"], ["Sign in", "/login"]]);
  });
  it("only addresses inside the site are kept, once each, eight at most (the server keeps the same rule: backend finlit/auth/routes.py navPins)", () => {
    const raw = ["/compare", "/compare", "https://example.com", "javascript:alert(1)", "/a?b=1", "/Compare", 7, "/learn#economy", ...Array.from({ length: 9 }, (_, n) => `/p${n}`)] as string[];
    expect(normalisePrefs({ navPins: raw }).navPins).toEqual(["/compare", "/learn#economy", "/p0", "/p1", "/p2", "/p3", "/p4", "/p5"]);
    expect(normalisePrefs({}).navPins).toEqual([]);   // prefs saved before the pins
    const py = readFileSync(join(__dirname, "../../../../backend/finlit/auth/routes.py"), "utf8"), ts = readFileSync(join(__dirname, "../../lib/prefs.ts"), "utf8");
    expect(py).toContain('navPins: List[Annotated[str, StringConstraints(pattern=r"^/[a-z0-9/#-]{1,60}$")]] = Field(default_factory=list, max_length=8)');
    expect(ts).toContain("/^\\/[a-z0-9/#-]{1,60}$/.test(x)))].slice(0, 8)");
    for (const it of HEADER_ITEMS) expect(it.to, it.label).toMatch(/^\/[a-z0-9/#-]{1,60}$/);   // so every page of the menus can be pinned
  });
});

describe("one drawing for one thing", () => {
  const pic = (el: React.ReactElement) => { const { container, unmount } = render(el), s = container.querySelector("svg")!.innerHTML; unmount(); return s; };
  it("six plans, six icons; only Platinum is a diamond, only Gold a crown, and Plans itself is neither", () => {
    const plans = ["free", "gold", "platinum", "mfetf", "equity", "combined"].map((k) => pic(<PlanIcon plan={k} />));
    expect(new Set(plans).size).toBe(6);
    expect(plans.filter((s) => s.includes("ix-gem"))).toEqual([plans[2]]);
    expect(plans.filter((s) => s.includes("ix-k"))).toEqual([plans[1]]);
    expect(PAGE_ICON["/plans"]).not.toMatch(/ix-gem|ix-k/);
    expect(plans[3]).toBe(pic(<PageIcon to="/funds" />)); expect(plans[4]).toBe(pic(<PageIcon to="/holdings" />));   // a plan for one need wears the icon of the page it is for
    for (const [k, v] of Object.entries(PAGE_ICON)) expect(v, k).not.toMatch(/ix-gem/);
  });
  it("two pages share a drawing only where they are about the same thing", () => {
    const same = new Map<string, string[]>();
    for (const it of HEADER_ITEMS) same.set(PAGE_ICON[it.to], [...(same.get(PAGE_ICON[it.to]) ?? []), it.to]);
    expect([...same.values()].filter((v) => v.length > 1)).toEqual([["/etf-portfolio", "/etfs"]]);
    expect(new Set(["dash", ...RAIL.map((s) => s.id)].map((id) => SECTION_PIC[id])).size).toBe(RAIL.length + 1);
  });
});

describe("every name is as clear as the next", () => {
  it("no name in the bar, the folded menu or the phone's bar is greyed: the page you are in is told by weight, a line and the menus' green", () => {
    expect(css("flh.css")).toMatch(/\.flh \.flh-mb \{[^}]*color: var\(--ink\);/);
    expect(css("flh.css")).toMatch(/\.flh-bb \.flh-bbt \{[^}]*color: var\(--ink\);/);
    expect(css("nav43.css")).toMatch(/\.nv-ri \{[^}]*color: var\(--ink\);/);
    expect(css("flh.css") + css("nav43.css")).not.toMatch(/\.(?:flh-chev|nv-chev) \{[^}]*opacity/);
  });
  it("text on the menus' own surfaces reads at 4.5:1 or better in both themes (names 14:1 or better)", () => {
    const text = css("flh.css"), tok = (dark: boolean) => { const i = dark ? text.indexOf(':root[data-theme="dark"] :is(.flh, .flh-pm') : text.indexOf(".flh, .flh-pm, .flh-bb, .nv-panel"); return (n: string) => new RegExp(`--${n}: (#[0-9a-fA-F]{6})`).exec(text.slice(i))![1]; };
    const lum = (h: string) => { const c = [1, 3, 5].map((k) => parseInt(h.slice(k, k + 2), 16) / 255).map((v) => (v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)); return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]; };
    const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
    for (const dark of [false, true]) {
      const t = tok(dark);
      for (const on of ["hdr", "panel", "tint"]) {
        expect(ratio(t("ink"), t(on)), `ink on ${on}, dark ${dark}`).toBeGreaterThanOrEqual(on === "hdr" ? 14 : 11);
        for (const c of ["mute", "faint", "pri"]) expect(ratio(t(c), t(on)), `${c} on ${on}, dark ${dark}`).toBeGreaterThanOrEqual(4.5);
      }
      expect(ratio(t("onpri"), t("pri")), `button, dark ${dark}`).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe("the side menu when it is longer than the window", () => {
  const long = () => { for (const [k, v] of [["scrollHeight", 900], ["clientHeight", 500]] as const) vi.spyOn(HTMLElement.prototype, k, "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("nv-scroll") ? v : 0; }); };
  afterEach(() => { vi.restoreAllMocks(); });
  it("an arrow in the foot takes you to the rest and the last name keeps its full colour (a 10 px fade, not 30)", () => {
    prefs.set({ navPosition: "side" }, true); localStorage.setItem(ALL_PAGES_KEY, "open"); long(); show();
    const to = vi.fn(); document.querySelector<HTMLElement>(".nv-all .nv-scroll")!.scrollTo = to as never;
    fireEvent.click(screen.getByRole("button", { name: "Show the rest of the menu" }), { detail: 0 });
    expect(to).toHaveBeenCalledWith(expect.objectContaining({ top: 900 }));
    expect(document.activeElement!.textContent).toBe("Plans & help");   // by keyboard: on to the last name, since the arrow leaves
    expect(css("nav43.css")).toMatch(/\.nv-fade \{[^}]*height: 10px;/);
  });
  it("a menu that fits has no arrow", () => {
    prefs.set({ navPosition: "side" }, true); localStorage.setItem(ALL_PAGES_KEY, "open"); show();
    expect(screen.queryByRole("button", { name: "Show the rest of the menu" })).toBeNull();
  });
  it("the folded menu scrolled under a still pointer: the next small move over the item opens its pages (they never opened)", () => {
    vi.useFakeTimers(); prefs.set({ navPosition: "side" }, true); localStorage.setItem(ALL_PAGES_KEY, "closed"); show();
    const help = screen.getByRole("button", { name: "Plans & help" });
    fireEvent.pointerEnter(help, { pointerType: "mouse" });
    fireEvent.scroll(document.querySelector(".nv-rail .nv-scroll")!);
    act(() => { vi.advanceTimersByTime(1000); });
    expect(screen.queryByRole("group", { name: "Plans & help" })).toBeNull();
    fireEvent.pointerMove(help, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(TIMING.openSide); });
    expect(screen.getByRole("group", { name: "Plans & help" })).toBeTruthy();
  });
});
