// Task #542 (line 43, M28 and R4): the site's one info button. Every "i" that explains a word, a chart, a column or a figure is this button, so they all
// look the same: an 18 px circle, 6 px from the word it explains, with an italic i (the `.info` rule in styles/finlit.css, defined once). What it opens
// stays with the caller: the glossary popover, a tip, a note, a menu's description. `className` adds the caller's hook (its placement, its colour on a
// dark card, its open state), never a size or a font; InfoButton.test.tsx fails if a sheet or a component draws its own again.
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

export type InfoButtonProps = Omit<ButtonHTMLAttributes<HTMLButtonElement>, "type" | "children" | "aria-label"> & {
  /** The button's spoken name: what it explains ("What is ROE?", "About this chart"). */
  label: string;
  /** Anything that lives inside the button after the i, such as a tip drawn by CSS on hover. */
  after?: ReactNode;
};

export const InfoButton = forwardRef<HTMLButtonElement, InfoButtonProps>(function InfoButton({ label, className, after, ...rest }, ref) {
  return <button ref={ref} type="button" className={"info" + (className ? " " + className : "")} aria-label={label} {...rest}>i{after}</button>;
});
