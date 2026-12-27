// @vitest-environment node
// Task #666 (the owner, 27 Dec 2026: the logo everywhere, "but make it more fast"): the page behind the logo is on its way while the logo plays.
import { existsSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { pageFiles, type BuiltFile } from "../landing/r926/files";
import { PAGE_KINDS } from "./pageKinds";

const FE = join(__dirname, "..", ".."), init = readFileSync(join(FE, "public/theme-init.js"), "utf8");
type Win = Window & typeof globalThis;
const { JSDOM } = createRequire(import.meta.url)("jsdom") as { JSDOM: new (html: string, o: object) => { window: Win } };
const LIST = PAGE_KINDS.map(([address, , when], i) => [address, [`/assets/p${i}.js`, `/assets/p${i}.css`], ...(when ? [1] : [])]);
const open = (path: string, list: unknown = LIST) => new JSDOM(`<html><head>${list === null ? "" : `<meta name="page-files" content="${JSON.stringify(list).replace(/"/g, "&quot;")}">`}<script>${init}</script><link rel="modulepreload" href="/assets/main.js"><link rel="preload" as="style" href="/assets/site.css"></head><body></body></html>`,
  { url: `https://finlitventures.com${path}`, runScripts: "dangerously" }).window;
const asked = (w: Win) => [...w.document.querySelectorAll<HTMLLinkElement>('link[href^="/assets/p"]')].map((l) => `${l.rel} ${l.getAttribute("as") ?? (l as { as?: string }).as ?? ""} ${l.getAttribute("href")} ${l.hasAttribute("crossorigin")}`);
const mainIn = (w: Win) => w.document.querySelector('link[href="/assets/main.js"]')!.dispatchEvent(new w.Event("load"));
const sheetIn = (w: Win) => w.document.querySelector('link[as="style"]')!.dispatchEvent(new w.Event("load"));

describe("a page's own files", () => {
  it("are asked for when the site's style sheet is in, not before: from the start they slowed the main script, and the logo stayed for them", () => {
    const w = open("/funds/120586");
    expect(asked(w)).toEqual([]);
    mainIn(w);
    expect(asked(w)).toEqual([]);
    sheetIn(w);
    expect(asked(w)).toEqual(["modulepreload  /assets/p1.js true", "preload style /assets/p1.css true"]);   // as the build's loader asks, so nothing comes twice
    w.document.querySelectorAll('link[as="style"]').forEach((l) => l.dispatchEvent(new w.Event("load")));
    expect(asked(w)).toHaveLength(2);
    w.close();
  });
  it("a company report's, which are large, once all of the site's own files are in, whichever comes last", () => {
    for (const [first, last] of [[sheetIn, mainIn], [mainIn, sheetIn]]) {
      const w = open("/stocks/TCS");
      first(w);
      expect(asked(w)).toEqual([]);
      last(w);
      expect(asked(w)).toEqual(["modulepreload  /assets/p0.js true", "preload style /assets/p0.css true"]);
      w.close();
    }
  });
  it("each kind its own, every other page none", () => {
    const got = (p: string) => { const w = open(p); sheetIn(w); mainIn(w); const a = asked(w); w.close(); return a[0]?.split(" ")[2] ?? null; };
    expect(["/stocks/M%26M", "/funds/120586", "/ipo/2514/", "/glossary/loan-spread", "/learn/sectors/chemicals/paints"].map(got)).toEqual([0, 1, 2, 3, 4].map((i) => `/assets/p${i}.js`));
    for (const p of ["/", "/stocks", "/stocks/TCS/annual-report", "/funds", "/funds/120586/similar", "/ipo/year/2026", "/glossary", "/learn", "/screener", "/login"]) expect([p, got(p)]).toEqual([p, null]);
  });
  it("a page without the list, or with a broken one, opens as before", () => {
    for (const list of [null, "x"]) { const w = open("/stocks/TCS", list); sheetIn(w); expect([asked(w), w.document.documentElement.dataset.theme]).toEqual([[], "light"]); w.close(); }
  });
  it("the files named are in the site, and the build stops when one is not in it", () => {
    for (const [, source] of PAGE_KINDS) expect([source, existsSync(join(FE, "src", source))]).toEqual([source, true]);
    const app = readFileSync(join(FE, "src/App.tsx"), "utf8");
    for (const [, source] of PAGE_KINDS) expect(app).toContain(`import(".${source.replace(/\.tsx$/, "")}")`);   // each a file of its own, loaded by its route
    expect(() => pageFiles({ "a.js": { type: "chunk", fileName: "a.js", isEntry: true } } as Record<string, BuiltFile>, "/stock/StockPage.tsx")).toThrow(/StockPage.*missing/);
  });
});
