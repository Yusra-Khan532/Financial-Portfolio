// WhatsApp alerts (backend finlit/whatsapp.py; docs/WHATSAPP.md). A paid member connects by sending "START <code>" from their own WhatsApp to
// FinLit's number; only then does FinLit message them. The server says whether the gateway is set up ("available"), so the page never offers
// something that cannot work.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "./api";
import { useAuthMaybe } from "./auth";
import { DEMO } from "./demo";

export type WaState = {
  available: boolean; paid: boolean; state: "none" | "pending" | "active" | "stopped"; auto: boolean; number: string | null; code: string | null;
  codeExpires: string | null; link: string | null; botNumber: string | null; verifiedAt: string | null; sent30d: number;
  /** The sign-up mobile, masked (null when the account has none), and how the link was made. */
  mobile: string | null; via: "code" | "mobile" | null;
};
export type WaAdmin = {
  configured: boolean; hookKey: boolean; session: string; status: string; error: string | null; me: { id?: string; pushName?: string } | null; number: string | null;
  caps: { memberDaily: number; daily: number }; active: number; pending: number; stopped: number; sent24h: number; failed24h: number; received24h: number;
  lastEvent: { status: string; detail: string | null; at: string } | null;
};
export const WA_KEY = ["whatsapp-me"] as const;

/** The member's WhatsApp state; polls every 5 s while a code waits for the member's START message. */
export function useWhatsApp() {
  const auth = useAuthMaybe();
  const on = !!auth?.user && !DEMO;
  const q = useQuery({ queryKey: WA_KEY, queryFn: () => apiGet<WaState>("/api/me/whatsapp"), enabled: on, staleTime: 30_000,
    refetchInterval: (query) => (query.state.data?.state === "pending" && query.state.data?.code ? 5_000 : false) });
  const qc = useQueryClient();
  const put = (d: WaState) => qc.setQueryData(WA_KEY, d);
  const connect = useMutation({ mutationFn: () => apiSend<WaState>("POST", "/api/me/whatsapp/connect"), onSuccess: put });
  const useMobile = useMutation({ mutationFn: () => apiSend<WaState>("POST", "/api/me/whatsapp/use-mobile"), onSuccess: put });
  const setAuto = useMutation({ mutationFn: (auto: boolean) => apiSend<WaState>("PUT", "/api/me/whatsapp", { auto }), onSuccess: put });
  const stop = useMutation({ mutationFn: () => apiSend<WaState>("DELETE", "/api/me/whatsapp"), onSuccess: put });
  return { wa: on ? q.data : undefined, loading: on && q.isLoading, failed: q.isError, connect, useMobile, setAuto, stop };
}

/** Why the composer's WhatsApp box is off, or null when it can be ticked. */
export function waBlocked(wa: WaState | undefined): string | null {
  if (!wa || !wa.available) return "WhatsApp alerts are not switched on yet";
  if (!wa.paid) return "Part of every paid plan";
  if (wa.state !== "active") return "Connect WhatsApp on the Alerts page first";
  return null;
}
