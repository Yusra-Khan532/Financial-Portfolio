// Task #926: what moves and answers on the redesigned landing page, Compare page and plans view. Ported from the approved pack's own scripts
// (docs/design/landing-926/source: index.html and live.js), with these changes for the live site:
//   - every listener, observer, timer and element is removed when the visitor leaves (the returned function), so no other page is touched;
//   - the explorer, the company search, the plan table and the video window stay with ../golive.js, on the site's own data (opts.redesign there);
//   - "Talk to the FinLit team" sends to the site's contact address (opts.sendContact) and says so if it could not;
//   - the views are the router's: links to /#pricing, /#compare-hub and / are followed by golive.js, and the page sets the view (Landing926.tsx).
const IC_TAG = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="8" cy="8" r="6.2"/><path d="M8 7.2v3.6M8 5.1v.1"/></svg>';
const IC_PAUSE = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>';
const IC_PLAY = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 5v14l12-7z"/></svg>';
const seg = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC_PRISM = seg('<path d="M4 20V8l6-3v15M10 20V10l10 3v7M3 20h18M14 16h2M7 11v.01M7 15v.01"/>');
const IC_FUND = seg('<path d="M12 3.5a8.5 8.5 0 1 0 8.5 8.5H12z"/><path d="M15 3.8A8.5 8.5 0 0 1 20.2 9H15z"/>');
const CELL = {
  y: '<svg class="ch-ic l9-ok" viewBox="0 0 18 18" width="18" height="18" role="img" aria-label="Offered"><circle cx="9" cy="9" r="9"/><path d="M5 9.2l2.6 2.6L13 6.6"/></svg>',
  p: '<svg class="ch-ic l9-pt" viewBox="0 0 18 18" width="18" height="18" role="img" aria-label="Partly"><circle cx="9" cy="9" r="8"/><path d="M9 1a8 8 0 0 1 0 16z"/></svg>',
  n: '<svg class="ch-ic no" viewBox="0 0 18 18" width="16" height="16" role="img" aria-label="Not offered"><path d="M5.5 5.5l7 7M12.5 5.5l-7 7"/></svg>',
};
const SVG = "http://www.w3.org/2000/svg";
const esc = (s) => String(s).replace(/&(?!amp;|#)/g, "&amp;").replace(/</g, "&lt;");
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

/** One comparison article as the dialog's inside. Pure: tested. */
export function articleHtml(d) {
  const n = d.cols.length;
  const cell = (v) => CELL[v] || `<span class="ch-tx">${esc(v)}</span>`;
  const head = `<div class="ch-dr ch-dh" role="row" style="--n:${n}"><span role="columnheader">What matters</span>${d.cols.map((c, i) => `<span role="columnheader" class="${i === 0 ? "ch-dfl" : ""}">${esc(c)}</span>`).join("")}</div>`;
  const rows = d.rows.map((r) => `<div class="ch-dr" role="row" style="--n:${n}"><span class="ch-dq" role="rowheader">${esc(r[0])}</span>${r.slice(1).map((v, i) => `<span role="cell" class="${i === 0 ? "ch-dfc" : ""}">${cell(v)}</span>`).join("")}</div>`).join("");
  const picks = d.picks.map((p) => `<li><span>${esc(p[0])}</span><b>${esc(p[1])}</b></li>`).join("");
  const link = d.link ? `<a class="ch-dlink" href="${d.link[1]}" data-chx>${esc(d.link[0])} →</a>` : "";
  return `<header class="ch-dhd"><div><p class="ch-eb">${esc(d.eb)}</p><h2 id="ch-dlg-t">${esc(d.title)}</h2><p class="ch-ddate">Updated 20 Dec 2026 · No overall ranking</p></div>`
    + '<button type="button" class="ch-dx" data-chx aria-label="Close the comparison"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"/></svg></button></header>'
    + `<p class="ch-dlede">${esc(d.lede)}</p>`
    + `<div class="ch-dt" data-n="${n}" role="table" tabindex="0" aria-label="${esc(d.title)}">${head}${rows}</div>`
    + `<div class="ch-dcols"><div class="ch-dpk"><h3>A pick for each investor type</h3><ul>${picks}</ul></div>`
    + `<div class="ch-dbl"><h3>Bottom line</h3><p>${esc(d.bottom)}</p>${link}</div></div>`
    + '<p class="ch-dfn">Typical of each kind of tool; individual products vary. Information only · Not investment advice.</p>';
}

export function initLanding926({ articles, contactHtml, sendContact }) {
  const root = document.documentElement, page = document.querySelector("main .hh");
  if (!page) return { show() {}, stop() {} };
  const $ = (s, r = page) => r.querySelector(s), $$ = (s, r = page) => [...r.querySelectorAll(s)];
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const undo = [];
  let dead = false;
  const on = (t, type, fn, o) => { t.addEventListener(type, fn, o); undo.push(() => t.removeEventListener(type, fn, o)); };
  const later = (fn, ms) => { const id = setTimeout(() => { if (!dead) fn(); }, ms); undo.push(() => clearTimeout(id)); return id; };
  const frame = (fn) => requestAnimationFrame((t) => { if (!dead) fn(t); });
  const watch = (cb, o) => { const io = new IntersectionObserver(cb, o); undo.push(() => io.disconnect()); return io; };
  const canWatch = "IntersectionObserver" in window;
  const headerH = () => document.querySelector("header.top")?.offsetHeight || 64;

  /* ---------- the hero's entrance, once, on the first view; the bar deepens once the page scrolls; the cue goes for good ---------- */
  const hero = $(".hh-top"), topBar = document.querySelector("header.top");
  const enter = () => {
    if (dead || reduce || !hero || root.classList.contains("fx-vp") || root.classList.contains("fx-vc") || scrollY >= 8) return;
    hero.classList.add("rd-enter");
    later(() => hero.classList.remove("rd-enter"), 2600);
  };
  const cover = document.getElementById("ll-boot");   // the site's first-load mark is over the page: the entrance starts as it clears (lib/splash.tsx)
  if (cover?.getClientRects().length) {
    const mo = new MutationObserver(() => { if (!cover.isConnected || cover.classList.contains("ll-out")) { mo.disconnect(); enter(); } });
    mo.observe(cover, { attributes: true, attributeFilter: ["class"] });
    mo.observe(cover.parentNode, { childList: true });
    undo.push(() => mo.disconnect());
  } else enter();
  const cue = $(".hh-top .fl-cue");
  let tick = false;
  const onScroll = () => {
    if (scrollY > 8) cue?.classList.add("rd-gone");
    if (tick) return;
    tick = true;
    frame(() => { topBar?.toggleAttribute("data-rd-scrolled", scrollY > 8); tick = false; });
  };
  on(window, "scroll", onScroll, { passive: true });
  onScroll();
  undo.push(() => { hero?.classList.remove("rd-enter"); topBar?.removeAttribute("data-rd-scrolled"); });

  /* ---------- the score switch: one track, an icon each, the arrow keys ---------- */
  const tabs = $$('.l9-sx-tabs [role="tab"]'), bar = $("#scores > .l9-sx-tabs");
  if (bar && tabs.length === 2 && !$(".l9-rd-seg", bar)) {
    tabs[0].insertAdjacentHTML("afterbegin", IC_PRISM);
    tabs[1].insertAdjacentHTML("afterbegin", IC_FUND);
    const s = document.createElement("span");
    s.className = "l9-rd-seg";
    s.setAttribute("role", "presentation");
    bar.insertBefore(s, tabs[0]);
    s.append(...tabs);
  }
  const pick = (btn) => tabs.forEach((b) => {
    const is = b === btn, p = document.getElementById(b.getAttribute("aria-controls"));
    b.classList.toggle("on", is);
    b.setAttribute("aria-selected", String(is));
    b.tabIndex = is ? 0 : -1;
    if (p) { p.hidden = !is; if (is) $$(".sx-h", p).concat(p.matches(".sx-h") ? [p] : []).forEach((e) => e.classList.remove("sx-h")); }
  });
  tabs.forEach((b, k) => {
    on(b, "click", () => pick(b));
    on(b, "keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      const n = tabs[(k + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
      pick(n);
      n.focus();
    });
  });
  const showAll = () => $$(".sx-h").forEach((el) => el.classList.remove("sx-h"));
  /** a link to #mf-score opens its tab */
  const openTab = (id) => { if (tabs.length === 2 && (id === "mf-score" || id === "prism")) pick(tabs[id === "mf-score" ? 1 : 0]); };

  on(document, "click", (e) => {
    if (!e.target.closest?.(".rd-dsc")) return;
    e.preventDefault();
    e.stopPropagation();
    document.querySelector(".fl-vm .fl-vm-x")?.click();
    const d = document.querySelector("footer details.fx-dd");
    if (!d) return;
    d.open = true;
    d.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "center" });
    d.classList.remove("rd-flash");
    void d.offsetWidth;
    d.classList.add("rd-flash");
    later(() => d.querySelector("summary")?.focus({ preventScroll: true }), 700);
  }, true);

  /* ---------- dialogs: the start chooser, the comparison articles, the contact form ---------- */
  const shell = document.createElement("template");
  shell.innerHTML = contactHtml;
  const cs = shell.content.firstElementChild;
  document.body.appendChild(cs);
  undo.push(() => { cs.remove(); root.classList.remove("fx-csm-open"); });
  const start = $("#startModal"), art = $("#ch-dlg");
  let open = null, from = null;
  const can = (box) => [...box.querySelectorAll('button, input, select, textarea, a[href], [tabindex="0"]')].filter((x) => !x.disabled && x.getClientRects().length);
  const shut = (quiet) => {
    if (!open) return;
    const { el } = open, back = from;
    open = from = null;
    if (el === start) start.classList.remove("open"); else el.hidden = true;
    root.classList.remove("fx-csm-open");
    if (!quiet && back?.isConnected) back.focus({ preventScroll: true });
  };
  const show = (el, box, first, btn) => {
    shut(true);
    from = btn || document.activeElement;
    open = { el, box };
    if (el === start) start.classList.add("open"); else { el.hidden = false; root.classList.add("fx-csm-open"); }
    later(() => first()?.focus(), 30);
  };
  undo.push(() => shut(true));
  const openContact = (btn) => {
    $(".fx-csm-f", cs).hidden = false;
    $(".fx-csm-ok", cs).hidden = true;
    $(".fx-csm-err", cs).hidden = true;
    show(cs, $(".fx-csm-d", cs), () => $("input[name=name]", cs), btn);
  };
  on(document, "click", (e) => {
    const t = e.target;
    if (!t.closest) return;
    let b;
    if ((b = t.closest("#letsStart"))) { show(start, $(".l9-mbox", start), () => $("#mClose", start), b); return; }
    if ((b = t.closest("[data-cs]"))) { e.preventDefault(); openContact(b); return; }
    if ((b = t.closest("[data-cmp]")) && articles[b.dataset.cmp]) {
      e.preventDefault();
      $(".ch-dlg-in", art).innerHTML = articleHtml(articles[b.dataset.cmp]);
      show(art, $(".ch-dlg-d", art), () => $(".ch-dx", art), b);
      return;
    }
    if (!open) return;
    if (t.closest("#mClose, [data-csx], button[data-chx], div[data-chx]") || t === start) { e.preventDefault(); shut(); return; }
    if (t.closest("a[href]") && open.el.contains(t)) shut(true);   // a link in a dialog: it closes, and golive.js opens the page
  });
  on(document, "keydown", (e) => {
    if (!open) return;
    if (e.key === "Escape") { e.preventDefault(); shut(); return; }
    if (e.key !== "Tab") return;
    const f = can(open.box), a = f[0], z = f[f.length - 1];
    if (!f.length) return;
    if (!open.box.contains(document.activeElement)) { e.preventDefault(); a.focus(); }
    else if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); }
    else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); }
  });
  const form = $(".fx-csm-f", cs), err = $(".fx-csm-err", cs), errText = err.textContent;
  on(form, "submit", (e) => {
    e.preventDefault();
    const send = $(".fx-csm-send", form), v = (n) => form.elements[n].value.trim();
    if (send.disabled) return;
    const need = $$("[required]", form), bad = need.filter((x) => !x.value.trim() || (x.type === "email" && !EMAIL.test(x.value.trim())));
    need.forEach((x) => { if (bad.includes(x)) x.setAttribute("aria-invalid", "true"); else x.removeAttribute("aria-invalid"); });
    err.textContent = errText;
    err.hidden = !bad.length;
    if (bad.length) { bad[0].focus(); return; }
    const wants = $$('[name="need"]:checked', form).map((x) => x.nextElementSibling.textContent);
    const message = [`Company: ${v("company")}`, v("role") && `Role: ${v("role")}`, `Team size: ${v("size")}`, wants.length && `Needs: ${wants.join(", ")}`, v("msg") && `\n${v("msg")}`].filter(Boolean).join("\n");
    send.disabled = true;
    send.textContent = "Sending…";
    sendContact({ name: v("name"), email: v("email"), phone: v("phone") ? `+91 ${v("phone")}` : undefined, subject: "FinLit for teams", message }).then(() => {
      if (dead) return;
      const ok = $(".fx-csm-ok", cs);
      $("[data-fn]", ok).textContent = v("name").split(/\s+/)[0];
      form.reset();
      form.hidden = true;
      ok.hidden = false;
      $("button", ok).focus();
    }, () => { if (dead) return; err.textContent = "This could not be sent. Try again in a moment, or email contact@finlitventures.com."; err.hidden = false; }).finally(() => { send.disabled = false; send.textContent = "Send"; });
  });

  /* ---------- plan table: the whole column lights up under the mouse, the focus or a tap ---------- */
  const cmp = $("#compare");
  if (cmp) {
    const col = (el) => /\bk(\d)\b/.exec(el.closest?.(".lq-c, .lq-p")?.className ?? "")?.[0] ?? null;
    const hl = (k) => { if (k) cmp.dataset.hl = k; else delete cmp.dataset.hl; };
    on(cmp, "mouseover", (e) => { if (!cmp.dataset.pin && e.target.closest(".lq-t")) hl(col(e.target)); });
    on(cmp, "mouseleave", () => { if (!cmp.dataset.pin) hl(null); });
    on(cmp, "focusin", (e) => { if (e.target.closest(".lq-t")) hl(col(e.target)); });
    on(cmp, "click", (e) => {
      if (!e.target.closest(".lq-p") || !matchMedia("(hover: none)").matches) return;
      const k = col(e.target);
      if (cmp.dataset.pin === k) { delete cmp.dataset.pin; hl(null); } else { cmp.dataset.pin = k; hl(k); }
    });
  }

  /* ---------- "Try it on a company you own" ---------- */
  on(document, "click", (e) => {
    const b = e.target.closest?.("[data-try]"), inp = document.getElementById("lp-co-in");
    if (!b || !inp?.getClientRects().length) return;
    e.preventDefault();
    window.scrollTo({ top: inp.getBoundingClientRect().top + scrollY - headerH() - 24, behavior: reduce ? "auto" : "smooth" });
    later(() => inp.focus({ preventScroll: true }), 450);
  });

  // The rest of the set-up, one section at a time: the hero's once it is on the screen, every other one's a screen before the reader comes to it (until
  // then the browser does not work it out at all, views.css). Inside, the page is only read; what changes waits in a list and is done in one go at the
  // end: a read after a change makes the browser work out the page's styles again (about 50 ms on a slow phone), some forty times over.
  let changes = null;
  const change = (fn) => { if (changes) changes.push(fn); else fn(); };
  const setUp = (part) => {
    const $$ = (s, r) => (r ? [...r.querySelectorAll(s)] : [...page.querySelectorAll(s)].filter((e) => part.contains(e))), $ = (s, r) => $$(s, r)[0] ?? null;
    /* ---------- comparison tables: the active row, only while the table is on screen ---------- */
    $$(".l9-at").forEach((t) => {
      const rows = $$(".l9-ab .l9-ar", t), sc = $(".l9-scan", t);
      if (!rows.length || !sc) return;
      let i = 0, id = 0;
      const step = () => {
        const n = i, top = rows[n].offsetTop, h = rows[n].offsetHeight;
        change(() => { rows.forEach((r, j) => r.classList.toggle("on", j === n)); sc.style.top = top + "px"; sc.style.height = h + "px"; });
        i = (n + 1) % rows.length;
      };
      step();
      if (reduce) return;
      const run = (go) => { clearInterval(id); id = go ? setInterval(step, 1300) : 0; };
      undo.push(() => clearInterval(id));
      if (canWatch) watch((es) => run(es[es.length - 1].isIntersecting)).observe(t); else run(true);
    });

    /* ---------- figures count up to the figure on the page ---------- */
    if (canWatch && !reduce) {
      const small = watch((es) => es.forEach((e) => {
        if (!e.isIntersecting) return;
        small.unobserve(e.target);
        const el = e.target, to = +el.dataset.to, t0 = performance.now(), text = el.textContent;
        const f = (t) => { const k = Math.min(1, Math.max(0, (t - t0) / 1100)); el.textContent = k < 1 ? Math.round(to * (1 - Math.pow(1 - k, 3))).toLocaleString("en-IN") : text; if (k < 1) frame(f); };
        f(t0);
        undo.push(() => { el.textContent = text; });
      }), { threshold: 0.5 });
      $$(".l9-cnt").forEach((c) => small.observe(c));
      const countUp = (el) => {
        const txt = el.textContent, m = /^([^\d]*)([\d,]+)(.*)$/.exec(txt);
        if (!m) return;
        const to = +m[2].replace(/,/g, ""), comma = m[2].includes(",");
        let t0 = 0;
        el.style.minWidth = el.getBoundingClientRect().width + "px";
        const f = (n) => m[1] + (comma ? n.toLocaleString("en-IN") : String(n)) + m[3];
        const step = (t) => { t0 ||= t; const k = Math.min(1, (t - t0) / 1300); el.textContent = k < 1 ? f(Math.round(to * (1 - Math.pow(1 - k, 3)))) : txt; if (k < 1) frame(step); else el.style.minWidth = ""; };
        undo.push(() => { el.textContent = txt; el.style.minWidth = ""; });
        el.textContent = f(0);
        frame(step);
      };
      const lines = [];
      $$("#watch svg :is(path, polyline), #scores svg :is(path, polyline), #platform svg :is(path, polyline)").forEach((p) => {
        if (!p.getTotalLength || !p.getClientRects().length) return;
        const fill = p.getAttribute("fill") || getComputedStyle(p).fill;
        if (fill && fill !== "none") return;
        const len = p.getTotalLength();
        if (len < 60 || p.getBoundingClientRect().top < innerHeight) return;
        change(() => { p.style.setProperty("--len", Math.ceil(len)); p.classList.add("rd-draw"); });
        lines.push(p);
      });
      const big = watch((es) => es.forEach((e) => {
        if (!e.isIntersecting) return;
        big.unobserve(e.target);
        if (e.target.classList.contains("rd-draw")) later(() => e.target.classList.add("rd-drawn"), 250);
        else later(() => countUp(e.target), 200);
      }), { threshold: 0.4 });
      change(() => lines.forEach((p) => big.observe(p)));
      undo.push(() => lines.forEach((p) => p.classList.remove("rd-draw", "rd-drawn")));
      $$("#platform dd").filter((el) => /^\d[\d,]+\+?$/.test(el.textContent.trim())).forEach((el) => big.observe(el));
      on(window, "beforeprint", () => lines.forEach((p) => p.classList.add("rd-drawn")));
    }

    /* ---------- the six-tool rail ---------- */
    const rail = $(".sx-rail");
    if (rail) {
      const w = rail.parentNode, pv = $(".sx-prev", w), nx = $(".l9-sx-next", w), dots = $(".sx-dots", w), cards = rail.children;
      const step = () => cards[0].getBoundingClientRect().width + 14;
      const draw = () => {
        const wide = step(), left = rail.scrollLeft, seen = rail.clientWidth, all = rail.scrollWidth;
        const pages = Math.max(1, cards.length - Math.max(1, Math.round(seen / wide)) + 1), at = Math.min(Math.round(left / wide), pages - 1);
        change(() => {
          if (dots.children.length !== pages) dots.replaceChildren(...Array.from({ length: pages }, () => document.createElement("i")));
          [...dots.children].forEach((d, i) => d.classList.toggle("on", i === at));
          pv.disabled = left < 4;
          nx.disabled = left + seen >= all - 4;
        });
      };
      const go = (d) => rail.scrollBy({ left: d * step(), behavior: reduce ? "auto" : "smooth" });
      const narrow = matchMedia("(max-width: 1100px)");
      let raf = 0;
      const fit = () => {   // on tablets and phones the rail is as tall as the cards in view
        raf = 0;
        if (!narrow.matches) { if (rail.style.height) rail.style.height = ""; return; }
        const b = rail.getBoundingClientRect();
        let m = 0;
        [...cards].forEach((c) => { const k = c.getBoundingClientRect(); if (k.right > b.left + 24 && k.left < b.right - 24) m = Math.max(m, c.scrollHeight); });
        if (m) change(() => { rail.style.height = m + 4 + "px"; });
      };
      const queue = () => { raf ||= frame(() => { draw(); fit(); }); };
      on(pv, "click", () => go(-1));
      on(nx, "click", () => go(1));
      on(rail, "keydown", (e) => { if (e.key === "ArrowRight") { e.preventDefault(); go(1); } if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); } });
      on(rail, "scroll", queue, { passive: true });
      on(window, "resize", queue);
      later(queue, 300);
      draw();
      fit();
    }

    /* ---------- parts fade in as they arrive; nothing on screen is ever hidden ---------- */
    undo.push(() => $$("[data-sx]").forEach((el) => { el.classList.remove("sx-h", "l9-sx-go"); el.style.removeProperty("--sxd"); delete el.dataset.sx; }));
    if (canWatch && !reduce) {
      const GROUPS = [
        [".xt-head", ""], [".l9-brg", ""], ["#problem .l9-kcol:first-child .l9-kin", "sx-l"], ["#problem .l9-kcol:last-child .l9-kin", "sx-r"], ["#problem .l9-kcore", "sx-z"], ["#problem .l9-kin.l9-u", ""], ["#problem .l9-kcta", ""], ["#problem .l9-dwrap", "sx-z"],
        [".l9-sx-tabs", ""], ["#prism > .wrap", "sx-z"], ["#mf-score > .wrap", "sx-z"], ["#scores .fx-sd .l9-at", "sx-z"], ["#ai .l9-nstrip", ""], ["#ai .l9-at", "sx-z"],
        ["#watch .l9-wrow > .l9-wc", "sx-z"], ["#watch .sx-railw", ""], ["#watch .w_wft, #watch .w_wfs2", ""], ["#watch .w_fs2", ""], ["#watch .w_fc2", ""],
        ["#platform .wrap > :not(.xt-head)", ""], ["#start .wrap > :not(.xt-head)", ""],
      ];
      const io = watch((es) => es.forEach((x) => {
        if (!x.isIntersecting) return;
        const el = x.target;
        io.unobserve(el);
        el.classList.add("l9-sx-go");
        frame(() => el.classList.remove("sx-h"));
        later(() => { el.classList.remove("l9-sx-go"); el.style.removeProperty("--sxd"); }, 1400);
      }), { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
      const known = new Set();
      GROUPS.forEach(([sel, extra]) => {
        let k = 0, last = null;
        $$(sel).forEach((el) => {
          if (known.has(el) || !el.getClientRects().length) return;
          known.add(el);
          change(() => { el.dataset.sx = "1"; });
          const r = el.getBoundingClientRect();
          if (r.top < innerHeight * 0.9 && r.bottom > 0) return;
          if (el.parentNode !== last) { k = 0; last = el.parentNode; }
          const wait = Math.min(k++, 5) * 90 + "ms";
          change(() => {
            el.style.setProperty("--sxd", wait);
            el.classList.add("sx-h");
            if (extra) el.classList.add(extra);
            io.observe(el);
          });
        });
      });
      on(window, "beforeprint", showAll);
    }

    /* ---------- 01: the pause button, and each card's chart redrawn as it comes into view ---------- */
    const rl = $("[data-rl]"), rp = rl && $(".rl-p", rl);
    if (rp) on(rp, "click", () => {
      const off = rl.classList.toggle("l9-paused");
      rp.setAttribute("aria-label", off ? "Play the animation" : "Pause the animation");
      rp.innerHTML = off ? IC_PLAY : IC_PAUSE;
    });
    const right = $(".rl-r");
    if (right && canWatch) {
      const io = watch((es) => es.forEach((e) => { const c = e.target; c.classList.remove("l9-go"); if (e.isIntersecting) { void c.offsetWidth; c.classList.add("l9-go"); } }), { root: right, threshold: 0.35 });
      $$(".l9-cc", right).forEach((c) => io.observe(c));
    }

    /* ---------- 01: the five pillars around the coin (900px of content and wider) ---------- */
    const grid = $(".fx .l9-kgrid");
    if (grid) {
      const mk = (parent, tag, a) => { const e = document.createElementNS(SVG, tag); for (const k in a) e.setAttribute(k, a[k]); parent.appendChild(e); return e; };
      const svg = document.createElementNS(SVG, "svg");
      svg.setAttribute("class", "rd-arcsvg");
      svg.setAttribute("aria-hidden", "true");
      change(() => grid.appendChild(svg));
      undo.push(() => { svg.remove(); $$(".rd-kdot", grid).forEach((d) => d.remove()); });
      /* key, angle, side of the coin, how far its card is moved up or down; the colours are in views.css */
      const P = [["q", 132, -1, -30], ["l", 166, -1, 0], ["u", 90, 0, 0], ["a", 48, 1, -30], ["h", 14, 1, 0]].map(([k, a, side, dy]) => ({ k, a, side, dy, card: $(".l9-kin.l9-" + k, grid) })).filter((p) => p.card);
      P.forEach((p, i) => {
        p.dot = document.createElement("i");
        p.dot.className = `rd-kdot l9-${p.k}`;
        p.dot.setAttribute("aria-hidden", "true");
        p.dot.style.animationDelay = (+getComputedStyle(p.card).getPropertyValue("--k") || i) * 0.8 + "s";
        change(() => grid.appendChild(p.dot));
        on(p.card, "mouseenter", () => svg.setAttribute("data-on", p.k));
        on(p.card, "mouseleave", () => svg.removeAttribute("data-on"));
      });
      const core = $(".l9-kcore", grid), orb = core && $(".l9-korb", core);
      const lay = () => {
        const W = grid.clientWidth;
        if (W < 900) { grid.classList.remove("rd-arc"); grid.style.height = ""; $$(".l9-kin,.l9-kcore", grid).forEach((e) => { e.style.left = e.style.top = e.style.width = ""; }); return; }
        grid.classList.add("rd-arc");
        svg.replaceChildren();
        const cw = Math.min(258, Math.round(W * 0.215)), gap = 22;
        P.forEach((p) => { p.card.style.width = cw + "px"; });
        const ch = Math.max(...P.map((p) => p.card.offsetHeight)), cx = W / 2, R = Math.min(232, W * 0.2, (W / 2 - cw - gap - 8) / 0.971), cy = ch + 24 + R, ob = orb ? orb.offsetWidth : 150;
        const at = (deg, r) => { const t = (deg * Math.PI) / 180; return [cx + r * Math.cos(t), cy - r * Math.sin(t)]; };
        const lg = mk(mk(svg, "defs", {}), "linearGradient", { id: "rdArcG", x1: 0, x2: 1, y1: 0, y2: 0 });
        ["0", ".6", "1"].forEach((o, i) => mk(lg, "stop", { offset: o, class: i === 2 ? "l9-g2" : "l9-g1" }));
        mk(svg, "path", { class: "l9-ar", d: `M${at(166, R).join(" ")} A${R} ${R} 0 0 1 ${at(14, R).join(" ")}`, stroke: "url(#rdArcG)" });
        P.forEach((p) => {
          const [nx, ny] = at(p.a, R), [sx, sy] = at(p.a, ob / 2 + 8);
          let L, T, ex, ey;
          if (p.side < 0) { L = nx - gap - cw; T = ny + p.dy - ch / 2; ex = L + cw; ey = T + ch / 2; } else if (p.side > 0) { L = nx + gap; T = ny + p.dy - ch / 2; ex = L; ey = T + ch / 2; } else { L = cx - cw / 2; T = 0; ex = cx; ey = p.card.offsetHeight; }
          p.card.style.left = Math.round(L) + "px";
          p.card.style.top = Math.round(T) + "px";
          mk(svg, "path", { class: `l9-cn l9-${p.k}`, d: `M${ex} ${ey} L${nx} ${ny}` });
          mk(svg, "path", { class: `l9-sp l9-${p.k}`, d: `M${nx} ${ny} L${sx} ${sy}` });
          mk(svg, "circle", { class: `l9-nd l9-${p.k}`, cx: nx, cy: ny, r: 5 });
          p.dot.style.offsetPath = `path("M${nx.toFixed(1)} ${ny.toFixed(1)} L${sx.toFixed(1)} ${sy.toFixed(1)}")`;
        });
        const rr = ob / 2 + 9, C = 2 * Math.PI * rr;
        mk(svg, "circle", { class: "pr-bg", cx, cy, r: rr });
        ["q", "l", "a", "h", "u"].forEach((k, i) => {
          const e = mk(svg, "circle", { class: `l9-pr l9-pr${i} l9-${k}`, cx, cy, r: rr, transform: `rotate(${i * 72 - 88.5} ${cx} ${cy})` });
          e.style.setProperty("--len", (C / 5 - 6).toFixed(2) + "px");
          e.style.setProperty("--c", C.toFixed(2) + "px");
        });
        mk(svg, "ellipse", { class: "l9-ped l9-p1", cx, cy: cy + ob / 2 + 27, rx: ob * 0.8, ry: 11 });
        mk(svg, "ellipse", { class: "l9-ped l9-p2", cx, cy: cy + ob / 2 + 27, rx: ob * 0.5, ry: 6 });
        if (core) { core.style.left = Math.round(cx - 130) + "px"; core.style.top = Math.round(cy - ob / 2 - (orb ? orb.offsetTop : 0)) + "px"; }
        grid.style.height = Math.ceil((core ? core.offsetTop + core.offsetHeight : cy + ob) + 4) + "px";
      };
      let t = 0;
      const queue = () => { clearTimeout(t); t = later(lay, 60); };
      if (window.ResizeObserver) { const ro = new ResizeObserver(queue); ro.observe(grid); undo.push(() => ro.disconnect()); }
      on(window, "resize", queue);
      document.fonts?.ready?.then(() => { if (!dead) queue(); });
      change(lay);
    }

    /* ---------- gold links between a score's label and its block, both ways ---------- */
    const lit = new Set();
    const link = (lab, blocks) => {
      blocks = blocks.filter(Boolean);
      if (!lab || !blocks.length) return;
      const set = (v) => { blocks.forEach((b) => b.classList.toggle("rd-lit", v)); lab.classList.toggle("rd-lit-f", v); };
      lit.add(set);
      on(lab, "mouseenter", () => set(true));
      on(lab, "mouseleave", () => set(false));
      on(lab, "focus", () => set(true));
      on(lab, "blur", () => set(false));
      on(lab, "pointerdown", (e) => {   // by tap: the same label again takes it off (the tap's own hover and focus come after this)
        if (e.pointerType === "mouse") return;
        const was = lab.classList.contains("rd-lit-f");
        later(() => { lit.forEach((f) => f(false)); if (!was) set(true); }, 350);
      });
      on(blocks[0], "click", (e) => {   // phones do not show the labels: a tap on the block itself lights it, and a second tap takes it off
        if (!e.pointerType || e.pointerType === "mouse" || e.target.closest("a, button")) return;
        const was = blocks[0].classList.contains("rd-lit");
        lit.forEach((f) => f(false));
        if (!was) set(true);
      });
      blocks.forEach((b) => { on(b, "mouseenter", () => lab.classList.add("rd-lit-f")); on(b, "mouseleave", () => lab.classList.remove("rd-lit-f")); });
    };
    const pf = $$("#prism .hpz-feat");
    link(pf[0], [$("#prism .nx-fund")]);
    link(pf[1], [$("#prism .nx-tech")]);
    const bars = $$("#mf-score .nx-mbar"), total = $("#mf-score .nx-total");
    $$("#mf-score .hpz-feat").forEach((l, i) => link(l, [bars[i], total]));

    /* ---------- on phones a chart's labels stay at 11.5px or more, however small the chart is drawn (views.css uses the size set here) ---------- */
    const charts = $$("#watch svg").filter((s) => s.getAttribute("viewBox") && $("text", s));
    const label = () => charts.forEach((s) => {
      // how small it is drawn: from its own size, not the one on the screen, as a card not yet in view has another; a card at rest is at 97%
      const c = getComputedStyle(s), [, , w, h] = s.getAttribute("viewBox").split(/[\s,]+/).map(Number);
      const k = s.getClientRects().length ? Math.min(parseFloat(c.width) / w, parseFloat(c.height) / h) * .97 : 0;
      if (k) change(() => s.style.setProperty("--ui-fs-l926-label", Math.max(11.5, 11.55 / k).toFixed(2) + "px"));
    });
    if (charts.length) {
      label();
      on(window, "resize", label);
      undo.push(() => charts.forEach((s) => s.style.removeProperty("--ui-fs-l926-label")));
    }

    /* ---------- "Disclaimer" on every product picture ---------- */
    const tagBtn = (cls) => { const b = document.createElement("button"); b.type = "button"; b.className = "rd-dsc" + cls; b.setAttribute("aria-label", "Disclaimer: example picture"); b.innerHTML = IC_TAG + "Disclaimer"; undo.push(() => b.remove()); return b; };
    const tag = (host, pos) => {
      if (!host || $(":scope > .rd-dsc", host)) return;
      const b = tagBtn(pos ? "" : " rd-in");
      const loose = pos && getComputedStyle(host).position === "static";
      if (pos) Object.assign(b.style, pos);
      change(() => { if ($(":scope > .rd-dsc", host)) return; if (loose) host.classList.add("rd-dsc-h"); host.appendChild(b); });
    };
    tag($(".lp-vid"), { top: "6px", right: "12px" });
    tag($(".l9-rl"), { right: "64px", bottom: "16px", zIndex: "30" });
    $$("#prism .lp-sh-cap, #mf-score .lp-sh-cap").forEach((c) => tag(c));
    $$("#watch .l9-wv, #watch .w_fv").forEach((w) => {
      const top = $$(".ms-top", w).find((t) => t.offsetWidth > 0)   /* the one on screen: a picture can hold several, one at a time */;
      if (top) { if (!$(".rd-dsc", top)) change(() => { if (!$(".rd-dsc", top)) top.insertBefore(tagBtn(" rd-bar"), $(":scope > b", top)); }); return; }
      const lab = w.closest(".l9-wc")?.querySelector(".l9-web");
      if (lab) { tag(lab); change(() => lab.classList.add("rd-web")); } else tag(w, { right: "8px", top: "8px" });
    });
    if (part === hero) {   // the video window, which golive.js adds to the page
      const mo = new MutationObserver(() => { const p = document.querySelector(".fl-vm .fl-vm-b p"); if (p) tag(p); });
      mo.observe(document.body, { childList: true });
      undo.push(() => mo.disconnect());
    }
  };
  const setUpAll = (list) => {
    const todo = changes = [];
    list.forEach(setUp);
    changes = null;
    todo.forEach((f) => f());
  };
  /* ---------- the wall: one row a frame once the first view is on the screen (views.css) ---------- */
  const waiting = $$("#problem :is(.rr-mv, .rc-mv)");
  const nextRow = () => {
    const row = waiting.shift();
    if (row) { row.dataset.drawn = ""; frame(() => later(nextRow, 0)); }
  };
  frame(() => frame(() => later(nextRow, 0)));

  const parts = $$(":scope > section");
  frame(() => frame(() => later(() => {
    if (!canWatch) { setUpAll(parts); return; }
    const near = watch((es) => { const now = es.filter((e) => e.isIntersecting).map((e) => e.target); now.forEach((x) => near.unobserve(x)); if (now.length) setUpAll(now); }, { rootMargin: "100% 0px" });
    parts.forEach((x) => near.observe(x));
  }, 0)));

  return {
    /** the address now asks for this part of the page ("" for the top): nothing on the way to it stays hidden */
    show(id) { shut(true); openTab(id); if (id) showAll(); },
    stop() { dead = true; undo.reverse().forEach((f) => f()); },
  };
}
