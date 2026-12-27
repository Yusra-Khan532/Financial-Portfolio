// Task #887 (docs/finlit-ai/UPGRADE-PLAN.md L1a, Banks part 3): the bank KPI block of a bank's company page, from the Industry KPI registry
// (GET /api/kpi-registry/company/<symbol>, public: the bank's own filings, the same for everyone). Pure helpers: tested (bankKpis.test.ts).
// Each figure is the bank's own, from the document, page and date given with it; a blank keeps its reason (never 0.00, never worked out).

export type KpiDef = { id: string; name: string; definition: string; unit: string; filedIn: string[]; howRead: string; whenNotFiled: string; requiredByFormat: boolean };
export type KpiDoc = { kind: string; filed: string | null; page?: number | null; link: string; title?: string };
export type KpiCell = {
  quarter: string; periodEnd: string; value: number | null; unit?: string; basis?: string | null; source?: "rules" | "filing";
  document?: KpiDoc; quote?: string | null; reason?: "due" | "no_document" | "not_kept" | "not_read" | "not_found" | "not_printed"; why?: string; required?: boolean;
};
export type KpiCompany = {
  symbol: string; industry: string | null; why?: string; basicIndustry?: string | null; asOf?: string;
  quarters?: { quarter: string; periodEnd: string }[]; kpis?: KpiDef[];
  company?: { symbol: string; name: string; filled: number; kpis: Record<string, KpiCell[]> } | null; rule?: string;
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-10-18" -> "18 Oct 2026" (plain text: the browser's time zone never moves a day). */
export function day(iso?: string | null): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "";
}

/** A figure as the filing printed it: 1.24%, -0.12%; two decimals at most, trailing zeros dropped. */
export function figure(c: KpiCell): string {
  if (c.value == null) return "–";
  const t = Number(c.value.toFixed(2)).toString();
  return c.unit === "%" ? `${t}%` : `${t}${c.unit ? " " + c.unit : ""}`;
}

/** Where a figure is from: "Results filing, 18 Oct 2026, page 1 (standalone; annualised)". */
export function source(c: KpiCell): string {
  const d = c.document;
  if (!d) return "";
  const parts = [d.kind, day(d.filed)].filter(Boolean).join(", ") + (d.page ? `, page ${d.page}` : "");
  return c.basis ? `${parts} (${c.basis})` : parts;
}

/** Only links to the exchanges' own copies are opened from the page. */
export function exchangeLink(c: KpiCell): string | null {
  const link = c.document?.link;
  if (!link) return null;
  try {
    const h = new URL(link).hostname;
    return /(^|\.)(nseindia\.com|bseindia\.com)$/.test(h) ? link : null;
  } catch {
    return null;
  }
}

const SHORT: Record<string, string> = {
  due: "Not due yet", no_document: "No filing kept for this quarter", not_kept: "Printed in a document not kept",
  not_read: "Filing kept, not read yet", not_found: "Not found by FinLit yet", not_printed: "Not found by FinLit yet",
};

/** A blank's reason as shown: the server's words, else the short form of its code. */
export function why(c: KpiCell): string {
  return c.why || (c.reason ? SHORT[c.reason] : "") || "Not filed";
}

/** The newest quarter's blanks, one line per KPI, for the "Why some cells are blank" list (a tap target on a phone, where a title never shows). */
export function blanks(d: KpiCompany): { kpi: string; why: string }[] {
  const out: { kpi: string; why: string }[] = [];
  for (const k of d.kpis || []) {
    const c = d.company?.kpis[k.id]?.[0];
    if (c && c.value == null) out.push({ kpi: k.name, why: why(c) });
  }
  return out;
}

/** "12 of 50 figures filed" and the count of each blank reason, for the line under the table. */
export function counts(d: KpiCompany): { filled: number; cells: number; by: [string, number][] } {
  let filled = 0, cells = 0;
  const by: Record<string, number> = {};
  for (const lst of Object.values(d.company?.kpis || {})) {
    for (const c of lst) {
      cells += 1;
      if (c.value != null) filled += 1;
      else if (c.reason) by[c.reason] = (by[c.reason] || 0) + 1;
    }
  }
  return { filled, cells, by: Object.entries(by).map(([k, n]) => [SHORT[k] || k, n] as [string, number]).sort((a, b) => b[1] - a[1]) };
}
