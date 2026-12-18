// @vitest-environment jsdom
// Task #243 round 3b (screeners pack v4, sections 2 to 4): the Sectors tab (Advanced only) with its intro and i, the Sector reading columns behind their switch,
// "Industry ahead and gaining" and "Peer leaders only" in More filters, and the industry board (its counts add up to the list; a chip narrows it).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useState } from "react";
import { FilterChips, FilterMenus, IndustryBoard } from "./ScreenParts";
import { GROUP_TIP, listColumns } from "./ScreenView";
import { COLS_START, SECTOR_KEYS } from "../../../lib/screenCols";
import { ScreensStrip } from "./ScreensStrip";
import { INFO, INFO_BAND_SECTOR, INFO_BOARD } from "./PsxInfo";
import { NO_BAR, barCount, barParams, type BarFilter, type BoardChip, type PresetColumn, type PresetDetail, type PresetGroup } from "../../../lib/presets";

vi.mock("../../../lib/ui", () => ({ useUI: () => ({ upgrade: vi.fn(), has: () => true, toast: vi.fn() }) }));
afterEach(cleanup);

const BOARD: BoardChip[] = [
  { slug: "banks", name: "Banks", n: 3, corner: "ahead_gaining", rotation: "Ahead and gaining", pulse: "Rising together", pulseCode: "confirmed" },
  { slug: "power", name: "Power", n: 2, corner: "behind_gaining", rotation: "Behind but gaining", pulse: "Sold off", pulseCode: "washout" },
  { slug: null, name: "No sector reading", n: 1, corner: null, rotation: null, pulse: null, pulseCode: null },
];
const D = { facets: { sizes: {}, sectors: [], strong: 0, strongOnly: 0, anyRating: 6, new: 0, ahead: 0, nse: 6, bse: 0, fno: 2, liquid: 4, sag: 3, plead: 4 } } as unknown as PresetDetail;

describe("More filters: Industry ahead and gaining, Peer leaders only (Advanced only)", () => {
  function F() {
    const [b, setB] = useState<BarFilter>(NO_BAR);
    return <MemoryRouter><FilterMenus d={D} f={{ bar: b, set: setB }} onAddRule={() => {}} /><FilterChips f={{ bar: b, set: setB }} /><output data-testid="p">{barParams(b).join("&")}</output></MemoryRouter>;
  }
  it("both sit after Liquid only with their counts; each shows as a chip and goes in the address", () => {
    render(<F />);
    fireEvent.click(screen.getByRole("button", { name: /More filters/ }));
    const names = screen.getAllByRole("checkbox").map((c) => c.closest("label")!.querySelector("b")!.textContent);
    expect(names.slice(2, 6)).toEqual(["F&O stocks only", "Liquid only", "Industry ahead and gaining", "Peer leaders only"]);
    expect(screen.getByRole("checkbox", { name: /Industry ahead and gaining/ }).closest("label")!.textContent).toContain("3");
    fireEvent.click(screen.getByRole("checkbox", { name: /Industry ahead and gaining/ }));
    fireEvent.click(screen.getByRole("checkbox", { name: /Peer leaders only/ }));
    const chips = screen.getByRole("group", { name: "Filters on" });
    expect(within(chips).getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["Remove Industry ahead and gaining", "Remove Peer leaders only", null]);
    expect(screen.getByTestId("p").textContent).toBe("sag=1&plead=1");
    fireEvent.click(within(chips).getByRole("button", { name: "Remove Peer leaders only" }));
    expect(screen.getByTestId("p").textContent).toBe("sag=1");
  });
});

describe("The industry board", () => {
  function B() {
    const [b, setB] = useState<BarFilter>(NO_BAR);
    return <><IndustryBoard board={BOARD} on={b.ind?.slug ?? null} onPick={(c) => setB({ ...b, ind: !c.slug || b.ind?.slug === c.slug ? null : { slug: c.slug, name: c.name } })} />
      <FilterChips f={{ bar: b, set: setB }} /><output data-testid="p">{barParams(b).join("&")}</output><output data-testid="n">{barCount(b)}</output></>;
  }
  it("task #325 D2 (file 25, row 6): one row, a chip per industry with its count, its readings on hover and behind the i; the counts add up to the list", () => {
    render(<B />);
    const g = screen.getByRole("group", { name: "Industries on this list: 3, 6 companies" });
    expect(g.querySelector(".psx-optk")!.textContent).toBe("Industries on this list 3");
    const chips = within(g).getAllByRole("button").filter((b) => b.classList.contains("psx3-ind1"));
    expect(chips.map((c) => c.textContent)).toEqual(["Banks3", "Power2", "No sector reading1"]);
    expect(chips.map((c) => c.getAttribute("title"))).toEqual(["Ahead and gaining · Rising together", "Behind but gaining · Below trend", null]);
    expect((chips[2] as HTMLButtonElement).disabled).toBe(true);
    expect(within(g).queryByRole("button", { name: /more/ })).toBeNull();          // three industries: no "+N more"
    fireEvent.click(within(g).getByRole("button", { name: "About Industries on this list" }));
    expect(screen.getByRole("note").textContent).toContain("Banks: Ahead and gaining · Rising together");
    expect(INFO_BOARD).toMatch(/Ahead and gaining.*Behind and slowing.*Below trend.*Bouncing back.*Bouncing back after a deep fall.*Rising together.*Losing steam/);
  });
  it("past six industries, the rest sit under '+N more'; picking one there filters the list and names it on the button", () => {
    const many: BoardChip[] = Array.from({ length: 9 }, (_, k) => ({ slug: "i" + k, name: "Industry " + k, n: 9 - k, corner: null, rotation: "Ahead and gaining", pulse: null, pulseCode: null }));
    function M() { const [on, setOn] = useState<string | null>(null); return <IndustryBoard board={many} on={on} onPick={(c) => setOn(on === c.slug ? null : c.slug)} />; }
    render(<M />);
    const g = screen.getByRole("group", { name: /Industries on this list: 9/ });
    expect(within(g).getAllByRole("button").filter((b) => b.classList.contains("psx3-ind1"))).toHaveLength(6);
    // task #659 (fault 51): "Show all 9" in place of "+3 more", then every industry as a chip
    fireEvent.click(within(g).getByRole("button", { name: "Show all 9" }));
    fireEvent.click(within(g).getByRole("button", { name: /Industry 7/ }));
    expect(within(g).getByRole("button", { name: /Industry 7/ }).className).toContain("is-on");
  });
  it("picking a chip narrows the list and shows a filter chip; picking it again or Clear all removes it", () => {
    render(<B />);
    fireEvent.click(screen.getByRole("button", { name: /^Power/ }));
    expect(screen.getByRole("button", { name: /^Power/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByTestId("p").textContent).toBe("ind=power");
    expect(screen.getByRole("group", { name: "Filters on" }).textContent).toContain("Industry: Power");
    fireEvent.click(screen.getByRole("button", { name: /^Power/ }));
    expect(screen.getByTestId("p").textContent).toBe("");
    fireEvent.click(screen.getByRole("button", { name: /^Banks/ }));
    fireEvent.click(within(screen.getByRole("group", { name: "Filters on" })).getByRole("button", { name: "Clear all" }));
    expect(screen.getByTestId("n").textContent).toBe("0");
  });
});

describe("Sector reading columns", () => {
  const C = (key: string, band: string, format = "text"): PresetColumn => ({ key, label: key, format: format as PresetColumn["format"], band });
  const cols = [C("price", "Price & size", "num2"), C("prism_final", "FinLit Prism", "score"), C("sr_industry", "Sector reading"), C("sr_rotation", "Sector reading"),
    C("sr_pulse", "Sector reading"), C("sr_peer", "Sector reading"), C("sr_tailwinds", "Sector reading"), C("momentum", "This screen", "num1")];
  it("off by default; Columns adds each one alone (task #555, A8); a Sectors list shows the five as its own; each has an i; Tailwinds' i says it counts facts", () => {
    expect(listColumns(cols, COLS_START, { past: false }).map((c) => c.key)).toEqual(["price", "prism_final", "momentum"]);
    expect(listColumns(cols, { ...COLS_START, on: ["rot"] }, { past: false }).map((c) => c.key)).toEqual(["price", "prism_final", "sr_rotation", "momentum"]);
    expect(listColumns(cols, COLS_START, { past: false, own: SECTOR_KEYS }).map((c) => c.key)).toEqual(["price", "prism_final", "sr_industry", "sr_rotation", "sr_pulse", "sr_peer", "sr_tailwinds", "momentum"]);
    for (const k of ["sr_industry", "sr_rotation", "sr_pulse", "sr_peer", "sr_tailwinds", "sr_flag", "sr_q6m_name", "sr_rank_4w", "sr_setups"]) expect(INFO[k], k).toBeTruthy();
    expect(INFO.sr_tailwinds).toMatch(/counts facts; it is not a score and not a view/);
    expect(INFO_BAND_SECTOR).toMatch(/daily sector run \(daily since 5 Dec\)/);
  });
  it("the band heading is blue (both themes), with no date (task #555, A3); no advice in any of the new words", () => {
    const css = readFileSync(resolve(process.cwd(), "src/styles/screens243.css"), "utf8");
    expect(css).toMatch(/\.psx3-g-sector, \.psx3-g-discover \{ color: #1F5FA8;/);      // task #325 D2: From Discover shares the blue (never on the same screen)
    expect(css).toMatch(/:root\[data-theme="dark"\] \.psx3-g-sector/);
    const view = readFileSync(resolve(process.cwd(), "src/components/screener/presets/ScreenView.tsx"), "utf8");
    expect(view).toContain('sector: "Sector reading"');
    expect(GROUP_TIP.sector).toBe("Each company's industry as Sector Pulse and Sector Rotation read it, and how the company compares with its peers. These come from the daily sector run (daily since 5 Dec).");   // task #659 (fault 53)
    const words = [INFO_BAND_SECTOR, INFO_BOARD, ...Object.values(GROUP_TIP), ...["sr_industry", "sr_rotation", "sr_pulse", "sr_peer", "sr_tailwinds", "sr_flag", "sr_setups"].map((k) => INFO[k])].join(" ");
    expect(words).not.toMatch(/\b(buy|sell(?!-off)|hold|avoid|best|target|accumulate|reduce|top pick)\b/i);   // "a sell-off" (the pack Pulse words, task 258) describes a fall, not advice
  });
});

describe("The Sectors tab", () => {
  const P = (id: string, name: string) => ({ id, name, group: "sectors", cardText: "", count: 4, status: "live", chips: [], howItWorks: [], locked: false, tab: "advanced" as const });
  const SECTORS: PresetGroup = { id: "sectors", name: "Sectors", featured: true, isNew: true, intro: "Screens that read each company's industry.",
    about: { shows: "Sector Rotation places each industry against the average industry.", use: ["One", "Two", "Three"] }, presets: [P("sector-leaders-leading", "Leaders in leading sectors")] as never };
  const TOP: PresetGroup = { id: "top-rated", name: "Top rated", featured: true, presets: [P("highest-rated-large", "Highest-rated large caps")] as never };
  const route = (groups: PresetGroup[]) => ({ id: null, tab: "advanced", groups, list: { data: { asOf: "2026-11-19" }, isError: false, isLoading: false }, choose: vi.fn() }) as never;
  it("is the fifth featured tab, framed in gold (no crown, task #542) and marked New; its intro sits behind the i of its hint line (task #659)", () => {
    render(<ScreensStrip route={route([TOP, SECTORS])} />);
    const tab = screen.getByRole("tab", { name: /Sectors/ });
    expect(tab.className).not.toContain("is-feat");      // task #659 (faults 31, N14): one style for every group button
    expect(tab.querySelector(".rms-newtab")!.textContent).toBe("New");
    expect(tab.querySelector(".rms-shine, svg")).toBeNull();
    fireEvent.click(tab);
    // task #659 (A3, A6): less text on the page: the group's intro sits behind the (i) at the end of its one-line hint
    expect(document.querySelector(".rms-intro")).toBeNull();
    expect(document.querySelector(".p1-hint")!.textContent).toContain("Sectors");
    fireEvent.click(screen.getByRole("button", { name: "About Sectors" }));
    expect(screen.getByRole("note").textContent).toContain("Screens that read each company's industry.");
    expect(screen.getByRole("note").textContent).toContain("What it shows");
    fireEvent.click(screen.getByRole("tab", { name: /Top rated/ }));
    expect(screen.queryByRole("button", { name: "About Sectors" })).toBeNull();
  });
});
