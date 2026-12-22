// @vitest-environment jsdom
// Task #660 part AB (13 Dec v2 pack): the page-owned remainders of the site-wide rows GS-6, SW-6, SW-21, SW-25 and SW-27. The fixes are CSS in
// new sheets scoped under each page's own classes, so these tests read the sheets and the imports that load them; SW-25 also lays the card grids
// out in jsdom (which selector gives each card its span, then a row-by-row placement) for every card count from 2 to 16.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");

/** The style rules of a sheet inside the @media block whose condition contains `cond` ("" = outside any @media), in source order. */
function rules(file: string, cond: string): { sel: string; style: CSSStyleDeclaration }[] {
  const el = document.createElement("style");
  el.textContent = noComments(src(file));
  document.head.appendChild(el);
  const out: { sel: string; style: CSSStyleDeclaration }[] = [];
  for (const r of Array.from(el.sheet!.cssRules)) {
    if (r instanceof CSSMediaRule) {
      if (cond && (r.conditionText ?? r.media.mediaText).replace(/\s+/g, " ") === cond) for (const x of Array.from(r.cssRules)) if (x instanceof CSSStyleRule) out.push({ sel: x.selectorText, style: x.style });
    } else if (!cond && r instanceof CSSStyleRule) out.push({ sel: r.selectorText, style: r.style });
  }
  el.remove();
  return out;
}

/** Lays out n cards on a grid of `tracks` columns: each card takes the span of the last rule in `cond` that matches it, placed row by row
 *  (the browser's auto-placement for spans in source order). Returns the number of cards in each row and the tracks each row fills. */
function layout(file: string, cond: string, wrap: string, grid: string, n: number, tracks: number) {
  const tag = grid.split(".")[0];
  const inner = `<${tag} class="${grid.split(".").slice(1).join(" ")}">${"<div></div>".repeat(n)}</${tag}>`;
  // `wrap` holds one "$" where the grid goes; every "$" is filled, and through a function so no "$" pattern in the text is read as a replacement code
  document.body.innerHTML = wrap.replaceAll("$", () => inner);
  const cards = Array.from(document.body.querySelectorAll(`${grid} > *`));
  const rs = rules(file, cond).filter((r) => r.style.getPropertyValue("grid-column"));
  const span = (c: Element) => {
    let v = "";
    for (const r of rs) if (c.matches(r.sel)) v = r.style.getPropertyValue("grid-column").trim();
    if (!v) return 1;
    if (v === "1 / -1") return tracks;
    const m = v.match(/^span (\d+)$/);
    if (!m) throw new Error("unexpected grid-column " + v);
    return +m[1];
  };
  const rows: number[] = [], fill: number[] = [];
  let used = tracks;
  for (const c of cards) { const s = span(c); if (used + s > tracks) { rows.push(0); fill.push(0); used = 0; } rows[rows.length - 1]++; fill[fill.length - 1] += s; used += s; }
  return { rows, fill };
}
const even = (rows: number[]) => Math.max(...rows) - Math.min(...rows) <= 1;

describe("task #660 AB, GS-6: one green for the main-action buttons", () => {
  it("Block and Bulk Deals (the News & filings pack's deals, task #751 E1): the main-action button (.fn-bp) takes the site's action-green tokens, and the page loads the sheet", () => {
    const css = noComments(src("styles/news660ab.css"));
    expect(css).toMatch(/\.fn-root \.fn-bp \{ background: var\(--btn-bg\); border-color: var\(--btn-bg\); color: var\(--btn-fg\); \}/);
    expect(css).toMatch(/\.fn-root \.fn-bp:hover \{ background: var\(--btn-hover\);/);
    expect(css).toMatch(/\.fn-root \.fn-bp, \.fn-root \.fn-bp:hover \{ filter: none; \}/);
    expect(src("pages/BlockBulkDeals.tsx")).toMatch(/import "\.\.\/newsFilings\/news-filings\.css";\nimport "\.\.\/styles\/news660ab\.css";/);   // task #752
  });
  it("a company's own filings section (News sentiments' /timeline/SYMBOL, now under /news?co=, task #752): the main-action button (.ns-btn--primary) takes the same tokens; chosen pills are left alone", () => {
    const css = noComments(src("styles/sentiments660ab.css"));
    expect(css).toMatch(/\.ns-root \.ns-btn--primary \{ background: var\(--btn-bg\); border-color: var\(--btn-bg\); color: var\(--btn-fg\); \}/);
    expect(css).toMatch(/\.ns-root \.ns-btn--primary:hover \{ background: var\(--btn-hover\);/);
    expect(css).not.toMatch(/ns-pill/);
    expect(src("newsFilings/NewsFilingsPage.tsx")).toContain('import("../styles/news-sentiments.css"), import("../styles/sentiments660ab.css")');
  });
});

describe("task #660 AB, SW-n8: News sentiments text contrast", () => {
  it("the count beside a chosen filter takes the second text colour (the faint one was 4.46:1 on the chosen row's tint in dark)", () => {
    const r = rules("styles/sentiments660ab.css", "").find((x) => x.sel === ".ns-root .ns-check.is-on .ns-check__count")!;
    expect(r.style.getPropertyValue("color")).toBe("var(--ns-tx2)");
    // --ns-tx2 is the page's second text colour in both themes (news-sentiments.css): #A1B5A9 dark, #4C5C53 light
    const page = src("styles/news-sentiments.css");
    expect(page).toMatch(/--ns-tx2: #A1B5A9;/);
    expect(page).toMatch(/--ns-tx2: #4C5C53;/);
  });
});

describe("task #660 AB, SW-6: phone tap sizes", () => {
  it("/fii-dii: on a phone each sort button fills its 44 px heading cell (no cut ::after)", () => {
    const r = rules("styles/flows660ab.css", "(max-width: 640px)");
    const btn = r.find((x) => x.sel === ".fl-tw .fl-t thead th > .fl-sort")!;
    expect(btn.style.getPropertyValue("min-height")).toBe("var(--ui-ctl-h, 44px)");
    expect(btn.style.getPropertyValue("display")).toBe("flex");
    expect(r.find((x) => x.sel === ".fl-tw .fl-t thead th:has(> .fl-sort)")!.style.getPropertyValue("padding-top")).toMatch(/^0(px)?$/);
    expect(src("pages/FiiDii.tsx")).toMatch(/import "\.\.\/styles\/flows\.css";\nimport "\.\.\/styles\/flows660ab\.css";/);
  });
  it("glossary and Learn search: the input fills its 48 px bar", () => {
    const g = rules("styles/glossary660ab.css", "").find((x) => x.sel === '.gp-search input[type="search"]')!;
    expect(g.style.getPropertyValue("align-self")).toBe("stretch");
    expect(src("p1/gloss/GlossParts.tsx")).toMatch(/import "\.\.\/\.\.\/styles\/glossary660ab\.css";/);
    expect(src("pages/Glossary.tsx")).toMatch(/import \{ GlossParts \} from "\.\.\/p1\/gloss\/GlossParts";/);
    const l = rules("styles/learn660ab.css", "").find((x) => x.sel === '.kh-sbox input[type="search"]')!;
    expect(l.style.getPropertyValue("align-self")).toBe("stretch");
    expect(src("learn/LiveBlock.tsx")).toMatch(/import "\.\.\/styles\/learn660ab\.css";/);
    expect(src("learn/LearnHub.tsx")).toMatch(/from "\.\/LiveBlock";/);
  });
  it("SIP calculator: on a phone the amount input covers its whole 44 px box", () => {
    const r = rules("styles/sip660ab.css", "(max-width: 720px)")[0];
    expect(r.sel).toBe('.sip-page .sip-f-h .sip-box input:not([type="checkbox"]):not([type="radio"]):not([type="range"])');
    expect(r.style.getPropertyValue("height")).toBe("calc(100% + 2px)");
    expect(r.style.getPropertyValue("margin-block")).toBe("-1px");
    expect(src("pages/SipCalculator.tsx")).toMatch(/import "\.\.\/styles\/sip\.css";\nimport "\.\.\/styles\/sip660ab\.css";/);
  });
});

describe("task #660 AB, SW-21: the India economy reserves table fits 1440 with every column", () => {
  it("long names and headings may wrap; figures get 8 px side padding in the two-box row", () => {
    const base = rules("styles/macro660ab.css", "");
    expect(base.find((x) => x.sel === ".mc-page .mc-t thead th, .mc-page .mc-t tbody th")!.style.getPropertyValue("white-space")).toBe("normal");
    const wide = rules("styles/macro660ab.css", "(min-width: 1100px)")[0];
    expect(wide.sel).toBe(".mc-page .mc-cols .mc-t td, .mc-page .mc-cols .mc-t thead th:not(:first-child)");
    expect(wide.style.getPropertyValue("padding-left")).toBe("8px");
    expect(src("pages/Macro.tsx")).toMatch(/import "\.\.\/styles\/macro\.css";\nimport "\.\.\/styles\/macro660ab\.css";/);
    // the table itself keeps all six columns
    expect(src("pages/Macro.tsx")).toMatch(/<th className="fp-l">Component<\/th><th>US\$ bn<\/th><th>Share<\/th><th>Week<\/th><th>Since end-March<\/th><th>Year<\/th>/);
  });
});

describe("task #660 AB, SW-25: card rows are even (or differ by one) and every row fills the width", () => {
  const counts = Array.from({ length: 15 }, (_, i) => i + 2);
  const check = (file: string, cond: string, wrap: string, grid: string, tracks: number, perRow: number, ex: Record<number, string>) => {
    for (const n of counts) {
      const { rows, fill } = layout(file, cond, wrap, grid, n, tracks);
      expect({ n, ok: fill.every((f) => f === tracks) }).toEqual({ n, ok: true });
      expect({ n, ok: even(rows) && Math.max(...rows) <= perRow }).toEqual({ n, ok: true });
      if (ex[n]) expect(rows.join("+")).toBe(ex[n]);
    }
  };
  it("India economy cards (14 were 4+4+4+2 at 1440)", () => {
    check("styles/macro660ab.css", "(min-width: 1200px)", '<div class="mc-page">$</div>', "section.mc-grid", 12, 4, { 14: "4+4+3+3", 13: "4+3+3+3", 8: "4+4", 7: "4+3", 5: "3+2" });
    check("styles/macro660ab.css", "(min-width: 900px) and (max-width: 1199px)", '<div class="mc-page">$</div>', "section.mc-grid", 6, 3, { 14: "3+3+3+3+2", 10: "3+3+2+2" });
  });
  it("IPO cards (10 were 3+3+3+1 at 1440)", () => {
    check("ipoDashboard/ipo660ab.css", "(min-width: 1281px)", '<div class="ipd">$</div>', "div.ipd-g3", 6, 3, { 10: "3+3+2+2", 11: "3+3+3+2", 9: "3+3+3", 4: "2+2" });
    expect(src("ipoDashboard/IpoDashboardPage.tsx")).toMatch(/import "\.\/ipo-dashboard\.css";\nimport "\.\/ipo660ab\.css";/);
  });
  it("Learn economy tiles (8 were 7+1 at 1440)", () => {
    check("styles/learn660ab.css", "(min-width: 900px)", '<div class="lk">$</div>', "div.lk-etiles", 12, 4, { 8: "4+4", 7: "4+3", 9: "3+3+3" });
    check("styles/learn660ab.css", "(min-width: 641px) and (max-width: 899px)", '<div class="lk">$</div>', "div.lk-etiles", 6, 3, { 8: "3+3+2" });
  });
});

describe("task #660 AB, SW-27: the /news tool row stays on one line with a flexible search box", () => {
  it("nowrap once the feed is wide enough for every control and a 120 px search box", () => {
    const css = noComments(src("styles/news660ab.css"));
    expect(css).toMatch(/\.fn-root \.fn-feed \.fn-ctl \{ container-type: inline-size; container-name: fn-ctl; \}/);
    const block = css.slice(css.indexOf("@container fn-ctl (min-width: 745px)"));
    expect(block).toMatch(/\.fn-root \.fn-ctl > \.fn-wrapr:first-child \{ flex-wrap: nowrap; \}/);
    expect(block).toMatch(/\.fn-root \.fn-ctl > \.fn-wrapr:first-child > :not\(\.fn-q\) \{ flex: none; \}/);
    expect(block).toMatch(/\.fn-root \.fn-ctl > \.fn-wrapr:first-child > \.fn-q \{ flex: 1 1 160px; min-width: 120px; \}/);
  });
});
