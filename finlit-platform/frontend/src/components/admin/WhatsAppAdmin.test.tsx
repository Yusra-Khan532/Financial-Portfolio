// @vitest-environment jsdom
// Console > WhatsApp: the gateway's status in words, the QR while it waits for a scan, the counts, and the actions sent to the server.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { WhatsAppAdmin } from "./WhatsAppAdmin";

const h = vi.hoisted(() => ({ status: "SCAN_QR_CODE", sent: [] as string[] }));
vi.mock("../../lib/api", async (orig) => {
  const real = await orig<typeof import("../../lib/api")>();
  return { ...real,
    apiGet: async (path: string) => path.endsWith("/qr") ? { image: "data:image/png;base64,iVBORw0KGgo=" }
      : { configured: true, hookKey: true, session: "default", status: h.status, error: null, me: h.status === "WORKING" ? { id: "919000000001@c.us", pushName: "FinLit" } : null,
          number: h.status === "WORKING" ? "+919000000001" : null, caps: { memberDaily: 20, daily: 250 }, active: 4, pending: 1, stopped: 2, sent24h: 9, failed24h: 0, received24h: 5, lastEvent: null },
    apiSend: async (_m: string, path: string) => { h.sent.push(path); return {}; } };
});
afterEach(() => { cleanup(); h.sent.length = 0; h.status = "SCAN_QR_CODE"; });
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><WhatsAppAdmin /></QueryClientProvider>);

describe("Console > WhatsApp", () => {
  it("shows the QR to scan while the gateway waits for it", async () => {
    open();
    const img = await screen.findByAltText(/QR code to link/);
    expect(img.getAttribute("src")).toMatch(/^data:image\/png;base64,/);
    expect(screen.getByText(/Linked devices/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Send me a test" })).toHaveProperty("disabled", true);
  });
  it("when linked: the number, the counts and the actions", async () => {
    h.status = "WORKING";
    open();
    await screen.findByText(/\+919000000001/);
    expect(screen.getByText(/4 connected · 1 with a code waiting · 2 stopped/)).toBeTruthy();
    expect(screen.getByText(/9 sent · 0 failed · 5 received/)).toBeTruthy();
    expect(screen.queryByAltText(/QR code/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Send me a test" }));
    fireEvent.click(screen.getByRole("button", { name: "Start" }));
    await waitFor(() => expect(h.sent).toEqual(["/api/admin/whatsapp/test", "/api/admin/whatsapp/start"]));
  });
});
