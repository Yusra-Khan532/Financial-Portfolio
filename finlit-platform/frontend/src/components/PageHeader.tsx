// The heading of every feature page, in the shared card (class "card", the same box as the Equity portfolio header; founder, 22 Nov 2026): serif title (the
// page's one h1) with the plan badge beside it, a one-line description, quick links to the related pages. Styles: styles/page-header.css (class prefix ph-).
//   plan         "free" | "silver" | "gold" (or "basic", the same as "free"): the plan that gates the page. Leave out when the page is open to everyone and not a plan feature.
//   stats        tiles { icon, value, label }. A tile is drawn only when its value is real data (not null / empty / NaN / a dash): never a placeholder number.
//   links        up to four related pages, as addresses ("/screener") or { to, label?, primary? }. Each must exist in lib/nav.ts (or the short extras list in
//                lib/pageHeader.ts), takes its name from there, and is left out when it does not: a quick link can never be broken.
//   learn        true (the default): scroll to the page's own questions (#faq) when it has some, else no button. false: none. { to } opens a page (methodology), { onClick } runs a handler, label renames the button.
//   art          one of 12 line illustrations; hidden under 760 px.
//   back / meta / actions / children   a back link or breadcrumb above the title, a note under the description ("Updated ...", or the page's disclaimer), extra buttons after the links, and anything
//                that sits in the header (tabs, notices) below the row.
//   titleAside   a small control on the right of the title row (the EPS calculator's "How to use", task #184); it may add a full-width panel under the title.
//   wrap         draw the page container around the header (for pages that had a full-width .pagehead band).
//   titleVariant "tool" (the default, Serif 32px) or "read" (40px) for the long reads (learn, methodology): the shared title roles of task #310 (ui-title).
import { useId, type ReactElement, type ReactNode } from "react";
import { Link, useInRouterContext, useLocation } from "react-router";
import { Icon } from "../lib/icons";
import { usePlanLocked } from "./Gate";
import { offeredTo } from "../lib/nav";
import { useIsGold } from "../lib/planGate";
import { faqForPath } from "../lib/pageFaqs";
import { realValue, resolveLinks, type PhLink } from "../lib/pageHeader";
import { PageArt, type PhArtKind } from "./PageHeaderArt";
import { buttonClass } from "./ui";
import { HeadFigures, type HeadFigure } from "./HeadFigures";
import "../styles/page-header.css";

export type PhPlan = "free" | "basic" | "silver" | "gold" | "platinum";
export type PhStat = { icon: string; value: ReactNode; label: string };
export type PhLearn = { to?: string; onClick?: () => void; label?: string };
export type PageHeaderProps = {
  plan?: PhPlan; title: ReactNode; description?: ReactNode; eyebrow?: ReactNode;
  stats?: PhStat[]; links?: PhLink[]; learn?: boolean | PhLearn; art?: PhArtKind;
  back?: ReactNode; meta?: ReactNode; actions?: ReactNode; /** task #345: buttons placed before the quick links (the page's first actions) */ lead?: ReactNode; children?: ReactNode; titleAside?: ReactNode;
  /** task #726 (Prism report): a box for the empty right side of the header (the company search); the page's own stylesheet places it */ aside?: ReactNode;
  /** task #660 (G4): the page's own main figures, on the right of the card at 1280 px and wider (components/HeadFigures.tsx); figuresAction: a button after them */ figures?: HeadFigure[] | ReactElement; figuresAction?: ReactNode; wrap?: boolean; className?: string; id?: string; titleVariant?: "tool" | "read";
};

const PLAN: Record<string, { n: string; ic: string; cls: string }> = {
  free: { n: "Free", ic: "sprout", cls: "free" }, basic: { n: "Free", ic: "sprout", cls: "free" },
  silver: { n: "Paid", ic: "medal", cls: "silver" }, gold: { n: "Gold", ic: "crown", cls: "gold" },   // task #410: a Silver page is open on every paid plan
  platinum: { n: "Platinum", ic: "crown", cls: "gold" },
};

/** A router link, or a plain anchor when the header is drawn outside a router (previews, tests). */
function HLink({ to, className, children }: { to: string; className: string; children: ReactNode }) {
  return useInRouterContext() ? <Link to={to} className={className}>{children}</Link> : <a href={to} className={className}>{children}</a>;
}

export function PageHeader({ plan, title, description, eyebrow, stats, links, learn = true, art, back, meta, actions, lead, children, titleAside, aside, figures, figuresAction, wrap, className = "", id, titleVariant = "tool" }: PageHeaderProps) {
  const uid = useId(), tid = id ?? "ph-t" + uid.replace(/:/g, "");
  const inRouter = useInRouterContext();   // the header also renders on its own (tests, previews): plain anchors then
  const pathname = inRouter ? useLocation().pathname : (typeof window !== "undefined" ? window.location.pathname : "/");   // eslint-disable-line react-hooks/rules-of-hooks
  // the figure tiles and the line illustration are no longer drawn (they said nothing the page does not already say); the props stay so no page has to change
  const tiles: PhStat[] = [];
  void stats; void art; void realValue;
  const gold = useIsGold();
  const btns = resolveLinks(links?.filter((l) => offeredTo(gold)({ to: typeof l === "string" ? l : l.to })), 4);   // task #100: pages not offered to Gold (none since task #283)
  const hasFaq = learn === true && !!faqForPath(pathname);
  const lo: PhLearn | null = learn === true ? (hasFaq ? {} : null) : learn ? learn : null;
  const label = lo?.label ?? "Learn more";
  // free is the default: only Silver and Gold are marked (founder, 13 Nov 2026); task #542 item 16: and only for a reader whose plan does not include
  // the page, with a lock (a Gold or Platinum member is never told a page is Gold)
  const locked = usePlanLocked(plan === "free" ? "basic" : plan);
  const p = plan && plan !== "free" && plan !== "basic" && locked ? PLAN[plan] : undefined;
  const sided = false;
  const titleCls = "ph-title ui-title" + (titleVariant === "read" ? " ui-title--read" : "");
  // the plan badge sits beside the title, as on the Equity portfolio header (founder, 22 Nov 2026), not on a line of its own above it
  const h1 = <h1 className={titleCls} id={tid}>{title}</h1>;
  const heading = p ? <div className="ph-tline">{h1}<span className={"ph-plan " + p.cls}><Icon name="lock" />{p.n}</span></div> : h1;
  const learnEl = !lo ? null : lo.to
    ? <HLink className="ph-learn" to={lo.to}><Icon name="info" />{label}</HLink>
    : lo.onClick
      ? <button type="button" className="ph-learn ph-link-btn" onClick={lo.onClick}><Icon name="info" />{label}</button>
      : <a className="ph-learn" href="#faq" onClick={(e) => { const el = document.getElementById("faq"); if (el) { e.preventDefault(); el.scrollIntoView?.({ behavior: typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" }); } }}><Icon name="info" />{label}</a>;
  const card = (
    <section className={["ph", "card", sided ? "" : "ph-solo", className].filter(Boolean).join(" ")} aria-labelledby={tid} data-plan={plan ?? undefined}>
      <div className="ph-main">
        {back ? <div className="ph-back">{back}</div> : null}
        {eyebrow ? <div className="ph-top"><span className="ph-eyebrow">{eyebrow}</span></div> : null}
        {titleAside ? <div className="ph-titlerow">{heading}{titleAside}</div> : heading}
        {description ? <p className="ph-desc">{description}</p> : null}
        {meta ? <p className="ph-meta">{meta}</p> : null}
        <div className="ph-row">
          {lead}
          {btns.length > 0 ? <nav className="ph-links" aria-label="Related pages" style={{ display: "contents" }}>
            {btns.map((l) => l.gold
              ? <HLink key={l.to} to={l.to} className={buttonClass("secondary", "sm", "ph-lk ph-gold")}>{l.label}<span aria-hidden="true">→</span></HLink>   /* task #351: a Gold feature among the quick links */
              : <HLink key={l.to} to={l.to} className={buttonClass("secondary", "sm", "ph-lk")}>{l.label}<span aria-hidden="true">→</span></HLink>)}
          </nav> : null}
          {actions}{learnEl}
        </div>
        {aside ? <div className="ph-aside">{aside}</div> : null}
      </div>
      {sided ? (
        <div className="ph-side">
          {tiles.length > 0 ? <ul className="ph-stats" aria-label="Key figures">{tiles.map((s) => <li className="ph-stat" key={s.label}><span className="ph-si"><Icon name={s.icon} /></span><span className="ph-sv"><b>{s.value}</b><small>{s.label}</small></span></li>)}</ul> : null}
          {art ? <div className="ph-art-box"><PageArt kind={art} /></div> : null}
        </div>) : null}
      {!figures ? null : Array.isArray(figures) ? <HeadFigures items={figures} action={figuresAction} /> : figures}
      {children ? <div className="ph-sub">{children}</div> : null}
    </section>);
  return wrap ? <div className="wrap ph-wrap">{card}</div> : card;
}
