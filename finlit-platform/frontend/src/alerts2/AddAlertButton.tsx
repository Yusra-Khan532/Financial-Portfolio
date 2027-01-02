// Task #958: "Add alert" on a company, fund or ETF page and on a watchlist row, "Alerts 2" once the member has some for that name. It opens the one form with the
// name already chosen. Shown only while the new Alerts feature is open to the member (the callers ask useAlertsV2).
import { Suspense, lazy, useState } from "react";
import { shortName } from "../lib/companyLabel";
import { usePage, type Kind } from "./data";
import { useMessage } from "./parts";
import { AlertIcon } from "./icons";

const AlertForm = lazy(() => import("./AlertForm").then((m) => ({ default: m.AlertForm })));

export function AddAlertButton({ kind, code, name: given, className, small = false }: { kind: Kind; code: string; name?: string; className?: string; small?: boolean }) {
  const name = given && shortName(given);   // no "Ltd" or "Limited" in the feature
  const page = usePage(), [open, setOpen] = useState(false), [message, say] = useMessage();
  const n = page.data ? page.data.rules.filter((r) => r.status === "on" && r.kind === kind && r.code === code).length + (kind === "stock" ? page.data.old.filter((a) => a.status === "active" && !a.list && a.symbol === code).length : 0) : 0;
  const words = n ? `Alerts ${n}` : "Add alert";
  return <>
    <button type="button" className={className ?? "al2-ab al2-pg" + (n ? " on" : "")} aria-haspopup="dialog" aria-label={`${words}, ${name ?? code}`} title={words} onClick={() => setOpen(true)}><AlertIcon id="bell" />{small ? n > 0 && <span>{n}</span> : <span>{words}</span>}</button>
    {open && <Suspense fallback={null}><AlertForm open={{ name: { kind, code, name } }} onClose={() => setOpen(false)} say={say} /></Suspense>}
    {message}
  </>;
}
