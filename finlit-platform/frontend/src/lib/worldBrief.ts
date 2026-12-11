// The India pre-open brief and the evening wrap (Global Desk Part 11, docs/WORLD.md D89-D92, task #641; backend finlit/world/brief.py and
// brief_api.py). Every member gets the headline lines (one per part, each with its source and as-of) and the past editions; Gold and Platinum
// (and administrators) also get the full edition: every figure with its source, delay and as-of (or a dash and the reason), the stories with how
// each reaches India, the calendar's India angles and the AI-assisted summary where one passed the checks. Behind the world_desk switch.
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

/** One figure: its value as FinLit writes it, the change, the source, delay and as-of; or no value and the reason. */
export interface BriefFigure {
  key: string; label: string; value: number | null; unit: string; valueText?: string; change?: number | null; changeText?: string | null;
  asOf?: string | null; asOfKind?: string; when?: string | null; source?: string | null; delay?: string | null; state?: string | null;
  note?: string | null; href?: string | null; why?: string | null; link?: string; linkLabel?: string;
  last?: { value: number; asOf: string; source: string; unit: string; ageDays: number } | null;
}
export interface BriefHeadline { id: string; title: string; text: string; source: string | null; href: string | null }
export interface BriefImpactLine { name: string; sector: string | null; level: string | null; effect: string | null; line: string; channel: string }
export interface BriefStory {
  id: number; headline: string; outlet: string | null; url: string | null; href: string; when: string | null; outlets: number; official: boolean;
  officialSource: string | null; importance: { score: number; level: string }; summary: string | null; summaryLabel: string | null; facts: string | null;
  how: { state: string; why: string | null; drivers: { code: string; name: string; match: string | null; move: string | null; href: string | null; lines: BriefImpactLine[] }[] };
  /** Task #646 (D109): the Indian sectors (to their Sector Pulse pages) and listed shares (to their company pages) the story reaches */
  reaches?: { sectors: { code: string; name: string; href: string }[]; shares: { symbol: string; name: string; href: string }[] } | null;
}
export interface BriefEvent {
  id: number; day: string; ist: string; time: string | null; allDay: boolean; country: string; countryName: string; title: string; importance: number;
  importanceLabel: string; category: string; angle: string | null; angleWhy: string | null; driverHref: string | null; driverName: string | null;
  actual: string | null; actualWhy: string | null; prior: string | null; priorWhy: string | null; expected: { value: string; label: string; source: string } | null;
  source: string; sourceUrl: string | null;
}
export interface BriefSector { sector: string; median: number; n: number; up: number; changeText: string }
export interface BriefBody {
  day: { date: string; weekday: string; kind: "trading" | "weekend" | "holiday"; line: string; note?: string };
  india_open?: { kind: "gift" | "proxy"; gift: BriefFigure; signal?: BriefFigure; line: string; gap?: { line: string; gap: number; gapPct: number } | null; gapWhy?: string | null; href: string };
  overnight?: { title: string; signal: BriefFigure; us: BriefFigure[]; india: BriefFigure[]; futures: BriefFigure[]; usNote: string | null; href: string };
  asia?: { title: string; items: BriefFigure[]; href: string; note: string };
  gauges?: { title: string; items: BriefFigure[]; href: string };
  india_today?: { nifty: BriefFigure; session: string | null; breadth: { up: number; down: number; flat: number; total: number; when: string; source: string; line: string } | null;
    sectors: BriefSector[]; sectorNote?: string; why?: string; closed?: string; href?: string };
  world_today?: { title: string; europe: BriefFigure[]; asia: BriefFigure[]; us: BriefFigure[]; futures: BriefFigure[]; href: string; note: string };
  markets: { title: string; items: BriefFigure[]; href: string };
  flows: { fpi: BriefFigure; dii: BriefFigure; session?: string; line: string | null; href: string };
  stories: { title: string; items: BriefStory[]; hours?: number; why: string | null; href: string; note?: string };
  calendar: { title: string; span?: string; items: BriefEvent[]; why: string | null; href: string; note?: string };
}
export interface BriefPast { day: string; edition: "morning" | "evening"; editionName: string; dayKind: string; builtAt: string }
export interface BriefView {
  empty?: boolean; why?: string;
  day: string; edition: "morning" | "evening"; editionName: string; dayKind: "trading" | "weekend" | "holiday"; dayLine: string | null; weekday: string | null;
  builtAt: string; template: string; label: string; labelNote: string; what: string; headlines: BriefHeadline[]; sources: string[]; late: boolean;
  disclaimer: string; past: BriefPast[]; full: boolean; body?: BriefBody; ai?: { text: string; label: string } | null; aiNote?: string | null; refused?: number;
  locked?: { line: string; plans: string[]; href: string };
}

export const briefUrl = (day?: string | null, edition?: string | null) => {
  const q = new URLSearchParams();
  if (day && /^\d{4}-\d{2}-\d{2}$/.test(day)) q.set("date", day);
  if (edition === "morning" || edition === "evening") q.set("edition", edition);
  const s = q.toString();
  return `/api/world/brief${s ? `?${s}` : ""}`;
};

/** The newest edition, or one stored edition; asked only while the desk is open to this reader (the route answers 403 desk_closed otherwise). */
export const useWorldBrief = (enabled: boolean, day?: string | null, edition?: string | null) => useQuery<BriefView, ApiError>({
  queryKey: ["world", "brief", day || "", edition || ""], queryFn: () => apiGet<BriefView>(briefUrl(day, edition)), staleTime: 5 * 60_000, enabled,
  retry: (n, e) => n < 1 && ![401, 403, 404].includes(e?.status ?? 0),
});

export const DAY_KIND: Record<string, string> = { weekend: "Weekend edition", holiday: "NSE holiday edition" };
