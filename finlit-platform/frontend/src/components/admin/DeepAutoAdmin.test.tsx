// @vitest-environment jsdom
// Task #862 (A3-auto): the Console panel of the pipeline's deep reports.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { DeepAutoAdmin, heldLine, type DeepAutoData, type DeepAutoDoc } from "./DeepAutoAdmin";

const holder = vi.hoisted(() => ({ data: null as unknown }));
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async () => holder.data }));
afterEach(() => cleanup());

const doc = (o: Partial<DeepAutoDoc>): DeepAutoDoc => ({ docId: "A-I-power--power", version: 2, mode: "shadow", status: "held",
  scores: { audit_pass: false, audit_errors: 0, untraced: 0, aspects: "30 of 43", prose_words: 5200, slots: 56, held: 3 },
  held: [{ slot: "overview.intro", why: ["digits typed outside a handle: '12%'"] }], model: "m", writtenAt: null, publishedAt: null, ...o });

describe("heldLine", () => {
  it("names how many slots are held and the first reason", () => {
    expect(heldLine(doc({}))).toBe("3 of 56 slots held: overview.intro (digits typed outside a handle: '12%')");
  });
  it("is empty for a written doc", () => {
    expect(heldLine(doc({ status: "written", held: [], scores: { audit_errors: 0 } }))).toBe("");
  });
  it("says the audit errors when no slot is held", () => {
    expect(heldLine(doc({ held: [], scores: { audit_errors: 4, slots: 56 } }))).toBe("4 audit errors");
  });
});

describe("DeepAutoAdmin", () => {
  it("shows the switch off, the shadow scores, each doc's status and the queue", async () => {
    const data: DeepAutoData = { switch: false, queue: { total: 132, next: [{ rank: 48, queue: "even", doc_id: "A-B-x", name: "Heavy Electrical Equipment", level: "sub" }],
      sessionRanks: { odd: 143, even: 46 } }, docs: [doc({})], shadow: { docs: 1, audit_pass: 0, untraced: 0, held_slots: 3, slots: 56 },
      counts: { written: 0, held: 1, published: 0 },
      rewrites: { due: [{ doc_id: "A-I-chemicals", age_days: 95, late: true }], late: [{ doc_id: "A-I-chemicals", age_days: 95 }], rewriteDays: 75, maxDays: 90,
        sessionReportsLate: [] } };
    holder.data = data;
    render(<QueryClientProvider client={new QueryClient()}><DeepAutoAdmin /></QueryClientProvider>);
    expect(await screen.findByText("Heavy Electrical Equipment")).toBeTruthy();
    expect(screen.getByText(/Publishing:/).parentElement?.textContent).toContain("off");
    expect(screen.getByText(/untraced figures 0/)).toBeTruthy();
    expect(screen.getByText(/3 of 56 slots held: overview.intro/)).toBeTruthy();
    expect(screen.getByText(/past 90 days: A-I-chemicals/)).toBeTruthy();
    expect(screen.getByText(/132 docs; the A3 sessions hold odd ranks to 143 and even ranks to 46/)).toBeTruthy();
  });
});
