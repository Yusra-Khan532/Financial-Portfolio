// Task #958: whether the new Alerts feature is open to this member (the switch alerts_v2, off by default). The server names it in the session's features.
import { useAuthMaybe } from "../lib/auth";
export const ALERTS_V2 = "alerts_v2";
export const useAlertsV2 = (): boolean => { const a = useAuthMaybe(); return !!a?.user && (a.features ?? []).includes(ALERTS_V2); };
