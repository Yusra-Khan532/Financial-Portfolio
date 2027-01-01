// @vitest-environment jsdom
// Task #631 IP1 (UI/UX audit, 9 Dec 2026: "IPO cards on the Markets page open pages that say 'This IPO is not in our records' (/ipo/123100,
// /ipo/123097)"): a card linked the IPO calendar's own id; the IPO report is found by its record's id (recordId). Live on 10 Dec: calendar 128036
// is report 1929 (/api/ipos/record/128036 -> 404, /api/ipos/record/1929 -> 200).
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Ipo } from "../lib/ipo";

const st = vi.hoisted(() => ({ data: [] as unknown[] }));
// task #927: no offer document is held in these tests (the button has its own: components/ipo/ReadDrhp.test.tsx)
vi.mock("../lib/ipoDocs", async (orig) => ({ ...(await orig<typeof import("../lib/ipoDocs")>()), useIpoDocIndex: () => ({ data: { docs: {}, notPublic: [] }, isError: false }) }));
vi.mock("../lib/ipo", async (orig) => ({ ...(await orig<typeof import("../lib/ipo")>()), useIpos: () => ({ data: st.data, isLoading: false, isError: false }) }));
import { IpoCards, ipoHref } from "./MarketsToday";

afterEach(() => cleanup());
const ipo = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "Acme Ltd", symbol: null, kind: "mainboard", sector: null, status: "open", openDate: "2026-12-09",
  closeDate: "2026-12-11", listingDate: null, priceLow: 95, priceHigh: 100, lotSize: 150, issueSizeCr: 500, ...o } as Ipo);

describe("task #631: every IPO card on Markets opens a page that exists", () => {
  it("an IPO with a report opens the report by its record id; one without opens the IPOs page with its Details", () => {
    expect(ipoHref({ id: 128036, recordId: 1929 })).toBe("/ipo/1929");
    expect(ipoHref({ id: 128038, recordId: null })).toBe("/ipo?open=128038");
    expect(ipoHref({ id: 128038 })).toBe("/ipo?open=128038");
  });
  it("the cards as drawn never link a calendar id as a report", () => {
    st.data = [ipo({ id: 128036, recordId: 1929, name: "Lalbaba Engineering Limited" }), ipo({ id: 128038, recordId: null, name: "Incred Holding Limited", openDate: "2026-12-10" })];
    render(<MemoryRouter><IpoCards /></MemoryRouter>);
    const links = within(screen.getByRole("list", { name: "IPO" })).getAllByRole("listitem").map((li) => within(li).getAllByRole("link")[0].getAttribute("href"));
    expect(links).toEqual(["/ipo/1929", "/ipo?open=128038"]);
    expect(links.some((h) => /\/ipo\/1280\d\d$/.test(h || ""))).toBe(false);
  });
});
