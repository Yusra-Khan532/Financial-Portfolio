// @vitest-environment jsdom
// Task #890 (FinLit AI A14, step d): "What changed since the last version". It lists the latest revision's sections (each a link to its place),
// the figures that came in and went out, a locked section without its figures, and what in the data moved since the text was written.
import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WhatChanged, type Changed } from "./WhatChanged";

afterEach(cleanup);
const C: Changed = {
  latest: "2026-12-18", first_published: "2026-12-11", earlier: 2, data_moved_on: "2026-12-19",
  data_moved: ["a new quarter for 3 of the largest companies (HDFCBANK, ICICIBANK, SBIN)"],
  sections: [
    { key: "quarter", title: "The latest quarter in numbers", on: "2026-12-18", kind: "rewritten", before: "2026-12-11", figures_new: ["₹1,22,534 Cr", "22.0%"], figures_gone: ["₹1,11,785 Cr"], more_new: 3, more_gone: 0 },
    { key: "val", title: "Valuation in context", on: "2026-12-18", kind: "rewritten", before: "2026-12-11", locked: true },
    { key: "watch", title: "What to watch next", on: "2026-12-18", kind: "added", before: null, figures_new: [], figures_gone: [] },
  ],
};

describe("What changed since the last version (task #890 step d)", () => {
  it("names the revision's day and lists each section with its figures", () => {
    const jump = vi.fn();
    const { container } = render(<WhatChanged changed={C} jump={jump} />);
    expect(container.querySelector("summary")!.textContent).toMatch(/^What changed since the last version · 18 Dec 2026/);
    expect(container.querySelector("summary")!.textContent).toContain("3 sections · data moved since");
    const items = [...container.querySelectorAll(".lkw-list li")];
    expect(items).toHaveLength(3);
    expect(items[0].textContent).toContain("rewritten on 18 Dec 2026, replacing the version of 11 Dec 2026");
    expect(items[0].textContent).toContain("New figures: ₹1,22,534 Cr, 22.0% and 3 more");
    expect(items[0].textContent).toContain("No longer in the text: ₹1,11,785 Cr");
    expect(items[1].textContent).toContain("Its figures open on Gold and up.");
    expect(items[1].textContent).not.toMatch(/New figures/);
    expect(items[2].textContent).toContain("added on 18 Dec 2026");
    fireEvent.click(items[0].querySelector("button")!);
    expect(jump).toHaveBeenCalledWith("quarter");
    expect(container.querySelector(".lkw-sm")!.textContent).toBe("2 other sections were rewritten earlier, since the report was first published on 11 Dec 2026.");
    expect(container.querySelector(".lkw-moved")!.textContent).toContain("(checked 19 Dec 2026)");
    expect(container.querySelector(".lkw-moved li")!.textContent).toMatch(/^a new quarter/);
  });
  it("a rewrite with the same figures says so", () => {
    const one: Changed = { ...C, data_moved: [], sections: [{ key: "risk", title: "Risks", on: "2026-12-18", kind: "rewritten", before: "2026-12-11", figures_new: [], figures_gone: [] }] };
    const { container } = render(<WhatChanged changed={one} jump={() => undefined} />);
    expect(container.querySelector(".lkw-f")!.textContent).toBe("Same figures; the wording changed.");
  });
  it("draws nothing when nothing changed", () => {
    expect(render(<WhatChanged changed={null} jump={() => undefined} />).container.innerHTML).toBe("");
    expect(render(<WhatChanged changed={{ ...C, sections: [], data_moved: [] }} jump={() => undefined} />).container.innerHTML).toBe("");
  });
});
