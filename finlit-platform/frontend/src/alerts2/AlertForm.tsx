// Task #958: the one form that adds and changes an alert (the pack's 3-spec/page-spec.md, section 3): for whom, what, how often, where. The same part opens on
// /alerts and from the Add alert buttons of the company, fund and ETF pages and the watchlist rows, there with the name already chosen.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { buttonClass } from "../components/ui/Button";
import { AlertIcon } from "./icons";
import { NewsList, PLACE, Place, Seg, Sheet, type Say } from "./parts";
import { KIND_NAME, findNames, fullText, longDay, money, num, planFull, useCatalog, useChange, useOne, usePage, waClosed, whoOf, why, withValue, type Auto, type Catalog, type Kind, type Name, type Page, type Ready, type Rule, type Where } from "./data";

export type Open = { edit?: Rule; auto?: string; name?: { kind: Kind; code: string; name?: string } };
type For = "stocks" | "funds" | "market" | "one";
type Draft = { to: For; name: Name | null; tab: string; pick: string; value: string; freq: string; where: Where };
const TABS = [["price", "Price"], ["trend", "Trend"], ["res", "Results"], ["own", "Owners"], ["up", "Updates"]] as const;
const FUND_TABS = [["fund", "Ready alerts"], ["up", "Updates"]] as const;
const isAuto = (p: string) => p[0] === "@";

const targetOf = (d: Draft) => (d.to === "stocks" ? "all_stocks" : d.to === "funds" ? "all_funds" : "one") as Rule["target"];
const kindOf = (d: Draft): Kind | null => (d.to === "stocks" ? "stock" : d.to === "funds" ? "fund" : d.name?.kind ?? null);

/** The alerts step 2 shows: the ready-made ones of the tab, or the automatic ones ("Updates"). */
export function choices(c: Catalog, d: Draft): string[] {
  if (d.to === "market") return c.automatic.filter((a) => a.group === "mkt").map((a) => "@" + a.id);
  if (d.tab === "up") return c.automatic.filter((a) => !a.always_on && (d.to === "stocks" ? a.group === "stock" : a.group === "fund" || a.group === "plan")).map((a) => "@" + a.id);
  const kind = kindOf(d);
  return kind ? c.ready_made.filter((a) => a.applies_to.includes(kind) && (kind === "fund" || a.tab === d.tab) && !(d.to !== "one" && a.needs_one_name)).map((a) => a.id) : [];
}

const sameFor = (r: Rule, d: Draft) => r.target === targetOf(d) && (r.target !== "one" || (r.kind === d.name?.kind && r.code === d.name?.code));

function picked(c: Catalog, p: Page, d: Draft, pick: string): Draft {
  if (isAuto(pick)) {
    const a = c.automatic.find((x) => x.id === pick.slice(1))!, mine = p.automatic.find((x) => x.alert === a.id);
    return { ...d, pick, value: "", freq: mine?.frequency ?? a.default_frequency, where: mine?.channel ?? a.default_channel };
  }
  const a = c.ready_made.find((x) => x.id === pick)!;
  return { ...d, pick, value: a.default_value == null ? "" : String(a.default_value), freq: a.default_frequency, where: a.default_channel === "whatsapp" && waClosed(p.whatsapp) ? "dashboard" : a.default_channel };
}

/** The first alert the member does not have yet and may add; the first one when they have them all. */
function firstNew(c: Catalog, p: Page, d: Draft): Draft {
  const all = choices(c, d);
  const free = all.find((x) => (isAuto(x) ? !p.automatic.find((a) => a.alert === x.slice(1))?.on : !p.rules.some((r) => r.alert === x && r.status === "on" && sameFor(r, d))) && !p.closed[x.replace("@", "")]);
  const pick = free ?? all[0];
  return pick ? picked(c, p, d, pick) : { ...d, pick: "" };
}

function start(c: Catalog, p: Page, o: Open): Draft {
  const d: Draft = { to: "stocks", name: null, tab: "price", pick: "", value: "", freq: "", where: "dashboard" };
  if (o.edit) {
    const r = o.edit;
    return { ...d, to: r.target === "all_stocks" ? "stocks" : r.target === "all_funds" ? "funds" : "one", name: r.target === "one" ? { kind: r.kind!, code: r.code!, name: r.name ?? r.code! } : null,
      pick: r.alert, value: r.value == null ? "" : String(r.value), freq: r.frequency, where: r.channel };
  }
  if (o.auto) return picked(c, p, { ...d, tab: "up", to: c.automatic.find((a) => a.id === o.auto)?.group === "stock" ? "stocks" : "funds" }, "@" + o.auto);
  if (o.name) return firstNew(c, p, { ...d, to: "one", tab: o.name.kind === "fund" ? "fund" : "price", name: { ...o.name, name: o.name.name ?? o.name.code } });
  return firstNew(c, p, d);
}

type State = { ok: boolean; bad?: boolean; text?: string; go?: string; plans?: boolean };
/** Whether the form can be saved, and if not, why (page-spec, "Messages in the form"). */
export function check(c: Catalog, p: Page, d: Draft, o: Open, price: number | null | undefined): State {
  const add = o.edit ? (o.edit.status === "on" ? "Save" : "Save and turn on") : "Add alert";
  if (!d.pick) return { ok: false, text: "Pick a stock, fund or index first", go: add };
  const shut = p.closed[d.pick.replace("@", "")];
  if (shut) return { ok: false, text: shut, go: add, plans: true };
  if (isAuto(d.pick)) {
    const a = c.automatic.find((x) => x.id === d.pick.slice(1))!, mine = p.automatic.find((x) => x.alert === a.id);
    if (a.group === "mkt") return p.community.invite_url ? { ok: true, go: p.community.tapped_join ? "Open in WhatsApp" : "Join community" } : { ok: false, text: "The Community is not open yet", go: "Join community" };
    const changed = mine?.frequency !== d.freq || mine?.channel !== d.where;
    return mine?.on ? (changed ? { ok: true, go: "Save" } : { ok: false, text: "This one is already on", go: "Save" }) : { ok: true, go: "Turn on" };
  }
  const a = c.ready_made.find((x) => x.id === d.pick)!, kind = kindOf(d), v = Number(d.value);
  if (a.value_type === "price") {
    if (d.value.trim() === "") return { ok: false, text: "Enter a price", go: add };
    if (!(v > 0) || !Number.isFinite(v)) return { ok: false, bad: true, text: "Enter a number above 0", go: add };
    if (!/^\d{1,9}(\.\d{1,2})?$/.test(d.value.trim())) return { ok: false, bad: true, text: "Use up to 2 decimals", go: add };
    const as_was = !!o.edit && o.edit.value === v;
    if (price != null && !as_was && a.id === "price_above" && v <= price) return { ok: false, bad: true, text: `Enter more than today's ${money(price, kind)}`, go: add };
    if (price != null && !as_was && a.id === "price_below" && v >= price) return { ok: false, bad: true, text: `Enter less than today's ${money(price, kind)}`, go: add };
  }
  if (p.rules.some((r) => r.id !== o.edit?.id && r.status === "on" && r.alert === a.id && sameFor(r, d) && (a.value_type === "none" || r.value === v))) return { ok: false, text: "You already have this alert", go: add };
  if (o.edit?.status !== "on" && planFull(p)) return { ok: false, bad: true, text: fullText(p), go: add, plans: true };
  return { ok: true, go: add };
}

export function AlertForm({ open, onClose, say }: { open: Open; onClose: () => void; say: Say }) {
  const page = usePage(), cat = useCatalog();
  if (page.data && cat.data) return <Form open={open} onClose={onClose} say={say} c={cat.data} p={page.data} />;
  const failed = page.isError || cat.isError;
  return <Sheet title={open.edit || open.auto ? "Edit alert" : "Add an alert"} wide onClose={onClose}>{failed
    ? <div className="al2-empty" role="alert"><p>This did not load. Your alerts are still running.</p><button type="button" className={buttonClass("secondary")} onClick={() => { void page.refetch(); void cat.refetch(); }}>Try again</button></div>
    : <div className="al2-wait" role="status">Loading the alerts…</div>}</Sheet>;
}

function Form({ open: o0, onClose, say, c, p }: { open: Open; onClose: () => void; say: Say; c: Catalog; p: Page }) {
  const change = useChange();
  const [o, setO] = useState(o0), [d, setD] = useState<Draft>(() => start(c, p, o0));
  const [busy, setBusy] = useState(false), [err, setErr] = useState(""), [waHint, setWaHint] = useState(false);
  const uid = useId(), edit = !!o.edit || !!o.auto, locked = !!o.name;
  const one = useOne(d.name && !edit || o.edit?.target === "one" ? d.name!.kind : null, d.name?.code ?? null);
  const price = one.data?.price ?? d.name?.price ?? null;
  const name = one.data?.name ?? d.name?.name ?? "";
  const kind = kindOf(d), auto = isAuto(d.pick) ? c.automatic.find((a) => a.id === d.pick.slice(1)) : undefined, ready = auto ? undefined : c.ready_made.find((a) => a.id === d.pick);
  const st = check(c, p, d, o, price), a = (auto ?? ready) as Auto | Ready | undefined;
  const closed = waClosed(p.whatsapp);
  const set = (x: Draft) => { setErr(""); setWaHint(false); setD(x); };
  const mine = d.to === "one" && d.name && !edit ? p.rules.filter((r) => r.status === "on" && sameFor(r, d)) : [];
  const title = edit ? (auto ? auto.name : whoOf({ target: targetOf(d), name, code: d.name?.code ?? null })) : undefined;

  const toWhere = (w: Where) => {
    if (w === "whatsapp" && !p.whatsapp.connected) { setWaHint(true); return; }
    set({ ...d, where: w });
  };
  const save = async () => {
    if (!st.ok || busy) return;
    setBusy(true); setErr("");
    try {
      if (auto?.group === "mkt") { window.open(p.community.invite_url!, "_blank", "noopener,noreferrer"); await change.joined(); say("The Community opens in WhatsApp"); }
      else if (auto) {
        const was = p.automatic.find((x) => x.alert === auto.id)!;
        await change.auto(auto.id, { on: true, ...(was.frequency !== d.freq ? { frequency: d.freq } : {}), ...(was.channel !== d.where ? { channel: d.where } : {}) });
        say(`${auto.name}: ${was.on ? "saved" : "on"}`, () => change.auto(auto.id, { on: was.on, frequency: was.frequency, ...(was.channel !== d.where ? { channel: was.channel } : {}) }).catch((e) => say(why(e))));
      } else {
        const value = ready!.value_type === "none" ? null : d.value.trim(), old = o.edit;
        if (old) {
          const r = await change.edit(old.id, { ...(ready!.value_type !== "none" && Number(value) !== old.value ? { value } : {}), frequency: d.freq, channel: d.where, on: true });
          say(`Saved: ${whoOf(r)}, ${r.label}${r.waits ? ". It waits for the next cross." : ""}`, () => change.edit(old.id, { ...(r.value !== old.value ? { value: old.value } : {}), frequency: old.frequency, channel: old.channel, on: old.status === "on" }).catch((e) => say(why(e))));
        } else {
          const r = await change.add({ target: targetOf(d), ...(d.to === "one" ? { kind: d.name!.kind, code: d.name!.code } : {}), alert: d.pick, value, frequency: d.freq, channel: d.where });
          say(`Added: ${whoOf(r)}, ${r.label}`, () => change.remove(r.id).catch((e) => say(why(e))));
        }
      }
      onClose();
    } catch (e) { setErr(why(e)); setBusy(false); }
  };
  const drop = async () => {
    const r = o.edit!;
    setBusy(true);
    try { await change.remove(r.id); say(`Deleted: ${whoOf(r)}, ${r.label}`, () => change.restore(r.id).catch((e) => say(why(e)))); onClose(); } catch (e) { setErr(why(e)); setBusy(false); }
  };

  const note = err || (waHint ? (p.whatsapp.in_plan ? "Connect WhatsApp in Settings first" : "WhatsApp is part of every paid plan") : st.text) || "";
  const plans = (st.plans || (waHint && !p.whatsapp.in_plan)) && !err;
  const foot = <>
    {o.edit && <button type="button" className="al2-lk bad" onClick={drop} disabled={busy}>Delete</button>}
    <p className={"al2-note" + (err || waHint || st.bad ? " bad" : "")} role="status">{plans ? <>{note.replace(/see Plans\.$/, "")} <Link to="/plans" className="al2-lk">{/see Plans\.$/.test(note) ? "see Plans" : "See Plans"}</Link></> : note}</p>
    <button type="button" className={buttonClass("primary", "md", "al2-go")} disabled={!st.ok || busy} onClick={save}>{busy ? "Saving…" : st.go}</button>
  </>;
  return (
    <Sheet title={edit ? "Edit alert" : "Add an alert"} sub={title} wide onClose={onClose} foot={foot}>
      {!edit && <section className="al2-st"><h3>1. For</h3>
        {locked ? <b>{name}</b> : <Seg className="w4" label="Alert for" value={d.to} options={[["stocks", "My stocks"], ["funds", "My funds"], ["market", "Market"], ["one", "Pick one"]] as const}
          onPick={(to) => set(to === "one" ? { ...d, to, name: null, tab: "price", pick: "" } : firstNew(c, p, { ...d, to, name: null, tab: to === "funds" ? "fund" : "price" }))} />}
        {d.to === "one" && !locked && (d.name ? <div className="al2-pk"><b>{name}</b><button type="button" className="al2-lk" onClick={() => set({ ...d, name: null, pick: "" })}>Change</button></div>
          : <Finder onPick={(n) => set(firstNew(c, p, { ...d, name: n, tab: n.kind === "fund" ? "fund" : "price" }))} />)}
      </section>}
      {mine.length > 0 && <section className="al2-st"><h3>Already set</h3><div className="al2-hv">{mine.map((r) => (
        <button type="button" key={r.id} onClick={() => { setErr(""); setO({ edit: r }); setD(start(c, p, { edit: r })); }}><span>{r.label}</span><em>Edit</em></button>))}</div></section>}
      {(d.to !== "one" || d.name) && <>
        <section className="al2-st"><h3>{edit ? "What" : "2. What"}</h3>
          {!edit && kind && kind !== "etf" && kind !== "index" && !(d.to === "one" && kind === "fund") && <Seg className="sc" label="Kind of alert" value={d.tab as "price"}
            options={(kind === "fund" ? FUND_TABS : TABS.filter((t) => t[0] !== "up" || d.to === "stocks")) as readonly (readonly ["price", string])[]} onPick={(tab) => set(firstNew(c, p, { ...d, tab }))} />}
          <div className="al2-ks" {...(edit ? {} : { role: "radiogroup", "aria-label": "Alert" })}>{(edit ? [d.pick] : choices(c, d)).map((x) => (
            <Row key={x} id={x} uid={uid} on={x === d.pick} c={c} p={p} kind={kind} price={price} reading={one.isFetching && one.data === undefined} value={d.value} single={edit}
              onPick={() => set(picked(c, p, d, x))} onValue={(value) => set({ ...d, value })} />))}</div>
          {d.pick === "@company_news" && <details className="al2-nd"><summary>Which news is sent<Icon name="chevronDown" size={15} /></summary><NewsList kinds={c.news} left={c.news_left_out} /></details>}
        </section>
        {a && <section className="al2-st"><h3>{edit ? "How often" : "3. How often"}</h3><div className="al2-op2" role="radiogroup" aria-label="How often">{a.frequency_options.map((f) => (
          <label key={f.id} className="al2-op"><input type="radio" name={uid + "f"} checked={d.freq === f.id} onChange={() => set({ ...d, freq: f.id })} /><span><b>{f.label}</b><small>{f.help}</small></span></label>))}</div></section>}
        {a && <section className="al2-st"><h3>{edit ? "Where" : "4. Where"}</h3>{auto?.group === "mkt" ? <p className="al2-fixw"><Place w="community" /> Everyone in the FinLit Community gets the same post.</p>
          : <div className="al2-wp" role="radiogroup" aria-label="Where">{(["whatsapp", "dashboard"] as const).map((w) => { const may = a.allowed_channels.includes(w); return (
            <label key={w} className={"w-" + w}><input type="radio" name={uid + "w"} checked={d.where === w} disabled={!may} onChange={() => toWhere(w)} /><span><AlertIcon id={w} /><b>{PLACE[w]}</b>
              <small>{w === "dashboard" ? "Inside FinLit only" : !may ? "Not for this alert" : !p.whatsapp.in_plan ? "Part of every paid plan" : !p.whatsapp.connected ? "Connect your number first" : closed ? `Limit used, starts again ${longDay(p.whatsapp.resets_on)}` : "On your phone, and saved in FinLit"}</small></span></label>); })}</div>}
        </section>}
      </>}
    </Sheet>
  );
}

/** One alert of step 2; the chosen one holds its value's list or the price box. */
function Row({ id, uid, on, c, p, kind, price, reading, value, single, onPick, onValue }: { id: string; uid: string; on: boolean; c: Catalog; p: Page; kind: Kind | null; price: number | null; reading: boolean; value: string; single: boolean; onPick: () => void; onValue: (v: string) => void }) {
  const rid = `${uid}-${id}`, shut = p.closed[id.replace("@", "")];
  const radio = (label?: string) => (single ? null : <input type="radio" name={uid + "k"} id={rid} checked={on} onChange={onPick} aria-label={label} />);
  if (isAuto(id)) {
    const a = c.automatic.find((x) => x.id === id.slice(1))!, mine = p.automatic.find((x) => x.alert === a.id);
    return <label className={"al2-kr" + (on ? " cur" : "") + (single ? " one" : "")}>{radio()}<AlertIcon id={a.id} className={"g-" + a.group} /><span>{a.name}{a.group !== "mkt" && mine?.on && !shut ? <em>On</em> : null}<small>{a.description}{shut ? `. ${shut}` : ""}</small></span></label>;
  }
  const a = c.ready_made.find((x) => x.id === id)!;
  const [before, after] = a.label.split("{value}"), pct = after?.startsWith("%") ?? false, level = a.value_type === "price", box = kind === "index" ? "level" : "price";
  return (
    <div className={"al2-kr" + (on ? " cur" : "") + (single ? " one" : "")} onClick={(e) => { if (!on && !(e.target as Element).closest("label, input, select")) onPick(); }}>
      {radio(withValue(a, level ? null : a.default_value, kind))}<AlertIcon id={a.id} className="g-own" />
      <span>{on && a.value_type !== "none"
        ? <><label htmlFor={single ? undefined : rid}>{before.trim()}</label> {level
          ? <span className="al2-mny"><i>{kind === "index" ? "" : "₹"}</i><input inputMode="decimal" maxLength={12} autoComplete="off" aria-label={`${before.trim()}, ${box}`} placeholder={kind === "index" ? "Level" : "Price"} value={value} onChange={(e) => onValue(e.target.value.replace(/[^0-9.]/g, ""))} /></span>
          : <><select className="al2-ps" aria-label={before.trim()} value={value} onChange={(e) => onValue(e.target.value)}>{a.value_options!.map((v) => <option key={v} value={v}>{v}{pct ? "%" : ""}</option>)}</select> {pct ? after.slice(1).trim() : after?.trim()}</>}</>
        : <label htmlFor={single ? undefined : rid}>{withValue(a, a.default_value, kind)}</label>}
        {on && level && <small>{price != null ? `Now ${money(price, kind)}` : reading ? "Reading today's price…" : "We have no price for this name right now, so we cannot compare yours with it."}</small>}
        {on && a.help && <small>{a.help}</small>}{shut && <small>{shut}</small>}</span>
    </div>
  );
}

/** "Pick one": type a name, choose from the list. */
function Finder({ onPick }: { onPick: (n: Name) => void }) {
  const [q, setQ] = useState(""), [got, setGot] = useState<{ q: string; names: Name[] | null }>({ q: "", names: [] });
  const box = useRef<HTMLInputElement>(null), word = q.trim();
  useEffect(() => { box.current?.focus({ preventScroll: true }); }, []);
  useEffect(() => {
    if (word.length < 2) return;
    let on = true;
    const t = setTimeout(() => findNames(word).then((names) => on && setGot({ q: word, names }), () => on && setGot({ q: word, names: null })), 250);
    return () => { on = false; clearTimeout(t); };
  }, [word]);
  const text = useMemo(() => (word.length < 2 ? "Type at least 2 letters of the name or code." : got.q !== word ? "Searching…" : got.names === null ? "The search did not answer. Try again." : got.names.length ? "" : "No match. Check the spelling."), [word, got]);
  return <>
    <div className="al2-srch"><Icon name="search" size={18} /><input ref={box} type="search" autoComplete="off" placeholder="Stock, fund or index" aria-label="Find a stock, fund or index" value={q} onChange={(e) => setQ(e.target.value)} /></div>
    {text ? <p className="al2-note" role="status">{text}</p> : <div className="al2-fnd">{got.names!.map((n) => <button type="button" key={n.kind + n.code} onClick={() => onPick(n)}><b>{n.name}</b><span>{KIND_NAME[n.kind]}{n.kind !== "fund" && n.price != null ? ` · ${n.kind === "index" ? num(n.price) : money(n.price, n.kind)}` : ""}</span></button>)}</div>}
  </>;
}
