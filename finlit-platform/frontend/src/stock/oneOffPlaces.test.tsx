// @vitest-environment jsdom
// #2778 (coordinator, 27 Dec 2026): a P/E or ROCE made mostly of one-off items ("most"), or one FinLit can't rebuild ("unproven"), is shown but
// not rated, compared or ranked, in every place the company page shows it; "some" keeps its rating, with the mark leading to its line.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { Ratios } from "../lib/api";
import { METERS, Meter, OneOffLines as OneOffLinesProbe, RatiosSection, sayOf } from "./Sections3";
import { PeerBoxes } from "./pack/PeerBoxes";
import { peNotCompared, peNotComparedWithPast } from "./oneOffMark";

vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: null, planKey: "gold", isAdmin: false, ready: true, plan: "gold", limits: real.LIMITS.gold, seesAll: true, features: [], signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../lib/ui", async (orig) => {
  const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "gold", setPlan: () => undefined, has: () => true, upgrade: () => undefined });
  return { ...(await orig<typeof import("../lib/ui")>()), useUI: ui, useUIMaybe: ui };
});
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);
const meter = (k: string) => METERS.find((m) => m.key === k)!;
const LINE = "One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. Without it, profit before tax would have been a loss of ₹22,740 crore.";
const ratios = (oneOff: Ratios["oneOff"], vh: number[] = [10, 12, 3.15]): Ratios => ({
  meta: { symbol: "IDEA" }, notes: [],
  latest: { pe: { value: 3.15, unit: "x", period: "TTM", label: "P/E", better: "lower", group: "valuation" }, roce: { value: 38.47, unit: "%", period: "FY26", label: "ROCE", better: "higher", group: "returns" } },
  groups: [{ id: "valuation", label: "Valuation", pillar: "v", keys: ["pe"] }, { id: "returns", label: "Returns", pillar: "q", keys: ["roce"] }],
  history: { periods: ["FY25", "FY26"], rows: {} }, valuationHistory: { periods: ["FY24", "FY25", "FY26"], rows: { pe: vh, pb: [], ps: [], average_price: [] } },
  glossary: { pe: { key: "pe", label: "P/E" }, roce: { key: "roce", label: "ROCE" } }, oneOff,
} as unknown as Ratios);
const MOST = { pe: { level: "most" as const, kind: "gain" as const, line: LINE }, roce: { level: "unproven" as const, kind: "gain" as const } };
const SOME = { pe: { level: "some" as const, kind: "gain" as const, line: LINE }, roce: null };

describe("the meters (b): Not rated for most and unproven, rated as before for some", () => {
  it("most: a grey 'Not rated' badge, no knob, no level line, the mark leading to the line", () => {
    const { container } = render(<Meter m={meter("pe")} r={ratios(MOST)} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Not rated");
    expect(container.querySelector(".mtr-bar i")).toBeNull();
    expect(container.querySelector(".mtr")!.classList.contains("mtr-unrated")).toBe(true);
    expect(container.querySelector(".oneoff-mark")!.textContent).toBe("Mostly one-off items ↓");
  });
  it("unproven ROCE: Not rated, no level line, and no mark (it has no line)", () => {
    const { container } = render(<Meter m={meter("roce")} r={ratios(MOST)} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Not rated");
    expect(container.querySelector(".mtr-lv")).toBeNull();
    expect(container.querySelector(".oneoff-mark")).toBeNull();
  });
  it("some: the usual word and knob stay, with the mark", () => {
    const { container } = render(<Meter m={meter("pe")} r={ratios(SOME)} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Low");
    expect(container.querySelector(".mtr-bar i")).not.toBeNull();
    expect(container.querySelector(".oneoff-mark")!.textContent).toBe("One-off items inside ↓");
  });
  it("the plain sentence under the meters says a 'most' P/E is mostly one-off", () => {
    expect(sayOf(meter("pe"), ratios(MOST))).toBe("You pay ₹3.2 for every ₹1 of last year's profit, most of it one-off.");
    expect(sayOf(meter("pe"), ratios(SOME))).toBe("You pay ₹3.2 for every ₹1 the company earns in a year.");
  });
});

const section = (r: Ratios) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><RatiosSection r={r} /></MemoryRouter></QueryClientProvider>);

describe("the ratios section's other places", () => {
  it("(c) the bare P/E row in All ratios today carries the mark", () => {
    section(ratios(MOST));
    fireEvent.click(screen.getByRole("tab", { name: /All ratios today/ }));
    const row = document.getElementById("ratio-pe") ?? [...document.querySelectorAll(".mrow")].find((x) => x.textContent?.includes("P/E"))!;
    expect(row.querySelector(".oneoff-mark")!.textContent).toBe("Mostly one-off items ↓");
  });
  it("(d) Valuation history: 'Versus its history' is not drawn for a most or unproven P/E, and is for some", () => {
    expect(peNotCompared(ratios(MOST))).toBe("Not compared: this P/E is mostly one-off items (see the line under Ratios).");
    expect(peNotCompared(ratios({ pe: { level: "unproven", kind: "gain" } }))).toBe("Not compared: this P/E can't be checked against our statements.");
    expect(peNotCompared(ratios(SOME))).toBeNull();
    section(ratios(MOST));
    expect(document.body.textContent).toContain("Not compared: this P/E is mostly one-off items (see the line under Ratios).");
    expect(document.body.textContent).not.toMatch(/Versus its history[▲▼]/);
    cleanup();
    section(ratios(SOME));
    expect(document.body.textContent).toMatch(/Versus its history▼ \d+% below/);                  // some: compared as before
  });
});

describe("(e, f) the peers boxes: the P/E is marked and not ranked", () => {
  const box = (r: Ratios) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
    <PeerBoxes self="IDEA" selfName="Vodafone Idea Ltd" short="Vodafone Idea" me={{ market_cap: 116468, pe: 3.15, roe: 5 }} ratios={r}
      peers={[{ symbol: "BHARTIARTL", name: "Bharti Airtel", market_cap: 1000000, pe: 40, roe: 20 }, { symbol: "INDUSTOWER", name: "Indus Towers", market_cap: 100000, pe: 12, roe: 25 }]} showScores={false} />
  </MemoryRouter></QueryClientProvider>);
  it("most: the mark beside the company's own P/E and 'Not ranked' in place of its rank", () => {
    const { container } = box(ratios(MOST));
    const tile = [...container.querySelectorAll(".pc54-t")].find((x) => x.textContent?.startsWith("P/E"))!;
    expect(tile.querySelector(".oneoff-mark")!.textContent).toBe("Mostly one-off items ↓");
    expect(tile.querySelector(".pc54-r")!.textContent).toBe("Not ranked");
  });
  it("some: ranked as before, with the mark", () => {
    const { container } = box(ratios(SOME));
    const tile = [...container.querySelectorAll(".pc54-t")].find((x) => x.textContent?.startsWith("P/E"))!;
    expect(tile.querySelector(".pc54-r")!.textContent).not.toBe("Not ranked");
  });
});

describe("#2786: a P/E on the continuing basis (a sold business left out)", () => {
  const LEFT = { pe: null, roce: null, peLeftOut: { kind: "profit" as const, amountCr: 1435.2, period: "the four quarters to Sep 2026",
    line: "Profit from a business it has sold or closed (₹1,435 crore in the four quarters to Sep 2026) is left out of this figure." } };
  it("is rated and compared with its peers, but not with its own past", () => {
    expect(peNotCompared(ratios(LEFT))).toBeNull();
    expect(peNotComparedWithPast(ratios(LEFT))).toBe("Not compared with its own past: a sold business is left out of today's figure.");
    const { container } = render(<Meter m={meter("pe")} r={ratios(LEFT)} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Low");
    expect(container.querySelector(".oneoff-mark")!.textContent).toBe("Sold business left out ↓");
    section(ratios(LEFT));
    expect(document.body.textContent).toContain("Not compared with its own past: a sold business is left out of today's figure.");
  });
  it("in the peers boxes: marked, and ranked", () => {
    const { container } = render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
      <PeerBoxes self="ABB" selfName="ABB India Ltd" short="ABB" me={{ market_cap: 160457, pe: 100.5, roe: 30 }} ratios={ratios(LEFT)}
        peers={[{ symbol: "SIEMENS", name: "Siemens", market_cap: 131412, pe: 89.39, roe: 20 }, { symbol: "BHEL", name: "BHEL", market_cap: 157041, pe: 54.56, roe: 10 }]} showScores={false} />
    </MemoryRouter></QueryClientProvider>);
    const tile = [...container.querySelectorAll(".pc54-t")].find((x) => x.textContent?.startsWith("P/E"))!;
    expect(tile.querySelector(".oneoff-mark")!.textContent).toBe("Sold business left out ↓");
    expect(tile.querySelector(".pc54-r")!.textContent).not.toBe("Not ranked");
  });
});

describe("the carry-over (27 Dec 2026): ROE and the other profit ratios, each on its own base", () => {
  const ROE_LINE = "One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. Without it, profit before tax would have been a loss of ₹22,740 crore.";
  const withRoe = (level: "most" | "some") => {
    const r = ratios({ pe: null, roce: null, ratios: { roe: { level, kind: "gain", line: ROE_LINE }, roa: { level, kind: "gain", line: ROE_LINE } } });
    (r.latest as Record<string, unknown>).roe = { value: 25, unit: "%", period: "TTM", label: "ROE", better: "higher", group: "returns" };
    (r.latest as Record<string, unknown>).roa = { value: 4, unit: "%", period: "TTM", label: "ROA", better: "higher", group: "returns" };
    return r;
  };
  it("a 'most' ROE meter is Not rated with its mark and sentence; 'some' keeps its word", () => {
    const most = render(<Meter m={meter("roe")} r={withRoe("most")} on={false} onSel={() => {}} />).container;
    expect(most.querySelector(".mtr-pill")!.textContent).toBe("Not rated");
    expect(most.querySelector(".oneoff-mark")!.textContent).toBe("Mostly one-off items ↓");
    expect(sayOf(meter("roe"), withRoe("most"))).toBe("It earned ₹25.0 for every ₹100 of shareholders' money, most of it from one-off items.");
    cleanup();
    const some = render(<Meter m={meter("roe")} r={withRoe("some")} on={false} onSel={() => {}} />).container;
    expect(some.querySelector(".mtr-pill")!.textContent).not.toBe("Not rated");
  });
  it("ratios with the same line share one item that names them, and each has its anchor", () => {
    const { container } = render(<OneOffLinesProbe r={withRoe("some")} />);
    const li = container.querySelector(".oneoff-lines li")!;
    expect(li.textContent).toBe(`ROE, ROA ${ROE_LINE}`);
    expect(container.querySelector("#oneoff-roe")).not.toBeNull();
    expect(container.querySelector("#oneoff-roa")).not.toBeNull();
  });
  it("the peers boxes don't rank a 'most' ROE", () => {
    const { container } = render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
      <PeerBoxes self="IDEA" selfName="Vodafone Idea Ltd" short="Vodafone Idea" me={{ market_cap: 116468, pe: 3.15, roe: 25 }} ratios={withRoe("most")}
        peers={[{ symbol: "BHARTIARTL", name: "Bharti Airtel", market_cap: 1000000, pe: 40, roe: 20 }, { symbol: "INDUSTOWER", name: "Indus Towers", market_cap: 100000, pe: 12, roe: 30 }]} showScores={false} />
    </MemoryRouter></QueryClientProvider>);
    const tile = [...container.querySelectorAll(".pc54-t")].find((x) => x.textContent?.startsWith("ROE"))!;
    expect(tile.querySelector(".pc54-r")!.textContent).toBe("Not ranked");
  });
});

describe("a group listing a ratio the report took out (27 Dec 2026, seen on Vodafone Idea's stored report)", () => {
  it("All ratios today shows the ratios that have a figure and never fails on the missing one", () => {
    const r = ratios(null as unknown as Ratios["oneOff"]);
    (r as unknown as { groups: unknown[] }).groups = [{ id: "efficiency", label: "Efficiency", pillar: "x", keys: ["pe", "cash_conversion_cycle"] }];
    section(r);
    fireEvent.click(screen.getByRole("tab", { name: /All ratios today/ }));
    const card = [...document.querySelectorAll(".rg")].find((x) => x.textContent?.includes("Efficiency"))!;
    expect(card.querySelectorAll(".mrow")).toHaveLength(1);
  });
});
