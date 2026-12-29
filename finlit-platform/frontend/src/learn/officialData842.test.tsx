// @vitest-environment jsdom
// Task #842 (FinLit AI A9): "Official monthly figures" on a Learn doc: each figure with its month, value, change and source link; a source
// FinLit does not hold says why; nothing is drawn for a doc no series describes or an id the route would refuse.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ body: null as unknown, calls: [] as string[] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => { st.calls.push(p); return st.body; }) }));

import { OfficialData, amount, type AltResp } from "./OfficialData";

const BODY: AltResp = { docId: "B01", note: "x", series: [
  { key: "gst_gross", label: "GST collections, gross", unit: "Rs crore", family: "gst", mom: -6.37, yoy: 27.17,
    latest: { month: "2026-11", value: 216548, link: "https://tutorial.gst.gov.in/x.pdf", published: "2026-11-30" } },
  { key: "veh_total", label: "Vehicle registrations, all", unit: "units", family: "vehicles", mom: 31.51, yoy: null,
    latest: { month: "2026-11", value: 4172236, link: "https://www.fada.in/z.pdf", published: null } },
  { key: "upi_volume", label: "UPI transactions", unit: "million", family: "upi", mom: null, yoy: null, latest: null }],
  families: { gst: { name: "GST Network, monthly GST revenue release", state: "ok", why: null, home: "" },
              vehicles: { name: "FADA, monthly vehicle retail data (registrations from VAHAN)", state: "ok", why: null, home: "" },
              upi: { name: "NPCI, UPI product statistics", state: "refused", why: "robots.txt", home: "" } } };

const open = (id = "B01") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><OfficialData docId={id} /></QueryClientProvider>);
beforeEach(() => { st.body = BODY; st.calls = []; });
afterEach(cleanup);

describe("Official monthly figures on a Learn doc", () => {
  it("shows each figure with its month, change and source, and why UPI is not held", async () => {
    open();
    const box = await screen.findByRole("complementary", { name: "Official monthly figures" });
    const rows = within(box).getAllByRole("row");
    expect(rows[1].textContent).toContain("GST collections, gross");
    expect(rows[1].textContent).toContain("₹2,16,548 Cr");
    expect(rows[1].textContent).toContain("−6.4%");
    expect(rows[1].textContent).toContain("+27.2%");
    expect(within(rows[1]).getByRole("link").getAttribute("href")).toBe("https://tutorial.gst.gov.in/x.pdf");
    expect(rows[2].textContent).toContain("41,72,236");
    expect(within(box).getByText(/NPCI, UPI product statistics: not held, because the publishers refuse automated readers/)).toBeTruthy();
    expect(st.calls).toEqual(["/api/alt-data/industry/B01"]);
  });
  it("draws nothing for a doc no series describes, and never asks for an id the route refuses", async () => {
    st.body = { ...BODY, series: [], families: {} };
    const { container } = open("B02");
    await new Promise((r) => setTimeout(r, 20));
    expect(container.innerHTML).toBe("");
    cleanup();
    open("../etc");
    expect(st.calls).toEqual(["/api/alt-data/industry/B02"]);
  });
  it("writes amounts as FinLit does", () => {
    expect(amount(216548, "Rs crore")).toBe("₹2,16,548 Cr");
    expect(amount(56.78, "Rs crore")).toBe("₹56.8 Cr");
    expect(amount(4172236, "units")).toBe("41,72,236");
  });
});
