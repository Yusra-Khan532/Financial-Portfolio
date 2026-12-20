// Task #854 (FinLit AI plan D15): web push on the installable app. This browser's notification switch: whether it can take notifications at all,
// whether the team has switched them on (the server's key), and subscribing or unsubscribing through the site's own service worker (public/sw.js).
// The server keeps each device and what it gets (backend finlit/push/api.py); the browser's keys never leave it except to FinLit.
import { apiGet, apiSend } from "./api";

export type PushKind = "alerts" | "reminders";
export const PUSH_KINDS: { key: PushKind; label: string; hint: string }[] = [
  { key: "alerts", label: "My alerts", hint: "The alerts you set with the browser channel, and FinLit's built-in alerts on your watchlist." },
  { key: "reminders", label: "Reminders before results and calls", hint: "The evening before a company in your portfolio or watchlists has results or an earnings call (Friday covers the weekend and Monday)." },
];

export type PushDevice = { id: number; ref: string; label: string; service: string; kinds: PushKind[]; since: string; lastSent: string | null; on: boolean; note: string | null };
export type PushKey = { enabled: true; publicKey: string } | { enabled: false; note: string };

/** What this browser can do: "ok"; "ios-install" (an iPhone or iPad takes notifications only from the app added to the Home Screen); "no" (no web push). */
export function pushSupport(nav: Navigator = navigator, win: Window = window): "ok" | "ios-install" | "no" {
  const ios = /iP(hone|ad|od)/.test(nav.userAgent) || (nav.platform === "MacIntel" && (nav.maxTouchPoints || 0) > 1);
  const standalone = (win.matchMedia?.("(display-mode: standalone)").matches ?? false) || (nav as Navigator & { standalone?: boolean }).standalone === true;
  if (!("serviceWorker" in nav) || !("PushManager" in win) || typeof Notification === "undefined") return ios && !standalone ? "ios-install" : "no";
  return ios && !standalone ? "ios-install" : "ok";
}

/** The server's public key (base64url) as the bytes PushManager.subscribe() takes. */
export function keyBytes(b64u: string): Uint8Array {
  const s = b64u.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (b64u.length % 4)) % 4);
  const raw = atob(s);
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

/** A short name for this device, from the browser's own description (never sent anywhere but FinLit). */
export function deviceLabel(ua: string = navigator.userAgent): string {
  const os = /Android/.test(ua) ? "Android" : /iPhone|iPad|iPod/.test(ua) ? "iPhone or iPad" : /Windows/.test(ua) ? "Windows" : /Mac OS X/.test(ua) ? "Mac" : /Linux/.test(ua) ? "Linux" : "This device";
  const br = /Edg\//.test(ua) ? "Edge" : /Firefox\//.test(ua) ? "Firefox" : /Chrome\//.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : "browser";
  return `${br} on ${os}`;
}

export const pushKey = () => apiGet<PushKey>("/api/push/key");
export const pushDevices = () => apiGet<{ enabled: boolean; devices: PushDevice[]; kinds: PushKind[] }>("/api/push/devices");
export const setDeviceKinds = (id: number, kinds: PushKind[]) => apiSend<{ device: PushDevice }>("PATCH", `/api/push/devices/${id}`, { kinds });
export const sendTest = () => apiSend<{ devices: number; sent: number }>("POST", "/api/push/test");

async function registration(): Promise<ServiceWorkerRegistration> {
  const reg = (await navigator.serviceWorker.getRegistration()) ?? (await navigator.serviceWorker.register(`${import.meta.env.BASE_URL}sw.js`));
  return navigator.serviceWorker.ready.then(() => reg);
}

/** The short name the server gives this browser's address (the first 16 hex digits of its SHA-256), to find this device in the list. */
export async function endpointRef(endpoint: string): Promise<string> {
  const d = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint)));
  return Array.from(d.slice(0, 8), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** This browser's current subscription, if it has one. */
export async function currentSubscription(): Promise<PushSubscription | null> {
  if (pushSupport() !== "ok") return null;
  const reg = await navigator.serviceWorker.getRegistration();
  return (await reg?.pushManager.getSubscription()) ?? null;
}

/** Asks the browser's permission, subscribes with the server's key and tells FinLit. Returns the device, or why not ("denied" | "off"). */
export async function switchOn(kinds: PushKind[]): Promise<{ device: PushDevice } | { why: "denied" | "off"; note?: string }> {
  const key = await pushKey();
  if (!key.enabled) return { why: "off", note: key.note };
  const perm = await Notification.requestPermission();
  if (perm !== "granted") return { why: "denied" };
  const reg = await registration();
  const sub = (await reg.pushManager.getSubscription()) ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(key.publicKey) as BufferSource }));
  const j = sub.toJSON() as { endpoint: string; keys: { p256dh: string; auth: string } };
  return apiSend<{ device: PushDevice }>("POST", "/api/push/subscribe", { endpoint: j.endpoint, keys: j.keys, kinds, label: deviceLabel() });
}

/** Stops notifications on this browser: FinLit marks the device off and the browser drops its subscription. */
export async function switchOff(): Promise<void> {
  const sub = await currentSubscription();
  if (!sub) return;
  try { await apiSend("POST", "/api/push/unsubscribe", { endpoint: sub.endpoint }); } finally { await sub.unsubscribe().catch(() => false); }
}
