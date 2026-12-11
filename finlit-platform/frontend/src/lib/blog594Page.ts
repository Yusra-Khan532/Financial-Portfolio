// Task #594: the article page's behaviour, ported from the handoff's assets/blog.js (content/blog) to run on the article's own content inside the
// React page, and undone when the reader leaves (every listener removed, the voice stopped). No library. The ids and classes are the handoff's with the
// blg- prefix (content/blog/port_to_site.py). The menu and the reading bar of blog.js are the site's own header here, so they are not ported; the
// reading bar is drawn by pages/Blog594.tsx.
import { emailOk } from "./blog594";

type Gloss = Record<string, [string, string]>;
export type ArticleOptions = {
  glossary: Gloss;
  /** Opens a site address inside the app (react-router), so a link in the article does not reload the page. */
  go: (to: string) => void;
  /** Sends the newsletter address; resolves to the line to show, or rejects with the error line. */
  subscribe: (email: string) => Promise<string>;
  canonical: string;
};

const FS_KEY = "finlit-fs";
const store = {
  get: (k: string) => { try { return window.localStorage.getItem(k); } catch { return null; } },
  set: (k: string, v: string) => { try { window.localStorage.setItem(k, v); } catch { /* private mode: the size still changes, it is only not kept */ } },
};
export const RATES = [1, 1.25, 1.5, 0.75];
/** The text size the A- / A+ buttons give: one step, kept between 15 and 24 px. */
export const nextSize = (fs: number, up: boolean) => Math.max(15, Math.min(24, fs + (up ? 1 : -1)));

/** The article's text cut into pieces the device's voice reads one after another (about 220 characters, whole sentences). */
export function speechChunks(text: string): string[] {
  const parts = text.replace(/\s+/g, " ").match(/[^.!?]+[.!?]+["')\]]*\s*|[^.!?]+$/g) || [text];
  const out: string[] = [];
  let cur = "";
  for (const p of parts) { if ((cur + p).length > 220 && cur) { out.push(cur); cur = p; } else { cur += p; } }
  if (cur.trim()) out.push(cur);
  return out;
}

const PLAY = '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7.5-4.5z" fill="#1f6b49"/></svg>';
const PAUSE = '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 2h2v8H3zM7 2h2v8H7z" fill="#1f6b49"/></svg>';

/** Wires one article's content (`root`, the element holding the ported HTML). Returns the function that undoes it all. */
export function initArticle(root: HTMLElement, o: ArticleOptions): () => void {
  const undo: (() => void)[] = [];
  const on = <K extends keyof HTMLElementEventMap>(el: EventTarget | null | undefined, ev: K | string, fn: (e: never) => void, opts?: AddEventListenerOptions) => {
    if (!el) return;
    el.addEventListener(ev, fn as EventListener, opts);
    undo.push(() => el.removeEventListener(ev, fn as EventListener, opts));
  };
  const $ = <T extends Element = HTMLElement>(s: string, r: ParentNode = root) => r.querySelector<T & Element>(s) as T | null;
  const $$ = <T extends Element = HTMLElement>(s: string, r: ParentNode = root) => Array.from(r.querySelectorAll(s)) as T[];
  /** The element of the article with this id (looked up without building a selector from the text). */
  const byId = (id: string) => (id ? $$("[id]").find((e) => e.id === id) ?? null : null);

  /* Links inside the article: a site address opens inside the app; an outside source, a download and a jump within the page work as links do. */
  on(root, "click", (e: MouseEvent) => {
    const a = (e.target as Element | null)?.closest?.("a");
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const href = a.getAttribute("href") || "";
    if (!href.startsWith("/") || href.startsWith("//") || a.hasAttribute("download") || a.target) return;
    e.preventDefault();
    o.go(href);
  });

  /* Text size (A- / A+), remembered */
  const prose = $(".blg-prose");
  if (prose) {
    const saved = store.get(FS_KEY);
    let fs = saved ? parseInt(saved, 10) : Math.round(parseFloat(getComputedStyle(prose).getPropertyValue("--fs")) || 18);
    if (!Number.isFinite(fs)) fs = 18;
    fs = Math.max(15, Math.min(24, fs));
    if (saved) prose.style.setProperty("--fs", `${fs}px`);
    $$("[data-size]").forEach((b) => on(b, "click", () => { fs = nextSize(fs, b.dataset.size === "up"); prose.style.setProperty("--fs", `${fs}px`); store.set(FS_KEY, String(fs)); }));
  }

  /* Listen (free: the device's own voice) */
  const listenBtn = $("#blg-listen");
  if (listenBtn && prose) {
    const synth: SpeechSynthesis | undefined = "speechSynthesis" in window ? window.speechSynthesis : undefined;
    const player = $(".blg-player"), status = $(".blg-player .blg-status"), track = $(".blg-player .blg-track span"), pctEl = $(".blg-player .blg-pct");
    const label = $("#blg-listen .blg-label"), icon = $("#blg-listen .blg-dot");
    const idle = label?.textContent || "Listen free";
    let rate = 1, chunks: string[] = [], idx = 0, playing = false, paused = false;
    let current: (SpeechSynthesisUtterance & { stale?: boolean }) | null = null;
    const collect = () => {
      const clone = prose.cloneNode(true) as HTMLElement;
      clone.querySelectorAll("sup, .blg-no-listen, script, .blg-table-box, .blg-stats, .blg-feature, .blg-sources, .blg-faq, .blg-glossary-list, .blg-helpful, .blg-author, .blg-disclaimer, .blg-updated").forEach((n) => n.remove());
      return speechChunks(`${$(".blg-a-head h1")?.textContent || ""}. ${clone.textContent || ""}`);
    };
    const ui = () => {
      if (icon) icon.innerHTML = playing && !paused ? PAUSE : PLAY;
      if (label) label.textContent = !playing ? idle : (paused ? "Resume" : "Pause");
      listenBtn.setAttribute("aria-pressed", playing && !paused ? "true" : "false");
      player?.classList.toggle("blg-on", playing);
      const pct = chunks.length ? Math.round((idx / chunks.length) * 100) : 0;
      if (track) track.style.width = `${pct}%`;
      if (pctEl) pctEl.textContent = `${pct}%`;
      if (status) status.textContent = paused ? "Paused" : `Reading aloud at ${rate}×`;
    };
    const speakNext = () => {
      if (!synth) return;
      if (idx >= chunks.length) { playing = false; paused = false; idx = 0; ui(); return; }
      const u: SpeechSynthesisUtterance & { stale?: boolean } = new SpeechSynthesisUtterance(chunks[idx]);
      u.lang = "en-IN"; u.rate = rate;
      u.onend = () => { if (!playing || u.stale) return; idx++; ui(); speakNext(); };
      current = u; synth.speak(u);
    };
    const stop = () => { playing = false; paused = false; idx = 0; if (current) current.stale = true; synth?.cancel(); ui(); };
    on(listenBtn, "click", () => {
      if (!synth || typeof SpeechSynthesisUtterance === "undefined") { const err = $(".blg-tts-err"); if (err) err.style.display = "block"; return; }
      if (playing && !paused) { synth.pause(); paused = true; ui(); return; }
      if (playing && paused) { synth.resume(); paused = false; ui(); return; }
      chunks = collect(); idx = 0; playing = true; paused = false; synth.cancel(); ui(); speakNext();
    });
    on($("#blg-stop"), "click", stop);
    on($("#blg-rate"), "click", (e: MouseEvent) => {
      rate = RATES[(RATES.indexOf(rate) + 1) % RATES.length]; (e.currentTarget as HTMLElement).textContent = `${rate}×`;
      if (playing && !paused) { if (current) current.stale = true; synth?.cancel(); speakNext(); }
      ui();
    });
    on(window, "pagehide", () => synth?.cancel());
    undo.push(() => { if (playing) { if (current) current.stale = true; synth?.cancel(); } });   // leaving the article stops the voice
  }

  /* Copy link (the share sheet on a phone) */
  const copyBtn = $("#blg-copy");
  if (copyBtn) {
    let t = 0;
    on(copyBtn, "click", () => {
      const txt = copyBtn.querySelector(".blg-label");
      const done = (m: string) => { if (txt) txt.textContent = m; window.clearTimeout(t); t = window.setTimeout(() => { if (txt) txt.textContent = "Copy link"; }, 2000); };
      if (navigator.share && window.matchMedia("(max-width:720px)").matches) { navigator.share({ title: document.title, url: o.canonical }).catch(() => {}); return; }
      (navigator.clipboard ? navigator.clipboard.writeText(o.canonical) : Promise.reject(new Error("no clipboard"))).then(() => done("Link copied"), () => done("Copy failed"));
    });
    undo.push(() => window.clearTimeout(t));
  }

  /* Printing opens every FAQ answer, then puts them back */
  const openAll = () => $$<HTMLDetailsElement>(".blg-faq details").forEach((d) => { d.dataset.wasOpen = d.open ? "1" : ""; d.open = true; });
  const restore = () => $$<HTMLDetailsElement>(".blg-faq details").forEach((d) => { d.open = !!d.dataset.wasOpen; });
  on(window, "beforeprint", openAll);
  on(window, "afterprint", restore);

  /* Tough words: the plain meaning in a small dialog */
  const pop = $("#blg-popover");
  if (pop) {
    const G = o.glossary;
    let openBtn: HTMLElement | null = null;
    const close = () => { pop.hidden = true; if (openBtn) { openBtn.setAttribute("aria-expanded", "false"); openBtn.focus({ preventScroll: true }); } openBtn = null; };
    const open = (btn: HTMLElement) => {
      const t = G[btn.dataset.term || ""]; if (!t) return;
      if (openBtn) openBtn.setAttribute("aria-expanded", "false");
      openBtn = btn; btn.setAttribute("aria-expanded", "true");
      const s = pop.querySelector("strong"), p = pop.querySelector("p");
      if (s) s.textContent = t[0];
      if (p) p.textContent = t[1];
      pop.hidden = false;
      const r = btn.getBoundingClientRect(), w = pop.offsetWidth, box = root.getBoundingClientRect();
      // placed inside the article box (position: absolute against .blg): the handoff placed it against the page
      const left = Math.min(Math.max(16, r.left), document.documentElement.clientWidth - w - 16) - box.left;
      pop.style.left = `${left}px`; pop.style.top = `${r.bottom - box.top + 8}px`;
      pop.querySelector("button")?.focus({ preventScroll: true });
    };
    $$(".blg-gl").forEach((b) => {
      b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-controls", "blg-popover");
      on(b, "click", (e: MouseEvent) => { e.stopPropagation(); if (openBtn === b) close(); else open(b); });
    });
    $$("[data-jump]").forEach((b) => on(b, "click", () => {
      const target = $$(".blg-gl").find((g) => g.dataset.term === b.dataset.jump); if (!target) return;
      target.scrollIntoView({ block: "center" });
      const id = window.setTimeout(() => open(target), 350);
      undo.push(() => window.clearTimeout(id));
    }));
    on(pop.querySelector("button"), "click", close);
    on(document, "click", (e: MouseEvent) => { if (!pop.hidden && !pop.contains(e.target as Node)) close(); });
    on(document, "keydown", (e: KeyboardEvent) => { if (e.key === "Escape" && !pop.hidden) close(); });
  }

  /* Contents: the section in view is marked */
  const tocLinks = $$<HTMLAnchorElement>(".blg-toc a");
  if (tocLinks.length && "IntersectionObserver" in window) {
    const io = new IntersectionObserver((es) => {
      es.forEach((en) => { if (en.isIntersecting) tocLinks.forEach((a) => a.classList.toggle("blg-on", a.getAttribute("href") === `#${en.target.id}`)); });
    }, { rootMargin: "-20% 0px -70% 0px" });
    tocLinks.forEach((a) => { const s = byId((a.getAttribute("href") || "").slice(1)); if (s) io.observe(s); });
    undo.push(() => io.disconnect());
  }

  /* Was this helpful? */
  $$(".blg-helpful [data-vote]").forEach((b) => on(b, "click", () => {
    const box = b.closest(".blg-helpful"); if (!box) return;
    const q = box.querySelector<HTMLElement>(".blg-q"), m = box.querySelector<HTMLElement>(".blg-thanks");
    if (q) q.hidden = true;
    if (m) { m.hidden = false; m.textContent = b.dataset.vote === "yes" ? "Thanks. Glad it helped." : "Thanks. Tell us what was missing at contact@finlitventures.com."; }
  }));

  /* Keep reading tabs (mouse and arrow keys) */
  $$('[role="tablist"][data-tabs]').forEach((list) => {
    const tabs = $$<HTMLElement>('[role="tab"]', list);
    const select = (t: HTMLElement) => tabs.forEach((x) => {
      const yes = x === t; x.setAttribute("aria-selected", yes ? "true" : "false"); x.tabIndex = yes ? 0 : -1;
      const panel = byId(x.getAttribute("aria-controls") || ""); if (panel) panel.hidden = !yes;
    });
    tabs.forEach((t, i) => {
      on(t, "click", () => select(t));
      on(t, "keydown", (e: KeyboardEvent) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (d) { const n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus(); } });
    });
  });

  /* Newsletter */
  $$<HTMLFormElement>(".blg-news form").forEach((f) => on(f, "submit", (e: SubmitEvent) => {
    e.preventDefault();
    const input = f.querySelector<HTMLInputElement>('input[type="email"]'), msg = f.querySelector<HTMLElement>(".blg-msg");
    if (!input || !msg) return;
    const say = (text: string, bad: boolean) => { msg.hidden = false; msg.classList.toggle("blg-bad", bad); msg.textContent = text; };
    if (!emailOk(input.value)) { say("Enter a full email address, like you@example.com.", true); input.focus(); return; }
    o.subscribe(input.value.trim()).then((line) => { say(line, false); f.reset(); }, (err: Error) => say(err.message, true));
  }));

  return () => { while (undo.length) { try { undo.pop()!(); } catch { /* already gone */ } } };
}
