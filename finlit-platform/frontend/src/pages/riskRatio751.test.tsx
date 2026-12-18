// @vitest-environment jsdom
// Task #751 C1 (Chinmay Jain, 16 Dec 2026, the change spec): "Remove default returns; show an empty input with a comma-separated hint". "Returns box starts
// EMPTY. Placeholder text only: 'Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)'. Hide the green 'N returns read.' line until
// the user has typed something. With an empty box the calculate button must not run a calculation (keep existing validation message style). Apply the
// same to the Sortino calculator. Do NOT touch: Frequency selector and its default, Risk-free rate default (6), Advanced options, the 'Enter prices /
// NAVs' tab and its defaults, calculation formulas and results."
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const toast = vi.fn();
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast }) }));
import { SharpeRatioCalculator, SortinoRatioCalculator, RETURNS_HINT, defaults, work } from "./RiskRatioCalculators";
import { NOTE_EXAMPLE } from "../lib/riskRatios";

const page = (kind: "sharpe" | "sortino", q = "") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[(kind === "sharpe" ? "/sharpe-ratio-calculator" : "/sortino-ratio-calculator") + q]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const box = () => document.querySelector(".rrc-text") as HTMLTextAreaElement;
beforeEach(() => { window.scrollTo = vi.fn() as never; toast.mockReset(); });
afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #751 C1: the Returns box opens empty, with the comma hint", () => {
  it("the hint is the spec's words", () => expect(RETURNS_HINT).toBe("Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)"));

  for (const kind of ["sharpe", "sortino"] as const) {
    it(`${kind}: a fresh visit shows an empty box with the hint, no 'returns read' line and no ratio; Monthly and the ${kind === "sharpe" ? "6%" : "5%"} rate are unchanged`, () => {
      page(kind);
      expect(box().value).toBe("");
      expect(box().placeholder).toBe(RETURNS_HINT);
      expect(document.querySelector(".rrc-ok")).toBeNull();     // the green "N returns read." line
      expect(document.querySelector(".rrc-err")).toBeNull();    // no complaint before anything is typed
      expect(document.querySelector(".rrc-val")?.textContent ?? "—").toBe("—");
      expect(screen.getByRole("radio", { name: "Monthly" }).getAttribute("aria-checked")).toBe("true");
      expect(defaults(kind).rate).toBe(kind === "sharpe" ? "6" : "5");
      expect(defaults(kind).m).toBe(12);
      expect(defaults(kind).input).toBe("r");
    });

    it(`${kind}: Calculate on the empty box works nothing out: it says so in the page's own words and goes to the box`, () => {
      page(kind);
      fireEvent.click(screen.getByRole("button", { name: new RegExp(`Calculate ${kind === "sharpe" ? "Sharpe" : "Sortino"} ratio`) }));
      const live = document.querySelector(".rrc-go")!.previousElementSibling as HTMLElement;
      expect(live.textContent).toMatch(new RegExp(`^No ${kind === "sharpe" ? "Sharpe" : "Sortino"} ratio yet: `));
      expect(document.activeElement).toBe(box());
      expect(document.querySelector(".rrc-val")?.textContent ?? "—").toBe("—");
      expect(toast).not.toHaveBeenCalled();
    });

    it(`${kind}: typing comma-separated + and − values works exactly as before (the same ratio as the example)`, () => {
      page(kind);
      fireEvent.change(box(), { target: { value: NOTE_EXAMPLE.returnsPct.join(", ") } });
      expect(document.querySelector(".rrc-ok")!.textContent).toBe("12 returns read.");
      const w = work({ ...defaults(kind), text: NOTE_EXAMPLE.returnsPct.join(", ") }, kind);
      expect(w.result?.ok).toBe(true);
      expect(document.querySelector(".rrc-val")!.textContent).toBe(kind === "sharpe" ? "0.3021" : "0.7464");   // at 6% and 5%: the figures of task #474 / #732
      fireEvent.change(box(), { target: { value: "+1.5, -2, 3" } });
      expect(document.querySelector(".rrc-ok")!.textContent).toBe("3 returns read.");
    });

    it(`${kind}: the prices tab keeps its own placeholder and empty start; a shared link still opens with its returns`, () => {
      page(kind);
      fireEvent.click(screen.getByRole("tab", { name: /Enter prices \/ NAVs/ }));
      expect(box().value).toBe("");
      expect(box().placeholder).toBe("e.g. 100, 101, 99, 102, 104 ...");
      cleanup();
      page(kind, "?d=1,-2,3");
      expect(box().value).toBe("1, -2, 3");
    });
  }
});
