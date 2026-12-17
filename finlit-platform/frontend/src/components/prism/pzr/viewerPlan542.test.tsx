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

// Task #726 (change 8): the stamp moved to the end of the report and no longer names the member or the account's role or plan; these expectations
// replace "Prepared for PJ · <plan> member · …" and "· Administrator ·".
describe("Prism report stamp: no name, no role, no plan", () => {
  it.each([
    ["platinum", "gold"], ["gold", "gold"], ["combined", "silver"], ["equity", "silver"], ["free", "basic"],
  ])("plan %s (tier %s) reads the same stamp", (planKey, plan) => {
    auth.current = { user: user(), plan, planKey };
    const { container } = render(<Viewer report={report} />);
    expect(container.textContent).toBe("Prepared for you · Report FL-RELI-0611-7Q2K · For personal use");
  });
  it("an administrator reads the same stamp, without the role, and a visitor sees nothing", () => {
    auth.current = { user: user("admin"), plan: "gold", planKey: "platinum" };
    const t = render(<Viewer report={report} />).container.textContent;
    expect(t).toBe("Prepared for you · Report FL-RELI-0611-7Q2K · For personal use");
    expect(t).not.toMatch(/Administrator|PJ/);
    cleanup();
    auth.current = { user: null, plan: "basic", planKey: "free" };
    expect(render(<Viewer report={report} />).container.textContent).toBe("");
  });
});
