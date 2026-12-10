/* Lays the article out on A4 pages: cover on page 1, running header and footer on every page, page numbers. */
(function () {
  'use strict';
  var flow = document.getElementById('flow'), out = document.getElementById('pages');
  var tCover = document.getElementById('tpl-cover'), tPage = document.getElementById('tpl-page');
  var pages = [];
  var newPage = function () {
    var frag = (pages.length ? tPage : tCover).content.cloneNode(true);
    var page = frag.querySelector('.page'); out.appendChild(frag); pages.push(page);
    return page.querySelector('.pc');
  };
  var fits = function (box) { return box.scrollHeight <= box.clientHeight + 1; };
  var splittable = function (el) { return /^(UL|OL)$/.test(el.tagName) || el.tagName === 'TABLE' || el.classList.contains('split'); };

  // split a paragraph between pages at a word, keeping at least two lines on each side
  var splitP = function (el, box) {
    var nodes = Array.prototype.slice.call(el.childNodes), p1 = el.cloneNode(false), i = 0;
    box.appendChild(p1);
    for (; i < nodes.length; i++) {
      var n = nodes[i]; p1.appendChild(n);
      if (fits(box)) continue;
      p1.removeChild(n);
      if (n.nodeType === 3) {
        var words = n.textContent.split(/(\s+)/), lo = 0, hi = words.length, t = document.createTextNode('');
        p1.appendChild(t);
        while (lo < hi) { var mid = Math.ceil((lo + hi) / 2); t.textContent = words.slice(0, mid).join(''); if (fits(box)) lo = mid; else hi = mid - 1; }
        t.textContent = words.slice(0, lo).join('');
        nodes[i] = document.createTextNode(words.slice(lo).join(''));
      }
      break;
    }
    var lh = parseFloat(getComputedStyle(p1).lineHeight) || 20;
    if (i >= nodes.length) return box;
    // never leave a scrap (a lone footnote or a few words) for the next page: carry the last words over too
    var restText = nodes.slice(i).map(function (x) { return x.textContent; }).join('');
    var need = 60 - restText.trim().length, carried = [];
    while (need > 0 && p1.lastChild) {
      var last = p1.lastChild;
      if (last.nodeType === 3) {
        var w = last.textContent.split(/(\s+)/), k = w.length;
        while (k > 0 && need > 0) { k--; need -= w[k].length; }
        carried.unshift(document.createTextNode(w.slice(k).join('')));
        if (k > 0) last.textContent = w.slice(0, k).join(''); else p1.removeChild(last);
      } else { need -= last.textContent.length; p1.removeChild(last); carried.unshift(last); }
    }
    nodes = nodes.slice(0, i).concat(carried, nodes.slice(i));
    nodes.splice(0, i); i = 0;
    if (!p1.textContent.trim() || p1.getBoundingClientRect().height < lh * 2.5) {
      box.removeChild(p1);
      var whole2 = el.cloneNode(false);
      Array.prototype.slice.call(p1.childNodes).concat(nodes).forEach(function (x) { whole2.appendChild(x); });
      var nb2 = newPage(); nb2.appendChild(whole2); return nb2;
    }
    var p2 = el.cloneNode(false); p2.removeAttribute('id'); p2.classList.add('cont');
    nodes.slice(i).forEach(function (x) { p2.appendChild(x); });
    return place(p2, newPage());
  };

  var place = function (el, box) {
    box.appendChild(el);
    if (fits(box)) return box;
    box.removeChild(el);
    if (el.tagName === 'P' && !el.classList.length) return splitP(el, box);
    if (splittable(el)) {
      // move children one at a time; continue on the next page
      var isTable = el.tagName === 'TABLE', part = el.cloneNode(false), body = part, rows;
      if (isTable) {
        if (el.caption) part.appendChild(el.caption.cloneNode(true));
        if (el.tHead) part.appendChild(el.tHead.cloneNode(true));
        body = document.createElement('tbody'); part.appendChild(body);
        rows = Array.prototype.slice.call(el.tBodies[0].rows);
      } else {
        rows = Array.prototype.slice.call(el.children);
      }
      box.appendChild(part);
      var i = 0;
      for (; i < rows.length; i++) {
        body.appendChild(rows[i]);
        if (!fits(box)) { body.removeChild(rows[i]); break; }
      }
      if (i === 0) box.removeChild(part);
      if (i < rows.length) {
        var rest = el.cloneNode(false);
        if (isTable) {
          if (el.tHead) rest.appendChild(el.tHead.cloneNode(true));
          var tb = document.createElement('tbody'); rest.appendChild(tb);
          rows.slice(i).forEach(function (r) { tb.appendChild(r); });
        } else {
          rows.slice(i).forEach(function (r) { rest.appendChild(r); });
          if (el.tagName === 'OL') rest.setAttribute('start', String((parseInt(el.getAttribute('start') || '1', 10)) + i));
        }
        return place(rest, newPage());
      }
      return box;
    }
    var next = newPage();
    next.appendChild(el);
    return next;
  };

  var lay = function () {
    var blocks = Array.prototype.slice.call(flow.children), box = newPage();
    for (var i = 0; i < blocks.length; i++) {
      var el = blocks[i];
      // keep a heading with the block after it
      if (/^H[23]$/.test(el.tagName) || el.classList.contains('faq-q')) {
        var nx = blocks[i + 1];
        box.appendChild(el);
        if (nx) {
          // probe with what must follow the heading: the next block, or its first item, or a question and its answer
          var probe;
          if (splittable(nx)) { probe = nx.cloneNode(false); var first = nx.tagName === 'TABLE' ? nx.cloneNode(true) : (nx.children[0] ? nx.children[0].cloneNode(true) : null); if (nx.tagName === 'TABLE') probe = first; else if (first) probe.appendChild(first); }
          else if (nx.classList.contains('faq-q') && blocks[i + 2]) { probe = document.createElement('div'); probe.appendChild(nx.cloneNode(true)); probe.appendChild(blocks[i + 2].cloneNode(true)); }
          else probe = nx.cloneNode(true);
          box.appendChild(probe);
          var ok = fits(box) || (nx.tagName === 'TABLE'); box.removeChild(probe);
          if (!ok || !fits(box)) { box.removeChild(el); box = newPage(); box.appendChild(el); }
        } else if (!fits(box)) { box.removeChild(el); box = newPage(); box.appendChild(el); }
        continue;
      }
      box = place(el, box);
    }
    var n = pages.length;
    pages.forEach(function (p, k) { p.querySelector('.num').textContent = 'Page ' + (k + 1) + ' of ' + n; });
    var c = document.querySelector('.pc-count'); if (c) c.textContent = n + ' pages, A4';
    flow.remove();
    fit();
    document.documentElement.setAttribute('data-paged', String(n));
  };

  var fit = function () {
    var s = Math.min(1, (window.innerWidth - 24) / 794);
    pages.forEach(function (p) { p.style.zoom = s < 1 ? s : ''; });
  };
  window.addEventListener('resize', fit);
  window.addEventListener('beforeprint', function () { pages.forEach(function (p) { p.style.zoom = ''; }); });
  window.addEventListener('afterprint', fit);

  var start = function () { (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(lay); };
  if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
