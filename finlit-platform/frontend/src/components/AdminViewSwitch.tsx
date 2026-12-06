// What an administrator sees (founder, 14 Nov 2026): every plan's features at once ("Everything", the default), or exactly what one plan sees, to check it.
// Switching reloads the page so every answer is asked for again as the new view (lib/adminView adds the "view as" header; the server serves the request as
// that plan). Task #553 (HEADER-SPEC "Account menu"): the switch is "View the site as…" in the account menu's Admins only group (and the phone menu), so
// the header's select and the "View: Everything (admin)" strip are gone; while a plan is previewed this strip under the header still says so, with a way back.
import { useAuth } from "../lib/auth";
import { getAdminView, setAdminView, type AdminView } from "../lib/adminView";
import { planName } from "../lib/planNames";
import "../styles/adminView.css";

const LABEL: Record<AdminView, string> = { all: "Everything", free: planName("free"), mfetf: planName("mfetf"), equity: planName("equity"), combined: planName("combined"), gold: planName("gold"), platinum: planName("platinum") };   // task #410
const go = (v: AdminView) => { setAdminView(v); window.location.reload(); };

export function AdminViewStrip() {
  const { isAdmin } = useAuth();
  const v = getAdminView();
  if (!isAdmin || v === "all") return null;
  return (
    <div className="avw-strip" role="status">
      <span>Previewing the <b>{LABEL[v]}</b> plan: the site shows exactly what a {LABEL[v]} member sees.</span>
      <button type="button" onClick={() => go("all")}>Back to everything</button>
    </div>
  );
}
