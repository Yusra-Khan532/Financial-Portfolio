// @vitest-environment jsdom
// Task #660, the list of 28 Dec 2026, part P: faults on a phone.
import { readFileSync } from "node:fs";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useRef, useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { useCloseOutside } from "./closeOutside";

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
    expect(src("sectorPages/sector-pages-site.css")).toMatch(/\(max-width:760px\),\(pointer:coarse\) \{[^}]*\.find input \{\s*font-size: 16px !important;\s*\}[^}]*\.find \.flist \{\s*top: calc\(100% \+ 6px\);/);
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
