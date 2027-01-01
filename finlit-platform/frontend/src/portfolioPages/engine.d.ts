// Task #929: engine.js's face (the page code of the approved design). The page (PortfolioPages.tsx) gives it a Host; it draws into `root` and `layer`.
import type { Grid } from "../lib/holdingsFile";
import type { Kind } from "./books";
import type { Info, Match, Read } from "./files";
import type { PageData, PageKey } from "./types";
import type { PageList } from "./save";

export type AiKind = "combined" | "eq" | "mf" | "etf";
export type Query = { pf?: string | null; view?: string | null; step?: string | null; open?: string | null };
export type Host = {
  root: HTMLElement; layer: HTMLElement; links: Record<"ai" | "alerts" | "disclosures" | "discover" | "learn" | "plans" | "report" | "sectors" | "terms" | "themes" | "upstox" | "watchlist", string>;
  data: PageData; page0: PageKey; query: Query; goal0: { goal?: string; comf?: string };
  top(): number; hidden(): boolean; hide(on: boolean): void; at(page: PageKey, view: string, step: string): void; page(page: PageKey, view?: string, step?: string): void; account(id: string): void;
  seen(ids: string[]): void; tell(v: string): Promise<unknown>; ai(kind: AiKind): void; goal(goal: string | undefined, comfort: string | undefined): void;
  vote(kind: AiKind, id: string | undefined, point: string, v: "up" | "down" | "report"): Promise<unknown>; save(now: PageList, was: PageList | null): Promise<unknown>;
  match(lines: [string, string][], kind: Kind): Promise<Match[]>; read(file: File, kind: Kind, password?: string): Promise<Read>; search(q: string, kind: Kind): Promise<Info[]>;
  /** the member's other lists, read when a file or a pasted list names something of another kind */ lists(kinds: Kind[]): Promise<{ data: PageData; why: Partial<Record<Kind, string>> }>;
  download(name: string, text: string, mime: string): void; upstox(): void; alert(id?: string): void; answers(a: number[]): void; retry(key: string): void; report(e: unknown): void; go(href: string): void;
  /** the month-end copies of My investments report, when the member asks for it while clearing a list (task #957) */ dropCopies(): Promise<unknown>;
  link(kind: Kind, row: { s?: string; id?: string; code?: number }): string;
};
export type Engine = { update(d: PageData): void; go(q: Query): void; open(action: string, value?: unknown): void; redraw(): void; destroy(): void };
export function createPortfolioPages(host: Host): Engine;
export type { Grid };
