// @vitest-environment jsdom
// Task #542 follow-up (10): the Prism report header names the member's own plan. A Platinum account opens the gold tier, and the header read
// "Gold member" from the tier; it reads the plan itself.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";

const auth = { current: {} as Record<string, unknown> };
vi.mock("../../../lib/auth", () => ({ useAuth: () => auth.current }));
import { Viewer } from "./CardTop";
afterEach(cleanup);

const report = { id: "7q2kabcd", company: { symbol: "RELIANCE" }, createdAt: "2026-11-06T10:00:00Z" } as unknown as Parameters<typeof Viewer>[0]["report"];
const user = (role = "investor") => ({ id: "u", email: "pj@example.com", name: "PJ", role });

describe("Prism report header: the member's plan", () => {
  it.each([
    ["platinum", "gold", "Platinum member"],
    ["gold", "gold", "Gold member"],
    ["combined", "silver", "Combined member"],
    ["equity", "silver", "Equity Portfolio member"],
    ["free", "basic", "Free member"],
  ])("plan %s (tier %s) reads %s", (planKey, plan, word) => {
    auth.current = { user: user(), plan, planKey };
    const { container } = render(<Viewer report={report} />);
    expect(container.textContent).toBe(`Prepared for PJ · ${word} · Report FL-RELI-0611-7Q2K · For personal use`);
  });
  it("an administrator still reads Administrator, and a visitor sees nothing", () => {
    auth.current = { user: user("admin"), plan: "gold", planKey: "platinum" };
    expect(render(<Viewer report={report} />).container.textContent).toContain("· Administrator ·");
    cleanup();
    auth.current = { user: null, plan: "basic", planKey: "free" };
    expect(render(<Viewer report={report} />).container.textContent).toBe("");
  });
});
