// Task #549 (6 Dec 2026, the team's picture of the home page footer): "add these buttons at the bottom", Follow on LinkedIn and Follow on Instagram,
// each with the network's mark and an "opens elsewhere" arrow. Shown in every footer: the home page's slim footer (right of the logo, as in the
// picture), the full footer of every other page (under the email, in place of the plain "LinkedIn" text link) and the phone footer (two smaller buttons
// under its links, because the desktop footer is not drawn under 860 px). The addresses are in content/site.ts (COMPANY), the one place to edit them.
// Styles: styles/social-follow.css (class prefix fsoc-, checked unused elsewhere).
import { useId } from "react";
import { COMPANY } from "../content/site";
import { Icon } from "../lib/icons";

export const SOCIAL = [
  { id: "linkedin", name: "LinkedIn", href: COMPANY.linkedin },
  { id: "instagram", name: "Instagram", href: COMPANY.instagram },
] as const;

/** LinkedIn's mark: the white "in" on its blue square. */
function LinkedInMark() {
  return (
    <svg className="fsoc-mk" viewBox="0 0 24 24" aria-hidden="true">
      <rect width="24" height="24" rx="4" fill="#0A66C2" />
      <circle cx="7" cy="7.1" r="1.65" fill="#fff" />
      <rect x="5.6" y="9.6" width="2.8" height="8.8" fill="#fff" />
      <path fill="#fff" d="M10.6 9.6h2.7v1.2c.4-.7 1.4-1.4 2.8-1.4 2.9 0 3.4 1.9 3.4 4.4v4.6h-2.8v-4.1c0-1 0-2.3-1.4-2.3s-1.6 1.1-1.6 2.2v4.2h-2.8z" />
    </svg>
  );
}

/** Instagram's mark: the white camera outline on its gradient square (the gradient's id is unique, since a page can draw the buttons twice). */
function InstagramMark() {
  const g = `fsoc-ig-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  return (
    <svg className="fsoc-mk" viewBox="0 0 24 24" aria-hidden="true">
      <defs>
        <radialGradient id={g} cx="30%" cy="107%" r="150%">
          <stop offset="0" stopColor="#FDF497" /><stop offset=".05" stopColor="#FDF497" /><stop offset=".45" stopColor="#FD5949" />
          <stop offset=".6" stopColor="#D6249F" /><stop offset=".9" stopColor="#285AEB" />
        </radialGradient>
      </defs>
      <rect width="24" height="24" rx="6" fill={`url(#${g})`} />
      <rect x="5.5" y="5.5" width="13" height="13" rx="3.8" fill="none" stroke="#fff" strokeWidth="1.7" />
      <circle cx="12" cy="12" r="3.1" fill="none" stroke="#fff" strokeWidth="1.7" />
      <circle cx="16.1" cy="7.9" r="1" fill="#fff" />
    </svg>
  );
}

/** The two "Follow on ..." buttons. `phone`: the smaller pair under the phone footer's links. */
export function SocialFollow({ phone = false }: { phone?: boolean }) {
  return (
    <div className={phone ? "fsoc fsoc-ph" : "fsoc"} role="group" aria-label={`${COMPANY.name} on social media`}>
      {SOCIAL.map((s) => (
        <a key={s.id} className={`fsoc-b fsoc-${s.id}`} href={s.href} target="_blank" rel="noopener noreferrer"
          aria-label={`Follow on ${s.name}: ${COMPANY.name} (opens in a new tab)`}>
          {s.id === "linkedin" ? <LinkedInMark /> : <InstagramMark />}
          <span>Follow on {s.name}</span>
          <Icon name="external" className="fsoc-ext" />
        </a>
      ))}
    </div>
  );
}
