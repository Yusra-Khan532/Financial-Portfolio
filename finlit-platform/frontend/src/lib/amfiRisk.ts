// AMFI's market-risk line, in a module of its own so the layout's page note (lib/pageDisclaimer.ts) can show it without bringing the whole fund
// library (lib/mf.ts, about 12 KB compressed) into every page's first download (S6, task #666). lib/mf.ts re-exports it under the same name.
export const AMFI_RISK_LINE = "Mutual fund investments are subject to market risks; read all scheme-related documents carefully.";
