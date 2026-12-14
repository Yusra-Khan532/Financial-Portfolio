// Task #709 (pack src/components/icons.jsx): stroke icons, decorative (aria-hidden); the button around one carries the aria-label.
import type { SVGProps } from "react";

type P = SVGProps<SVGSVGElement>;
const base: P = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true, focusable: false };

export const IconSearch = (p: P) => <svg {...base} {...p}><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>;
export const IconNews = (p: P) => <svg {...base} {...p}><path d="M4 6h16v14H4zM4 10h16M8 3v4M16 3v4" /></svg>;
export const IconFilter = (p: P) => <svg {...base} {...p}><path d="M4 6h16M7 12h10M10 18h4" /></svg>;
export const IconChevronLeft = (p: P) => <svg {...base} {...p}><path d="m15 6-6 6 6 6" /></svg>;
export const IconChevronRight = (p: P) => <svg {...base} {...p}><path d="m9 6 6 6-6 6" /></svg>;
export const IconChevronDown = (p: P) => <svg {...base} {...p}><path d="m6 9 6 6 6-6" /></svg>;
export const IconClose = (p: P) => <svg {...base} {...p}><path d="M6 6l12 12M18 6 6 18" /></svg>;
export const IconPlay = (p: P) => <svg {...base} fill="currentColor" stroke="none" {...p}><path d="M7 4.5v15l13-7.5z" /></svg>;
export const IconPause = (p: P) => <svg {...base} fill="currentColor" stroke="none" {...p}><path d="M6 5h4v14H6zM14 5h4v14h-4z" /></svg>;
export const IconStar = ({ filled, ...p }: P & { filled?: boolean }) => <svg {...base} fill={filled ? "currentColor" : "none"} {...p}><path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z" /></svg>;
