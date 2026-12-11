// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ sent: [] as { method: string; path: string; body: unknown }[], toast: vi.fn() }));
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async () => ({
    companies: 5800, withLogo: 4100, top500: 500, top500WithLogo: 470,
    items: [{ symbol: "SBIN", name: "State Bank of India", marketCapCr: 887077, status: "blocked", reason: "Its website blocks automated requests, so nothing was fetched." },
            { symbol: "526775", name: "Valiant Communications Ltd", marketCapCr: 1200, status: "untried", reason: "No website is stored for this company, so there is nowhere to look for an icon." }],
  })),
  apiSend: vi.fn(async (method: string, path: string, body: unknown) => { st.sent.push({ method, path, body }); return { status: "manual" }; }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ toast: st.toast }) }));
import { LogoCoverage, parseLinks, readImage } from "./LogoCoverage";

const wrap = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><LogoCoverage /></QueryClientProvider>);
beforeEach(() => { st.sent = []; st.toast.mockReset(); });
afterEach(cleanup);
const file = (bytes: number, name = "logo.png") => new File([new Uint8Array(bytes)], name, { type: "image/png" });

describe("company logo coverage", () => {
  it("says how much is covered and why each company has no logo", async () => {
    wrap();
    await screen.findByText("SBIN");
    expect(screen.getByText(/4,100 of 5,800 companies have a logo/)).toBeTruthy();
    expect(screen.getByText(/Of the 500 largest, 470 do/)).toBeTruthy();
    expect(screen.getByText("Its website blocks automated requests, so nothing was fetched.")).toBeTruthy();
    expect(screen.getByText(/No website is stored for this company/)).toBeTruthy();
  });
  it("sends the chosen image for that company, as base64", async () => {
    wrap();
    await screen.findByText("SBIN");
    fireEvent.change(screen.getByLabelText("Logo file for SBIN"), { target: { files: [file(2000)] } });
    await waitFor(() => expect(st.sent.length).toBe(1));
    const b = st.sent[0].body as { symbol: string; image: string };
    expect(st.sent[0].method).toBe("POST"); expect(st.sent[0].path).toBe("/api/logos/admin/manual"); expect(b.symbol).toBe("SBIN");
    expect(typeof b.image).toBe("string"); expect(b.image.length).toBeGreaterThan(100);
    await waitFor(() => expect(st.toast).toHaveBeenCalledWith("Logo saved for SBIN."));
  });
  it("refuses a file over 128 KB at once, with the reason, and sends nothing", async () => {
    await expect(readImage(file(140 * 1024))).rejects.toThrow(/at most 128 KB/);
    wrap();
    await screen.findByText("SBIN");
    fireEvent.change(screen.getByLabelText("Logo file for SBIN"), { target: { files: [file(140 * 1024)] } });
    await screen.findByText(/at most 128 KB/);
    expect(st.sent.length).toBe(0);
  });
});

describe("set logos from links (owner, 25 Nov 2026)", () => {
  it("reads 'SYMBOL link' lines, with a space, tab or comma, and skips anything else", () => {
    expect(parseLinks("TCS https://a.example/tcs.png\nltts\thttps://b.example/l.png\nM&M, https://c.example/m.webp\n\nnot a line\nX ftp://bad")).toEqual([
      { symbol: "TCS", url: "https://a.example/tcs.png" }, { symbol: "LTTS", url: "https://b.example/l.png" }, { symbol: "M&M", url: "https://c.example/m.webp" }]);
  });
});

describe("add a logo for any company (owner, 11 Dec 2026)", () => {
  it("sends the image for the typed symbol, upper-cased, even one not in the list", async () => {
    wrap();
    await screen.findByText("SBIN");
    const btn = screen.getByRole("button", { name: "Choose image" }) as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/Add a logo for any company/), { target: { value: " tatatech " } });
    expect(btn.disabled).toBe(false);
    fireEvent.change(screen.getByLabelText("Logo file for the symbol above"), { target: { files: [file(3000)] } });
    await waitFor(() => expect(st.sent.length).toBe(1));
    const b = st.sent[0].body as { symbol: string; image: string };
    expect(st.sent[0].path).toBe("/api/logos/admin/manual"); expect(b.symbol).toBe("TATATECH"); expect(b.image.length).toBeGreaterThan(100);
    await waitFor(() => expect(st.toast).toHaveBeenCalledWith("Logo saved for TATATECH."));
  });
  it("refuses a malformed symbol and sends nothing", async () => {
    wrap();
    await screen.findByText("SBIN");
    fireEvent.change(screen.getByLabelText(/Add a logo for any company/), { target: { value: "TATA TECH" } });
    expect(screen.getByText(/letters, digits/)).toBeTruthy();
    expect((screen.getByRole("button", { name: "Choose image" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Logo file for the symbol above"), { target: { files: [file(3000)] } });
    await new Promise((r) => setTimeout(r, 20));
    expect(st.sent.length).toBe(0);
  });
  it("shows the server's reason when the symbol is not a listed company", async () => {
    const api = await import("../../lib/api");
    vi.mocked(api.apiSend).mockRejectedValueOnce(new api.ApiError(404, { detail: "No listed company has this symbol." }));
    wrap();
    await screen.findByText("SBIN");
    fireEvent.change(screen.getByLabelText(/Add a logo for any company/), { target: { value: "NOPE" } });
    fireEvent.change(screen.getByLabelText("Logo file for the symbol above"), { target: { files: [file(3000)] } });
    await screen.findByText("No listed company has this symbol.");
  });
});
