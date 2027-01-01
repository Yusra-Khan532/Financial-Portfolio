import { readFileSync } from "node:fs";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { defaultThemeFor, readStoredTheme } from "./theme";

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

  it("ignores invalid stored values", () => {
    localStorage.setItem("finlit-theme", "sepia");
    expect(readStoredTheme()).toBeNull();
  });
});
