// @vitest-environment jsdom
// Task #534 (team, 4 Dec 2026, screenshot of the "Start with an example" card): "make this drop down and it shall be intially hidden".
// The examples card keeps its title and subtitle; the nine strategy cards sit in a drop-down that is hidden at the start of every visit,
// opened and closed with Show examples / Hide examples (the same control as the guide's Show guide). "Start from an example" in My saved baskets opens it.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const EXAMPLES = [
  { id: "large-profitable", title: "Large and profitable", about: "Big companies earning a good return on the owners' money.", query: "Market cap > 20000 Cr\nROE > 15", plan: "basic", locked: false },
  { id: "quality", title: "Quality compounders", about: "High return on capital, steady growth, little debt.", query: "ROCE > 20\nSales growth 5 years > 10\nDebt to equity < 0.5", plan: "basic", locked: false },
  { id: "value", title: "Value", about: "Priced low against earnings and book value.", query: "P/E < 15\nP/B < 2", plan: "basic", locked: false },
];
const RATIOS = { ratios: [], aliases: 0, examples: EXAMPLES, limits: { chars: 2000, export: false }, recentResults: { available: false } };
const st = { baskets: { baskets: [] as unknown[], max: 100, plan: "gold" } };
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u1" } }) }));
vi.mock("../lib/demo", () => ({ DEMO: false }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), upgrade: vi.fn() }), TIER: { basic: { n: "Free", ic: "sprout" }, silver: { n: "Silver", ic: "medal" }, gold: { n: "Gold", ic: "crown" } } }));
vi.mock("../lib/query", async (orig) => ({
  ...(await orig<typeof import("../lib/query")>()),
  useRatios: () => ({ data: RATIOS, isLoading: false, isError: false, refetch: vi.fn() }),
  useBaskets: () => ({ data: st.baskets, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasket: () => ({ data: undefined }),
  useBasketActions: () => ({ create: { mutate: vi.fn(), isPending: false }, update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
  validateQuery: vi.fn(() => new Promise(() => {})),
}));
import { QueryBuilder } from "./QueryBuilder";

const page = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/query-builder"]}><QueryBuilder /></MemoryRouter></QueryClientProvider>);
const toggle = () => screen.getByRole("button", { name: /^(Show|Hide) examples/ });
const body = () => document.getElementById("qb-ex-b")!;
beforeEach(() => { localStorage.clear(); Element.prototype.scrollIntoView = vi.fn(); });
afterEach(cleanup);

describe("Start with an example: a drop-down, initially hidden (task #534)", () => {
  it("on arrival the title and subtitle show, the example cards are hidden, and the control says Show examples with the count", () => {
    page();
    expect(screen.getByRole("heading", { name: "Start with an example" })).toBeTruthy();
    expect(document.querySelector(".qb-examples .qb-sub")!.textContent).toBe("Not sure what to search for? Choose a predefined strategy and customise it.");
    expect(toggle().textContent).toBe("Show examples · 3");
    expect(toggle().getAttribute("aria-expanded")).toBe("false");
    expect(toggle().getAttribute("aria-controls")).toBe("qb-ex-b");
    expect(body().hidden).toBe(true);
    expect(body().querySelectorAll(".qb-ex")).toHaveLength(3);   // in the page, ready, only hidden
    expect(document.querySelector(".qb-examples")!.classList.contains("qb-ex-shut")).toBe(true);
  });

  it("Show examples opens it, Hide examples folds it again", () => {
    page();
    fireEvent.click(toggle());
    expect(body().hidden).toBe(false);
    expect(toggle().textContent).toBe("Hide examples");
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    expect(document.querySelector(".qb-examples")!.classList.contains("qb-ex-shut")).toBe(false);
    fireEvent.click(toggle());
    expect(body().hidden).toBe(true);
  });

  it("an opened card still puts its query in the box, and the drop-down stays open", () => {
    page();
    fireEvent.click(toggle());
    fireEvent.click(screen.getByRole("button", { name: /^Quality compounders:/ }));
    expect((document.getElementById("qb-text") as HTMLTextAreaElement).value).toBe(EXAMPLES[1].query);
    expect(body().hidden).toBe(false);
  });

  it("is hidden again on the next visit (the choice is not remembered)", () => {
    page(); fireEvent.click(toggle()); cleanup();
    page();
    expect(body().hidden).toBe(true);
  });

  it("'Start from an example' in My saved baskets (no baskets yet) opens the examples", () => {
    page();
    expect(body().hidden).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Start from an example" }));
    expect(body().hidden).toBe(false);
  });
});
