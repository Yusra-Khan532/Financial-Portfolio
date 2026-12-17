// Task #709 (pack src/components/TopBar.jsx): the page-level bar. The site's own header (logo, search, theme switch, Sign in) sits above it on every
// page, so this bar does not repeat the logo, the theme switch or Sign in (decision recorded in the pull request). It keeps the section switcher,
// which reads "Results, IPO & news / News sentiments" and lists the News group's pages from lib/nav.ts; the filing search (company or NSE symbol);
// the "Updated" dot with the newest filing's date; Play digest; and the 34px "On the wire" ticker.
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { PHONE_Q, useMedia } from "../components/header/shared";
import { HERE, NEWS_GROUP, SEARCH_PLACEHOLDER, SEARCH_PLACEHOLDER_PHONE } from "./content";
import { IconChevronDown, IconClose, IconNews, IconPause, IconPlay, IconSearch } from "./icons";
import type { NsItem } from "./model";
import { ToneMeter } from "./primitives";
import type { Digest } from "./useDigest";

export function TopBar({ query, onQuery, digest, updated, updatedTitle, tickerItems, onTickerOpen }: { query: string; onQuery: (q: string) => void; digest: Digest;
  updated: string | null; updatedTitle?: string; tickerItems: NsItem[]; onTickerOpen: (it: NsItem) => void }) {
  const phone = useMedia(PHONE_Q);
  return (
    <div className="ns-topbar">
      <div className="ns-header">
        <SectionMenu />
        <label className="ns-header__search">
          <IconSearch className="ns-header__search-icon" width={15} height={15} />
          <span className="ns-sr">Search filings by company or NSE symbol</span>
          <input className="ns-input ns-input--search" type="search" placeholder={phone ? SEARCH_PLACEHOLDER_PHONE : SEARCH_PLACEHOLDER} value={query} maxLength={60}
            autoComplete="off" spellCheck={false} onChange={(e) => onQuery(e.target.value)} />
          {query && <button type="button" className="ns-header__clear" aria-label="Clear the search" onClick={() => onQuery("")}><IconClose width={13} height={13} /></button>}
        </label>
        <div className="ns-header__right">
          {updated && <span className="ns-header__updated" title={updatedTitle}><span className="ns-live" aria-hidden="true" /><span className="ns-num">Updated · {updated}</span></span>}
          <button type="button" className={"ns-btn ns-header__digest" + (digest.playing ? " ns-btn--primary" : "")} onClick={digest.toggle} aria-pressed={digest.playing}>
            {digest.playing ? <IconPause width={12} height={12} /> : <IconPlay width={12} height={12} />}{digest.playing ? "Pause digest" : "Play digest"}
          </button>
        </div>
      </div>
      <Ticker items={tickerItems} onOpen={onTickerOpen} />
    </div>
  );
}

/** "Results, IPO & news / News sentiments ▾": the News group's pages, each with its one line; this page marked as current. */
export function SectionMenu() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDoc = (e: MouseEvent) => { if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); ref.current?.querySelector<HTMLButtonElement>("button")?.focus(); } };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDoc); document.removeEventListener("keydown", onKey); };
  }, [open]);
  return (
    <div className="ns-menu" ref={ref}>
      <button type="button" className="ns-btn ns-btn--ghost ns-menu__btn" aria-haspopup="menu" aria-expanded={open} aria-controls="ns-section-menu" onClick={() => setOpen((v) => !v)}>
        <span className="ns-tile ns-tile--sm"><IconNews width={12} height={12} /></span>
        <span className="ns-hide-sm ns-tx3">{NEWS_GROUP.title}</span>
        <span className="ns-hide-sm ns-tx3" aria-hidden="true">/</span>
        <b>News sentiments</b>
        <IconChevronDown width={12} height={12} className="ns-tx3" />
      </button>
      {open && (
        <div className="ns-menu__pop" role="menu" id="ns-section-menu" aria-label={NEWS_GROUP.title}>
          <div className="ns-label ns-menu__title">{NEWS_GROUP.title}</div>
          {NEWS_GROUP.items.map((m) => {
            const cur = m.to === HERE;
            return (
              <Link key={m.to} to={m.to} role="menuitem" className={"ns-menu__item" + (cur ? " is-current" : "")} aria-current={cur ? "page" : undefined} onClick={() => setOpen(false)}>
                <span className="ns-menu__item-title">{m.label}</span>
                <span className="ns-menu__item-desc">{m.sub}</span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** Marquee of the leaning headlines loaded, then recent neutral ones. Pauses on hover and focus; still when reduced motion is set. */
function Ticker({ items, onOpen }: { items: NsItem[]; onOpen: (it: NsItem) => void }) {
  const loop = items.concat(items);
  return (
    <div className="ns-ticker" role="region" aria-label="On the wire: headlines">
      <div className="ns-ticker__tag"><span className="ns-label ns-acc">On the wire</span></div>
      {items.length === 0 ? <div className="ns-ticker__empty">No headline loaded yet.</div> : (
        <div className="ns-ticker__track">
          {loop.map((it, i) => {
            const dup = i >= items.length;
            return (
              <button key={it.id + "-" + i} type="button" className="ns-ticker__item" onClick={() => onOpen(it)} tabIndex={dup ? -1 : 0} aria-hidden={dup ? true : undefined}>
                <ToneMeter tone={it.tone} animate={false} />
                <b>{it.symbol || "Market"}</b>
                <span>{it.headline.length > 70 ? it.headline.slice(0, 68) + "…" : it.headline}</span>
                <span className="ns-ticker__sep" aria-hidden="true">•</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
