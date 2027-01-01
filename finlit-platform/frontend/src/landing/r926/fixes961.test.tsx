// @vitest-environment jsdom
// Task #961, fixes 1, 5, 6 and 13: the page promises no more than the reports show, has no made-up score or return, and names the company in one way.
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { REGISTERED } from "../../content/site";
import { mfShowcaseView } from "../../lib/mfShowcase";
import { showcaseView } from "../../lib/prismShowcase";
import { RUN } from "../../../scripts/landing-961.mjs";
import { LandingMarkup } from "./Landing926";
import { SEED, fillFund, fillPrism } from "./liveScores";
import { CLIPS } from "../goliveData.js";

const FRONT = resolve(__dirname, "../../.."), read = (f: string) => readFileSync(join(FRONT, f), "utf8");
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => { const p = join(dir, f); return statSync(p).isDirectory() ? (f === "__fixtures__" ? [] : files(p)) : /\.(tsx?|js|json|html)$/.test(f) && !/\.test\./.test(f) ? [p] : []; });
const ALL = [...files(join(FRONT, "src")), join(FRONT, "index.html"), join(FRONT, "../backend/finlit/seo.py"), join(FRONT, "../backend/finlit/seo_pages.py"), join(FRONT, "../backend/finlit/normalize/glossary_data.json"), join(FRONT, "public/llms.txt")].map((f) => [f, readFileSync(f, "utf8")] as const);
const where = (re: RegExp) => ALL.filter(([, t]) => re.test(t)).map(([f]) => f.slice(FRONT.length - 8));
const page = () => render(<LandingMarkup tour={{ src: "", poster: "" }} />).container;

const PRISM = SEED.prism, FUND = SEED.fund;

describe("fix 1: nothing says a Prism weight, or every input, is shown", () => {
  it("in any page, question, title or search text", () => {
    expect(where(/input and weight (shown|in view)|shows every input it used|shows its working|[Ff]ully transparent|Pillars and weights shown/)).toEqual([]);
    expect(page().textContent).toContain("See the inputs behind every Prism Fundamental score, and the four parts behind every Mutual Fund Score");
  });
  it("the methodology page, Prism's question and the search text say the same", () => {
    for (const f of ["src/content/hubs.ts", "src/content/pageFaqs.ts", "../backend/finlit/seo_pages.py"]) expect(read(f), f).toContain("report shows the main inputs it used and the result for each part");
  });
});

describe("fix 13: the slogans are gone", () => {
  it("from every page, title, search text and link preview", () => {
    expect(where(/research journey|lives in ten places|scored and explained\.|trust (<em>)?explains itself|Life gets busy|X-rayed|One scoring model|one connected workflow|not the noise/)).toEqual([]);
  });
});

describe("fix 5: real figures only", () => {
  it("no sample score and no return on the page; the screener rows are the run's own", () => {
    const c = page(), t = c.textContent!;
    expect(t).not.toMatch(/21\.6%|[Ss]ample (scores|values)/);
    expect(c.querySelectorAll(".cc-pf svg polyline, .l9-mch")).toHaveLength(0);
    expect([...c.querySelectorAll(".l9-mstr.l9-m4:not(.l9-hd)")].map((r) => [...r.querySelectorAll("em")].map((e) => e.textContent))).toEqual(RUN.rows.slice(0, 6).map((r: string[]) => r.slice(2)));
    expect(c.querySelector(".l9-msnote")!.textContent).toContain("The first 6 of 17 matches");
    for (const card of c.querySelectorAll(".cc-scr")) { expect(card.textContent).toContain(`${RUN.matches} matches · ${RUN.date}`); expect([...card.querySelectorAll("th")].map((h) => h.textContent)).toEqual(["Company", "ROE", "Debt / eq.", "Sales 5 yr"]); }
  });
  it("Reliance Industries' score is the same, newest and dated wherever it stands", () => {
    const c = page(); fillPrism(c, showcaseView(PRISM)!);
    expect([...c.querySelectorAll(".cc-co .cc-big b, #prism .nx-total-n b, .l9-wq3 > :first-child b, .l9-mscs .l9-msr:first-child b, .lp-card .lp-ring b")].map((e) => e.textContent)).toEqual(Array(6).fill("59.8"));
    expect(c.querySelector(".lp-card .lp-x")!.textContent).toBe("Strong on safety, healthy on quality, weak on valuation.");
    expect(c.textContent).not.toContain("22 Nov 2026");
    expect(c.querySelector("#prism .lp-sh-cap")!.textContent).toBe("From the report of 31 Dec 2026 · Reliance Industries · An example, not a recommendation");
    expect([...c.querySelectorAll<HTMLElement>("#prism .lp-tl li")].filter((l) => !l.hidden).map((l) => l.textContent)).toEqual(["Highest part: Safety index85 of 100, Strong", "Lowest part: Valuation42 of 100, Weak"]);
    const rg = (i: number) => [...c.querySelectorAll("#prism .nx-t")[i].querySelectorAll(".nx-th > b, .nx-div i, em")].map((e) => e.getAttribute("data-rg"));
    expect(rg(0)).toEqual(rg(1));   // two downtrends wear one colour: the marks colour them, not the class
    for (const card of c.querySelectorAll(".cc-co")) { const [s, l] = card.querySelectorAll(".cc-two > span"); const m = (e: Element) => [e.className, e.getAttribute("data-rg"), e.querySelector("b")!.getAttribute("data-rg")]; expect(m(s)).toEqual(m(l)); }
    expect(c.querySelector("#prism .nx-al-b")!.textContent).toContain("Both pointing down");
  });
  it("no feature video shows a portfolio's gain: Equity portfolio plays the tour's part, All my investments has its new clip", () => {
    expect(CLIPS["Equity portfolio"]).toBeUndefined();
    expect(existsSync(resolve(process.cwd(), "public/landing/golive/clips/equity-portfolio.mp4"))).toBe(false);
    const clip = readFileSync(resolve(process.cwd(), "public/landing/golive/clips/all-my-investments.mp4"));
    expect(clip.length).toBe(251791);        // the clip watched frame by frame on 1 Jan 2027: watch a new one the same way, then change the number
  });
  it("a newer reading with an uptrend turns its colours back", () => {
    const c = page(), up = [...c.querySelectorAll("#prism .nx-t")[0].querySelectorAll("b, i, em")].map((e) => e.getAttribute("data-rg"));
    fillPrism(c, showcaseView(PRISM)!); fillPrism(c, showcaseView({ ...PRISM, st: { score: 12, word: "Uptrend" } })!);
    expect([...c.querySelectorAll("#prism .nx-t")[0].querySelectorAll("b, i, em")].map((e) => e.getAttribute("data-rg"))).toEqual(up);
  });
  it("the fund's score too, without the older day's rank beside it", () => {
    const c = page(); fillFund(c, mfShowcaseView(FUND)!);
    expect(c.querySelector("#mf-score .nx-total-n b")!.textContent).toBe("54.7");
    expect(c.querySelector("#mf-score .nx-rank, #mf-score .nx-facts")).toBeNull();
    expect(c.querySelector("#mf-score .lp-sh-cap")!.textContent).toContain("31 Dec 2026");
  });
});

describe("fix 6: one company name, CIN and address", () => {
  it("every place that writes the address writes it the same", () => {
    for (const [f, t] of ALL) for (const m of t.matchAll(/P No[^"\n\\]{0,90}?Jabalpur[^"\n\\]{0,40}/g)) expect(m[0].startsWith(REGISTERED.office), `${f}: ${m[0]}`).toBe(true);
    expect(read("src/components/Layout.tsx").match(/\{REGISTERED\.office\}/g)).toHaveLength(2);
    expect(read("src/pages/About.tsx")).toContain("Registered office: {REGISTERED.office}");
  });
});
