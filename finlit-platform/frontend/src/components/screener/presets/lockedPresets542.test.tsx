// @vitest-environment jsdom
// Task #542 follow-up (9): signed out, the "Prebuilt screens" heading on the Advanced screener carried "Gold" as plain grey text. It carries the
// same plan tag with a lock as the page header (.tier.gold).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";

vi.mock("../../../lib/presets", () => ({
  usePresetList: () => ({ data: { groups: [{ id: "g", name: "Quality", presets: [{ id: "p", name: "Steady compounders", status: "ok" }] }] } }),
  orderGroups: (g: unknown[]) => g,
}));
vi.mock("../../../lib/ui", async (orig) => ({ ...(await orig<typeof import("../../../lib/ui")>()), useUI: () => ({ has: () => false, upgrade: vi.fn() }) }));
import { LockedPresets } from "./LockedPresets";
afterEach(cleanup);

describe("LockedPresets heading", () => {
  it("has the Gold plan tag with a lock, as the page header does, and no grey Gold text", () => {
    const { container } = render(<LockedPresets />);
    const h = container.querySelector(".psx-locked h2")!;
    expect(h.textContent).toBe("Ready-made screens Gold");   // task #659 (N16): one name on the page
    const tag = h.querySelector(".tier.gold")!;
    expect(tag).not.toBeNull();
    expect(tag.querySelector("svg")).not.toBeNull();
    expect(h.querySelector(".muted")).toBeNull();
  });
});
