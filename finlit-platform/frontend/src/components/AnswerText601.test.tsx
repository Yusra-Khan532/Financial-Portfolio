// @vitest-environment jsdom
// Task #601 (owner, 7 Dec 2026: "whatever the comparing things, that should be shown into table format"): a comparison is a table right after the lead
// line, then at most two numbered sections. The table is drawn where it stands, beside the sections (they used to be dropped when a table came first);
// words wrap, figure columns stay right-aligned, and "Copy table" puts it on the clipboard as tab-separated cells.
import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AnswerText, figureColumns, tableOf, tablesOf, tableText } from "./AnswerText";

afterEach(cleanup);
const OWNER = [
  "Automobile companies make and sell the finished vehicle; auto-ancillary companies supply the parts that go into it.",
  "| Aspect | Automobile company (OEM) | Auto-ancillary company |",
  "|---|---|---|",
  "| Main product | Cars, two-wheelers, trucks, tractors | Tyres, batteries, brakes, seats, wiring |",
  "| Customer | Individual buyers, fleets, dealers | Vehicle makers and the replacement market |",
  "| Examples | Maruti Suzuki, Tata Motors, Bajaj Auto | Motherson, Bosch, Bharat Forge, Exide |",
  "| EV transition | Must build and sell the whole EV | Gains or loses with its product's relevance |",
  "1. Simple example",
  "- A Maruti car carries tyres, a battery and wiring from different auto-ancillary suppliers.",
  "2. What it means for an investor",
  "- OEMs move with vehicle demand; ancillaries move with OEM volumes and replacement sales.",
  "Stance: Mixed (two business models with different drivers)",
  "They share one demand cycle but earn in different ways.",
].join("\n");

describe("task #601: a comparison table with the sections", () => {
  it("draws the lead, the table, then both numbered sections and the stance", () => {
    const { container } = render(<AnswerText text={OWNER} />);
    expect(container.querySelector(".aif-a-lead")!.textContent).toContain("make and sell the finished vehicle");
    const tbl = container.querySelector("table")!;
    expect([...tbl.querySelectorAll("thead th")].map((t) => t.textContent)).toEqual(["Aspect", "Automobile company (OEM)", "Auto-ancillary company"]);
    expect([...tbl.querySelectorAll("tbody th[scope=row]")].map((t) => t.textContent)).toEqual(["Main product", "Customer", "Examples", "EV transition"]);
    const secs = [...container.querySelectorAll("section.aif-a-sec")];
    expect(secs.map((s) => s.querySelector("h4")!.textContent)).toEqual(["1. Simple example", "2. What it means for an investor"]);
    // the table comes after the lead and before the first section, never inside a bullet
    const order = [...container.querySelectorAll(".aif-a-lead, .aif-a-tblw, section.aif-a-sec")].map((e) => e.className.split(" ")[0]);
    expect(order).toEqual(["aif-a-lead", "aif-a-tblw", "aif-a-sec", "aif-a-sec"]);
    expect(tbl.closest("li")).toBeNull();
    expect(container.querySelector(".aif-a-st")!.textContent).toContain("Stance: Mixed");
    expect(container.textContent).not.toContain("|---|");
  });

  it("keeps a table that stands inside a section in that section, and draws a second table too", () => {
    const text = ["Lead line.", "1. Growth", "- Revenue grew in both.", "| Measure | A | B |", "|---|---|---|", "| Revenue growth | 12.1% | 8.4% |",
      "| ROE | 18.2% | 12.4% |", "2. Valuation", "| Multiple | A | B |", "|---|---|---|", "| P/E | 24.0× | 19.5× |", "| P/B | 4.1× | 2.2× |"].join("\n");
    const { container } = render(<AnswerText text={text} />);
    const secs = [...container.querySelectorAll("section.aif-a-sec")];
    expect(secs).toHaveLength(2);
    expect(secs[0].querySelectorAll("table")).toHaveLength(1);
    expect(secs[0].querySelector("li")!.textContent).toContain("Revenue grew in both");
    expect(secs[1].querySelector("tbody th")!.textContent).toBe("P/E");
    expect(tablesOf(text.split("\n"))).toHaveLength(2);
  });

  it("right-aligns a column of figures and lets a column of words wrap", () => {
    const fig = tableOf(["| Measure | A | B |", "|---|---|---|", "| ROE | 18.2% | 12.4% |", "| Revenue | ₹2,55,324 crore | ₹1,62,990 crore |"])!;
    expect(figureColumns(fig)).toEqual([false, true, true]);
    expect(figureColumns(tableOf(OWNER.split("\n"))!)).toEqual([false, false, false]);
    const { container } = render(<AnswerText text={"Lead.\n| Measure | A | B |\n|---|---|---|\n| ROE | 18.2% | 12.4% |\n| P/E | 24.0× | 19.5× |"} />);
    expect([...container.querySelectorAll("tbody td")].every((td) => td.classList.contains("num"))).toBe(true);
    const { container: c2 } = render(<AnswerText text={OWNER} />);
    expect(c2.querySelector("tbody td.num")).toBeNull();
  });

  it("copies the table as tab-separated cells, without markdown", async () => {
    const write = vi.fn(async () => {});
    Object.assign(navigator, { clipboard: { writeText: write } });
    const t = tableOf(["| Aspect | **A** | B |", "|---|---|---|", "| Main product | Cars | Tyres |"])!;
    expect(tableText(t)).toBe("Aspect\tA\tB\nMain product\tCars\tTyres");
    const { getByRole } = render(<AnswerText text={OWNER} />);
    fireEvent.click(getByRole("button", { name: "Copy table" }));
    await waitFor(() => expect(write).toHaveBeenCalledTimes(1));
    expect((write.mock.calls[0] as unknown as string[])[0].split("\n")[0]).toBe("Aspect\tAutomobile company (OEM)\tAuto-ancillary company");
    await waitFor(() => expect(getByRole("button", { name: "Copy table" }).textContent).toBe("Copied"));
  });

  it("leaves a sectioned answer without a table exactly as before", () => {
    const { container } = render(<AnswerText text={"Lead.\n1. Growth\n- Revenue rose 9% [annual report, May 2026]\n2. Margins\n- Margin 21% [annual report, May 2026]"} />);
    expect(container.querySelector("table")).toBeNull();
    expect(container.querySelectorAll("section.aif-a-sec")).toHaveLength(2);
  });
});
