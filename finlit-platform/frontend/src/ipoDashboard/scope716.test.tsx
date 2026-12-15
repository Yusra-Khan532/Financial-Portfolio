// @vitest-environment jsdom
// Task #716: "no other section shall be changes except this no where exisitng UI shall be isturbed apart from the IPO section". The IPO dashboard's
// styles cannot reach another page: every rule of ipo-dashboard.css sits under .ipd (the page's root and its body layer), every class starts .ipd-,
// no other file uses the prefix, and no rule styles an element by its tag alone. The one shared file touched, components/PageFaqs.tsx, changes
// /ipo only (exactly that address): every other page, an IPO report at /ipo/<id> included, keeps its questions as before.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { checkText } from "../../scripts/check-ui.mjs";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PageFaqs } from "../components/PageFaqs";
import { faqForPath } from "../lib/pageFaqs";

const SRC = join(__dirname, "..");
const css = readFileSync(join(SRC, "ipoDashboard/ipo-dashboard.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

/** a selector list split at its top-level commas (not those inside :is(), :has() or :not()) */
function splitTop(list: string): string[] {
  const out: string[] = []; let depth = 0, cur = "";
  for (const ch of list) { if (ch === "(") depth++; if (ch === ")") depth--; if (ch === "," && depth === 0) { out.push(cur); cur = ""; } else cur += ch; }
  return [...out, cur];
}
/** every selector list in the sheet, outside @keyframes */
function selectors(text: string): string[] {
  const out: string[] = [];
  const body = text.replace(/@keyframes[^{]+\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, "");
  for (const m of body.matchAll(/([^{}]+)\{[^{}]*\}/g)) {
    const sel = m[1].trim().replace(/^@media[^{]*$/, "");
    if (!sel || sel.startsWith("@")) continue;
    out.push(...splitTop(sel.replace(/^@media[^{]+\{/, "")).map((s) => s.trim()).filter(Boolean));
  }
  return out;
}

describe("task #716: the IPO dashboard's sheet is scoped to the IPO page", () => {
  it("every selector starts at .ipd (or the theme's :root[...] .ipd), so no rule reaches another page", () => {
    const sel = selectors(css);
    expect(sel.length).toBeGreaterThan(150);
    const bad = sel.filter((s) => !/^(:root(\[data-theme="(light|dark)"\]|:not\(\[data-theme="light"\]\))\s+)?\.ipd(\s|\.|$)/.test(s));
    expect(bad).toEqual([]);
  });
  it("every class it names starts .ipd- (or a state is-…), and no other file in the app uses the .ipd prefix", () => {
    const classes = new Set([...css.matchAll(/\.([a-zA-Z][\w-]*)/g)].map((m) => m[1]).filter((c) => !/^\d/.test(c)));
    // ui-title: the site's page-title class (headings310), named only to size this page's own h1 inside .ipd
    expect([...classes].filter((c) => c !== "ipd" && !c.startsWith("ipd-") && !c.startsWith("is-") && !/^ui-title(--(read|marketing|x))?$/.test(c))).toEqual([]);
    const files: string[] = [];
    const walk = (d: string) => { for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) { if (n !== "ipoDashboard" && n !== "node_modules") walk(p); } else if (/\.(tsx?|css)$/.test(n) && !/\.test\./.test(n)) files.push(p); } };   // tests of the IPO page may name its classes
    walk(SRC);
    const users = files.filter((f) => !/ipoDashboard/.test(f) && /\bipd-[a-z]|["'\s.]ipd["'\s{]/.test(readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "")));
    expect(users.map((f) => f.split("/src/")[1])).toEqual([]);
  });
  it("no rule styles an element by its tag alone (h1, p, table, button…): the views kept from the old page keep their look", () => {
    const tagOnly = selectors(css).filter((s) => /^(:root[^ ]*\s+)?\.ipd\s+(:where\()?[a-z]+[\s:[,)]?$/.test(s) || /^:where\(\.ipd\)/.test(s));
    expect(tagOnly).toEqual([]);
  });
  it("the sheet and the page's code use the site's tokens: no hand-typed corners, sizes or off-scale weights (the task #310 check)", () => {
    const files = ["ipo-dashboard.css", "IpoDashboardPage.tsx", "IpoCard.tsx", "Listed.tsx", "Compare.tsx", "IpoDetails.tsx", "Toolbar.tsx", "HelpSection.tsx", "Timeline.tsx", "parts.tsx"];
    const found = files.flatMap((f) => (checkText(readFileSync(join(SRC, "ipoDashboard", f), "utf8"), { css: f.endsWith(".css") }) as { rule: string; line: number; value: string }[])
      .map((x) => `${f}:${x.line} ${x.rule} ${x.value}`));
    expect(found).toEqual([]);
  });
  it("the pack's status colours follow the site's themes, dark also when no theme is set (task #733: the surfaces are the site's own tokens, ipo733.test.ts)", () => {
    expect(css).toMatch(/:root:not\(\[data-theme="light"\]\) \.ipd, :root\[data-theme="dark"\] \.ipd \{\s*--ipd-pos: #39B77C;/);
    expect(css).toMatch(/:root\[data-theme="light"\] \.ipd \{\s*--ipd-pos: #1C8152;/);
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\) \{\s*\.ipd \*, \.ipd \*::before, \.ipd \*::after \{ transition: none !important; animation: none !important; \}/);
  });
});

describe("task #716: the one shared component touched changes /ipo only", () => {
  const faqAt = (path: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[path]}><PageFaqs /></MemoryRouter></QueryClientProvider>).container;
  it("/ipo draws its questions in the pack's own card, so the layout does not repeat them", () => {
    expect(faqAt("/ipo").textContent).toBe("");
  });
  it("an IPO report (/ipo/<id>) and every other page keep the layout's questions", () => {
    for (const p of ["/results", "/news", "/screener", "/eps-calculator"]) {
      const f = faqForPath(p);
      expect(f, p).toBeTruthy();
      expect(faqAt(p).textContent, p).toContain(f!.title);
    }
    // the address must be exactly /ipo: an IPO report (/ipo/<id>) is matched as before (the old prefix rule is untouched)
    const src = readFileSync(join(SRC, "components/PageFaqs.tsx"), "utf8");
    expect(src).toContain('const OWN_PLACE_EXACT = new Set(["/ipo"]);');
    expect(src).toContain("|| OWN_PLACE_EXACT.has(pathname) ||");
    expect(src).not.toMatch(/OWN_PLACE = new Set\(\[[^\]]*"\/ipo"/);
  });
});
