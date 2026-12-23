// @vitest-environment jsdom
// S6 (workspace task #666): the landing page's first view on a phone. Measured with scripts/phone-speed.mjs (Pixel 5, CPU 4x slower, 150 ms, 1.6 Mbps)
// on a local production build served like the site (scripts/speed-server.mjs): main content after 3.98 s, 716 KB before; the record is in
// docs/search-growth/PROGRESS.md (S6). These tests keep each part of the change in place.
import { readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { StrictMode, useInsertionEffect, useLayoutEffect } from "react";
import { TOURS, leaveHome, placeTourEarly, tourFor } from "./Home";

const ROOT = resolve(__dirname, "../..");
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");
const PUB = join(ROOT, "public");

afterEach(() => { cleanup(); document.documentElement.classList.remove("lp-vph"); vi.unstubAllGlobals(); });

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
    const markup = read("src/landing/GoLiveMarkup.tsx");
    expect(markup).toContain(`data-dark-poster="${TOURS.light.poster}"`);
    expect(markup).toContain(`data-light-poster="${TOURS.dark.poster}"`);
  });
});

describe("S6 (task #666): on a phone the tour is in place before the first paint", () => {
  const page = () => render(<section className="hh-top"><div><p className="hh-lede">Lede</p><div className="cta-row">Start</div></div><figure id="lp-vid" /></section>);
  const width = (phone: boolean, saveData = false) => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: phone && q === "(max-width:760px)", media: q, addEventListener() {}, removeEventListener() {} }));
    vi.stubGlobal("navigator", { ...navigator, connection: { saveData } });
  };
  it("goes under the start buttons and marks the page lp-vph (which hides the phone's Watch button and its second poster)", () => {
    width(true);
    const { container } = page();
    placeTourEarly();
    expect(container.querySelector(".cta-row")!.nextElementSibling!.id).toBe("lp-vid");
    expect(document.documentElement.classList.contains("lp-vph")).toBe(true);
  });
  it("stays where it is on a wide screen, and with Data Saver on (the Watch button stays, as before)", () => {
    for (const [phone, saveData] of [[false, false], [true, true]] as const) {
      width(phone, saveData);
      const { container } = page();
      placeTourEarly();
      expect(container.querySelector(".cta-row")!.nextElementSibling).toBeNull();
      expect(document.documentElement.classList.contains("lp-vph")).toBe(false);
      cleanup();
    }
  });
  it("theme-init.js marks the landing page lp-vph on a phone before the first paint, unless Data Saver is on", () => {
    expect(read("public/theme-init.js")).toContain('if (matchMedia("(max-width:760px)").matches && !(navigator.connection && navigator.connection.saveData)) root.classList.add("lp-vph");');
  });
});

describe("S6 (task #666): leaving the landing page", () => {
  let seen: string[] = [];
  const Page = () => {   // the effects as in Home.tsx
    useInsertionEffect(() => leaveHome, []);
    useLayoutEffect(() => () => { seen.push(document.querySelector<HTMLElement>(".hh")!.style.display); }, []);
    return <div className="hh">home</div>;
  };
  it("hides it before its class goes, so the phone's Watch button never fetches its picture beside the next page's code", () => {
    seen = [];
    const { rerender, container } = render(<Page />);
    expect(container.querySelector<HTMLElement>(".hh")!.style.display).toBe("");
    rerender(<p>next</p>);
    expect(seen).toEqual(["none"]);
    const home = read("src/pages/Home.tsx");
    expect(home.indexOf("useInsertionEffect(() => leaveHome, []);")).toBeGreaterThan(0);
    expect(home.indexOf("useInsertionEffect(() => leaveHome, []);")).toBeLessThan(home.indexOf("useLayoutEffect(() => { placeTourEarly();"));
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
    expect(home).toContain('import("../landing/golive")');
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
