// Task #553 (07-design-source/Header.dc.html): the header's stroke icons, the pack's own 24px paths, by the site map's icon names (lib/nav.ts), so a
// menu row draws the icon header-menus.json gives it. A name the pack has no path for falls back to the site's icon set.
import { Icon } from "../../lib/icons";

const P: Record<string, string> = {
  table: "M3 5h18v14H3zM3 10h18M9 5v14", layers: "M12 3l9 4.5-9 4.5-9-4.5zM3 12l9 4.5 9-4.5M3 16.5l9 4.5 9-4.5",
  notes: "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3", globe: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18zM3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18",
  users: "M9 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M17 3.5a4 4 0 0 1 0 7.5M22 21c0-3-1.5-5-4-5.8",
  search: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14zM20 20l-4-4", activity: "M3 12h4l3-8 4 16 3-8h4", gauge: "M12 14l4-4M4 18a9 9 0 1 1 16 0",
  compare: "M4 4h7v16H4zM13 4h7v16h-7z", bars: "M4 20V10M10 20V4M16 20v-7M22 20H2", spark: "M12 3v6M12 15v6M3 12h6M15 12h6",
  rupee: "M7 4h10M7 8h10M7 4c6 0 6 8 0 8l7 8", balance: "M12 3v18M5 7h14M5 7l-3 7a3 3 0 0 0 6 0zM19 7l-3 7a3 3 0 0 0 6 0zM8 21h8",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", calendar: "M4 5h16v16H4zM4 10h16M8 3v4M16 3v4", play: "M6 4l13 8-13 8z",
  pie: "M12 3v9h9a9 9 0 1 1-9-9zM15 3.5A9 9 0 0 1 20.5 9H15z", wallet: "M3 7h16v12H3zM3 7l12-4v4M15 13h4",
  bell: "M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0",
  book: "M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2zM4 21V5M8 7h7M8 11h5", quality: "M12 3l2.5 5 5.5.8-4 3.9 1 5.5L12 15.6 7 18.2l1-5.5-4-3.9 5.5-.8z",
  grid: "M3 3h8v8H3zM13 3h8v5h-8zM13 10h8v11h-8zM3 13h8v8H3z", pencil: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4",
  // the bar's own
  spark4: "M12 3.5l1.7 5.1 5.1 1.7-5.1 1.7-1.7 5.1-1.7-5.1-5.1-1.7 5.1-1.7zM19 2.5v3.5M17.25 4.25h3.5M5 17v3M3.5 18.5h3",
  moon: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  sun: "M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
  chevron: "M6 9l6 6 6-6", burger: "M4 6h16M4 12h16M4 18h16", close: "M6 6l12 12M18 6L6 18", home: "M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z",
  lens: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14zM20 20l-3.5-3.5",
};

/** A stroke icon (18px, 1.8 stroke unless told otherwise). */
export function HIcon({ name, size = 18, sw = 1.8, className }: { name: string; size?: number; sw?: number; className?: string }) {
  const d = P[name];
  if (!d) return <Icon name={name} className={className} />;
  return <svg className={className} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={sw} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false"><path d={d} /></svg>;
}

export const OWN_MODEL_LABEL = "FinLit’s own model";
/** The FinLit-model mark (the small prism of the logo, Header.dc.html), after the name of FinLit's own models. */
export function ModelMark({ label = true }: { label?: boolean }) {
  return <svg className="flh-own" viewBox="0 0 24 24" width="15" height="15" focusable="false" {...(label ? { role: "img", "aria-label": OWN_MODEL_LABEL } : { "aria-hidden": true })}>
    <polygon className="flh-own-1" points="11,3 13,19 3,19" /><polygon className="flh-own-3" points="11,3 21,19 13,19" />
    <path className="flh-own-a" d="M1.5 17.5 C 7 23, 15 21, 20 9" /><path className="flh-own-t" d="M17.2 9.6 L21.2 6.4 L21.6 11.4 Z" />
  </svg>;
}
