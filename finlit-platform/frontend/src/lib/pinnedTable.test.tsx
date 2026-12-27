// @vitest-environment jsdom
// Task #660 (UI/UX pack of 13 Dec 2026, SW-29 / N-07, P1): "Header row lost on scroll – confirmed on 21 tables … Header row stays visible under the
// site header while the table is on screen." The shared pinned header (lib/pinnedTable.ts, mounted by components/PinnedTables.tsx in Layout):
// 1. when it shows and when not; 2. the copy sits under the lowest stuck bar, is hidden from screen readers, keeps the names and passes a click on;
// 3. no copy is made while nothing has scrolled (so pages and their tests see no extra text); 4. the 21 tables of N-07 opt in; 5. it is mounted once.
// The real pages are checked in a browser by e2e/pinned_heads.mjs (44 table views, light and dark, 1,440 and 375 px; the build before this change
// loses the header row on all 22 views it can open signed out).
import { act, cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PIN_ATTR, PIN_COPY, barLine, pinTable, shouldPin, visibleBox } from "./pinnedTable";
import { PinnedTables } from "../components/PinnedTables";
import { BARS_MOVED } from "./stuckBars";

const src = (f: string) => readFileSync(resolve(__dirname, "..", f), "utf8");
const rect = (top: number, h: number, left = 100, width = 800) => ({ top, bottom: top + h, left, right: left + width, width, height: h, x: left, y: top, toJSON: () => ({}) }) as DOMRect;

function table(): HTMLTableElement {
  const box = document.createElement("div");
  box.style.overflowX = "auto";
  box.innerHTML = `<table class="xt" ${PIN_ATTR}><thead><tr><th><button type="button">Date</button></th><th>Net</th></tr></thead>
    <tbody>${Array.from({ length: 20 }, (_, i) => `<tr><td>d${i}</td><td>${i}</td></tr>`).join("")}</tbody></table>`;
  document.body.append(box);
  return box.querySelector("table")!;
}

describe("task #660: when the header copy shows", () => {
  it("shows once the header row has gone up past the bars and enough of the table is still below them", () => {
    expect(shouldPin(200, 40, 1200, 65)).toBe(false);          // the header is still in view
    expect(shouldPin(-100, 40, 1200, 65)).toBe(true);          // scrolled past, rows still on screen
    expect(shouldPin(-900, 40, 120, 65)).toBe(false);          // the table has nearly gone: nothing to name
  });
});

describe("task #660: the copy of the header", () => {
  let header: HTMLElement;
  beforeEach(() => {
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => { cb(0); return 1; });
    vi.stubGlobal("cancelAnimationFrame", () => {});
    Object.defineProperty(window, "innerHeight", { configurable: true, value: 900 });
    header = document.createElement("header");
    header.style.position = "sticky";
    header.getBoundingClientRect = () => rect(0, 65, 0, 1440);
    document.body.prepend(header);
  });
  afterEach(() => { cleanup(); document.body.innerHTML = ""; vi.unstubAllGlobals(); delete (document as { elementsFromPoint?: unknown }).elementsFromPoint; });

  it("reads the line under the bars stuck at the top, leaving out the table itself", () => {
    const t = table();
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = (_x, y) => (y < 65 ? [header] : [t.tBodies[0].rows[0].cells[0], document.body]);
    expect(barLine(300, t)).toBe(65);
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = () => [t.tBodies[0].rows[0].cells[0], document.body];
    expect(barLine(300, t)).toBe(0);
  });

  it("is made only when it has to show: a page that has not scrolled gets no extra nodes", () => {
    const t = table();
    t.getBoundingClientRect = () => rect(300, 900);
    t.tHead!.getBoundingClientRect = () => rect(300, 40);
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = (_x, y) => (y < 65 ? [header] : [document.body]);
    const stop = pinTable(t);
    expect(document.querySelector(`[${PIN_COPY}]`)).toBeNull();
    stop();
  });

  it("sits under the lowest bar, hidden from screen readers, with the real names, and a click on it sorts the real table", () => {
    const t = table();
    Object.defineProperty(t, "offsetParent", { configurable: true, get: () => document.body });
    t.getBoundingClientRect = () => rect(-300, 1000);
    t.tHead!.getBoundingClientRect = () => rect(-300, 40);
    const box = t.parentElement!;
    box.getBoundingClientRect = () => rect(-300, 1000);
    Object.defineProperty(box, "clientWidth", { configurable: true, value: 800 });
    Object.defineProperty(box, "clientHeight", { configurable: true, value: 1000 });
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = (_x, y) => (y < 65 ? [header] : [t.tBodies[0].rows[9].cells[0], document.body]);
    expect(visibleBox(t)).toEqual({ left: 100, right: 900, top: 0, bottom: 700 });
    const sorted = vi.fn();
    t.tHead!.querySelector("button")!.addEventListener("click", sorted);
    const stop = pinTable(t);
    const copy = document.querySelector<HTMLElement>(`[${PIN_COPY}]`)!;
    expect(copy).not.toBeNull();
    expect(copy.getAttribute("aria-hidden")).toBe("true");
    expect(copy.style.display).toBe("block");
    expect(copy.style.position).toBe("fixed");
    expect(copy.style.top).toBe("65px");                          // just under the site header
    expect([...copy.querySelectorAll("th")].map((c) => c.textContent)).toEqual(["Date", "Net"]);
    expect(copy.querySelector("button")!.getAttribute("tabindex")).toBe("-1");   // takes no focus: the real header keeps the keyboard
    copy.querySelector("button")!.click();
    expect(sorted).toHaveBeenCalledTimes(1);                       // the click reaches the real header's sort button
    stop();
    expect(document.querySelector(`[${PIN_COPY}]`)).toBeNull();   // let go when the table leaves
  });
  it("keeps each label over its column: a name column stays left although a site-wide !important rule centres every header cell", () => {
    const css = document.createElement("style");                 // the two rules of styles/finlit-premium.css; the copy is not inside .shell
    css.textContent = "th { text-align: center !important; } .shell th.fp-l { text-align: left !important; }";
    document.head.append(css);
    const t = table(), th = t.tHead!.rows[0].cells;
    t.parentElement!.className = "shell"; th[0].className = "fp-l";
    Object.defineProperty(t, "offsetParent", { configurable: true, get: () => document.body });
    t.getBoundingClientRect = () => rect(-300, 1000);
    t.tHead!.getBoundingClientRect = () => rect(-300, 40);
    const box = t.parentElement!;
    box.getBoundingClientRect = () => rect(-300, 1000);
    Object.defineProperty(box, "clientWidth", { configurable: true, value: 800 });
    Object.defineProperty(box, "clientHeight", { configurable: true, value: 1000 });
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = (_x, y) => (y < 65 ? [header] : [document.body]);
    const stop = pinTable(t), mine = [...document.querySelectorAll<HTMLElement>(`[${PIN_COPY}] th`)];
    // jsdom does not weigh !important against an inline style, so the priority is read here; e2e/pinned_heads.mjs measures the labels in a browser
    expect(mine.map((c) => [c.style.textAlign, c.style.getPropertyPriority("text-align")])).toEqual([["left", "important"], ["center", "important"]]);
    stop(); css.remove();
  });

  it("measures again when the phone's bars slide away or come back (lib/stuckBars.ts BARS_MOVED), with no scroll after", () => {
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => { cb(0); return 0; });   // runs at once and leaves no frame pending
    const t = table();
    Object.defineProperty(t, "offsetParent", { configurable: true, get: () => document.body });
    t.getBoundingClientRect = () => rect(-300, 1000);
    t.tHead!.getBoundingClientRect = () => rect(-300, 40);
    const box = t.parentElement!;
    box.getBoundingClientRect = () => rect(-300, 1000);
    Object.defineProperty(box, "clientWidth", { configurable: true, value: 800 });
    Object.defineProperty(box, "clientHeight", { configurable: true, value: 1000 });
    const hub = document.createElement("nav"); hub.style.position = "sticky"; hub.getBoundingClientRect = () => rect(65, 51, 0, 1440); document.body.prepend(hub);
    let hubShown = true;
    (document as { elementsFromPoint: (x: number, y: number) => Element[] }).elementsFromPoint = (_x, y) =>
      (y < 65 ? [header] : hubShown && y < 116 ? [hub] : [t.tBodies[0].rows[9].cells[0], document.body]);
    const stop = pinTable(t);
    const copy = document.querySelector<HTMLElement>(`[${PIN_COPY}]`)!;
    expect(copy.style.top).toBe("116px");                         // under the header and the hub
    hubShown = false;                                             // the hub slid away after this frame's place()
    window.dispatchEvent(new Event(BARS_MOVED));
    expect(copy.style.top).toBe("65px");                          // right under the header, not left where the hub was
    stop();
  });
});

describe("task #660: the tables of N-07 opt in, and the copy is mounted once", () => {
  // [file, a piece of the table's opening tag] for each of the 21 tables (and the other tables of the same kind on those pages)
  const TABLES: [string, string][] = [
    ["etf/List.tsx", '<table data-pin-head className="etf-table">'],
    ["pages/FiiDii.tsx", '<table data-pin-head className="fl-t">'],
    ["pages/FundScoreScreener.tsx", '<table data-pin-head className="mf-table mfu-table scr-t sx-t">'],
    ["mf/AumWatch.tsx", "<table data-pin-head>"],                                   // the fund page's 35-month table
    ["mf/report/OtherHoldings.tsx", '<table data-pin-head className="msr-oh-debt">'],
    ["mf/screen/Results.tsx", '<table data-pin-head className={"mfs-table"'],
    // task #660 part R (27-2): the IPO dashboard's Listed table (task #716) sits in a 680px box whose own sticky header leaves with the box when the
    // page scrolls, so it pins a copy too (#716 had dropped the attribute)
    ["ipoDashboard/Listed.tsx", '<table data-pin-head className="ipd-t" id="ipd-listed">'],
    // task #660 part R (24-d4): Global Desk sources' table view
    ["components/world/SourcesParts.tsx", '<table data-pin-head className="wd-table">'],
    // components/ipo/LockinCalendar.tsx: task #727 moved the anchor lock-ins to News & filings' deals desk (newsFilings/DealsDesk.tsx), in its own
    // scrolling box with a sticky header like the pack's deals table, so it does not pin a copy
    ["components/MacroSectorImpact.tsx", '<table data-pin-head className="msi-t">'],
    ["pages/Macro.tsx", '<table data-pin-head className="mc-heat">'],
    ["pages/Macro.tsx", '<table data-pin-head className="mc-t"><thead><tr><th className="fp-l">Series'],
    ["pages/marketsIndex.tsx", '<table data-pin-head className="pm-t mk-stack mk-ixt">'],
    ["pages/ReverseValuation.tsx", "<table data-pin-head><colgroup>"],
    ["pages/ScreenerLite.tsx", '<table data-pin-head className="scr-t">'],
    ["components/rotation/pack/Rotation449.tsx", '<table data-pin-head className="r49-t'],
    ["pages/RiskRatioCalculators.tsx", '<table data-pin-head className="rrc-t">'],
    ["sippulse/engine.js", '<table class="spl-rt" data-pin-head>'],
    ["pages/Superinvestors.tsx", '<table data-pin-head className="si-t">'],
    ["superinvestors/InvestorBody.tsx", '<table data-pin-head className="si-t sx-t">'],
    ["pages/WorldBrief.tsx", '<table data-pin-head className="wbr-t">'],
    ["pages/XirrCalculator.tsx", '<table data-pin-head className="xir-t">'],
  ];
  it.each(TABLES)("%s pins its header row", (file, tag) => { expect(src(file)).toContain(tag); });

  it("Layout mounts the shared pinned header once", () => {
    const layout = src("components/Layout.tsx");
    expect(layout.match(/<PinnedTables \/>/g)).toHaveLength(1);
  });

  it("the copy is for the screen only", () => {
    expect(src("styles/pinned660.css")).toMatch(/@media print\s*\{\s*\[data-pin-copy\]\s*\{\s*display:\s*none/);
  });

  it("PinnedTables picks up a table that appears and lets it go when it leaves", async () => {
    vi.stubGlobal("requestAnimationFrame", (cb: FrameRequestCallback) => setTimeout(() => cb(0), 0) as unknown as number);
    vi.stubGlobal("cancelAnimationFrame", (h: number) => clearTimeout(h));
    const { unmount } = render(<PinnedTables />);
    const t = table();
    await act(async () => { await new Promise((r) => setTimeout(r, 20)); });
    t.parentElement!.remove();
    await act(async () => { await new Promise((r) => setTimeout(r, 20)); });
    expect(document.querySelector(`[${PIN_COPY}]`)).toBeNull();
    unmount();
    vi.unstubAllGlobals();
  });
});
