// @vitest-environment jsdom
// Task #660 (15-1, Stress Lab): when a page's own file does not load, the page says so and reloads once; it never shows "Something went wrong".
import { Suspense, lazy } from "react";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { installResilience } from "./resilience";
import { ErrorBoundary } from "../components/ErrorBoundary";

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const store = () => { const m = new Map<string, string>(); return { getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v) }; };

/** What Vite 8's preload helper does around every dynamic import (node_modules/vite/dist/node/chunks/node.js, `handlePreloadError`). */
const vitePreload = <T,>(baseModule: () => Promise<T>) => baseModule().catch((err) => {
  const e = new Event("vite:preloadError", { cancelable: true }) as Event & { payload?: unknown };
  e.payload = err; window.dispatchEvent(e);
  if (!e.defaultPrevented) throw err;
}) as Promise<T>;

describe("a page file that does not load", () => {
  it("fails with the real reason (it used to resolve to undefined) and reloads the tab once", async () => {
    const reload = vi.fn(); vi.stubGlobal("location", { ...location, pathname: "/x", search: "", hash: "", replace: reload }); vi.stubGlobal("sessionStorage", store());
    installResilience();
    const failed = new TypeError("Failed to fetch dynamically imported module: https://x/assets/StressLab-1.js");
    await expect(vitePreload(() => Promise.reject(failed))).rejects.toBe(failed);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it("shows “This page did not finish loading” with Reload, never “Something went wrong”", async () => {
    vi.stubGlobal("sessionStorage", store()); vi.stubGlobal("location", { ...location, pathname: "/x", search: "", hash: "", reload: vi.fn(), replace: vi.fn() });
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Page = lazy(() => Promise.reject(new TypeError("Failed to fetch dynamically imported module: https://x/assets/StressLab-1.js")));
    render(<ErrorBoundary><Suspense fallback={null}><Page /></Suspense></ErrorBoundary>);
    expect(await screen.findByRole("heading", { name: "This page did not finish loading" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toMatch(/connection may have dropped, or the site was just updated/);
    expect(screen.getByRole("button", { name: "Reload" })).toBeTruthy();
    expect(screen.queryByText(/Something went wrong/)).toBeNull();
  });

  it("a real error in a page's code still says “Something went wrong on this page”", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Boom = () => { throw new Error("Cannot read properties of undefined (reading 'map')"); };
    render(<ErrorBoundary><Boom /></ErrorBoundary>);
    expect(screen.getByRole("heading", { name: "Something went wrong on this page" })).toBeTruthy();
  });
});
