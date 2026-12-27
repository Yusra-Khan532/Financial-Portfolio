// @vitest-environment jsdom
// Task #666, a trial (NOT IN USE: the owner chose on 27 Dec 2026 to keep the opening logo on the home page, for visitors too).
// The server sends a visitor the home page itself, and the app takes the same elements over: never drawn twice, never a
// logo over it, the reader and what they typed where they were.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { homePiece, placeOnHome, sentHome, takeHome } from "./homePage";
import { LandingMarkup, landingHtml } from "./Landing926";
import { homeOnScreen, noLogoWait, pageLeft } from "../../lib/textFirst";
import { keepServerPage, serverPage } from "../../lib/serverPage";
import { TOURS } from "../../pages/Home";

const FE = join(__dirname, "..", "..", ".."), read = (p: string) => readFileSync(join(FE, p), "utf8");
const init = read("public/theme-init.js"), css = read("src/styles/logo-loader.css");
const { JSDOM } = createRequire(import.meta.url)("jsdom") as { JSDOM: new (html: string, o: object) => { window: Window & typeof globalThis } };
const HTML = '<h1 id="hh-title">Research deeper</h1><video data-dark="/d.mp4" data-dark-poster="/d.webp" poster="/l.webp" src="/l.mp4"></video><input id="lp-co-in"><div class="ma-doors"><a data-start href="/login?mode=signup"><span>Start free</span></a></div>';
const root = document.documentElement;
const sentPage = (mark: string | null) => {
  if (mark) root.setAttribute("data-text-first", mark); else root.removeAttribute("data-text-first");
  document.body.innerHTML = `<div id="root"><main data-seo="1" data-home="1"><div class="hh">${HTML}</div><div class="home-links"></div></main></div>`;
};
afterEach(() => { cleanup(); document.body.innerHTML = ""; root.removeAttribute("data-text-first"); takeHome(); vi.restoreAllMocks(); });

describe("which visit opens on it (public/theme-init.js)", () => {
  const opened = async (address: string, script = init, light = false) => {
    const { window } = new JSDOM(`<html><head><script>${light ? 'localStorage.setItem("finlit-theme","light");' : ""}${script}</script></head><body><div id="root"><main data-home="1"><div class="hh">${HTML}</div></main></div></body></html>`,
      { url: `https://finlitventures.com${address}`, runScripts: "dangerously" });
    await new Promise((r) => setTimeout(r, 20));
    return [window.document.documentElement.getAttribute("data-text-first"), window.document.querySelector("video")!.getAttribute("poster")];
  };
  it("the home page, with any campaign address; its other views and the opening animation keep the logo", async () => {
    for (const a of ["/", "/?utm_source=x", "/#features"]) expect((await opened(a))[0]).toBe("home");
    for (const a of ["/#pricing", "/#begin", "/#compare", "/#business", "/#compare-hub", "/?splash=1"]) expect((await opened(a))[0]).toBe("on");
  });
  it("a visitor who chose the light theme has its tour still at once", async () => {
    expect((await opened("/"))[1]).toBe("/l.webp");
    expect((await opened("/", init, true))[1]).toBe("/d.webp");
  });
  it("the one switch turns it off too, and no glimpse of it shows before the logo", async () => {
    expect((await opened("/", init.replace(/var TEXT_FIRST = .*;/, "var TEXT_FIRST = null;")))[0]).toBe("off");
    expect(css).toContain('html:is([data-text-first="on"], [data-text-first="off"]) #root > main[data-home] { visibility: hidden; }');
    expect(css).toContain('html[data-text-first="home"] #root:has(> main[data-home]) ~ #ll-boot { display: none; }');
  });
});

describe("the headline before the site's serif has come", () => {
  it("stands in the reader's own serif at our font's width, upright and slanted, after our font and before the plain ones", () => {
    const v = read("src/landing/r926/views.css");
    const faces = [...v.matchAll(/@font-face \{ font-family: "(fl-\w+)"; font-style: (\w+); src: (.*?); size-adjust: ([\d.]+)%; \}/g)].map((m) => [m[1], m[2]]);
    expect(faces).toEqual(["fl-georgia", "fl-noto", "fl-times"].flatMap((f) => [[f, "normal"], [f, "italic"]]));
    expect(v).not.toMatch(/@font-face[^}]*url\(/);   // nothing more to fetch
    expect(v).toContain('font-family: "Source Serif 4 Variable", "Source Serif 4", "fl-georgia", "fl-noto", "fl-times", Georgia,');
  });
});

describe("the app takes it over", () => {
  it("the same elements, one h1, what was typed and the cursor kept, the reader where they were", () => {
    sentPage("home");
    expect(takeHome()).toBe(true);
    expect([homeOnScreen(), noLogoWait("/")]).toEqual([true, true]);
    const h1 = document.querySelector("h1")!, box = document.querySelector("input")!, to = vi.fn(); window.scrollTo = to as never;
    box.value = "Infos"; box.focus(); vi.spyOn(window, "scrollY", "get").mockReturnValue(1500);
    const page = render(<LandingMarkup tour={TOURS.dark} />, { container: document.getElementById("root")! }).container;   // as React does: #root is emptied
    expect([page.querySelector("h1") === h1, document.querySelectorAll("h1").length, document.querySelector("main[data-home]")]).toEqual([true, 1, null]);
    expect([page.querySelector("input")!.value, document.activeElement === box]).toEqual(["Infos", true]);
    expect(to).toHaveBeenCalledWith(0, 1500);
    expect([sentHome(), homeOnScreen()]).toEqual([null, false]);
    // the page's own start button is still set, as on a page the app draws
    expect(page.querySelector("[data-start]")!.getAttribute("href")).toBe("/login?mode=signup");
  });
  it("without it the app draws the page itself: another view, the switch off, or a member", () => {
    for (const mark of ["on", "off", null]) { sentPage(mark); expect([takeHome(), placeOnHome(sentHome())]).toEqual([false, null]); }
    root.setAttribute("data-text-first", "home"); document.body.innerHTML = '<div id="root"><main data-seo="1"><h1>Text</h1></main></div>';   // what a member is sent
    expect(takeHome()).toBe(false);
    const page = render(<MemoryRouter><LandingMarkup tour={TOURS.dark} member="Dash" /></MemoryRouter>).container;
    expect(page.querySelectorAll(".hh h1").length).toBe(1);
  });
  it("the page is not copied as a text to keep, and leaving it lets the next page open as always", () => {
    history.replaceState(null, "", "/"); sentPage("home");
    keepServerPage(); expect(serverPage("/")).toBeNull();
    pageLeft(); expect(root.getAttribute("data-text-first")).toBe("on");
  });
});

describe("what the build writes for the server", () => {
  const bundle = { "assets/index.js": { type: "chunk", fileName: "assets/index.js", isEntry: true, imports: [] }, "assets/L.js": { type: "chunk", fileName: "assets/L.js", imports: [], moduleIds: ["/x/landing/r926/Landing926.tsx"], viteMetadata: { importedCss: new Set(["assets/L.css"]) } } };
  it("the landing page in the home page's own theme, and its style sheet; never a piece that is not whole", () => {
    const html = landingHtml(TOURS.dark), p = homePiece(bundle, "/", html);
    expect(p.css).toEqual(["/assets/L.css"]);
    expect([p.html === html, (html.match(/<h1[ >]/g) ?? []).length, html.includes("<main")]).toEqual([true, 1, false]);
    const cfg = read("vite.config.ts");   // the build's own values are the page's
    expect(cfg).toContain("/landing/finlit-tour-light-720p.mp4${MEDIA_V}"); expect(cfg).toContain(`TOUR_POSTER: "${TOURS.dark.poster}"`);
    expect(() => homePiece(bundle, "/", "<p>no heading</p>")).toThrow();
    expect(() => homePiece({ ...bundle, "assets/L.js": { ...bundle["assets/L.js"], viteMetadata: { importedCss: new Set<string>() } } }, "/", html)).toThrow();
  });
});
