// Task #660 (06-ab2, 07-ab7): the report's watchlist and alert buttons say what they do and what is already set.
// - Watch: "Add to watchlist" until the share is on a list, then "On watchlist ✓". With two or more lists, the first press opens a small menu of the
//   lists, so the member picks one (it closes on a tap outside or Escape).
// - Alert: "Set alert" opens the composer as before; once the member has alerts on this share it reads "Alert set · N" and leads to them on /alerts.
import { useId, useRef, useState } from "react";
import { Link } from "react-router";
import { AddAlertButton, useAlertsV2 } from "../alerts2/AddAlert";   // task #958
import { AlertButton } from "../components/AlertComposer";
import { Icon } from "../lib/icons";
import { useAlerts } from "../lib/alerts";
import { useAuth } from "../lib/auth";
import { useOutside } from "../lib/outside";
import { useWatchlist } from "../lib/watchlist";
import "../styles/reportwatch660.css";

export const WATCH_ADD = "Add to watchlist", WATCH_ON = "On watchlist ✓";

export function ReportWatch({ symbol, watch, toggleWatch, canAdd, addTo, locked, className }: {
  symbol: string; watch: boolean; toggleWatch: () => void; canAdd: () => boolean; addTo: (listId?: string) => void; locked: boolean; className: string;
}) {
  const { lists } = useWatchlist();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement>(null);
  const id = useId();
  useOutside(open, [box], () => setOpen(false));
  const press = () => {
    if (watch || lists.length < 2) { toggleWatch(); return; }
    if (open) { setOpen(false); return; }
    if (canAdd()) setOpen(true);   // the plan checks run first, so a member without the plan sees the upgrade note, not the menu
  };
  return (
    <span ref={box} className="rw-box" onKeyDown={(e) => { if (e.key === "Escape" && open) { e.stopPropagation(); setOpen(false); } }}>
      <button type="button" className={className} aria-pressed={watch} aria-label={watch ? `On watchlist: ${symbol}; press to remove it` : `Add to watchlist: ${symbol}`}
        {...(!watch && lists.length > 1 ? { "aria-haspopup": "menu" as const, "aria-expanded": open, "aria-controls": id } : {})} onClick={press}>
        <Icon name="spark" /><span>{watch ? WATCH_ON : WATCH_ADD}</span>{locked && <Icon name="lock" className="lk" />}
      </button>
      {open && (
        <ul id={id} className="rw-menu" role="menu" aria-label="Add to which list">
          {lists.map((l, i) => (
            <li key={l.id} role="none">
              <button type="button" role="menuitem" autoFocus={i === 0} onClick={() => { setOpen(false); addTo(l.id); }}>
                <span>{l.name}</span><small>{l.symbols.length} {l.symbols.length === 1 ? "share" : "shares"}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
    </span>
  );
}

/** "Set alert", or "Alert set · N" with a link to this share's alerts once the member has some. */
export function ReportAlert({ symbol, className, label }: { symbol: string; className: string; label: string }) {
  const { user } = useAuth(), v2 = useAlertsV2();
  if (v2) return <AddAlertButton kind="stock" code={symbol} className={className} />;   // task #958
  if (!user) return <AlertButton symbol={symbol} className={className} label={label} />;
  return <AlertCount symbol={symbol} className={className} label={label} />;
}

function AlertCount({ symbol, className, label }: { symbol: string; className: string; label: string }) {
  const { alerts } = useAlerts();
  const n = alerts.filter((a) => a.symbol === symbol && a.status !== "done").length;
  if (!n) return <AlertButton symbol={symbol} className={className} label={label} />;
  return (
    <Link className={className} to={`/alerts?q=${encodeURIComponent(symbol)}`} aria-label={`Alert set · ${n}: ${n === 1 ? "one alert" : `${n} alerts`} for ${symbol}, see ${n === 1 ? "it" : "them"}`}>
      <Icon name="bell" /><span>Alert set · {n}</span>
    </Link>
  );
}
