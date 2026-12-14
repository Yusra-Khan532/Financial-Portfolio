// Task #709 (pack src/components/primitives.jsx): the tone meter (the page's signature), the tone label, the tooltip and the toast.
import type { ReactNode } from "react";
import { TONES, type ToneKey } from "./tone";

const ORDER: ToneKey[] = ["neg", "neu", "pos"];
const HEIGHTS = ["60%", "80%", "100%"];

/** Three bars: Neutral–negative | Neutral | Neutral–positive. The bar of the item's tone is lit in its colour; Not scored lights none. */
export function ToneMeter({ tone, animate = true }: { tone: ToneKey; animate?: boolean }) {
  return (
    <span className={"ns-meter" + (animate ? "" : " ns-meter--static")} aria-hidden="true" data-tone={tone}>
      {ORDER.map((k, i) => <i key={k} className={k === tone ? "is-lit" : undefined} style={{ height: HEIGHTS[i], background: k === tone ? TONES[k].color : "var(--ns-line2)" }} />)}
    </span>
  );
}

/** Meter and label, in the tone's colour (the label is always written, so colour never carries the meaning alone). */
export function ToneLabel({ tone, size }: { tone: ToneKey; size?: "lg" }) {
  return <span className={"ns-tone" + (size === "lg" ? " ns-tone--lg" : "")} style={{ color: TONES[tone].color }}><ToneMeter tone={tone} />{TONES[tone].label}</span>;
}

/** CSS-only tooltip, on hover and on keyboard focus. `placement` up or down; `align` left or right (chosen so it is never clipped). */
export function Tip({ content, placement = "down", align = "left", width, block, children }: { content: ReactNode; placement?: "up" | "down"; align?: "left" | "right"; width?: number; block?: boolean; children: ReactNode }) {
  return (
    <span className={"ns-tip" + (block ? " ns-tip--block" : "")}>
      {children}
      <span role="tooltip" className={`ns-tip__box ns-tip__box--${placement} ns-tip__box--${align}`} style={width ? { width } : undefined}>{content}</span>
    </span>
  );
}

export function Toast({ message }: { message: string }) {
  return <div role="status" aria-live="polite" className={"ns-toast" + (message ? " is-on" : "")}>{message}</div>;
}
