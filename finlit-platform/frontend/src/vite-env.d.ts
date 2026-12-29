/// <reference types="vite/client" />
interface ImportMetaEnv { readonly VITE_API_BASE?: string }
/** Compiled in by vite.config.ts: the build's version (git short sha) and when it was built. */
declare const __APP_VERSION__: string;
declare const __BUILT_AT__: string;
/** Made by vite.config.ts from content/glossary.json (S6, task #666): the Glossary in small parts, and its topics with their counts. */
declare module "virtual:glossary-shards" { export const parts: (() => Promise<{ default: import("./lib/glossary").Term[] }>)[] }
declare module "virtual:glossary-summary" { export const COUNTS: import("./lib/glossaryPack").Counts; export const TOPICS: { name: string; count: number }[] }
