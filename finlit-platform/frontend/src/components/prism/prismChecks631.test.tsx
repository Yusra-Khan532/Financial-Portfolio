// @vitest-environment jsdom
// Task #631 P1: the Prism report showed every member "Data checks recorded while loading (5)", the data loader's own record (an internal diagnostic).
// Only an admin who sees everything gets it now; members and an admin previewing a plan do not.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PrismReport } from "../../lib/prism";

const who = vi.hoisted(() => ({ value: null as null | { isAdmin: boolean; seesAll: boolean } }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuthMaybe: () => who.value }));
import { Notes } from "./pzr/Health";

afterEach(cleanup);
const report = { rating: "Healthy", warnings: ["No model group matched the industry label; the manufacturing default was used only to compute the inputs."] } as unknown as PrismReport;

describe("Prism report notes: the loader's checks are for admins only (task #631 P1)", () => {
  it("a member, a visitor or an admin previewing a plan does not see them", () => {
    for (const w of [null, { isAdmin: false, seesAll: false }, { isAdmin: true, seesAll: false }]) {
      who.value = w;
      const v = render(<Notes report={report} notes={["A review note"]} />);
      expect(screen.queryByText(/Data checks recorded while loading/)).toBeNull();
      expect(screen.queryByText(/manufacturing default/)).toBeNull();
      expect(screen.getByText("Review notes and how to read this report.")).toBeTruthy();
      expect(screen.getByText("A review note")).toBeTruthy();
      v.unmount();
    }
  });
  it("an admin who sees everything gets them, marked as admins only", () => {
    who.value = { isAdmin: true, seesAll: true };
    render(<Notes report={report} notes={[]} />);
    expect(screen.getByText(/Data checks recorded while loading \(admins only\)/)).toBeTruthy();
    expect(screen.getByText(/manufacturing default/)).toBeTruthy();
  });
});
