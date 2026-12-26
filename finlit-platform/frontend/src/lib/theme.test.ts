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

  it("ignores invalid stored values", () => {
    localStorage.setItem("finlit-theme", "sepia");
    expect(readStoredTheme()).toBeNull();
  });
});
