// @vitest-environment jsdom
// Task #542 item 16: a plan tag ("Gold", "Plan: Gold", a page's plan badge) is drawn only for a reader whose plan does not include what it labels,
// with a lock; a Gold or Platinum member never sees "Gold" on a tool. Item 17: one NEW rule, 14 days from the day added.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ plan: "basic" as "basic" | "silver" | "gold" }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()),
  useUI: () => ({ plan: st.plan, has: (t: string) => ({ basic: 0, silver: 1, gold: 2 }[st.plan] >= ({ basic: 0, silver: 1, gold: 2, platinum: 3 } as Record<string, number>)[t]), upgrade: vi.fn(), toast: vi.fn() }) }));
vi.mock("../lib/planGate", async (orig) => ({ ...(await orig<typeof import("../lib/planGate")>()), useIsGold: () => st.plan === "gold" }));
import { LockTier } from "./Gate";
import { PageHeader } from "./PageHeader";
import { FaqPlan } from "./PageFaqs";
import { ScreenerHead } from "./screener/ScreenerHead";
import { AllToolsPage } from "../pages/AllTools";

afterEach(cleanup);
const at = (ui: React.ReactElement) => render(<MemoryRouter initialEntries={["/x"]}>{ui}</MemoryRouter>).container;

describe("task #542 item 16: plan tags only where something is locked", () => {
  it("a Free reader sees each tag, with a lock", () => {
    st.plan = "basic";
    expect(at(<LockTier tier="gold" />).querySelector(".tier.gold svg")).toBeTruthy(); cleanup();
    const ph = at(<PageHeader plan="gold" title="T" />).querySelector(".ph-plan")!;
    expect(ph.textContent).toBe("Gold"); expect(ph.querySelector("svg")).toBeTruthy(); cleanup();
    expect(at(<FaqPlan plan="Gold" />).querySelector(".pfq-plan")!.textContent).toBe("Plan: Gold"); cleanup();
    expect(at(<FaqPlan plan="Free, no sign-in" />).querySelector(".pfq-plan")).toBeNull(); cleanup();   // a Free page is open to every reader
    expect(at(<ScreenerHead title="T" tier="gold" desc="d" />).querySelector(".xsh-h1 .tier.gold svg")).toBeTruthy(); cleanup();   // the screener page tag
    expect(at(<AllToolsPage />).querySelectorAll(".atl-tag.gold svg").length).toBeGreaterThan(0);
  });
  it("a Gold member sees none of them", () => {
    st.plan = "gold";
    expect(at(<LockTier tier="gold" />).querySelector(".tier")).toBeNull(); cleanup();
    expect(at(<PageHeader plan="gold" title="T" />).querySelector(".ph-plan")).toBeNull(); cleanup();
    expect(at(<FaqPlan plan="Gold" />).querySelector(".pfq-plan")).toBeNull(); cleanup();
    expect(at(<ScreenerHead title="T" tier="gold" desc="d" />).querySelector(".xsh-h1 .tier")).toBeNull(); cleanup();
    expect(at(<AllToolsPage />).querySelector(".atl-tag.gold")).toBeNull();
  });
  it("a Silver (paid) member sees Gold's tags but not a paid page's", () => {
    st.plan = "silver";
    expect(at(<PageHeader plan="silver" title="T" />).querySelector(".ph-plan")).toBeNull(); cleanup();
    expect(at(<PageHeader plan="gold" title="T" />).querySelector(".ph-plan")!.textContent).toBe("Gold");
  });
});
