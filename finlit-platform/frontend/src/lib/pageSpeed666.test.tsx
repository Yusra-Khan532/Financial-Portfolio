// @vitest-environment jsdom
// S6 (task #666), the page types after the home and company pages: the Glossary in parts for a term's own page, one early answer per page, the rupee
// sign's own font, the held screen while a long page loads, and what a fund page no longer downloads.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
const get = vi.fn((_path: string) => new Promise(() => undefined));
vi.mock("./api", async (orig) => ({ ...(await orig<typeof import("./api")>()), apiGet: (p: string) => get(p) }));
vi.mock("./ui", async (orig) => ({ ...(await orig<typeof import("./ui")>()), useUI: () => ({ has: () => false, plan: "basic", theme: "light" }) }));
vi.mock("./auth", async (orig) => ({ ...(await orig<typeof import("./auth")>()), useAuth: () => ({ user: null }) }));
vi.mock("../components/PageFaqs", () => ({ PageFaqs: () => null }));
import data from "../content/glossary.json";
import { COUNTS, TOPICS } from "virtual:glossary-summary";
import { parts } from "virtual:glossary-shards";
import { SHARDS, shardOf } from "./glossaryShard";
import { primeGlossary, termInPart } from "./glossaryStore";
import { counts } from "./glossaryPack";
import type { Term } from "./glossary";
import { earlyAnswer } from "./earlyData";
import { isLongPage } from "./nav";
import { useFundDetail } from "./mf";
import { useIpoRecord } from "./ipoHistory";
import { useLearnDoc } from "../learn/learnApi";
import { SuperinvestorPage } from "../pages/Superinvestors";
import { GlossaryPage } from "../pages/Glossary";
import { AmcMark } from "../mf/SimilarFunds";
import { LogoCredit } from "../components/CoLogo";

afterEach(() => { cleanup(); get.mockClear(); });
const read = (p: string) => readFileSync(join(process.cwd(), p), "utf8");
const all = data.terms as Term[];

// first, while the whole Glossary is not loaded in this file
describe("a Glossary term's own page", () => {
  it("draws the term, the counts and the topics from the term's part, and reads the whole Glossary once someone is there", async () => {
    await primeGlossary("/glossary/loan-spread");
    expect(termInPart("loan-spread")?.term).toBe("Loan spread");
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/glossary/loan-spread"]}><Routes><Route path="/glossary" element={<GlossaryPage />} /><Route path="/glossary/:id" element={<GlossaryPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Loan spread");
    expect(document.querySelectorAll(".gp-list > li")).toHaveLength(1);
    expect(screen.getByText(`All ${all.length.toLocaleString("en-IN")} glossary terms`)).toBeTruthy();
    expect(document.querySelectorAll(".gp-side li")).toHaveLength(data.topics.length + 1);
    // the first letter typed opens the search in the same box: it keeps the focus and what was typed, says it is loading, then lists the matches
    const box = screen.getByLabelText("Search the glossary") as HTMLInputElement;
    box.focus();
    fireEvent.change(box, { target: { value: "gross npa" } });
    expect(screen.getByText(/Loading the terms/)).toBeTruthy();
    expect(screen.queryByText(/No matching terms/)).toBeNull();
    await waitFor(() => expect(screen.getByRole("button", { name: /^Gross NPA/ })).toBeTruthy(), { timeout: 5000 });
    expect(screen.getByLabelText("Search the glossary")).toBe(box);
    expect(document.activeElement).toBe(box);
    expect(box.value).toBe("gross npa");
  });
});

describe("the Glossary's parts", () => {
  it("hold every term once, unchanged, each in the part its id names", async () => {
    const got = await Promise.all(parts.map((p) => p()));
    expect(parts).toHaveLength(SHARDS);
    got.forEach((m, i) => m.default.forEach((t) => expect(shardOf(t.id)).toBe(i)));
    const byId = new Map(got.flatMap((m) => m.default).map((t) => [t.id, t]));
    expect(byId.size).toBe(all.length);
    expect(all.every((t) => JSON.stringify(byId.get(t.id)) === JSON.stringify(t))).toBe(true);
  });
  it("carry the page's counts and topics", () => {
    expect(COUNTS).toEqual(counts(all, data.topics));
    expect(TOPICS).toEqual(data.topics.map((name) => ({ name, count: all.filter((t) => t.topic === name).length })));
  });
  it("an address with no such term loads the whole Glossary", async () => {
    await primeGlossary("/glossary/no-such-term");
    expect(termInPart("no-such-term")).toBeUndefined();
  });
});

describe("the early answer is the page's own request", () => {
  const Ask = ({ use }: { use: () => unknown }) => { use(); return null; };
  const show = (ui: ReactNode, at = "/") => { act(() => { render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter></QueryClientProvider>); }); };
  it.each([
    ["/funds/120586", () => useFundDetail(120586)],
    ["/ipo/1913", () => useIpoRecord(1913)],
    ["/learn/sectors/chemicals", () => useLearnDoc("/learn/sectors/chemicals", "quick")],
  ] as [string, () => unknown][])("%s", (path, use) => {
    show(<Ask use={use} />);
    expect(get.mock.calls).toEqual([[earlyAnswer(path)]]);
  });
  it("a Learn doc's full report, and an investor's page (its own rows, not the whole list)", () => {
    expect(earlyAnswer("/learn/sectors/chemicals/", "?view=full")).toBe("/api/learn/doc?path=%2Flearn%2Fsectors%2Fchemicals&view=full");
    show(<Routes><Route path="/superinvestors/:key" element={<SuperinvestorPage />} /></Routes>, "/superinvestors/rekha-jhunjhunwala");
    expect(get).toHaveBeenCalledWith(earlyAnswer("/superinvestors/rekha-jhunjhunwala"));
    expect(earlyAnswer("/superinvestors/rekha-jhunjhunwala")).toBe("/api/superinvestors?key=rekha-jhunjhunwala");
    expect(get).not.toHaveBeenCalledWith("/api/superinvestors");
  });
  describe("and the page takes it over", async () => {
    const { apiGet, ApiError } = await vi.importActual<typeof import("./api")>("./api");
    const { startEarly } = await vi.importActual<typeof import("./earlyStore")>("./earlyStore");
    afterEach(() => vi.unstubAllGlobals());
    it("asks once: the page's first request gets the early answer, the next one asks again", async () => {
      const f = vi.fn(async () => new Response('{"n":1}', { status: 200 })); vi.stubGlobal("fetch", f);
      startEarly("/api/mf/7", apiGet("/api/mf/7"));
      expect(await apiGet("/api/mf/7")).toEqual({ n: 1 });
      expect(f).toHaveBeenCalledTimes(1);
      await apiGet("/api/mf/7");
      expect(f).toHaveBeenCalledTimes(2);
    });
    it("a refusal reaches the page as its own, with the server's wait, and is not asked again (task #922)", async () => {
      const f = vi.fn(async () => new Response("{}", { status: 429, headers: { "Retry-After": "60" } })); vi.stubGlobal("fetch", f);
      startEarly("/api/mf/8", apiGet("/api/mf/8"));
      await new Promise((r) => setTimeout(r, 0));
      const e = await apiGet("/api/mf/8").catch((x) => x) as InstanceType<typeof ApiError>;
      expect(e).toBeInstanceOf(ApiError);
      expect([e.status, e.body.retryAfter]).toEqual([429, 60]);
      expect(f).toHaveBeenCalledTimes(1);
    });
    it.each([
      ["a refusal for 60 s is still the page's after 32 s", 60, 32, 1],
      ["and until just before its wait is over", 60, 59, 1],
      ["then the page asks again", 60, 61, 2],
      ["a failure that names no wait is held 30 s", 0, 29, 1],
      ["and no longer", 0, 31, 2],
    ])("%s", async (_name, retryAfter, after, asks) => {
      const f = vi.fn(async () => new Response("{}", { status: 429, headers: retryAfter ? { "Retry-After": String(retryAfter) } : {} })); vi.stubGlobal("fetch", f);
      const t0 = Date.now(), clock = vi.spyOn(Date, "now").mockReturnValue(t0);
      startEarly("/api/mf/11", apiGet("/api/mf/11"));
      await new Promise((r) => setTimeout(r, 0));
      clock.mockReturnValue(t0 + after * 1000);
      await apiGet("/api/mf/11").catch(() => undefined);
      clock.mockRestore();
      expect(f).toHaveBeenCalledTimes(asks);
    });
    it("another address, or a request with its own options, is asked as always", async () => {
      const f = vi.fn(async () => new Response("{}", { status: 200 })); vi.stubGlobal("fetch", f);
      startEarly("/api/mf/9", apiGet("/api/mf/9"));
      await apiGet("/api/mf/10"); await apiGet("/api/mf/9", { cache: "reload" });
      expect(f).toHaveBeenCalledTimes(3);
    });
  });
  // The report's own hook lives in lib/api beside apiGet, so it is checked at the network: one request in all, the early one, also for a changed symbol.
  it.each([["TCS", "TCS"], ["M%26M", "M&M"], ["tatamotors", "TMPV"]])("a company report: /stocks/%s asks once, for %s", async (at, symbol) => {
    const { apiGet, useSummary } = await vi.importActual<typeof import("./api")>("./api");
    const { startEarly } = await vi.importActual<typeof import("./earlyStore")>("./earlyStore");
    const f = vi.fn(async (_url: string) => new Response(JSON.stringify({ meta: { symbol } }), { status: 200 })); vi.stubGlobal("fetch", f);
    try {
      const path = earlyAnswer(`/stocks/${at}`)!;
      expect(path).toBe(`/api/stocks/${encodeURIComponent(symbol)}`);
      startEarly(path, apiGet(path));
      const Page = () => <p>{useSummary(symbol).data?.meta.symbol ?? "waiting"}</p>;
      show(<Page />);
      await waitFor(() => expect(screen.getByText(symbol)).toBeTruthy());
      expect(f).toHaveBeenCalledTimes(1);
    } finally { vi.unstubAllGlobals(); }
  });
  it("asks nothing for any other address", () => {
    for (const p of ["/", "/funds", "/funds/compare", "/funds/screener", "/funds/120586/similar", "/ipo", "/ipo/all", "/ipo/0", "/superinvestors", "/learn", "/learn/sectors", "/learn/fno-academy/greeks", "/stocks", "/stocks/TCS/annual-report"]) expect(earlyAnswer(p), p).toBeNull();
  });
});

describe("the page holds a screen's height while it loads", () => {
  it("on the measured long pages only", () => {
    for (const p of ["/stocks/TCS", "/funds/120586", "/screener", "/glossary", "/glossary/loan-spread", "/learn/sectors/chemicals", "/ipo/1913", "/superinvestors/rekha-jhunjhunwala", "/superinvestors/name/abc", "/sip-calculator"]) expect(isLongPage(p), p).toBe(true);
    for (const p of ["/", "/sectors", "/login", "/funds/compare", "/superinvestors", "/ipo", "/account"]) expect(isLongPage(p), p).toBe(false);
  });
  it("and so do the pages' own skeletons", () => {
    expect(read("src/learn/LearnDoc.tsx")).toContain('className="wrap lk lk-doc ll-route" aria-busy="true"');
    expect(read("src/pages/IpoReport.tsx")).toContain('className="wrap ir ll-route"');
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/superinvestors/x"]}><Routes><Route path="/superinvestors/:key" element={<SuperinvestorPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    expect(document.querySelector(".wrap.si.ll-route")).toBeTruthy();
  });
});

describe("the rupee sign's own font file", () => {
  it("is small, and always a file: the site's CSP (font-src 'self') refuses a font inside a sheet", () => {
    expect(readFileSync("src/fonts/inter-rupee-wght-normal.woff2").length).toBeLessThan(4096);
    expect(read("vite.config.ts")).toMatch(/assetsInlineLimit: \(file\) => \(\/\\\.woff2\?\$\/\.test\(file\) \? false : undefined\)/);
    expect(read("../backend/finlit/web.py")).toContain("font-src 'self';");
  });
  it("comes after the font's own sheet, so it draws the sign", () => {
    const main = read("src/main.tsx");
    expect(main.indexOf('"./styles/rupee.css"')).toBeGreaterThan(main.indexOf('"@fontsource-variable/inter/wght.css"'));
    expect(read("src/styles/rupee.css")).toMatch(/font-family: "Inter Variable";[^}]*unicode-range: U\+20B9;/);
  });
});

/** The files a page's own file imports, all the way down (types left out: they are not in the build). */
function imported(page: string): Set<string> {
  const seen = new Set<string>();
  const walk = (f: string) => {
    if (seen.has(f)) return; seen.add(f);
    const src = read(f);
    for (const m of src.matchAll(/^(?:import|export)\s+(?!type\b)[^"';]*?from\s+"(\.[^"]+)"/gm)) {
      const at = join(f, "..", m[1]);
      const file = [at + ".ts", at + ".tsx", at + "/index.ts", at + "/index.tsx"].find((x) => { try { read(x); return true; } catch { return false; } });
      if (file) walk(file);
    }
  };
  walk(page);
  return seen;
}

describe("a Glossary term's page never loads the whole Glossary by itself", () => {
  it("nothing its page imports reads it, the learning paths included (task #786)", () => {
    const files = imported("src/pages/Glossary.tsx");
    expect(files.has("src/learnpaths/paths.tsx")).toBe(true);
    expect(files.has("src/lib/glossaryStore.ts")).toBe(true);
    expect([...files].filter((f) => /lib\/glossary\.ts$|learnpaths\/LearningPaths/.test(f))).toEqual([]);
    expect(imported("src/learnpaths/LearningPaths.tsx").has("src/lib/glossary.ts")).toBe(true);   // the check does find it where it is read
  });
});

describe("a fund page does not download the whole Glossary or the whole price list", () => {
  it("nothing the report imports reads the Glossary", () => {
    const seen = imported("src/mf/report/FundReport.tsx");
    expect(seen.size).toBeGreaterThan(30);
    expect(seen.has("src/lib/glossary.ts")).toBe(false);
  });
  it("the fund house's logo asks for the logo map only, and the footer still credits Logo.dev from that answer", async () => {
    get.mockImplementation((p) => (p === "/api/search/quotes?symbols=" ? Promise.resolve({ fields: [], rows: [], amcLogos: { sbi: "/api/logos/a.png" }, logoCdn: "pk_x" }) : new Promise(() => undefined)));
    const r = render(<QueryClientProvider client={new QueryClient()}><AmcMark amc="SBI Mutual Fund" /><LogoCredit /></QueryClientProvider>);
    await waitFor(() => expect(r.container.querySelector("img")?.getAttribute("src")).toContain("/api/logos/a.png"));
    expect(screen.getByRole("link", { name: "Logos provided by Logo.dev" })).toBeTruthy();
    expect(get.mock.calls).toEqual([["/api/search/quotes?symbols="]]);
  });
});
