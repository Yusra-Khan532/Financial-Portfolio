// @vitest-environment jsdom
// Task #884 (FinLit AI A8): the trade-policy notices that name an industry's goods, on that industry's Learn doc. Each notice with its number,
// date, title as published and the publisher's own link; a corrigendum says what it corrects; nothing is drawn for a doc no notice names, nor for
// an id the route would refuse.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ body: null as unknown, calls: [] as string[] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => { st.calls.push(p); return st.body; }) }));

import { TradeNotices, type TradeResp } from "./TradeNotices";

const DOC = "A-B-fast-moving-consumer-goods--agricultural-food-other-products--sugar";
const BODY: TradeResp = { docId: DOC, total: 3, note: "x", refused: [{ family: "cbic_customs", name: "CBIC, customs tariff notifications", why: "TLS" }],
  items: [
    { id: 3, family: "dgft_notification", kind: "corrigendum", number: "47/2025-26", year: "2025-26", title: "Corrigendum to Notification No. 45/2025-26: sugar export policy",
      issued: "2026-12-10", link: "https://www.dgft.gov.in/CP/?opt=notification&id=47", hsChapters: ["17"], industries: [DOC],
      corrects: { number: "45/2025-26", id: 2, link: "https://www.dgft.gov.in/CP/?opt=notification&id=45", issued: "2026-12-01" } },
    { id: 2, family: "dgft_notification", kind: "notice", number: "45/2025-26", year: "2025-26", title: "Amendment in export policy of sugar (HS 1701)",
      issued: "2026-12-01", link: "https://www.dgft.gov.in/CP/?opt=notification&id=45", hsChapters: ["17"], industries: [DOC], corrects: null },
    { id: 1, family: "dgft_public_notice", kind: "notice", number: "12/2025-26", year: "2025-26", title: "Procedure for allocation of sugar export quota",
      issued: "2026-11-20", link: "https://www.dgft.gov.in/CP/?opt=public-notice&id=12", hsChapters: ["17"], industries: [DOC], corrects: null }] };

const open = (id = DOC) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><TradeNotices docId={id} /></QueryClientProvider>);
beforeEach(() => { st.body = BODY; st.calls = []; });
afterEach(cleanup);

describe("Trade-policy notices on an industry's Learn doc", () => {
  it("lists each notice newest first with its number, date, title as published and the publisher's own link", async () => {
    open();
    const box = await screen.findByRole("complementary", { name: "Trade-policy notices" });
    const items = within(box).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(items[1].textContent).toContain("Notification 45/2025-26");
    expect(items[1].textContent).toContain("1 Dec 2026");
    expect(items[1].textContent).toContain("Amendment in export policy of sugar (HS 1701)");
    const link = within(items[1]).getByRole("link");
    expect(link.getAttribute("href")).toBe("https://www.dgft.gov.in/CP/?opt=notification&id=45");
    expect(link.getAttribute("rel")).toContain("noopener");
    expect(items[2].textContent).toContain("Public notice 12/2025-26");
    expect(st.calls).toEqual([`/api/trade-policy/industry/${DOC}?limit=8`]);          // only what it shows
  });
  it("says what a corrigendum corrects, and names what FinLit does not read", async () => {
    open();
    const box = await screen.findByRole("complementary", { name: "Trade-policy notices" });
    expect(within(box).getAllByRole("listitem")[0].textContent).toContain("Corrigendum to Notification 45/2025-26");
    expect(within(box).getByText(/^CBIC: not read, because its site's security certificate does not verify and FinLit never turns that check off\.$/)).toBeTruthy();
    expect(within(box).getByText(/what was notified, not a recommendation/)).toBeTruthy();
  });
  it("draws nothing for a doc no notice names, and never asks for an id the route refuses", async () => {
    st.body = { ...BODY, items: [], total: 0 };
    const { container } = open("A-I-construction-materials--cement-cement-products");
    await new Promise((r) => setTimeout(r, 20));
    expect(container.innerHTML).toBe("");
    cleanup();
    open("B11");             // an economy doc: no industry's goods, never asked
    open("../etc");
    expect(st.calls).toEqual(["/api/trade-policy/industry/A-I-construction-materials--cement-cement-products?limit=8"]);
  });
});
