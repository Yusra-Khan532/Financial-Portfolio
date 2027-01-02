// Task #958: what the new Alerts pages read and change (backend/finlit/alerts2/api.py), and the small rules the page and the form share.
// Every name, text and choice of an alert comes from the server's alerts.json (GET /api/alerts/v2/catalog); none is written here.
import { useCallback, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "../lib/api";
import type { AlertRow } from "../lib/alerts";
import { alertKeys } from "../lib/alerts";
import { useAlertsV2 } from "./open";

export type Kind = "stock" | "fund" | "etf" | "index";
export type Target = "all_stocks" | "all_funds" | "one";
export type Where = "whatsapp" | "dashboard" | "community";
export type Choice = { id: string; label: string; help: string };
export type Ready = { id: string; tab: string; applies_to: Kind[]; label: string; needs_one_name: boolean; value_type: "percent" | "number" | "price" | "none"; value_options: number[] | null; default_value: number | null;
  frequency_options: Choice[]; default_frequency: string; default_channel: Where; allowed_channels: Where[]; help: string | null };
export type Auto = { id: string; group: "stock" | "fund" | "plan" | "mkt"; name: string; description: string; frequency_options: Choice[]; default_frequency: string; default_channel: Where; allowed_channels: Where[]; always_on: boolean; personal: boolean };
export type NewsKind = { name: string; when: string };
export type Catalog = { automatic: Auto[]; ready_made: Ready[]; news: NewsKind[]; news_left_out: string };
export type Rule = { id: string; target: Target; kind: Kind | null; code: string | null; name: string | null; alert: string; value: number | null; label: string; frequency: string; channel: Where; status: "on" | "off" | "sent"; note: string | null; last_sent_at: string | null; waits?: boolean };
export type AutoRow = { alert: string; frequency: string; channel: Where; on: boolean };
export type OldAlert = AlertRow & { name: string | null };
export type Settings = { quiet_from: string | null; quiet_to: string | null; weekly_at: string; paused_until: string | null };
export type WhatsApp = { connected: boolean; phone_end: string | null; stopped: boolean; used: number; limit: number; resets_on: string; in_plan: boolean };
export type Page = { whatsapp: WhatsApp; plan: { key: string; alerts_used: number; alerts_limit: number }; has_holdings: boolean; community: { invite_url: string | null; tapped_join: boolean }; settings: Settings;
  rules: Rule[]; old: OldAlert[]; automatic: AutoRow[]; closed: Record<string, string>; unread: number };
export type Name = { kind: Kind; code: string; name: string; price?: number | null };
export type SentRow = { id: string; alert: string | null; kind: Kind | null; code: string | null; title: string; body: string; link: string | null; lines: string[]; rule: { id: string; status: "on" | "off" | "sent" | "deleted" } | null;
  place: { on: Where; text: string }; read: boolean; created_at: string };

const V2 = "/api/alerts/v2";
export const KEYS = { page: ["alerts2", "page"], catalog: ["alerts2", "catalog"], sent: ["alerts2", "sent"], one: (k: string, c: string) => ["alerts2", "one", k, c] };
const fresh = { cache: "reload" } as const;

export const usePage = () => useQuery({ queryKey: KEYS.page, enabled: useAlertsV2(), staleTime: 15_000, retry: 1, queryFn: () => apiGet<Page>(V2, fresh) });
export const useCatalog = (on = true) => useQuery({ queryKey: KEYS.catalog, enabled: useAlertsV2() && on, staleTime: Infinity, retry: 1, queryFn: () => apiGet<Catalog>(V2 + "/catalog") });
export const useOne = (kind: Kind | null, code: string | null) => useQuery({ queryKey: KEYS.one(kind ?? "", code ?? ""), enabled: !!kind && !!code, staleTime: 15_000, retry: 1,
  queryFn: () => apiGet<Name & { in_lists: boolean }>(`${V2}/one?kind=${kind}&code=${encodeURIComponent(code!)}`, fresh) });
export const findNames = (q: string) => apiGet<{ names: Name[] }>(`${V2}/names?q=${encodeURIComponent(q)}`, fresh).then((r) => r.names);
export const sentPage = (unread: boolean, cursor: string | null) => apiGet<{ sent: SentRow[]; next: string | null; unread: number }>(`${V2}/sent?unread=${unread ? 1 : 0}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`, fresh);
export const sentOne = (id: string) => apiGet<{ sent: SentRow[] }>(`${V2}/sent?id=${encodeURIComponent(id)}`, fresh).then((r) => r.sent[0] ?? null);

/** The sentence of a refused change; the site's own one when the server gave none. */
export const why = (e: unknown, other = "Not saved. Try again.") => (e as { body?: { detail?: string } })?.body?.detail || other;

export type NewRule = { target: Target; kind?: Kind; code?: string; alert: string; value?: number | string | null; frequency: string; channel: Where };
/** Every change. A switch is turned on the screen at once; when the save fails the old list is put back and the caller says so. */
export function useChange() {
  const qc = useQueryClient();
  const again = useCallback(() => { void qc.invalidateQueries({ queryKey: ["alerts2"], predicate: (q) => q.queryKey[1] !== "catalog" }); void qc.invalidateQueries({ queryKey: alertKeys.alerts }); }, [qc]);
  return useMemo(() => {
    const quick = async <T,>(edit: (p: Page) => Page, run: () => Promise<T>) => {
      await qc.cancelQueries({ queryKey: KEYS.page });
      const before = qc.getQueryData<Page>(KEYS.page);
      if (before) qc.setQueryData<Page>(KEYS.page, edit(before));
      try { return await run(); } catch (e) { if (before) qc.setQueryData(KEYS.page, before); throw e; } finally { again(); }
    };
    const slow = async <T,>(run: () => Promise<T>) => { try { return await run(); } finally { again(); } };
    return {
      again,
      add: (b: NewRule) => slow(() => apiSend<Rule>("POST", V2 + "/rules", b)),
      edit: (id: string, b: { value?: number | string | null; frequency?: string; channel?: Where; on?: boolean }) => slow(() => apiSend<Rule>("PATCH", `${V2}/rules/${id}`, b)),
      turn: (id: string, on: boolean) => quick((p) => ({ ...p, rules: p.rules.map((r) => (r.id === id ? { ...r, status: on ? "on" : "off" } : r)) }), () => apiSend<Rule>("PATCH", `${V2}/rules/${id}`, { on })),
      remove: (id: string) => quick((p) => ({ ...p, rules: p.rules.filter((r) => r.id !== id) }), () => apiSend("DELETE", `${V2}/rules/${id}`)),
      restore: (id: string) => slow(() => apiSend<Rule>("POST", `${V2}/rules/${id}/restore`)),
      auto: (alert: string, b: { on?: boolean; frequency?: string; channel?: Where }) => quick((p) => ({ ...p, automatic: p.automatic.map((a) => (a.alert === alert ? { ...a, ...b } : a)) }), () => apiSend<AutoRow>("PATCH", `${V2}/automatic/${alert}`, b)),
      settings: (b: Partial<{ quiet_from: string | null; quiet_to: string | null; weekly_at: string; pause: string | null }>) => slow(() => apiSend<Settings>("PATCH", V2 + "/settings", b)),
      old: (id: string, b: { status?: "active" | "paused"; value?: number }) => quick((p) => ({ ...p, old: p.old.map((a) => (a.id === id ? { ...a, ...b } : a)) }), () => apiSend("PATCH", `/api/alerts/${id}`, b)),
      oldRemove: (id: string) => quick((p) => ({ ...p, old: p.old.filter((a) => a.id !== id) }), () => apiSend("DELETE", `/api/alerts/${id}`)),
      joined: () => slow(() => apiSend("POST", V2 + "/community/joined")),
      code: (phone: string, agreed_text: string) => apiSend<{ phone_end: string }>("POST", V2 + "/whatsapp/start", { phone, agreed_text }),
      verify: (code: string) => slow(() => apiSend("POST", V2 + "/whatsapp/verify", { code })),
      disconnect: () => slow(() => apiSend("DELETE", V2 + "/whatsapp")),
      read: async (ids: string[] | null) => { try { return await apiSend<{ unread: number }>("POST", V2 + "/sent/read", ids ? { ids } : { all: true }); } finally { again(); void qc.invalidateQueries({ queryKey: alertKeys.notices }); } },
    };
  }, [qc, again]);
}

// ---------------------------------------------------------------- words and figures
export const num = (v: number) => v.toLocaleString("en-IN", { minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2 });
export const money = (v: number, kind: Kind | null) => (kind === "index" ? "" : "₹") + num(v);
export const KIND_NAME: Record<Kind, string> = { stock: "Stock", fund: "Mutual fund", etf: "ETF", index: "Index" };
export const whoOf = (r: { target: Target; name: string | null; code: string | null }) => (r.target === "all_stocks" ? "All your stocks" : r.target === "all_funds" ? "All your funds" : r.name ?? r.code ?? "");
/** The alert's sentence with its value in place: the form's rows that are not chosen show the usual value. */
export const withValue = (a: Ready, v: number | string | null, kind: Kind | null) => {
  if (a.value_type === "none") return a.label;
  if (v == null || v === "") return a.label.replace("{value}", kind === "index" ? "a level" : "a price").trim();   // "Goes above a price"
  return a.label.replace("{value}", a.value_type === "price" ? money(Number(v), kind) : String(v));
};
const IST = "Asia/Kolkata";
export const dayOf = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long", timeZone: IST });
export const shortDay = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: IST });
export const longDay = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "long", timeZone: IST });
export const clock = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", hour12: true, timeZone: IST }).toLowerCase();
export const phoneText = (end: string | null) => `+91 ••••• •${end ?? ""}`;
/** Why a WhatsApp alert stands on the dashboard now, or "" when WhatsApp messages go out. */
export const waClosed = (w: WhatsApp) => (!w.in_plan ? "Not in your plan" : !w.connected ? "WhatsApp is off" : w.used >= w.limit ? "Limit used" : "");
/** Whether an alert is one of the plan's alerts that are full. */
export const planFull = (p: Page) => p.plan.alerts_used >= p.plan.alerts_limit;
export const fullText = (p: Page) => `Your plan allows ${p.plan.alerts_limit} alerts. Turn one off, or see Plans.`;
