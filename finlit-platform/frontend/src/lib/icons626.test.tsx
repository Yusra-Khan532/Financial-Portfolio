// @vitest-environment jsdom
// Task #626 ("updating icon on the website", finlit-icons-v2-8dec.zip, 8 Dec 2026): one drawing grid, sizes 16, 20 and 24 only, one stroke weight set in
// screen pixels, whole-pixel placement, currentColor, a soft fill on the side menu's current page; Company, Sectors, Compare and News get their own
// drawings; the header uses 16 (chevrons, search, AI) and 20 (Word of the Day, Alerts, theme).
import { cleanup, render } from "@testing-library/react";
import { readFileSync, readdirSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { ICONS, Icon, iconHtml, snapSize } from "./icons";
import { NAV_ICON, SectionIcon, Svg } from "../components/nav/parts";
import { HIcon } from "../components/header/icons";

afterEach(cleanup);
const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const css = src("styles/icons.css");
/** The set's markup as the DOM serialises it (self-closing tags opened and closed). */
const dom = (s: string) => s.replace(/<(\w+)([^>]*?)\/>/g, "<$1$2></$1>");

describe("task #626: icons v2", () => {
  it("the set has the 68 old names redrawn and the 44 new ones", () => {
    expect(Object.keys(ICONS)).toHaveLength(112);
    for (const k of ["calendar", "bell", "search", "external", "chevronDown", "sort", "stack", "gear", "calculator", "close", "plus", "chevronUp", "filter",
      "sliders", "sparkle", "menu", "sun", "moon", "copy", "thumbUp", "upvote", "navDash", "navCompany", "navSectors", "navCompare", "navNews", "navPanel"])
      expect(ICONS[k], k).toBeTruthy();
    expect(ICONS.search).toBe('<circle cx="10.75" cy="10.75" r="6.5"/><path d="m15.5 15.5 4.75 4.75"/>');
  });
  it("sizes are 16, 20 or 24 only: 12-17 snap to 16, 18-21 to 20, 22 and up to 24; 20 by default", () => {
    expect([11, 12, 15, 16, 17, 18, 19, 20, 21, 22, 24, 30].map(snapSize)).toEqual([16, 16, 16, 16, 16, 20, 20, 20, 20, 24, 24, 24]);
    for (const [size, want] of [[undefined, "20"], [15, "16"], [19, "20"], [22, "24"]] as const) {
      const { container } = render(<Icon name="bell" size={size} />);
      const svg = container.querySelector("svg")!;
      expect(svg.getAttribute("width")).toBe(want); expect(svg.getAttribute("height")).toBe(want);
      expect(svg.getAttribute("class")).toBe(`ico flic flic-${want}`);
      expect(svg.getAttribute("stroke-width")).toBeNull();   // the weight comes from styles/icons.css, in screen pixels
      expect(svg.getAttribute("stroke")).toBe("currentColor");
      expect(svg.getAttribute("aria-hidden")).toBe("true");
      cleanup();
    }
  });
  it("inline icons are 16 px on the text line; a title names the icon for screen readers; active shows the soft fill", () => {
    const { container } = render(<p>Open<Icon name="external" inline /><Icon name="lock" title="Gold plan" /><Icon name="navDash" active /></p>);
    const [a, b, c] = [...container.querySelectorAll("svg")];
    expect(a.getAttribute("class")).toBe("ico flic flic-16 flic-inline");
    expect(b.getAttribute("role")).toBe("img"); expect(b.getAttribute("aria-label")).toBe("Gold plan"); expect(b.getAttribute("aria-hidden")).toBeNull();
    expect(c.getAttribute("class")).toContain("is-on"); expect(c.querySelector(".d")).not.toBeNull();
    expect(iconHtml("bell", "x", 18)).toMatch(/^<svg class="ico flic flic-20 x" viewBox="0 0 24 24" width="20" height="20"/);
  });
  it("styles/icons.css: three box sizes, one weight per size in screen pixels, block placement in flex and grid boxes, the 22% active fill, hidden in high contrast", () => {
    expect(css).toMatch(/\.flic \{ display: inline-block; vertical-align: middle; flex: none; width: var\(--flic-s, 20px\); height: var\(--flic-s, 20px\); stroke-width: var\(--flic-w, 1\.6px\)/);
    expect(css).toMatch(/svg\.flic \{ stroke-width: var\(--flic-w, 1\.6px\) !important; \}/);
    expect(css).toMatch(/svg\.flic\.flic-inline \{ width: 16px !important; height: 16px !important; \}/);
    expect(css).toMatch(/\.flic \* \{ vector-effect: non-scaling-stroke; \}/);
    expect(css).toMatch(/\.flic-16 \{ --flic-s: 16px; --flic-w: 1\.5px; \}/);
    expect(css).toMatch(/\.flic-20 \{ --flic-s: 20px; --flic-w: 1\.6px; \}/);
    expect(css).toMatch(/\.flic-24 \{ --flic-s: 24px; --flic-w: 1\.75px; \}/);
    expect(css).toMatch(/\[aria-current\] > \* > \.flic \.d[^{]*\{ opacity: \.22; \}/);
    expect(css).toMatch(/@media \(forced-colors: active\) \{ \.flic \.d \{ display: none; \} \}/);
    expect(src("main.tsx")).toMatch(/import "\.\/styles\/icons\.css";/);
    expect(src("styles/finlit.css")).not.toMatch(/^\.ico \{ width: 18px/m);
  });
  it("no page rule sizes an icon to anything but 16, 20 or 24 (rules on .ico, and rules that size every svg in a box at icon size)", () => {
    const files = (readdirSync(resolve(process.cwd(), "src"), { recursive: true }) as string[]).filter((f) => f.endsWith(".css"));
    expect(files.length).toBeGreaterThan(100);
    const brand = /fsoc|logo|brand|lockup|flh-own|own-mark|ownmark|gs-logo|linkedin|social|avatar|spinner|spin\b|\.sp\b|\.big\b|spark(line)?-|chart|ring/;
    for (const f of files) {
      if (f.replace(/\\/g, "/") === "landing/r926/landing.css") continue;   // task #926: generated from the approved page, whose own marks (18 px in the plan table's key) are not the shared set
      const text = src(f).replace(/\/\*[\s\S]*?\*\//g, "");
      for (const m of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
        const sels = m[1].split(",").map((s) => s.trim()).filter(Boolean);
        const ico = sels.some((s) => /\.ico\b(?!-)/.test(s));
        const svg = sels.length > 0 && sels.every((s) => /(^|[\s>+~])svg(\.[\w-]+|:[\w-]+(\([^)]*\))?)*$/.test(s)) && !brand.test(m[1]);
        if (!ico && !svg) continue;
        const w = m[2].match(/(?<![-\w])width:\s*(\d+(?:\.\d+)?)px;\s*height:\s*(\d+(?:\.\d+)?)px/);
        if (!w || w[1] !== w[2] || (!ico && (+w[1] < 10 || +w[1] > 28))) continue;
        expect([16, 20, 24], `${f}: ${m[1].trim()}`).toContain(Number(w[1]));
      }
    }
  });
  it("side menu: each section its own icon, 20 px in the rail and 16 in the open menu; Company and Sectors no longer share a bar chart", () => {
    expect(NAV_ICON).toEqual({ dash: "navDash", mine: "navPortfolio", find: "navFind", company: "navCompany", sectors: "navSectors", compare: "navCompare",
      calc: "navCalc", markets: "navMarkets", news: "navNews", funds: "navFunds", learn: "navLearn", apps: "navApps", help: "navHelp" });
    expect(new Set(Object.values(NAV_ICON).map((n) => ICONS[n])).size).toBe(13);
    const { container } = render(<a aria-current="page"><span><SectionIcon id="company" /></span></a>);
    const svg = container.querySelector("svg")!;
    expect(svg.getAttribute("width")).toBe("20"); expect(svg.innerHTML).toBe(dom(ICONS.navCompany));
    const nav = src("components/nav/SideNav.tsx");
    expect(nav.match(/<SectionIcon id=[^>]*size=\{20\} \/>/g)).toHaveLength(2);
    expect(nav.match(/<SectionIcon id=[^>]*size=\{16\} \/>/g)).toHaveLength(2);
    expect(nav).toMatch(/<Icon name="navPanel" size=\{16\} \/>/);
    expect(nav).not.toMatch(/size=\{1[4579]\}/);
    const { container: c2 } = render(<Svg d="M3 3h18" size={17} sw={1.7} />);
    expect(c2.querySelector("svg")!.getAttribute("class")).toBe("flic flic-16");
  });
  it("header: chevrons, search and AI at 16; Word of the Day, Alerts and theme at 20; the header's names draw the set's icons", () => {
    const head = src("components/header/SiteHeader.tsx");
    expect(head).toMatch(/<HIcon name="chevron" size=\{16\} className="flh-chev" \/>/);
    expect(head).toMatch(/<HIcon name="lens" size=\{16\} \/>/);
    expect(head).toMatch(/<HIcon name="spark4" size=\{phone \? 20 : 16\} \/>/);
    expect(head).toMatch(/<HIcon name=\{theme === "dark" \? "sun" : "moon"\} size=\{20\} \/>/);
    expect(src("components/WordOfDay.tsx")).toMatch(/<Icon name="book" size=\{20\} \/>/);
    expect(src("components/Notifications.tsx")).toMatch(/<Icon name="bell" size=\{20\} \/>/);
    for (const f of ["components/header/SiteHeader.tsx", "components/header/PhoneMenu.tsx", "components/header/BottomBar.tsx"]) expect(src(f), f).not.toMatch(/\bsw=\{/);
    for (const [name, set] of [["lens", "search"], ["spark4", "sparkle"], ["chevron", "chevronDown"], ["burger", "menu"], ["bell", "bell"]]) {
      const { container } = render(<HIcon name={name} size={12} />);
      const svg = container.querySelector("svg")!;
      expect(svg.innerHTML, name).toBe(dom(ICONS[set])); expect(svg.getAttribute("width")).toBe("16");
      cleanup();
    }
  });
});
