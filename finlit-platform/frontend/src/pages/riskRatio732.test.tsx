// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), the Sharpe and Sortino points Q34 to Q36. Expected figures from an independent Python check of
// the standard formulas (excess x_t = r_t − ((1 + R)^(1/12) − 1); Sharpe = mean(x) ÷ sample sd(x) × √12; Sortino = mean(x) ÷ √(Σ min(0, x)² ÷ n) × √12) on
// the method note's twelve monthly returns: at 5% Sharpe 0.4755 and Sortino 0.7464; at 6% Sharpe 0.3021.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

const toast = vi.fn();
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast }) }));
import { SharpeRatioCalculator, SortinoRatioCalculator, defaults, SHARPE_RF } from "./RiskRatioCalculators";
import { NOTE_EXAMPLE, returnsFromPrices } from "../lib/riskRatios";

// task #751 C1: the page opens with an empty Returns box; these checks open it on the note's example through its share link (?d=), the same state as before
const EX = "?d=" + NOTE_EXAMPLE.returnsPct.join(",");
const page = (kind: "sharpe" | "sortino", q = EX) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={[(kind === "sharpe" ? "/sharpe-ratio-calculator" : "/sortino-ratio-calculator") + q]}>{kind === "sharpe" ? <SharpeRatioCalculator /> : <SortinoRatioCalculator />}</MemoryRouter>
  </QueryClientProvider>);
const box = () => document.querySelector(".rrc-text") as HTMLTextAreaElement;
const val = () => document.querySelector(".rrc-val")!.textContent;
beforeEach(() => { window.scrollTo = vi.fn() as never; toast.mockReset(); });
afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #732, Sharpe and Sortino", () => {
  for (const kind of ["sharpe", "sortino"] as const) {
    it(`Q34 (${kind}): each way in keeps its own values, the green line shows only for a valid series, no toast covers Calculate, the hint names prices`, () => {
      page(kind);
      const returns = box().value;
      fireEvent.click(screen.getByRole("tab", { name: /Enter prices/ }));
      expect(box().value).toBe("");                                             // the returns list is not read as prices
      expect(document.querySelector(".rrc-grid .rrc-f-msg")!.textContent).toBe("12 periods a year: each value is a month-end price.");
      fireEvent.change(box(), { target: { value: "1, -2, 3" } });
      expect(document.querySelector(".rrc-ok")).toBeNull();                     // never the green tick beside a red error
      expect(document.querySelector(".rrc-f .rrc-err")!.textContent).toMatch(/^Price 2 is −2\./);   // the true minus
      fireEvent.click(screen.getByRole("button", { name: new RegExp(`Calculate ${kind === "sharpe" ? "Sharpe" : "Sortino"} ratio`) }));
      expect(toast).not.toHaveBeenCalled();
      expect(document.activeElement).toBe(box());
      fireEvent.change(box(), { target: { value: "100\n101\n99\n102" } });
      expect(document.querySelector(".rrc-ok")!.textContent).toBe("4 prices read, giving 3 returns.");
      fireEvent.click(screen.getByRole("tab", { name: /Enter returns/ }));
      expect(box().value).toBe(returns);                                        // and back: the returns are still there
      fireEvent.click(screen.getByRole("tab", { name: /Enter prices/ }));
      expect(box().value).toBe("100\n101\n99\n102");
    });
  }
  it("Q34: the price message uses the true minus", () => {
    const r = returnsFromPrices([100, -2, 3]);
    expect(!r.ok && r.message).toMatch(/^Price 2 is −2\. /);
  });

  it("Q35: the Sharpe risk-free rate starts at the fund pages' 6%; unusual rates are named; the Sortino MAR keeps 5%", () => {
    expect(SHARPE_RF).toBe(6);
    expect(defaults("sharpe").rate).toBe("6");
    expect(defaults("sortino").rate).toBe("5");
    page("sharpe");
    expect((screen.getByLabelText("Risk-free rate (annual)") as HTMLInputElement).value).toBe("6");
    expect(val()).toBe("0.3021");
    for (const [v, re] of [["-1", /a risk-free rate of −1\.00% a year is below zero/], ["100", /a risk-free rate of 100\.00% a year is far above the 6% FinLit's fund pages use/]] as const) {
      fireEvent.change(screen.getByLabelText("Risk-free rate (annual)"), { target: { value: v } });
      expect(document.querySelector(".rrc-f-msg .rrc-warn")!.textContent).toMatch(re);
    }
    fireEvent.change(screen.getByLabelText("Risk-free rate (annual)"), { target: { value: "6" } });
    expect(document.querySelector(".rrc-f-msg .rrc-warn")).toBeNull();
    cleanup(); page("sortino");
    expect(val()).toBe("0.7464");
    expect(document.querySelector(".rrc-f-msg .rrc-warn")).toBeNull();
  });

  it("Q36: the five metric cards share the row, and Calculate announces the result in a live region instead of a toast", () => {
    const css = readFileSync(resolve(__dirname, "../styles/risk-ratios.css"), "utf8");
    expect(css).toMatch(/\.rrc-page \.rrc-sum \{ display: flex; flex-wrap: wrap; \}\n\.rrc-page \.rrc-sum > \.rrc-m-card \{ flex: 1 1 140px; \}/);
    page("sharpe", EX + "&y=5");
    fireEvent.click(screen.getByRole("button", { name: /Calculate Sharpe ratio/ }));
    expect(toast).not.toHaveBeenCalled();
    const live = document.querySelector(".rrc-go")!.previousElementSibling as HTMLElement;
    expect([live.getAttribute("aria-live"), live.textContent]).toEqual(["polite", "Sharpe ratio: 0.4755 a year."]);
  });
});
