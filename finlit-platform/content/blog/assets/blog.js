/* FinLit Ventures blog: interactions. No libraries. */
(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var store = {
    get: function (k) { try { return window.localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { window.localStorage.setItem(k, v); } catch (e) {} }
  };

  /* Mobile menu */
  var menuBtn = $('.menu-btn'), menu = $('#site-menu');
  if (menuBtn && menu) {
    var setMenu = function (open) { menu.classList.toggle('open', open); menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false'); menuBtn.querySelector('span').textContent = open ? 'Close' : 'Menu'; };
    menuBtn.addEventListener('click', function () { setMenu(!menu.classList.contains('open')); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && menu.classList.contains('open')) { setMenu(false); menuBtn.focus(); } });
    window.matchMedia('(min-width:1101px)').addEventListener('change', function (m) { if (m.matches) setMenu(false); });
  }

  /* Reading progress */
  var bar = $('.progress span');
  if (bar) {
    var onScroll = function () {
      var h = document.documentElement, max = h.scrollHeight - h.clientHeight;
      bar.style.width = (max > 0 ? (h.scrollTop / max) * 100 : 0) + '%';
    };
    window.addEventListener('scroll', onScroll, { passive: true }); onScroll();
  }

  /* Text size */
  var prose = $('.prose');
  if (prose) {
    var saved = store.get('finlit-fs');
    var fs = saved ? parseInt(saved, 10) : Math.round(parseFloat(getComputedStyle(prose).getPropertyValue('--fs')) || 18);
    var applyFs = function () { prose.style.setProperty('--fs', fs + 'px'); store.set('finlit-fs', String(fs)); };
    if (saved) prose.style.setProperty('--fs', fs + 'px');
    $$('[data-size]').forEach(function (b) {
      b.addEventListener('click', function () { fs = Math.max(15, Math.min(24, fs + (b.dataset.size === 'up' ? 1 : -1))); applyFs(); });
    });
  }

  /* Listen (free, uses the device's own voice) */
  var listenBtn = $('#listen');
  if (listenBtn) {
    var synth = window.speechSynthesis, player = $('.player'), status = $('.player .status'), track = $('.player .track span'), pctEl = $('.player .pct');
    var label = $('#listen .label'), icon = $('#listen .dot');
    var rates = [1, 1.25, 1.5, 0.75], rate = 1, chunks = [], idx = 0, playing = false, paused = false;
    var PLAY = '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7.5-4.5z" fill="#1f6b49"/></svg>';
    var PAUSE = '<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 2h2v8H3zM7 2h2v8H7z" fill="#1f6b49"/></svg>';
    var idle = label.textContent;
    var collect = function () {
      var clone = prose.cloneNode(true);
      $$('sup, .no-listen, script, .table-box, .stats, .feature, .sources, .faq, .glossary-list, .helpful, .author, .disclaimer, .updated', clone).forEach(function (n) { n.remove(); });
      var text = (($('.a-head h1') || {}).textContent || '') + '. ' + clone.innerText;
      var parts = text.replace(/\s+/g, ' ').match(/[^.!?]+[.!?]+["')\]]*\s*|[^.!?]+$/g) || [text];
      var out = [], cur = '';
      parts.forEach(function (p) { if ((cur + p).length > 220 && cur) { out.push(cur); cur = p; } else { cur += p; } });
      if (cur.trim()) out.push(cur);
      return out;
    };
    var ui = function () {
      icon.innerHTML = playing && !paused ? PAUSE : PLAY;
      label.textContent = !playing ? idle : (paused ? 'Resume' : 'Pause');
      listenBtn.setAttribute('aria-pressed', playing && !paused ? 'true' : 'false');
      player.classList.toggle('on', playing);
      var pct = chunks.length ? Math.round((idx / chunks.length) * 100) : 0;
      track.style.width = pct + '%'; pctEl.textContent = pct + '%';
      status.textContent = paused ? 'Paused' : 'Reading aloud at ' + rate + '×';
    };
    var speakNext = function () {
      if (idx >= chunks.length) { playing = false; paused = false; idx = 0; ui(); return; }
      var u = new SpeechSynthesisUtterance(chunks[idx]);
      u.lang = 'en-IN'; u.rate = rate;
      u.onend = function () { if (!playing || u._stale) return; idx++; ui(); speakNext(); };
      speakNext.current = u; synth.speak(u);
    };
    var stop = function () { playing = false; paused = false; idx = 0; if (speakNext.current) speakNext.current._stale = true; synth.cancel(); ui(); };
    listenBtn.addEventListener('click', function () {
      if (!synth) { $('.tts-err').style.display = 'block'; return; }
      if (playing && !paused) { synth.pause(); paused = true; ui(); return; }
      if (playing && paused) { synth.resume(); paused = false; ui(); return; }
      chunks = collect(); idx = 0; playing = true; paused = false; synth.cancel(); ui(); speakNext();
    });
    $('#stop').addEventListener('click', stop);
    $('#rate').addEventListener('click', function (e) {
      rate = rates[(rates.indexOf(rate) + 1) % rates.length]; e.currentTarget.textContent = rate + '×';
      if (playing && !paused) { if (speakNext.current) speakNext.current._stale = true; synth.cancel(); speakNext(); }
      ui();
    });
    window.addEventListener('pagehide', function () { if (synth) synth.cancel(); });
  }

  /* Copy link */
  var copyBtn = $('#copy');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var url = ($('link[rel="canonical"]') || {}).href || location.href, txt = copyBtn.querySelector('.label');
      var done = function (m) { txt.textContent = m; setTimeout(function () { txt.textContent = 'Copy link'; }, 2000); };
      if (navigator.share && window.matchMedia('(max-width:720px)').matches) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(function () { done('Link copied'); }, function () { done('Copy failed'); });
    });
  }

  /* Download PDF: opens the print dialog with the PDF layout (choose "Save as PDF") */
  var pdfBtn = $('#pdf');
  var openAll = function () { $$('.faq details').forEach(function (d) { d.dataset.wasOpen = d.open ? '1' : ''; d.open = true; }); };
  var restore = function () { $$('.faq details').forEach(function (d) { d.open = !!d.dataset.wasOpen; }); };
  window.addEventListener('beforeprint', openAll);
  window.addEventListener('afterprint', restore);
  if (pdfBtn && pdfBtn.getAttribute('href') === '#') pdfBtn.addEventListener('click', function (e) { e.preventDefault(); openAll(); window.print(); });

  /* Tough words: plain-language meanings */
  var gData = $('#glossary');
  if (gData) {
    var G = JSON.parse(gData.textContent), pop = $('#popover'), openBtn = null;
    var close = function () { pop.hidden = true; if (openBtn) { openBtn.setAttribute('aria-expanded', 'false'); openBtn.focus({ preventScroll: true }); } openBtn = null; };
    var open = function (btn) {
      var t = G[btn.dataset.term]; if (!t) return;
      if (openBtn) openBtn.setAttribute('aria-expanded', 'false');
      openBtn = btn; btn.setAttribute('aria-expanded', 'true');
      pop.querySelector('strong').textContent = t[0]; pop.querySelector('p').textContent = t[1];
      pop.hidden = false;
      var r = btn.getBoundingClientRect(), w = pop.offsetWidth;
      var left = Math.min(Math.max(16, r.left + window.scrollX), window.scrollX + document.documentElement.clientWidth - w - 16);
      pop.style.left = left + 'px'; pop.style.top = (r.bottom + window.scrollY + 8) + 'px';
      pop.querySelector('button').focus({ preventScroll: true });
    };
    $$('.gl').forEach(function (b) {
      b.setAttribute('aria-expanded', 'false'); b.setAttribute('aria-controls', 'popover');
      b.addEventListener('click', function (e) { e.stopPropagation(); openBtn === b ? close() : open(b); });
    });
    $$('[data-jump]').forEach(function (b) {
      b.addEventListener('click', function () {
        var target = $('.gl[data-term="' + b.dataset.jump + '"]'); if (!target) return;
        target.scrollIntoView({ block: 'center' }); setTimeout(function () { open(target); }, 350);
      });
    });
    pop.querySelector('button').addEventListener('click', close);
    document.addEventListener('click', function (e) { if (!pop.hidden && !pop.contains(e.target)) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !pop.hidden) close(); });
  }

  /* Table of contents: highlight the section in view */
  var tocLinks = $$('.toc a');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (en.isIntersecting) tocLinks.forEach(function (a) { a.classList.toggle('on', a.getAttribute('href') === '#' + en.target.id); });
      });
    }, { rootMargin: '-20% 0px -70% 0px' });
    tocLinks.forEach(function (a) { var s = $(a.getAttribute('href')); if (s) io.observe(s); });
  }

  /* Was this helpful? */
  $$('.helpful [data-vote]').forEach(function (b) {
    b.addEventListener('click', function () {
      var box = b.closest('.helpful');
      box.querySelector('.q').hidden = true;
      var m = box.querySelector('.thanks'); m.hidden = false;
      m.textContent = b.dataset.vote === 'yes' ? 'Thanks. Glad it helped.' : 'Thanks. Tell us what was missing at contact@finlitventures.com.';
    });
  });

  /* Keep reading tabs */
  $$('[role="tablist"][data-tabs]').forEach(function (list) {
    var tabs = $$('[role="tab"]', list);
    var select = function (t) {
      tabs.forEach(function (x) { var on = x === t; x.setAttribute('aria-selected', on ? 'true' : 'false'); x.tabIndex = on ? 0 : -1; $('#' + x.getAttribute('aria-controls')).hidden = !on; });
    };
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function () { select(t); });
      t.addEventListener('keydown', function (e) {
        var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
        if (d) { var n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus(); }
      });
    });
  });

  /* Newsletter */
  $$('.news form').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      var input = f.querySelector('input[type="email"]'), msg = f.querySelector('.msg');
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(input.value)) {
        e.preventDefault(); msg.hidden = false; msg.style.color = '#a12e26'; msg.textContent = 'Enter a full email address, like you@example.com.'; input.focus(); return;
      }
      if (f.getAttribute('action') === '#') {
        e.preventDefault(); msg.hidden = false; msg.style.color = ''; msg.textContent = 'Subscribed. The next issue arrives on Monday.'; f.reset();
      }
    });
  });

  /* Blog home filters */
  var listing = $('#listing');
  if (listing) {
    var state = { cat: 'all', type: 'all', q: '' };
    var params = new URLSearchParams(location.search);
    if (params.get('cat')) state.cat = params.get('cat');
    if (params.get('type')) state.type = params.get('type');
    if (params.get('q')) state.q = params.get('q');
    var hm = /^#cat-(.+)$/.exec(location.hash); if (hm) { $$('.chip').forEach(function (c) { if (c.dataset.cat.toLowerCase().replace(/ /g, '-') === hm[1]) state.cat = c.dataset.cat; }); }
    var chips = $$('.chip'), segs = $$('.seg button'), search = $('#post-search'), countEl = $('.count'), empty = $('#empty'), feat = $('#latest');
    search.value = state.q;
    var render = function () {
      var q = state.q.trim().toLowerCase(), total = 0;
      chips.forEach(function (c) { c.setAttribute('aria-selected', c.dataset.cat === state.cat ? 'true' : 'false'); });
      segs.forEach(function (s) { s.setAttribute('aria-pressed', s.dataset.type === state.type ? 'true' : 'false'); });
      $$('section[data-section]', listing).forEach(function (sec) {
        var shown = 0;
        $$('.card', sec).forEach(function (c) {
          var ok = (state.type === 'all' || c.dataset.type === state.type) && (!q || c.textContent.toLowerCase().indexOf(q) > -1);
          c.hidden = !ok; if (ok) shown++;
        });
        sec.hidden = !(shown && (state.cat === 'all' || sec.dataset.section === state.cat));
        var btn = sec.querySelector('.see-all'); if (btn) btn.hidden = state.cat !== 'all';
        if (!sec.hidden) total += shown;
      });
      if (feat) feat.hidden = !(state.cat === 'all' && state.type !== 'report' && !q);
      countEl.textContent = total + (total === 1 ? ' article' : ' articles');
      empty.hidden = total > 0;
      var p = new URLSearchParams();
      if (state.cat !== 'all') p.set('cat', state.cat); if (state.type !== 'all') p.set('type', state.type); if (q) p.set('q', state.q);
      try { history.replaceState(null, '', location.pathname + (p.toString() ? '?' + p : '')); } catch (e) {}
    };
    chips.forEach(function (c) { c.addEventListener('click', function () { state.cat = c.dataset.cat; render(); }); });
    segs.forEach(function (s) { s.addEventListener('click', function () { state.type = s.dataset.type; render(); }); });
    search.addEventListener('input', function () { state.q = search.value; render(); });
    $$('.see-all').forEach(function (b) { b.addEventListener('click', function () { state.cat = b.dataset.cat; render(); window.scrollTo({ top: $('.filters').offsetTop - 10 }); }); });
    $('#reset').addEventListener('click', function () { state = { cat: 'all', type: 'all', q: '' }; search.value = ''; render(); });
    render();
  }
})();
