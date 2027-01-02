// Task #958: the new Alerts page (/alerts while the switch alerts_v2 is open to the member): one list of every alert, how often it comes, where it goes, on or off.
// Built from the developer pack's 3-spec/page-spec.md; every state it lists is here. While the switch is off, pages/Alerts.tsx shows today's page instead.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { describe } from "../lib/alertCatalog";
import { useAlertLists } from "../lib/alerts";
import { buttonClass } from "../components/ui/Button";
import { AlertForm, type Open } from "./AlertForm";
import { AlertIcon } from "./icons";
import { NewsSheet, OldSheet, PhoneSheet, SettingsSheet, pausedText } from "./dialogs";
import { OnOff, Place, useMessage } from "./parts";
import { fullText, longDay, phoneText, planFull, shortDay, useCatalog, useChange, usePage, waClosed, whoOf, why, type Auto, type Catalog, type OldAlert, type Page, type Rule, type Where } from "./data";

type Show = "all" | Where;
const GROUPS = [["stock", "Stocks"], ["fund", "Mutual funds"], ["plan", "Portfolio and plan"], ["mkt", "Market, in the Community"]] as const;
const oldWhere = (): Where => "dashboard";

/** How many alerts are on, for each of the four boxes. An alert the plan does not include is not on. */
export function counts(p: Page, c: Catalog): Record<Show, number> {
  const on: Where[] = [...p.rules.filter((r) => r.status === "on").map((r) => r.channel), ...p.old.filter((a) => a.status === "active").map(oldWhere), ...p.automatic.filter((a) => a.on && !p.closed[a.alert]).map((a) => a.channel),
    ...c.automatic.filter((a) => a.group === "mkt").map((): Where => "community")];
  const n = (w: Where) => on.filter((x) => x === w).length;
  return { all: on.length, whatsapp: n("whatsapp"), dashboard: n("dashboard"), community: n("community") };
}

export function headLine(p: Page): [string, boolean] {
  const w = p.whatsapp;
  if (p.settings.paused_until) return [`Paused ${pausedText(p.settings.paused_until)}`, true];
  if (!w.in_plan) return ["Your alerts come on the dashboard. WhatsApp is part of every paid plan.", true];
  if (!w.connected) return ["WhatsApp is off. Alerts stay on the dashboard.", true];
  if (w.used >= w.limit) return [`All ${w.limit} WhatsApp messages are used. Alerts stay on the dashboard until ${longDay(w.resets_on)}.`, true];
  return [`WhatsApp ${phoneText(w.phone_end)}. ${w.used} of ${w.limit} messages used this month.`, false];
}

export function AlertsPageV2() {
  useDocTitle("Alerts", "One list of your stock, fund, portfolio and market alerts: how often each comes, where it goes, on or off.");
  const page = usePage(), cat = useCatalog(), change = useChange();
  const [params, setParams] = useSearchParams(), sym = params.get("symbol");
  const [form, setForm] = useState<Open | null>(() => (sym ? { name: { kind: "stock", code: sym.toUpperCase() } } : null));
  const [pop, setPop] = useState<"settings" | "phone" | "news" | OldAlert | null>(null), [show, setShow] = useState<Show>("all");
  const [message, say] = useMessage();
  useEffect(() => { if (sym) setParams((x) => { x.delete("symbol"); x.delete("metric"); x.delete("value"); return x; }, { replace: true }); }, [sym, setParams]);
  const p = page.data, c = cat.data, failed = (page.isError && !p) || (cat.isError && !c), ready = !!p && !!c;
  const [line, warn] = p ? headLine(p) : ["", false];
  const resume = async () => { try { await change.settings({ pause: null }); say("Alerts are back on"); } catch (e) { say(why(e)); } };
  return (
    <div className="wrap al2 al2-page">
      <section className="al2-card al2-hd"><div><h1 className="ui-title ui-title--read">Alerts</h1><p className={warn ? "warn" : ""}>{failed ? "" : ready ? line : "Loading your alerts"}</p></div>
        <div className="al2-ac">
          {p?.settings.paused_until ? <button type="button" className={buttonClass("secondary")} onClick={resume}>Resume</button> : p?.whatsapp.in_plan && !p.whatsapp.connected && <button type="button" className={buttonClass("secondary", "md", "al2-connect")} onClick={() => setPop("phone")}>Connect WhatsApp</button>}
          <Link className={buttonClass("secondary")} to="/alerts/sent">Sent{p && p.unread > 0 ? <span className="al2-n" aria-label={`${p.unread} unread`}>{p.unread}</span> : null}</Link>
          <button type="button" className={buttonClass("secondary")} disabled={!ready} onClick={() => setPop("settings")}><Icon name="gear" size={16} />Settings</button>
          <button type="button" className={buttonClass("primary", "md", "al2-add")} disabled={!ready} onClick={() => setForm({})}><Icon name="plus" size={16} />Add alert</button>
        </div></section>
      {p && !p.has_holdings && <section className="al2-card al2-tip"><p><b>Add your stocks and funds first.</b> The alerts below then start on their own.</p><Link className={buttonClass("secondary")} to="/portfolio">Add portfolio</Link></section>}
      {failed ? <section className="al2-card al2-empty" role="alert"><h2>Your alerts did not load</h2><p>They are still running. Check your connection and try again.</p><button type="button" className={buttonClass("primary")} onClick={() => { void page.refetch(); void cat.refetch(); }}>Try again</button></section>
        : !ready ? <Skeleton /> : <List p={p} c={c} show={show} setShow={setShow} setForm={setForm} setPop={setPop} say={say} />}
      {form && <AlertForm open={form} onClose={() => setForm(null)} say={say} />}
      {pop === "settings" && p && <SettingsSheet p={p} say={say} onClose={() => setPop(null)} onPhone={() => setPop("phone")} />}
      {pop === "phone" && <PhoneSheet say={say} onClose={() => setPop(null)} />}
      {pop === "news" && <NewsSheet onClose={() => setPop(null)} />}
      {pop && typeof pop === "object" && <OldSheet a={pop} say={say} onClose={() => setPop(null)} />}
      {message}
    </div>
  );
}

export const Skeleton = () => <section className="al2-card al2-one" aria-busy="true" aria-label="Loading your alerts">{Array.from({ length: 8 }, (_, i) => <div className="al2-sk" key={i}><i /><span><b /><b /></span><i /></div>)}</section>;

type ListProps = { p: Page; c: Catalog; show: Show; setShow: (s: Show) => void; setForm: (o: Open) => void; setPop: (x: "news" | OldAlert) => void; say: ReturnType<typeof useMessage>[1] };
function List({ p, c, show, setShow, setForm, setPop, say }: ListProps) {
  const change = useChange(), n = counts(p, c), closed = waClosed(p.whatsapp), w = p.whatsapp;
  const { lists } = useAlertLists(p.old.some((a) => !!a.list));
  const boxes = [["all", "All alerts", "Everything in one list"], ["whatsapp", "WhatsApp", closed === "Limit used" ? "Limit used this month" : closed === "WhatsApp is off" ? "Not connected" : closed || `${w.used} of ${w.limit} messages this month`],
    ["dashboard", "Dashboard", "Shown inside FinLit"], ["community", "Community", "Same post for everyone"]] as const;
  const seen = (ch: Where) => show === "all" || show === ch;
  const rules = p.rules.filter((r) => seen(r.channel)), old = seen("dashboard") ? p.old : [];
  const autos = useMemo(() => Object.fromEntries(p.automatic.map((a) => [a.alert, a])), [p.automatic]);
  const turn = async (r: Rule) => {
    const on = r.status !== "on";
    if (on && planFull(p)) { say(fullText(p)); return; }
    try { const x = await change.turn(r.id, on); say(`${whoOf(r)}: ${on ? "on" : "off"}${x.waits ? ". It waits for the next cross." : ""}`, () => change.turn(r.id, !on).catch((e) => say(why(e)))); } catch (e) { say(why(e)); }
  };
  const turnAuto = async (a: Auto, on: boolean) => { try { await change.auto(a.id, { on }); say(`${a.name}: ${on ? "on" : "off"}`, () => change.auto(a.id, { on: !on }).catch((e) => say(why(e)))); } catch (e) { say(why(e)); } };
  const turnOld = async (a: OldAlert) => { const to = a.status === "active" ? "paused" : "active", back = a.status === "active" ? "active" : "paused"; try { await change.old(a.id, { status: to }); say(`${a.name ?? "Your list"}: ${to === "active" ? "on" : "off"}`, () => change.old(a.id, { status: back }).catch((e) => say(why(e)))); } catch (e) { say(why(e)); } };
  const join = async () => { window.open(p.community.invite_url!, "_blank", "noopener,noreferrer"); try { await change.joined(); } catch { /* only the words beside the row wait for the next tap */ } };
  const often = (a: { frequency_options: { id: string; label: string }[] } | undefined, f: string) => a?.frequency_options.find((o) => o.id === f)?.label ?? "";
  const pencil = (name: string, go: () => void) => <button type="button" className="al2-ed" aria-haspopup="dialog" aria-label={`Edit: ${name}`} onClick={go}><Icon name="pencil" size={18} /></button>;
  return <>
    <div className="al2-fl" role="radiogroup" aria-label="Show alerts by where they come">{boxes.map(([k, l, s]) => (
      <label key={k} className={"w-" + k}><input type="radio" name="al2-show" checked={show === k} onChange={() => setShow(k)} /><span><AlertIcon id={k === "all" ? "bell" : k} /><b>{l} <i>{n[k]}</i></b><small>{s}</small></span></label>))}</div>
    <section className="al2-card al2-one"><div role="table" aria-label="Alerts">
      <div className="al2-ro rh" role="row"><span role="columnheader">Alert</span><span role="columnheader">How often</span><span role="columnheader">Where</span><span role="columnheader">On or off</span></div>
      {show !== "community" && <>
        <Group g="own" title="Alerts you added" text={rules.length || old.length ? "" : show === "all" ? "None yet. Try a 5% move in any of your stocks." : "None here."}><button type="button" className="al2-lk" onClick={() => setForm({})}>Add alert</button></Group>
        {rules.map((r) => { const nm = `${whoOf(r)}, ${r.label}`; return (
          <Line key={r.id} on={r.status === "on"} icon={<AlertIcon id={r.alert} className="g-own" />} title={whoOf(r)} text={r.label} often={r.status !== "on" && r.frequency === "once" && r.last_sent_at ? `Sent ${shortDay(r.last_sent_at)}, now off` : often(c.ready_made.find((a) => a.id === r.alert), r.frequency)}
            where={<Place w={r.channel} closed={closed} />} act={<><OnOff on={r.status === "on"} name={nm} onTurn={() => turn(r)} />{pencil(nm, () => setForm({ edit: r }))}</>} />); })}
        {old.map((a) => { const who = a.list ? lists.find((l) => l.ref === a.list)?.label ?? "Your list" : a.name ?? a.symbol, nm = `${who}, ${describe(a)}`; return (
          <Line key={a.id} on={a.status === "active"} icon={<AlertIcon id="bell" className="g-own" />} title={who} text={describe(a)} often={a.status === "done" && a.lastFiredAt ? `Sent ${shortDay(a.lastFiredAt)}, now off` : a.repeat === "every" ? "Every time" : "Once, then off"}
            where={<Place w="dashboard" />} act={<>{a.retired ? <span className="al2-fx">Ended</span> : <OnOff on={a.status === "active"} name={nm} onTurn={() => turnOld(a)} />}{pencil(nm, () => setPop(a))}</>} />); })}
      </>}
      {GROUPS.map(([g, title]) => {
        const rows = c.automatic.filter((a) => a.group === g && seen(g === "mkt" ? "community" : autos[a.id]?.channel ?? a.default_channel));
        if (!rows.length) return null;
        return <div key={g} role="rowgroup">
          <Group g={g} title={title}>{g === "mkt" && <button type="button" className={buttonClass("secondary", "sm")} disabled={!p.community.invite_url} onClick={join}>{!p.community.invite_url ? "Not open yet" : p.community.tapped_join ? "Open in WhatsApp" : "Join on WhatsApp"}</button>}</Group>
          {rows.map((a) => {
            const x = autos[a.id], shut = p.closed[a.id], com = g === "mkt", on = com || (!!x?.on && !shut);
            return <Line key={a.id} on={on} icon={<AlertIcon id={a.id} className={"g-" + g} />} title={a.name} text={<>{a.description}{a.id === "company_news" && <> <button type="button" className="al2-lk" onClick={() => setPop("news")}>See which</button></>}{shut && <> {shut}</>}</>}
              often={often(a, x?.frequency ?? a.default_frequency)} where={<Place w={com ? "community" : x?.channel ?? a.default_channel} closed={closed} />}
              act={com ? <span className="al2-fx">{p.community.tapped_join ? "In WhatsApp" : "Join to get it"}</span> : shut ? <Link className="al2-lk" to="/plans">See Plans</Link> : a.always_on ? <span className="al2-fx">Always on</span>
                : <><OnOff on={on} name={a.name} onTurn={() => turnAuto(a, !on)} />{pencil(a.name, () => setForm({ auto: a.id }))}</>} />;
          })}
        </div>;
      })}
    </div></section>
  </>;
}

const Group = ({ g, title, text, children }: { g: string; title: string; text?: string; children?: ReactNode }) => (
  <div role="row"><div role="cell" aria-colspan={4} className={"al2-gh g-" + g}><h2>{title}</h2>{text && <p>{text}</p>}{children}</div></div>
);
const Line = ({ on, icon, title, text, often, where, act }: { on: boolean; icon: ReactNode; title: string; text: ReactNode; often: string; where: ReactNode; act: ReactNode }) => (
  <div className={"al2-ro" + (on ? "" : " is-off")} role="row"><div className="al2-c1" role="cell">{icon}<div><b>{title}</b><p>{text}</p></div></div><div className="al2-c2" role="cell">{often}</div><div className="al2-c3" role="cell">{where}</div><div className="al2-c4" role="cell">{act}</div></div>
);
