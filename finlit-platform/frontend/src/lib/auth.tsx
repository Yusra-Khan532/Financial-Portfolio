// Who is signed in, and which plan they have. The server decides both; the website only reflects it.
// Visitors (no session) get the Basic experience. In demo mode (VITE_DEMO=1) there are no accounts and the plan is a local preview.
import { setSeesAllNow } from "./adminView";
import { createContext, useCallback, useContext, useEffect, useMemo, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend, sessionReading, setCsrf } from "./api";
import { DEMO } from "./demo";

/** The access TIER every gate written before task #410 checks (the server's entitlements.RANK). The plan itself is a PlanKey; its tier is tierOf(). */
export type Plan = "basic" | "silver" | "gold";
/** Task #410 (owner, 27 Nov 2026): the plans on sale, as on the landing page (landing/goliveData.js). */
export type PlanKey = "free" | "mfetf" | "equity" | "combined" | "gold" | "platinum";
export const PLAN_KEYS: readonly PlanKey[] = ["free", "mfetf", "equity", "combined", "gold", "platinum"];
const TIER_OF: Record<string, Plan> = { free: "basic", basic: "basic", mfetf: "silver", equity: "silver", combined: "silver", silver: "silver", gold: "gold", platinum: "gold" };
/** The tier a plan opens (entitlements.TIER_OF on the server). */
export const tierOf = (k: string | null | undefined): Plan => TIER_OF[String(k ?? "").toLowerCase()] ?? "basic";
let currentKey: PlanKey | null = null;
/** Task #410: the signed-in member's plan key, for plain helpers (badges); null before the account answer (and in tests that mock useAuth). */
export const planKeyOf = (): PlanKey | null => currentKey;
/** A plan value from the server read as a plan key ("basic" from an old answer is Free, "silver" the combined plan, as on the server). */
export const keyOf = (k: string | null | undefined): PlanKey => { const v = String(k ?? "").toLowerCase(); return (PLAN_KEYS as readonly string[]).includes(v) ? v as PlanKey : v === "silver" ? "combined" : "free"; };
/** Keeps lib/adminView's flag in step with the signed-in account, and returns it. */
const setSeesAll = (v: boolean): boolean => { setSeesAllNow(v); return v; };

export type User = { id: string; email: string; name: string | null; role: "investor" | "admin"; plan: PlanKey | Plan; verified: boolean; mfa: boolean; mfaOk: boolean; viewAs?: PlanKey | Plan | null; staySignedIn?: boolean };   // staySignedIn: task #914, administrators only
export type Limits = { watchlist_lists: number; watchlist_symbols: number; screens: number; baskets: number; compare: number; holdings: number; mf_holdings: number; etf_holdings: number; earnings_calls_per_month: number };
type Me = { user: User | null; plan: PlanKey | Plan; tier?: Plan; limits: Limits; csrf: string | null; showcase?: string[]; prismReportsPerDay?: number | null; features?: string[] };

/** Same numbers the server enforces (backend/finlit/auth/entitlements.py); the server is what actually applies them. */
export const LIMITS: Record<Plan, Limits> = {
  basic: { watchlist_lists: 0, watchlist_symbols: 0, screens: 3, baskets: 3, compare: 2, holdings: 0, mf_holdings: 0, etf_holdings: 0, earnings_calls_per_month: 0 },
  silver: { watchlist_lists: 3, watchlist_symbols: 30, screens: 20, baskets: 20, compare: 2, holdings: 30, mf_holdings: 30, etf_holdings: 15, earnings_calls_per_month: 0 },
  gold: { watchlist_lists: 50, watchlist_symbols: 1000, screens: 100, baskets: 100, compare: 4, holdings: 500, mf_holdings: 500, etf_holdings: 15, earnings_calls_per_month: 5 },
};
export const limitsFor = (plan: Plan): Limits => LIMITS[plan];

/** Demo preview only: a pretend member so the dashboard, appearance settings and plan preview can be shown without servers. */
const DEMO_USER: User = { id: "demo", email: "demo@finlit.example", name: "Demo member", role: "investor", plan: "gold", verified: true, mfa: false, mfaOk: false };

const VISITOR: Me = { user: null, plan: "basic", limits: LIMITS.basic, csrf: null, showcase: [] };

type Auth = {
  ready: boolean; user: User | null;
  /** The access tier (basic, silver, gold) the plan opens: what every gate written before task #410 checks. */
  plan: Plan;
  /** Task #410: the plan itself (free, mfetf, equity, combined, gold, platinum). */
  planKey: PlanKey;
  limits: Limits; isAdmin: boolean;
  /** An administrator in the "everything" view (lib/adminView): every plan's features at once. False while one plan is previewed, so the page is exactly that plan. */
  seesAll: boolean;
  /** Symbols whose full report the server sends to everyone (the free example). */
  showcase: string[];
  /** Task #311: FinLit Prism reports this member may open in a day (the server's plan table); null when not limited or not part of the plan. */
  prismReportsPerDay: number | null;
  /** Features an administrator opened to this member whatever the plan (the server's user_grants; administrators have all): "trading_lab". */
  features: string[];
  /** Re-read the session after a sign-in, sign-out or plan change; clears plan-dependent cached data. */
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
};
const Ctx = createContext<Auth | null>(null);

/** Cached API data that differs by plan: drop it whenever the account changes. */
const KEEP_KEYS = new Set(["me", "search-index", "content", "indices", "ipos"]);

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const q = useQuery<Me>({
    queryKey: ["me"], enabled: !DEMO, staleTime: 5 * 60_000, retry: 1, refetchOnWindowFocus: true,
    // The CSRF token is stored here, the moment the session arrives: a page's own effect (child effects run before this provider's) may
    // send a request in the very render that flips "ready", and without the token the server answers bad_csrf.
    queryFn: async () => { const m = await apiGet<Me>("/api/auth/me"); setCsrf(m.csrf); sessionReading(false); try { if (m.user) localStorage.setItem("finlit-member", "1"); else localStorage.removeItem("finlit-member"); } catch { /* private mode */ } return m; },
  });
  const me = DEMO ? VISITOR : q.data ?? VISITOR;
  // Task #616 rework 2: marked in render, before any page effect can send a POST; released when the session is known (or could not be read).
  if (!DEMO && q.isPending) sessionReading(true);
  useEffect(() => { if (!q.isPending) sessionReading(false); }, [q.isPending]);
  useEffect(() => { setCsrf(me.csrf); }, [me.csrf]);

  const clearPlanData = useCallback(() => { qc.removeQueries({ predicate: (q) => !KEEP_KEYS.has(String(q.queryKey[0])) }); }, [qc]);
  const refresh = useCallback(async () => {
    const before = qc.getQueryData<Me>(["me"]);
    const fresh = await qc.fetchQuery<Me>({ queryKey: ["me"], queryFn: () => apiGet<Me>("/api/auth/me"), staleTime: 0 });
    setCsrf(fresh.csrf);
    if (before?.user?.id !== fresh.user?.id || before?.plan !== fresh.plan) clearPlanData();
  }, [qc, clearPlanData]);
  const signOut = useCallback(async () => {
    try { await apiSend("POST", "/api/auth/logout"); } catch { /* already signed out */ }
    try { sessionStorage.removeItem("cms_admin_token"); } catch { /* ignore */ }   // the content-tools token must not outlive the account session
    setCsrf(null);
    qc.setQueryData<Me>(["me"], VISITOR);
    clearPlanData();
    qc.removeQueries({ queryKey: ["state"] });
  }, [qc, clearPlanData]);

  currentKey = DEMO ? null : keyOf(me.plan);
  const value = useMemo<Auth>(() => ({
    ready: DEMO || !q.isPending, user: DEMO ? DEMO_USER : me.user, plan: me.tier ?? tierOf(me.plan), planKey: DEMO ? "platinum" : keyOf(me.plan), limits: me.limits, isAdmin: me.user?.role === "admin", seesAll: setSeesAll(me.user?.role === "admin" && !me.user?.viewAs), showcase: me.showcase ?? [], prismReportsPerDay: me.prismReportsPerDay ?? null, features: me.features ?? [], refresh, signOut,
  }), [me, q.isPending, refresh, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const a = useContext(Ctx);
  if (!a) throw new Error("useAuth outside AuthProvider");
  return a;
}
/** The sign-in state, or null outside the provider: for small widgets inside pages that also render on their own (tests, previews). */
export function useAuthMaybe() {
  return useContext(Ctx);
}
