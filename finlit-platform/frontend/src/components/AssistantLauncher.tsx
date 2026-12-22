// Ask FinLit AI without it in the first download: the panel and its question bank (about 65 KB) load the first time a visitor opens it, or earlier when
// the browser is idle. The panel drew nothing while closed, so nothing on the page changes; the first opening event, which fires before the panel is
// loaded and listening, opens it as soon as it arrives.
import { Suspense, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { lazyPage } from "../lib/resilience";
import { preloadWhenIdle } from "../lib/idle";
import { OPEN_AI, openAiWith } from "./assistantEvents";

const load = () => import("./Assistant").then((m) => ({ default: m.Assistant }));
const Assistant = lazyPage(load);

export function AssistantLauncher({ sector }: { sector?: string | null } = {}) {
  const [asked, setAsked] = useState(false);
  useEffect(() => {
    if (asked) return;
    const o = () => setAsked(true);
    addEventListener(OPEN_AI, o);
    return () => removeEventListener(OPEN_AI, o);
  }, [asked]);
  useEffect(() => preloadWhenIdle(load), []);
  // task #876: /ai (and /?ask=1, where the server sends it) opens the panel as the header's "Ask FinLit AI" button does, signed in or not; a q= question
  // is asked once it is open. The two parameters leave the address, so a reload or a shared link does not open it again.
  const loc = useLocation(), nav = useNavigate();
  useEffect(() => {
    const sp = new URLSearchParams(loc.search);
    if (sp.get("ask") !== "1") return;
    const q = sp.get("q") || undefined;
    sp.delete("ask"); sp.delete("q");
    const rest = sp.toString();
    nav({ pathname: loc.pathname, search: rest ? `?${rest}` : "", hash: loc.hash }, { replace: true });
    openAiWith(q);
  }, [loc.search, loc.pathname, loc.hash, nav]);
  if (!asked) return null;
  return <Suspense fallback={null}><Assistant sector={sector} startOpen /></Suspense>;
}
