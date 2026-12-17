// @vitest-environment jsdom
// Task #542, item 29 (M29, 5 Dec 2026): "Text characters used as icons. Replace ↗ (61 on News sentiments, 16 on Market events, 17 on Watchlists), ◀ ▶
// (pagers), ↕ (Results industries), ✦ (Custom ratio) with icons from the site's icon set." The marks are now <Icon> from lib/icons (hidden from screen
// readers, sized to the text). Rotation-corner arrows (↗ Ahead and gaining …) and other marks that are words of the data stay as they are.
import { cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { ExtMark, ICONS, Icon } from "./icons";

afterEach(cleanup);
const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, "");
const jsxText = (f: string) => [...src(f).matchAll(/>([^<>{}]*)</g)].map((m) => m[1]).join(" ") + " " + [...src(f).matchAll(/"([^"\n]*)"/g)].map((m) => m[1]).join(" ");

describe("task #542 item 29: icons, not typed characters", () => {
  it("ExtMark: a thin space and the external icon, hidden from screen readers, sized to the line", () => {
    const { container } = render(<a href="/x">Open the report<ExtMark /></a>);
    const svg = container.querySelector("svg.ico")!;
    expect(container.textContent).toBe("Open the report ");
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    // task #626 (icons v2): the set's redrawn external mark, 16 px on the text line (.flic-inline) in place of .95em
    expect(svg.querySelector("path")!.getAttribute("d")).toBe("M13.75 4.25h6v6M19.75 4.25l-8.5 8.5");
    expect(svg.getAttribute("class")).toContain("flic-inline");
    expect(svg.getAttribute("width")).toBe("16");
  });
  it("the icon set has the new marks; Icon without inline keeps its old size", () => {
    for (const k of ["external", "chevronLeft", "chevronRight", "chevronDown", "sort", "sortDown", "sortUp", "spark"]) expect(ICONS[k], k).toBeTruthy();
    const { container } = render(<Icon name="bell" />);
    expect((container.firstChild as SVGElement).getAttribute("style")).toBeNull();
  });
  it("News sentiments, Market events and Watchlists draw no typed ↗", () => {
    for (const f of ["newsSentiments/Reader.tsx", "newsSentiments/CompanySection.tsx", "stock/NewsSection.tsx", "pages/Markets.tsx", "pages/Watchlist.tsx", "watchlist/Table.tsx"]) {
      expect(jsxText(f), f).not.toContain("↗");
      expect(src(f), f).toMatch(/<ExtMark \/>/);
    }
  });
  it("pagers, sortable headings and Custom ratio use the set's icons", () => {
    for (const f of ["components/HScroll.tsx", "portfolio/pack/DivPack.tsx", "components/screener/ScreenerFrame.tsx", "mf/Controls.tsx"]) {
      expect(src(f), f).not.toMatch(/[◀▶‹›]<\/(button|span)>|>[◀▶]</);
      expect(src(f), f).toMatch(/<Icon name="chevronLeft" inline \/>[\s\S]*<Icon name="chevronRight" inline \/>/);
    }
    expect(src("components/SortTh.tsx")).toMatch(/<Icon name=\{on === "desc" \? "sortDown" : on === "asc" \? "sortUp" : "sort"\} inline \/>/);
    expect(src("components/screener/ReadyScreens.tsx")).toMatch(/<span className="xsp-spark" aria-hidden="true"><Icon name="spark" inline \/><\/span>/);
    expect(src("styles/sectors-premium.css")).not.toMatch(/content: "↗"/);
  });
});
