// Global Desk Part 21 (task #650, docs/WORLD.md D125-D127): the workspace's panels, one lazy chunk (Workspace.tsx loads it only when a panel is on
// screen, so the desk's first paint does not wait for it). Each panel asks the route of its own part, so each keeps that part's gate and plan check:
// the markets strip and coverage and tone are public (Parts 7 and 5); the calendar (Part 8), the driver library (Part 9) and the brief (Part 11) wait
// for the world_desk switch, and the brief asks a visitor to sign in; sector heat (Part 17) is the Gold tier's. A refused panel says why and links its
// page; nothing is widened here. Every figure keeps its source and as-of; a blank says why; nothing is ordered by a figure. Describes; never advises.
import { useState } from "react";
import { Link } from "react-router";
import type { ApiError } from "../../lib/api";
import { pickDriver, useWorldTone } from "../../lib/world";
import { useCalendar } from "../../lib/worldCalendar";
import { useDrivers } from "../../lib/worldDrivers";
import { useWorldBrief } from "../../lib/worldBrief";
import { moveText, moveTone, tileSource, tileValue, useWorldMarkets } from "../../lib/worldMarkets";
import { useSectorHeat } from "../../lib/worldSectors";
import { useWorldT } from "../../lib/worldI18n";
import { MonthLine } from "./MarketTile";
import { Sparkline } from "./Sparkline";

export type PanelId = "markets" | "calendar" | "heat" | "tone" | "brief" | "drivers";

const WORD = { up: "Up", down: "Down", flat: "Flat" } as const;
const istDay = (d: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d);   // YYYY-MM-DD in IST

/** Why a panel shows no data: the route's own refusal, in the desk's words. */
function Refused({ e, href }: { e: ApiError | null; href: string }) {
  const t = useWorldT();
  const code = e?.body?.status;
  const line = e?.status === 401 ? t.t("panel.signin") : code === "desk_closed" ? t.t("panel.closed")
    : code === "plan_required" || code === "plan" ? t.t("panel.plan") : t.t("panel.error");
  return (
    <p className="wsx-why" role={code || e?.status === 401 ? undefined : "alert"}>
      {line} {e?.status === 401 ? <Link to={`/login?next=${encodeURIComponent("/world")}`}>Sign in</Link> : <Link to={href}>{t.t("panel.full")}</Link>}
    </p>
  );
}
const Skel = () => <div className="skeleton wsx-skel" aria-hidden="true" />;
function Full({ to }: { to: string }) {
  const t = useWorldT();
  return <p className="wsx-full"><Link to={to}>{t.t("panel.full")} <span aria-hidden="true">→</span></Link></p>;
}

// ------------------------------------------------------------------------------------------------ Part 7: the markets strip (public)
function Markets({ stack }: { stack: boolean }) {
  const t = useWorldT();
  const q = useWorldMarkets();
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/markets" />;
  const first = q.data.tabs[0]?.id;
  const tiles = q.data.tiles.filter((x) => !first || x.tab === first).slice(0, 12);       // the screen's own order, never ranked
  if (!tiles.length) return <p className="wsx-why">{t.t("markets.none")} <Link to="/world/markets">{t.t("panel.full")}</Link></p>;
  return (
    <>
      <ul className={stack ? "wsx-mk wsx-mk-stack" : "wsx-mk"}>
        {tiles.map((x) => {
          const tone = moveTone(x.d1);
          const src = tileSource(x);
          return (
            <li key={x.key} className="wsx-mk-t" title={src || x.why || undefined}>
              <span className="wsx-mk-l">{x.label}</span>
              <b className="wsx-mk-v">{tileValue(x)}</b>
              {x.value != null ? <span className={`wsx-mk-d wsx-${tone}`}><span className="sr-only">{WORD[tone]} </span>{moveText(x.d1, x.unit)}</span>
                : <span className="wsx-mk-d">{x.why || "—"}</span>}
              {x.line && <MonthLine points={x.line} label={x.label} />}
              {src && <small className="wsx-mk-s">{src}</small>}
            </li>);
        })}
      </ul>
      <p className="wsx-asof">{q.data.asOfIst} · <Link to="/world/markets">{t.t("panel.full")}</Link></p>
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Part 8: the next releases (world_desk)
function Calendar({ open }: { open: boolean }) {
  const t = useWorldT();
  const now = new Date();
  const from = istDay(now), to = istDay(new Date(now.getTime() + 7 * 86_400_000));
  const q = useCalendar(from, to, open);
  if (!open) return <p className="wsx-why">{t.t("panel.closed")}</p>;
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/calendar" />;
  const evs = q.data.events.filter((e) => e.importance >= 2 && e.status !== "cancelled" && Date.parse(e.at) >= now.getTime() - 3_600_000).slice(0, 6);
  return (
    <>
      <p className="wsx-sub">{t.t("cal.next")}</p>
      {!evs.length ? <p className="wsx-why">{t.t("cal.none")}</p> : (
        <ol className="wsx-list">{evs.map((e) => (
          <li key={e.id}>
            <span className="wsx-when">{e.ist}</span>
            <span className="wsx-what"><b>{e.country}</b> {e.title}</span>
            <span className="wsx-meta">{e.importanceLabel} · {e.source.name}</span>
          </li>))}</ol>)}
      <Full to="/world/calendar" />
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Part 17: sector heat, the drivers that reached a sector (Gold tier)
function Heat({ open }: { open: boolean }) {
  const t = useWorldT();
  const q = useSectorHeat(open, "24h");
  if (!open) return <p className="wsx-why">{t.t("panel.closed")}</p>;
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/sectors" />;
  const cols = q.data.columns.filter((c) => c.sectorsReached > 0);                 // the map's own driver order
  return (
    <>
      <p className="wsx-sub">{t.t("heat.line")} · {q.data.windowLabel}</p>
      {!cols.length ? <p className="wsx-why">{q.data.empty || t.t("heat.none")}</p> : (
        <ul className="wsx-list">{cols.slice(0, 8).map((c) => (
          <li key={c.code}>
            <Link className="wsx-what" to={c.href}>{t.driver(c.code, c.name)}</Link>
            <span className="wsx-meta">{c.sectorsReached} {t.t("heat.sectors")} · {c.stories} {t.t("heat.stories")}</span>
          </li>))}</ul>)}
      <p className="wsx-asof">{q.data.asOfIst} · Computed by FinLit</p>
      <Full to="/world/sectors" />
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Part 5: coverage and tone (public)
function Tone() {
  const t = useWorldT();
  const q = useWorldTone();
  const [pick, setPick] = useState("");
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/sources" />;
  const ds = q.data.drivers || [];
  const code = ds.some((x) => x.code === pick) ? pick : pickDriver(ds);
  const s = ds.find((x) => x.code === code);
  if (!s) return <p className="wsx-why">No coverage counted yet. The first figures appear within 15 minutes of the job's first run.</p>;
  return (
    <>
      <label className="wsx-pick"><span>{t.t("feed.driver")}</span>
        <select value={code} onChange={(e) => setPick(e.target.value)}>
          {ds.map((x) => <option key={x.code} value={x.code}>{t.driver(x.code, x.name)}</option>)}
        </select></label>
      <Sparkline points={s.spark} label={t.driver(s.code, s.name)} unit="articles" className="wsx-spark" />
      <p className="wsx-sub">{t.t("tone.line")}</p>
      <p className="wsx-asof">{q.data.credit}</p>
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Part 11: the brief's headline lines (world_desk; members)
function Brief({ open }: { open: boolean }) {
  const t = useWorldT();
  const q = useWorldBrief(open);
  if (!open) return <p className="wsx-why">{t.t("panel.closed")}</p>;
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/brief" />;
  const b = q.data;
  if (b.empty) return <p className="wsx-why">{b.why || t.t("brief.none")} <Link to="/world/brief">{t.t("panel.full")}</Link></p>;
  return (
    <>
      <p className="wsx-sub">{b.editionName} · {b.weekday ? `${b.weekday}, ` : ""}{b.day} · {b.label}</p>
      <ul className="wsx-list">{b.headlines.slice(0, 5).map((h) => (
        <li key={h.id}><span className="wsx-what"><b>{h.title}</b> {h.text}</span>{h.source && <span className="wsx-meta">{h.source}</span>}</li>))}</ul>
      <Full to="/world/brief" />
    </>
  );
}

// ------------------------------------------------------------------------------------------------ Part 9: the driver library (world_desk)
function Drivers({ open }: { open: boolean }) {
  const t = useWorldT();
  const q = useDrivers(open);
  if (!open) return <p className="wsx-why">{t.t("panel.closed")}</p>;
  if (q.isLoading) return <Skel />;
  if (q.isError || !q.data) return <Refused e={q.error} href="/world/drivers" />;
  return (
    <>
      <p className="wsx-sub">{t.t("drivers.line")}</p>
      <ul className="wsx-list wsx-drv">{q.data.drivers.map((d) => (
        <li key={d.code}>
          <Link className="wsx-what" to={`/world/drivers/${encodeURIComponent(d.code)}`}><b>{t.driver(d.code, d.name)}</b></Link>
          <span className="wsx-meta">{t.tx(d.familyLabel)}</span>
          <span className="wsx-line">{t.driver(d.code, d.what, "what")}</span>
        </li>))}</ul>
      <Full to="/world/drivers" />
    </>
  );
}

/** One panel by name; `stack` lays the markets strip out as a list (the phone hub). */
export default function WorkspacePanel({ which, open, stack = false }: { which: PanelId; open: boolean; stack?: boolean }) {
  switch (which) {
    case "markets": return <Markets stack={stack} />;
    case "calendar": return <Calendar open={open} />;
    case "heat": return <Heat open={open} />;
    case "tone": return <Tone />;
    case "brief": return <Brief open={open} />;
    default: return <Drivers open={open} />;
  }
}
