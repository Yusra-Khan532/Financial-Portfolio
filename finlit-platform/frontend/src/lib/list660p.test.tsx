// @vitest-environment jsdom
// Task #660, the list of 28 Dec 2026, part P: faults on a phone.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { useCloseOutside } from "./closeOutside";
import { fundListName } from "./displayName";
import { olderDate } from "./indices";
import { usefulRows } from "./marketEvents";

const src = (f: string) => readFileSync("src/" + f, "utf8");
afterEach(cleanup);

function Two() {
  const [open, setOpen] = useState(false), box = useRef<HTMLDivElement>(null);
  useCloseOutside(open, box, () => setOpen(false));
  return <><button>Filters</button><div ref={box}><button onClick={() => setOpen(!open)}>Columns</button>{open && <ul><li>Price</li></ul>}</div></>;
}

describe("P5: the Columns list", () => {
  it("closes when something else is tapped or focused, and on Escape; a tap inside keeps it open", () => {
    render(<Two />);
    const cols = screen.getByText("Columns"), list = () => screen.queryByText("Price");
    fireEvent.click(cols); fireEvent.pointerDown(list()!); expect(list()).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("Filters")); expect(list()).toBeNull();
    fireEvent.click(cols); fireEvent.focusIn(screen.getByText("Filters")); expect(list()).toBeNull();
    fireEvent.click(cols); fireEvent.keyDown(document, { key: "Escape" }); expect(list()).toBeNull();
  });
  it("both screeners use it, with a Done button", () => {
    for (const f of ["pages/ScreenerPro.tsx", "pages/ScreenerLite.tsx"]) expect(src(f), f).toMatch(/useCloseOutside\(colMenu, colBox[\s\S]*onClick=\{\(\) => setColMenu\(false\)\}>Done</);
  });
});

describe("the rest of the phone list", () => {
  it("P3: one shared rule turns the iPhone's own look off for every date box and keeps it inside its card", () => {
    expect(src("styles/site.css")).toMatch(/^input\[type="date"\] \{ -webkit-appearance: none; appearance: none; display: block; box-sizing: border-box; min-width: 0; max-width: 100%;/m);
  });
  it("P4: the sector search box has 16 px text on a phone, and its list opens below it", () => {
    expect(src("sectorPages/sector-pages-site.css")).toMatch(/\(max-width:760px\),\(pointer:coarse\) \{[^}]*\.find input \{\s*font-size: var\(--fs-16\) !important;\s*\}[^}]*\.find \.flist \{\s*top: calc\(100% \+ 6px\);/);
  });
  it("P8: the chosen companies are listed once, with a drawn cross, and one Prism number", () => {
    const p = src("pages/Compare.tsx");
    expect(p).toContain("<CompareBar chipsBelow={showPeer}");
    expect(p).toMatch(/className=\{"cmp-chip c" \+ i\}[\s\S]{0,400}<CrossMark \/><\/button>/);
    expect(p).not.toContain("<Ring v={");
  });
  it("P15: no Ctrl K on a touch screen", () => { expect(src("styles/site.css")).toMatch(/@media \(hover: none\), \(max-width: 760px\) \{ \.bigsearch \.kbd \{ display: none; \} \}/); });
  it("P21: no old state name and no \"on the left\" in the texts", () => {
    expect(src("content/hubs.ts")).not.toContain("Washout"); expect(src("lib/glossaryPack.ts")).not.toContain("on the left");
  });
});

describe("lists on a phone, second half", () => {
  it("P7: a superinvestor card gives the company name its own line", () => { expect(src("styles/superinvestors.css")).toMatch(/\.sx-pc-h>a\{flex:1 0 100%\}/); });
  it("P10: the call window's summary comes before the facts and the files", () => {
    const w = src("concallMonitor/CallWindow.tsx"), at = (x: string) => w.indexOf(x);
    expect(at("<AiSummaryBox c={c} />")).toBeGreaterThan(0);
    expect(at("<AiSummaryBox c={c} />")).toBeLessThan(at('className="cdw-facts"'));
    expect(w.match(/<AiSummaryBox/g)).toHaveLength(1);
  });
  it("P17: a fund's name on a list leaves out the bracket about segregated portfolios, and nothing else", () => {
    expect(fundListName("Nippon India Credit Risk Fund (Existing Number of Segregated Portfolios - 1)")).toBe("Nippon India Credit Risk Fund");
    expect(fundListName("HDFC Balanced Advantage Fund (Direct)")).toBe("HDFC Balanced Advantage Fund (Direct)");
  });
  it("P18: announcements that say nothing are left out, and one event is one row", () => {
    const r = (symbol: string, what: string, date = "2026-12-28T10:00:00") => ({ symbol, date, category: "Updates", description: `${symbol} Limited has informed the Exchange about ${what}` });
    const rows = [r("AAA", "Of the company."), r("BBB", "Voting results."), r("CCC", "meeting with investors on 30 December"), r("CCC", "Meeting with investors on 30 December."), r("DDD", ""), r("CCC", "meeting with investors on 30 December", "2026-12-27T10:00:00"), r("EEE", "the company winning an order of Rs 20 crore")];
    expect(usefulRows(rows).map((x) => x.symbol)).toEqual(["CCC", "CCC", "EEE"]);
  });
});

describe("O1: a level never stands under a later day's date", () => {
  it("gives the row's own date only when it is older than the page's", () => {
    const feed = { items: [], key: [], asOf: "2026-12-28", marketOpen: false };
    expect(olderDate(feed, { date: "2026-12-23" })).toBe("2026-12-23");
    expect(olderDate(feed, { date: "2026-12-28" })).toBeNull();
    expect(olderDate(undefined, { date: "2026-12-23" })).toBeNull();
  });
});

describe("X6: nothing slides sideways at 320 px", () => {
  it("the layout guard checks 344 and 320 px, on the pages that failed", () => {
    const g = src("../e2e/layout_guard.mjs");
    expect(g).toMatch(/\[1440, 1055, 768, 390, 360, 344, 320\]/);
    for (const p of ["/dashboard", "/world/markets", "/superinvestors", "/sharpe-ratio-calculator", "/sortino-ratio-calculator", "/documents"]) expect(g).toContain(`"${p}"`);
    expect(src("styles/prism.css")).toContain("minmax(min(300px, 100%), 1fr)");
  });
});
