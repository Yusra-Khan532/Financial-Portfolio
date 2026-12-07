// Task #574 (the founder's signed-in live test, 7 Dec 2026, prompt S4 "Compute ITC's EPS growth from FY24 to FY26 ... Show the working."): the
// Formula and Steps lines of a FinLit AI answer showed raw LaTeX, for example "\((\text{FY26 EPS} ÷ \text{FY24 EPS} − 1) × 100\)" and
// "\((₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73\%\)". The answer is drawn as plain text, so the model's math markup reached the screen as it was written.
// The model is now told to write formulas in plain text (ask/service.py), and this turns any LaTeX that still arrives into the same plain text
// before it is drawn or copied: "(FY26 EPS ÷ FY24 EPS − 1) × 100", "(₹16.51 ÷ ₹16.39 − 1) × 100 = 0.73%". The figures are never changed.

/** Named symbols, as they read in plain text. An operator is written with a space either side. */
const OPS: Record<string, string> = {
  times: "×", div: "÷", cdot: "×", ast: "×", pm: "±", mp: "∓", approx: "≈", simeq: "≈", sim: "~", equiv: "≡", propto: "∝",
  le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠", ll: "≪", gg: "≫", lt: "<", gt: ">",
  to: "→", rightarrow: "→", Rightarrow: "⇒", implies: "⇒", leftarrow: "←", Leftarrow: "⇐", leftrightarrow: "↔", iff: "⇔", mapsto: "→",
};
const SYMS: Record<string, string> = {
  infty: "∞", percent: "%", ldots: "…", dots: "…", cdots: "…", minus: "−", degree: "°", circ: "°", prime: "′",
  alpha: "α", beta: "β", gamma: "γ", Gamma: "Γ", delta: "δ", Delta: "Δ", epsilon: "ε", varepsilon: "ε", theta: "θ", lambda: "λ", mu: "μ",
  pi: "π", rho: "ρ", sigma: "σ", Sigma: "Σ", tau: "τ", phi: "φ", varphi: "φ", omega: "ω", Omega: "Ω", sum: "Σ", prod: "Π",
};
/** Commands whose argument is just text: \text{FY26 EPS} reads "FY26 EPS". */
const TEXTLIKE = "text|textrm|textbf|textit|textnormal|textsf|texttt|mathrm|mathbf|mathit|mathsf|mathtt|mathbb|mathcal|boldsymbol|bm|operatorname|mbox|hbox|emph|underline|overline|displaystyle|textstyle";

/** True when the text holds math markup worth turning into plain text. */
export const hasLatex = (s: string): boolean => /\\[()[\]]|\\(?:[a-zA-Z]+|[%$&#_{},;:! ])|\$\$/.test(s);

/** A part that needs brackets when it is written inline: "a + b" over "c" is "(a + b) ÷ c"; a single figure or word is not bracketed. */
const wrap = (x: string): string => { const t = x.trim(); return /^[\p{L}\p{N}.,₹%′°]+$/u.test(t) || /^\(.*\)$/.test(t) ? t : `(${t})`; };

/** The text with any LaTeX math turned into plain text; text without it comes back unchanged. */
export function plainMath(text: string): string {
  if (!text || !hasLatex(text)) return text;
  let s = text
    .replace(/\$\$([\s\S]*?)\$\$/g, "$1")                                   // $$ … $$
    .replace(/\$(?!\d)([^$\n]*\\[a-zA-Z][^$\n]*)\$/g, "$1")                 // $ … $ holding a command (a price such as "$5" is left alone)
    .replace(/\\[()[\]]/g, "")                                              // \( \) \[ \]
    .replace(/\\(?:left|right|big|Big|bigg|Bigg)(?![a-zA-Z])\s*([()[\]|.]|\\[{}])?/g, (_m, d: string | undefined) => (d === "." || !d ? "" : d.replace(/\\/g, "")));
  // the commands with arguments, innermost first, until nothing changes (a \frac inside a \text, and so on)
  for (let i = 0; i < 8; i++) {
    const before = s;
    s = s
      .replace(new RegExp(`\\\\(?:${TEXTLIKE})(?![a-zA-Z])\\s*\\{([^{}]*)\\}`, "g"), "$1")
      .replace(/\\[dt]?frac(?![a-zA-Z])\s*\{([^{}]*)\}\s*\{([^{}]*)\}/g, (_m, a: string, b: string) => `${wrap(a)} ÷ ${wrap(b)}`)
      .replace(/\\sqrt(?![a-zA-Z])\s*(?:\[([^\]]*)\])?\s*\{([^{}]*)\}/g, (_m, n: string | undefined, x: string) => `${n ? `${n.trim()}th root of ` : "√"}${wrap(x)}`)
      .replace(/\^\s*\{([^{}]*)\}/g, (_m, x: string) => `^${wrap(x)}`)
      .replace(/_\s*\{([^{}]*)\}/g, (_m, x: string) => ` ${x.trim()}`);
    if (s === before) break;
  }
  for (let i = 0; i < 8; i++) { const before = s; s = s.replace(/(?<!\\)\{([^{}]*)\}/g, "$1"); if (s === before) break; }   // a plain group: {FY26} is FY26
  s = s
    .replace(/\\\\/g, " ")                                                  // a LaTeX line break
    .replace(/\\(?:,|;|:|>|\s|quad|qquad|enspace|thinspace)(?![a-zA-Z])/g, " ")
    .replace(/\\!/g, "")
    .replace(/\\([%$&#_{}])/g, "$1")                                         // \% \$ \& \# \_ \{ \}
    .replace(/\\([a-zA-Z]+)/g, (_m, name: string) => (OPS[name] ? ` ${OPS[name]} ` : SYMS[name] ?? name));   // an unknown command keeps its word
  // tidy the spaces the markup left, line by line (never across lines)
  return s.split("\n").map((l) => l.replace(/[ \t]{2,}/g, " ").replace(/\(\s+/g, "(").replace(/\s+\)/g, ")").replace(/\s+([,.;:%])(?=\s|$)/g, "$1").trim()).join("\n");
}
