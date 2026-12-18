// Task #775 (FinLit AI plan D16): actions from chat and asking back. The server only PROPOSES (the `action` event: add to or take off a watchlist,
// set an alert, save a screen) or asks back (the `clarify` event: which company, which period). Nothing changes until the member presses the
// button, and then the change goes through the site's own stores and routes, with the member's session and CSRF token: the watchlist store
// (saved whole by PUT /api/me/watchlist, checked against the plan first), POST /api/alerts (the alert engine's own checks: plan, limit,
// duplicate) and the saved screens store (PUT /api/me/screens). What the member did is reported back (POST /api/ask/actions/<id>).
import { apiSend, ApiError } from "./api";
import { saveWatchlist } from "./account";
import { watch, type WState } from "./watchlist";
import { screens } from "./screens";
import type { State } from "./screener";

export type AskActionKind = "watch_add" | "watch_remove" | "alert_set" | "screen_save";
export type AlertBody = { symbol: string; metric: string; op: "above" | "below" | "event"; value: number | null; channels: string[]; repeat: "once" | "every"; note?: string };
export type AskAction = {
  id: string; kind: AskActionKind; title: string; text: string; confirm: string; note: string;
  symbols: string[]; names: Record<string, string>; list: { name: string } | null;
  alert?: AlertBody; screen?: { name: string; state: State };
};
export type AskClarifyOption = { label: string; ask: string };
export type AskClarify = { question: string; options: AskClarifyOption[]; skip: AskClarifyOption | null };

const KINDS: readonly AskActionKind[] = ["watch_add", "watch_remove", "alert_set", "screen_save"];
const SYM = /^[A-Z0-9&\-.]{1,20}$/;
const str = (x: unknown, n: number): string => (typeof x === "string" ? x.trim().slice(0, n) : "");
const num = (x: unknown): number | null => (typeof x === "number" && Number.isFinite(x) ? x : null);

/** The `action` event, checked: a known kind, an id of 32 hex characters, symbols as the site writes them, an alert body of the alert route's
 *  own shape and a screen of the screener's own shape. Null when anything needed is missing: no button is drawn from a broken event. */
export function safeAction(e: unknown): AskAction | null {
  const r = e as Record<string, unknown> | null;
  const kind = KINDS.find((k) => k === r?.kind);
  const id = str(r?.id, 32);
  if (!r || !kind || !/^[0-9a-f]{32}$/.test(id)) return null;
  const symbols = (Array.isArray(r.symbols) ? r.symbols : []).filter((s): s is string => typeof s === "string" && SYM.test(s)).slice(0, 5);
  const namesIn = (r.names && typeof r.names === "object" ? r.names : {}) as Record<string, unknown>;
  const names: Record<string, string> = {};
  for (const s of symbols) names[s] = str(namesIn[s], 80) || s;
  const listName = str((r.list as { name?: unknown } | null)?.name, 28);
  const out: AskAction = { id, kind, title: str(r.title, 60) || "Confirm", text: str(r.text, 400), confirm: str(r.confirm, 30) || "Confirm",
    note: str(r.note, 240), symbols, names, list: listName ? { name: listName } : null };
  if (kind === "watch_add" || kind === "watch_remove") return symbols.length ? out : null;
  if (kind === "alert_set") {
    const a = r.alert as Record<string, unknown> | null;
    const op = a?.op === "above" || a?.op === "below" || a?.op === "event" ? a.op : null;
    const sym = str(a?.symbol, 20).toUpperCase(), metric = str(a?.metric, 40);
    if (!a || !op || !SYM.test(sym) || !/^[a-z0-9_]{1,40}$/.test(metric)) return null;
    return { ...out, alert: { symbol: sym, metric, op, value: num(a.value), channels: ["app"], repeat: a.repeat === "every" ? "every" : "once", note: str(a.note, 140) || undefined } };
  }
  const sc = r.screen as { name?: unknown; state?: { ranges?: unknown; sectors?: unknown; bands?: unknown } } | null;
  const name = str(sc?.name, 40);
  if (!sc || !name || !sc.state || typeof sc.state.ranges !== "object" || !sc.state.ranges) return null;
  const ranges: Record<string, { min?: number; max?: number }> = {};
  for (const [k, v] of Object.entries(sc.state.ranges as Record<string, unknown>)) {
    if (!/^[a-z0-9_]{1,30}$/.test(k) || !v || typeof v !== "object") continue;
    const lo = num((v as { min?: unknown }).min), hi = num((v as { max?: unknown }).max);
    if (lo != null || hi != null) ranges[k] = { ...(lo != null ? { min: lo } : {}), ...(hi != null ? { max: hi } : {}) };
  }
  const sectors = (Array.isArray(sc.state.sectors) ? sc.state.sectors : []).map((s) => str(s, 80)).filter(Boolean).slice(0, 5);
  if (!Object.keys(ranges).length && !sectors.length) return null;
  return { ...out, screen: { name, state: { ranges, sectors, bands: [] } as unknown as State } };
}

/** The `clarify` event, checked: at most six choices of plain text, each a question to send (at most 1,000 characters, the box's own limit). */
export function safeClarify(e: unknown): AskClarify | null {
  const r = e as { question?: unknown; options?: unknown; skip?: unknown } | null;
  const opt = (x: unknown): AskClarifyOption | null => { const o = x as { label?: unknown; ask?: unknown } | null; const label = str(o?.label, 90), ask = str(o?.ask, 1000); return label && ask.length >= 2 ? { label, ask } : null; };
  const options = (Array.isArray(r?.options) ? r.options : []).map(opt).filter((o): o is AskClarifyOption => !!o).slice(0, 6);
  const question = str(r?.question, 140);
  if (!question || !options.length) return null;
  return { question, options, skip: opt(r?.skip) };
}

/** A typed ask the panel sends to the server on every plan (the server proposes; the free plan's written answers stay off): the same words the
 *  server reads (backend ask/actions.py detect), loosely. A question about the site ("how do I add a stock to my watchlist?") is not one. */
const HELP = /^(?:how|what|why|where|when|which|who|whose|is|are|does|did|do i|do you|can i|could i|should|would i|will)\b/i;
const POLITE = /^(?:(?:please|pls|kindly) )?(?:can|could|would|will) you\b|^(?:please|pls|kindly)\b/i;
// read on the question cut to single spaces, so each pattern has one literal space and no two optional spaces meet (linear in its length)
const COMMAND = /\b(?:add|put|include|save|keep|place|pin|move|remove|delete|drop|take|unwatch|clear) .+\bwatch(?:-| )?lists?\b|\b(?:alert|notify|ping|warn) me\b|\bset (?:up )?(?:(?:an?|my|the) )?(?:price )?alerts?\b|\b(?:tell|remind|inform) me (?:\d{1,2} days? )?(?:when|if|once|whenever|before)\b|\bsave (?:(?:this|the|that|my|these) )?(?:screen|filters?)\b/i;
export const isChatCommand = (raw: string): boolean => {
  if (raw.length > 300) return false;
  const q = raw.replace(/\s+/g, " ").trim();
  return COMMAND.test(q) && (!HELP.test(q) || POLITE.test(q));
};

export type ActionResult = { ok: boolean; text: string; code?: string; undo?: () => Promise<string> };
const reason = (e: unknown, fallback: string): { text: string; code: string } => {
  if (e instanceof ApiError) return { text: e.body?.detail || fallback, code: String(e.body?.status || "failed").replace(/[^a-z_]/g, "").slice(0, 40) || "failed" };
  return { text: fallback, code: "failed" };
};

/** The member's watchlists after the change, made on a copy: `listId` an existing list, or a new list of that name. */
export function changedLists(s: WState, kind: "watch_add" | "watch_remove", symbols: string[], target: { id?: string; newName?: string } | null): { next: WState; listId: string | null; changed: string[] } {
  const lists = s.lists.map((l) => ({ ...l, symbols: [...l.symbols] }));
  const meta = { ...s.meta };
  const changed: string[] = [];
  if (kind === "watch_remove") {
    for (const l of lists) if (!target?.id || l.id === target.id) for (const sym of symbols) if (l.symbols.includes(sym)) { l.symbols = l.symbols.filter((x) => x !== sym); if (!changed.includes(sym)) changed.push(sym); }
    return { next: { ...s, lists, meta }, listId: target?.id ?? null, changed };
  }
  let listId = target?.id ?? lists[0]?.id ?? "main";
  if (target?.newName) { listId = "c" + Math.random().toString(36).slice(2, 8); lists.push({ id: listId, name: target.newName.slice(0, 28), symbols: [] }); }
  const l = lists.find((x) => x.id === listId) ?? lists[0];
  for (const sym of symbols) if (l && !l.symbols.includes(sym)) { l.symbols.push(sym); changed.push(sym); if (!meta[sym]) meta[sym] = { added: Date.now() }; }
  return { next: { ...s, lists, meta }, listId: l?.id ?? null, changed };
}

/** Runs a confirmed action through the site's own store or route. `synced`: the member's plan keeps watchlists on the account (lib/sync.tsx),
 *  so the change is saved and checked by the server first; otherwise it stays in this browser, as the Watchlist page does on that plan. */
export async function runAction(a: AskAction, opts: { synced: boolean; listTarget?: { id?: string; newName?: string } | null; screensMax: number }): Promise<ActionResult> {
  if (a.kind === "watch_add" || a.kind === "watch_remove") {
    const before = watch.get();
    const { next, listId, changed } = changedLists(before, a.kind, a.symbols, opts.listTarget ?? null);
    const named = (syms: string[]) => syms.map((s) => a.names[s] || s).join(", ");
    const listName = next.lists.find((l) => l.id === listId)?.name ?? "your watchlist";
    if (!changed.length) return { ok: true, text: a.kind === "watch_add" ? `Already on “${listName}”: nothing to add.` : "Not on your watchlists: nothing to take off.", code: "unchanged" };
    if (opts.synced) {
      try { await saveWatchlist({ lists: next.lists, meta: next.meta }); }
      catch (e) { return { ok: false, ...reason(e, "The watchlist could not be saved just now. Please try again.") }; }
    }
    // the same store the Watchlist page reads, loaded without saving again (already saved above): every page showing the lists is up to date
    watch.replace({ lists: next.lists, meta: next.meta, ...(before.seeded ? { seeded: true } : {}) });
    const undo = async () => {
      const back = { lists: before.lists, meta: before.meta };
      if (opts.synced) await saveWatchlist(back);
      watch.replace({ ...back, ...(before.seeded ? { seeded: true } : {}) });
      return "Undone: the watchlist is as it was.";
    };
    return { ok: true, text: a.kind === "watch_add" ? `Added ${named(changed)} to “${listName}”.` : `Took ${named(changed)} off your watchlists.`, undo };
  }
  if (a.kind === "alert_set" && a.alert) {
    try {
      const made = await apiSend<{ id: string; alreadyMet?: boolean }>("POST", "/api/alerts", a.alert);
      return { ok: true, text: "Alert set." + (made?.alreadyMet ? " The condition is already met, so you will hear at the next check." : " You will find it under Alerts."),
        undo: async () => { await apiSend("DELETE", `/api/alerts/${encodeURIComponent(made.id)}`); return "Undone: the alert is removed."; } };
    } catch (e) { return { ok: false, ...reason(e, "The alert could not be set just now. Please try again.") }; }
  }
  if (a.kind === "screen_save" && a.screen) {
    const saved = screens.get(), name = a.screen.name;
    if (saved.length >= opts.screensMax && !saved.some((s) => s.name === name))
      return { ok: false, text: `Your plan keeps up to ${opts.screensMax} saved screens. Remove one first on the Stock screener.`, code: "plan_limit" };
    const old = saved.find((s) => s.name === name), at = saved.findIndex((s) => s.name === name);
    screens.save(name, a.screen.state, opts.screensMax);
    return { ok: true, text: `Saved “${name}” in your saved screens.`, undo: async () => { screens.remove(name); if (old) screens.restore(old, at); return "Undone: the screen is removed."; } };
  }
  return { ok: false, text: "This could not be done here. Please use the page itself.", code: "failed" };
}

/** What the member did with the proposal; never in the way of the action itself. */
export function reportOutcome(id: string, outcome: "done" | "cancelled" | "failed" | "undone", code?: string): void {
  if (!/^[0-9a-f]{32}$/.test(id)) return;
  void apiSend("POST", `/api/ask/actions/${id}`, code ? { outcome, code } : { outcome }).catch(() => undefined);
}
