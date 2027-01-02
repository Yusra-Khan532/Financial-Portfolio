import { useState } from "react";
import { Link, NavLink, Navigate, useNavigate, useParams, useSearchParams } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError } from "../lib/api";
import * as acct from "../lib/account";
import { keyOf, tierOf, useAuth, type PlanKey } from "../lib/auth";
import { offerPriceText, planIncludes, planOffers } from "../lib/planOffer";
import { SHOW_PRICES } from "../lib/config";
import { isOffered, planName, plansFromText } from "../lib/planNames";
import { PLAN_FOR_WATCHLIST } from "../lib/planGates";
import { aiQuestionsShown, watchlistsShown } from "../lib/planLimits";
import { useUI } from "../lib/ui";
import { PALETTES, PALETTE_IDS } from "../lib/palettes";
import { prefs, usePrefs } from "../lib/prefs";
import { MY_REPORT_PATH, useMyReport } from "../lib/myReport";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { PasswordField } from "./PasswordField";
import { DEMO } from "../lib/demo";
import { AccountAiHistory } from "../components/AccountAiHistory";
import { AccountAiFacts } from "../components/AccountAiFacts";   // task #349 PR 2: FinLit AI history
import { AccountPush } from "../components/AccountPush";   // task #854 (D15): notifications on this device
import { dateFormat } from "../lib/format";
import { personName } from "../lib/personName";
import { capFirst } from "../lib/dots";
import { useWorldStatus } from "../lib/world";
import { WorldAlertPrefs } from "../components/world/WorldAlertPrefs";   // task #648: Global Desk Part 19

const TABS = [["", "Profile", "users"], ["security", "Security", "lock"], ["appearance", "Appearance", "spark"], ["ai", "FinLit AI", "chat"], ["plan", "Plan", "crown"]] as const;
const msg = (e: unknown) => e instanceof ApiError ? e.body.detail || "Something went wrong." : "We could not reach FinLit. Check your connection.";
const when = (iso: string) => dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(iso));

function Status({ m, ok }: { m: { isError: boolean; error: unknown; isSuccess: boolean }; ok?: string }) {
  return <>{m.isError && <div className="formerr" role="alert">{msg(m.error)}</div>}{m.isSuccess && ok && <div className="formok" role="status">{ok}</div>}</>;
}

export function Account() {
  useDocTitle("Your account", "Manage your FinLit profile, security, appearance and plan.");
  const { tab = "" } = useParams();
  const { user, ready } = useAuth();
  if (!ready) return <div className="wrap state" role="status"><div className="skeleton" style={{ height: 14, width: 200, margin: "40px auto" }} /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent("/account" + (tab ? "/" + tab : ""))}`} replace />;
  return (
    <div className="wrap acct">
      <header className="acct-h card">
        <div className="av lg" aria-hidden="true">{(user.name || user.email)[0].toUpperCase()}</div>
        <div><h1 className="ui-title">{personName(user.name) || "Your account"}</h1><p className="muted">{user.email} · <span className={"tier " + tierOf(user.plan)}>{planName(keyOf(user.plan))}</span></p></div>
      </header>
      <nav className="acct-tabs" aria-label="Account sections">
        {TABS.filter(([to]) => !DEMO || to === "appearance").map(([to, label, ic]) => <NavLink key={to} to={to ? `/account/${to}` : "/account"} end className={({ isActive }) => (isActive ? "on" : "")}><Icon name={ic} />{label}</NavLink>)}
        <Link to="/dashboard"><Icon name="table" />Dashboard</Link>
      </nav>
      {DEMO && <div className="card acct-c callout"><b>Demo preview.</b> Sign-in, security, sessions and plan requests are live on the real site; here you can try the appearance settings and the dashboard.</div>}
      {tab === "" && !DEMO && <Profile />}
      {tab === "security" && !DEMO && <Security />}
      {tab === "appearance" && <Appearance />}
      {tab === "appearance" && !DEMO && <AccountPush />}{/* task #854 (D15): web push on this device, beside the alert switches */}
      {tab === "ai" && !DEMO && <AccountAiHistory />}
      {tab === "ai" && !DEMO && <AccountAiFacts />}{/* task #781 (D18): what FinLit AI remembers about the member, editable */}
      {tab === "plan" && !DEMO && <PlanTab />}
      {DEMO && tab !== "appearance" && <Navigate to="/account/appearance" replace />}
      {!["", "security", "appearance", "ai", "plan"].includes(tab) && <Navigate to="/account" replace />}
    </div>
  );
}

function Profile() {
  const { user, refresh, signOut } = useAuth();
  const nav = useNavigate();
  const [name, setName] = useState(user?.name || "");
  const [mobile, setMobile] = useState<string | null>(null);   // null until the member edits it; shows their stored number meanwhile
  const prof = useQuery({ queryKey: ["me-profile"], queryFn: acct.myProfile, staleTime: 60_000 });
  const shown = mobile ?? prof.data?.mobile ?? "";
  const save = useMutation({
    mutationFn: () => {
      if (mobile != null && mobile.trim() && !acct.isMobile(mobile)) throw new Error("Enter a valid 10-digit Indian mobile number.");
      return acct.updateProfile(name.trim(), mobile?.trim() || undefined);
    },
    onSuccess: () => { refresh(); void prof.refetch(); setMobile(null); } });
  return (
    <section className="card acct-c">
      <h2>Profile</h2>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Name<input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} autoComplete="name" /></label>
        <label>Email<input value={user?.email} readOnly aria-readonly="true" /></label>
        <label>Mobile number<input type="tel" inputMode="tel" autoComplete="tel" placeholder="98765 43210" value={shown} onChange={(e) => setMobile(e.target.value)} maxLength={16} /></label>
        <Status m={save} ok="Saved." />
        <div className="row"><button className="btn primary" disabled={save.isPending}>Save changes</button>
          <button type="button" className="btn" onClick={async () => { await signOut(); nav("/"); }}>Sign out</button></div>
      </form>
    </section>
  );
}

function Security() {
  const { user, refresh, signOut } = useAuth();
  const [params] = useSearchParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [cur, setCur] = useState(""), [nw, setNw] = useState("");
  const pw = useMutation({ mutationFn: () => acct.changePassword(cur, nw), onSuccess: () => { setCur(""); setNw(""); qc.invalidateQueries({ queryKey: ["sessions"] }); } });
  const sessions = useQuery({ queryKey: ["sessions"], queryFn: acct.listSessions });
  const end = useMutation({ mutationFn: (id: string) => acct.endSession(id), onSuccess: () => sessions.refetch() });
  const others = useMutation({ mutationFn: acct.endOtherSessions, onSuccess: () => sessions.refetch() });
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const [code, setCode] = useState("");
  const start = useMutation({ mutationFn: acct.mfaSetup, onSuccess: setSetup });
  const enable = useMutation({ mutationFn: () => acct.mfaEnable(code.trim()), onSuccess: async () => { setSetup(null); setCode(""); await refresh(); } });
  const disable = useMutation({ mutationFn: () => acct.mfaDisable(code.trim()), onSuccess: async () => { setCode(""); await refresh(); } });
  const [del, setDel] = useState(false), [delPw, setDelPw] = useState("");
  const remove = useMutation({ mutationFn: () => acct.deleteAccount(delPw), onSuccess: async () => { await signOut(); nav("/"); } });
  const mustSetUp = user?.role === "admin" && !user.mfa;
  return (
    <>
      {(mustSetUp || params.get("setup")) && !user?.mfa && <div className="card acct-c callout"><b>Administrators sign in with two steps.</b> Add an authenticator app below to unlock the admin tools.</div>}
      <section className="card acct-c">
        <h2>Two-step sign-in</h2>
        <p className="muted">After your password, enter a 6-digit code from an authenticator app (Google Authenticator, Authy, 1Password…). Even if someone learns your password they cannot sign in.</p>
        {user?.mfa ? (
          <form className="form" onSubmit={(e) => { e.preventDefault(); disable.mutate(); }}>
            <p><span className="chip gain">On</span></p>
            {user.role !== "admin" && <><label>Current code (to switch off)<input inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} maxLength={8} /></label>
              <Status m={disable} /><button className="btn" disabled={disable.isPending || code.length < 6}>Turn off</button></>}
          </form>
        ) : setup ? (
          <form className="form" onSubmit={(e) => { e.preventDefault(); enable.mutate(); }}>
            <ol className="mfa-steps"><li>Open your authenticator app and add an account. On a phone, <a href={setup.uri}>tap here to add it automatically</a>.</li>
              <li>Or type this setup key by hand: <code className="key">{setup.secret.replace(/(.{4})/g, "$1 ").trim()}</code></li>
              <li>Enter the 6-digit code the app shows.</li></ol>
            <label>Code<input inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} maxLength={8} autoFocus required /></label>
            <Status m={enable} />
            <div className="row"><button className="btn primary" disabled={enable.isPending || code.length < 6}>Turn on</button><button type="button" className="btn" onClick={() => setSetup(null)}>Cancel</button></div>
          </form>
        ) : <><Status m={start} /><button className="btn primary" onClick={() => start.mutate()} disabled={start.isPending}>Set up authenticator app</button></>}
      </section>
      <section className="card acct-c">
        <h2>Password</h2>
        <form className="form" onSubmit={(e) => { e.preventDefault(); pw.mutate(); }}>
          <PasswordField label="Current password" value={cur} onChange={setCur} autoComplete="current-password" />
          <PasswordField label="New password" value={nw} onChange={setNw} autoComplete="new-password" hint />
          <Status m={pw} ok="Password changed. Your other devices were signed out." />
          <button className="btn primary" disabled={pw.isPending || !cur || !nw}>Change password</button>
        </form>
      </section>
      <section className="card acct-c">
        <div className="row between"><h2>Where you are signed in</h2>{(sessions.data?.sessions.length || 0) > 1 && <button className="btn" onClick={() => others.mutate()} disabled={others.isPending}>Sign out everywhere else</button>}</div>
        <ul className="sess">{sessions.data?.sessions.map((s) => (
          <li key={s.id}><span className="sess-i"><Icon name={/mobile|android|iphone/i.test(s.agent) ? "phone" : "table"} /></span>
            <span><b>{browser(s.agent)}</b>{s.current && <span className="chip gain" style={{ marginLeft: 8 }}>This device</span>}<small>Active {when(s.lastSeenAt)} · {capFirst(s.ip || "Unknown IP")}</small></span>
            {!s.current && <button className="btn" onClick={() => end.mutate(s.id)}>Sign out</button>}</li>))}</ul>
        {sessions.isError && <div className="formerr">{msg(sessions.error)}</div>}
        {/* task #914: administrators stay signed in until they sign out (the testing period); the server says whether that is on */}
        {user?.role === "admin" && user.staySignedIn && <p className="muted" style={{ marginTop: 10 }}>As an administrator you stay signed in on each device until you sign out, so the authenticator code is asked only when you sign in. If a device is lost, use Sign out everywhere else.</p>}
      </section>
      <section className="card acct-c danger">
        <h2>Delete account</h2>
        <p className="muted">Removes your profile, watchlists, saved screens and preferences. This cannot be undone.</p>
        {!del ? <button className="btn" onClick={() => setDel(true)}>Delete my account…</button> : (
          <form className="form" onSubmit={(e) => { e.preventDefault(); remove.mutate(); }}>
            <PasswordField label="Confirm with your password" value={delPw} onChange={setDelPw} autoComplete="current-password" />
            <Status m={remove} />
            <div className="row"><button className="btn danger" disabled={remove.isPending || !delPw}>Delete forever</button><button type="button" className="btn" onClick={() => setDel(false)}>Keep my account</button></div>
          </form>
        )}
      </section>
    </>
  );
}
const browser = (ua: string) => { const os = /Windows/i.test(ua) ? "Windows" : /Android/i.test(ua) ? "Android" : /iPhone|iPad/i.test(ua) ? "iOS" : /Mac OS/i.test(ua) ? "macOS" : /Linux/i.test(ua) ? "Linux" : "Unknown device"; const b = /Edg\//.test(ua) ? "Edge" : /Chrome\//.test(ua) ? "Chrome" : /Firefox\//.test(ua) ? "Firefox" : /Safari\//.test(ua) ? "Safari" : "Browser"; return `${b} on ${os}`; };

export function Appearance() {
  const p = usePrefs(), withReport = useMyReport();
  const { theme, toggleTheme } = useUI();
  return (
    <>
      <section className="card acct-c">
        <h2>Colour palette</h2>
        <p className="muted">Pick the look you like to read in. It applies across the whole site, and follows you when you sign in elsewhere.</p>
        <div className="pal-grid" role="radiogroup" aria-label="Colour palette">
          {PALETTE_IDS.map((id) => { const s = PALETTES[id]; return (
            <button key={id} role="radio" aria-checked={p.palette === id} className={"pal" + (p.palette === id ? " on" : "")} onClick={() => prefs.set({ palette: id })}>
              <span className="pal-sw" style={{ background: s.swatch[0] }}><i style={{ background: s.swatch[1] }} /><i style={{ background: s.swatch[2] }} /></span>
              <b>{s.label}</b><small>{s.blurb}</small>{p.palette === id && <span className="pal-ck"><Icon name="check" /></span>}
            </button>); })}
        </div>
      </section>
      <section className="card acct-c">
        <h2>Light or dark</h2>
        <div className="seg" role="group" aria-label="Theme">
          {(["light", "dark"] as const).map((t) => <button key={t} aria-pressed={theme === t} onClick={() => theme !== t && toggleTheme()}>{t === "light" ? "Light" : "Dark"}</button>)}
        </div>
        <h2 style={{ marginTop: 22 }}>Density</h2>
        <div className="seg" role="group" aria-label="Density">
          {(["comfortable", "compact"] as const).map((d) => <button key={d} aria-pressed={p.density === d} onClick={() => prefs.set({ density: d })}>{d === "comfortable" ? "Comfortable" : "Compact"}</button>)}
        </div>
        <h2 style={{ marginTop: 22 }}>Price alerts</h2>
        <label className="sw"><input type="checkbox" checked={p.alerts} onChange={(e) => prefs.set({ alerts: e.target.checked })} /><span aria-hidden="true" /><b>Tell me when a watchlist stock crosses its target price</b></label>
        <p className="muted" style={{ marginTop: 6 }}>Set a target on any stock in your <Link to="/watchlist">watchlist</Link> ({plansFromText(PLAN_FOR_WATCHLIST)}). You get one notification (the bell) when the price crosses it, at most once a day per stock.</p>
        <label className="sw" style={{ marginTop: 14 }}><input type="checkbox" checked={p.screenAlerts} onChange={(e) => prefs.set({ screenAlerts: e.target.checked })} /><span aria-hidden="true" /><b>Tell me when a company newly matches one of my saved screens</b></label>
        <label className="sw" style={{ marginTop: 14 }}><input type="checkbox" checked={p.profitGap} onChange={(e) => prefs.set({ profitGap: e.target.checked })} /><span aria-hidden="true" /><b>Tell me when a watchlist company's revenue and profit move 15 or more points apart ({plansFromText(PLAN_FOR_WATCHLIST)})</b></label>
        <p className="muted" style={{ marginTop: 6 }}>Checked after each day's data. One pop-up and bell notification per company and quarter, when its latest quarter's sales growth and profit growth, each against the same quarter last year, differ by 15 percentage points or more.</p>
        <label className="sw" style={{ marginTop: 14 }}><input type="checkbox" checked={p.rotationCorner} onChange={(e) => prefs.set({ rotationCorner: e.target.checked })} /><span aria-hidden="true" /><b>Tell me when the industry of a watchlist stock moves to another corner on Sector Rotation ({plansFromText("gold")})</b></label>
        <label className="sw" style={{ marginTop: 14 }}><input type="checkbox" checked={p.rotationRank} onChange={(e) => prefs.set({ rotationRank: e.target.checked })} /><span aria-hidden="true" /><b>Tell me when the industry of a watchlist stock climbs or falls 5 or more places in 4 weeks ({plansFromText("gold")})</b></label>
        <p className="muted" style={{ marginTop: 6 }}>Sent once, after a week's last session, so a corner change is the confirmed one. It describes how the industry's returns compare with the average industry; it is information, not advice.</p>
        {withReport && <><label className="sw" style={{ marginTop: 14 }}><input type="checkbox" checked={p.reportNotice} onChange={(e) => prefs.set({ reportNotice: e.target.checked })} /><span aria-hidden="true" /><b>Monthly report</b></label>
        <p className="muted" style={{ marginTop: 6 }}>One bell notification a month, when the month-end copy of <Link to={MY_REPORT_PATH}>My investments report</Link> is ready.</p></>}
        <p className="muted" style={{ marginTop: 16 }}>Choose which widgets your dashboard shows, and in what order, from the <Link to="/dashboard?edit=1">dashboard</Link>.</p>
        <button className="btn" onClick={() => prefs.reset()}>Reset to the FinLit default</button>
      </section>
      {!DEMO && <WorldAlertsCard />}
    </>
  );
}

/** Task #648 (Global Desk Part 19): the Global Desk alert and digest choices, shown only while the desk and its alerts are open to this reader. */
function WorldAlertsCard() {
  const status = useWorldStatus();
  if (!status.data?.desk || !status.data.flags?.alerts) return null;
  return (
    <section className="card acct-c" aria-labelledby="acct-wfa-h">
      <h2 id="acct-wfa-h">Global Desk alerts and digest</h2>
      <p className="muted">Alerts when a market-moving world story reaches your saved feeds, holdings or watchlists, and the daily or weekly exposure digest. Your saved feeds and every alert are on <Link to="/world/alerts">Global Desk alerts</Link>.</p>
      <WorldAlertPrefs compact />
    </section>
  );
}

function PlanTab() {
  // Task #410: the plans on sale and their prices, from the landing page's plan data (lib/planOffer); what each includes is on /plans.
  const { planKey, limits, refresh } = useAuth();
  const [params] = useSearchParams();
  const want = wantedPlan(params.get("want"));
  const [note, setNote] = useState("");
  const req = useMutation({ mutationFn: (p: PlanKey) => acct.requestPlan(p, note.trim() || undefined), onSuccess: () => refresh() });
  const offers = planOffers();
  return (
    <section className="card acct-c">
      <h2>Your plan: {planName(planKey)}</h2>
      {!isOffered(planKey) && <p role="note"><b>{planName(planKey)} is no longer offered.</b> Your account keeps it, with everything it opens today.</p>}{/* task #959 */}
      <p className="muted">Payments are not live yet: ask for a plan below and the FinLit team switches it on for your account and confirms by email. {SHOW_PRICES ? "Prices are yearly, before GST" : "Paid plans are launching soon; their prices are announced when they launch"}{/* task #553: the site's one price switch */}; <Link to="/plans">see what each plan includes</Link>.</p>
      <ul className="lim"><li>Watchlists <b>{watchlistsShown(planKey, limits).lists}</b></li><li>Stocks across your watchlists <b>{watchlistsShown(planKey, limits).stocks}</b></li><li>Saved screens <b>{limits.screens}</b></li><li>Companies to compare <b>{limits.compare}</b></li>{aiQuestionsShown(planKey) !== null && <li>FinLit AI questions a month <b>{aiQuestionsShown(planKey)}</b></li>}</ul>
      {/* task #660 (27 Dec 2026, B2): a lock's "Tell me when Gold opens" lands here; this is the press that asks for it */}
      {want && !SHOW_PRICES && planKey !== want && !planIncludes(planKey, want) && <p role="note"><b>To hear when {planName(want)} opens, press “Ask for {planName(want)}” below.</b> We email you once it is switched on for your account.</p>}
      <div className="pgrid2">
        {offers.map((o) => (
          <div key={o.key} className={"plan2" + (planKey === o.key ? " cur" : "") + (want === o.key ? " want" : "")}>
            <b>{o.name}</b>
            <p className="muted" style={{ margin: "4px 0 10px" }}>{offerPriceText(o)}</p>
            {planKey === o.key ? <span className="chip gold">Your plan</span>
              : o.key !== "free" && !planIncludes(planKey, o.key) ? <button className="btn" disabled={req.isPending || (req.isSuccess && req.variables === o.key)} onClick={() => req.mutate(o.key)}>{req.isSuccess && req.variables === o.key ? "Requested" : `Ask for ${o.name}`}</button>
              : o.key !== "free" ? <span className="muted" style={{ fontSize: "var(--fs-13)" }}>Included in your plan</span> : null}
          </div>))}
      </div>
      <label className="form" style={{ display: "block", marginTop: 14 }}><span className="muted" style={{ fontSize: "var(--fs-13)" }}>Anything we should know? (optional)</span><textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} rows={2} style={{ width: "100%" }} /></label>
      <Status m={req} ok="Request sent. We will confirm by email once your plan is switched on." />
    </section>
  );
}

/** Task #410: the plan a "?want=" link asks for. Old links name a tier or a gate ("silver", "gold", "platinum", "equity", "mfetf"): each reads as the
 *  smallest plan on offer that opens it (task #959: "equity" and "combined" read as Gold). Exported for tests. */
export function wantedPlan(want: string | null): PlanKey | null {
  const w = String(want ?? "").toLowerCase();
  return w === "silver" || w === "gold" || w === "equity" || w === "combined" ? "gold" : w === "platinum" ? "platinum" : w === "mfetf" ? "mfetf" : null;
}
