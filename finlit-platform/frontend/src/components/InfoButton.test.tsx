// @vitest-environment jsdom
// Task #542 (line 43, M28 and R4): one info button. Every "i" on the site is the InfoButton component: an 18 px circle, 6 px from the word it explains,
// with an italic i. The guards below fail when a component draws its own i again, or a sheet resizes or re-fonts one.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InfoButton } from "./InfoButton";

const SRC = join(process.cwd(), "src");
const walk = (d: string, re: RegExp, out: string[] = []): string[] => {
  for (const n of readdirSync(d)) { const p = join(d, n); if (statSync(p).isDirectory()) walk(p, re, out); else if (re.test(n)) out.push(p); }
  return out;
};
const noComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");

/** The classes the old, separate info buttons used. They stay only as hooks for placement, colour on a dark card and what they open. */
const INFO_HOOKS = ["sp-i", "chh-b", "dth-i", "pcx-i", "nv-i", "ddq-b", "psx-i", "pai2-i", "rcx-i", "cinf-tip", "mf-na-i", "dsc-ib"];

afterEach(cleanup);

describe("InfoButton", () => {
  it("is a button with the info look, the label as its name, an i, and whatever the caller passes", () => {
    const onClick = vi.fn();
    render(<InfoButton label="What is ROE?" className="x-hook" aria-expanded={false} onClick={onClick} after={<span className="tip" aria-hidden="true">tip</span>} />);
    const b = screen.getByRole("button", { name: "What is ROE?" });
    expect(b.getAttribute("type")).toBe("button");
    expect(b.className).toBe("info x-hook");
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.firstChild!.textContent).toBe("i");
    expect(b.querySelector(".tip")).toBeTruthy();
    fireEvent.click(b);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("the look is defined once: 18 px, 6 px from its word, an italic i", () => {
    const css = noComments(readFileSync(join(SRC, "styles/finlit.css"), "utf8"));
    const rule = css.match(/\n\.info \{([^}]*)\}/)![1];
    // !important, so a section's generic "X button" rule (font: inherit, all: unset, a row height) cannot reach the shape, the gap or the letter
    for (const d of ["width: 18px", "height: 18px", "min-height: 0", "margin-left: 6px", "padding: 0", "border-radius: 50%", "font: italic 700 var(--fs-12)/1 var(--serif)"]) expect(rule, d).toContain(d + " !important;");
  });
});

describe("no ad-hoc info buttons", () => {
  it("no component outside InfoButton.tsx draws its own i (or ?) button", () => {
    const bad: string[] = [];
    for (const f of walk(SRC, /\.tsx$/)) {
      if (/\.test\.tsx$/.test(f) || f.endsWith("InfoButton.tsx")) continue;
      const t = readFileSync(f, "utf8");
      // a button whose whole text is "i" or "?", or a focusable span standing in for one (role="img" or a tabIndex, then an i)
      for (const m of t.matchAll(/>\s*[i?]\s*<\/button>/g)) bad.push(`${relative(SRC, f)}: …${t.slice(Math.max(0, m.index! - 60), m.index! + m[0].length)}`);
      for (const m of t.matchAll(/<span\b[^\n]*?(role="img"|tabIndex=\{0\})[^\n]*?>\s*i\s*(<\/span>|<span)/g)) bad.push(`${relative(SRC, f)}: ${m[0].slice(0, 80)}`);
      for (const m of t.matchAll(/<button\b[^>]*?className=(?:"([^"]*)"|\{([^}]*)\})/g)) {
        const cls = m[1] ?? [...m[2].matchAll(/"([^"]*)"/g)].map((x) => x[1]).join(" ");   // the class names written, not the variables
        for (const c of ["info", ...INFO_HOOKS]) if (new RegExp(`(?<![\\w-])${c}(?![\\w-])`).test(cls)) bad.push(`${relative(SRC, f)}: <button class ${c}>`);
      }
    }
    expect(bad).toEqual([]);
  });

  it("no sheet resizes, re-fonts or re-spaces an info button (placement and colours only)", () => {
    const SUBJECT = new RegExp(`(^|[\\s>+~(,])(button)?\\.(info|${INFO_HOOKS.join("|")})(?![\\w-])[^\\s>+~,]*\\)?\\s*$`);
    const LOOK = /(?:^|;)\s*(width|height|min-width|inline-size|block-size|font|font-size|font-style|font-family|margin-left|margin-inline-start|margin)\s*:/;
    const bad: string[] = [];
    for (const f of walk(SRC, /\.css$/)) {
      const css = noComments(readFileSync(f, "utf8"));
      for (const m of css.matchAll(/([^{};]+)\{([^{}]*)\}/g)) {
        const sels = m[1].trim().split(/,(?![^()]*\))/).map((s) => s.trim());
        if (!sels.some((s) => !/::?(after|before)/.test(s) && SUBJECT.test(s.replace(/:not\([^()]*\)/g, "")))) continue;
        if (relative(SRC, f) === "styles/finlit.css" && /^\.info$/.test(m[1].trim())) continue;   // the one definition
        // next to it, the one place a flex row's gap is taken off the 6 px margin, so the i still sits 6 px from its word
        if (relative(SRC, f) === "styles/finlit.css" && /^\s*margin-left: -?\d+(px)? !important;\s*$/.test(m[2])) continue;
        const d = m[2].match(LOOK);
        if (d && d[1] === "margin" && /position:\s*absolute/.test(m[2])) continue;   // pinned in a corner, not beside a word
        if (d) bad.push(`${relative(SRC, f)}: ${m[1].trim().slice(0, 70)} { ${d[1]} }`);
      }
    }
    expect(bad).toEqual([]);
  });
});

// Task #542 R4 ("one 18 px circle, 6 px from its word"): in a sortable table heading the i sat outside the sort button as its own box, so where the table
// lets headings wrap (/results: Size, Market value, Typical profit growth) it dropped onto the line under its word. SortTh now keeps the button and
// the i in one row (.ts-w), and the words wrap inside the button instead.
describe("task #542 R4: a sortable heading keeps its i beside its word", () => {
  it("SortTh puts the sort button and the i in one row; a heading without an i is unchanged", async () => {
    const { SortTh } = await import("./SortTh");
    const { render } = await import("@testing-library/react");
    const at = (after?: React.ReactNode) => render(<table><thead><tr><SortTh k="mc" label="Market value" sort={{ key: "x", dir: "desc" } as never} onSort={() => {}} after={after} /></tr></thead></table>).container;
    const w = at(<InfoButton label="About market value" />).querySelector("th > .ts-w")!;
    // task #542 follow-up (seen live on /results: the i 27-59 px from its word, the arrow between them): label, then the i, then the arrow
    expect([...w.children].map((c) => c.className)).toEqual(["ts-b", "info", "ts-i ts-ia"]);
    expect(w.querySelector(".ts-b")!.textContent).toBe("Market value");          // the label button holds the label only, no arrow before the i
    expect(at().querySelector(".ts-w")).toBeNull();
    expect([...at().querySelector("th > .ts-b")!.children].map((c) => c.className)).toEqual(["ts-l", "ts-i"]);   // without an i: unchanged
    const css = readFileSync(join(__dirname, "..", "styles", "tablesort.css"), "utf8");
    expect(css).toMatch(/th\.ts-th \.ts-w \{ display: inline-flex; align-items: center; vertical-align: middle; white-space: nowrap; \}/);   // one line at 390 too
    expect(css).toMatch(/th\.ts-th \.ts-w \.ts-l \{ white-space: nowrap; \}/);
  });
  it("the arrow after the i still sorts", async () => {
    const { SortTh } = await import("./SortTh");
    const { render, fireEvent } = await import("@testing-library/react");
    const seen: string[] = [];
    const c = render(<table><thead><tr><SortTh k="mc" label="Market value" sort={null as never} onSort={(k) => seen.push(k)} after={<InfoButton label="About" />} /></tr></thead></table>).container;
    fireEvent.click(c.querySelector(".ts-ia")!);
    fireEvent.click(c.querySelector(".ts-b")!);
    expect(seen).toEqual(["mc", "mc"]);
    expect(c.querySelector(".ts-ia")!.getAttribute("aria-hidden")).toBe("true");   // the label button is the one control a screen reader meets
  });
});

describe("task #542 follow-up: a tile's i rides on the last word of its name", () => {
  it("DropTile puts the i in the name's text flow, glued to the last word; the results tiles are no longer a flex row", async () => {
    const { DropTile } = await import("./DropTile");
    const { render } = await import("@testing-library/react");
    const k = render(<DropTile label="Typical revenue growth" info={<InfoButton label="About" />} value="9%" />).container.querySelector(".dtl-k")!;
    expect(k.firstChild!.textContent).toBe("Typical revenue growth");
    expect(k.querySelector(".dtl-ke > .info")).not.toBeNull();
    const tile = readFileSync(join(__dirname, "..", "styles", "droptile.css"), "utf8");
    expect(tile).toMatch(/\.dtl-k \.dtl-ke \{ white-space: nowrap; \}/);
    expect(tile).toMatch(/\.dtl-k \.dtl-ke::before \{ content: "\\2060"; \}/);
    const pack = readFileSync(join(__dirname, "..", "styles", "results-pack.css"), "utf8");
    expect(pack).not.toMatch(/\.dtl-k \{ display: flex/);   // the flex row stretched a wrapped name across the tile and put the i 110 px away
  });
});
