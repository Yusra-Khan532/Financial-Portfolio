// FinLit browser extension: the page script.
//
// What it does: when a person selects a short phrase (2 to 80 characters, up to 8 words) it shows a small FinLit button beside the selection. Pressing the button (or the
// right-click menu item, or Alt+Shift+F) opens the FinLit card: the meaning of a financial term, or a listed company's FinLit score.
// What it never does: read the page, the article around the selection, images, forms or anything else; send the selected words anywhere (the background worker looks the
// words up on the extension's own lists, and only a recognised company's symbol is ever requested); run inside text boxes; touch the host page's own elements. It adds one
// element to the page, with its look kept inside a shadow root.
(() => {
  if (window.top !== window || window.__finlitExtension) return;
  window.__finlitExtension = true;

  const MAX = 80, WORDS = 8;
  // LOGO-DATA:BEGIN (written by extension/make-icons.py; do not edit by hand)
  const LOGO = { light: "data:image/png;base64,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", dark: "data:image/png;base64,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" };
  // LOGO-DATA:END
  const SITE_DEFAULT = "https://finlitventures.com";
  let prefs = { enabled: true, disabledHosts: [] };
  let host = null, root = null, bubble = null, panel = null, panelState = null, pinned = false, timer = 0;

  const allowed = () => prefs.enabled !== false && !(prefs.disabledHosts || []).includes(location.hostname);
  try {
    chrome.storage.local.get({ enabled: true, disabledHosts: [] }).then((p) => { prefs = p; }).catch(() => {});
    chrome.storage.onChanged.addListener((c, area) => {
      if (area !== "local") return;
      if (c.enabled) prefs.enabled = c.enabled.newValue !== false;
      if (c.disabledHosts) prefs.disabledHosts = c.disabledHosts.newValue || [];
      if (!allowed()) { hideBubble(); closePanel(); }
    });
  } catch { /* extension reloaded: this page script is stale and does nothing */ }

  /** Same rule as lib/text.js cleanSelection (the background worker applies it again). */
  function clean(raw) {
    let t = String(raw || "").replace(/[​-‍﻿]/g, "").replace(/\s+/g, " ").trim();
    t = t.replace(/^[\s"'“”‘’(\[{<]+|[\s"'“”‘’)\]}>.,;:!?]+$/g, "");
    if (t.length < 2 || t.length > MAX || t.split(" ").length > WORDS) return null;
    if (!/[A-Za-z]{2}/.test(t) || /@|:\/\/|^www\./i.test(t)) return null;
    return t;
  }

  const inBox = (n) => !!(n && n.closest && n.closest('input,textarea,select,[contenteditable=""],[contenteditable="true"],[role="textbox"]'));
  function selection() {
    const sel = window.getSelection();
    if (!sel || sel.rangeCount === 0 || sel.isCollapsed) return null;
    const a = document.activeElement;
    if (a && (/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || a.isContentEditable)) return null;
    const n = sel.anchorNode && (sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement);
    if (inBox(n) || (host && (n === host || host.contains(n)))) return null;
    const text = clean(sel.toString());
    const r = text && sel.getRangeAt(0).getBoundingClientRect();
    return text && r && (r.width || r.height) ? { text, rect: r } : null;
  }

  // ---- the one element this script adds, with everything inside a closed shadow root
  const CSS = `
:host{all:initial}
*{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.wrap{position:fixed;inset:0;pointer-events:none;z-index:2147483647;color:var(--ink);--bg:#fff;--ink:#10231a;--mut:#56685e;--line:#dce8e0;--g:#0f6b45;--gd:#0b4d33;--tint:#eaf5ee;--tint2:#f4f9f6;--bar:#dbe8e0;--warn:#8a5a00;--warnbg:#fff4dc}
@media (prefers-color-scheme:dark){.wrap{--bg:#10201a;--ink:#e8f3ec;--mut:#9db3a7;--line:#25382f;--g:#3fbf85;--gd:#1d7a52;--tint:#173125;--tint2:#13271e;--bar:#27402f;--warn:#f0c36a;--warnbg:#3a2f12}}
.bubble{position:fixed;pointer-events:auto;height:30px;padding:0 6px;border-radius:9px;border:1px solid #d9e2dc;background:#fff;box-shadow:0 4px 14px rgba(0,0,0,.22);cursor:pointer;display:none;align-items:center;justify-content:center;animation:pop .14s ease-out}
.bubble.on{display:flex}.bubble:hover{border-color:var(--g);box-shadow:0 5px 16px rgba(0,0,0,.28)}
.vh{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}.hd .hl{flex:1;display:flex;align-items:center}
.lg{display:inline-flex;align-items:center;line-height:0}.lg-txt{line-height:1.1;font:700 13px Georgia,"Times New Roman",serif;color:var(--ink)}.lg .lg-light{display:block}.lg .lg-dark{display:none}
@media (prefers-color-scheme:dark){.panel .lg .lg-light{display:none}.panel .lg .lg-dark{display:block}}.bubble:focus-visible,button:focus-visible,a:focus-visible{outline:2px solid var(--g);outline-offset:2px}
.panel{position:fixed;pointer-events:auto;width:380px;max-width:calc(100vw - 24px);max-height:min(88vh,660px);overflow:auto;background:var(--bg);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 50px rgba(0,0,0,.28);display:none;animation:pop .16s ease-out;font-size:14px;line-height:1.45}
.panel.on{display:block}
@keyframes pop{from{opacity:0;transform:translateY(4px) scale(.98)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.bubble,.panel{animation:none}}
.hd{display:flex;align-items:center;gap:8px;padding:12px 14px 10px}
.hd .t{flex:1;font:700 16px/1.2 Georgia,"Times New Roman",serif}
.ib{width:28px;height:28px;border:0;border-radius:8px;background:none;color:var(--mut);cursor:pointer;display:grid;place-items:center;padding:0;font-size:16px}
.ib:hover{background:var(--tint)}.ib[aria-pressed=true]{color:var(--g);background:var(--tint)}
.tabs{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:0 14px 10px}
.tab{border:1px solid var(--line);background:var(--tint2);color:var(--mut);border-radius:10px;padding:8px;font-weight:600;font-size:13px;cursor:pointer}
.tab[aria-selected=true]{background:var(--tint);color:var(--g);border-color:var(--g)}
.body{padding:0 14px 12px}
.co{display:flex;gap:10px;align-items:flex-start;margin-bottom:10px}
.co h2{margin:0;font:700 17px/1.25 Georgia,"Times New Roman",serif}.co small{display:block;color:var(--mut);font-size:12px;margin-top:2px}
.co a{margin-left:auto;color:var(--mut);display:grid;place-items:center;width:28px;height:28px;border-radius:8px}.co a:hover{background:var(--tint);color:var(--g)}
.sc{display:grid;grid-template-columns:150px 1fr;gap:10px;margin-bottom:10px}
@media (max-width:420px){.sc{grid-template-columns:1fr}}
.big{background:var(--tint);border-radius:12px;padding:10px 12px}
.big .l{font-size:12px;font-weight:600;color:var(--mut);display:flex;align-items:center;gap:6px}
.big .n{font:700 34px/1.1 Georgia,"Times New Roman",serif}.big .n span{font:500 14px system-ui;color:var(--mut)}
.chip{display:inline-block;border-radius:999px;padding:3px 10px;font-size:12px;font-weight:700;background:var(--g);color:#fff}
.chip.mid{background:#b9770e}.chip.low{background:#b5413b}.chip.soft{background:var(--tint);color:var(--g);border:1px solid var(--line)}
.bars{display:grid;gap:10px;align-content:center}.bar .r{display:flex;justify-content:space-between;font-size:12px;font-weight:600}.bar i{display:block;height:6px;border-radius:3px;background:var(--bar);margin-top:4px;overflow:hidden}.bar u{display:block;height:100%;background:var(--g);border-radius:3px}
.fig{display:grid;grid-template-columns:repeat(4,1fr);border-top:1px solid var(--line);border-bottom:1px solid var(--line);margin:0 0 10px}
.fig div{padding:8px 4px;text-align:center;border-left:1px solid var(--line)}.fig div:first-child{border-left:0}.fig small{display:block;font-size:11px;color:var(--mut);font-weight:600}.fig b{font-size:13px}

.what{font-size:12px;color:var(--mut);margin:0 0 10px}
.btn{display:flex;gap:8px;align-items:center;justify-content:center;width:100%;border:0;border-radius:12px;background:var(--gd);color:#fff;font-weight:700;font-size:14px;padding:11px;text-decoration:none;cursor:pointer}.btn:hover{background:var(--g)}
.btn.ghost{background:var(--tint);color:var(--g);border:1px solid var(--line);margin-bottom:8px}
.term h2{margin:0;font:700 22px/1.2 Georgia,"Times New Roman",serif}.term .row{display:flex;gap:8px;align-items:center;margin-bottom:8px}.term .row .chip{margin-left:auto}
.term p{margin:0 0 10px}.fx{display:flex;gap:8px;background:var(--tint2);border:1px solid var(--line);border-radius:10px;padding:9px 11px;margin-bottom:10px;font-size:13px}
.hint{color:var(--mut);margin:0 0 10px}.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}.chips button{border:1px solid var(--line);background:var(--tint2);color:var(--ink);border-radius:999px;padding:5px 10px;font-size:12px;font-weight:600;cursor:pointer}.chips button:hover{border-color:var(--g)}
.pz{border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin-bottom:10px}
.pz .h{display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px}.pz .h b{font-size:13px;display:flex;align-items:center;gap:6px}
.pz .v{font:700 20px/1 Georgia,"Times New Roman",serif}.pz .v span{font:500 12px system-ui;color:var(--mut)}
.pz .bars{gap:8px}.pz .pv{display:flex;align-items:center;gap:8px}
.pz.off{background:var(--tint2);color:var(--mut);font-size:12px;display:flex;gap:8px;align-items:center}.pz.off a{color:var(--g);font-weight:700;margin-left:auto;white-space:nowrap}
.lock{display:flex;gap:8px;align-items:flex-start;background:var(--warnbg);color:var(--warn);border-radius:12px;padding:10px 12px;margin-bottom:10px;font-size:13px}
.sk{height:14px;border-radius:7px;background:var(--bar);margin:10px 0;animation:sk 1.1s ease-in-out infinite alternate}@keyframes sk{from{opacity:.5}to{opacity:1}}
.ft{border-top:1px solid var(--line);padding:8px 14px 10px;font-size:11px;color:var(--mut)}
.err{background:var(--warnbg);color:var(--warn);border-radius:12px;padding:10px 12px;margin-bottom:10px}
`;

  const NS = "http://www.w3.org/2000/svg";
  function icon(kind, size = 16) {
    const s = document.createElementNS(NS, "svg");
    s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", size); s.setAttribute("height", size); s.setAttribute("aria-hidden", "true");
    s.setAttribute("fill", "none"); s.setAttribute("stroke", "currentColor"); s.setAttribute("stroke-width", "2"); s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
    const p = (d) => { const e = document.createElementNS(NS, "path"); e.setAttribute("d", d); s.appendChild(e); };
    if (kind === "open") { p("M14 4h6v6"); p("M20 4l-9 9"); p("M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"); }
    else if (kind === "close") { p("M6 6l12 12"); p("M18 6L6 18"); }
    else if (kind === "pin") { p("M12 17v5"); p("M9 3h6l-1 6 3 3v2H7v-2l3-3z"); }
    else if (kind === "sound") { p("M4 9v6h4l5 4V5L8 9z"); p("M16.5 8.5a5 5 0 0 1 0 7"); }
    else if (kind === "info") { p("M12 8h.01"); p("M11 12h1v5h1"); const c = document.createElementNS(NS, "circle"); c.setAttribute("cx", 12); c.setAttribute("cy", 12); c.setAttribute("r", 9); s.appendChild(c); }
    else if (kind === "lock") { p("M7 11V8a5 5 0 0 1 10 0v3"); p("M5 11h14v9H5z"); }
    return s;
  }
  /** The FinLit Ventures logo (owner, 28 Nov 2026: no background, never on a green or black box, never without VENTURES): the light version (black Fin) on
   *  light, the dark version (white Fin) in dark mode. The pictures travel inside this script (LOGO, written by extension/make-icons.py from icons/logo-*.png),
   *  so no extension file is opened to pages. A page whose rules refuse such pictures gets the name in words instead, never an empty button. */
  function logo(height) {
    const s = document.createElement("span"); s.className = "lg";
    let left = 2;
    const words = () => { if (--left === 0) { s.className = "lg lg-txt"; s.textContent = "FinLit Ventures"; } };
    for (const v of ["light", "dark"]) {
      const i = document.createElement("img");
      i.className = "lg-" + v; i.alt = ""; i.height = height; i.width = Math.round(height * 1758 / 1065); i.setAttribute("aria-hidden", "true");
      i.addEventListener("error", () => { i.remove(); words(); }, { once: true });
      i.src = LOGO[v];
      s.appendChild(i);
    }
    return s;
  }
  function el(tag, cls, text, attrs) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    return e;
  }

  function ensureHost() {
    if (host) return;
    host = document.createElement("finlit-extension");
    host.setAttribute("style", "all:initial");
    root = host.attachShadow({ mode: "closed" });
    try { const sheet = new CSSStyleSheet(); sheet.replaceSync(CSS); root.adoptedStyleSheets = [sheet]; }
    catch { const st = document.createElement("style"); st.textContent = CSS; root.appendChild(st); }
    const wrap = el("div", "wrap");
    bubble = el("button", "bubble", null, { type: "button", "aria-label": "Look up on FinLit", title: "Look up on FinLit" });
    bubble.appendChild(logo(20));
    bubble.addEventListener("mousedown", (e) => e.preventDefault());       // keep the person's selection
    bubble.addEventListener("click", () => { if (bubble._sel) openPanel(bubble._sel.text, bubble._sel.rect); });
    panel = el("div", "panel", null, { role: "dialog", "aria-label": "FinLit Ventures" });
    wrap.append(bubble, panel);
    root.appendChild(wrap);
    document.documentElement.appendChild(host);
  }

  function hideBubble() { if (bubble) bubble.classList.remove("on"); }
  function showBubble(sel) {
    ensureHost();
    bubble._sel = sel;
    const r = sel.rect, vw = window.innerWidth, vh = window.innerHeight;
    bubble.style.left = `${Math.max(6, Math.min(r.right + 4, vw - 38))}px`;
    bubble.style.top = `${r.bottom + 36 > vh ? Math.max(6, r.top - 36) : r.bottom + 6}px`;
    bubble.classList.add("on");
  }
  function closePanel() { if (panel) panel.classList.remove("on"); panelState = null; pinned = false; }
  function place(rect) {
    const vw = window.innerWidth, vh = window.innerHeight, w = Math.min(380, vw - 24);
    const left = Math.max(12, Math.min(rect ? rect.left : vw - w - 12, vw - w - 12));
    const top = Math.max(12, Math.min(rect ? rect.bottom + 10 : 12, vh - 420));
    panel.style.left = `${left}px`; panel.style.top = `${top}px`;
  }

  const send = (m) => new Promise((resolve) => {
    try { chrome.runtime.sendMessage(m, (r) => resolve(chrome.runtime.lastError ? { ok: false, kind: "offline", message: "The FinLit extension was updated. Reload this page." } : r)); }
    catch { resolve({ ok: false, kind: "offline", message: "The FinLit extension was updated. Reload this page." }); }
  });
  const link = (site, path, cls, label) => { const a = el("a", cls, null, { href: site + path, target: "_blank", rel: "noopener noreferrer" }); if (label) { a.append(icon("open", 15), document.createTextNode(label)); } return a; };

  // ---- the panel
  function frame(title) {
    panel.replaceChildren();
    const hd = el("div", "hd");
    const lg = el("span", "hl", null); lg.appendChild(logo(24));
    const pin = el("button", "ib", null, { type: "button", "aria-label": "Keep this card open", "aria-pressed": String(pinned), title: "Keep open" });
    pin.appendChild(icon("pin", 16));
    pin.addEventListener("click", () => { pinned = !pinned; pin.setAttribute("aria-pressed", String(pinned)); });
    const x = el("button", "ib", null, { type: "button", "aria-label": "Close", title: "Close (Esc)" });
    x.appendChild(icon("close", 16));
    x.addEventListener("click", closePanel);
    hd.append(lg, el("span", "t vh", title || "FinLit Ventures"), pin, x);   // the logo shows the name; the words stay for screen readers
    const body = el("div", "body");
    const ft = el("div", "ft", "Describes; not a recommendation. Information only, not investment advice.");
    panel.append(hd, body, ft);
    return { hd, body };
  }

  function skeleton(body) { body.replaceChildren(el("div", "sk"), el("div", "sk"), el("div", "sk")); body.firstChild.style.width = "60%"; }

  function glossaryView(body, g, site) {
    const box = el("div", "term");
    const row = el("div", "row");
    row.appendChild(el("h2", null, g.term));
    if ("speechSynthesis" in window) {
      const sp = el("button", "ib", null, { type: "button", "aria-label": `Listen to “${g.term}”`, title: "Listen" });
      sp.appendChild(icon("sound", 16));
      sp.addEventListener("click", () => { try { window.speechSynthesis.cancel(); window.speechSynthesis.speak(new SpeechSynthesisUtterance(g.term)); } catch { /* no voice */ } });
      row.appendChild(sp);
    }
    row.appendChild(el("span", "chip soft", g.topic || "Financial term"));
    box.append(row, el("p", null, g.meaning));
    if (g.formula) { const f = el("div", "fx"); f.appendChild(icon("info", 16)); f.appendChild(el("span", null, `Formula: ${g.formula}`)); box.appendChild(f); }
    box.appendChild(link(site, `/glossary#${encodeURIComponent(g.id)}`, "btn ghost", "Read more in the FinLit glossary"));
    body.replaceChildren(box);
  }

  const bandClass = (w) => (w === "Strong" || w === "Healthy" ? "" : w === "Average" ? "mid" : "low");
  /** The card shows FinLit Prism, FinLit's only company score, on a plan that has it (task #283). */
  function bar(label, score) {
    const b = el("div", "bar"), r = el("div", "r"); r.append(el("span", null, label), el("span", null, score == null ? "–" : `${score}/100`));
    const i = el("i"); const u = el("u"); u.style.width = `${score == null ? 0 : Math.max(0, Math.min(100, score))}%`; i.appendChild(u); b.append(r, i); return b;
  }
  /** FinLit Prism (Gold): its score and label with the four parts, or the plain reason there is no rating. */
  function prismView(p) {
    if (!p) return null;
    const name = p.name || "FinLit Prism";
    const box = el("div", "pz"), h = el("div", "h"), t = el("b", null, name);
    h.appendChild(t);
    if (p.rated) {
      const v = el("div", "v", String(p.score)); v.appendChild(el("span", null, " /100"));
      const right = el("div", "pv"); right.append(v, el("span", "chip " + bandClass(p.label), (p.label || "") + (p.provisional ? " · provisional" : "")));
      h.appendChild(right); box.appendChild(h);
      const bars = el("div", "bars");
      for (const part of p.parts || []) bars.appendChild(bar(part.label, part.score));
      box.appendChild(bars);
    } else { box.append(h, el("p", "hint", p.why || `${name} has no rating for this company yet.`)); }
    return box;
  }
  function companyView(body, d, site, others, swap) {
    const frag = document.createDocumentFragment();
    const co = el("div", "co"), who = el("div");
    who.append(el("h2", null, d.name || d.symbol), el("small", null, [d.symbol, d.sector].filter(Boolean).join(" · ")));
    co.append(who, link(site, d.url || `/stocks/${d.symbol}`, "", null));
    co.lastChild.setAttribute("aria-label", "Open on FinLit"); co.lastChild.appendChild(icon("open", 16));
    frag.appendChild(co);
    // FinLit Prism only (task #283), on a plan that has it; any other plan: a locked note and the way to sign in or see plans.
    if (d.locked || d.model !== "prism") {
      const parts = [d.price != null ? `Price ₹${d.price.toLocaleString("en-IN")}` : null, d.marketCapCr ? `Market value ${fmtCr(d.marketCapCr)}` : null].filter(Boolean);
      if (parts.length) frag.appendChild(el("p", "hint", parts.join(" · ")));
      const o = el("div", "pz off"); o.append(icon("lock", 16), el("span", null, d.lockedWhy || "FinLit Prism, FinLit's only company score, comes with a plan that has it."));
      frag.appendChild(o);
      frag.appendChild(link(site, d.signedIn ? "/plans" : "/login", "btn ghost", d.signedIn ? "See plans" : "Sign in to FinLit"));
    } else {
      frag.appendChild(prismView(d.prism) || el("p", "hint", "FinLit Prism is not available for this company yet."));
      const f = d.figures;
      if (f || d.marketCapCr) {
        const g = f || {}, fig = el("div", "fig");
        for (const [k, v] of [["MCap", d.marketCapCr ? fmtCr(d.marketCapCr) : "–"], ["PE", g.pe == null ? "–" : g.pe.toFixed(1)], ["ROE", g.roe == null ? "–" : `${g.roe.toFixed(1)}%`], ["Debt/Equity", g.debtToEquity == null ? "–" : g.debtToEquity.toFixed(2)]]) {
          const c = el("div"); c.append(el("small", null, k), el("b", null, v)); fig.appendChild(c);
        }
        frag.appendChild(fig);
      }
    }
    if (others && others.length) {
      frag.appendChild(el("p", "hint", "Not this one?"));
      const chips = el("div", "chips");
      for (const o of others) { const b = el("button", null, o.name, { type: "button" }); b.addEventListener("click", () => swap(o.symbol, o.name)); chips.appendChild(b); }
      frag.appendChild(chips);
    }
    frag.appendChild(link(site, d.url || `/stocks/${d.symbol}`, "btn", "Open full analysis on FinLit"));
    body.replaceChildren(frag);
  }
  const fmtCr = (v) => (v >= 100000 ? `₹${(v / 100000).toFixed(1)} L Cr` : `₹${Math.round(v).toLocaleString("en-IN")} Cr`);

  /** The card could not be loaded: the company is still named, with a note and the button that opens it on FinLit, so a lookup never ends in a dead end. */
  function companyFallback(body, symbol, name, r, site) {
    const frag = document.createDocumentFragment();
    const co = el("div", "co"), who = el("div");
    who.append(el("h2", null, name || symbol), el("small", null, symbol));
    co.appendChild(who);
    frag.append(co, el("p", "hint", r.message || "The card could not be loaded."), link(site, `/stocks/${encodeURIComponent(symbol)}`, "btn", "Open on FinLit"));
    body.replaceChildren(frag);
  }

  function errView(body, r, site) {
    const e = el("div", "err", r.message || "Something went wrong.");
    body.replaceChildren(e);
    if (r.kind === "text" || r.kind === "notfound") body.appendChild(link(site, "/glossary", "btn ghost", "Open the FinLit glossary"));
  }

  async function openPanel(text, rect) {
    ensureHost(); hideBubble();
    const mine = (panelState = { text });
    const { body } = frame("FinLit Ventures");
    skeleton(body);
    place(rect); panel.classList.add("on");
    const r = await send({ type: "lookup", text });
    if (panelState !== mine) return;                                        // closed, or another lookup was opened meanwhile
    const site = (r && r.site) || SITE_DEFAULT;
    if (!r || !r.ok) { errView(body, r || { message: "Something went wrong." }, site); return; }
    const hasG = !!r.glossary, hasC = !!r.company;
    if (!hasG && !hasC) {
      const nf = el("div", "term");
      nf.append(el("h2", null, r.text), el("p", "hint", r.companyListMissing ? "FinLit has no glossary term for this, and the company list could not be loaded. Check your connection and try again." : "FinLit has no glossary term or listed company with this name yet."));
      if (r.related && r.related.length) {
        nf.appendChild(el("p", "hint", "Did you mean"));
        const chips = el("div", "chips");
        for (const t of r.related) { const b = el("button", null, t.term, { type: "button" }); b.addEventListener("click", () => glossaryView(body, t, site)); chips.appendChild(b); }
        nf.appendChild(chips);
      }
      nf.appendChild(link(site, "/glossary", "btn ghost", "Open the FinLit glossary"));
      body.replaceChildren(nf);
      return;
    }
    const gBody = el("div"), cBody = el("div");
    let loadedC = false;
    const show = async (which) => {
      body.replaceChildren(which === "g" ? gBody : cBody);
      if (which === "c" && !loadedC) { loadedC = true; await loadCompany(r.company.symbol); }
    };
    const loadCompany = async (symbol, name) => {
      skeleton(cBody);
      const c = await send({ type: "company", symbol });
      if (panelState !== mine) return;
      if (!c || !c.ok) { companyFallback(cBody, symbol, name || (symbol === r.company.symbol ? r.company.name : symbol), c || { message: "Something went wrong." }, site); return; }
      companyView(cBody, c.data, site, symbol === r.company.symbol ? r.company.others : [], (s, n) => loadCompany(s, n));
    };
    if (hasG) glossaryView(gBody, r.glossary, site);
    if (hasG && hasC) {
      const tabs = el("div", "tabs", null, { role: "tablist" });
      const tc = el("button", "tab", "Company", { type: "button", role: "tab" }), tg = el("button", "tab", "Glossary", { type: "button", role: "tab" });
      const pick = (w) => { tc.setAttribute("aria-selected", String(w === "c")); tg.setAttribute("aria-selected", String(w === "g")); show(w); };
      tc.addEventListener("click", () => pick("c")); tg.addEventListener("click", () => pick("g"));
      tabs.append(tc, tg);
      panel.insertBefore(tabs, panel.querySelector(".body"));
      pick("g");                                                          // an exact glossary term wins; the company is one tap away
    } else show(hasG ? "g" : "c");
  }

  // ---- when to offer the button: only after a person has finished selecting
  function onSelect(e) {
    if (!allowed()) return;
    if (e && e.composedPath && host && e.composedPath().includes(host)) return;
    clearTimeout(timer);
    timer = setTimeout(() => { const s = selection(); if (s) showBubble(s); else hideBubble(); }, 140);
  }
  document.addEventListener("mouseup", onSelect, true);
  document.addEventListener("keyup", (e) => { if (e.key === "Shift" || e.key.startsWith("Arrow")) onSelect(e); }, true);
  document.addEventListener("mousedown", (e) => {
    if (host && e.composedPath().includes(host)) return;
    hideBubble();
    if (panel && panel.classList.contains("on") && !pinned) closePanel();
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel && panel.classList.contains("on")) closePanel(); }, true);

  // the right-click menu and the keyboard shortcut ask for the person's current selection (or the menu's text)
  try {
    chrome.runtime.onMessage.addListener((m) => {
      if (!m || m.type !== "show" || !allowed()) return;
      const s = selection();
      const text = clean(m.text) || (s && s.text);
      if (text) openPanel(text, s ? s.rect : null);
    });
  } catch { /* stale script */ }
})();
