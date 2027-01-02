// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { defaultThemeFor, readStoredTheme, tellPhone } from "./theme";

describe("theme foundation", () => {
  beforeEach(() => {
    let value: string | null = null;
    vi.stubGlobal("localStorage", {
      getItem: () => value,
      setItem: (_key: string, next: string) => { value = next; },
      clear: () => { value = null; },
    });
  });

  it("reads a valid saved preference; it comes before the page's own default (lib/ui.tsx)", () => {
    localStorage.setItem("finlit-theme", "dark");
    expect(readStoredTheme()).toBe("dark");
  });

  it("without a saved choice: the light theme, whatever the device prefers; the landing page is dark (task #926)", () => {
    expect(readStoredTheme()).toBeNull();
    expect(defaultThemeFor("/")).toBe("dark");
    for (const p of ["/plans", "/login", "/stocks/RELIANCE", "/blog"]) expect(defaultThemeFor(p), p).toBe("light");
  });

  it("task #660 (P1): a first visit on a phone in dark mode opens FinLit's dark theme, the same in both places; the light theme tells the phone to leave it alone", async () => {
    vi.resetModules();
    const { DARK_PHONE, defaultThemeFor: first } = await import("./theme");
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q === DARK_PHONE }));
    expect(first("/stocks/RELIANCE")).toBe("dark");
    vi.stubGlobal("matchMedia", undefined);
    const init = readFileSync("public/theme-init.js", "utf8");
    expect(init).toContain(DARK_PHONE);
    expect(readFileSync("index.html", "utf8")).toContain('<meta name="color-scheme" content="light only">');
    for (const f of ["src/styles/finlit.css", "src/styles/design-system.css"]) expect(readFileSync(f, "utf8"), f).not.toMatch(/color-scheme: light;/);
  });

  it("task #660 (P1): the phone's address bar takes the page's colour in each theme, at the first paint and when the theme is changed", () => {
    const html = readFileSync("index.html", "utf8"), init = readFileSync("public/theme-init.js", "utf8");
    const bg = (file: string) => readFileSync(file, "utf8").match(/--bg: (#[0-9A-F]{6});/)![1], light = bg("src/styles/luxe.css"), dark = bg("src/styles/site-green.css");
    expect(html.match(/<meta name="theme-color"[^>]*>/g)).toEqual([`<meta name="theme-color" content="${light}">`]);   // one, for every phone
    expect(init).toContain(`t === "dark" ? "${dark}" : "${light}"`);
    const made = ["theme-color", "color-scheme"].map((name) => { const m = document.createElement("meta"); m.name = name; document.head.appendChild(m); return m; });
    const read = () => made.map((m) => m.getAttribute("content"));
    tellPhone("dark", dark); expect(read()).toEqual([dark, "dark"]);
    tellPhone("light", light); expect(read()).toEqual([light, "light only"]);
    tellPhone("dark", ""); expect(read()).toEqual([light, "dark"]);   // no styles yet: the colour it has stays
    made.forEach((m) => m.remove());
  });

  it("ignores invalid stored values", () => {
    localStorage.setItem("finlit-theme", "sepia");
    expect(readStoredTheme()).toBeNull();
  });
});
