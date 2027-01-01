// Task #957: My investments report. The server names it in the session's features while the report is open to this member (the switch my_report, or an administrator); every way to the report asks here.
import { useAuthMaybe } from "./auth";
export const MY_REPORT = "my_report";
export const MY_REPORT_PATH = "/my-investments/report";
export const useMyReport = (): boolean => { const a = useAuthMaybe(); return !!a?.user && (a.features ?? []).includes(MY_REPORT); };
