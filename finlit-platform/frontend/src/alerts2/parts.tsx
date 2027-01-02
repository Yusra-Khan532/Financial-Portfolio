// Task #958: the small parts the new Alerts pages share: the pop-up, the choice bar, the On/Off button, the place, and the message with Undo.
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Icon } from "../lib/icons";
import { useFocusTrap } from "../lib/focusTrap";
import { AlertIcon } from "./icons";
import type { NewsKind, Where } from "./data";
import "../styles/alerts2.css";

/** A pop-up over the page; a sheet from the bottom on a phone. Esc, the cross and a press outside close it; focus stays inside and goes back to what opened it. */
export function Sheet({ title, sub, wide, onClose, foot, children }: { title: string; sub?: ReactNode; wide?: boolean; onClose: () => void; foot?: ReactNode; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null), id = useId(), shut = useRef(onClose);
  shut.current = onClose;
  useFocusTrap(box, true);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); shut.current(); } };
    document.addEventListener("keydown", k);
    const was = document.body.style.overflow; document.body.style.overflow = "hidden";
    return () => { document.removeEventListener("keydown", k); document.body.style.overflow = was; };
  }, []);
  return createPortal(
    <div className="al2 al2-over">
      <div className="al2-scrim" onClick={onClose} />
      <div className={"al2-dlg" + (wide ? " wide" : "")} role="dialog" aria-modal="true" aria-labelledby={id} ref={box}>
        <header className="al2-dh"><div><h2 id={id}>{title}</h2>{sub && <p className="al2-sm">{sub}</p>}</div>
          <button type="button" className="al2-x modal-x" onClick={onClose} aria-label="Close"><Icon name="close" size={18} /></button></header>
        <div className="al2-db">{children}</div>
        {foot && <footer className="al2-df">{foot}</footer>}
      </div>
    </div>, document.body);
}

/** A row of choices, one of them chosen: real radio buttons, so the arrow keys move through them. */
export function Seg<K extends string>({ label, value, options, onPick, className = "" }: { label: string; value: K; options: readonly (readonly [K, string])[]; onPick: (k: K) => void; className?: string }) {
  const name = useId();
  return <div className={"al2-seg " + className} role="radiogroup" aria-label={label}>{options.map(([k, l]) => <label key={k}><input type="radio" name={name} value={k} checked={k === value} onChange={() => onPick(k)} /><span>{l}</span></label>)}</div>;
}

export const OnOff = ({ on, name, onTurn, disabled }: { on: boolean; name: string; onTurn: () => void; disabled?: boolean }) => (
  <button type="button" className={"al2-ab" + (on ? " on" : "")} role="switch" aria-checked={on} aria-label={name} onClick={onTurn} disabled={disabled}><AlertIcon id="bell" /><span>{on ? "On" : "Off"}</span></button>
);

export const PLACE: Record<Where, string> = { whatsapp: "WhatsApp", dashboard: "Dashboard", community: "Community" };
export const Place = ({ w, closed }: { w: Where; closed?: string }) => {
  const off = w === "whatsapp" && !!closed;
  return <span className={`al2-wh w-${w}${off ? " off" : ""}`}><AlertIcon id={w} /><span>{PLACE[w]}{off && <small>On dashboard now</small>}</span></span>;
};

export const NewsList = ({ kinds, left }: { kinds: NewsKind[]; left: string }) => (
  <><ul className="al2-nw">{kinds.map((k) => <li key={k.name}><span>{k.name}</span><small>{k.when}</small></li>)}</ul><p className="al2-note">{left}</p></>
);

/** One message at the foot of the screen, read out by a screen reader, with Undo for 6 seconds when the change can be taken back. */
export type Say = (text: string, undo?: () => unknown) => void;
export function useMessage(): [ReactNode, Say] {
  const [m, setM] = useState<{ text: string; undo?: () => unknown; n: number } | null>(null);
  const say = useCallback<Say>((text, undo) => setM((o) => ({ text, undo, n: (o?.n ?? 0) + 1 })), []);
  useEffect(() => { if (!m) return; const t = setTimeout(() => setM(null), m.undo ? 6000 : 4000); return () => clearTimeout(t); }, [m]);
  return [createPortal(<div className="al2 al2-toast" role="status" hidden={!m}>{m && <><span>{m.text}</span>{m.undo && <button type="button" onClick={() => { const u = m.undo!; setM(null); void u(); }}>Undo</button>}</>}</div>, document.body), say];
}
