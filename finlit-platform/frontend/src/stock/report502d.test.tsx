// @vitest-environment jsdom
// Task #502 (dev pack 44, Part D follow-up, "D-sections"): R6, R11, R12, R13, R14, R15, R19, R20, R21 on the company report.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import type { Events, Ratios } from "../lib/api";
import { METERS, Meter, levelRange } from "./Sections3";
import { NewsSection } from "./NewsSection";
import { PlfSlot } from "./PlFlagsLayer";
import { marketCapLine, marketCapShort } from "../lib/scoreBands";

const read = (p: string) => readFileSync(join(__dirname, "..", p), "utf8");
const ratios = (latest: Record<string, { value: number; unit: string | null; period: string }>): Ratios =>
  ({ latest: Object.fromEntries(Object.entries(latest).map(([k, x]) => [k, { ...x, label: k.toUpperCase(), better: null, group: null }])), glossary: {}, history: { periods: [], rows: {} } } as unknown as Ratios);
const meter = (key: string) => METERS.find((m) => m.key === key)!;

describe("R6, 08 Ratios: outcome words in the pill, the level in the line under it", () => {
  it("the same level word no longer means opposite things: ROE and ROCE low read Weak, Debt/equity low reads Strong", () => {
    const r = ratios({ roe: { value: 8.69, unit: "%", period: "TTM" }, roce: { value: 9.1, unit: "%", period: "TTM" }, debt_to_equity: { value: 0.41, unit: "x", period: "TTM" } });
    for (const [k, pill, level] of [["roe", "Weak", "Level: low, under 10.00%"], ["roce", "Weak", "Level: low, under 10.00%"], ["debt_to_equity", "Strong", "Level: low, under 0.50×"]] as const) {
      const { container, unmount } = render(<Meter m={meter(k)} r={r} on={false} onSel={() => {}} />);
      expect(container.querySelector(".mtr-pill")!.textContent).toBe(pill);
      expect(container.querySelector(".mtr-lv")!.textContent).toBe(level);
      unmount();
    }
    expect(meter("roe").outcome).toEqual(["Weak", "Comfortable", "Strong"]);
    expect(meter("debt_to_equity").outcome).toEqual(["Strong", "Comfortable", "Weak"]);
  });
  it("valuation and yield keep their level words (a price level has no outcome of its own) and no level line", () => {
    const r = ratios({ pe: { value: 22.23, unit: "x", period: "As of 02 Dec 2026" } });
    const { container } = render(<Meter m={meter("pe")} r={r} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-pill")!.textContent).toBe("Moderate");
    expect(container.querySelector(".mtr-lv")).toBeNull();
    for (const k of ["pe", "pb", "dividend_yield"]) expect(meter(k).outcome).toBeUndefined();
  });
  it("the level ranges read in the ratio's own unit", () => {
    expect(levelRange(meter("roe"), 1, "%")).toBe("10.00% to 15.00%");
    expect(levelRange(meter("debt_to_equity"), 2, "x")).toBe("1.50× or more");
  });
  it("no advice words in the pills", () => {
    for (const m of METERS) for (const w of [...m.words, ...(m.outcome ?? [])]) expect(w).not.toMatch(/buy|sell|hold|avoid|best|target/i);
  });
});

describe("R13, 08 Ratios: the date on its own line under the value", () => {
  it("the value holds only the figure; the period is its own line", () => {
    const r = ratios({ pe: { value: 22.23, unit: "x", period: "As of 02 Dec 2026" } });
    const { container } = render(<Meter m={meter("pe")} r={r} on={false} onSel={() => {}} />);
    expect(container.querySelector(".mtr-v")!.textContent).toBe("22.23×");
    expect(container.querySelector(".mtr-v em")).toBeNull();
    expect(container.querySelector(".mtr-as")!.textContent).toBe("As of 2 Dec 2026");   // task #542 item 146: stored text in the house style, no leading zero
    expect(container.querySelector(".mtr-v")!.nextElementSibling!.className).toBe("mtr-as");
  });
});

describe("R12, 04 Quarter, changed by task #725 (change 32): both changes in small type under each latest figure, not two columns of their own", () => {
  const src = read("stock/Sections4.tsx");
  it("the latest heading names the two changes; each latest figure carries them under it; no change columns", () => {
    expect(src).not.toContain('<th className="qtt-c" scope="col">vs last quarter</th>');
    expect(src).toContain('<small className="qtt-subh">change vs last quarter · vs year ago</small>');
    expect(src).toMatch(/<span className="qtt-chgs">\{part\(qoq, "vs last quarter", [^)]*\)\}<i aria-hidden="true">·<\/i>\{part\(yoyC, "vs year ago"/);
  });
  it("a missing change is a dash with its reason, never a blank", () => {
    expect(src).toContain('<span className="faint" title={why} aria-label={`${label}: no figure, ${why}`}>—</span>');
  });
});

describe("R11, the flags bar sits in 04's header row", () => {
  it("04's heading draws the slot on its right, and the bar is drawn into it", () => {
    expect(read("stock/Sections4.tsx")).toContain('aside={<PlfSlot />}');
    const pl = read("stock/PlFlagsLayer.tsx");
    expect(pl).toContain("return slot ? createPortal(barEl, slot) : barEl;");
    expect(read("styles/task502dsec.css")).toMatch(/\.sh-r:has\(> \.plf-slot\)/);
  });
  it("the slot is one element with a fixed id", () => {
    const { container } = render(<PlfSlot />);
    expect(container.querySelector("#plf-slot.plf-slot")).not.toBeNull();
  });
});

describe("R14, show each fact once and link the rest", () => {
  it("one market-cap format on the report: lakh crore", () => {
    expect(marketCapShort(1807541)).toBe("₹18.08 L Cr");
    expect(marketCapLine(1807541)).toBe("Market cap ₹18.08 L Cr · Large cap");
  });
  it("the row of key figures no longer repeats the market cap; 01 no longer repeats it either (task #532, dev-44c P6: the Employees box went too)", () => {
    const hero = read("stock/Hero.tsx"), biz = read("stock/Sections2.tsx");
    expect(hero).toContain('KPI_SPEC.filter(([key]) => key !== "market_cap")');
    expect(hero).toContain('<div className="kpis kpis-7">');
    expect(biz).not.toMatch(/"Market cap", p\.marketCapCr|"NSE code"|"BSE code"/);
    expect(biz).not.toContain('"Employees"');
  });
  it("Discover: the card in 01 does not repeat the header's theme and stage; the header line links to it", () => {
    const d = read("stock/DiscoverThemes.tsx");
    expect(d).toContain("talks most about the main theme in the header line above");
    expect(d).toContain('What it says ↓');
  });
  it("an earnings finding in 02 links to 10 instead of repeating its paragraph", () => {
    expect(read("stock/KeyFindings.tsx")).toContain('i.to === "earnings" ? <p className="kf-ref">The figures and the full reading are in Earnings and cash.');
  });
});

describe("R15, 10 Earnings quality: the verdicts are status pills", () => {
  it("both verdict tiles draw the Six checks' pill, solid, with white text at 4.5:1 or more", () => {
    const src = read("stock/EarningsCash.tsx"), css = read("styles/task502dsec.css");
    expect(src).toContain("<Pill tone={PILL_TONE[verdictTone(pr.verdict)]}>{pr.verdict}</Pill>");
    expect(src).toContain("<Pill tone={PILL_TONE[verdictTone(ok.status)]}>{ok.status}</Pill>");
    expect(css).toContain("--r502-solid-watch: #C2410C;");   // the Six checks' watch colour; the tiles' #EA580C gave white text 3.6:1
  });
});

describe("R19, 09 DuPont: the read and the formula cards first, the tables on demand", () => {
  it("the one-line read comes before the formula cards; the table by year is a closed drop-down", () => {
    const src = read("stock/DuPont.tsx");
    const lead = src.indexOf('className="dp-sum1 dp-lead"'), strip = src.indexOf('className="dp-strip"'), fold = src.indexOf('<details className="dp-fold dp-years xdd">'), table = src.indexOf('<table className="dp-t dp-main-t">');
    expect(lead).toBeGreaterThan(0); expect(strip).toBeGreaterThan(lead); expect(fold).toBeGreaterThan(strip); expect(table).toBeGreaterThan(fold);
    expect(src).not.toMatch(/<details className="dp-fold dp-years xdd" open/);
    expect((src.match(/className="dp-sum1/g) || []).length).toBe(1);   // said once
  });
});

describe("R20, 16 News and filings: the three latest filings inline", () => {
  const e = { announcements: [
    { date: "2026-12-01", time: "18:00", category: "Outcome of Board Meeting", description: "Outcome of board meeting held on 1 Dec", link: "https://nsearchives.nseindia.com/a.pdf" },
    { date: "2026-11-28", time: null, category: "Press Release", description: "Press release on the new plant", link: "https://nsearchives.nseindia.com/b.pdf" },
    { date: "2026-11-20", time: null, category: "Investor Presentation", description: "Investor presentation for Q2", link: null },
    { date: "2026-11-10", time: null, category: "Press Release", description: "An older press release", link: null },
  ] } as unknown as Events;
  it("shows the three newest, with date, group and a link to the filing; the button to the timeline stays", () => {
    render(<MemoryRouter><NewsSection e={e} name="Reliance Industries Ltd" symbol="RELIANCE" /></MemoryRouter>);
    const rows = document.querySelectorAll(".nf-latest3 li");
    expect(rows.length).toBe(3);
    expect(rows[0].querySelector("time")!.getAttribute("datetime")).toBe("2026-12-01");
    expect(rows[0].querySelector("a")!.getAttribute("href")).toBe("https://nsearchives.nseindia.com/a.pdf");
    expect(document.body.textContent).not.toContain("An older press release");
    expect(screen.getByRole("link", { name: /Open filings, news & sentiment/ })).toBeTruthy();
    expect(document.querySelector(".nf-l3-src")!.textContent).toContain("Source: the company's filings with NSE");
  });
});

describe("R21, Prism card: the rating status in the card's header", () => {
  it("the status chip sits in the header next to GOLD and the statement; not as a lone pill under the gauge", () => {
    const src = read("stock/PrismCompare.tsx");
    expect(src).toContain('{st && <span className={"dk-chip pz-status " + st.toLowerCase().replace(" ", "-")}>{STATUS[st]}</span>}');
    expect(src).not.toContain('<div className="dk-chips"><span className={"pz-status "');
  });
});

describe("the new CSS is scoped and uses tokens", () => {
  it("every rule starts with its component's own class", () => {
    const css = read("styles/task502dsec.css").replace(/\/\*[\s\S]*?\*\//g, "");
    for (const sel of css.match(/(^|\n)\s*([^@{}\n][^{}\n]*)\{/g) ?? []) expect(sel.trim()).toMatch(/^(\.mtr|\.qtt-chg|\.ec-tiles|\.biz2|\.kpis\.kpis-7|\.sh-r|\.sh:has|\.plf-slot|\.nf-go-card|\.dp)/);
  });
});
