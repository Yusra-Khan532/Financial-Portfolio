// Task #548: the comparison table (the pack's matrix()): sticky fund heads, a sticky label column and a sticky → column, "Leads on", then five groups as
// drop-downs (all closed at first, each closed group showing "n/m lead" per fund). A cell is the value, its rank chip (1 is mint) or, with one fund ticked in
// "Compare against", its difference pill, and a bar against the row's largest value. A blank cell says why. Ranks count only the ticked funds when two or
// more are ticked. Below Gold the score rows show a lock; a score is never estimated.
import { Link } from "react-router";
import { Icon } from "../../lib/icons";
import { dateIN, nf } from "../../lib/format";
import { GROUPS, PARTS, counted, diffFrom, leads, numOf, pctPlain, rankIn, sgn, type Fund, type GroupKey, type Row } from "../../lib/fundCompare548";
import { Dot, Info, tip } from "./ui";
import { Spark } from "./charts";
import { capFirst } from "../../lib/dots";

const ARROW = <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 8h10M9 4l4 4-4 4" /></svg>;
export const lblCls = (l: string | null | undefined) => ({ Strong: "mfc-up", Healthy: "mfc-mint", Fair: "mfc-amber", Average: "mfc-amber", Weak: "mfc-weak", Poor: "mfc-down" } as Record<string, string>)[l ?? ""] ?? "";

export type MatrixProps = {
  picked: Fund[]; hl: number[]; gOpen: Partial<Record<GroupKey, boolean>>; panel: boolean; row: string;
  onGroup: (k: GroupKey) => void; onRow: (k: string, fromClick: boolean) => void; onAll: (open: boolean) => void; onUntick: (code: number) => void;
};

/** Rows whose value is words, not a figure: the pop-up shows the words themselves (task #751 B1 adds the category, manager and top holdings). */
const TEXT_ROWS = new Set(["exit", "cat", "mgr", "top"]);

function Lock() {
  return <span className="mfc-lock" title="The Mutual Fund Score is part of the Gold plan"><Icon name="lock" /><span>Gold</span></span>;
}

function Cell({ r, f, picked, hl, max }: { r: Row; f: Fund; picked: Fund[]; hl: number[]; max: number }) {
  const val = r.get(f), v = val.v, n = numOf(r, f);
  const anyHl = hl.length > 0, on = hl.includes(f.code), col = anyHl ? (on ? " mfc-hl" : " mfc-dim") : "";
  const base = hl.length === 1 ? picked.find((x) => x.code === hl[0]) ?? null : null;
  const lines: (string | null)[] = [];
  let side: React.ReactNode = null, cl = "";
  if (v == null) {
    const locked = f.score.state === "locked" && r.g === "score";
    return (
      <td className={"mfc-na" + col} {...tip(`${f.short}: ${r.l}`, locked ? "Part of the Gold plan" : "No figure", locked ? null : val.why)}>
        {locked ? <Lock /> : <div className="mfc-cv"><span className="mfc-muted">—</span></div>}
        {!locked && <small className="mfc-why">{val.why}</small>}
      </td>);
  }
  if (base && r.dir && n != null) {
    if (f.code === base.code) { side = <span className="mfc-bt0">base</span>; cl = " mfc-isbase"; }
    else { const d = diffFrom(r, f, base); if (d) { side = <span className={"mfc-df" + (d.tone === "same" ? "" : d.tone === "g" ? " mfc-g" : " mfc-w")}>{d.text}</span>; cl = d.tone === "g" ? " mfc-cg" : d.tone === "w" ? " mfc-cw" : "";
      lines.push(`Against ${base.short}\t${d.text}`, d.tone === "same" ? null : d.tone === "g" ? "Better on this measure" : "Worse on this measure"); } }
  } else if (r.dir && n != null) {
    const rf = counted(picked, hl);
    if (rf.includes(f)) { const k = rankIn(r, rf, f)!; side = <span className={"mfc-rk" + (k === 1 ? " mfc-r1" : "")}>{k}</span>; if (k === 1) cl = " mfc-lead1"; lines.push(`Rank\t${k} of ${rf.filter((x) => numOf(r, x) != null).length}${rf.length < picked.length ? " ticked" : ""}`); }
    else lines.push("Not ticked, so not ranked");
  }
  const text = r.fmt(v, f);
  let inner: React.ReactNode = <span className={r.signed && typeof v === "number" ? (v < 0 ? "mfc-down" : v > 0 ? "mfc-up" : "") : ""}>{text}</span>;
  if (r.k === "score") inner = <span><b>{nf(v as number, 1)}</b> <small className={lblCls(f.score.label)}>{f.score.label}</small></span>;
  if (r.part != null) { const w = f.score.parts[r.part].word; inner = <span>{nf(v as number, 1)} {w && <small className={lblCls(w)}>{w}</small>}</span>; }
  if (r.k === "exit" || r.k === "mgr") inner = <span className="mfc-clamp">{text}</span>;
  // task #751 B1: the largest holdings as a short list, each with its weight
  if (r.k === "top") inner = <ol className="mfc-top751">{f.top.list.map((h) => <li key={h.name}><span>{h.name}</span><b>{pctPlain(h.pct)}</b></li>)}</ol>;
  if (r.k === "ov") inner = <span>{nf(v as number, 1)}% <small className={f.ov.band === "Low" ? "mfc-up" : f.ov.band === "High" ? "mfc-weak" : "mfc-amber"}>{f.ov.band?.toLowerCase()}</small><small className="mfc-sub">with {f.ov.partner}</small></span>;
  if (r.k === "ov") lines.push(...f.ov.pairs.map((p) => `With ${p.name}\t${nf(p.pct, 1)}%`));
  if (r.k === "uq" && f.uq.n != null) lines.push(`Stocks only it holds\t${f.uq.n}`);
  if (val.asOf) lines.push(`As of\t${dateIN(val.asOf)}`);
  if (val.source) lines.push(val.source);
  if (val.note) lines.push(val.note);
  const bar = r.bar && n != null && max ? <span className="mfc-mb"><i style={{ width: `${Math.max(3, (Math.abs(n) / max) * 100)}%`, background: f.color }} /></span> : null;
  return <td className={cl + col} {...tip(`${f.short}: ${r.l}`, TEXT_ROWS.has(r.k) ? text : `Value\t${text}`, ...lines)}><div className="mfc-cv">{inner}{side}</div>{bar}</td>;
}

export function Matrix({ picked, hl, gOpen, panel, row, onGroup, onRow, onAll, onUntick }: MatrixProps) {
  const anyHl = hl.length > 0, colCls = (c: number) => (anyHl ? (hl.includes(c) ? " mfc-hl" : " mfc-dim") : "");
  const lf = counted(picked, hl), L = leads(lf);
  const between = hl.length > 1 && hl.length < picked.length;
  const keyRow = (e: React.KeyboardEvent<HTMLTableRowElement>, k: string) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onRow(k, true); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const rows = [...(e.currentTarget.closest("tbody")?.querySelectorAll<HTMLTableRowElement>("tr.mfc-mr") ?? [])], i = rows.indexOf(e.currentTarget), nx = rows[i + (e.key === "ArrowDown" ? 1 : -1)];
      if (nx) { nx.focus(); onRow(nx.dataset.v!, false); }
    }
  };
  return (
    <div className="mfc-scrollbox mfc-cmat" tabIndex={-1}>
      <table className="mfc-cm">
        <thead><tr>
          <th className="mfc-corner"><span className="mfc-tiny">Click a group or a row: its chart opens beside the table</span>
            <span className="mfc-gall"><button type="button" className="mfc-btn mfc-sm" onClick={() => onAll(true)}>Open all</button><button type="button" className="mfc-btn mfc-sm" onClick={() => onAll(false)}>Close all</button></span></th>
          {picked.map((f) => (
            <th key={f.code} className={colCls(f.code).trim()} style={{ ["--fc" as string]: f.color }} scope="col">
              <div className="mfc-ch">
                <div className="mfc-cht"><Dot f={f} size={14} /><Link className="mfc-chn" to={`/funds/${f.code}`} title={f.name}>{f.short}</Link>
                  {picked.length > 2 && <button type="button" className="mfc-rm" onClick={() => onUntick(f.code)} aria-label={`Take ${f.name} out of the table`} title="Take out of the table">×</button>}</div>
                <small>{f.amc} · {capFirst(f.plan)} · {capFirst(f.option.replace(/\s*option$/i, ""))}</small>
                <div className="mfc-chs">
                  {f.score.state === "ok" ? <><b>{nf(f.score.v!, 1)}</b><span className={"mfc-badge " + lblCls(f.score.label)}>{f.score.label}</span>
                    <span className="mfc-fp" {...tip(`${f.short}: score parts`, ...f.score.parts.map((p) => `${p.name}\t${p.v != null ? nf(p.v, 1) : "—"} ${p.word ?? ""}`))}>{f.score.parts.map((p, i) => <i key={p.k} title={PARTS[i][1]} style={{ height: `${Math.max(8, p.v ?? 0)}%`, background: f.color }} />)}</span></>
                    : f.score.state === "locked" ? <Lock />
                    : f.score.state === "loading" ? <span className="mfc-tiny">Loading score…</span>
                    : <span className="mfc-tiny" {...tip(f.short, "No score", f.score.why)}>No score</span>}
                </div>
                <Spark f={f} />
                <small className="mfc-spkl">1 year: {f.ret["1y"].v != null ? <b className={f.ret["1y"].v < 0 ? "mfc-down" : "mfc-up"}>{sgn(f.ret["1y"].v)}</b> : <span {...tip(f.short, "1 year", f.ret["1y"].why)}>—</span>}</small>
              </div>
            </th>))}
          <th className="mfc-go" aria-hidden="true" />
        </tr></thead>
        <tbody>
          <tr className="mfc-leads">
            <th scope="row"><span className="mfc-rl">{between ? "Leads, between ticked" : "Leads on"}<Info k="leads" /></span></th>
            {picked.map((f) => L.c[f.code] == null
              ? <td key={f.code} className={colCls(f.code).trim()}><span className="mfc-tiny">not ticked</span></td>
              : <td key={f.code} className={colCls(f.code).trim()} {...tip(f.short, `Leads on\t${L.c[f.code]} of ${L.n} measures`, "Counts only measures where every compared scheme has a figure")}>
                <div className="mfc-lv"><b>{L.c[f.code]}</b><span className="mfc-tiny">of {L.n}</span></div>
                <span className="mfc-lb">{Array.from({ length: L.n }, (_, i) => <i key={i} className={i < L.c[f.code] ? "mfc-on" : ""} style={i < L.c[f.code] ? { background: f.color } : undefined} />)}</span></td>)}
            <td className="mfc-go" />
          </tr>
          {GROUPS.map((g) => {
            const open = !!gOpen[g.k], GL = leads(lf, g.rows);
            return [
              <tr key={g.k} className={"mfc-grp " + (open ? "mfc-g-open" : "mfc-g-shut")}>
                <th scope="rowgroup"><button type="button" className="mfc-gtg" aria-expanded={open} onClick={() => onGroup(g.k)}><span className="mfc-chev" aria-hidden="true" /><span>{g.t}</span></button><span className="mfc-gsub">{g.sub}</span></th>
                {picked.map((f) => <td key={f.code} className={"mfc-gsum" + colCls(f.code)}>{GL.n && GL.c[f.code] != null
                  ? <span className="mfc-gl" {...tip(`${f.short}: ${g.t}`, `Leads on\t${GL.c[f.code]} of ${GL.n} measures in this group`)}><b>{GL.c[f.code]}</b>/{GL.n} lead</span>
                  : <span className="mfc-tiny">{g.rows.length} rows</span>}</td>)}
                <td className="mfc-go" />
              </tr>,
              ...(open ? g.rows.map((r) => {
                const max = Math.max(0, ...picked.map((f) => Math.abs(numOf(r, f) ?? 0)));
                return (
                  <tr key={r.k} className={"mfc-mr" + (panel && row === r.k ? " mfc-sel" : "")} data-v={r.k} tabIndex={0} aria-label={`${r.l}: show chart`} onClick={() => onRow(r.k, true)} onKeyDown={(e) => keyRow(e, r.k)}>
                    <th scope="row"><span className="mfc-rl"><span className="mfc-rli">{r.l}</span>{r.info && <Info k={r.info} />}</span></th>
                    {picked.map((f) => <Cell key={f.code} r={r} f={f} picked={picked} hl={hl} max={max} />)}
                    <td className="mfc-go"><button type="button" className="mfc-garr" tabIndex={-1} aria-label={`Show the chart for ${r.l}`} title="Show this chart" onClick={(e) => { e.stopPropagation(); onRow(r.k, true); }}>{ARROW}</button></td>
                  </tr>);
              }) : []),
            ];
          })}
        </tbody>
      </table>
    </div>
  );
}
