// The owner, 1 Jan 2027: the gold line under "My portfolio" in the header, and the same mark at other places, is taken away. A chosen menu name or tab is
// marked by a fill, never by a coloured line along its lower edge. This reads every sheet, so the line cannot come back on a new page.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const sheets = (readdirSync(SRC, { recursive: true }) as string[]).filter((f) => f.endsWith(".css")).map((f) => f.replace(/\\/g, "/"));
const CHOSEN = /\.(on|is-on|active|is-active|cur|is-cur|current|is-here|sel)(?![\w-])|aria-(current|selected|pressed)=/;
const LINE = /inset 0 -[1-9][\d.]*(px)? 0|border-bottom(-color|-width)?\s*:(?!\s*(0|none|transparent))/;
// not a tab or a menu name: rows and headings of tables and lists, the small arrow that points from a chosen card to its panel, and the sheets of old pages whose tab already has a fill
const NOT_A_TAB = [/\b(tr|tbody|td|th)\b/, /^\.(ptk-vc|eqx-tile|mi7-tile)\.on::after$/, /^\.d715 \.d7-[tgm]c\.on::after$/, /^\.lq-g\.on>\.lq-gh$/, /^\.mhbar\.on$/, /^\.sb-c\.on$/,
  /^#pf-layer\) \.pn \.sc\.on$/,   // the approved pack's own sheet, kept as it came: portfolio-pages-site.css switches it off (tested below)
  /^(\.olv )?\.ol-tabs button\.on$/, /^\.mp-cat-tabs button\.on$/];   // the last two are not on any page now

const found = (css: string) => [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{};]+)\{([^{}]*)\}/g)]
  .flatMap(([, sel, body]) => (LINE.test(body) ? sel.split(",").map((s) => s.trim().replace(/\s+/g, " ")).filter((s) => CHOSEN.test(s) && !NOT_A_TAB.some((r) => r.test(s))) : []));

describe("a chosen menu name or tab has a fill, not a line under it", () => {
  it("the check finds the old mark", () => {
    expect(found(".flh .flh-mb.is-here { box-shadow: inset 0 -2px 0 var(--dot); } .x.on { border-bottom-color: var(--gold); } .y.on { border-bottom: 0; }")).toEqual([".flh .flh-mb.is-here", ".x.on"]);
  });
  it("no sheet of the site draws one", () => {
    expect(sheets.length).toBeGreaterThan(100);
    expect(sheets.flatMap((f) => found(readFileSync(join(SRC, f), "utf8")).map((s) => `${f}: ${s}`))).toEqual([]);
  });
  it("the portfolio pages switch off the lines the approved preview draws on a chosen card and tab", () => {
    const css = readFileSync(join(SRC, "portfolioPages/portfolio-pages-site.css"), "utf8"), PF = ":is(#content.pf-pages, #pf-layer) ";
    for (const r of ['.pn .sc.on { box-shadow: none; }', '.ptb[aria-expanded="true"]::after { content: none; }', '.pn.op .ptb[aria-expanded="true"] { background: color-mix(']) expect(css).toContain(PF + r);
    const page = readFileSync(join(SRC, "portfolioPages/PortfolioPages.tsx"), "utf8");
    expect(page.indexOf('"./portfolio-pages-site.css"')).toBeGreaterThan(page.indexOf('"./portfolio-pages.css"'));   // read after it, so it wins
  });
  it("the header's current page is filled, in the menu bar and in its menus", () => {
    const css = readFileSync(join(SRC, "styles/flh.css"), "utf8");
    expect(css).toMatch(/\.flh \.flh-mb\.is-here \{ font-weight: 600; background: var\(--active\); \}/);
    expect(css).not.toMatch(/is-(cur|mine)[^{]*\{[^}]*inset 3px/);
  });
  it("the fill stays while the mouse is on the name, and a reader who asked for less movement gets none (#660)", () => {
    const css = readFileSync(join(SRC, "styles/flh.css"), "utf8");
    const clear = [...css.matchAll(/([^{}]*):hover \{ background: none !important; \}/g)].map((m) => m[1]).join();
    expect(clear).toContain(".flh-mb:not(.is-here, .is-open)");
    expect(clear.replace(".flh-mb:not(.is-here, .is-open)", "")).not.toContain(".flh-mb");
    const calm = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(calm).toMatch(/\.flh-host\.is-moving, \.flh-pms \.flh-chev, \.flh-pm \.flh-sw, \.flh-pm \.flh-sw::after \{ transition: none; \}/);
    expect(calm).toMatch(/\.flh \.flh-host, \.flh \.flh-pnl, \.flh \.flh-amenu, \.flh-pm \{ animation: none; \}/);
  });
});

describe("no coloured line under a page's title", () => {
  it("News & filings: the pack's short line is taken off after the pack's own sheet", () => {
    const own = readFileSync(join(SRC, "newsFilings/news-filings-752-site.css"), "utf8");
    expect(own).toMatch(/\.nftop \.h1::after \{ content: none; \}/);
    const page = readFileSync(join(SRC, "newsFilings/NewsFilingsPage.tsx"), "utf8");
    expect(page.indexOf("news-filings-752-site.css")).toBeGreaterThan(page.indexOf("news-filings-752.css"));
  });
});
