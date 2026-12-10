// Task #276 (shared portfolio parts, §2 "Compact top"): the money box (value now; invested, today, gain or loss) that says what it covers, with a bar and
// Add quantities, which turns into a green line once every holding has its buys; and Your portfolios beside it: All accounts and the three largest, "N more ▾",
// tap to switch, + Add portfolio (Rename and Remove for the one picked). Sums: lib/ledger. Describes; never advice.
import { useId, useState, type ReactNode } from "react";
import { Tip } from "../../components/sectors/pack/Common";
import type { Money } from "../../lib/ledger";
import { inr, lk, pct, sinr, tone } from "../money";
import type { PfFigs, PfInfo } from "../Portfolios";
import { MAX_PF } from "../Portfolios";
import { pfAvatar } from "../ViewKit";
import { AccountPicker, type Pick } from "./ViewBar";
import "./kit.css";
import { capFirst } from "../../lib/dots";

const and = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);

/** The coverage line: "Money figures cover 0 of 4 ETFs. None of … has a quantity yet; …". Exported for tests. */
export function coverText(t: Money, all: string[], noun: [string, string], qtyWord = "quantity") {
  const aQty = qtyWord === "quantity" ? "a quantity" : qtyWord;   // task #275: funds read "units"
  const nq = t.missing.filter((m) => m.what === "qty").map((m) => m.symbol), np = t.missing.filter((m) => m.what === "price").map((m) => m.symbol);
  if (t.n && t.full === t.n) return { full: true, head: `Money figures cover all ${t.n} ${t.n === 1 ? noun[0] : noun[1]}.`, rest: "Every one has its buys and buy prices." };
  const parts: string[] = [];
  if (nq.length) parts.push(nq.length === t.n && nq.length > 1 ? `None of ${and([...nq].sort())} has ${aQty} yet` : `${and(nq)} ${nq.length === 1 ? "has" : "have"} no ${qtyWord} yet`);
  if (np.length) parts.push(`${and(np)} ${np.length === 1 ? "has" : "have"} no buy price yet`);
  const n = t.n || all.length;
  return { full: false, head: `Money figures cover ${t.full} of ${n} ${n === 1 ? noun[0] : noun[1]}.`, rest: `${parts.join("; ")}${parts.length ? `; ${nq.length + np.length === 1 ? "it counts" : "they count"} in every reading but not in the money.` : ""}` };
}

/** Task #542 (item 36): the coverage line in counts, the names behind "Show names": "7 funds have no units yet · Add units". Long fund names in one paragraph
 *  filled the box on the MF portfolio. Exported for tests. */
export function coverCounts(t: Money, noun: [string, string], qtyWord = "quantity") {
  const nq = t.missing.filter((m) => m.what === "qty").map((m) => m.symbol), np = t.missing.filter((m) => m.what === "price").map((m) => m.symbol);
  const say = (k: number, what: string) => `${k} ${k === 1 ? `${noun[0]} has` : `${noun[1]} have`} no ${what} yet`;
  return { line: [nq.length ? say(nq.length, qtyWord) : "", np.length ? say(np.length, "buy price") : ""].filter(Boolean).join("; "), nq, np };
}

function CoverFolded({ t, noun, qtyWord, head, addLabel, onAddQty, open, setOpen, id }: { t: Money; noun: [string, string]; qtyWord: string; head: string; addLabel: string;
  onAddQty: () => void; open: boolean; setOpen: (v: boolean) => void; id: string }) {
  const k = coverCounts(t, noun, qtyWord);
  return (
    <div className="ptk-cvf">
      <p><b>{head}</b> {k.line}{k.line && " · "}<button type="button" className="ptk-link" onClick={onAddQty}>{addLabel}</button>
        {k.line && <>{" · "}<button type="button" className="ptk-link" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>{open ? "Hide names" : "Show names"}</button></>}</p>
      {k.line && <div className="ptk-cvn" id={id} hidden={!open}>
        {k.nq.length > 0 && <p><span className="ptk-k">No {qtyWord} yet</span>{and([...k.nq].sort((a, b) => a.localeCompare(b)))}</p>}
        {k.np.length > 0 && <p><span className="ptk-k">No buy price yet</span>{and([...k.np].sort((a, b) => a.localeCompare(b)))}</p>}
        <p className="ptk-cvn-why">{k.nq.length + k.np.length === 1 ? "It counts" : "They count"} in every reading but not in the money.</p></div>}
    </div>
  );
}

export function TopMoney({ t, all, noun, pick, onAddQty, onAddPf, onRename, onRemove, onRemoveTo, qtyWord = "quantity", addLabel = "Add quantities", todayKnown = true, namesFolded = false, extra }: {
  t: Money; all: string[]; noun: [string, string]; pick: Pick; onAddQty: () => void; onAddPf: () => void; /** task #275: "units" and "Add units" for funds */ qtyWord?: string; addLabel?: string;
  /** task #275: false where no change since the previous close is loaded (fund NAVs): Today shows a dash and says why, never a made-up ₹0 */ todayKnown?: boolean;
  onRename: (id: string, name: string) => string | null; onRemove: (id: string) => void;
  /** Task #493 (developer file 42, A1): when given, removing a portfolio that holds funds asks whether to move them to another portfolio or delete them. */
  onRemoveTo?: (id: string, then: "move" | "delete", to?: string) => void;
  /** Task #542 (item 36): say how many have no units or buy price, with the names behind "Show names" (the MF portfolio, whose fund names are long). */
  namesFolded?: boolean;
  /** Task #629: a fourth figure after Gain or loss (the MF portfolio's XIRR); a page that gives none keeps its three. */
  extra?: ReactNode;
}) {
  const [names, setNames] = useState(false), namesId = "ptk-cvn-" + useId().replace(/[^\w-]/g, "");
  const [more, setMore] = useState(false), [mode, setMode] = useState<"" | "ren" | "rm">(""), [name, setName] = useState(""), [err, setErr] = useState("");
  const c = coverText(t, all, noun, qtyWord), share = t.n ? t.full / t.n : 0;
  const figs: (id: string) => PfFigs = pick.figs;
  const rows = [{ id: "all", name: "All accounts" } as PfInfo, ...[...pick.list].sort((a, b) => figs(b.id).now - figs(a.id).now || figs(b.id).n - figs(a.id).n)];
  const first = rows.slice(0, 4), rest = rows.slice(4), shown = more ? rows : first;
  const sel = pick.list.find((p) => p.id === pick.cur);
  return (
    <div className="ptk-top2">
      <div className="ptk-sum ptk-money">
        <div className="ptk-sum-h"><span className="ptk-k">{noun[1]}</span><AccountPicker p={pick} /></div>
        <p className="ptk-big">{t.withQty ? inr(t.now) : "—"}<small>value now</small></p>
        <div className={"ptk-sub3" + (extra ? " ptk-sub4" : "")}>
          <div><span className="ptk-k">Invested</span><b>{t.full ? inr(t.invested) : "—"}</b><small>what you paid</small></div>
          {todayKnown ? <div><span className="ptk-k">Today</span><b className={t.withQty ? tone(t.today) : ""}>{t.withQty ? sinr(t.today) : "—"}</b><small>{t.withQty && t.prev ? <><span className={tone(t.today)}>{pct((t.today / t.prev) * 100, 2)}</span> since the previous close</> : "since the previous close"}</small></div>
            : <div><span className="ptk-k">Today</span><b>—</b><small>the day's NAV change is not loaded</small></div>}
          <div><span className="ptk-k">Gain or loss</span><b className={t.full ? tone(t.gain) : ""}>{t.full ? sinr(t.gain) : "—"}</b><small>{t.full && t.invested ? <><span className={tone(t.gain)}>{pct((t.gain / t.invested) * 100)}</span> on what you invested</> : "on what you invested"}</small></div>
          {extra}
        </div>
        {(t.nSales > 0 || t.bad > 0) && <p className="ptk-booked">Booked gain: {t.nSales && t.bookedOk ? <b className={tone(t.booked)}>{sinr(t.booked)}</b> : "add the missing prices to work it out"} from {t.nSales} {t.nSales === 1 ? "sale" : "sales"}, first in, first out{t.bad > 0 ? ` · ${capFirst(t.bad)} ${t.bad === 1 ? "sale is" : "sales are"} larger than what was held` : ""}.</p>}
        {c.full ? <p className="ptk-covok" role="status"><i aria-hidden="true">✓</i><b>{c.head}</b> {c.rest}</p>
          : <div className="ptk-cov">
            <div className="ptk-cover" role="img" aria-label={`${t.full} of ${t.n || all.length} ${noun[1]} have ${qtyWord === "quantity" ? "a quantity" : qtyWord} and a buy price`}><i style={{ width: `${share * 100}%` }} /></div>
            {namesFolded ? <CoverFolded t={t} noun={noun} qtyWord={qtyWord} head={c.head} addLabel={addLabel} onAddQty={onAddQty} open={names} setOpen={setNames} id={namesId} />
              : <p><b>{c.head}</b> {c.rest} <button type="button" className="ptk-link" onClick={onAddQty}>{addLabel}</button></p>}</div>}
      </div>
      <div className="ptk-sum ptk-pfs">
        <div className="ptk-sum-h"><span className="ptk-k">Your portfolios · {pick.list.length}</span>
          <Tip text={`One portfolio for each demat account or app. All accounts adds them up and reads them as one list.`} how={`Tap one to read only its ${noun[1]}; every figure on the page follows.`} label="About “Your portfolios”" />
          <button type="button" className="ptk-link ptk-addp" onClick={onAddPf} disabled={pick.list.length >= MAX_PF} title={pick.list.length >= MAX_PF ? `Up to ${MAX_PF} portfolios` : undefined}>+ Add portfolio</button></div>
        <div className="ptk-plist" role="radiogroup" aria-label="Portfolio">{shown.map((p) => { const f = figs(p.id), a = pfAvatar(pick.list, p.id);
          return <button key={p.id} type="button" role="radio" aria-checked={p.id === pick.cur} onClick={() => pick.onPick(p.id)}>
            <span className="acc-av" style={{ ["--av" as string]: a.av }} aria-hidden="true">{a.ini}</span>
            <span className="ptk-pn"><b>{p.name}</b><small>{f.n} {f.n === 1 ? noun[0] : noun[1]}</small></span>
            <span className="ptk-pv">{f.withQty ? <><b>{lk(f.now)}</b>{f.gainPct != null && <small className={tone(f.gainPct)}>{pct(f.gainPct)}</small>}</> : <small>no buys yet</small>}</span></button>; })}</div>
        {rest.length > 0 && <button type="button" className="ptk-link ptk-pmore" aria-expanded={more} onClick={() => setMore(!more)}>{more ? "Show fewer ▴" : `${rest.length} more ▾`}</button>}
        {sel && !mode && <p className="ptk-pact"><button type="button" className="ptk-link" onClick={() => { setMode("ren"); setName(sel.name); setErr(""); }}>Rename {sel.name}</button>
          {pick.list.length > 1 && <button type="button" className="ptk-link ptk-danger" onClick={() => setMode("rm")}>Remove portfolio</button>}</p>}
        {sel && mode === "ren" && <form className="acc-confirm ren" onSubmit={(e) => { e.preventDefault(); const why = onRename(sel.id, name); if (why) setErr(why); else setMode(""); }}>
          <label htmlFor="ptk-ren">New name</label><input id="ptk-ren" value={name} maxLength={40} onChange={(e) => setName(e.target.value)} autoFocus />
          <button type="submit" className="go">Save</button><button type="button" onClick={() => setMode("")}>Cancel</button>{err && <p className="acc-err" role="alert">{err}</p>}</form>}
        {sel && mode === "rm" && onRemoveTo && <RemoveChoice sel={sel} n={figs(sel.id).n} noun={noun} others={pick.list.filter((p) => p.id !== sel.id)}
          onDo={(then, to) => { onRemoveTo(sel.id, then, to); setMode(""); }} onCancel={() => setMode("")} />}
        {sel && mode === "rm" && !onRemoveTo && <div className="acc-confirm" role="alertdialog" aria-label={`Remove ${sel.name}`}>
          <span>Remove {sel.name} and its {figs(sel.id).n} {figs(sel.id).n === 1 ? noun[0] : noun[1]} from FinLit? Nothing changes at your broker. This cannot be undone.</span>
          <button type="button" className="go del" onClick={() => { onRemove(sel.id); setMode(""); }} autoFocus>Remove</button><button type="button" onClick={() => setMode("")}>Cancel</button></div>}
      </div>
    </div>
  );
}
export type { Pick };

/** Task #493 (A1): removing a portfolio that holds funds says how many, and asks whether to move them to another portfolio or delete them. */
function RemoveChoice({ sel, n, noun, others, onDo, onCancel }: { sel: { id: string; name: string }; n: number; noun: [string, string]; others: { id: string; name: string }[];
  onDo: (then: "move" | "delete", to?: string) => void; onCancel: () => void }) {
  const [to, setTo] = useState(others[0]?.id ?? "");
  if (!n) return <div className="acc-confirm" role="alertdialog" aria-label={`Remove ${sel.name}`}><span>Remove {sel.name}? It holds no {noun[1]}.</span>
    <button type="button" className="go del" onClick={() => onDo("delete")} autoFocus>Remove</button><button type="button" onClick={onCancel}>Cancel</button></div>;
  return (
    <div className="acc-confirm acc-rm2" role="alertdialog" aria-label={`Remove ${sel.name}`}>
      <span>{sel.name} holds {n} {n === 1 ? noun[0] : noun[1]}. What should happen to {n === 1 ? "it" : "them"}? Nothing changes at your broker.</span>
      {others.length > 0 && <label>Move to <select value={to} onChange={(e) => setTo(e.target.value)} aria-label="Portfolio to move them to">{others.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}
      {others.length > 0 && <button type="button" className="go" onClick={() => onDo("move", to)} autoFocus>Move {n} {n === 1 ? noun[0] : noun[1]} and remove {sel.name}</button>}
      <button type="button" className="go del" onClick={() => onDo("delete")}>Delete {n === 1 ? "it" : `all ${n}`} and remove {sel.name}</button>
      <button type="button" onClick={onCancel}>Cancel</button>
    </div>
  );
}
