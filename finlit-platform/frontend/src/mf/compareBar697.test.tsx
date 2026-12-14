// @vitest-environment jsdom
// Task #697 (Chinmay, 13 Dec 2026, /funds): "match colours as per the ui/ux intended and also the size of it". The compare bar under the table was a
// hard-coded dark slab (#14211c, cream text, a gold focus ring) in both themes, 64px tall on a desktop and 228px on a phone, and a fund ticked before
// names were kept read "Fund 120334". It now reads as the site's own compare tray (the ETF list's): the theme's surface, lines and text, chips on the
// card colour with a muted remove button that turns red on hover, the site's main green button, one compact line on a desktop; unnamed funds are named.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const calls: string[] = [];
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (path: string) => {
    calls.push(path);
    if (path.startsWith("/api/mf/compare")) return { funds: [
      { code: 120334, name: "ICICI PRUDENTIAL MULTI ASSET ALLOCATION FUND", plan: "Direct", option: "Growth", category: "Hybrid Schemes - Multi Asset Allocation Fund" },
      { code: 135106, name: "SBI Nifty 50 ETF", plan: "Unspecified", option: "Growth", category: "Other Scheme - Other ETFs" },   // as the live API sends an ETF
    ] };
    throw new Error("not stubbed: " + path);
  },
}));
import { CompareBar } from "../pages/Funds";
import { rememberName } from "../lib/mf";

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); calls.length = 0; });
const css = (f: string) => readFileSync(resolve(__dirname, "../styles", f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (sheet: string, sel: string) => { const i = sheet.indexOf(sel + " {"); return i < 0 ? "" : sheet.slice(i, sheet.indexOf("}", i) + 1); };
const bar = (tray: number[]) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter><CompareBar tray={tray} onClear={() => {}} onOpen={() => {}} onRemove={() => {}} /></MemoryRouter></QueryClientProvider>);
};

describe("task #697: the compare bar in the theme's colours", () => {
  const mf = css("mf.css");
  it("no hard-coded colour: the theme's surface, line and text", () => {
    const b = rule(mf, ".mf-cmpbar");
    expect(b).toContain("background: var(--s2);");
    expect(b).toContain("color: var(--text);");
    expect(b).toContain("border: 1px solid var(--border-strong);");
    const block = mf.slice(mf.indexOf(".mf-cmpbar {"), mf.indexOf(".mf-legend"));
    expect(block).not.toMatch(/#14211c|#f3eee2|#e9cf8f|rgba\(243, 238, 226/i);   // the old dark slab, cream text and gold
  });
  it("the chips sit on the card colour, the hint and Clear are muted, the focus ring is the site's", () => {
    expect(rule(mf, ".mf-cmpbar-n li")).toContain("background: var(--s1); border: 1px solid var(--border-strong);");
    expect(rule(mf, ".mf-cmpbar-hint")).toContain("color: var(--muted);");
    expect(rule(mf, ".mf-cmpbar-clear")).toContain("color: var(--muted);");
    expect(rule(mf, ".mf-cmpbar :focus-visible")).toContain("outline: 2px solid var(--focus);");
  });
  it("the remove button is muted and turns red on hover, as the ETF tray's", () => {
    const a = css("mfaudit624b.css");
    expect(rule(a, ".mf-cmpbar .mf-cmpbar-x")).toContain("color: var(--muted);");
    expect(a).toMatch(/\.mf-cmpbar \.mf-cmpbar-x:hover, \.mf-cmpbar \.mf-cmpbar-x:focus-visible \{ opacity: 1; color: var\(--loss\); background: var\(--loss-soft\); \}/);
  });
  it("the Compare button is the site's main green button, not the old gold override", () => {
    expect(readFileSync(resolve(__dirname, "../pages/Funds.tsx"), "utf8")).toContain('className="btn primary mf-cmpbar-go"');
    expect(mf).not.toMatch(/(^|\n)\.mf-cmpbar-go \{[^}]*(background|color)/);        // no colour rule of its own any more (it was gold #e9cf8f)
  });
});

describe("task #697: the size", () => {
  const mf = css("mf.css");
  it("one compact line on a desktop: the chips shrink (their whole name on hover), the label, Clear and the button keep their size", () => {
    expect(rule(mf, ".mf-cmpbar")).toContain("flex-wrap: nowrap;");
    expect(rule(mf, ".mf-cmpbar")).toContain("padding: 6px 8px 6px 14px;");
    expect(rule(mf, ".mf-cmpbar-n")).toContain("flex: 1 1 auto; flex-wrap: nowrap;");
    expect(rule(mf, ".mf-cmpbar-n li")).toContain("flex: 0 1 auto; min-width: 72px; max-width: 280px;");
    expect(rule(mf, ".mf-cmpbar-t")).toContain("text-overflow: ellipsis;");
    expect(mf).toContain(".mf-cmpbar-l, .mf-cmpbar-hint, .mf-cmpbar-clear, .mf-cmpbar .mf-cmpbar-go { flex: none; }");
    expect(rule(mf, ".mf-cmpbar .mf-cmpbar-go")).toContain("height: 38px;");
  });
  it("on a phone the chips scroll sideways on one line, and Clear and the 44px button share the next line", () => {
    const phone = mf.slice(mf.indexOf("@media (max-width: 640px)"));
    expect(phone).toContain(".mf-cmpbar-n { flex-basis: 100%; overflow-x: auto;");
    expect(phone).toContain(".mf-cmpbar .mf-cmpbar-go { height: 44px; min-height: 44px;");
    expect(phone).not.toMatch(/\.mf-cmpbar-go \{ width: 100%/);
  });
});

describe("task #697 (upgrade): a chosen fund with no kept name is named", () => {
  it("looks up only the unnamed funds once, keeps their names, and shows name · plan · option with the whole name on hover", async () => {
    rememberName(122639, "Parag Parikh Flexi Cap Fund · Direct · Growth");
    bar([120334, 135106, 122639]);
    await waitFor(() => expect(screen.getByText("ICICI Prudential Multi Asset Allocation Fund · Direct · Growth")).toBeTruthy());
    expect(screen.getByText("SBI Nifty 50 ETF · ETF · Growth")).toBeTruthy();
    expect(calls).toEqual(["/api/mf/compare?ids=120334,135106"]);                 // only the two without a name
    expect(JSON.parse(localStorage.getItem("finlit-mf-compare-names-v1")!)["120334"]).toBe("ICICI Prudential Multi Asset Allocation Fund · Direct · Growth");
    expect(screen.getByText("Parag Parikh Flexi Cap Fund · Direct · Growth").closest("li")!.getAttribute("title")).toBe("Parag Parikh Flexi Cap Fund · Direct · Growth");
    expect(screen.queryByText(/^Fund \d+$/)).toBeNull();
  });
  it("with every name kept, nothing is asked", () => {
    rememberName(1, "Alpha Fund · Direct · Growth"); rememberName(2, "Beta Fund · Regular · Growth");
    bar([1, 2]);
    expect(calls).toEqual([]);
  });
  it("when the lookup fails, the chip still links to the fund's page (never a bare code)", async () => {
    bar([999]);
    await waitFor(() => expect(calls.length).toBe(1));
    expect(screen.getByRole("link", { name: "Fund 999" }).getAttribute("href")).toBe("/funds/999");
  });
});
