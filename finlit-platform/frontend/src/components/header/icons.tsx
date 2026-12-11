// Task #553 (07-design-source/Header.dc.html): the header's icons by the site map's icon names (lib/nav.ts), so a menu row draws the icon
// header-menus.json gives it. Task #626 (icons v2, SIDE-MENU-AND-HEADER.md): every one now comes from the shared set (lib/icons) at 16 or 20 px with one
// stroke weight; the header's own names map to the set's (lens is search, spark4 the AI sparkle, chevron the menus' chevronDown, burger the menu).
import { Icon } from "../../lib/icons";

const NAME: Record<string, string> = { lens: "search", spark4: "sparkle", chevron: "chevronDown", burger: "menu" };

/** A header icon: 16 px next to words and in menus, 20 px in icon buttons. `sw` is kept for old calls and no longer changes the weight. */
export function HIcon({ name, size = 20, className }: { name: string; size?: number; sw?: number; className?: string }) {
  return <Icon name={NAME[name] ?? name} size={size} className={className} />;
}

export const OWN_MODEL_LABEL = "FinLit’s own model";
/** The FinLit-model mark (the small prism of the logo, Header.dc.html), after the name of FinLit's own models. */
export function ModelMark({ label = true }: { label?: boolean }) {
  return <svg className="flh-own" viewBox="0 0 24 24" width="15" height="15" focusable="false" {...(label ? { role: "img", "aria-label": OWN_MODEL_LABEL } : { "aria-hidden": true })}>
    <polygon className="flh-own-1" points="11,3 13,19 3,19" /><polygon className="flh-own-3" points="11,3 21,19 13,19" />
    <path className="flh-own-a" d="M1.5 17.5 C 7 23, 15 21, 20 9" /><path className="flh-own-t" d="M17.2 9.6 L21.2 6.4 L21.6 11.4 Z" />
  </svg>;
}
