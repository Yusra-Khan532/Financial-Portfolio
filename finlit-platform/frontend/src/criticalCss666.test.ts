// S6 (task #666): each page's own first style sheet (scripts/critical-css.mjs). A rule is kept when the page's code can give an element every class
// and id the rule names; the kept rules stay in the sheet's order and the whole sheet follows them (backend finlit/web.py critical_shell), so every
// rule ends up winning where it did. These tests hold the rule-picking to that.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
// @ts-expect-error a build script (plain JavaScript, no types)
import { ENTRY_MODULES, LATER, ROUTES, codeIndex, critical, needs, present } from "../scripts/critical-css.mjs";

const read = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");

describe("which classes and ids a selector needs", () => {
  it("only those that must be on the page: pseudo-classes, pseudo-elements, attribute tests and :not / :is / :where / :has are taken out (that only keeps more)", () => {
    expect(needs(".a .b>.c")).toEqual(["a", "b", "c"]);
    expect(needs(".btn:hover::before")).toEqual(["btn"]);
    expect(needs(':root[data-theme=dark] .lq-p[data-x="1"]')).toEqual(["lq-p"]);
    expect(needs(".lq-t:has(.lq-band) :is(.lq-p,.lq-s).k1:not(.off)")).toEqual(["lq-t", "k1"]);
    expect(needs("#lp-vid .lp-vid-f")).toEqual(["lp-vid", "lp-vid-f"]);
    expect(needs("h2, p")).toEqual([]);
    expect(needs(".w-1\\/2")).toEqual(["w-1/2"]);
  });
});

describe("whether the page's code can give an element a class", () => {
  const ix = codeIndex(`h('<div class="lq-r lq-head">'); el.className = "lq-p k" + i; x = \`ll-\${size}\`; cls = "pre-" + kind; one = "x" + n;`);
  it("a class written out in the code", () => { expect(present("lq-head", ix)).toBe(true); expect(present("lq-tail", ix)).toBe(false); });
  it("a class put together at run time: a numbered one (k + 1), a dashed prefix (ll-lg, pre-anything)", () => {
    expect(present("k1", ix)).toBe(true);
    expect(present("k12", ix)).toBe(true);
    expect(present("ll-lg", ix)).toBe(true);
    expect(present("pre-a-b", ix)).toBe(true);
  });
  it("a one-letter piece covers numbers only", () => { expect(present("x2", ix)).toBe(true); expect(present("xyz", ix)).toBe(false); });
});

describe("the page's sheet", () => {
  const css = "@font-face{font-family:F;src:url(f.woff2)}:root{--a:1}.a{color:red}@media (max-width:760px){.b{color:blue}.a{color:green}}"
    + "@keyframes spin{from{opacity:0}to{opacity:1}}.c:hover{color:pink}h2{margin:0}@media print{.b{display:none}}";
  it("keeps the rules the code can need, in the sheet's order, every @font-face and @keyframes whole, and drops emptied @media", () => {
    const { text, kept, dropped } = critical(css, codeIndex('"a"'));
    expect(text).toBe("@font-face{font-family:F;src:url(f.woff2)}:root{--a:1}.a{color:red}@media (max-width:760px){.a{color:green}}"
      + "@keyframes spin{from{opacity:0}to{opacity:1}}h2{margin:0}");
    expect([kept, dropped]).toEqual([4, 3]);
  });
  it("the whole sheet's rules come after it, so the last rule of the highest weight for any element is the whole sheet's own (as before)", () => {
    // the website's order: the page's sheet, then the whole sheet (backend tests/test_web.py checks the links)
    const page = critical(css, codeIndex('"a" "b"')).text;
    expect(css.includes(".a{color:red}") && page.indexOf(".a{color:red}") < page.indexOf(".a{color:green}")).toBe(true);
  });
});

describe("the pages that have their own sheet", () => {
  it("the landing page only, until another page passes the same check (the company page was measured and left out)", () => {
    expect(ROUTES.map((r: { name: string; path: string }) => [r.name, r.path])).toEqual([["home", "^/$"]]);
    expect(read("scripts/critical-css.mjs")).toMatch(/Measured and left out \(18 Dec 2026\): the company page/);
  });
  it("a module said to be in the entry is imported by the app statically (so its code is in the entry's chunks)", () => {
    const app = read("src/App.tsx");
    expect(ENTRY_MODULES).toEqual(["src/pages/Home.tsx"]);
    expect(app).toMatch(/^import \{ Home \} from "\.\/pages\/Home";$/m);
  });
  it("the build writes it (manifest on, then the script, then the Brotli copies)", () => {
    expect(read("vite.config.ts")).toMatch(/manifest: true/);
    const docker = read("../Dockerfile");
    expect(docker.indexOf("node scripts/critical-css.mjs dist")).toBeGreaterThan(docker.indexOf("vite build"));
    expect(docker.indexOf("node scripts/critical-css.mjs dist")).toBeLessThan(docker.indexOf("node scripts/precompress.mjs dist/assets"));
  });
});

describe("css-later.js: the whole sheet waits for the page, and for something that needs it", () => {
  const FULL = "/assets/frontend-a1.css";
  const run = (readyState = "loading") => {
    const on: Record<string, () => void> = {}, link = { tagName: "LINK", href: "", media: "print", onload: () => undefined as void, getAttribute: () => FULL };
    const timers: [() => void, number][] = [], loc = { pathname: "/" };
    let added: (l: { addedNodes: object[] }[]) => void = () => undefined, fetched: (l: { getEntries: () => { name: string }[] }) => void = () => undefined;
    const history: Record<string, (...a: unknown[]) => unknown> = { pushState: (_s, _t, url) => { loc.pathname = String(url); }, replaceState: () => undefined };
    const window = { MutationObserver: class { constructor(f: typeof added) { added = f; } observe() {} disconnect() {} }, PerformanceObserver: class { constructor(f: typeof fetched) { fetched = f; } observe() {} disconnect() {} } };
    new Function("window", "MutationObserver", "PerformanceObserver", "document", "location", "history", "addEventListener", "setTimeout", LATER(["/assets/index-1.js", "/assets/PageFaqs-2.js", FULL]))(
      window, window.MutationObserver, window.PerformanceObserver, { readyState, head: {}, querySelectorAll: () => [link] }, loc, history, (e: string, f: () => void) => { on[e] = f; }, (f: () => void, ms: number) => { timers.push([f, ms]); });
    const later = (ms: number) => timers.filter((t) => t[1] === ms).forEach((t) => t[0]());
    return { on, link, timers, later, history, add: (href: string) => added([{ addedNodes: [{ tagName: "LINK", href }] }]), file: (name: string) => fetched({ getEntries: () => [{ name }] }) };
  };
  const loaded = () => { const r = run(); r.on.load(); r.later(2500); r.link.onload(); return r; };
  it("is fetched a while after the load, switched off, and stays off while nothing needs it (switching it on froze a phone for the first tap, 22 Dec 2026)", () => {
    const r = run();
    expect([r.link.href, r.timers.map((t) => t[1])]).toEqual(["", [10000]]);   // not beside the main script: that made the home page 0.3 s later than with one sheet
    r.on.load();
    expect(r.link.href).toBe("");   // nor at the load itself: that held up the tour's picture
    r.later(2500); r.link.onload();
    expect([r.link.href, r.link.media]).toEqual([FULL, "print"]);
    expect(Object.keys(r.on)).toEqual(["load"]);   // a tap, a key or a scroll alone does not switch it on
    r.add("https://x.example/assets/PageFaqs-2.js"); r.file("https://x.example/assets/index-1.js"); r.file("https://x.example/landing/tour.mp4"); r.history.replaceState(null, "", "/");
    expect(r.link.media).toBe("print");
    const c = run("complete"); c.later(2500); expect(c.link.href).toBe(FULL);
    const slow = run(); slow.later(10000); expect(slow.link.href).toBe(FULL);   // something keeps the page loading
  });
  it("is switched on when the app asks for a file outside the page's own, or the address changes", () => {
    const a = loaded(); a.add("https://x.example/assets/SearchOverlay-9.css"); expect(a.link.media).toBe("all");
    const b = loaded(); b.file("https://x.example/assets/Assistant-9.js"); expect(b.link.media).toBe("all");
    const c = loaded(); c.history.pushState(null, "", "/plans"); expect(c.link.media).toBe("all");
  });
  it("needed before it is in: fetched at once, switched on when it arrives", () => {
    const r = run(); r.history.pushState(null, "", "/plans");
    expect([r.link.href, r.link.media]).toEqual([FULL, "print"]);
    r.link.onload();
    expect(r.link.media).toBe("all");
  });
});
