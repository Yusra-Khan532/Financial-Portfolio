// Task #499 (developer file 43, Part F): the menu as a top bar, for a member who moved it there. Seven items after the logo (Dashboard goes to its page;
// the others open their section's pages on hover or click, Research and Learn & apps as mega menus), then a divider and the button that moves the menu back
// to the side. When the header is too narrow (measured by the header), Funds and Learn & apps fold into More, a three-column menu.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router";
import { TOP_BAR, TOP_FOLDED, TOP_MORE, UI_ICON, currentPage, sectionById, topItemHere, type TopItem } from "../../lib/navMenu";
import { blogLinkShown, useBlogLive } from "../../lib/blogLive";
import { useMenuIntent } from "./useMenuIntent";
import { MenuHead, PageRow, SectionIcon, Svg, closeTip, tipOpen, useCloseOnSearch, useNavPosition } from "./parts";

function MegaMenu({ item, anchor, current, counts, onEnter, onLeave, onPick }: { item: TopItem; anchor: HTMLElement | null; current: string | null; counts: Record<string, number>; onEnter: () => void; onLeave: () => void; onPick: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [left, setLeft] = useState<number | null>(null);
  useLayoutEffect(() => {
    if (!anchor || !box.current) return;
    const r = anchor.getBoundingClientRect(), w = box.current.offsetWidth;
    setLeft(Math.max(12, Math.min(r.left - 8, innerWidth - w - 12)));   // 8px left of the item, kept 12px inside the window
  }, [anchor, item.id]);
  const one = item.cols.length === 1;
  const blog = blogLinkShown(useBlogLive());   // task #542 item 4
  return createPortal(
    <div ref={box} className={"nv-mega nv-in" + (one ? " is-one" : "")} data-menu={item.id} role="group" aria-label={item.label} style={left == null ? { visibility: "hidden" } : { left }}
      onPointerEnter={onEnter} onPointerLeave={(e) => { if (e.pointerType === "mouse") onLeave(); }}>
      {item.cols.map((id) => {
        const s = sectionById(id)!, hid = `nv-mega-${item.id}-${id}`;
        return <div className="nv-col" key={id} role="group" aria-labelledby={hid}>
          <MenuHead id={id} title={s.title} small hid={hid} />
          <div className="nv-rows">{s.pages.filter(blog).map((p) => <PageRow key={p.to} p={p} ctx="top" current={current === p.to} counts={counts} onPick={onPick} />)}</div>
        </div>;
      })}
    </div>, document.body);
}

/** `fold`: Funds and Learn & apps go under More; `icons`: the items show their section icons (the header measured no room for the names). */
export function TopNav({ fold, icons = false, unread }: { fold: boolean; icons?: boolean; unread: number }) {
  const { pathname } = useLocation();
  const { move } = useNavPosition();
  const menu = useMenuIntent();
  const triggers = useRef<Record<string, HTMLElement | null>>({});
  const page = currentPage(pathname), counts = { "/alerts": unread };
  const items = fold ? [...TOP_BAR.filter((t) => !TOP_FOLDED.includes(t.id)), TOP_MORE] : TOP_BAR;
  useEffect(() => { menu.closeAll(); }, [pathname, fold]);   // eslint-disable-line react-hooks/exhaustive-deps
  useCloseOnSearch(menu.closeAll);
  useEffect(() => {
    if (!menu.open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape" && !tipOpen()) { const id = menu.open!; menu.closeAll(); closeTip(); triggers.current[id]?.focus(); } };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, [menu.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  const openItem = items.find((t) => "top:" + t.id === menu.open);
  return (
    <nav className="nv-topbar" aria-label="Main menu">
      {items.map((t) => {
        const on = t.id === "more" ? TOP_MORE.cols.some((c) => topItemHere({ ...t, cols: [c] }, pathname)) : topItemHere(t, pathname);
        const name = icons ? <SectionIcon id={t.id === "dash" ? "dash" : t.id === "more" ? "apps" : t.cols[0]} size={18} /> : t.label;
        const tip = icons ? { "aria-label": t.label, title: t.label } : {};
        if (t.to) return <Link key={t.id} to={t.to} className={"nv-top" + (icons ? " is-icon" : "")} aria-current={on ? "page" : undefined} {...tip}>{name}</Link>;
        const key = "top:" + t.id, open = menu.open === key;
        return <button key={t.id} type="button" ref={(el) => { triggers.current[key] = el; }} className={"nv-top" + (icons ? " is-icon" : "")} data-menu={t.id} aria-haspopup="true" aria-expanded={open} aria-current={on ? "true" : undefined} {...tip}
          onPointerEnter={(e) => { if (e.pointerType === "mouse") menu.hoverIn(key); }} onPointerLeave={(e) => { if (e.pointerType === "mouse") menu.hoverOut(); }}
          onClick={() => menu.click(key)}>{name}<Svg d={UI_ICON.chevronDown} size={13} sw={1.8} className="nv-top-c" /></button>;
      })}
      <span className="nv-div" aria-hidden="true" />
      <button type="button" className="nv-sq nv-to-side" aria-label="Move the menu to the side" title="Move the menu to the side" onClick={() => move("side")}><Svg d={UI_ICON.toSide} size={18} /></button>
      {menu.pinned && openItem && createPortal(<div className="nv-catch" aria-hidden="true" onClick={() => menu.closeAll()} />, document.body)}
      {openItem && <MegaMenu item={openItem} anchor={triggers.current["top:" + openItem.id] ?? null} current={page} counts={counts} onEnter={menu.keep} onLeave={menu.hoverOut} onPick={menu.closeAll} />}
    </nav>
  );
}
