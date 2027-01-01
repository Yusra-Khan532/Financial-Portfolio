// @vitest-environment jsdom
// Task #961, fix 15: what shows before the app has loaded is the header, a grey outline and the phone's bottom bar, never the logo on a full screen, and
// nothing holds it there (it was a logo that stayed for 2 seconds: tasks #36 and #553).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { createElement } from "react";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SplashDone, handOverSplash, openEarly } from "./splash";
import { OPEN_SEARCH } from "../components/nav/parts";
import { OPEN_PHONE_MENU } from "../components/header/PhoneMenu";
import { LOCKUP_DARK, LOCKUP_LIGHT } from "../components/brandLogo";
import { TABS } from "../components/header/BottomBar";

const html = readFileSync(resolve(process.cwd(), "index.html"), "utf8");
const themeInit = readFileSync(resolve(process.cwd(), "public/theme-init.js"), "utf8");
const outline = new DOMParser().parseFromString(html, "text/html").getElementById("ll-boot")!;

describe("the page's outline in index.html", () => {
  it("is a header, grey blocks and the bottom bar; no logo animation and nothing in the middle of the screen", () => {
    expect(html).toContain('<div id="root"></div>');                                   // beside the app root: React never replaces it
    expect(outline.querySelector(".ll, .ll-splash, .ll-stack")).toBeNull();
    expect(outline.querySelectorAll(".po > i").length).toBe(6);
    expect([...outline.querySelectorAll(".po-logo img")].map((i) => i.getAttribute("src"))).toEqual([LOCKUP_LIGHT, LOCKUP_DARK]);   // the header's own files
    expect(html).toMatch(/<style id="po-css">[\s\S]*<\/style>[\s\S]*<body>/);           // its rules are in the head: drawn before the site's styles arrive
  });
  it("its bottom bar is the site's: the same tabs, with real links", () => {
    expect([...outline.querySelectorAll(".po-bar a")].map((a) => [a.textContent, a.getAttribute("href")!.replace("%BASE_URL%", "/")])).toEqual(TABS.map((t) => [t.label, t.to]));
    expect(outline.querySelector(".po-bar button")!.textContent).toBe("Menu");
  });
  it("the build asks for the style sheet after the outline, so the outline is drawn first", () => {
    expect(readFileSync(resolve(process.cwd(), "vite.config.ts"), "utf8")).toContain("return sheetsAfterOutline(page);");
  });
});

describe("handing over to the app", () => {
  beforeEach(() => { vi.useFakeTimers(); document.body.innerHTML = '<div id="ll-boot"></div>'; document.documentElement.removeAttribute("data-early"); });
  afterEach(() => { cleanup(); vi.useRealTimers(); });
  it("goes with the app's first drawing: no wait, no fade", () => {
    render(createElement(SplashDone));
    expect(document.getElementById("ll-boot")).toBeNull();
    expect(() => handOverSplash()).not.toThrow();
  });
  it("Search or Menu pressed before the app was here opens once it is, one time", () => {
    const got: string[] = [], s = () => got.push("search"), m = () => got.push("menu");
    addEventListener(OPEN_SEARCH, s); addEventListener(OPEN_PHONE_MENU, m);
    document.body.innerHTML = '<div id="ll-boot"><button data-early="search"><span id="t">Search</span></button></div>';
    new Function("location", "localStorage", "sessionStorage", themeInit)({ pathname: "/markets" }, localStorage, sessionStorage);   // the real script, as the page runs it
    document.getElementById("t")!.click();
    expect(document.documentElement.getAttribute("data-early")).toBe("search");
    render(createElement(SplashDone)); act(() => { vi.advanceTimersByTime(1); });
    expect(got).toEqual(["search"]);
    openEarly(); expect(got).toEqual(["search"]);
    document.documentElement.setAttribute("data-early", "menu"); openEarly(); expect(got).toEqual(["search", "menu"]);
    removeEventListener(OPEN_SEARCH, s); removeEventListener(OPEN_PHONE_MENU, m);
  });
});
