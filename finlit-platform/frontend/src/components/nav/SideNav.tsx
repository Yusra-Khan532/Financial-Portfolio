// The side menu (861px and wider), docked to the left edge under the header: open (328px, 300px on a laptop: a filter, the pinned pages, every section and its pages) or folded
// (84px: an icon and a word per section, each opening its pages beside it on hover or click). It is the whole menu: while it is on screen the header leaves
// its own menus out (components/header/SiteHeader), so a reader sees one menu, with the same names in the same order as the top one (lib/navMenu).
// Open stays open from page to page on windows 1280px and wider; below that it floats over the page and closes after a pick, Esc or a click outside.
// MenuDrawer is the same list for the header's menu button, on windows too narrow for the top menu's words.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router";
import { DASHBOARD } from "../../lib/nav";
import {
  BLOCKS, PAGES, RAIL, TIMING, WIDE_Q, currentPage, findPages, isSectionOpen, placeFlyout, railLabel, readAllPages, readOpenSections, sectionById, sectionOf, writeAllPages, writeOpenSections,
} from "../../lib/navMenu";
import { useMenuIntent } from "./useMenuIntent";
import { BAR_H, useBarDown } from "./useBarDown";
import { closeTip, reducedMotion, tipOpen, useCloseOnSearch, useMoreBelow, useNavPosition } from "./parts";
import { Row, usePins } from "./Row";
import { PageIcon, SectionPic } from "./pageIcons";
import { Icon } from "../../lib/icons";

const mq = (q: string, d: boolean) => (typeof matchMedia === "undefined" ? d : matchMedia(q).matches);
function useMedia(q: string, d: boolean) {
  const [v, setV] = useState(() => mq(q, d));
  useEffect(() => {
    if (typeof matchMedia === "undefined") return;
    const m = matchMedia(q), f = () => setV(m.matches);
    m.addEventListener?.("change", f); return () => m.removeEventListener?.("change", f);
  }, [q]);
  return v;
}

/** Task #630 (point 8): a flyout closes 150 ms after the pointer leaves it or its item, even when it was clicked open, and on a click anywhere outside it.
 *  The keyboard still opens it with Enter, Space or an arrow and closes it with Esc. */
export const SIDE_TIMING = { ...TIMING, close: 150 };

/** Task #630 (point 8): the flyout goes into the app's own layer (#root), one step under the page's (i) explanations. */
const flyLayer = () => document.getElementById("root") ?? document.body;

/** Beside the folded menu: the section's name and its pages, flush with the menu's edge, placed by the item's real position (the menu can scroll). */
/** A visitor's My portfolio: why these pages ask for an account, before the sign-in page does. */
const NeedsAccount = ({ onPick }: { onPick?: () => void }) => <p className="nv-need"><Link to="/login?mode=signup" onClick={onPick}>Start free</Link> to use these pages.</p>;

function Flyout({ id, anchor, current, counts, onEnter, onLeave, onPick }: { id: string; anchor: HTMLElement | null; current: string | null; counts: Record<string, number>; onEnter: () => void; onLeave: () => void; onPick: () => void }) {
  const s = sectionById(id)!;
  const box = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  useBarDown([box], [anchor, id]);   // before it is measured: its own height depends on it
  useLayoutEffect(() => {
    if (!anchor || !box.current) return;
    const r = anchor.getBoundingClientRect(), panel = anchor.closest<HTMLElement>(".nv-panel")?.getBoundingClientRect();
    setPos(placeFlyout({ top: r.top, right: panel?.right ?? r.right }, box.current.offsetHeight, innerHeight, { top: Math.max(BAR_H, panel?.top ?? 0) }));
  }, [anchor, id]);
  const { member } = useNavPosition();
  const hid = "nv-fly-h-" + id;
  return createPortal(
    <div ref={box} className="nv-fly nv-in" role="group" aria-labelledby={hid} data-section={id} style={pos ?? { visibility: "hidden" }}
      onPointerEnter={onEnter} onPointerLeave={(e) => { if (e.pointerType === "mouse") onLeave(); }}>
      <p className="nv-h" id={hid}>{s.title}</p>
      {s.pages.map((p) => <Row key={p.to} it={p} big current={current === p.to} count={counts[p.to]} onPick={onPick} />)}
      {id === "mine" && !member && <NeedsAccount onPick={onPick} />}
    </div>, flyLayer());
}

/** The open menu's list: the filter, the pinned pages, the Dashboard, and every section with its pages under it. */
function MenuList({ counts, onPick, focusFind, trailing, foot }: { counts: Record<string, number>; onPick?: () => void; focusFind?: boolean; trailing?: React.ReactNode; foot?: React.ReactNode }) {
  const { pathname } = useLocation();
  const here = sectionOf(pathname), page = currentPage(pathname);
  const { pins, member } = usePins();
  const [q, setQ] = useState("");
  const find = useRef<HTMLInputElement>(null);
  // the sections opened by hand stay open for this visit; the current page's own section opens by itself
  const [userOpen, setUserOpen] = useState<string[]>(() => readOpenSections());
  const [closedHere, setClosedHere] = useState<string | null>(null);
  useEffect(() => { setClosedHere(null); setQ(""); }, [pathname]);
  useEffect(() => { if (focusFind) find.current?.focus({ preventScroll: true }); }, [focusFind]);
  const toggle = (id: string) => {
    const open = isSectionOpen(id, userOpen, here, closedHere);
    const next = open ? userOpen.filter((x) => x !== id) : [...userOpen, id];
    setUserOpen(next); writeOpenSections(next); if (id === here) setClosedHere(open ? id : null);
  };
  // keep the current page's row in view when the menu opens or the page changes
  const scroller = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const box = scroller.current, row = box?.querySelector<HTMLElement>('.nv-sec [aria-current="page"]');
    if (!box || !row || q) return;
    const b = box.getBoundingClientRect(), r = row.getBoundingClientRect(), top = r.top - b.top + box.scrollTop;
    let to: number | null = null;
    if (r.top < b.top + 60) to = top - 60;
    else if (r.bottom > b.bottom - 40) to = top + r.height + 40 - box.clientHeight;
    if (to != null) box.scrollTo?.({ top: Math.max(0, to), behavior: reducedMotion() ? "auto" : "smooth" });
  }, [pathname]);   // eslint-disable-line react-hooks/exhaustive-deps
  const more = useMoreBelow(scroller, [userOpen.join(","), closedHere, here, q, pins.join(",")]);
  const s = q.trim().toLowerCase(), rank = (n: string) => (n.toLowerCase().startsWith(s) ? 0 : n.toLowerCase().includes(s) ? 1 : 2);
  const found = s ? [...findPages(q)].sort((a, b) => rank(a.label) - rank(b.label)) : null;   // a page whose name starts with the word comes first
  const pinned = pins.map((to) => (to === DASHBOARD.to ? { ...DASHBOARD, gid: "dash" } : PAGES.find((p) => p.to === to))).filter((p) => !!p);
  const row = (p: (typeof PAGES)[number], where?: string) => <Row key={(where ?? "") + p.to} it={p} big={where === "pin"} current={page === p.to} count={counts[p.to]} onPick={onPick} />;
  return <>
    <div className="nv-top">
      <label className="nv-find"><Icon name="search" size={16} /><span className="flh-sr">Find a page</span>
        <input ref={find} type="text" inputMode="search" autoComplete="off" spellCheck={false} placeholder="Find a page" value={q} onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Escape" && q) { e.stopPropagation(); setQ(""); }
            if (e.key === "Enter" || e.key === "ArrowDown") { const a = scroller.current?.querySelector<HTMLElement>(".nv-row"); if (found?.length && a) { e.preventDefault(); if (e.key === "Enter") a.click(); else a.focus(); } }
          }} />
        {q && <button type="button" className="nv-x" aria-label="Clear" onClick={() => { setQ(""); find.current?.focus(); }}><Icon name="close" size={16} /></button>}
      </label>
      {trailing}
    </div>
    <div className="nv-scroll" ref={scroller}>
      {found ? <div className="nv-found" role="group" aria-label="Pages found">
        {found.length ? found.map((p) => <div key={p.to} className="nv-hit"><Row it={p} big current={page === p.to} count={counts[p.to]} onPick={onPick} /></div>)
          : <p className="nv-none">No page has that name. Try “fund”, “results” or “chart”, or search for a company at the top.</p>}
      </div> : <div className="nv-list">
        {pinned.length > 0 && <div className="nv-block"><p className="nv-bt">Pinned</p><div className="nv-pins">{pinned.map((p) => row(p!, "pin"))}</div></div>}
        {BLOCKS.map((b, bi) => <div className="nv-block" key={bi}>
          {b.title && <p className="nv-bt">{b.title}</p>}
          {b.ids.map((id) => {
            if (id === "dash") return <Link key={id} to={DASHBOARD.to} className={"nv-sec-b is-link" + (here === "dash" ? " is-here" : "")} aria-current={here === "dash" ? "page" : undefined} onClick={onPick}>
              <SectionPic id="dash" /><span className="nv-sn">Dashboard</span></Link>;
            const s = sectionById(id)!, open = isSectionOpen(id, userOpen, here, closedHere), on = here === id, gid = "nv-sec-" + id;
            const n = s.pages.reduce((a, p) => a + (counts[p.to] ?? 0), 0);
            return <div key={id} className={"nv-sec" + (open ? " is-open" : "")} data-section={id}>
              <button type="button" className={"nv-sec-b" + (on ? " is-here" : "")} aria-expanded={open} aria-controls={gid} onClick={() => toggle(id)}>
                <SectionPic id={id} /><span className="nv-sn">{s.title}</span>{!open && n > 0 && <i className="nv-dot" aria-label={`${n} new`} />}<Icon name="chevronRight" size={16} className="nv-chev" />
              </button>
              {open && <div id={gid} className="nv-sec-p" role="group" aria-label={s.title}>{s.pages.map((p) => row(p))}{id === "mine" && !member && <NeedsAccount onPick={onPick} />}</div>}
            </div>;
          })}
        </div>)}
      </div>}
    </div>
    <span className={"nv-fade" + (more ? " is-on" : "")} aria-hidden="true" />
    {foot && <div className="nv-foot">{foot}{more && <button type="button" className="nv-more" aria-label="Show the rest of the menu" title="Show the rest of the menu"
      onClick={(e) => {
        const box = scroller.current; if (!box) return;
        box.scrollTo?.({ top: box.scrollHeight, behavior: reducedMotion() ? "auto" : "smooth" });
        if (e.detail === 0) [...box.querySelectorAll<HTMLElement>(".nv-sec-b, .nv-row")].pop()?.focus({ preventScroll: true });   // the arrow goes away at the end: a keyboard reader carries on from the last name
      }}><Icon name="chevronDown" size={16} /></button>}</div>}
  </>;
}

/** The header's menu button (windows too narrow for the menu's words, the sign-in and landing pages too): the same list, over the page. */
export function MenuDrawer({ unread, onClose }: { unread: number; onClose: () => void }) {
  const veil = useRef<HTMLDivElement>(null), list = useRef<HTMLElement>(null);
  useBarDown([veil, list]);
  return createPortal(<>
    <div ref={veil} className="nv-scrim" aria-hidden="true" onClick={onClose} />
    <nav ref={list} className="nv-panel nv-all is-float is-drawer nv-side-in" aria-label="All pages">
      <MenuList counts={{ "/alerts": unread }} onPick={onClose} focusFind trailing={<button type="button" className="nv-sq" aria-label="Close the menu" title="Close" onClick={onClose}><Icon name="close" size={20} /></button>} />
    </nav></>, flyLayer());
}

export function SideNav({ unread }: { unread: number }) {
  const { pathname } = useLocation();
  const { move } = useNavPosition();
  const wide = useMedia(WIDE_Q, true);
  const here = sectionOf(pathname), page = currentPage(pathname);
  const counts = { "/alerts": unread };
  const menu = useMenuIntent(SIDE_TIMING);
  const triggers = useRef<Record<string, HTMLElement | null>>({});
  // task #630: a click (or tap) outside the open flyout and its item closes it; task #732: so does scrolling the page
  useEffect(() => {
    if (!menu.open) return;
    const id = menu.open;
    const away = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (!t || t.closest?.(".nv-fly, .nv-tip") || triggers.current[id]?.contains(t)) return;
      menu.closeAll();
    };
    const onScroll = () => menu.closeAll(id);
    addEventListener("pointerdown", away, true); addEventListener("scroll", onScroll, { passive: true });
    return () => { removeEventListener("pointerdown", away, true); removeEventListener("scroll", onScroll); };
  }, [menu.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  // a clicked-open flyout lays a clear layer over the page (.nv-catch), so "left the item" is read from the layer's pointer moves
  const overTrig = useRef(true);
  const onCatchMove = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse" || !menu.open) return;
    const r = triggers.current[menu.open]?.getBoundingClientRect();
    const over = !!r && e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
    if (over === overTrig.current) return;
    overTrig.current = over;
    if (over) menu.keep(); else menu.hoverOut(true);
  };
  const leaveTrig = (e: React.PointerEvent) => {
    if (e.pointerType !== "mouse") return;
    if ((e.relatedTarget as Element | null)?.classList?.contains("nv-catch")) { overTrig.current = true; return; }
    menu.hoverOut(true);
  };
  const openBtn = useRef<HTMLButtonElement>(null);
  const [all, setAll] = useState(() => mq(WIDE_Q, true) && readAllPages());
  const floating = all && !wide;
  const setAllPages = (v: boolean, focusBack = false) => {
    setAll(v); menu.closeAll(); closeTip();
    if (wide) writeAllPages(v);
    if (!v && focusBack) requestAnimationFrame(() => openBtn.current?.focus());
  };
  const first = useRef(true);
  useEffect(() => {
    menu.closeAll();
    if (first.current) { first.current = false; return; }
    if (!wide) setAll(false);
  }, [pathname]);   // eslint-disable-line react-hooks/exhaustive-deps
  useCloseOnSearch(() => { menu.closeAll(); if (!wide) setAll(false); });
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || tipOpen()) return;
      if (menu.open) { const id = menu.open; menu.closeAll(id); triggers.current[id]?.focus(); return; }
      if (floating) setAllPages(false, true);
    };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  });
  const railRef = useRef<HTMLDivElement>(null), side = useRef<HTMLDivElement>(null);
  useBarDown([side], [pathname]);
  const slid = useRef(false);   // the folded menu scrolled under a still pointer: the next move over an item counts as arriving on it, or its pages would never open
  const railMore = useMoreBelow(railRef, [all]);
  const flyId = menu.open?.split(":")[1] ?? null;
  const toTop = (label: string) => <button type="button" className="nv-foot-b" title="Use the top menu" aria-label="Use the top menu" onClick={() => { setAll(false); move("top"); }}><PageIcon to="#top-menu" />{label && <span>{label}</span>}</button>;

  const rail = (
    <nav className="nv-panel nv-rail" aria-label="Main menu">
      <button ref={openBtn} type="button" className="nv-open" aria-label="Open the menu" title="Open the menu" aria-expanded={all} onClick={() => setAllPages(!all)}><Icon name="chevronRight" size={20} /></button>
      <div className="nv-scroll" ref={railRef} onScroll={() => { slid.current = true; menu.scrolled(); }}>
        <Link to={DASHBOARD.to} className={"nv-ri" + (here === "dash" ? " is-here" : "")} aria-current={here === "dash" ? "page" : undefined} data-group="dash">
          <SectionPic id="dash" /><span className="nv-rl">Dashboard</span>
        </Link>
        {RAIL.map((s) => {
          const key = "rail:" + s.id, open = menu.open === key, on = here === s.id, dot = s.id === "mine" && unread > 0;
          return (
            <button key={s.id} type="button" ref={(el) => { triggers.current[key] = el; }} data-group={s.id}
              className={"nv-ri" + (on ? " is-here" : "") + (open ? " is-open" : "")} aria-label={s.title + (dot ? ", new alerts" : "")} aria-haspopup="true" aria-expanded={open} aria-current={on ? "true" : undefined}
              onPointerEnter={(e) => { if (e.pointerType === "mouse") menu.hoverIn(key); }} onPointerMove={(e) => { if (slid.current && e.pointerType === "mouse") { slid.current = false; menu.hoverIn(key); } }} onPointerLeave={leaveTrig} onClick={() => menu.click(key)}>
              <span className="nv-rt"><SectionPic id={s.id} />{dot && <i className="nv-dot" aria-hidden="true" />}</span><span className="nv-rl" aria-hidden="true">{railLabel(s, on ? page : null)}</span>
            </button>);
        })}
      </div>
      <span className={"nv-fade" + (railMore ? " is-on" : "")} aria-hidden="true" />
      <div className="nv-foot">{toTop("")}</div>
    </nav>
  );
  return (
    <div ref={side} className={"nv-side" + (all && !floating ? " is-all" : "")}>
      {(!all || floating) && rail}
      {floating && <div className="nv-scrim" aria-hidden="true" onClick={() => setAllPages(false, true)} />}
      {all && <nav id="nv-all" className={"nv-panel nv-all" + (floating ? " is-float nv-side-in" : "")} aria-label="All pages">
        <MenuList counts={counts} onPick={() => { if (!wide) setAll(false); }} focusFind={floating}
          trailing={<button type="button" className="nv-sq" aria-label="Fold the menu" title="Fold the menu" onClick={() => setAllPages(false, true)}><Icon name="chevronLeft" size={20} /></button>} foot={toTop("Use the top menu")} />
      </nav>}
      {menu.pinned && flyId && <div className="nv-catch" aria-hidden="true" onClick={() => menu.closeAll()} onPointerMove={onCatchMove} />}
      {flyId && <Flyout id={flyId} anchor={triggers.current[menu.open!] ?? null} current={page} counts={counts} onEnter={menu.keep} onLeave={() => menu.hoverOut(true)} onPick={() => { menu.closeAll(); if (!wide) setAll(false); }} />}
    </div>
  );
}
