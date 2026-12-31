// @vitest-environment jsdom
// Task #624 (the Mutual funds QA audit, part 2: the P2 items). MF-08 scope lines, MF-13 the four letters, MF-15 an inverted return range, MF-16 the
// pager and Back, MF-17 the compare bar, MF-21 deeper falls, MF-23 the section bar, MF-24 the side menu, MF-28 the score screener's rows,
// MF-35 SIP Pulse loading, MF-37 the row buttons' names, MF-38 the option words.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Controls } from "./Controls";
import { optionWords, planWords } from "./Bits";
import { PAGE_DEFAULTS, rememberName, trayName, type ListQuery } from "../lib/mf";
import { sectionOf } from "../lib/navMenu";
import { BACK_PLACE, restorePlace, scrollToUnderBars } from "../lib/keepPlace";
import { FALL_GAP_PP } from "../lib/mfReport";
import { CompareBar } from "../pages/Funds";

const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
afterEach(() => { cleanup(); vi.restoreAllMocks(); localStorage.clear(); sessionStorage.clear(); });

describe("MF-24: the side menu marks Mutual funds on the score screener", () => {
  it("the score screener and its method page belong to the Mutual funds section", () => {
    expect(sectionOf("/fund-score-screener")).toBe("funds");
    expect(sectionOf("/methodology/mf-score")).toBe("funds");
    expect([sectionOf("/funds"), sectionOf("/etfs"), sectionOf("/sip-pulse"), sectionOf("/about")]).toEqual(["funds", "funds", "funds", "help"]);   // 26 Dec 2026: About FinLit is in the side menu's Plans & help
  });
});

describe("MF-37 / MF-38: the plan and option words", () => {
  it("AMFI's long IDCW wording reads as short parts, the frequency kept", () => {
    expect(optionWords("IDCW - Payout & Re-investment of Income Distribution cum capital withdrawal optio")).toBe("IDCW · Payout & Reinvestment");
    expect(optionWords("Monthly IDCW Payout")).toBe("IDCW · Monthly · Payout");
    expect(optionWords("IDCW")).toBe("IDCW");
    expect(optionWords("Growth")).toBe("Growth");
    expect(optionWords("Bonus option")).toBe("Bonus");
  });
  it("the row's compare and wishlist buttons name the plan and option", () => {
    expect(planWords("Regular", "IDCW")).toBe("Regular · IDCW");
    const t = src("mf/FundTable.tsx");
    expect(t).toContain("const baseLabel = (r: FundRow) => `${displayName(r.name)}, ${planWords(r.plan, r.option, r.category)}`;");
    // two rows that still read the same (SBI Liquid Fund's two Regular · Growth schemes) get the scheme code, so no two labels on a page match
    expect(t).toContain("const rowLabel = (r: FundRow) => (seen.get(baseLabel(r))! > 1 ? `${baseLabel(r)}, scheme ${r.code}` : baseLabel(r));");
    expect(t).toContain("aria-label={`Compare ${rowLabel(r)}`}");
    expect(t).toContain('aria-label={`${wish.has(r.code) ? "Remove" : "Add"} ${rowLabel(r)}, ${wish.has(r.code) ? "from" : "to"} your wishlist`}');
  });
});

describe("MF-15: an inverted return range", () => {
  function setup() {
    const set = vi.fn<(p: Partial<ListQuery>) => void>();
    const q: ListQuery = { ...PAGE_DEFAULTS };   // the list as it opens: no filter set
    render(<MemoryRouter><Controls q={q} text="" onText={() => {}} set={set} loading={false} part="rest" /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: /Return range/ }));
    return set;
  }
  it("50 to 10 is not applied, and the boxes say why", () => {
    const set = setup();
    const lo = screen.getAllByLabelText(/at least/)[0], hi = screen.getAllByLabelText(/at most/)[0];
    fireEvent.change(lo, { target: { value: "50" } }); fireEvent.change(hi, { target: { value: "10" } }); fireEvent.blur(hi);
    expect(set).not.toHaveBeenCalled();
    expect(screen.getByRole("alert").textContent).toMatch(/“From” is above “to”/);
    expect(lo.getAttribute("aria-invalid")).toBe("true");
  });
  it("a range put right is applied, both ends at once", () => {
    const set = setup();
    const lo = screen.getAllByLabelText(/at least/)[0], hi = screen.getAllByLabelText(/at most/)[0];
    fireEvent.change(lo, { target: { value: "10" } }); fireEvent.change(hi, { target: { value: "50" } }); fireEvent.blur(hi);
    expect(set).toHaveBeenCalledWith(expect.objectContaining({ max1y: "50", min1y: "10" }));
    expect(screen.queryByRole("alert")).toBeNull();
  });
  it("the filters' Clear link keeps its place while nothing is set", () => {
    setup();
    const clear = screen.getByText(/^Clear 1 filter$/, { selector: "button" });
    expect(clear.hasAttribute("data-idle")).toBe(true); expect(clear.getAttribute("tabindex")).toBe("-1");
  });
});

describe("MF-16: page changes and Back", () => {
  it("the pager scrolls to the table, not the page top", () => {
    expect(src("pages/Funds.tsx")).toContain('scrollToUnderBars(document.querySelector(".mf-tablecard"))');
    const to = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    Object.defineProperty(window, "scrollY", { value: 2000, configurable: true });
    const el = document.createElement("div"); el.getBoundingClientRect = () => ({ top: -500 } as DOMRect);
    scrollToUnderBars(el);
    expect(to).toHaveBeenCalledWith({ top: 2000 - 500 - 0 - 8 });
  });
  it("Back to a Mutual funds page puts it where it was left; other pages are left alone", () => {
    expect(BACK_PLACE.test("/funds")).toBe(true); expect(BACK_PLACE.test("/funds/119771")).toBe(true); expect(BACK_PLACE.test("/dashboard")).toBe(false);
    const to = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
    sessionStorage.setItem("finlit-place:k1", "1566");
    expect(restorePlace("/funds", "k1")).toBe(true); expect(to).toHaveBeenCalledWith({ top: 1566 });
    expect(restorePlace("/dashboard", "k1")).toBe(false);
    expect(restorePlace("/funds", "none")).toBe(false);
  });
  it("the page's own history entry is set to manual scroll while it is open, so the browser does not move it after", () => {
    expect(src("lib/keepPlace.ts")).toContain('window.history.scrollRestoration = "manual"');
  });
});

describe("MF-17: the compare bar", () => {
  it("names are kept with the tray (across visits), plan included, each with its own remove button", () => {
    rememberName(120334, "Parag Parikh Flexi Cap Fund · Direct · Growth");
    expect(JSON.parse(localStorage.getItem("finlit-mf-compare-names-v1")!)["120334"]).toMatch(/Direct/);
    const off = vi.fn();
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });   // task #697: the bar looks up the names it does not have (none here: the link stays)
    render(<QueryClientProvider client={qc}><MemoryRouter><CompareBar tray={[120334, 999]} onClear={() => {}} onOpen={() => {}} onRemove={off} /></MemoryRouter></QueryClientProvider>);
    expect(screen.getByText("Parag Parikh Flexi Cap Fund · Direct · Growth")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Fund 999" }).getAttribute("href")).toBe("/funds/999");   // never a bare "Scheme 999"
    fireEvent.click(screen.getByRole("button", { name: "Remove Parag Parikh Flexi Cap Fund · Direct · Growth from the comparison" }));
    expect(off).toHaveBeenCalledWith(120334);
  });
  it("names kept for one visit before are still read", () => {
    sessionStorage.setItem("finlit-mf-compare-names-v1", JSON.stringify({ 5: "Old Fund" }));
    expect(trayName(5)).toBe("Old Fund");
  });
});

describe("MF-21: deeper falls", () => {
  it("needs half a percentage point as well as a fifth, and shows two decimals when one would hide the gap", () => {
    expect(FALL_GAP_PP).toBe(0.5);
    const t = src("lib/mfReport.ts");
    expect(t).toContain("if (rel < 0.8 && gap)"); expect(t).toContain("else if (rel > 1.2 && gap)");
    expect(t).toContain("const dp = pctU(g.fall, 1) === pctU(g.fallMedian, 1) ? 2 : 1;");
  });
  it("a point alone fills its row on wider screens", () => {
    expect(src("styles/mfaudit624b.css")).toMatch(/\.msr \.msr-glance > button \{ flex: 1 1 calc\(\(100% - 24px\) \/ 3\)/);
  });
});

describe("MF-08, MF-13, MF-23, MF-28, MF-35", () => {
  it("MF-08: each overview line names its scope", () => {
    const t = src("mf/Summary.tsx");
    expect(t).toContain("a year on this page"); expect(t).toContain("on this page` :"); expect(t).toContain(" · On this page</>");
  });
  it("MF-13: P R C Q are spelled out; each part's note opens the site's shared box (task #696: beside the letters it was covered by the NAV column)", () => {
    expect(src("pages/Funds.tsx")).toContain("<b>P</b> Performance · <b>R</b> Risk · <b>C</b> Cost · <b>Q</b> Quality");
    expect(src("styles/mfaudit624b.css")).not.toMatch(/\.mfs-part\[data-tip\]/);
    expect(src("mf/ScoreCell.tsx")).toContain("partPop(p.key, p.name, parts[p.key], scores?.[p.key])");
  });
  it("MF-23: the picked section is held until the reader scrolls", () => {
    const t = src("mf/report/FundReport.tsx");
    expect(t).toContain("if (hold.current) return;"); expect(t).toContain('for (const t of ["wheel", "touchstart", "keydown"] as const) addEventListener(t, mine');
  });
  it("MF-28: the score screener names the plan under each fund, in title case", () => {
    const t = src("pages/FundScoreScreener.tsx");
    expect(t).toContain("{fundListName(it.name)}</Link><small>{[it.amc?.replace(/\\s*mutual fund\\s*$/i, \"\"), planOf(it)].filter(Boolean).join(\" · \")}</small>");
  });
  it("MF-35: SIP Pulse says what is loading", () => {
    expect(src("sippulse/SipPulse.tsx")).toContain("<InlineLoading>Loading SIP data…</InlineLoading>");
  });
});
