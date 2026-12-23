import { feedEnded, isMark, markLine, marksLine, PAGE_NOTE } from "../lib/providerMark";

/** Task #923: one company's "provider figures as of <the day they were fetched>" line, shown only when the backend sent the block. */
export function ProviderMark({ mark, className }: { mark?: unknown; className?: string }) {
  if (!isMark(mark)) return null;
  return <p className={"provider-mark" + (className ? ` ${className}` : "")} role="note">{markLine(mark)}</p>;
}

/** Task #923: many companies in one line (the Dashboard, the portfolio), naming those whose results are due and missing. */
export function ProviderMarks({ items, className }: { items: { symbol: string; name?: string | null; mark?: unknown }[]; className?: string }) {
  const line = marksLine(items);
  if (!line) return null;
  return <p className={"provider-mark" + (className ? ` ${className}` : "")} role="note">{line}</p>;
}

/** Task #923: one note for a page built from derived figures (the screener, FinLit AI's charts), once the feed has ended. */
export function ProviderPageNote({ now, className, wrap }: { now?: Date; className?: string; wrap?: boolean }) {
  if (!feedEnded(now)) return null;
  const note = <p className={"provider-mark" + (className ? ` ${className}` : "")} role="note">{PAGE_NOTE}</p>;
  return wrap ? <div className="wrap provider-wrap">{note}</div> : note;
}
