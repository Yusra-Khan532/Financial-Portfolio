/* Live behaviours copied from finlitventures.com: header menus, theme, hero tour and company card,
   platform explorer with clip previews, score expanders, plan table, plan paths, opening animation,
   launch card, word of the day, phone menu. States come from data/states.json. */
{
const SITE = 'https://finlitventures.com';
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const root = document.documentElement;
const phoneQ = matchMedia('(max-width: 760px)');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
let S = null;
const rdTv = d => { if (!d || !/media\/tour-/.test(d.src || '')) return d; const dk = document.documentElement.getAttribute('data-theme') === 'dark'; return Object.assign({}, d, { src: dk ? 'media/tour-light.mp4' : 'media/tour-dark.mp4', poster: dk ? 'img/tour-light-poster.jpg' : 'img/tour-dark-poster.jpg' }); };                       // states.json
const store = { get(k) { try { return localStorage.getItem(k) } catch (e) { return null } }, set(k, v) { try { localStorage.setItem(k, v) } catch (e) {} } };
const sess = { get(k) { try { return sessionStorage.getItem(k) } catch (e) { return null } }, set(k, v) { try { sessionStorage.setItem(k, v) } catch (e) {} } };
const frag = h => { const t = document.createElement('template'); t.innerHTML = h; return t.content; };
const swap = (el, h) => { const n = frag(h).firstElementChild; el.replaceWith(n); return n; };

/* ---------- theme (live: data-theme light|dark, saved as finlit-theme) */
const tour = () => $('video.lp-tour');
function applyTheme(t) {
  root.setAttribute('data-theme', t);
  const v = tour();
  if (v) {
    const src = t === 'dark' ? 'media/tour-light.mp4' : 'media/tour-dark.mp4';
    const poster = t === 'dark' ? 'img/tour-light-poster.jpg' : 'img/tour-dark-poster.jpg';
    if (!v.getAttribute('src') || !v.getAttribute('src').endsWith(src)) {
      const playing = !v.paused; v.setAttribute('src', src); v.setAttribute('poster', poster);
      if (playing || v.dataset.auto === '1') v.play().catch(() => {});
    }
  }
  $$('.flh-theme').forEach(b => {
    const dark = t === 'dark';
    b.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
    b.setAttribute('title', dark ? 'Switch to light theme' : 'Switch to dark theme');
    if (S) b.innerHTML = dark ? S.sunIcon : S.moonIcon;
  });
}
{ const saved = store.get('finlit-theme'); const given = root.getAttribute('data-theme');
  applyTheme(saved === 'dark' || saved === 'light' ? saved : (given === 'dark' ? 'dark' : 'light')); }
document.addEventListener('click', e => {
  const b = e.target.closest('.flh-theme'); if (!b) return;
  const t = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  store.set('finlit-theme', t); applyTheme(t);
});

/* ---------- small "opens on the live site" pop for actions that need the live app */
function livePop(anchor, text, href) {
  closeLivePop();
  const p = document.createElement('div'); p.className = 'fx-livepop'; p.setAttribute('role', 'status');
  p.innerHTML = `<span>${text}</span><a href="${href}">Open on finlitventures.com →</a>`;
  document.body.appendChild(p);
  const r = anchor.getBoundingClientRect();
  p.style.top = Math.min(innerHeight - 80, r.bottom + 8) + 'px';
  p.style.left = Math.max(12, Math.min(innerWidth - p.offsetWidth - 12, r.left + r.width / 2 - p.offsetWidth / 2)) + 'px';
  popOff = ev => { if (!ev.target.closest('.fx-livepop')) closeLivePop(); };
  setTimeout(() => document.addEventListener('click', popOff), 0);
}
let popOff = null;
function closeLivePop() { $$('.fx-livepop').forEach(p => p.remove()); if (popOff) { document.removeEventListener('click', popOff); popOff = null; } }

/* ---------- header (desktop / phone markup, as live switches at 760px) */
function renderHeader() {
  if (!S) return;
  const h = $('header.top'); if (!h) return;
  const want = phoneQ.matches ? 'p' : 'd';
  if (h.dataset.v === want) return;
  const n = swap(h, want === 'p' ? S.hdrPhone : S.hdrDesk); n.dataset.v = want;
  applyTheme(root.getAttribute('data-theme'));
}
function closeMenus(except) {
  $$('header.top .flh-m.is-open').forEach(m => { if (m === except) return; m.classList.remove('is-open'); const b = $('.flh-mb', m); b && b.setAttribute('aria-expanded', 'false'); const p = $('.flh-pnl', m); p && p.remove(); });
}
document.addEventListener('click', e => {
  const mb = e.target.closest('header.top .flh-mb');
  if (mb) {
    const m = mb.closest('.flh-m'); const open = m.classList.contains('is-open');
    closeMenus(m);
    if (open) { closeMenus(); return; }
    const key = mb.textContent.trim(); const pnl = S && S.menus[key];
    if (pnl) { mb.insertAdjacentHTML('afterend', pnl); m.classList.add('is-open'); mb.setAttribute('aria-expanded', 'true'); }
    return;
  }
  if (!e.target.closest('header.top .flh-pnl')) closeMenus();
  if (e.target.closest('.flh-search, .flh-find')) { e.preventDefault(); livePop(e.target.closest('button'), 'Search runs on the live site.', SITE + '/research'); return; }
  if (e.target.closest('.flh-ai')) { e.preventDefault(); livePop(e.target.closest('button'), 'FinLit AI answers on the live site.', SITE + '/'); return; }
  if (e.target.closest('.flh-burger') || e.target.closest('nav.flh-bb button')) { openSheet(); return; }
  if (e.target.closest('.flh-wod')) { openWod(); return; }
  const ck = e.target.closest('footer button'); if (ck && /cookie/i.test(ck.textContent)) { livePop(ck, 'Cookie settings are kept by the live site.', SITE + '/legal/privacy'); return; }
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') { closeMenus(); closeSheet(); closeWod(); closeVm(); closeModal(); closeLivePop(); hideFls(); } });

/* ---------- phone menu sheet + word of the day */
function openSheet() { if (!S || $('.flh-pm')) return; document.body.insertAdjacentHTML('beforeend', '<div class="fx-scrim" data-k="pm"></div>' + S.sheet); $('.flh-pm').addEventListener('click', e => { if (e.target.closest('button[aria-label*="Close"], .flh-pm-x')) closeSheet(); }); }
function closeSheet() { $$('.flh-pm, .fx-scrim[data-k="pm"]').forEach(x => x.remove()); }
document.addEventListener('click', e => { if (e.target.matches('.fx-scrim[data-k="pm"]')) closeSheet(); });
function openWod() { if (!S || $('.wod-panel')) return; document.body.insertAdjacentHTML('beforeend', S.wod); }
function closeWod() { $$('.wod-panel, .wod-scrim').forEach(x => x.remove()); }
document.addEventListener('click', e => {
  if (e.target.closest('.wod-x') || e.target.matches('.wod-scrim')) closeWod();
  const bm = e.target.closest('.wod-bm'); if (bm) bm.setAttribute('aria-pressed', bm.getAttribute('aria-pressed') === 'true' ? 'false' : 'true');
});

/* ---------- extension banner */
document.addEventListener('click', e => { const x = e.target.closest('aside.ext-banner button'); if (x && /close|dismiss/i.test(x.getAttribute('aria-label') || '')) { x.closest('aside').remove(); store.set('fx-ext-banner', '0'); } });
if (store.get('fx-ext-banner') === '0') { const b = $('aside.ext-banner'); b && b.remove(); }

/* ---------- hero: tour video, company card, scroll cue */
let tourIO = null;
function initTour() {
  const v = tour(); if (!v || v.hidden || v.closest('[hidden]')) return;
  v.muted = true; v.dataset.auto = '1'; v.preload = 'auto';
  const start = () => { if (!reduce) v.play().catch(() => {}); };
  if (tourIO) tourIO.disconnect();
  if ('IntersectionObserver' in window) { tourIO = new IntersectionObserver(es => es.forEach(x => { if (x.isIntersecting && v.dataset.user !== 'pause') start(); else if (!x.isIntersecting) v.pause(); }), { threshold: .2 }); tourIO.observe(v); } else start();
}
{
  initTour();
  document.addEventListener('click', e => {
    const p = e.target.closest('.lp-vc-p'); const v = tour();
    if (p && v) { if (v.paused) { v.dataset.user = ''; v.play().catch(() => {}); p.classList.add('is-on'); p.setAttribute('aria-label', 'Pause the tour'); } else { v.dataset.user = 'pause'; v.pause(); p.classList.remove('is-on'); p.setAttribute('aria-label', 'Play the tour'); } return; }
    if (e.target.closest('.lp-vc-f') || e.target.closest('.lp-tourb')) { openVm({ title: 'FinLit in 40 seconds', k: 'Product tour · About 45 seconds', src: root.getAttribute('data-theme') === 'dark' ? 'media/tour-light.mp4' : 'media/tour-dark.mp4', d: 'Screener, company report, FinLit Prism, sector pages, Mutual Fund Score and portfolio.', go: SITE + '/login?mode=signup', gt: 'Start free →' }); return; }
    if (e.target.closest('.fl-cue')) { const n = $('#problem'); n && n.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' }); return; }
  });
  // company card: a "Try" chip (or a typed name) swaps the tour for the live company card, as live does
  function heroSwap(h) { const sec = $('section.hh-top'); if (!sec || !h) return; swap(sec, h); initTour(); applyTheme(root.getAttribute('data-theme')); }
  function showCo(name) { if (!S || !S.chips[name]) return; heroSwap(S.chips[name]); const inp = $('section.hh-top .lp-co input'); if (inp) inp.value = name === 'Reliance' ? 'Reliance Industries' : name; }
  document.addEventListener('click', e => {
    const chip = e.target.closest('section.hh-top .lp-co-try button');
    if (chip) { e.preventDefault(); showCo(chip.textContent.trim()); return; }
    if (e.target.closest('section.hh-top .lp-co-x, section.hh-top .lp-co-back')) { e.preventDefault(); S && heroSwap(S.heroBase); }
  });
  document.addEventListener('keydown', e => {
    const inp = e.target.closest && e.target.closest('section.hh-top .lp-co input'); if (!inp || e.key !== 'Enter') return;
    e.preventDefault(); const q = inp.value.trim().toLowerCase(); if (!q) return;
    const names = { reliance: 'Reliance', hdfc: 'HDFC Bank', infosys: 'Infosys', infy: 'Infosys', itc: 'ITC' };
    const hit = Object.keys(names).find(k => q.includes(k));
    if (hit) showCo(names[hit]); else livePop(inp, `Search for “${inp.value.trim().replace(/[<>&"]/g, '')}” runs on the live site.`, SITE + '/research?q=' + encodeURIComponent(inp.value.trim()));
  });
}

/* ---------- platform explorer (live: area tabs, tool list, detail) */
let platKey = '1_0';
function renderPlat() {
  if (!S) return; const ex = $('#lp-ex'); if (!ex) return;
  const set = phoneQ.matches ? S.platP : S.platD; const h = set[platKey] || set['1_0'];
  const n = swap(ex, h); n.dataset.k = platKey;
}
document.addEventListener('click', e => {
  const ex = e.target.closest('#lp-ex'); if (!ex || !S) return;
  if (e.target.closest('[data-rec]')) return;                 // video chip handled below
  const a = e.target.closest('.lp-ex-a button');
  if (a) { const i = $$('.lp-ex-a button', ex).indexOf(a); platKey = i + '_0'; renderPlat(); return; }
  const t = e.target.closest('.lp-ex-t > button');
  if (t) { const ai = platKey.split('_')[0]; const j = $$('.lp-ex-t > button', ex).indexOf(t);
    const set = phoneQ.matches ? S.platP : S.platD;
    if (phoneQ.matches && t.getAttribute('aria-expanded') === 'true') { const di = t.nextElementSibling; if (di && di.classList.contains('lp-ex-di')) di.remove(); t.setAttribute('aria-expanded', 'false'); return; }
    if (set[ai + '_' + j]) { platKey = ai + '_' + j; renderPlat(); } }
});
/* clip preview on hover, video window on click (live: lp-pop + fl-vm) */
let popT = 0;
document.addEventListener('pointerover', e => {
  const c = e.target.closest('#lp-ex [data-rec]'); if (!c || !S || e.pointerType !== 'mouse') return;
  const name = c.getAttribute('data-rec'); const d = rdTv(S.vm[name]); if (!d) return;
  clearTimeout(popT); let p = $('.lp-pop'); if (!p) { document.body.insertAdjacentHTML('beforeend', S.pop); p = $('.lp-pop'); }
  const r = c.getBoundingClientRect();
  $('.lp-pop-v', p).style.backgroundImage = `url("${d.poster}")`; $('b', p).textContent = name;
  p.hidden = false; p.style.position = 'fixed';
  { const col = c.closest('.lp-ex-t'); const cr = col ? col.getBoundingClientRect() : r; const pw = p.offsetWidth || 340; p.style.left = Math.max(8, Math.min(innerWidth - pw - 8, (col ? cr.right - pw - 12 : r.left))) + 'px'; } p.style.top = (r.bottom + 8 + 220 > innerHeight ? r.top - 8 - p.offsetHeight : r.bottom + 8) + 'px';
});
document.addEventListener('pointerout', e => { if (e.target.closest('#lp-ex [data-rec]')) { popT = setTimeout(() => { const p = $('.lp-pop'); if (p) p.hidden = true; }, 120); } });
document.addEventListener('click', e => {
  const c = e.target.closest('#lp-ex [data-rec]'); if (!c || !S) return;
  e.preventDefault(); e.stopPropagation(); const p = $('.lp-pop'); if (p) p.hidden = true;
  const name = c.getAttribute('data-rec'); const d = rdTv(S.vm[name]); if (!d) return;
  openVm(Object.assign({ title: name }, d));
}, true);
let vmLast = null;
function openVm(d) {
  closeVm(); vmLast = document.activeElement;
  const esc = s => String(s || '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const k = d.k || 'Short video · About 7 seconds';
  document.body.insertAdjacentHTML('beforeend', `<div class="fl-vm" role="dialog" aria-modal="true" aria-label="${esc(d.title)}: a short video"><div class="fl-vm-c"><div class="fl-vm-h"><div class="fl-vm-t"><p class="fl-vm-k"><span class="fl-vm-dot" aria-hidden="true"></span>${esc(k)}</p><h3>${esc(d.title)}</h3></div><button type="button" class="fl-vm-x" aria-label="Close the video"><svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"></path></svg></button></div><div class="fl-vm-v"><video src="${esc(d.src)}" ${d.poster ? `poster="${esc(d.poster)}"` : ''} autoplay muted loop playsinline controls preload="auto" aria-label="${esc(d.title)} on the live site"></video></div><div class="fl-vm-b"><p>${esc(d.d)}</p><a class="fl-vm-go" href="${esc(d.go)}">${esc(d.gt)}</a></div></div></div>`);
  const v = $('.fl-vm video');
  if (d.t0) { const t0 = d.t0, t1 = d.t0 + 6; v.addEventListener('loadedmetadata', () => { v.currentTime = t0; }, { once: true }); v.addEventListener('timeupdate', () => { if (v.currentTime > t1 || v.currentTime < t0 - .5) v.currentTime = t0; }); }
  v.play().catch(() => {}); $('.fl-vm-x').focus();
}
function closeVm() { const m = $('.fl-vm'); if (m) { m.remove(); if (vmLast && vmLast.focus) vmLast.focus({ preventScroll: true }); } }
document.addEventListener('click', e => { if (e.target.closest('.fl-vm-x') || e.target.matches('.fl-vm')) closeVm(); });

/* ---------- FinLit scores: "Show the two technical views" / "Show how it compares" */
document.addEventListener('click', e => {
  const b = e.target.closest('#scores .nx-more'); if (!b) return;
  const nx = b.parentElement.querySelector('.nx') || b.closest('.lp-sh2, .hpz-fig') && b.closest('.lp-sh2, .hpz-fig').querySelector('.nx');
  const open = b.getAttribute('aria-expanded') !== 'true';
  b.setAttribute('aria-expanded', String(open));
  if (!b.dataset.l) b.dataset.l = b.querySelector('span').textContent;
  b.querySelector('span').textContent = open ? 'Show less' : b.dataset.l;
  const host = b.closest('.nx') || b.parentElement.closest('.nx') || $$('.nx', b.closest('figure') || b.parentElement)[0];
  if (host) host.classList.toggle('nx-folded', !open);
});

/* ---------- plan paths -> plan table */
document.addEventListener('click', e => { const g = e.target.closest('#begin .lp-go'); if (!g) return; const c = $('#compare'); if (c) window.scrollTo({ top: c.getBoundingClientRect().top + scrollY - (($('header.top') || {}).offsetHeight || 64), behavior: reduce ? 'auto' : 'smooth' }); });

/* ---------- plan table column sizes (live: wide >= 1100px, otherwise compact) */
function cmpGrid() {
  const wide = innerWidth >= 1100;
  $$('#compare .lp-cq-wide, #compare .lp-cq-mid').forEach(w => { w.classList.toggle('lp-cq-wide', wide); w.classList.toggle('lp-cq-mid', !wide); });
  $$('#compare [style*="grid-template-columns"]').forEach(el => {
    const t = el.style.gridTemplateColumns; if (!/minmax\((360|220|240)px/.test(t)) return;
    const toks = t.match(/minmax\([^)]*\)|\S+/g);
    el.style.gridTemplateColumns = toks.map((k, i) => i === 0 ? (wide ? 'minmax(360px, 3fr)' : 'minmax(220px, 2.2fr)') : (k === '16px' ? '16px' : (wide ? 'minmax(0px, 1fr)' : 'minmax(78px, 1fr)'))).join(' ');
  });
}
addEventListener('resize', () => { clearTimeout(cmpGrid.t); cmpGrid.t = setTimeout(cmpGrid, 120); });
/* ---------- plan table (desktop rows / phone cards) */
function renderCmp() {
  if (!S) return; const c = $('#compare'); if (!c) return;
  const want = phoneQ.matches ? 'p' : 'd'; if (c.dataset.v === want) return;
  const n = swap(c, want === 'p' ? S.cmpP[0] : S.cmpD); n.dataset.v = want; n.dataset.pill = '0';
  $$('.lq-g', n).forEach(g => { g.classList.remove('on'); const b = $('.lq-gh, .lq-pb', g); b && b.setAttribute('aria-expanded', 'false'); });
  const all = $('.lq-all', n); if (all) all.textContent = 'Open all areas';
  const key = $('.lq-key', n); if (key) key.style.visibility = 'hidden';
  cmpGrid();
}
function syncAll(c) { const gs = $$('.lq-g', c); const open = gs.filter(g => g.classList.contains('on')).length; const all = $('.lq-all', c); if (all) all.textContent = open === gs.length ? 'Close all areas' : 'Open all areas'; const key = $('.lq-key', c); if (key) key.style.visibility = open ? 'visible' : 'hidden'; }
document.addEventListener('click', e => {
  const c = e.target.closest('#compare'); if (!c || !S) return;
  const all = e.target.closest('.lq-all');
  if (all) { const gs = $$('.lq-g', c); const openAll = gs.some(g => !g.classList.contains('on')); gs.forEach(g => { g.classList.toggle('on', openAll); const b = $('.lq-gh, .lq-pb', g); b && b.setAttribute('aria-expanded', String(openAll)); }); syncAll(c); return; }
  const gh = e.target.closest('.lq-gh, .lq-pb');
  if (gh) { const g = gh.closest('.lq-g'); const on = !g.classList.contains('on'); g.classList.toggle('on', on); gh.setAttribute('aria-expanded', String(on)); syncAll(c); return; }
  const pill = e.target.closest('.lp-pp-b');
  if (pill) { const i = $$('.lp-pp-b', c).indexOf(pill); const opened = $$('.lq-g', c).map(g => g.classList.contains('on'));
    const n = swap(c, S.cmpP[i]); n.dataset.v = 'p'; n.dataset.pill = String(i);
    $$('.lq-g', n).forEach((g, k) => { g.classList.toggle('on', !!opened[k]); const b = $('.lq-gh, .lq-pb', g); b && b.setAttribute('aria-expanded', String(!!opened[k])); }); syncAll(n); return; }
  const fb = e.target.closest('.lq-row:not(.lq-sub) button[aria-expanded]');
  if (fb && !phoneQ.matches) { const row = fb.closest('.lq-row'); const name = (row.querySelector('b') || row).textContent.trim();
    const d = S.subs[name]; if (!d) return;
    if (fb.getAttribute('aria-expanded') === 'true') { let s = row.nextElementSibling; while (s && s.classList.contains('lq-sub')) { const nx = s.nextElementSibling; s.remove(); s = nx; } const n = swap(row, row.dataset.closed); n.dataset.closed = row.dataset.closed; }
    else { const closed = row.outerHTML; const n = swap(row, d.exp); n.dataset.closed = closed; n.insertAdjacentHTML('afterend', d.subs.join('')); }
    cmpGrid();
  }
});

/* ---------- opening animation (live: once per browser session, or ?splash=1) */
function intro() {
  if (!S || reduce) return;
  const force = /[?&]splash=1(&|$)/.test(location.search);
  if (!force && sess.get('finlit-intro') === '1') return;
  sess.set('finlit-intro', '1');
  document.body.insertAdjacentHTML('beforeend', S.fli.replace('class="fli"', `class="fli${root.getAttribute('data-theme') === 'dark' ? ' fli-dark' : ''}"`));
  const fli = $('.fli'), fly = $('.fli-fly', fli);
  root.setAttribute('data-fl-intro', 'playing');
  const target = () => { const l = $('header.top .flh-logo svg, header.top .flh-logo img, header.top .flh-logo'); return l && l.getBoundingClientRect().width >= 20 ? l : null; };
  const place = () => { fly.style.setProperty('--fli-s0', String(Math.min(1, (innerWidth - 56) / 363))); const t = target(); if (!t) return; const r = t.getBoundingClientRect(); fly.style.setProperty('--fli-x', (r.left + r.width / 2) + 'px'); fly.style.setProperty('--fli-y', (r.top + r.height / 2) + 'px'); fly.style.setProperty('--fli-s', String(Math.min(r.width / 363, r.height / 109.92))); t.style.visibility = 'hidden'; };
  place(); [100, 400, 1200, 2400, 3500].forEach(t => setTimeout(place, t));
  setTimeout(() => { const t = target(); if (t) t.style.visibility = ''; }, 4580);
  setTimeout(() => { fli.remove(); root.removeAttribute('data-fl-intro'); }, 4700);
}

/* ---------- launch card (live: once per session, after the first scroll past 60px, 8 s with a timer) */
let flsT = 0, flsLeft = 8400, flsStart = 0;
function showFls() {
  if (!S || sess.get('finlit-launch') === '1' || $('.fls')) return; sess.set('finlit-launch', '1');
  document.body.insertAdjacentHTML('beforeend', S.fls); const card = $('.fls-card'); if (phoneQ.matches) card.classList.add('fls-ph');
  const arm = () => { flsStart = Date.now(); clearTimeout(flsT); flsT = setTimeout(hideFls, flsLeft); };
  card.addEventListener('pointerenter', ev => { if (ev.pointerType !== 'mouse') return; card.classList.add('fls-paused'); clearTimeout(flsT); flsLeft = Math.max(600, flsLeft - (Date.now() - flsStart)); });
  card.addEventListener('pointerleave', () => { card.classList.remove('fls-paused'); arm(); });
  $('.fls-x', card).addEventListener('click', hideFls); arm();
}
function hideFls() { const c = $('.fls-card'); if (!c) return; clearTimeout(flsT); c.classList.add('fls-out'); setTimeout(() => { const f = $('.fls'); f && f.remove(); }, 460); }
addEventListener('scroll', () => { if (scrollY > 60 && !root.hasAttribute('data-fl-intro')) showFls(); }, { passive: true });

/* ---------- "Let's start" chooser (brief) */
let mLast = null;
function openModal() { const m = $('#startModal'); if (!m) return; mLast = document.activeElement; m.classList.add('open'); const x = $('#mClose'); x && x.focus(); }
function closeModal() { const m = $('#startModal'); if (m && m.classList.contains('open')) { m.classList.remove('open'); mLast && mLast.focus && mLast.focus(); } }
document.addEventListener('click', e => { if (e.target.closest('#letsStart')) openModal(); if (e.target.closest('#mClose') || e.target.matches('#startModal')) closeModal(); });

/* ---------- boot */
function layout() { renderHeader(); renderPlat(); renderCmp(); }
/* ---------- views: the landing page and the pricing page (plans live on their own view) */
const PRICING_IDS = ['pricing', 'begin', 'compare', 'business'];
function setView(v) { root.classList.toggle('fx-vp', v === 'pricing'); root.classList.toggle('fx-vc', v === 'cmp'); }
function goHash() {
  const h = decodeURIComponent((location.hash || '').slice(1));
  if (h === 'home' || !h) { setView('home'); return; }
  if (h === 'compare-hub') { setView('cmp'); window.scrollTo({ top: 0, behavior: 'auto' }); return; }
  if (['line', 'prism', 'scan', 'orbit'].includes(h)) { setView('home'); return; }
  setView(PRICING_IDS.includes(h) ? 'pricing' : 'home');
  if (h === 'pricing') { window.scrollTo({ top: 0, behavior: 'auto' }); return; }
  const el = document.getElementById(h); if (!el) return;
  const top = el.getBoundingClientRect().top + scrollY - (($('header.top') || {}).offsetHeight || 64) - 8; window.scrollTo({ top, behavior: 'auto' });
}
document.addEventListener('click', e => {
  const biz = e.target.closest('a[href="#business"]');
  if (biz) { e.preventDefault(); closeMenus(); closeSheet(); try { history.pushState(null, '', '#business'); } catch (x) {} goHash(); return; }
  const ch = e.target.closest('a[href="#compare-hub"]');
  if (ch) { e.preventDefault(); closeMenus(); closeSheet(); if ($('.fl-vm')) closeVm(); try { history.pushState(null, '', '#compare-hub'); } catch (x) {} setView('cmp'); window.scrollTo({ top: 0, behavior: 'auto' }); return; }
  const a = e.target.closest('a[href="#pricing"], a[href="#home"]');
  const logo = !a && (root.classList.contains('fx-vp') || root.classList.contains('fx-vc')) && e.target.closest('header a[aria-label="FinLit Ventures home"], .flh-pm-logo');
  if (!a && !logo) return;
  e.preventDefault(); closeMenus(); closeSheet(); if ($('.fl-vm')) closeVm();
  const v = a ? a.getAttribute('href').slice(1) : 'home';
  try { history.pushState(null, '', v === 'home' ? location.pathname + location.search : '#pricing'); } catch (x) {}
  setView(v); window.scrollTo({ top: 0, behavior: 'auto' });
});
addEventListener('popstate', goHash);
/* ---------- Contact sales form (modal on desktop, full-screen sheet on phone) */
let csFrom = null;
function openCs(from) {
  const m = $('#fx-csm'); if (!m) return; csFrom = from || document.activeElement;
  closeMenus(); closeSheet(); if ($('.fl-vm')) closeVm();
  $('.fx-csm-f', m).hidden = false; $('.fx-csm-ok', m).hidden = true; $('.fx-csm-err', m).hidden = true;
  m.hidden = false; document.documentElement.classList.add('fx-csm-open');
  setTimeout(() => { const f = $('input[name=name]', m); f && f.focus(); }, 30);
}
function closeCs() {
  const m = $('#fx-csm'); if (!m || m.hidden) return; m.hidden = true; document.documentElement.classList.remove('fx-csm-open');
  if (csFrom && csFrom.focus) csFrom.focus();
}
document.addEventListener('click', e => {
  const o = e.target.closest('[data-cs]'); if (o) { e.preventDefault(); openCs(o); return; }
  if (e.target.closest('[data-csx]')) closeCs();
});
document.addEventListener('keydown', e => {
  const m = $('#fx-csm'); if (!m || m.hidden) return;
  if (e.key === 'Escape') { closeCs(); return; }
  if (e.key === 'Tab') { const f = $$('button, input, select, textarea, a[href]', $('.fx-csm-d', m)).filter(x => x.getClientRects().length); if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); } }
});
document.addEventListener('submit', e => {
  const f = e.target.closest('.fx-csm-f'); if (!f) return; e.preventDefault();
  const bad = $$('[required]', f).filter(x => !x.value.trim() || (x.type === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(x.value)));
  $$('[required]', f).forEach(x => x.toggleAttribute('aria-invalid', bad.includes(x)));
  $('.fx-csm-err', f).hidden = !bad.length; if (bad.length) { bad[0].focus(); return; }
  const ok = $('.fx-csm-ok'); $('[data-fn]', ok).textContent = f.name.value.trim().split(/\s+/)[0];
  f.hidden = true; ok.hidden = false; $('button', ok).focus();
});
/* ---------- plan table: whole-column highlight on hover, focus or tap */
function hlCol(k) { const c = $('#compare'); if (!c) return; if (k) c.dataset.hl = k; else delete c.dataset.hl; }
const colOf = el => { const x = el && el.closest('#compare .lq-c, #compare .lq-p, #compare .lq-pf > *'); const m = x && x.className.match(/\bk(\d)\b/); return m ? 'k' + m[1] : null; };
document.addEventListener('mouseover', e => { if (!e.target.closest('#compare .lq-t')) return; const k = colOf(e.target); const c = $('#compare'); if (c && !c.dataset.pin) hlCol(k); });
document.addEventListener('mouseout', e => { const t = e.target.closest('#compare .lq-t'); if (t && !t.contains(e.relatedTarget)) { const c = $('#compare'); if (c && !c.dataset.pin) hlCol(null); } });
document.addEventListener('focusin', e => { if (e.target.closest('#compare .lq-t')) hlCol(colOf(e.target)); });
document.addEventListener('click', e => { const p = e.target.closest('#compare .lq-p'); if (!p || !matchMedia('(hover: none)').matches) return; const k = colOf(p); const c = $('#compare');
  if (c.dataset.pin === k) { delete c.dataset.pin; hlCol(null); } else { c.dataset.pin = k; hlCol(k); } });
/* "Try it on a company you own": scroll to the hero search box and focus it, else open the sample report */
document.addEventListener('click', e => {
  if (!e.target.closest('[data-try]')) return;
  const inp = document.getElementById('lp-co-in');
  if (!inp || !inp.getClientRects().length) { location.href = 'https://finlitventures.com/stocks/RELIANCE'; return; }
  const top = inp.getBoundingClientRect().top + scrollY - (($('header.top') || {}).offsetHeight || 64) - 24;
  window.scrollTo({ top, behavior: 'smooth' }); setTimeout(() => inp.focus({ preventScroll: true }), 450);
});
addEventListener('hashchange', goHash);
fetch('data/states.json?v=' + ((document.currentScript && document.currentScript.src.split('v=')[1]) || Date.now())).then(r => r.json()).then(j => { S = j; layout(); applyTheme(root.getAttribute('data-theme')); if (location.hash.length > 1) { sess.set('finlit-intro', '1'); setTimeout(goHash, 60); } intro(); }).catch(() => { setTimeout(goHash, 60); });
phoneQ.addEventListener ? phoneQ.addEventListener('change', layout) : phoneQ.addListener(layout);
/* ---------- Compare hub: reading panel for each comparison */
(function () {
  const dlg = $('#ch-dlg'); if (!dlg) return;
  let data = {}; try { data = JSON.parse($('#ch-data').textContent); } catch (x) {}
  const IC = { y: '<svg class="ch-ic ok" viewBox="0 0 18 18" width="18" height="18" role="img" aria-label="Offered"><circle cx="9" cy="9" r="9"/><path d="M5 9.2l2.6 2.6L13 6.6"/></svg>',
    p: '<svg class="ch-ic pt" viewBox="0 0 18 18" width="18" height="18" role="img" aria-label="Partly"><circle cx="9" cy="9" r="8"/><path d="M9 1a8 8 0 0 1 0 16z"/></svg>',
    n: '<svg class="ch-ic no" viewBox="0 0 18 18" width="16" height="16" role="img" aria-label="Not offered"><path d="M5.5 5.5l7 7M12.5 5.5l-7 7"/></svg>' };
  const esc = s => String(s).replace(/&(?!amp;|#)/g, '&amp;').replace(/</g, '&lt;');
  const cell = v => IC[v] || `<span class="ch-tx">${esc(v)}</span>`;
  let from = null;
  function open(k, btn) {
    const d = data[k]; if (!d) return; from = btn;
    const n = d.cols.length;
    const head = `<div class="ch-dr ch-dh" style="--n:${n}"><span>What matters</span>${d.cols.map((c, i) => `<span class="${i === 0 ? 'ch-dfl' : ''}">${esc(c)}</span>`).join('')}</div>`;
    const rows = d.rows.map(r => `<div class="ch-dr" style="--n:${n}"><span class="ch-dq">${esc(r[0])}</span>${r.slice(1).map((v, i) => `<span class="${i === 0 ? 'ch-dfc' : ''}">${cell(v)}</span>`).join('')}</div>`).join('');
    const picks = d.picks.map(p => `<li><span>${esc(p[0])}</span><b>${esc(p[1])}</b></li>`).join('');
    const link = d.link ? `<a class="ch-dlink" href="${d.link[1]}" data-chx>${esc(d.link[0])} →</a>` : '';
    $('.ch-dlg-in', dlg).innerHTML =
      `<header class="ch-dhd"><div><p class="ch-eb">${esc(d.eb)}</p><h2 id="ch-dlg-t">${esc(d.title)}</h2><p class="ch-ddate">Updated 20 Dec 2026 · No overall ranking</p></div>` +
      `<button type="button" class="ch-dx" data-chx aria-label="Close the comparison"><svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"/></svg></button></header>` +
      `<p class="ch-dlede">${esc(d.lede)}</p>` +
      `<div class="ch-dt" data-n="${n}" role="table" aria-label="${esc(d.title)}">${head}${rows}</div>` +
      `<div class="ch-dcols"><div class="ch-dpk"><h3>A pick for each investor type</h3><ul>${picks}</ul></div>` +
      `<div class="ch-dbl"><h3>Bottom line</h3><p>${esc(d.bottom)}</p>${link}</div></div>` +
      `<p class="ch-dfn">Typical of each kind of tool; individual products vary. Information only · Not investment advice.</p>`;
    dlg.hidden = false; root.classList.add('fx-csm-open');
    setTimeout(() => { const x = $('.ch-dx', dlg); x && x.focus(); }, 30);
  }
  function close() { if (dlg.hidden) return; dlg.hidden = true; root.classList.remove('fx-csm-open'); if (from && from.focus) from.focus(); }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-cmp]'); if (b) { e.preventDefault(); open(b.dataset.cmp, b); return; }
    const x = e.target.closest('[data-chx]'); if (x && dlg.contains(x)) {
      if (x.matches('a[href="#pricing"]')) { close(); return; }
      e.preventDefault(); close();
    }
  });
  document.addEventListener('keydown', e => {
    if (dlg.hidden) return;
    if (e.key === 'Escape') { close(); return; }
    if (e.key === 'Tab') { const f = $$('button, a[href]', $('.ch-dlg-d', dlg)); if (!f.length) return; const a = f[0], z = f[f.length - 1];
      if (e.shiftKey && document.activeElement === a) { e.preventDefault(); z.focus(); } else if (!e.shiftKey && document.activeElement === z) { e.preventDefault(); a.focus(); } }
  });
})();
}
