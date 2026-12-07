// @vitest-environment jsdom
// Task #579, Global Desk Part 5 (docs/WORLD.md): the coverage-and-tone strip on /world/sources, inside the topic "How widely a story is covered".
// It shows one driver at a time (the one furthest above its usual coverage first): the latest complete day's articles, outlets, average tone and
// tone spread, today so far with the files read, the comparison with its 30-day average (or why there is none), a 30-day bar line with a label for
// screen readers, the credit line and the describe-only line. The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WorldSourcesPage } from "../../pages/WorldSources";
import { Sparkline } from "./Sparkline";
import { compareText, dayText, pickDriver, toneText, type ToneDriver, type WorldSource, type WorldTone } from "../../lib/world";

const CREDIT = "Computed by FinLit from the GDELT Project's 15-minute Global Knowledge Graph files (English and translingual), https://www.gdeltproject.org/.";
const DOC = "Source: the GDELT Project's DOC 2.0 API (https://www.gdeltproject.org/), English-language articles.";
const DISC = "Describes news coverage only; not a recommendation. Information only, not investment advice.";
const fig = (day: string, articles: number, sources: number, tone: number | null, spread: number | null, tl = 0) =>
  ({ day, articles, sources, otherLanguages: tl, tone, spread });
const spark = (n: number[]): [string, number, number | null][] => n.map((v, i) => [`2026-11-${String(7 + i).padStart(2, "0")}`, v, v ? -1 : null]);
const D = (o: Partial<ToneDriver>): ToneDriver => ({ code: "x", name: "X", family: "f", what: "", today: fig("2026-12-07", 0, 0, null, null), latest: null,
  basis: null, avg30: null, ratio: null, historyDays: 0, tonePct: null, spark: [], ...o });
const OIL = D({ code: "crude-oil", name: "Crude oil", family: "commodity", what: "Brent and WTI crude prices",
  today: fig("2026-12-07", 41, 30, -2.14, 3.1), latest: fig("2026-12-06", 212, 140, -1.83, 2.46, 37), basis: "files", avg30: 101.5, ratio: 2.09,
  historyDays: 29, tonePct: 35, spark: spark([90, 0, 110, 95, 120, 212]) });
const RBI = D({ code: "rbi-policy", name: "RBI policy", family: "rates", what: "The RBI's repo rate and liquidity",
  today: fig("2026-12-07", 3, 3, 0.5, 0.4), latest: fig("2026-12-06", 18, 15, 1.27, 1.9), basis: null, historyDays: 3, spark: spark([10, 12, 18]) });
const GAS = D({ code: "gas-lng", name: "Natural gas and LNG", family: "commodity", what: "Gas prices", today: fig("2026-12-07", 5, 4, -0.2, 1.0),
  latest: fig("2026-12-06", 20, 18, -0.6, 2.0), basis: "doc", avg30: 400, ratio: 0.8, historyDays: 3, doc: { day: "2026-12-06", articles: 320, tone: -0.9 },
  spark: spark([380, 420, 320]) });
const TONE: WorldTone = { drivers: [RBI, OIL, GAS], asOf: "2026-12-07T06:00:00+00:00", lastFile: "2026-12-07T05:45:00+00:00",
  files: { day: "2026-12-07", en: 46, tl: 41, expected: 96 }, complete: 90, historyDays: 30, credit: CREDIT, docCredit: DOC,
  about: "Articles: news articles GDELT saw that name the driver or company.", disclaimer: DISC };
const SRC: WorldSource = { id: "gdelt-gkg-en", name: "GDELT Global Knowledge Graph (English)", kind: "dataset", uses: ["coverage"], region: "GLOBAL",
  homepage: "https://www.gdeltproject.org/", method: "Bulk file (zip)", refresh: "Every 15 minutes", delay: "About 15 minutes", limits: "", attribution: CREDIT,
  note: "", part: 5, status: "active", health: "ok", inUse: true, lastSuccess: null, newestItem: null, topic: "coverage-gdelt", priority: 1 };
const data = vi.hoisted(() => ({ tone: null as unknown, fail: false }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real, apiGet: async (path: string) => {
    if (path.startsWith("/api/world/tone")) {
      if (data.fail) throw new real.ApiError(503, { status: "updating" } as never);
      return data.tone;
    }
    return { sources: [SRC], count: 1, active: 1, aiNote: "", disclaimer: "Information only, not investment advice.", asOf: "2026-12-07T00:00:00Z",
      topics: [{ id: "coverage-gdelt", name: "How widely a story is covered", line: "How many outlets carry a story, and in what tone", area: "news", serving: SRC.id, sources: [SRC.id] }],
      areas: [{ id: "news", name: "News coverage", line: "The press" }] };
  } };
});
afterEach(() => { cleanup(); data.tone = TONE; data.fail = false; });
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
data.tone = TONE;
const show = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={["/world/sources"]}><WorldSourcesPage /></MemoryRouter>
  </QueryClientProvider>);
const strip = async () => {
  const card = (await screen.findByRole("heading", { level: 4, name: "How widely a story is covered" })).closest("li")!;
  return within(card).findByRole("region", { name: "Coverage and tone" });
};
const fact = (s: HTMLElement, label: string) => within(s).getByText(label, { selector: "dt" }).parentElement!.querySelector("dd")!.textContent;

describe("coverage-and-tone strip (task #579)", () => {
  it("sits in its topic's card, spanning the row, and opens on the driver furthest above its usual coverage", async () => {
    show();
    const s = await strip();
    expect(s.closest("li")!.className).toContain("wd-topic-wide");
    expect((within(s).getByRole("combobox", { name: "Driver" }) as HTMLSelectElement).value).toBe("crude-oil");
    expect(within(s).getByText("Brent and WTI crude prices")).toBeTruthy();
    expect(within(s).getByText("6 Dec, the latest complete day (IST)")).toBeTruthy();
    expect(fact(s, "Articles")).toBe("212");
    expect(within(s).getByText("37 translated")).toBeTruthy();
    expect(fact(s, "Outlets")).toBe("140");
    expect(fact(s, "Average tone")).toBe("−1.8");
    expect(fact(s, "Tone spread")).toBe("±2.5");
    expect(s.textContent).toContain("Coverage 2.1× its 30-day average of 101.5 articles a day. Its tone is above that of 35% of its earlier complete days.");
    expect(s.textContent).toContain("Today so far: 41 articles from 30 outlets, tone −2.1 · 46 of 96 English files read today, 41 translated.");
    const bars = within(s).getByRole("img");
    expect(bars.getAttribute("aria-label")).toBe("Articles a day: 6 days from 7 Nov to 12 Nov; 212 articles on the last day, the most 212 articles a day.");
    expect(bars.querySelectorAll("rect")).toHaveLength(6);
    expect(bars.querySelectorAll("rect.wd-spark-last")).toHaveLength(1);
    expect(bars.querySelectorAll("rect.wd-spark-0")).toHaveLength(1);       // a day with no article is drawn, not left out
    expect(s.textContent).toContain(CREDIT + " Newest file read: 7 Dec, 11:15 IST.");
    expect(s.textContent).toContain(DISC);
    expect(within(s).getByText("What these figures mean")).toBeTruthy();
  });

  it("switches driver, and says why there is no comparison yet", async () => {
    show();
    const s = await strip();
    fireEvent.change(within(s).getByRole("combobox", { name: "Driver" }), { target: { value: "rbi-policy" } });
    expect(fact(s, "Articles")).toBe("18");
    expect(fact(s, "Average tone")).toBe("+1.3");
    expect(s.textContent).toContain("No 30-day comparison yet: it needs at least 7 complete days, and there are 3 so far.");
    expect(within(s).queryByText(/translated$/, { selector: "span" })).toBeNull();
  });

  it("names the DOC API when its daily counts stand in for the comparison", async () => {
    show();
    const s = await strip();
    fireEvent.change(within(s).getByRole("combobox", { name: "Driver" }), { target: { value: "gas-lng" } });
    expect(s.textContent).toContain("Coverage on 6 Dec 0.8× its 30-day average of 400 articles a day (from the GDELT DOC API's daily counts while FinLit's own file counts build up).");
    expect(s.textContent).toContain(`${CREDIT} Comparison: ${DOC}`);
    expect(within(s).getByRole("img").getAttribute("aria-label")).toMatch(/^Articles a day \(GDELT DOC API\): 3 days/);
  });

  it("before a complete day it shows today so far, and empty and failed answers say so", async () => {
    data.tone = { ...TONE, drivers: [D({ code: "gold", name: "Gold", today: fig("2026-12-07", 4, 4, 0.2, 0.1) })], lastFile: null };
    show();
    let s = await strip();
    expect(within(s).getByText("Today so far (IST, 7 Dec)")).toBeTruthy();
    expect(fact(s, "Articles")).toBe("4");
    expect(s.textContent).toContain("No complete day yet: a day counts once at least 90 of GDELT's 96 files for it are read.");
    expect(s.textContent).toContain("46 of 96 English files read today, 41 translated.");
    expect(within(s).queryByRole("img")).toBeNull();                          // one point is no line
    cleanup();
    data.tone = { ...TONE, drivers: [] };
    show();
    const card = (await screen.findByRole("heading", { level: 4, name: "How widely a story is covered" })).closest("li")!;
    expect(await within(card).findByText("No coverage counted yet. The first figures appear within 15 minutes of the job's first run.")).toBeTruthy();
    cleanup();
    data.fail = true;
    show();
    const card2 = (await screen.findByRole("heading", { level: 4, name: "How widely a story is covered" })).closest("li")!;
    expect(await within(card2).findByText("Coverage figures could not be loaded just now. Please try again shortly.")).toBeTruthy();
  });

  it("formats and picks in plain words that describe, never advise", () => {
    expect(toneText(1.27)).toBe("+1.3");
    expect(toneText(-0.04)).toBe("−0.0");
    expect(toneText(0)).toBe("0.0");
    expect(toneText(null)).toBe("–");
    expect(dayText("2026-12-06")).toBe("6 Dec");
    expect(pickDriver([RBI, OIL, GAS])).toBe("crude-oil");
    expect(pickDriver([RBI, D({ code: "z", latest: fig("2026-12-06", 50, 9, 0, 0) })])).toBe("z");     // no ratio: the most covered
    expect(pickDriver([])).toBe("");
    expect(compareText(D({ basis: "files", avg30: 0, ratio: null, historyDays: 12, latest: fig("2026-12-06", 0, 0, null, null) })))
      .toBe("No articles on any of the days it is compared with.");
    const words = [OIL, RBI, GAS].map((x) => compareText(x)).join(" ") + TONE.about + DISC;
    expect(words).not.toMatch(/\b(buy|sell|hold|accumulate|avoid|target|best|bullish|bearish|opportunity)\b/i);
  });

  it("the Sparkline is a reusable daily line: one bar a day, nothing for a single day, its figures in the label", () => {
    const { container } = render(<Sparkline points={[["2026-12-01", 3], ["2026-12-02", 0], ["2026-12-03", 9]]} label="Mentions a day" unit="mentions" className="x-rail" />);
    const fig = container.querySelector("figure.wd-spark.x-rail")!;
    expect(fig.querySelectorAll("rect")).toHaveLength(3);
    expect(fig.querySelector("svg")!.getAttribute("aria-label")).toBe("Mentions a day: 3 days from 1 Dec to 3 Dec; 9 mentions on the last day, the most 9 mentions a day.");
    expect(fig.querySelector("figcaption")!.textContent).toBe("1 DecMentions a day3 Dec");
    cleanup();
    expect(render(<Sparkline points={[["2026-12-01", 3]]} label="One" />).container.innerHTML).toBe("");
  });

  it("keeps the site's type scale and corners (styles/world.css wd-cv rules)", () => {
    const css = readFileSync(join(__dirname, "../../styles/world.css"), "utf8");
    const rules = [...css.matchAll(/\.wd-(cv|spark)[^{]*\{([^}]*)\}/g)].map((m) => m[2]).join("\n");
    expect(rules).toContain("font-size");
    for (const [, v] of rules.matchAll(/font-size:\s*([^;]+);/g)) expect(v).toMatch(/^var\(--fs-(12|13|14|16|20)\)$/);
    for (const [, v] of rules.matchAll(/border-radius:\s*([^;]+);/g)) expect(v).toMatch(/^var\(--(r-ctl|r-card|ui-r-pill|ui-r-mark)\)$/);
  });
});
