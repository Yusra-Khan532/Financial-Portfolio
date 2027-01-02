// @vitest-environment jsdom
// Task #310 part E (the 22 Nov pack, 05-phone.md): the phone rules, locked in. Under 860px, the width at which the left menu becomes a sheet:
// - the header holds the logo, search, Ask FinLit AI, notifications and the account (44px each); the Dashboard button, the theme switch and the
//   system controls are not in it (theme and system controls are in the Menu sheet);
// - what stays on screen is the header, the bottom bar (Dashboard, Research, Search, Screener, Menu) and a section bar; the floating Menu button and
//   the report's edge tab are gone; toasts sit above the bar and close after 6 seconds;
// - task #553 (developer files of 6 Dec 2026, HEADER-SPEC "Phone") replaces the header, the bar and the sheet's theme and system rows: at 760px and
//   narrower the one header's 56px bar, its bottom bar (Home · Research · Markets · Portfolio · Menu) and the full-screen phone menu (components/header);
// - tap targets are 44px; body text is 14px;
// - long pages open on tap: the company report's sections, the dashboard's steps after the second, Sector Pulse's sections after the second and
//   the funds table's notes are closed rows on a phone, remembered for the session; the funds list shows 5 schemes, then Show all.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const ui = { theme: "light" as "light" | "dark", toggleTheme: vi.fn() };
let admin = false;
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ui }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ user: { email: "a@b.c" }, isAdmin: admin, ready: true, planKey: "gold", signOut: async () => undefined }) }));
vi.mock("../components/SystemControl", () => ({ SystemControl: () => <button type="button" aria-label="System controls">s</button> }));
vi.mock("../components/PageFeedback", () => ({ HelpActions: () => null }));

import { PhoneFold, PHONE_Q, PHONE_ROWS, foldAnchor, revealFold } from "../components/PhoneFold";
import { OPEN_PHONE_MENU, PhoneMenu } from "../components/header/PhoneMenu";
import { TOAST_MS } from "../components/Notifications";
import { NAV } from "../lib/sectionNav";
import { foldText } from "../stock/StockPage";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const strip = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const files = (dir: string, ext: RegExp): string[] => readdirSync(dir).flatMap((f) => { const p = join(dir, f); return statSync(p).isDirectory() ? files(p, ext) : ext.test(f) && !/\.test\./.test(f) ? [p] : []; });
/** The body of the one `@media (max-width: 860px)` block of a sheet. */
const phoneBlock = (css: string) => { const at = css.indexOf("@media (max-width: 860px) {"); expect(at, "an @media (max-width: 860px) block").toBeGreaterThan(-1); let d = 0, i = css.indexOf("{", at); const s = i; for (; i < css.length; i++) { if (css[i] === "{") d++; else if (css[i] === "}" && --d === 0) break; } return css.slice(s, i); };
const phone = strip(read("styles/phone310.css")), block = phoneBlock(phone);

let phoneWide = true;
beforeEach(() => {
  phoneWide = true;
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: q === PHONE_Q ? phoneWide : false, media: q, addEventListener: () => {}, removeEventListener: () => {} }));
  sessionStorage.clear();
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); admin = false; ui.theme = "light"; });

describe("one phone width: 860px", () => {
  it("the phone layer is one sheet loaded after the shared pieces, and the bar height is a token", () => {
    const main = read("main.tsx");
    const at = (s: string) => main.indexOf(s);
    expect(at('import "./styles/phone310.css"')).toBeGreaterThan(at('import "./styles/ui.css"'));
    expect(at('import "./styles/phone310.css"')).toBeLessThan(at('import "./styles/overlay.css"'));
    expect(read("styles/ui-tokens.css")).toMatch(/--ui-bar-h: 56px;/);
  });
  it("task #553: the left menu becomes a sheet at 860px; the phone header and bottom bar come at 760px (HEADER-SPEC), with the desktop header and its menu button between", () => {
    expect(strip(read("styles/luxe.css"))).not.toMatch(/\.mtabs|\.mt-i|\.top \.burger|\.av-btn/);
    expect(strip(read("styles/adminView.css"))).not.toMatch(/\.avw[^-]/);   // the header's View select is gone (the account and phone menus have the switch)
    expect(strip(read("styles/ai-top.css"))).not.toMatch(/\.ai-top\b/);
    const flh = strip(read("styles/flh.css"));
    expect(flh).toMatch(/\.flh-bb \{ display: none; \}\n@media \(max-width: 760px\) \{/);
    expect(read("components/header/shared.tsx")).toContain('PHONE_Q = "(max-width: 760px)"');
    expect(read("components/AppShell.tsx")).toContain('DESKTOP_Q = "(min-width: 861px)"');
  });
});

describe("fixes 1 and 2: the header (task #553: the one header's phone bar)", () => {
  it("on a phone: the logo, Word of the Day, AI, search and Start free (or the bell); no theme switch, no system controls, no account, no burger", () => {
    const header = read("components/header/SiteHeader.tsx");
    const phoneBar = header.slice(header.indexOf("{phone ? <div className=\"flh-bar\">"), header.indexOf("</div> : <div className=\"flh-bar\">"));
    // 26 Dec 2026: the small buttons stand in one tray; a visitor's Start free is beside it, a member's bell inside it
    expect(phoneBar).toMatch(/<Logo phone \/>\s*<div className="flh-tray">\s*<WordOfDayButton phone \/>\s*<AskAI phone member=\{member\} \/>/);
    expect(phoneBar).toMatch(/\{member && <NotificationBell \/>\}\s*<\/div>\s*\{!member && startFree\}/);
    expect(phoneBar).not.toMatch(/ThemeTile|AccountMenu|SystemControl|Burger/);
    const flh = strip(read("styles/flh.css"));
    expect(flh).toMatch(/\.flh \.flh-tile \{[^}]*width: 40px; height: 40px;/);
    expect(flh).toMatch(/\.flh\.is-phone \.flh-bar \{ height: 56px;/);
    expect(block).not.toMatch(/\.top\b|\.av-btn|\.burger|\.wod-top/);   // the old header's phone rules are gone
    expect(strip(read("styles/word-of-day.css"))).not.toMatch(/\.wod-top\b(?!ic)|\.top \.wod/);
    expect(read("components/WordOfDay.tsx")).not.toContain('matchMedia("(max-width: 860px)").matches');   // no fit logic: the tile always fits
  });
  it("the theme switch and the system controls are in the phone menu (task #553: it replaces the Menu sheet and SheetTools)", () => {
    expect(read("components/header/PhoneMenu.tsx")).toContain('role="switch" aria-checked={dark} onClick={toggleTheme}');
    expect(phone).not.toMatch(/\.mtabs|\.sheet-tools/);
  });
  it("the phone menu: Dark theme as a switch for everyone, System controls for an admin only", () => {
    const open = () => { render(<MemoryRouter><PhoneMenu /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); }); };
    open();
    const t = screen.getByRole("switch", { name: /Dark theme/ });
    expect(t.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(t);
    expect(ui.toggleTheme).toHaveBeenCalledTimes(1);
    expect(screen.queryByText("System controls")).toBeNull();
    expect(screen.queryByRole("button", { name: "System controls" })).toBeNull();
    cleanup(); admin = true; ui.theme = "dark";
    open();
    expect(screen.getByRole("switch", { name: /Dark theme/ }).getAttribute("aria-checked")).toBe("true");
    expect(screen.getByRole("button", { name: "System controls" })).toBeTruthy();
  });
});

describe("fix 3: what stays on screen", () => {
  it("task #553: the bottom bar is the one header's (Home · Research · Markets · Portfolio · Menu, locked in by header/header553.test.tsx); the bar never covers the end of a page", () => {
    const layout = read("components/Layout.tsx");
    expect(layout).not.toMatch(/<nav className="mtabs"|<MobileTabs|<MobileMenu/);
    expect(layout).toMatch(/<BottomBar \/>\s*<PhoneMenu \/>/);
    const flh = strip(read("styles/flh.css"));
    expect(flh).toMatch(/\.flh-bb \{ display: grid; grid-template-columns: repeat\(5, minmax\(0, 1fr\)\); position: fixed; left: 0; right: 0; bottom: 0;/);
    expect(flh).toMatch(/html:has\(\.flh-bb\) body \{ padding-bottom: calc\(57px \+ env\(safe-area-inset-bottom, 0px\)\)/);
    expect(block).toMatch(/main \{ padding-bottom: 16px; \}/);
  });
  it("nothing else floats: no floating Menu button anywhere, and no earnings-alert edge tab (task #542: the card opens from Show details only)", () => {
    for (const p of files(SRC, /\.(css|tsx?)$/)) expect(readFileSync(p, "utf8"), p).not.toMatch(/shell-fab|plf-edge/);
  });
  it("toasts sit above the bottom bar and close after 6 seconds", () => {
    expect(TOAST_MS).toBe(6000);
    expect(read("components/Notifications.tsx")).toContain("setShown((s) => s.filter((x) => x.id !== n.id)), TOAST_MS)");
    expect(block).toMatch(/:root:root :is\(\.toast, \.prep-toast, \.cpf-toast\) \{ bottom: calc\(var\(--ui-bar-h\) \+ 12px/);
    expect(block).toMatch(/:root:root \.alx-toasts \{ bottom: calc\(var\(--ui-bar-h\) \+ 12px/);
  });
});

describe("fixes 4 and 5: 44px taps, 14px body", () => {
  it("the older buttons grow to 44px, and the small i buttons get a 44px tap area without growing", () => {
    expect(block).toMatch(/:root \.btn \{ min-height: var\(--ui-ctl-h\); \}/);
    expect(block).toMatch(/:root \.info::after \{ inset: -13px; \}/);                  // task #660 (SW-32): 18px + 2 x 13px = 44px
    expect(block).toMatch(/:root \.sp-i::after \{ content: ""; position: absolute; inset: -13px; \}/);   // task #660 (SW-32): the 18px i + 2 x 13px = 44px
    expect(block).toMatch(/body \{ font-size: var\(--fs-14\); \}/);
    expect(block).toMatch(/:root \.icon-btn \{ width: var\(--ui-ctl-h\); height: var\(--ui-ctl-h\); \}/);
    expect(block).toMatch(/:root div:has\(> table\.rp-counts\) \{ max-width: 100%; overflow-x: auto;/);   // a table scrolls in its box, not the page
    expect(strip(read("styles/ui.css"))).toMatch(/@media \(max-width: 860px\) \{\s*\.ui-btn, \.ui-btn--sm, \.ui-tab, \.ui-input \{ min-height: var\(--ui-ctl-h\); \}/);
  });
});

describe("fix 6: long pages open on tap", () => {
  const Two = () => <><PhoneFold page="t" id="a" title="Alpha" line="The first one"><p id="in-a">A body</p></PhoneFold><PhoneFold page="t" id="b" title="Beta" line="The second one"><p>B body</p></PhoneFold></>;
  it("on a phone a section is a closed row with its name and one line; a tap opens it; opening one does not close another; remembered for the session", () => {
    render(<Two />);
    const a = screen.getByRole("button", { name: /Alpha/ }), b = screen.getByRole("button", { name: /Beta/ });
    expect(a.textContent).toContain("The first one");
    expect(a.getAttribute("aria-expanded")).toBe("false");
    expect((document.getElementById(a.getAttribute("aria-controls")!) as HTMLElement).hidden).toBe(true);
    fireEvent.click(a); fireEvent.click(b);
    expect(a.getAttribute("aria-expanded")).toBe("true");
    expect(b.getAttribute("aria-expanded")).toBe("true");
    expect(JSON.parse(sessionStorage.getItem("finlit:fold:t")!)).toEqual(["a", "b"]);
    cleanup();
    render(<Two />);
    expect(screen.getByRole("button", { name: /Alpha/ }).getAttribute("aria-expanded")).toBe("true");
  });
  it("a jump to something inside a closed section opens it, and a section bar reads a closed section by its row", () => {
    render(<Two />);
    const inside = document.getElementById("in-a")!;
    expect(foldAnchor(inside)?.classList.contains("pfold-row")).toBe(true);
    act(() => revealFold(inside));
    expect(screen.getByRole("button", { name: /Alpha/ }).getAttribute("aria-expanded")).toBe("true");
    expect(foldAnchor(inside)).toBe(inside);
  });
  it("from 861px up nothing changes: no row, no wrapper", () => {
    phoneWide = false;
    const { container } = render(<Two />);
    expect(container.querySelector(".pfold, .pfold-row")).toBeNull();
    expect(container.innerHTML).toBe('<p id="in-a">A body</p><p>B body</p>');
  });
  it("the company report: every section under the header card and the Prism card is folded on a phone, each named from the section bar", () => {
    const page = read("stock/StockPage.tsx");
    const ids = [...page.matchAll(/<PhoneFold page="stock" \{\.\.\.foldOf\("([a-z-]+)"\)\}>/g)].map((m) => m[1]);
    expect(ids).toEqual(["business", "notes", "price", "quarter", "financials", "trends", "forecast", "segments", "ratios", "dividends", "ownership", "peers", "sector", "macro", "news", "community"]);   // developer file 41: the funnel order (task #532 undid dev-44 R3)
    expect(page.indexOf("<Hero ")).toBeLessThan(page.indexOf('<PhoneFold page="stock"'));   // the header card and the Prism card stay open
    for (const id of ids) { const [t, line] = foldText(id); expect(t.length, id).toBeGreaterThan(2); expect(line.length, id).toBeGreaterThan(10); }
    expect(foldText("price")).toEqual([NAV.find((n) => n[0] === "price")![1], NAV.find((n) => n[0] === "price")![3]]);
    expect(page).toContain("if (t && tries === 0) revealFold(t);");
  });
  it("the dashboard's steps after the second, Sector Pulse's sections after the second, and the funds table's notes start closed on a phone", () => {
    // task #616 (dashboard pack 00, 8 Dec 2026): the dashboard's sections are drawn open on a phone too, as in the pack's phone picture; the sticky section bar
    // ("All sections" or one numbered section alone) keeps the page short instead of folded rows
    const dash = read("pages/Dashboard.tsx");
    expect(dash).not.toContain("<PhoneFold");
    expect(dash).toContain("<SectionBar list={rowsFd} onJump={jump}");   // task #748: a pill jumps to its section; All sections opens the jump list
    // task #448 (01 §1) replaces Sector Pulse's phone folds: the step bar shows one section at a time; in All sections every section after the first folds
    // behind the site's fold row (PhoneFold), its line cut at 90 characters
    const sp = read("pages/SectorPulse.tsx"), steps = read("components/sectors/pack/Steps.tsx");
    expect(sp).toContain("<Steps page=\"sp\"");
    expect(sp.indexOf('key: "today"')).toBeLessThan(sp.indexOf('key: "all"'));
    expect(steps).toMatch(/i === 0 \? s\.content : <PhoneFold page=\{`steps-\$\{page\}-\$\{view\}`\}/);
    expect(steps).toContain("s.line.length > 90 ? s.line.slice(0, 89)");
    expect(read("pages/Funds.tsx")).toMatch(/<details className="mf-howto">\s*<summary>/);   // task #376: closed on every width, at the top of the page
    for (const f of ["components/StepsBar.tsx", "components/sectors/pack/Guide.tsx"]) expect(read(f), f).toMatch(/revealAndScroll\(/);
  });
  it("the funds list shows its first 5 schemes on a phone, then Show all", () => {
    expect(PHONE_ROWS).toBe(5);
    const t = read("mf/FundTable.tsx");
    expect(t).toContain("const cut = phone && !all && rows.length > PHONE_ROWS;");
    expect(t).toContain("{shown.map((r) => (");
    expect(t).toMatch(/\{cut && <button type="button" className="ui-btn ui-btn--secondary mf-showall" onClick=\{\(\) => setAll\(true\)\}>Show all \{rows\.length\} schemes<\/button>\}/);
  });
});
