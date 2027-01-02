// 25 Dec 2026 (founder: "these hidden parameter should be visible in admin view"): the place under a part's factors (or a horizon's signals) where the report
// says that more is counted than listed. A member gets the two empty blurred rows (LockedRows). An administrator who sees everything gets the rows
// themselves, from their own answer (GET /api/prism/private, which the server gives to administrators only); while previewing a plan ("View as"), an
// administrator gets exactly what that plan's members get. On paper everyone gets the blurred rows, so a printed or saved report never carries more.
import { useAuthMaybe } from "../../../lib/auth";
import { usePrismPrivate, type PrivatePart, type PrivateRow, type PrivateSignal } from "../../../lib/prismPrivate";
import { READING_FILL, READING_WORD, STANDING_WORD, standing, type PrismReport, type Reading } from "../../../lib/prism";
import { BADGE_WORD } from "../../../lib/prismReport";
import { Icon } from "../../../lib/icons";
import { DropChev } from "../../DropChev";
import { LockedRows } from "./LockedRows";

type At = { part: string } | { horizon: "shortTerm" | "longTerm" };
export const useSeesPrivate = (): boolean => { const a = useAuthMaybe(); return a?.isAdmin === true && a.seesAll === true; };

const plain = (t: string) => t.replace(/(\d)x\b/g, "$1×").replace(/(^|[\s(+:])-(?=\d)/g, "$1−");

function Head({ children }: { children: React.ReactNode }) {
  return <p className="pzr-adm-h"><span className="pzr-adm-c"><Icon name="lock" />Administrators only</span><span>{children}</span></p>;
}

/** Drawn like a listed factor (Factors.tsx Row): the same bar, reading, badge and standing words. */
function FactorRow({ r }: { r: PrivateRow }) {
  const k = r.readingKey as Reading | null, code = (r.statusKey && r.statusKey in BADGE_WORD ? r.statusKey : "A") as keyof typeof BADGE_WORD, st = standing({ status: code, reading: k ?? undefined });
  return (
    <li className={"pzr-fr " + st}>
      <span className="pzr-fr-n"><b>{r.label}</b>{r.note && <small>{plain(r.note)}</small>}</span>
      <span className="pzr-fr-v" data-l="Value">{plain(r.value)}</span>
      <span className="pzr-fr-b" data-l="Position"><span className={"pzr-pb " + st} aria-hidden="true"><span className="pzr-pb-t"><i style={{ width: `${k ? READING_FILL[k] : 0}%` }} /></span></span></span>
      <span className="pzr-fr-p" data-l="Reading">{k ? <span className={"pzr-rd " + k}>{READING_WORD[k]}</span> : <span className="pzr-rd none">—</span>}</span>
      <span className="pzr-fr-s" data-l="Status"><span className={"pzr-badge s" + code}><i aria-hidden="true" />{BADGE_WORD[code]}</span><span className={"pzr-sw " + st}><i aria-hidden="true" />{STANDING_WORD[st]}</span></span>
    </li>
  );
}

function SignalRow({ s }: { s: PrivateSignal }) {
  const g = s.way ?? "unavailable";
  return (
    <li className={"pzt-sg " + g}>
      <span className="pzt-sg-n"><b>{s.label}</b>{s.detail && <small>{plain(s.detail)}</small>}</span>
      <span className="pzt-sg-b" aria-hidden="true"><i className="pzt-sg-t">{(g === "supporting" || g === "adverse") && <em className={g === "supporting" ? "up" : "dn"} style={{ width: "50%" }} />}</i></span>
      <span className="pzt-sg-w"><i aria-hidden="true">{g === "supporting" ? "▲" : g === "adverse" ? "▼" : g === "neutral" ? "◆" : "–"}</i>{s.reading}</span>
    </li>
  );
}

function Private({ report, at, note }: { report: PrismReport; at: At; note: string }) {
  const q = usePrismPrivate(report.id), d = q.data;
  if (!d) return <><LockedRows note={note} />{q.isError && <p className="pzr-lock-t pzr-noprint" role="status">The administrators' rows could not be loaded just now.</p>}</>;
  const part: PrivatePart | undefined = "part" in at ? d.parts.find((p) => p.key === at.part) : undefined, h = "horizon" in at ? d[at.horizon] : undefined;
  return (
    <>
      <div className="pzr-adm pzr-noprint">
        <Head>Counted in this score and kept from members, who see two blurred rows here.{h?.required ? ` ${h.available} of ${h.required} signals worked out.` : ""}</Head>
        {part && <ul className="pzr-fl">{part.rows.map((r) => <FactorRow key={r.label} r={r} />)}</ul>}
        {h && <><ul className="pzt-sgl">{h.rows.map((s) => <SignalRow key={s.label} s={s} />)}</ul>
          <details className="pzr-adm-d xdd"><summary>Settings behind the signals listed above<DropChev /></summary>
            <dl>{h.settings.map((s) => <div key={s.label}><dt>{s.label}</dt><dd>{plain(s.detail) || "—"}</dd></div>)}</dl>{h.note && <p>{plain(h.note)}</p>}</details></>}
      </div>
      <div className="pzr-adm-print"><LockedRows note={note} /></div>
    </>
  );
}

export function NotListed({ report, at, note }: { report: PrismReport; at: At; note: string }) {
  return useSeesPrivate() ? <Private report={report} at={at} note={note} /> : <LockedRows note={note} />;
}
