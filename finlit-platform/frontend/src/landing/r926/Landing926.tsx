// Task #926: the redesigned landing page, its Compare page and its plans view (the team's developer pack of 23 Dec 2026). The markup, styles and
// comparison articles are generated from the pack (scripts/port-landing-926.mjs); this puts the page on the screen, gives it the site's own figures,
// starts what moves (behaviour.js) and the parts on live data (../golive.js), and shows the view the address asks for.
// A file of its own (pages/Home.tsx loads it): its 95 KB would otherwise come with every page. <html> has the class "lp926" only while it is open.
import { useEffect, useInsertionEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useLocation } from "react-router";
import type { GoLiveOptions } from "../golive";
import { MEDIA_V } from "../mediaVersion";
import { sendContact } from "../../lib/siteApi";
import { useDocTitle } from "../../lib/title";
import { initLanding926, type Article } from "./behaviour";
import { withFigures } from "./figures";
import { siteLink, viewOf } from "./views";
import { moveHome, placeOnHome, sentHome } from "./homePage";
import PAGE from "./page.html?raw";
import CONTACT from "./contact.html?raw";
import ARTICLES from "./articles.json?raw";
import "./landing.css";
import "./views.css";

const ABOUT = "Explore statistical scoring models, customizable analytical tools, comprehensive company reports, sector insights and much more for every listed Indian company, all in one platform. Information only, not investment advice.";
const TITLES = {
  home: "Research deeper, invest with clarity",
  pricing: "Plans and pricing",
  cmp: "Compare FinLit",
} as const;

export function landingHtml(tour: { src: string; poster: string }): string {
  return withFigures(PAGE, { TOUR_SRC: tour.src, TOUR_POSTER: tour.poster, V: MEDIA_V });
}

/** The page itself, without what moves. `member`: a signed-in member's first name ("" when the account has none); null for a visitor. */
export function LandingMarkup({ tour, member = null }: { tour: { src: string; poster: string }; member?: string | null }) {
  const page = useRef<HTMLDivElement>(null);
  // drawn once: what the page's scripts add stays in place when React draws again
  // task #666: a visitor's home page is on screen before the app: its own elements move in here, before anything is painted, and are never drawn again
  const [sent] = useState(sentHome), [at] = useState(() => placeOnHome(sent));
  const [html] = useState(() => (sent ? null : { __html: landingHtml(tour) }));
  const inner = useMemo(() => (html ? <div className="hh" data-text-asis="" ref={page} dangerouslySetInnerHTML={html} /> : <div className="hh" data-text-asis="" ref={page} />), [html]);
  useLayoutEffect(() => { if (sent && at && page.current && !page.current.firstChild) moveHome(sent, page.current, at); }, [sent, at]);

  // a member's start button and first door (task #542 item 15; the owner, 25 Nov 2026)
  useLayoutEffect(() => {
    const a = page.current?.querySelector<HTMLAnchorElement>("[data-start]"), doors = page.current?.querySelector(".ma-doors");
    if (!a || !doors) return;
    a.href = member === null ? "/login?mode=signup" : "/dashboard";
    a.firstElementChild!.textContent = member === null ? "Start free" : "Go to dashboard";
    if (member === null) return;
    const others = [...page.current!.querySelectorAll<HTMLAnchorElement>('a[href="/login?mode=signup"]')];   // "Build my research setup"
    for (const o of others) o.href = "/dashboard";
    const d = document.createElement("a");
    d.className = "ma-door ma-door--me";
    d.href = "/dashboard";
    d.innerHTML = '<span class="ma-door-t"><b>Continue to your dashboard</b><small></small></span>';
    d.querySelector("small")!.textContent = `${member ? `Welcome back, ${member}` : "Welcome back"}: your stocks, alerts and portfolio`;
    doors.prepend(d);
    return () => { d.remove(); for (const o of others) o.href = "/login?mode=signup"; };
  }, [member]);

  return inner;
}

export default function Landing926({ tour, live, member }: { tour: { src: string; poster: string }; live: GoLiveOptions; /** a signed-in member's first name ("" when the account has none); null for a visitor */ member: string | null }) {
  const parts = useRef<ReturnType<typeof initLanding926> | null>(null);
  const { hash, key } = useLocation();
  const { view, id } = viewOf(hash);
  useDocTitle(TITLES[view], ABOUT);
  // The first page of a visit keeps the title the server sent for "/" (lib/title.ts), and the Compare page and the plans view are at "/" too: they show their own.
  useEffect(() => { if (view !== "home") document.title = `${TITLES[view]} · FinLit`; }, [view]);

  useInsertionEffect(() => { const r = document.documentElement; r.classList.add("lp926"); return () => r.classList.remove("lp926", "fx-vp", "fx-vc"); }, []);
  useLayoutEffect(() => {
    const r = document.documentElement;
    r.classList.toggle("fx-vp", view === "pricing");
    r.classList.toggle("fx-vc", view === "cmp");
  }, [view]);

  useEffect(() => {
    const p = initLanding926({ articles: JSON.parse(withFigures(ARTICLES)) as Record<string, Article>, contactHtml: CONTACT, sendContact });
    parts.current = p;
    return () => { parts.current = null; p.stop(); };
  }, []);

  const running = useRef(false);   // golive.js is running and opens the page's links itself; until then this does (task #666)
  const { navigate } = live;
  useLayoutEffect(() => {
    const open = (e: MouseEvent) => {
      const to = running.current ? null : siteLink(e);
      if (to) { e.preventDefault(); navigate(to); }
    };
    document.addEventListener("click", open);
    return () => document.removeEventListener("click", open);
  }, [navigate]);

  // S6 (task #666): the parts on live data (golive.js) are fetched after the first view and run once the page has loaded and drawn two more frames, so
  // the tour's poster is on screen before that work starts.
  useEffect(() => {
    let stop: (() => void) | undefined, gone = false, frame = 0, cancelWait = () => {};
    const code = import("../golive");
    const drawn = new Promise<void>((done) => {
      const frames = () => { frame = requestAnimationFrame(() => { frame = requestAnimationFrame(() => done()); }); };
      if (document.readyState === "complete") frames(); else window.addEventListener("load", frames, { once: true });
      cancelWait = () => window.removeEventListener("load", frames);
    });
    void Promise.all([code, drawn]).then(([{ initGoLive }]) => { if (gone) return; stop = initGoLive(live); running.current = true; place(false); early(); });
    return () => { gone = true; running.current = false; cancelWait(); cancelAnimationFrame(frame); stop?.(); };
  }, [live]);   // eslint-disable-line react-hooks/exhaustive-deps -- place() reads the address of the moment it runs

  // task #666: a company typed in the search box before the box worked is looked up as soon as it does
  const early = () => { const box = document.getElementById("lp-co-in"); if (box instanceof HTMLInputElement && box.value) box.dispatchEvent(new Event("input", { bubbles: true })); };

  // each view opens at its top, or at the part the address names; again once the plan table is drawn (it changes the height above #business)
  const at = useRef(id);
  at.current = id;
  const moved = useRef(false);
  function place(first: boolean) {
    const el = at.current ? document.getElementById(at.current) : null;
    if (!el || (!first && moved.current)) return;
    window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - (document.querySelector<HTMLElement>("header.top")?.offsetHeight ?? 64) - 8 });
  }
  useEffect(() => {
    parts.current?.show(id);
    if (id) place(true); else if (hash) window.scrollTo({ top: 0 });
    moved.current = false;
    const mine = () => { moved.current = true; };   // the reader moved the page: it is theirs from then on
    window.addEventListener("wheel", mine, { passive: true });
    window.addEventListener("touchmove", mine, { passive: true });
    window.addEventListener("keydown", mine);
    return () => { window.removeEventListener("wheel", mine); window.removeEventListener("touchmove", mine); window.removeEventListener("keydown", mine); };
  }, [hash, key]);   // eslint-disable-line react-hooks/exhaustive-deps -- `key`: the same link again goes there again

  return <LandingMarkup tour={tour} member={member} />;
}
