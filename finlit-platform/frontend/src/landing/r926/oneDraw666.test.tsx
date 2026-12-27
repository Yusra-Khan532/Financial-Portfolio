// @vitest-environment jsdom
// S6 (task #666, 26 Dec 2026): the landing page is drawn once. Before, its shared piece (goliveData) was asked for one round trip late, and the app drew
// a loading screen first and then the page.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { landingFiles, type BuiltFile } from "./files";

afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("the files asked for in the page head", () => {
  const chunk = (fileName: string, x: Partial<BuiltFile> = {}): [string, BuiltFile] => [fileName, { type: "chunk", fileName, ...x }];
  const css = (...f: string[]) => ({ importedCss: new Set(f) });
  const built = Object.fromEntries([
    chunk("index.js", { isEntry: true, imports: ["main.js"] }), chunk("main.js", { imports: ["lib.js"], viteMetadata: css("main.css") }), chunk("lib.js"),
    chunk("page.js", { moduleIds: ["/x/src/landing/r926/Landing926.tsx"], imports: ["main.js", "data.js"], viteMetadata: css("page.css") }),
    chunk("data.js", { imports: ["deep.js", "lib.js"] }), chunk("deep.js", { imports: ["data.js"] }), chunk("other.js"),
  ]);
  it("are the page's script, every shared piece the HTML does not ask for already, and its style sheet", () => {
    expect(landingFiles(built)).toEqual(["page.js", "data.js", "deep.js", "page.css"]);
  });
  it("a build without the page stops", () => {
    expect(() => landingFiles(Object.fromEntries([chunk("index.js", { isEntry: true })]))).toThrow(/missing/);
  });
});

describe("the first draw", () => {
  const home = async () => {
    vi.stubGlobal("matchMedia", (media: string) => ({ media, matches: false, addEventListener() {}, removeEventListener() {} }));
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    const early = await import("./early"), { Home } = await import("../../pages/Home");
    return { early, page: <QueryClientProvider client={new QueryClient()}><MemoryRouter><Home /></MemoryRouter></QueryClientProvider> };
  };
  it("shows the loading screen, then the page, when its file is not here yet (as before; first, so nothing has fetched it)", async () => {
    const { page } = await home();
    const { container } = render(page);
    expect(container.querySelector(".hh h1")).toBeNull();
    await waitFor(() => expect(container.querySelector(".hh h1")).not.toBeNull(), { timeout: 4000 });
  });
  it("shows the whole page at once when its file is here", async () => {
    const { early, page } = await home();
    await early.landingReady();
    const { container } = render(page);   // no waiting: the first draw itself
    expect(container.querySelector(".hh h1")).not.toBeNull();
    expect(container.textContent).not.toContain("Loading the page");
  });
  it("never waits for ever: a file that fails or hangs still lets the app draw", async () => {
    const { landingReady, LANDING_WAIT_MS } = await import("./early");
    await landingReady(() => Promise.reject(new Error("offline")));
    vi.useFakeTimers();
    const done = vi.fn();
    void landingReady(() => new Promise(() => {})).then(done);
    await vi.advanceTimersByTimeAsync(LANDING_WAIT_MS - 1);
    expect(done).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(done).toHaveBeenCalledOnce();
  });
  it("only the landing page waits", () => {
    expect(readFileSync(resolve(__dirname, "../../main.tsx"), "utf8")).toContain("if (onLanding()) void (home ? landingReady(undefined, 60_000) : landingReady()).then(draw); else draw();");
  });
});
