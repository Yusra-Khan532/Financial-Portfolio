// @vitest-environment jsdom
// Task #665 (search stage S5, the tool template): /calculators and /methodology, two hubs that answered 404 in the audit of 13 Dec 2026.
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

let locked = true;
vi.mock("../components/Gate", () => ({ usePlanLocked: () => locked }));

import { CalculatorsHubPage, MethodologyHubPage } from "./Hubs";
import { CALC_METHOD, METHOD_GROUPS, PRISM_NOTE } from "../content/hubs";
import { MENU } from "../lib/nav";

afterEach(() => { cleanup(); locked = true; });
const calc = MENU.find((g) => g.id === "calc")!;

describe("the Calculators hub (task #665)", () => {
  it("lists the menu's calculators, each linking to its page with its line and its method; XIRR stays off (task #484)", () => {
    render(<MemoryRouter><CalculatorsHubPage /></MemoryRouter>);
    expect(screen.getByRole("heading", { level: 1, name: "Calculators" })).toBeTruthy();
    const tiles = screen.getAllByRole("link").filter((a) => calc.items.some((it) => a.getAttribute("href") === it.to));
    expect(tiles.map((a) => a.getAttribute("href"))).toEqual(calc.items.map((it) => it.to));
    for (const it of calc.items) {
      const tile = tiles.find((a) => a.getAttribute("href") === it.to)!;
      expect(within(tile).getByText(it.label)).toBeTruthy();
      expect(within(tile).getByText(it.sub)).toBeTruthy();
      expect(within(tile).getByText(CALC_METHOD[it.to])).toBeTruthy();
      expect(!!within(tile).queryByText("Gold")).toBe(!!it.gold);          // a visitor without Gold sees the tag on the Gold tools only
    }
    expect(Object.keys(CALC_METHOD).sort()).toEqual(calc.items.map((it) => it.to).sort());
    expect(screen.queryByRole("link", { name: /XIRR/ })).toBeNull();
    expect(screen.getByRole("link", { name: "Methodology" }).getAttribute("href")).toBe("/methodology");
  });

  it("drops the Gold tag for a reader whose plan has the Gold tools", () => {
    locked = false;
    render(<MemoryRouter><CalculatorsHubPage /></MemoryRouter>);
    expect(screen.queryByText("Gold")).toBeNull();
  });
});

describe("the Methodology hub (task #665)", () => {
  it("lists every method page under its group, with its line, and says Prism's method is not published", () => {
    render(<MemoryRouter><MethodologyHubPage /></MemoryRouter>);
    expect(screen.getByRole("heading", { level: 1, name: "Methodology" })).toBeTruthy();
    for (const g of METHOD_GROUPS) {
      const sec = screen.getByRole("region", { name: g.title });
      expect(within(sec).getByRole("heading", { level: 2, name: g.title })).toBeTruthy();
      for (const it of g.items) {
        const a = within(sec).getByText(it.name).closest("a")!;
        expect(a.getAttribute("href")).toBe(it.to);
        expect(within(a).getByText(it.line)).toBeTruthy();
      }
    }
    expect(screen.getByText(PRISM_NOTE)).toBeTruthy();
  });

  it("never advises", () => {
    const text = [...Object.values(CALC_METHOD), ...METHOD_GROUPS.flatMap((g) => g.items.map((it) => it.line)), PRISM_NOTE].join(" ");
    expect(text).not.toMatch(/\b(buy|sell|hold|target|best|should|recommend\w*|cheap|expensive|undervalued|overvalued)\b/i);
  });
});
