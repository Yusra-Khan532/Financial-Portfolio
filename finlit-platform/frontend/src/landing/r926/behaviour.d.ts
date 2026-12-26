// Task #926: types for ./behaviour.js.
import type { ContactPayload } from "../../lib/siteApi";
export type Article = { eb: string; title: string; lede: string; cols: string[]; rows: string[][]; picks: [string, string][]; bottom: string; link?: [string, string] };
export type Landing926Options = { articles: Record<string, Article>; contactHtml: string; sendContact: (p: ContactPayload) => Promise<unknown> };
export function articleHtml(a: Article): string;
export function initLanding926(o: Landing926Options): { show: (id: string) => void; stop: () => void };
