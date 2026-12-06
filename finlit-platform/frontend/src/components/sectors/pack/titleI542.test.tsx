// @vitest-environment jsdom
// Task #542 (live check, R4): a section title's i sat at the far right end of the heading's flex row, so on /results "Coming up this week · 3 companies"
// wrapped and its i stood apart from the last word. The title is now one flex item (.sp-h2-t), and a word joiner glues the i to the last word (.sp-h2-end),
// so the i sits 6 px after the title's last word on every width.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { Section, TitleI } from "./Common";
import { SecH } from "./SecHead";

afterEach(() => cleanup());
const css = readFileSync(join(__dirname, "../../../styles/sectors-pack.css"), "utf8");

describe("task #542: a section title keeps its i on its last word", () => {
  it("Section: the title sits in .sp-h2-t as one piece of text, and the i follows it glued by a hidden word joiner", () => {
    const { container } = render(<MemoryRouter><Section id="wk" title="Coming up this week · 3 companies" help="Companies that report this week.">x</Section></MemoryRouter>);
    const h2 = container.querySelector("h2#wk")!;
    expect([...h2.children].map((e) => e.className)).toEqual(["sp-h2-t"]);
    const t = h2.querySelector(".sp-h2-t")!;
    expect(t.firstChild!.nodeType).toBe(Node.TEXT_NODE);
    expect(t.firstChild!.textContent).toBe("Coming up this week · 3 companies");   // the whole title, still found by its text
    const end = t.querySelector(":scope > .sp-h2-end")!;
    expect(end.firstElementChild!.tagName).toBe("BUTTON");                         // the i, right after the title's text
    expect(t.textContent).toBe("Coming up this week · 3 companies" + end.textContent);   // the text holds nothing extra
  });

  it("TitleI leaves a title without an i as plain text; SecH (bare or not) wraps the title in .sp-h2-t", () => {
    const { container } = render(<><SecH id="a" title={<TitleI title="Plain title" />} /><SecH bare id="b" title="Bare" /></>);
    expect(container.querySelector("#a")!.innerHTML).toBe('<span class="sp-h2-t">Plain title</span>');
    expect(container.querySelector("#b")!.innerHTML).toBe('<span class="sp-h2-t">Bare</span>');
  });

  it("the sheet keeps the last word and the i together, and lets the title shrink in the row", () => {
    expect(css).toMatch(/\.sp-h2-t \{ min-width: 0; \}/);
    expect(css).toMatch(/\.sp-h2-end \{ white-space: nowrap; \}/);
    expect(css).toMatch(/\.sp-h2-end::before \{ content: "\\2060"; \}/);      // a word joiner: no break between the last word and the i
  });
});
