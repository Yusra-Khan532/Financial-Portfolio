// @vitest-environment jsdom
// WhatsApp alerts: the Alerts page card in each state, and the rule for the composer's WhatsApp box. Hidden while the server has no gateway;
// free members see the plan it needs (nothing is ever sent to them); a paid member connects with START and a code from their own WhatsApp.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { waBlocked, type WaState } from "../lib/whatsapp";

const BASE: WaState = { available: true, paid: true, state: "none", auto: true, number: null, code: null, codeExpires: null, link: null, botNumber: "+919000000001", verifiedAt: null, sent30d: 0, mobile: null, via: null };
const h = vi.hoisted(() => ({ wa: undefined as WaState | undefined, calls: [] as string[], upgrade: [] as string[] }));
const m = (name: string) => ({ isPending: false, mutate: (v?: unknown) => h.calls.push(name + (v === undefined ? "" : ":" + String(v))) });
vi.mock("../lib/whatsapp", async (orig) => ({ ...(await orig<typeof import("../lib/whatsapp")>()),
  useWhatsApp: () => ({ wa: h.wa, loading: false, failed: false, connect: m("connect"), useMobile: m("mobile"), setAuto: m("auto"), stop: m("stop") }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ upgrade: (p: string) => h.upgrade.push(p), toast: () => {} }) }));
import { WhatsAppAlerts } from "./WhatsAppAlerts";

afterEach(() => { cleanup(); h.calls.length = 0; h.upgrade.length = 0; });
const show = (wa: Partial<WaState> | undefined) => { h.wa = wa && { ...BASE, ...wa }; return render(<WhatsAppAlerts />); };

describe("WhatsApp alerts card", () => {
  it("is not shown until the server has the gateway", () => {
    expect(show({ available: false }).container.innerHTML).toBe("");
    expect(show(undefined).container.innerHTML).toBe("");
  });
  it("tells a free member it is part of the paid plans, with no Connect button", () => {
    show({ paid: false });
    expect(screen.getByText(/part of every paid plan/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Connect WhatsApp/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /See the plans/ }));
    expect(h.upgrade).toEqual(["silver"]);
  });
  it("lets a paid member connect, then shows the code, the wa.me link and the number to message", () => {
    show({});
    fireEvent.click(screen.getByRole("button", { name: /Connect WhatsApp/ }));
    expect(h.calls).toEqual(["connect"]);
    cleanup();
    show({ state: "pending", code: "AB23CD", link: "https://wa.me/919000000001?text=START%20AB23CD" });
    expect(screen.getByText("START AB23CD")).toBeTruthy();
    expect(screen.getByText("+919000000001")).toBeTruthy();
    const a = screen.getByRole("link", { name: /Open WhatsApp/ }) as HTMLAnchorElement;
    expect(a.href).toBe("https://wa.me/919000000001?text=START%20AB23CD");
    expect(a.rel).toContain("noopener");
    expect(screen.getByRole("status").textContent).toBe("Waiting for your message");
  });
  it("when connected: the masked number, the automatic-alerts switch and Disconnect", () => {
    show({ state: "active", number: "+91 ••••••5678", sent30d: 3 });
    expect(screen.getByText("+91 ••••••5678")).toBeTruthy();
    expect(screen.getByText(/3 messages in the last 30 days/)).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(h.calls).toEqual(["auto:false", "stop"]);
  });
  it("offers the sign-up mobile first, with one tap, and the code for another number", () => {
    show({ mobile: "+91 ••••••5670" });
    expect(screen.getByText(/mobile number you gave when you signed up/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Send my alerts to \+91 ••••••5670/ }));
    fireEvent.click(screen.getByRole("button", { name: "Use another WhatsApp number" }));
    expect(h.calls).toEqual(["mobile", "connect"]);
  });
  it("after STOP it can be connected again", () => {
    show({ state: "stopped" });
    expect(screen.getByText(/WhatsApp alerts are off/)).toBeTruthy();
    expect(screen.getByRole("button", { name: /Connect WhatsApp/ })).toBeTruthy();
  });
});

describe("the composer's WhatsApp box", () => {
  it("can be ticked only by a connected paid member, and says why otherwise", () => {
    expect(waBlocked(undefined)).toMatch(/not switched on/);
    expect(waBlocked({ ...BASE, paid: false })).toBe("Part of every paid plan");
    expect(waBlocked({ ...BASE, state: "pending" })).toMatch(/Connect WhatsApp/);
    expect(waBlocked({ ...BASE, state: "active" })).toBeNull();
    const src = readFileSync("src/components/AlertComposer.tsx", "utf8");
    expect(src).toMatch(/wa\?\.available && <label/);
    expect(src).toMatch(/disabled=\{!!waNo\}/);
  });
  it("uses theme tokens only (no fixed colours)", () => {
    const css = readFileSync("src/styles/whatsapp.css", "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css.match(/#[0-9a-f]{3,6}\b/gi) ?? []).toEqual([]);
  });
});
