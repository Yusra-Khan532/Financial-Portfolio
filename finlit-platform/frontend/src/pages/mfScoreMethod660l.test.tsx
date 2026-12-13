// @vitest-environment jsdom
// Task #660 L (SW-15): "ISO date on MF score methodology". A Gold member saw "The latest run was on 2026-12-13."; the page now writes the house date.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: () => Promise.resolve({ runDate: "2026-12-13" }) }));
import { MfScoreMethodPage } from "./MfScoreMethod";

afterEach(cleanup);

describe("MF score methodology: the latest run date", () => {
  it("reads as a house date, never ISO", async () => {
    render(<MemoryRouter><MfScoreMethodPage /></MemoryRouter>);
    await screen.findByText(/The latest run was on 13 Dec 2026\./);
    expect(screen.getByText(/Scores last worked out on 13 Dec 2026\./)).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/\b2026-12-13\b/);
  });
});

describe("Mutual Fund Score: one number format (task #660 L, SW-15: '59/100' vs '59.0')", () => {
  it("the fund report prints the total score through the badge's whole number, never toFixed(1)", () => {
    for (const f of ["mf/report/sectionsA.tsx", "mf/report/sectionsB.tsx", "mf/report/ui.tsx"]) {
      const src = readFileSync(resolve(__dirname, "..", f), "utf8");
      expect(src, f).not.toMatch(/\bfinal!?\.toFixed\(|\bsc\.toFixed\(|score\.toFixed\(/);
    }
  });
});
