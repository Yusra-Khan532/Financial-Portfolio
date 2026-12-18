// Task #659 (fault 15): while a list loads, grey rows in the table's shape say "Loading the list", in place of an empty beige box.
export const LOADING_LIST = "Loading the list";
export function LoadingRows({ label = LOADING_LIST, rows = 8 }: { label?: string; rows?: number }) {
  return (
    <div className="fl-loadrows" role="status" aria-live="polite" aria-label={label}>
      <p className="fl-loadrows-t">{label}…</p>
      <div className="fl-loadrows-b" aria-hidden="true">
        {Array.from({ length: rows }, (_, i) => <span key={i} className="fl-lr" style={{ opacity: Math.round((1 - i * 0.08) * 100) / 100 }}><i className="fl-lr-n" /><i className="fl-lr-co" /><i /><i /><i /><i /></span>)}
      </div>
    </div>);
}
