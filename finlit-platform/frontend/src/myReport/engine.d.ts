// Task #957: engine.js's face (the page code of the approved design of 29 Dec 2026). MyReport.tsx gives it a Host; it draws into `root` and `layer`.
/** what the page has to draw: the answer, or why there is none. wait: on its way (slow: for more than ten seconds); lock: the plan has no portfolio page; nocopy: no copy of that month */
export type ReportData = { st: "wait" | "ok" | "fail" | "lock" | "nocopy"; a?: ReportAnswer | null; slow?: boolean; why?: string; /** the price day of the latest report, when a copy is being read */ latest?: string | null };
export type ReportAnswer = { view: "all" | "eq" | "fd"; ready: boolean; held: number; needs: number; prism: boolean; copy?: string; copies?: { month: string; asOf: string }[]; firstCopy?: string | null; dates?: { today?: string; shares?: string | null }; [part: string]: unknown };
export type LinkKind = "eq" | "etf" | "mf";
export type Host = {
  root: HTMLElement; layer: HTMLElement; data: ReportData; full0: boolean;
  /** how much of the site's header stays on top, in px */ top(): number;
  hidden(): boolean; hide(on: boolean): void; full(on: boolean): void; go(href: string): void; link(kind: LinkKind, id: string): string;
  /** opens the copy of a month ("2026-12"), or the latest report ("") */ copy(month: string): void; again(): void;
  download(name: string, text: string, mime: string): void; report(e: unknown): void;
};
export type Engine = { update(d: ReportData): void; redraw(): void; /** to a section: "full", "own", "did", "tax", "strong", "price", "risk", "funds", "month", "all", "notes" */ go(section: string): void; destroy(): void };
export function createMyReport(host: Host): Engine;
