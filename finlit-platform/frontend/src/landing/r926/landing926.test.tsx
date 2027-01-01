// @vitest-environment jsdom
// Task #926: the redesigned landing page, its Compare page and its plans view. The checklist, point by point with what proves it, is
// docs/tasks/926-checklist.md; the look (every width from 320 to 2560 px, dark and light) was compared with the approved page in a browser.
import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter, useNavigate } from "react-router";
import postcss, { type AtRule, type Rule } from "postcss";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
vi.mock("../../lib/auth", async (orig) => { const auth = () => ({ user: null, plan: "basic", planKey: "free", seesAll: false, isAdmin: false }); return { ...(await orig<typeof import("../../lib/auth")>()), useAuth: auth, useAuthMaybe: auth }; });
import { LandingMarkup, landingHtml } from "./Landing926";
import { articleHtml, type Article } from "./behaviour";
import { MEASURED, TOKENS, withFigures } from "./figures";
import { viewOf } from "./views";
import { initGoLive } from "../golive";
import { PLANS, TOOL_COUNT } from "../goliveData";
import { startParts } from "../__fixtures__/parts926";
import { defaultThemeFor } from "../../lib/theme";
import { UIProvider, useUI } from "../../lib/ui";
import { LandingFootLinks, PhoneFootLinks } from "../../components/mobile/MobileApp";

const FE = join(__dirname, "../../..");
const read = (p: string) => readFileSync(join(FE, p), "utf8");
const TOUR = { src: "/landing/finlit-tour-light-720p.mp4", poster: "/landing/finlit-tour-light-poster.webp" };
const PAGE = read("src/landing/r926/page.html"), CONTACT = read("src/landing/r926/contact.html"), ARTICLES = read("src/landing/r926/articles.json");
const articles = JSON.parse(withFigures(ARTICLES)) as Record<string, Article>;
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [], sectors: [], sec: [], mc: [] }), quote: async () => null };
let reduced = false;

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: reduced && /reduce/.test(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  HTMLMediaElement.prototype.load = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  Element.prototype.scrollIntoView = function () {};
});
const stops: (() => void)[] = [];
afterEach(() => { act(() => { stops.splice(0).forEach((f) => f()); }); cleanup(); document.body.innerHTML = ""; localStorage.clear(); reduced = false; });

async function page(o: Parameters<typeof startParts>[0] = {}) {
  const { container } = render(<main><LandingMarkup tour={TOUR} /></main>);
  document.body.insertAdjacentHTML("beforeend", '<footer><details class="fx-dd"><summary>Disclaimer</summary></details></footer>');
  const parts = await startParts({ articles, contactHtml: CONTACT, ...o });
  stops.push(() => parts.stop());
  return { container, parts };
}
const tick = (ms = 60) => act(async () => { await new Promise((r) => setTimeout(r, ms)); });
/** every rule of a sheet with the selectors it has, those inside keyframes left out */
function rulesOf(file: string) {
  const out: Rule[] = [];
  postcss.parse(read(file)).walkRules((r) => { if (!/keyframes$/.test((r.parent as AtRule).name ?? "")) out.push(r); });
  return out;
}

describe("#926: taken over from the approved page as it is", () => {
  it("the four generated files are what the pack gives (node scripts/port-landing-926.mjs writes them)", () => {
    expect(() => execFileSync(process.execPath, ["scripts/port-landing-926.mjs", "--check"], { cwd: FE, stdio: "pipe" })).not.toThrow();
  });
  it("task #930: the score is Prism Fundamental and its fourth part the Safety index; Risk stays the Mutual Fund Score's own part; nothing says that weights are shown", () => {
    const words = PAGE.replace(/<[^>]*>/g, "\n");
    expect(PAGE).not.toMatch(/Prism score(?!s)/);
    expect(PAGE).not.toMatch(/Prism Fundamental 58[^"]*\bRisk\b/);
    expect(words).toMatch(/\nPrism Fundamental\n/);
    expect(words.match(/\nSafety index ?\n/g)).toHaveLength(3);
    expect(words.match(/\nRisk\n/g)).toHaveLength(2);   // the Mutual Fund Score's tile and its row
    for (const t of [words, PAGE.match(/data-tip="[^"]*"/g)!.join("\n"), ARTICLES]) expect(t).not.toMatch(/\bweights?\b[^\n]*\bshown\b|\bshows?\b[^\n]*\bweights?\b/i);
  });
  it("no competitor and no AI chatbot is named, on the page, in the articles or in the form", () => {
    for (const t of [PAGE, CONTACT, ARTICLES]) expect(t).not.toMatch(/\b(chatgpt|openai|claude|anthropic|gemini|copilot|perplexity|grok|deepseek|screener\.in|tickertape|trendlyne|moneycontrol|zerodha|groww|upstox|morningstar|multibagg)\b/i);
  });
  it("every picture and drawing is hidden from a screen reader or says what it is", () => {
    const { container } = render(<LandingMarkup tour={TOUR} />);
    const silent = [...container.querySelectorAll("svg, img")].filter((e) => !e.closest('[aria-hidden="true"]') && !e.hasAttribute("alt") && !e.getAttribute("aria-label") && !e.getAttribute("aria-labelledby") && !e.querySelector("title"));
    expect(silent.map((e) => e.outerHTML.slice(0, 120))).toEqual([]);
  });
  it("no element id is used twice, and every label, tab and description points at a real one", () => {
    const { container } = render(<LandingMarkup tour={TOUR} />);
    const ids = [...container.querySelectorAll("[id]")].map((e) => e.id);
    expect(ids.filter((x, i) => ids.indexOf(x) !== i)).toEqual([]);
    const all = new Set([...ids, "ch-dlg-t"]), lost: string[] = [];   // (ch-dlg-t: the open article's title)
    for (const a of ["aria-labelledby", "aria-describedby", "aria-controls", "for"]) for (const e of container.querySelectorAll(`[${a}]`)) for (const id of e.getAttribute(a)!.split(/\s+/)) if (!all.has(id)) lost.push(`${a}=${id}`);
    expect(lost).toEqual([]);
  });
});

describe("#926: it cannot reach another page", () => {
  it("every rule of its two sheets works only under <html class=\"lp926\">", () => {
    for (const f of ["src/landing/r926/landing.css", "src/landing/r926/views.css"]) {
      const free = rulesOf(f).flatMap((r) => r.selectors).filter((s) => !/\.lp926\b/.test(s.split(/[\s>+~]/)[0]) && !/^(html|:root)[^ ]*\.lp926/.test(s) && !/^:where\(html\.lp926/.test(s));
      expect(free, f).toEqual([]);
    }
  });
  it("its animations have names of their own", () => {
    const names = (css: string) => [...css.matchAll(/@keyframes\s+([\w-]+)/g)].map((m) => m[1]);
    const own = names(read("src/landing/r926/landing.css") + read("src/landing/r926/views.css"));
    expect(own.length).toBeGreaterThan(20);
    expect(own.filter((n) => !/^l926-/.test(n))).toEqual([]);
  });
  it("only the landing page loads it, as a file of its own", () => {
    const users: string[] = [];
    const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const n = e.name, p = join(d, n); if (e.isDirectory()) walk(p); else if (/\.tsx?$/.test(n) && !/\.test\./.test(n) && /(from|import\(?)\s*"[^"]*\/Landing926"/.test(readFileSync(p, "utf8"))) users.push(n); } };
    walk(join(FE, "src"));
    expect(users).toEqual(["early.ts"]);   // S6 (task #666): the one place that fetches it, for pages/Home.tsx and the first draw (main.tsx)
    expect(read("src/landing/r926/early.ts")).toContain('=> import("./Landing926")');
    expect(read("src/landing/r926/early.ts")).not.toMatch(/^import(?! type)/m);
    expect(read("src/pages/Home.tsx")).toContain("lazy(loadLanding)");
  });
  it("leaving takes everything away: dialogs, classes, listeners, and the drawn parts", async () => {
    const before = document.body.children.length;
    const { container, parts } = await page();
    const html = document.documentElement.className;
    expect(document.querySelector(".fx-csm")).not.toBeNull();
    act(() => { parts.stop(); });
    expect(document.querySelector(".fx-csm")).toBeNull();
    expect(container.querySelectorAll(".rd-kdot, .rd-dsc")).toHaveLength(0);
    expect(document.documentElement.className).toBe(html);
    expect(document.body.children.length).toBeLessThanOrEqual(before + 2);   // the test's own page and footer
    fireEvent.click(container.querySelector("#letsStart")!);
    expect(container.querySelector("#startModal")!.classList.contains("open")).toBe(false);
  });
  it("the header's Pricing button and the footer's own links show on the landing page only", () => {
    expect(read("src/components/header/SiteHeader.tsx")).toMatch(/\{pathname === "\/" && <Link to="\/#pricing" className="flh-btn flh-in fx-prbtn"/);
    const links = (el: React.ReactElement) => { const { container } = render(<MemoryRouter>{el}</MemoryRouter>); return [...container.querySelectorAll("a")].map((a) => a.getAttribute("href")); };
    expect(links(<LandingFootLinks />)).toEqual(["/#pricing", "/#business", "/#compare-hub"]);
    expect(links(<PhoneFootLinks />)).toContain("/plans");
    expect(links(<PhoneFootLinks />).some((h) => h!.includes("#"))).toBe(false);
  });
});

describe("#926: figures are the site's own, never the sample's", () => {
  it("the phone header is drawn closer together below 346 px, so nothing moves sideways from 320 px", () => {
    expect(read("src/landing/r926/views.css")).toMatch(/@media \(max-width: 345px\) \{\s*html\.lp926 body \.top\.flh\.is-phone > \.flh-bar \{ padding-inline: 4px; column-gap: 2px; \}/);
  });
  it("every {{TOKEN}} has a value, and an unknown one is an error, not a blank", () => {
    expect(landingHtml(TOUR)).not.toMatch(/\{\{|undefined|NaN/);
    expect(withFigures(ARTICLES)).not.toMatch(/\{\{/);
    expect(() => withFigures("{{NOPE}}")).toThrow(/NOPE/);
  });
  it("tools, areas and funds are counted; the two measured figures are floors", () => {
    expect(TOKENS.TOOLS).toBe(String(TOOL_COUNT));
    expect(TOKENS.FREE_TOOLS).toBe(String(PLANS.cnt[0]));
    expect([TOKENS.FUNDS, TOKENS.FUNDS_SCORED]).toEqual(["8,300+", "1,200+"]);
    expect(TOKENS.DOCS).toBe("11,800+");
    expect([MEASURED.documents, MEASURED.functions]).toEqual([11_800, 50]);
    const all = landingHtml(TOUR) + withFigures(ARTICLES);
    expect(all).not.toMatch(/8,500\+|60,000\+|44 (deterministic |data )?functions|19 of 45|\b45 tools/);   // the sample's out of date figures
  });
  it("the gap between the two groups of plans stays where the site puts it for six plans (the pack's own place is for four)", () => {
    expect(read("src/landing/r926/landing.css")).not.toMatch(/\.lq-gut[^{]*\{[^}]*left:/);
  });
  it("the plans view keeps all six plans and has the card for firms (the founder, 25 Dec 2026)", () => {
    Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: 1440 });
    const { container } = render(<main><LandingMarkup tour={TOUR} /></main>);
    act(() => { stops.push(initGoLive({ redesign: true, ...noop })); });
    expect([...container.querySelectorAll(".lq-head .lq-p b")].map((b) => b.textContent)).toEqual(["Free", "Gold", "Platinum", "Mutual Fund + ETF", "Equity Portfolio", "Combined"]);
    expect(container.querySelector("#business")!.textContent).toContain("Custom pricing");
    expect(container.querySelector("#business")!.textContent).toContain("is not registered with SEBI or AMFI");
  });
});

describe("#926: the three views and their addresses", () => {
  it("/#pricing (and its parts), /#compare-hub, and everything else the landing page", () => {
    expect(viewOf("")).toEqual({ view: "home", id: "" });
    expect(viewOf("#home")).toEqual({ view: "home", id: "" });
    expect(viewOf("#mf-score")).toEqual({ view: "home", id: "mf-score" });
    expect(viewOf("#pricing")).toEqual({ view: "pricing", id: "" });
    for (const id of ["begin", "compare", "business"]) expect(viewOf("#" + id)).toEqual({ view: "pricing", id });
    expect(viewOf("#compare-hub")).toEqual({ view: "cmp", id: "" });
    expect(viewOf("#%E0%A4%A")).toEqual({ view: "home", id: "%E0%A4%A" });   // a broken address
  });
  it("the Compare page and the plans view show their own title, also when the visit starts on them (the server's title is the landing page's)", () => {
    expect(read("src/landing/r926/Landing926.tsx")).toMatch(/useDocTitle\(TITLES\[view\], ABOUT\);[\s\S]{0,260}if \(view !== "home"\) document\.title = `\$\{TITLES\[view\]\} · FinLit`/);
  });
  it("dark is the default there only, and a saved choice always wins; the first paint follows the same rule", () => {
    expect([defaultThemeFor("/"), defaultThemeFor("/plans"), defaultThemeFor("/login")]).toEqual(["dark", "light", "light"]);
    expect(read("public/theme-init.js")).toContain('t = location.pathname === "/" || night ? "dark" : "light";');   // night: a phone in dark mode (task #660, P1)
    let ui!: ReturnType<typeof useUI>, go!: ReturnType<typeof useNavigate>;
    const Probe = () => { ui = useUI(); go = useNavigate(); return null; };
    render(<MemoryRouter initialEntries={["/"]}><UIProvider><Probe /></UIProvider></MemoryRouter>);
    const now = () => document.documentElement.dataset.theme;
    expect(now()).toBe("dark");
    act(() => { void go("/plans"); });
    expect(now()).toBe("light");
    act(() => { ui.toggleTheme(); });   // the visitor chooses dark on another page
    expect([now(), localStorage.getItem("finlit-theme")]).toEqual(["dark", "dark"]);
    act(() => { ui.toggleTheme(); });
    act(() => { void go("/"); });
    expect(now()).toBe("light");   // and light stays light on the landing page
  });
});

describe("#926: a member's page", () => {
  it("the start button and the first door go to the dashboard, with the name; a visitor's go to sign-up", () => {
    const { container, rerender } = render(<LandingMarkup tour={TOUR} member="Dash" />);
    const start = () => { const a = container.querySelector("[data-start]")!; return [a.getAttribute("href"), a.firstElementChild!.textContent]; };
    expect(start()).toEqual(["/dashboard", "Go to dashboard"]);
    expect(container.querySelector(".ma-doors")!.firstElementChild!.textContent).toBe("Continue to your dashboardWelcome back, Dash: your stocks, alerts and portfolio");
    expect(container.querySelector('a[href="/login?mode=signup"]')).toBeNull();
    rerender(<LandingMarkup tour={TOUR} member={null} />);   // signed out on the page
    expect(start()).toEqual(["/login?mode=signup", "Start free"]);
    expect(container.querySelector(".ma-door--me")).toBeNull();
    expect(container.querySelectorAll('a[href="/login?mode=signup"]').length).toBeGreaterThan(1);
  });
  it("a name is written as text, never as page code", () => {
    const { container } = render(<LandingMarkup tour={TOUR} member={'<img src="x">'} />);
    expect(container.querySelector(".ma-door--me img")).toBeNull();
    expect(container.querySelector(".ma-door--me small")!.textContent).toContain('<img src="x">');
  });
});

describe("#926: the score switch, the Compare articles and the forms", () => {
  it("the switch changes the panel by click and by the arrow keys", async () => {
    const { container } = await page();
    const [a, b] = [...container.querySelectorAll<HTMLElement>('.l9-sx-tabs [role="tab"]')];
    const state = () => [a, b].map((t) => [t.getAttribute("aria-selected"), t.tabIndex, document.getElementById(t.getAttribute("aria-controls")!)!.hidden]);
    fireEvent.click(b);
    expect(state()).toEqual([["false", -1, true], ["true", 0, false]]);
    fireEvent.keyDown(b, { key: "ArrowRight" });
    expect(state()).toEqual([["true", 0, false], ["false", -1, true]]);
    expect(document.activeElement).toBe(a);
  });
  it("each of the 20 cards has its article, in four groups of 6, 4, 6 and 4", () => {
    const { container } = render(<LandingMarkup tour={TOUR} />);
    const cards = [...container.querySelectorAll<HTMLElement>("#cmphub [data-cmp]")].map((c) => c.dataset.cmp!);
    expect(new Set(cards).size).toBe(20);
    expect(Object.keys(articles).sort()).toEqual([...new Set(cards)].sort());
    for (const [k, d] of Object.entries(articles)) {
      const t = document.createElement("div"); t.innerHTML = articleHtml(d);
      expect(t.querySelector("#ch-dlg-t")!.textContent, k).toBe(d.title);
      expect(t.querySelectorAll('[role="row"]').length, k).toBe(d.rows.length + 1);
      for (const r of d.rows) expect(r.length, k).toBe(d.cols.length + 1);
      expect(t.textContent, k).toContain("Information only · Not investment advice.");
    }
  });
  it("an article opens as a dialog: the focus goes in, Escape and a click outside close it, and the focus returns to the card", async () => {
    const { container } = await page();
    const card = container.querySelector<HTMLElement>("#cmphub [data-cmp]")!, dlg = container.querySelector<HTMLElement>("#ch-dlg")!;
    const box = dlg.querySelector('[role="dialog"]') ?? dlg;
    expect([box.getAttribute("role"), box.getAttribute("aria-modal")]).toEqual(["dialog", "true"]);
    for (const close of [() => fireEvent.keyDown(document.activeElement!, { key: "Escape" }), () => fireEvent.click(dlg.querySelector("div[data-chx]")!), () => fireEvent.click(dlg.querySelector(".ch-dx")!)]) {
      card.focus();
      fireEvent.click(card);
      await tick();
      expect(dlg.hidden).toBe(false);
      expect(document.activeElement).toBe(dlg.querySelector(".ch-dx"));
      close();
      expect(dlg.hidden).toBe(true);
      expect(document.activeElement).toBe(card);
    }
  });
  it("the contact form says what is missing, sends to the team, and keeps what was typed when it could not be sent", async () => {
    const send = vi.fn().mockRejectedValueOnce(new Error("offline")).mockResolvedValue({});
    const { container } = await page({ sendContact: send });
    fireEvent.click(container.querySelector("[data-cs]") ?? document.querySelector("[data-cs]")!);
    const form = document.querySelector<HTMLFormElement>(".fx-csm-f")!, err = document.querySelector<HTMLElement>(".fx-csm-err")!;
    fireEvent.submit(form);
    expect(send).not.toHaveBeenCalled();
    expect(err.hidden).toBe(false);
    for (const x of form.querySelectorAll<HTMLInputElement>("[required]")) x.value = x.type === "email" ? "asha@example.com" : x.tagName === "SELECT" ? (x as unknown as HTMLSelectElement).options[1].value : "Asha Rao";
    fireEvent.submit(form); await tick(10);
    expect(err.textContent).toMatch(/could not be sent/);
    expect(form.querySelector<HTMLInputElement>("[name=name]")!.value).toBe("Asha Rao");
    fireEvent.submit(form); await tick(10);
    expect(send).toHaveBeenLastCalledWith(expect.objectContaining({ name: "Asha Rao", email: "asha@example.com", subject: "FinLit for teams" }));
    expect(document.querySelector<HTMLElement>(".fx-csm-ok")!.hidden).toBe(false);
    expect(document.querySelector("[data-fn]")!.textContent).toBe("Asha");
  });
  it("Let’s start opens three ways to start, all real pages", async () => {
    const { container } = await page();
    fireEvent.click(container.querySelector("#letsStart")!); await tick();
    const m = container.querySelector("#startModal")!;
    expect(m.classList.contains("open")).toBe(true);
    expect(m.contains(document.activeElement)).toBe(true);
    expect([...m.querySelectorAll("a[href]")].map((a) => a.getAttribute("href")!).every((h) => h.startsWith("/"))).toBe(true);
  });
});

describe("#926: one disclaimer, and a tag on every product picture", () => {
  it("each picture has its tag; a tag opens the footer's disclaimer and moves the focus there", async () => {
    const { container } = await page();
    const tags = [...container.querySelectorAll<HTMLElement>(".rd-dsc")];
    expect(tags.length).toBeGreaterThanOrEqual(6);
    for (const id of ["#lp-vid", "#problem", "#prism", "#mf-score", "#watch"]) expect(container.querySelector(`${id} .rd-dsc, ${id} + .rd-dsc`) ?? container.querySelector(id)!.parentElement!.querySelector(".rd-dsc"), id).not.toBeNull();
    const d = document.querySelector<HTMLDetailsElement>("footer details.fx-dd")!;
    expect(d.open).toBe(false);
    fireEvent.click(tags[0]);
    expect(d.open).toBe(true);
    expect(d.classList.contains("rd-flash")).toBe(true);
    await tick(750);
    expect(document.activeElement).toBe(d.querySelector("summary"));
  });
});

describe("#926: movement", () => {
  const css = read("src/landing/r926/landing.css");
  it("every loop stops with reduced motion", () => {
    let still = "";
    postcss.parse(css + read("src/landing/r926/views.css")).walkAtRules("media", (a) => { if (/prefers-reduced-motion:\s*reduce/.test(a.params)) still += a.toString(); });
    expect(still).toMatch(/animation:\s*none\s*!important|animation-(name|duration)/);
  });
  it("the ring's five parts keep their timing in the built page (the minifier made \"none\" of an animation without a name)", () => {
    expect(css).not.toMatch(/animation: 6s linear infinite/);
    expect(css).toMatch(/animation-duration: 6s;\s*animation-timing-function: linear;\s*animation-iteration-count: infinite;/);
  });
  it("golive.js's two \"show more\" buttons carry the mark the generated sheet styles them by", () => {
    expect(css).toContain('[data-rg~="g37"][data-rg]');
    expect(read("src/landing/golive.js")).toContain("b.setAttribute('data-rg','g37')");
  });
  it("those two buttons look like the site's outlined ones on either card, not the browser's grey the pack had recorded (the founder, 26 Dec 2026)", () => {
    const views = read("src/landing/r926/views.css");
    expect(views).toMatch(/html\.lp926\[data-theme\] body main \.hpz \.nx-more \{ color: var\(--l926-more\) !important; background: transparent !important; border-color: var\(--l926-more-line\) !important; \}/);
    // the card wears the other theme's look: dark words on the dark page's light card, light words on the light page's dark card
    expect(views).toMatch(/\[data-theme="dark"\] \.nx-more \{\s*--l926-more: #1C1A15;/);
    expect(views).toMatch(/\[data-theme="light"\] \.nx-more \{\s*--l926-more: #F8F7F3;/);
  });
  it("no mask fades the edges of the problem graphic", () => {
    const masks: string[] = [];
    for (const f of ["src/landing/r926/landing.css", "src/landing/r926/views.css"]) for (const r of rulesOf(f)) if (/#problem|\.l9-(vh|rr|wall)|\.rr-mv|\.rc-mv/.test(r.selector)) r.walkDecls(/^(-webkit-)?mask(-image)?$/, (d) => { if (d.value !== "none") masks.push(`${r.selector} { ${d.value} }`); });
    expect(masks).toEqual([]);
  });
});
