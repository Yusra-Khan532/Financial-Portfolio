// @vitest-environment jsdom
// Task #854 (FinLit AI plan D15): Account > Appearance > "Notifications on this device", lib/push.ts and the service worker's push handlers.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { createHash } from "node:crypto";
import { afterEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({
  key: { enabled: true, publicKey: "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8" } as { enabled: boolean; publicKey?: string; note?: string },
  devices: [] as unknown[], support: "ok" as "ok" | "ios-install" | "no", here: null as string | null,
  on: vi.fn(), off: vi.fn(), kinds: vi.fn(), test: vi.fn(),
}));
vi.mock("../lib/push", async (orig) => {
  const m = await orig<typeof import("../lib/push")>();
  return { ...m, pushSupport: () => st.support, pushKey: async () => st.key, pushDevices: async () => ({ enabled: st.key.enabled, devices: st.devices, kinds: ["alerts", "reminders"] }),
    currentSubscription: async () => (st.here ? { endpoint: st.here } : null), switchOn: st.on, switchOff: st.off, setDeviceKinds: st.kinds, sendTest: st.test };
});
import { AccountPush } from "./AccountPush";
import { deviceLabel, endpointRef, keyBytes, pushSupport } from "../lib/push";
import sw from "../../public/sw.js?raw";

const PHONE = "https://fcm.googleapis.com/fcm/send/phone-1";
const ref = (e: string) => createHash("sha256").update(e).digest("hex").slice(0, 16);   // the server's push/api.py ref()
const dev = (id: number, endpoint: string, label: string, kinds = ["alerts", "reminders"]) =>
  ({ id, ref: ref(endpoint), label, service: "fcm.googleapis.com", kinds, since: "2026-12-20T05:00:00Z", lastSent: null, on: true, note: null });

afterEach(() => { cleanup(); st.devices = []; st.here = null; st.support = "ok"; st.key = { enabled: true, publicKey: "BP4z" }; vi.clearAllMocks(); });

describe("lib/push", () => {
  it("turns the server's base64url key into the 65 bytes PushManager takes", () => {
    const b = keyBytes("BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8");
    expect(b.length).toBe(65); expect(b[0]).toBe(4);
  });
  it("finds this device by the same short name the server gives its address", async () => {
    expect(await endpointRef(PHONE)).toBe(ref(PHONE));
  });
  it("names a device from the browser's own description", () => {
    expect(deviceLabel("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")).toBe("Chrome on Android");
    expect(deviceLabel("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1")).toBe("Safari on iPhone or iPad");
    expect(deviceLabel("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0")).toBe("Edge on Windows");
  });
  it("an iPhone takes notifications only from the app added to the Home Screen", async () => {
    const real = (await vi.importActual<typeof import("../lib/push")>("../lib/push")).pushSupport;
    const iphone = { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5, serviceWorker: {} } as unknown as Navigator;
    const win = (standalone: boolean) => ({ PushManager: class {}, matchMedia: () => ({ matches: standalone }) }) as unknown as Window;
    vi.stubGlobal("Notification", class {});
    expect(real(iphone, win(false))).toBe("ios-install");
    expect(real(iphone, win(true))).toBe("ok");
    expect(real({ userAgent: "Mozilla/5.0 (X11; Linux x86_64) Chrome/131", platform: "Linux", maxTouchPoints: 0 } as unknown as Navigator, {} as Window)).toBe("no");
    vi.unstubAllGlobals();
    expect(typeof pushSupport).toBe("function");
  });
});

describe("Notifications on this device", () => {
  it("says plainly when the team has not switched notifications on, and offers nothing", async () => {
    st.key = { enabled: false, note: "Notifications on this device are not switched on yet: the team sets them up on the server." };
    render(<AccountPush />);
    expect(await screen.findByText(/not switched on yet/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Switch on/ })).toBeNull();
  });
  it("tells an iPhone to add FinLit to the Home Screen first", async () => {
    st.support = "ios-install";
    render(<AccountPush />);
    expect(await screen.findByText(/add FinLit to your Home Screen first/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Switch on/ })).toBeNull();
  });
  it("switches on with the kinds chosen, and says why when the browser blocks it", async () => {
    render(<AccountPush />);
    const btn = await screen.findByRole("button", { name: "Switch on notifications here" });
    fireEvent.click(screen.getByRole("checkbox", { name: /My alerts/ }));                   // reminders only
    st.on.mockResolvedValueOnce({ why: "denied" });
    fireEvent.click(btn);
    expect(await screen.findByText(/blocked for FinLit in this browser's settings/)).toBeTruthy();
    expect(st.on).toHaveBeenCalledWith(["reminders"]);
    st.on.mockImplementationOnce(async () => { st.devices = [dev(1, PHONE, "Chrome on Android", ["reminders"])]; st.here = PHONE; return { device: st.devices[0] }; });
    fireEvent.click(screen.getByRole("button", { name: "Switch on notifications here" }));
    expect(await screen.findByText("Notifications are on for this device.")).toBeTruthy();
    expect(screen.getByText(/On for this device/).closest("p")!.textContent).toMatch(/Chrome on Android, since 20 Dec 2026/);
    expect((screen.getByRole("checkbox", { name: /My alerts/ }) as HTMLInputElement).checked).toBe(false);
    expect((screen.getByRole("checkbox", { name: /Reminders before results and calls/ }) as HTMLInputElement).checked).toBe(true);
  });
  it("on this device: change what it gets, send a test, switch off; another device can be stopped from here", async () => {
    st.devices = [dev(1, PHONE, "Chrome on Android"), dev(2, "https://fcm.googleapis.com/fcm/send/laptop-9", "Chrome on Windows")];
    st.here = PHONE;
    render(<AccountPush />);
    await screen.findByText(/On for this device/);
    st.kinds.mockResolvedValueOnce({ device: dev(1, PHONE, "Chrome on Android", ["reminders"]) });
    fireEvent.click(screen.getByRole("checkbox", { name: /My alerts/ }));
    await waitFor(() => expect(st.kinds).toHaveBeenCalledWith(1, ["reminders"]));
    st.test.mockResolvedValueOnce({ devices: 2, sent: 2 });
    fireEvent.click(screen.getByRole("button", { name: "Send a test" }));
    expect(await screen.findByText("A test notification was sent to 2 devices.")).toBeTruthy();
    expect(screen.getByText("Your other devices")).toBeTruthy();
    st.kinds.mockResolvedValueOnce({ device: dev(2, "https://fcm.googleapis.com/fcm/send/laptop-9", "Chrome on Windows", []) });
    fireEvent.click(screen.getByRole("button", { name: "Stop notifications on Chrome on Windows" }));
    expect(await screen.findByText("Chrome on Windows gets nothing from now on.")).toBeTruthy();
    expect(st.kinds).toHaveBeenLastCalledWith(2, []);
    st.off.mockImplementationOnce(async () => { st.devices = [{ ...dev(1, PHONE, "Chrome on Android"), on: false }]; st.here = null; });
    fireEvent.click(screen.getByRole("button", { name: "Switch off here" }));
    expect(await screen.findByText("Notifications are off for this device.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Switch on notifications here" })).toBeTruthy();
  });
});

describe("the service worker's push handlers", () => {
  type H = (e: unknown) => void;
  const load = () => {
    const handlers: Record<string, H[]> = {};
    const shown: { title: string; opts: { data: { url: string }; tag?: string } }[] = [];
    const opened: string[] = [];
    const self = {
      registration: { scope: "https://finlitventures.com/", showNotification: async (title: string, opts: never) => { shown.push({ title, opts }); } },
      location: { origin: "https://finlitventures.com" },
      clients: { matchAll: async () => [], openWindow: async (u: string) => { opened.push(u); }, claim: async () => undefined },
      addEventListener: (k: string, f: H) => { (handlers[k] ||= []).push(f); },
      skipWaiting: () => undefined,
    };
    new Function("self", "caches", "location", "fetch", sw)(self, {}, self.location, () => undefined);
    const fire = async (k: string, e: Record<string, unknown>) => { let p: Promise<unknown> = Promise.resolve(); handlers[k].forEach((f) => f({ ...e, waitUntil: (x: Promise<unknown>) => { p = x; } })); await p; };
    return { fire, shown, opened };
  };
  it("shows the notice with its own tag and opens only a page of this site", async () => {
    const w = load();
    await w.fire("push", { data: { json: () => ({ title: "TCS price above 4,000", body: "Now 4,012.50", url: "/stocks/TCS", tag: "finlit-41" }) } });
    expect(w.shown[0].title).toBe("TCS price above 4,000"); expect(w.shown[0].opts.tag).toBe("finlit-41"); expect(w.shown[0].opts.data.url).toBe("/stocks/TCS");
    await w.fire("push", { data: { json: () => ({ title: "x", url: "https://evil.example/" }) } });
    expect(w.shown[1].opts.data.url).toBe("/");
    await w.fire("notificationclick", { notification: { close: () => undefined, data: { url: "/stocks/TCS" } } });
    expect(w.opened).toEqual(["https://finlitventures.com/stocks/TCS"]);
    await w.fire("notificationclick", { notification: { close: () => undefined, data: { url: "//evil.example/x" } } });
    expect(w.opened.length).toBe(1);                                                    // another site is never opened
  });
});
