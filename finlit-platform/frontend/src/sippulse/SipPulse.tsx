// SIP Pulse (/sip-pulse, task #550): where India's mutual fund money went last month and how every group of sector and theme funds has done, built to
// the team's design pack FinLit-SIP-Pulse (6 Dec 2026). One answer from /api/mf/sip-pulse (backend/finlit/sip_pulse.py: AMFI's monthly category
// report and FinLit's fund data, nothing typed in by hand); the body is drawn by ./engine.js, the pack's own SVG code. Free, like Fund industry
// trends: every figure is public AMFI data. Information only, never advice.
import { useEffect, useRef } from "react";
import { useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { PageHeader } from "../components/PageHeader";
import { InlineLoading } from "../components/LogoLoader";
import { apiGet, type ApiError } from "../lib/api";
import { DEMO } from "../lib/demo";
import { useDocTitle } from "../lib/title";
import { mountSipPulse, type SipPulseData } from "./engine.js";
import { sipFigures } from "../lib/headFigures";
import "../styles/fold660.css";
import "./sippulse.css";
import "../styles/mfaudit624b.css";   // task #624 (MF-35): the loading box

export const SIP_PULSE_LEAD = "Last month's mutual fund flows in India, by fund type and sector funds (AMFI).";   // two lines on a phone (task #631)
export const SIP_PULSE_NOTE = "Describes how money moved and how fund groups have done; not a recommendation. Information only, not investment advice.";
const DEMO_EMPTY: SipPulseData = {
  status: "empty", flows: { status: "empty", reason: "This demo preview has no AMFI figures loaded; the live site shows AMFI's monthly category report." },
  sectors: { status: "empty", reason: "This demo preview has no fund data loaded." }, disclaimer: "For learning only, not investment advice.",
  links: { sectorPulse: "/sectors", rotation: "/sectors/rotation" },
};

export const useSipPulse = () =>
  useQuery<SipPulseData, ApiError>({
    queryKey: ["mf", "sip-pulse"], queryFn: () => (DEMO ? Promise.resolve(DEMO_EMPTY) : apiGet<SipPulseData>("/api/mf/sip-pulse")), staleTime: 600_000,
    retry: (n, e) => e.status >= 500 && n < 2,
  });

export function SipPulsePage() {
  useDocTitle("SIP Pulse", "Where India's mutual fund money went last month: equity fund inflow, folios, which categories gained or lost buyers, and how every sector fund group has done. From AMFI data. Information only.");
  const q = useSipPulse();
  const d = q.data;
  return (
    <>
      <PageHeader wrap plan="free" title="SIP Pulse" art="chart" links={["/funds", "/funds/screener", "/etfs", "/sip-calculator"]} description={SIP_PULSE_LEAD} meta={SIP_PULSE_NOTE} figures={sipFigures(q)} />
      <div className="wrap">
        {q.isError && !d ? (
          <div className="state card" role="alert"><h2>SIP Pulse is unavailable right now</h2><p>The figures could not be fetched. Please try again in a moment.</p>
            <button className="btn" onClick={() => q.refetch()}>Try again</button></div>
        ) : !d ? (
          // task #624 (the Mutual funds QA audit, MF-35): the first box says what is loading, with the site's loader (the boxes were blank for the 5-10 s
          // AMFI's figures take; the site keeps skeletons still, so a box alone looked empty)
          <div aria-busy="true" aria-label="Loading SIP Pulse"><div className="skeleton spl-wait" style={{ height: 120, borderRadius: "var(--r-ctl)" }}><InlineLoading>Loading SIP data…</InlineLoading></div><div className="skeleton" style={{ height: 420, borderRadius: "var(--r-ctl)", marginTop: 16 }} /></div>
        ) : <Body d={d} />}
      </div>
    </>
  );
}

function Body({ d }: { d: SipPulseData }) {
  const host = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  const navRef = useRef(nav);
  useEffect(() => { navRef.current = nav; }, [nav]);
  useEffect(() => {
    if (!host.current) return;
    const page = mountSipPulse(host.current, d, { navigate: (to) => navRef.current(to) });
    return () => page.destroy();
  }, [d]);
  return <div ref={host} className="spl" data-testid="sip-pulse" />;
}
