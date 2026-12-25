// Task #884 (FinLit AI A8): "Trade-policy notices" on the Learn doc of an industry whose goods they name. DGFT's notifications, public notices and
// trade notices whose title names an HS chapter that maps to the industry (backend/finlit/tradepolicy), newest first, each with its number, date,
// title as published and the publisher's own link; a corrigendum says what it corrects; a family FinLit does not read says so (CBIC: its
// certificate chain does not verify, and FinLit never turns verification off). Read from /api/trade-policy/industry/{doc_id}. Describes only.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../lib/api";

export type TradeNotice = { id: number; family: string; kind: string; number: string; year: string | null; title: string; issued: string;
  link: string; hsChapters: string[]; industries: string[]; corrects: { number: string; id: number | null; link: string | null; issued: string | null } | null };
export type TradeResp = { docId: string; items: TradeNotice[]; total: number; refused: { family: string; name?: string; why: string }[]; note: string };

export const INDUSTRY_RE = /^A-[IB]-[a-z0-9-]{3,160}$/;       // the route's own rule: industries and sub-industries only
export const SHOWN = 8;
const KIND: Record<string, string> = { dgft_notification: "Notification", dgft_public_notice: "Public notice", dgft_trade_notice: "Trade notice" };
const DAY = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
export const dayOf = (iso: string) => DAY.format(new Date(iso.slice(0, 10) + "T00:00:00Z"));
// the store's reason is for maintainers (it names hosts and files); the page says it plainly
export const whyNot = (why: string | null | undefined) => /tls|certificate/i.test(why || "")
  ? "because its site's security certificate does not verify and FinLit never turns that check off"
  : /robots|refus|403/i.test(why || "") ? "because the publisher refuses automated readers (FinLit does not work around a refusal)" : "because it could not be read on the last try";
const label = (n: TradeNotice) => `${KIND[n.family] || "Notice"} ${n.number}`;

export function TradeNotices({ docId }: { docId: string }) {
  const ok = INDUSTRY_RE.test(docId);
  const q = useQuery<TradeResp>({ queryKey: ["trade-policy", docId], queryFn: () => apiGet(`/api/trade-policy/industry/${encodeURIComponent(docId)}?limit=${SHOWN}`),
    enabled: ok, staleTime: 30 * 60_000, retry: 1 });
  const d = q.data;
  if (!ok || !d || d.items.length === 0) return null;
  return (
    <aside className="lk-related lk-trade" aria-label="Trade-policy notices">
      <h2>Trade-policy notices</h2>
      <p className="lk-sm">The Directorate General of Foreign Trade's notices whose title names this industry's goods, newest first.</p>
      <ul>{d.items.slice(0, SHOWN).map((n) => (
        <li key={n.id}>
          <a href={n.link} target="_blank" rel="noopener noreferrer">
            {n.kind === "corrigendum" && n.corrects ? `Corrigendum to ${KIND[n.family] || "Notice"} ${n.corrects.number}` : label(n)}
          </a>
          <small>{dayOf(n.issued)}: {n.title}</small>
        </li>))}</ul>
      {d.total > SHOWN && <p className="lk-sm">{d.total - SHOWN} older notices are in FinLit's trade-policy record.</p>}
      {d.refused.map((r) => <p key={r.family} className="lk-sm">{(r.name || r.family).split(",")[0]}: not read, {whyNot(r.why)}.</p>)}
      <p className="lk-sm">Each notice as the publisher lists it, with its own link: what was notified, not a recommendation.</p>
    </aside>
  );
}
