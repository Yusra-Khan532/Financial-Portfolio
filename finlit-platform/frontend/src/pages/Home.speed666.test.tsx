// @vitest-environment jsdom
// S6 (workspace task #666): the landing page's first view on a phone. Measured with scripts/phone-speed.mjs (Pixel 5, CPU 4x slower, 150 ms, 1.6 Mbps)
// on a local production build served like the site (scripts/speed-server.mjs): main content after 3.98 s, 716 KB before; the record is in
// docs/search-growth/PROGRESS.md (S6). These tests keep each part of the change in place.
import { readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { StrictMode, useInsertionEffect, useLayoutEffect } from "react";
import { TOURS, leaveHome, tourFor } from "./Home";

const ROOT = resolve(__dirname, "../..");
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");
const PUB = join(ROOT, "public");

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("S6 (task #666): the tour's poster", () => {
  it("is the recording's webp still, the dark recording on the light page and the light one on the dark (the pack's rule)", () => {
    expect(tourFor("light")).toEqual({ src: "/landing/finlit-tour-dark-720p.mp4?v=849c", poster: "/landing/finlit-tour-dark-poster.webp" });
    expect(tourFor(undefined)).toBe(TOURS.light);
    expect(tourFor("dark")).toEqual({ src: "/landing/finlit-tour-light-720p.mp4?v=849c", poster: "/landing/finlit-tour-light-poster.webp" });
    for (const t of Object.values(TOURS)) {
      const size = statSync(join(PUB, t.poster)).size;
      expect(size).toBeGreaterThan(20_000);   // a real picture
      expect(size).toBeLessThan(40_000);      // half the jpg (65 KB) it replaces
    }
  });
  it("is asked for in the page head on the landing page only, the same file the tour shows for that theme", () => {
    const init = read("public/theme-init.js");
    expect(init).toContain('if (location.pathname === "/")');
    expect(init).toContain('pl.href = "/landing/finlit-tour-" + (t === "dark" ? "light" : "dark") + "-poster.webp";');
    expect(init).toContain('pl.setAttribute("fetchpriority", "high")');
    for (const theme of ["light", "dark"] as const) expect(tourFor(theme).poster).toBe(`/landing/finlit-tour-${theme === "dark" ? "light" : "dark"}-poster.webp`);
  });
  it("is the same file when the theme is switched on the page (golive.js tourTheme reads the markup's data attributes)", () => {
    const markup = read("src/landing/r926/page.html");
    expect(markup).toContain(`data-dark-poster="${TOURS.light.poster}"`);
    expect(markup).toContain(`data-light-poster="${TOURS.dark.poster}"`);
  });
});

describe("S6 (task #666): on a phone the tour is in place before the first paint", () => {
  // task #926: the page itself has the tour where it belongs at every width, so no script moves it and no second poster is ever drawn
  it("the tour is in the page's own markup once, after the start buttons", () => {
    const markup = read("src/landing/r926/page.html");
    expect(markup.match(/id="lp-vid"/g)).toHaveLength(1);
    expect(markup.indexOf('id="lp-vid"')).toBeGreaterThan(markup.indexOf('class="cta-row"'));
  });
});

describe("S6 (task #666): leaving the landing page", () => {
  let seen: string[] = [];
  const Page = () => {   // the effects as in Home.tsx
    useInsertionEffect(() => leaveHome, []);
    useLayoutEffect(() => () => { seen.push(document.querySelector<HTMLElement>(".hh")!.style.display); }, []);
    return <div className="hh">home</div>;
  };
  it("hides it before its class goes, so nothing of it is drawn or fetched beside the next page's code", () => {
    seen = [];
    const { rerender, container } = render(<Page />);
    expect(container.querySelector<HTMLElement>(".hh")!.style.display).toBe("");
    rerender(<p>next</p>);
    expect(seen).toEqual(["none"]);
    const home = read("src/pages/Home.tsx");
    expect(home.indexOf("useInsertionEffect(() => leaveHome, []);")).toBeGreaterThan(0);
  });
  it("shows when it is opened again, and when React runs its effects twice", () => {
    const { rerender, container } = render(<StrictMode><Page /></StrictMode>);
    expect(container.querySelector<HTMLElement>(".hh")!.style.display).toBe("");
    rerender(<StrictMode><p>next</p></StrictMode>);
    rerender(<StrictMode><Page /></StrictMode>);
    expect(container.querySelector<HTMLElement>(".hh")!.style.display).toBe("");
  });
});

describe("S6 (task #666): what the first download leaves out", () => {
  it("the landing page's interactive script loads after the first paint, not with the page", () => {
    const home = read("src/pages/Home.tsx");
    expect(home).not.toMatch(/import \{[^}]*initGoLive[^}]*\} from "..\/landing\/golive"/);
    expect(read("src/landing/r926/Landing926.tsx")).toContain('import("../golive")');
    expect(home).toContain("lazy(loadLanding)");
    expect(read("src/landing/r926/early.ts")).toContain('import("./Landing926").then(');   // task #926: the page is a file of its own, asked for in the page head
  });
  it("the layout's questions box is loaded on its own (the site's question sets are about 24 KB compressed)", () => {
    const layout = read("src/components/Layout.tsx");
    expect(layout).toContain('const PageFaqs = lazy(() => import("./PageFaqs").then((m) => ({ default: m.PageFaqs })));');
    expect(layout).not.toMatch(/import \{ PageFaqs \} from "\.\/PageFaqs"/);
  });
  it("the page note reads AMFI's risk line without the whole fund library", () => {
    expect(read("src/lib/pageDisclaimer.ts")).not.toMatch(/from "\.\/mf"/);
    expect(read("src/lib/amfiRisk.ts")).toContain('export const AMFI_RISK_LINE = "Mutual fund investments are subject to market risks; read all scheme-related documents carefully.";');
  });
  it("the server build writes a Brotli copy of each script and style sheet", () => {
    expect(read("scripts/precompress.mjs")).toContain("BROTLI_PARAM_QUALITY]: 11");
    expect(read("../Dockerfile")).toContain("node scripts/precompress.mjs dist/assets");
  });
});
