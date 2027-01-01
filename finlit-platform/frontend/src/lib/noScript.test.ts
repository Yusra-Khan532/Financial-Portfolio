// @vitest-environment node
// 26 Dec 2026 (task #666): with scripts off, the opening logo covered every page for ever, and under it the server's text was black on black. Some
// crawlers and link readers draw pages that way.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

type Dom = { window: Window & typeof globalThis };
const { JSDOM } = createRequire(import.meta.url)("jsdom") as { JSDOM: new (html: string, o?: object) => Dom };
const FE = join(__dirname, "..", "..");
const html = readFileSync(join(FE, "index.html"), "utf8").replace('<div id="root"></div>', '<div id="root"><main data-seo="1"><h1>TCS</h1></main></div>');
const open = (scripts: boolean) => {
  const { window } = new JSDOM(html, scripts ? { runScripts: "dangerously" } : {});   // no address: it loads no file, so only the page's own words count
  return { logo: window.getComputedStyle(window.document.getElementById("ll-boot")!).display, theme: window.document.documentElement.dataset.theme };
};

describe("a page opened without scripts", () => {
  it("shows the server's text: the page's outline is not drawn over it", () => {
    expect(open(false).logo).toBe("none");
  });
  it("has a theme, so the text has its colours", () => {
    expect(open(false).theme).toBe("light");
    expect(readFileSync(join(FE, "src/styles/finlit.css"), "utf8")).toMatch(/data-theme="light"/);
  });
  it("the site's security policy lets that rule through (styles in the page, never scripts)", () => {
    const csp = readFileSync(join(FE, "../backend/finlit/web.py"), "utf8");
    expect(csp).toContain("style-src 'self' 'unsafe-inline';");
    expect(html).toMatch(/<noscript><style>[^<]*<\/style><\/noscript>/);
  });
});

describe("a page opened with scripts", () => {
  it("still opens with the page's outline, and theme-init.js still sets the theme on every load", () => {
    expect(open(true).logo).not.toBe("none");
    expect(readFileSync(join(FE, "public/theme-init.js"), "utf8")).toMatch(/^ {2}root\.setAttribute\("data-theme", t\);/m);   // no condition before it
    expect(html.indexOf("theme-init.js\"></script>")).toBeLessThan(html.indexOf("<body>"));   // before anything is painted
  });
});
