import { useState } from "react";
import { PasswordField } from "./PasswordField";
export { PasswordField };   // kept for older imports
import { Link, Navigate, useNavigate, useSearchParams } from "react-router";
import { useMutation } from "@tanstack/react-query";
import { ApiError } from "../lib/api";
import { isMobile, resendVerification, signIn, signUp } from "../lib/account";
import { useAuth } from "../lib/auth";
import { safeNext } from "../lib/safe";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { DEMO } from "../lib/demo";
import { planAddsLine } from "../lib/mobileNav";

/** Task #660 (37-g2): the checks a field gets when the member leaves it (the same rules the form checks on submit). */
export const EMAIL_OK = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e.trim());
export const FIELD_MSG = { mobile: "Enter a valid 10-digit Indian mobile number.", email: "Enter an email address like you@example.com." } as const;
/** Task #660 (37-g4): what the Portfolio tab shows, for a signed-out visitor who tapped it. Describes; never advises. */
export const PORTFOLIO_PREVIEW = ["Your stocks today: prices, the day's move and your alerts", "Scores and labels of the companies you follow", "Results and filings of what you own and watch, in one place"];

export function Login() {
  const [params, setParams] = useSearchParams();
  const mode = params.get("mode") === "signup" ? "signup" : "signin";
  // task #660 (37-g3): the tab title follows the tab (it read "Sign in" on Create account)
  useDocTitle(mode === "signup" ? "Create account" : "Sign in", "Sign in to your FinLit account or create one free: alerts, saved screens and your own dashboard.");
  const forPortfolio = params.get("for") === "portfolio";
  const [bad, setBad] = useState<{ mobile?: boolean; email?: boolean }>({});
  const next = safeNext(params.get("next"));
  const nav = useNavigate();
  const { refresh, user } = useAuth();
  const [email, setEmail] = useState(""), [password, setPassword] = useState(""), [name, setName] = useState(""), [mobile, setMobile] = useState(""), [code, setCode] = useState("");
  const [terms, setTerms] = useState(false);
  const [needCode, setNeedCode] = useState(false);
  const [unverified, setUnverified] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [offerReset, setOfferReset] = useState(false);   // after a pause for wrong passwords, or with 1-2 tries left: point to Forgot password
  const [sent, setSent] = useState<string | null>(null);
  const [created, setCreated] = useState(false);  // account was confirmed at sign-up (test deployments without email)

  const explain = (e: unknown): string => {
    if (e instanceof ApiError) {
      if (e.body.status === "too_many_wrong" && e.body.detail) return e.body.detail;
      if (e.status === 429) return e.body.retryAfter ? `Too many attempts. Please wait ${Math.ceil(e.body.retryAfter / 60)} min and try again.` : "Too many attempts. Please wait and try again.";
      return e.body.detail || "Something went wrong. Please try again.";
    }
    return "We could not reach FinLit. Check your connection and try again.";
  };
  const login = useMutation({
    mutationFn: () => signIn({ email: email.trim(), password, code: needCode ? code.trim() : undefined }),
    onSuccess: async (r) => { await refresh(); nav(r.mfaSetupRequired ? "/account/security?setup=1" : r.user.role === "admin" && !params.get("next") ? "/console" : next, { replace: true }); },
    onError: (e) => {
      setUnverified(false);
      const left = e instanceof ApiError ? (e.body as { triesLeft?: number }).triesLeft : undefined;
      setOfferReset(e instanceof ApiError && (e.body.status === "too_many_wrong" || (typeof left === "number" && left <= 2)));
      if (e instanceof ApiError && e.body.status === "mfa_required") { setNeedCode(true); setErr(null); return; }
      if (e instanceof ApiError && e.body.status === "email_not_verified") setUnverified(true);
      setErr(explain(e));
    },
  });
  const register = useMutation({
    mutationFn: () => signUp({ email: email.trim(), password, name: name.trim() || undefined, mobile: mobile.trim(), accept_terms: terms }),
    onSuccess: (r) => { setCreated((r as { status?: string } | undefined)?.status === "created"); setSent(email.trim()); },
    onError: (e) => setErr(explain(e)),
  });
  const resend = useMutation({ mutationFn: () => resendVerification(email.trim()), onSuccess: () => { setErr(null); setUnverified(false); setSent(email.trim()); } });
  const submit = (e: React.FormEvent) => {
    e.preventDefault(); setErr(null); setOfferReset(false);
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.trim())) return setErr("Enter a valid email address.");
    if (mode === "signup" && !isMobile(mobile)) return setErr("Enter a valid 10-digit Indian mobile number.");
    if (mode === "signup") { if (!terms) return setErr("Please accept the Terms and Privacy Notice to continue."); register.mutate(); } else login.mutate();
  };
  const setMode = (m: "signin" | "signup") => { setErr(null); setNeedCode(false); setUnverified(false); const p = new URLSearchParams(params); if (m === "signup") p.set("mode", "signup"); else p.delete("mode"); setParams(p, { replace: true }); };
  const busy = login.isPending || register.isPending;

  if (DEMO) return <Navigate to="/dashboard" replace />;
  if (user && !sent && forPortfolio) return <Navigate to={next} replace />;   // task #660 (37-g4): signed in already, Portfolio opens at once
  if (user && !sent) return <div className="login"><div className="wrap state"><h1 className="ui-title">You are signed in</h1><p className="muted">{user.email}</p><Link className="btn primary" to={next}>Continue</Link></div></div>;

  return (
    <div className="login">
      <div className="aurora" style={{ opacity: 0.8 }} />
      <div className="wrap login-in">
        <div className="login-l">
          <div className="eyebrow" style={{ marginBottom: 14 }}>Members' area</div>
          <h1 className="ui-title ui-title--marketing">Your research<br /><em>Your way</em></h1>   {/* task #526: two lines, Y capital, no comma or full stop */}
          {forPortfolio ? (
            <div className="login-pv" aria-labelledby="login-pv-h">
              <p className="login-pv-h" id="login-pv-h"><b>Portfolio</b> is your own page, kept in your account. Sign in or create a free account to open it. It shows:</p>
              <ul>{PORTFOLIO_PREVIEW.map((x) => <li key={x}><Icon name="check" />{x}</li>)}</ul>
            </div>
          ) : <p className="lede-xl">A free account saves what you follow and keeps your plan, your colours and your dashboard exactly as you left them, on any device.</p>}
          <ul className="trustl">
            <li><span className="fi"><Icon name="wallet" /></span><div><b>Alerts and screens that follow you</b><span>Your alerts, saved screens and settings are kept in your account, not just this browser. {planAddsLine()}</span></div></li>
            <li><span className="fi"><Icon name="quality" /></span><div><b>Your own dashboard</b><span>Choose the widgets and the colour palette. Change them any time.</span></div></li>
            <li><span className="fi"><Icon name="users" /></span><div><b>Protected sign-in</b><span>Strong password storage, sign-out of every device, and optional authenticator-app codes.</span></div></li>
          </ul>
        </div>
        <div className="card login-card">
          {sent ? (
            <div className="done"><div className="done-ic"><Icon name="check" /></div>
              {created ? (<>
                <h3 style={{ font: "400 24px var(--serif)" }}>Your account is ready</h3>
                <p className="muted">{sent} is confirmed. Sign in with the password you just chose.</p>
                <button className="btn primary" onClick={() => { setSent(null); setCreated(false); setPassword(""); setMode("signin"); }}>Sign in</button></>) : (<>
                <h3 style={{ font: "400 24px var(--serif)" }}>Check your email</h3>
                <p className="muted">If {sent} can be used, we have sent a link to confirm it. It works once and expires in 24 hours.</p>
                <button className="btn" onClick={() => { setSent(null); setMode("signin"); }}>Back to sign in</button></>)}</div>
          ) : (
            <form className="form" onSubmit={submit} noValidate>
              <div className="seg authseg" role="tablist" aria-label="Account">
                <button type="button" role="tab" aria-selected={mode === "signin"} onClick={() => setMode("signin")}>Sign in</button>
                <button type="button" role="tab" aria-selected={mode === "signup"} onClick={() => setMode("signup")}>Create account</button>
              </div>
              <h2 style={{ font: "400 28px var(--serif)", margin: "16px 0 6px" }}>{mode === "signup" ? "Create your free account" : needCode ? "Two-step check" : "Welcome back"}</h2>
              <p className="muted" style={{ margin: "0 0 18px" }}>{mode === "signup" ? "Free forever on the Free plan. No card needed." : needCode ? "Enter the 6-digit code from your authenticator app." : "Sign in to open your alerts, dashboard and plan."}</p>
              {mode === "signup" && <label>Name <span className="faint">(optional)</span><input autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} /></label>}
              {mode === "signup" && <label>Mobile number<input type="tel" inputMode="tel" autoComplete="tel" required placeholder="98765 43210" value={mobile}
                onChange={(e) => { setMobile(e.target.value); if (bad.mobile && isMobile(e.target.value)) setBad((b) => ({ ...b, mobile: false })); }}
                onBlur={() => setBad((b) => ({ ...b, mobile: !!mobile.trim() && !isMobile(mobile) }))} aria-invalid={bad.mobile || undefined} aria-describedby={bad.mobile ? "lg-mob-err" : undefined} maxLength={16} />
                {bad.mobile && <small className="login-err" id="lg-mob-err" role="alert">{FIELD_MSG.mobile}</small>}</label>}
              {!needCode && <>
                <label>Email address<input type="email" autoComplete="email" value={email} placeholder="you@example.com" required
                  onChange={(e) => { setEmail(e.target.value); if (bad.email && EMAIL_OK(e.target.value)) setBad((b) => ({ ...b, email: false })); }}
                  onBlur={() => setBad((b) => ({ ...b, email: mode === "signup" && !!email.trim() && !EMAIL_OK(email) }))} aria-invalid={bad.email || undefined} aria-describedby={bad.email ? "lg-mail-err" : undefined} />
                  {bad.email && <small className="login-err" id="lg-mail-err" role="alert">{FIELD_MSG.email}</small>}</label>
                <PasswordField value={password} onChange={setPassword} autoComplete={mode === "signup" ? "new-password" : "current-password"} hint={mode === "signup"} />
              </>}
              {needCode && <label>Authenticator code<input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]*" maxLength={8} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} autoFocus required /></label>}
              {mode === "signup" && <label className="chk"><input type="checkbox" checked={terms} onChange={(e) => setTerms(e.target.checked)} /><span>I agree to the <Link to="/legal/terms" target="_blank">Terms</Link> and <Link to="/legal/privacy" target="_blank">Privacy Notice</Link>. FinLit research is information, not investment advice.</span></label>}
              {err && <div className="formerr" role="alert">{err}{unverified && <> <button type="button" className="linkbtn" onClick={() => resend.mutate()} disabled={resend.isPending}>Send the link again</button></>}{offerReset && mode === "signin" && <> <Link to={`/forgot-password${email.trim() ? `?email=${encodeURIComponent(email.trim())}` : ""}`}>Reset your password</Link></>}</div>}
              <div className="auth-submit"><button className="btn primary lg" style={{ width: "100%" }} disabled={busy}>{busy ? "One moment…" : mode === "signup" ? "Create account" : needCode ? "Verify and sign in" : "Sign in"}</button></div>
              {mode === "signin" && !needCode && <p className="auth-alt"><Link to={`/forgot-password${email.trim() ? `?email=${encodeURIComponent(email.trim())}` : ""}`}>Forgot your password?</Link></p>}
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
