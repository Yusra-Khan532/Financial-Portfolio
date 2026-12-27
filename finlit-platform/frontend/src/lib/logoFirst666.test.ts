// @vitest-environment node
// Task #666 (the owner, 27 Dec 2026: "keep logo everywhere ... but make it more fast"): the opening logo no longer waits for the site's style sheet. How it
// looks, moves and how long it plays stays one file and one script (styles/logo-loader.css, lib/splash.tsx).
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { logoBackground, logoFirst, squeeze } from "./logoFirst";

const FE = join(__dirname, "..", ".."), read = (p: string) => readFileSync(join(FE, p), "utf8");
const css = read("src/styles/logo-loader.css"), init = read("public/theme-init.js");
const SHEET = '<link rel="stylesheet" crossorigin href="/assets/x.css">';
const built = read("index.html").replace(/<link rel="stylesheet"[^>]*>/, SHEET), bg = logoBackground(read("src/styles/luxe.css"), read("src/styles/site-green.css")), page = logoFirst(built, css, bg);
type Win = Window & typeof globalThis;
const { JSDOM } = createRequire(import.meta.url)("jsdom") as { JSDOM: new (html: string, o: object) => { window: Win } };
const open = (html: string, before = "") => new JSDOM(html.replace(/<script src="[^"]*theme-init\.js"><\/script>/, `<script>${before}${init}</script>`).replace('<div id="root"></div>', '<div id="root"><main data-seo="1"><h1>TCS</h1></main></div>'),
  { url: "https://finlitventures.com/stocks/TCS", runScripts: "dangerously" }).window;
const shown = (w: Win, id: string) => w.getComputedStyle(w.document.getElementById(id)!).display;

describe("the page the build writes", () => {
  it("has the logo's whole style inside, and asks for the style sheet in the head without waiting for it", () => {
    const [head, body] = page.split("</head>");
    expect(head).toContain('<link rel="preload" as="style" crossorigin href="/assets/x.css">');
    expect(head.replace(/<noscript>.*?<\/noscript>/gs, "")).not.toContain('rel="stylesheet"');
    expect(body.indexOf('<div id="ll-boot">')).toBeLessThan(body.indexOf('<div id="root">'));          // painted before the page behind it is read
    expect(body.indexOf(SHEET)).toBeGreaterThan(body.indexOf('<div id="root">'));
    expect(body.split(SHEET).length).toBe(2);
    const style = /<style>(\..*?)<\/style>/s.exec(head)![1];
    for (const rule of squeeze(css).split("}").filter((r) => r && !r.includes("background:var(--bg)"))) expect(style).toContain(rule + "}");   // the same rules, all of them
  });
  it("has the page's own background under the logo, in both themes and in a member's palette", () => {
    expect(page).toContain(`.ll-splash{position:fixed;inset:0;z-index:100000;display:grid;place-items:center;background:var(--bg,${bg.light})}html[data-theme="dark"] .ll-splash{background:var(--bg,${bg.dark})}`);
  });
  it("without scripts the style sheet holds the first paint as always, and there is no logo", () => {
    expect(page.split("</head>")[0]).toContain(`<noscript>${SHEET}</noscript>`);
    expect(page).toMatch(/<noscript><style>#ll-boot \{ display: none; \}<\/style><\/noscript>/);
  });
  it("stops the build when the page is not as it knows it, so the logo is never lost quietly", () => {
    expect(() => logoFirst(built.replace(SHEET, ""), css, bg)).toThrow();
    expect(() => logoFirst(built.replace(SHEET, SHEET + SHEET), css, bg)).toThrow();
    expect(() => logoBackground("", "")).toThrow();
    expect(() => logoFirst(built.replace('id="ll-boot"', 'id="other"'), css, bg)).toThrow();
  });
});

describe("the page behind the logo", () => {
  it("is not laid out before the style sheet is here; the style sheet shows it", () => {
    const w = open(page);
    expect([shown(w, "ll-boot"), shown(w, "root")]).toEqual(["block", "none"]);
    const s = w.document.createElement("style"); s.textContent = /html\[data-sheet-wait\] #root \{ display: block; \}/.exec(read("src/styles/finlit.css"))![0]; w.document.body.append(s);
    expect(shown(w, "root")).toBe("block");
    w.close();
  });
  it("a session that has seen the logo has none again, and never sees the page without its style", () => {
    const w = open(page, 'sessionStorage.setItem("finlit-splash","1");');
    expect([shown(w, "ll-boot"), shown(w, "root")]).toEqual(["none", "none"]);
    w.close();
  });
  it("is hidden by nothing in the page itself: without scripts, and with the style sheet refused as well, the text shows", () => {
    const still = new JSDOM(page.replace('<div id="root"></div>', '<div id="root"><main data-seo="1"><h1>TCS</h1></main></div>'), { url: "https://finlitventures.com/stocks/TCS" }).window;   // runs no script, fetches no sheet
    expect([shown(still, "root"), shown(still, "ll-boot")]).toEqual(["block", "none"]);
    still.close();
    const hides = [...page.matchAll(/([^{}]*#root[^{}]*)\{([^}]*(?:display:none|visibility:hidden|opacity:0)[^}]*)\}/g)].map((m) => m[1]);
    expect(hides).toEqual(["html[data-sheet-wait] #root"]);
    expect(page.replace(/<style>[\s\S]*?<\/style>/g, "")).not.toContain("data-sheet-wait");              // and no attribute in the page asks for it
    expect(init.match(/setAttribute\("data-sheet-wait"/g)).toHaveLength(1);
  });
  it("a style sheet that never comes holds it back 10 s at most", () => {
    const w = open(page, "var later = []; window.setTimeout = function (f, ms) { later.push([f, ms]); };") as Win & { later: [() => void, number][] };
    const [f, ms] = w.later.find(([, t]) => t === 10000)!;
    expect([shown(w, "root"), ms]).toEqual(["none", 10000]); f(); expect(shown(w, "root")).toBe("block");
    w.close();
  });
  it("a style sheet that cannot be fetched does not hide the page", () => {
    const w = open(page), link = w.document.querySelector('body link[rel="stylesheet"]')!;
    link.dispatchEvent(new w.Event("error"));
    expect(shown(w, "root")).toBe("block");
    w.close();
  });
  it("lies under the logo, and cannot push it off the middle of a phone", () => {
    expect(css).toContain("#ll-boot { position: relative; z-index: 2; }");
    expect(read("src/styles/luxe.css")).toContain("#root, body > div { position: relative; z-index: 1; }");
    expect(css).toContain("#root > main[data-seo] { overflow-x: auto; }");
  });
});
