// Task #499 (developer file 43, Parts D and E): the side menu on a computer (861px and wider): the 92px panel with 12 items (Dashboard goes to its page;
// every other item opens a flyout of its pages on hover or click), and All pages, the 300px panel with every section and page.
// All pages stays open from page to page on windows 1280px and wider (it replaces the narrow menu and the page moves over); below 1280px it floats over the
// page with a light scrim and closes after a pick, Esc or a click outside. Phones have the header's phone menu (components/header/PhoneMenu).
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router";
import { DASHBOARD } from "../../lib/nav";
import {
  RAIL, TIMING, UI_ICON, WIDE_Q, currentPage, railLabel, isSectionOpen, placeFlyout, readAllPages, readOpenSections, sectionById, sectionOf, writeAllPages, writeOpenSections,
} from "../../lib/navMenu";
import { useMenuIntent } from "./useMenuIntent";
import { MenuHead, PageRow, SectionIcon, Svg, closeTip, openSearch, reducedMotion, tipOpen, useCloseOnSearch, useMoreBelow, useNavPosition } from "./parts";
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

/** Task #630 (point 8): a flyout closes 150 ms after the pointer leaves it or its item, even when it was clicked open (it used to stay open over the page while
 *  its item kept the focus), and on a click anywhere outside it. The keyboard still opens it with Enter, Space or an arrow and closes it with Esc. */
export const SIDE_TIMING = { ...TIMING, close: 150 };

/** Task #630 (point 8): the flyout goes into the app's own layer (#root, a stacking context of its own), not straight into <body>: from <body> it sat above
 *  everything in the app, the page's (i) explanations included, whatever their z-index. In #root it is one step under them (styles/nav43.css). */
const flyLayer = () => document.getElementById("root") ?? document.body;

/** A flyout beside the side menu or All pages: the section's head and its pages, placed by the item's real position (the panel can scroll). */
function Flyout({ id, anchor, current, counts, onEnter, onLeave, onPick }: { id: string; anchor: HTMLElement | null; current: string | null; counts: Record<string, number>; onEnter: () => void; onLeave: () => void; onPick: () => void }) {
  const s = sectionById(id)!;
  const box = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  useLayoutEffect(() => {
    if (!anchor || !box.current) return;
    const r = anchor.getBoundingClientRect(), panel = anchor.closest<HTMLElement>(".nv-panel")?.getBoundingClientRect();
    setPos(placeFlyout({ top: r.top, right: panel?.right ?? r.right }, box.current.offsetHeight, innerHeight));
  }, [anchor, id]);
  const hid = "nv-fly-h-" + id;
  return createPortal(
    <div ref={box} className="nv-fly nv-in" role="group" aria-labelledby={hid} data-section={id} style={pos ?? { visibility: "hidden" }}
      onPointerEnter={onEnter} onPointerLeave={(e) => { if (e.pointerType === "mouse") onLeave(); }}>
      <MenuHead id={id} title={s.title} line={s.line} hid={hid} />
      <div className="nv-rows">{s.pages.map((p) => <PageRow key={p.to} p={p} ctx="fly" current={current === p.to} counts={counts} onPick={onPick} />)}</div>
    </div>, flyLayer());
}

export function SideNav({ unread }: { unread: number }) {
  const { pathname } = useLocation();
  const { member, move } = useNavPosition();
  const wide = useMedia(WIDE_Q, true);
  const here = sectionOf(pathname), page = currentPage(pathname);
  const counts = { "/alerts": unread };
  const menu = useMenuIntent(SIDE_TIMING);
  const triggers = useRef<Record<string, HTMLElement | null>>({});
  // task #630: a click (or tap) outside the open flyout and its item closes it, whether it was opened by hover or by a click
  useEffect(() => {
    if (!menu.open || menu.open.startsWith("top:")) return;
    const id = menu.open;
    const away = (e: PointerEvent) => {
      const t = e.target as Element | null;
      if (!t || t.closest?.(".nv-fly, .nv-tip") || triggers.current[id]?.contains(t)) return;
      menu.closeAll();
    };
    addEventListener("pointerdown", away, true);
    return () => removeEventListener("pointerdown", away, true);
  }, [menu.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #732 (QA Q01): scrolling the page closes a side-menu flyout, clicked open or not (it stayed over the inputs while the page moved under it)
  useEffect(() => {
    if (!menu.open || menu.open.startsWith("top:")) return;
    const id = menu.open;
    const onScroll = () => menu.closeAll(id);
    addEventListener("scroll", onScroll, { passive: true });
    return () => removeEventListener("scroll", onScroll);
  }, [menu.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  // a clicked-open flyout lays a clear layer over the page (.nv-catch: a click outside closes it without clicking through), so the pointer is over that
  // layer, not the item: "left the item" is read from the layer's pointer moves instead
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
    if ((e.relatedTarget as Element | null)?.classList?.contains("nv-catch")) { overTrig.current = true; return; }   // the layer appeared under a still pointer
    menu.hoverOut(true);
  };
  const openBtn = useRef<HTMLButtonElement>(null);

  // All pages: open or closed is remembered per device on wide windows; below 1280px it always starts closed (it floats and closes after a pick)
  const [all, setAll] = useState(() => mq(WIDE_Q, true) && readAllPages());
  const floating = all && !wide;
  const setAllPages = (v: boolean, focusBack = false) => {
    setAll(v); menu.closeAll(); closeTip();
    if (wide) writeAllPages(v);
    if (!v && focusBack) requestAnimationFrame(() => openBtn.current?.focus());
  };
  // the sections opened by hand stay open for this visit; the current page's own section opens by itself
  const [userOpen, setUserOpen] = useState<string[]>(() => readOpenSections());
  const [closedHere, setClosedHere] = useState<string | null>(null);
  const toggleSection = (id: string) => {
    const open = isSectionOpen(id, userOpen, here, closedHere);
    menu.closeAll();
    if (open) { const next = userOpen.filter((x) => x !== id); setUserOpen(next); writeOpenSections(next); if (id === here) setClosedHere(id); }
    else { const next = [...userOpen, id]; setUserOpen(next); writeOpenSections(next); if (id === here) setClosedHere(null); }
  };

  // a new page: menus and previews close; a floating All pages closes; the current section's row shows
  const first = useRef(true);
  useEffect(() => {
    menu.closeAll(); setClosedHere(null);
    if (first.current) { first.current = false; return; }
    if (!wide) setAll(false);
  }, [pathname]);   // eslint-disable-line react-hooks/exhaustive-deps
  useCloseOnSearch(() => { menu.closeAll(); if (!wide) setAll(false); });

  // Esc closes the open menu and gives the focus back to its trigger; on a narrow window it also closes a floating All pages
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || tipOpen()) return;
      if (menu.open) { const id = menu.open; menu.closeAll(id); triggers.current[id]?.focus(); return; }   // task #732 (Q01): and stays closed until the pointer leaves
      if (floating) setAllPages(false, true);
    };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  });

  // keep the current page's row in view: 70px below the panel's top, 40px above its bottom (smooth, or instant under reduced motion)
  const scroller = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const box = scroller.current;
    if (!all || !box) return;
    const row = box.querySelector<HTMLElement>('[aria-current="page"]');
    if (!row) return;
    const b = box.getBoundingClientRect(), r = row.getBoundingClientRect();
    const top = r.top - b.top + box.scrollTop;
    let to: number | null = null;
    if (r.top < b.top + 70) to = top - 70;
    else if (r.bottom > b.bottom - 40) to = top + r.height + 40 - box.clientHeight;
    if (to != null) box.scrollTo?.({ top: Math.max(0, to), behavior: reducedMotion() ? "auto" : "smooth" });
  }, [all, pathname, userOpen.join(",")]);   // eslint-disable-line react-hooks/exhaustive-deps

  const railRef = useRef<HTMLDivElement>(null);
  const railMore = useMoreBelow(railRef, [all]);
  const allMore = useMoreBelow(scroller, [all, userOpen.join(","), closedHere, here]);

  const flyId = menu.open?.split(":")[1] ?? null;
  const flyAnchor = menu.open ? triggers.current[menu.open] ?? null : null;

  const pill = (
    <div className="nv-pill">
      <button ref={openBtn} type="button" className="nv-pill-b" aria-label="Open All pages" title="Open All pages" aria-expanded={all} aria-controls="nv-all" onClick={() => setAllPages(!all)}><Icon name="navPanel" size={16} /></button>
      {member && <button type="button" className="nv-pill-b" aria-label="Move the menu to the top bar" title="Move the menu to the top bar" onClick={() => move("top")}><Svg d={UI_ICON.toTop} size={16} /></button>}
    </div>
  );

  const rail = (
    <nav className="nv-panel nv-rail" aria-label="Main menu">
      <div className="nv-scroll" ref={railRef} onScroll={() => menu.scrolled()}>
        {pill}
        <Link to={DASHBOARD.to} className={"nv-ri" + (here === "dash" ? " is-here" : "")} aria-current={here === "dash" ? "page" : undefined} data-group="dash">
          <span className="nv-rt"><SectionIcon id="dash" size={20} /></span><span className="nv-rl">Dashboard</span>
        </Link>
        {RAIL.map((s) => {
          const key = "rail:" + s.id, open = menu.open === key, on = here === s.id, dot = s.id === "mine" && unread > 0;
          return (
            <button key={s.id} type="button" ref={(el) => { triggers.current[key] = el; }} data-group={s.id}
              className={"nv-ri" + (on ? " is-here" : "") + (open ? " is-open" : "")} aria-label={s.title + (dot ? ", new alerts" : "")} aria-haspopup="true" aria-expanded={open}
              aria-current={on ? "true" : undefined}
              onPointerEnter={(e) => { if (e.pointerType === "mouse") menu.hoverIn(key); }} onPointerLeave={leaveTrig}
              onClick={() => menu.click(key)}>
              <span className="nv-rt"><SectionIcon id={s.id} size={20} />{dot && <i className="nv-dot" aria-hidden="true" />}</span><span className="nv-rl" aria-hidden="true">{railLabel(s, on ? page : null)}</span>
            </button>);
        })}
      </div>
      <span className={"nv-fade" + (railMore ? " is-on" : "")} aria-hidden="true" />
    </nav>
  );

  const allPanel = all && (
    <nav id="nv-all" className={"nv-panel nv-all nv-side-in" + (floating ? " is-float" : "")} aria-label="All pages">
      <div className="nv-all-h">
        <span className="nv-all-t">All pages</span>
        {member && <button type="button" className="nv-sq" aria-label="Move the menu to the top bar" title="Move the menu to the top bar" onClick={() => { setAll(false); move("top"); }}><Svg d={UI_ICON.toTop} size={20} /></button>}
        <button type="button" className="nv-sq" aria-label="Close All pages" title="Close All pages" onClick={() => setAllPages(false, true)}><Svg d={UI_ICON.closeAll} size={20} /></button>
      </div>
      <button type="button" className="nv-find" onClick={() => openSearch("pages")} aria-haspopup="dialog" aria-keyshortcuts="Control+/">
        <Icon name="search" size={16} /><span>Find a page</span><kbd>Ctrl /</kbd>
      </button>
      <div className="nv-scroll" ref={scroller} onScroll={() => menu.scrolled()} onWheel={() => menu.scrolled()}>
        <div className="nv-all-list">
          <Link to={DASHBOARD.to} className={"nv-sec-b is-link" + (here === "dash" ? " is-here" : "")} aria-current={here === "dash" ? "page" : undefined}>
            <span className="nv-st"><SectionIcon id="dash" size={16} /></span><span className="nv-sn">Dashboard</span>
          </Link>
          {RAIL.map((s) => {
            const open = isSectionOpen(s.id, userOpen, here, closedHere), key = "exp:" + s.id, on = here === s.id, gid = "nv-sec-" + s.id;
            return (
              <div key={s.id} className={"nv-sec" + (open ? " is-open" : "")} data-section={s.id}>
                <button type="button" ref={(el) => { triggers.current[key] = el; }} className={"nv-sec-b" + (on ? " is-here" : "") + (menu.open === key ? " is-preview" : "")}
                  aria-expanded={open} aria-controls={gid} aria-current={on ? "true" : undefined}
                  onClick={() => toggleSection(s.id)}
                  onPointerMove={(e) => { if (e.pointerType === "mouse" && !open) menu.restIntent(key, e.clientX, e.clientY); }}
                  onPointerLeave={(e) => { if (e.pointerType === "mouse" && !open) menu.leaveRow(); }}
                  onKeyDown={(e) => {
                    if (open) return;
                    if (e.key === "ArrowRight") { e.preventDefault(); menu.pinOpen(key); }
                    else if (e.key === "ArrowLeft") { e.preventDefault(); menu.closeIf(key); }
                  }}>
                  <span className="nv-st"><SectionIcon id={s.id} size={16} /></span><span className="nv-sn">{s.title}</span><Icon name="chevronRight" size={16} className="nv-chev" />
                </button>
                {open && <div id={gid} className="nv-sec-p" role="group" aria-label={s.title}>
                  {s.pages.map((p) => <PageRow key={p.to} p={p} ctx="exp" current={page === p.to} counts={counts} onPick={() => { if (!wide) setAll(false); }} />)}
                </div>}
              </div>);
          })}
        </div>
      </div>
      <span className={"nv-fade" + (allMore ? " is-on" : "")} aria-hidden="true" />
    </nav>
  );

  return (
    <div className={"nv-side" + (all && !floating ? " is-all" : "")}>
      {(!all || floating) && rail}
      {floating && <div className="nv-scrim" aria-hidden="true" onClick={() => setAllPages(false, true)} />}
      {allPanel}
      {menu.pinned && flyId && <div className="nv-catch" aria-hidden="true" onClick={() => menu.closeAll()} onPointerMove={onCatchMove} />}
      {flyId && <Flyout id={flyId} anchor={flyAnchor} current={page} counts={counts} onEnter={menu.keep} onLeave={() => menu.hoverOut(true)} onPick={() => { menu.closeAll(); if (!wide) setAll(false); }} />}
    </div>
  );
}
