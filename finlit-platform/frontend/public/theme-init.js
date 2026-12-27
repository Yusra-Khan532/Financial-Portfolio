(function () {
  var t = null, p = null, pv = null, d = null, root = document.documentElement;
  try { t = localStorage.getItem("finlit-theme"); p = localStorage.getItem("finlit-plan"); pv = localStorage.getItem("finlit-palette-vars"); d = localStorage.getItem("finlit-density"); } catch (e) {}
  if (t !== "dark" && t !== "light") {
    // a first visit opens in the light theme, and the landing page in the dark one (task #926, lib/theme.ts defaultThemeFor); the visitor's own choice
    // is saved after that and wins everywhere
    t = location.pathname === "/" ? "dark" : "light";
  }
  if (["basic", "bronze", "gold"].indexOf(p) < 0) p = "gold";
  root.setAttribute("data-theme", t);
  root.setAttribute("data-plan", p);
  if (d === "compact") root.setAttribute("data-density", d);
  // The opening logo animation plays once per browser session: a visitor who has already seen it this session goes straight in.
  try { if (sessionStorage.getItem("finlit-splash") === "1") root.setAttribute("data-splash", "seen"); } catch (e) {}
  // Task #666 (the owner, 27 Dec 2026): a page the server sent with its text shows that text at once, not the opening logo. TEXT_FIRST is the one switch:
  // null brings the logo screen and its minimum time back everywhere (lib/textFirst.ts reads only what is set here). The kinds of page join one by one.
  // The text must be this address's own, which the canonical link the server sent with it says: offline, the last good page answers any address (sw.js).
  // That link stands below this script, so it is read as it arrives, before anything is painted.
  var TEXT_FIRST = /^\/(stocks\/[^/]+|(funds|ipo)\/\d+|glossary\/[^/]+|learn\/(sectors|economy|indices|tools)\/.+?)\/?$/;
  root.setAttribute("data-text-first", TEXT_FIRST ? "on" : "off");
  if (TEXT_FIRST) {
    try {
      // The home page itself, not a text, when the server sent it (seo.py home_page: to visitors only). Not where the address asks for another view of it
      // (landing/r926/views.ts) or for the opening animation.
      if (location.pathname === "/" && !/^#(pricing|begin|compare|business|compare-hub)$/.test(location.hash) && !/[?&]splash=1(&|$)/.test(location.search)) {
        root.setAttribute("data-text-first", "home");
        if (t === "light") {           // the tour's still for this theme, before it is painted (pages/Home.tsx TOURS)
          var tour = new MutationObserver(function () {
            var v = document.querySelector("#root > main[data-home] video[data-dark-poster]");
            if (!v && document.readyState === "loading") return;
            tour.disconnect();
            if (v) { v.setAttribute("poster", v.getAttribute("data-dark-poster")); v.setAttribute("src", v.getAttribute("data-dark")); }
          });
          tour.observe(root, { childList: true, subtree: true });
        }
      }
      if (TEXT_FIRST.test(location.pathname)) {
        var plain = function (s) { try { s = decodeURIComponent(s); } catch (e) {} return s.replace(/\/+$/, "").toLowerCase(); };
        var seen = new MutationObserver(function () {
          var c = document.readyState === "loading" && document.querySelector('link[rel="canonical"]');
          if (!c && document.readyState === "loading") return;
          seen.disconnect();
          if (c && plain(new URL(c.href, location.href).pathname) === plain(location.pathname)) root.setAttribute("data-text-first", "page");
        });
        seen.observe(document.head, { childList: true });
        // the Glossary and Learn have no row of section chips under the header on a phone (lib/mobileNav.ts HUBS), so their text starts higher (styles/logo-loader.css)
        if (!/^\/(glossary|learn)\//.test(location.pathname)) root.setAttribute("data-text-chips", "");
      }
    } catch (e) {}
  }
  // "Desktop site" chosen in the phone Menu (lib/mobileNav.ts): lay the page out 1180px wide before the first paint, so the desktop site shows
  try { if (localStorage.getItem("finlit-desktop-site") === "1") { var vp = document.querySelector('meta[name="viewport"]'); if (vp) vp.setAttribute("content", "width=1180"); } } catch (e) {}
  // The landing page's main picture is the product tour's poster (the dark recording's on the light page, the light one's on the dark: pages/Home.tsx
  // TOURS). Asked for here, it arrives with the page's code instead of after it has run (S6, task #666: about a second sooner on a phone).
  try {
    if (location.pathname === "/") {
      var pl = document.createElement("link");
      pl.rel = "preload"; pl.as = "image"; pl.href = "/landing/finlit-tour-" + (t === "dark" ? "light" : "dark") + "-poster.webp";
      pl.setAttribute("fetchpriority", "high");
      document.head.appendChild(pl);
      // The landing page's own script and style files (task #926): the build writes their addresses here (vite.config.ts), so they arrive with the main
      // script instead of being asked for after it has run.
      var files = [/*landing-files*/];
      for (var i = 0; i < files.length; i++) {
        var ml = document.createElement("link"), css = /\.css$/.test(files[i]);
        ml.rel = css ? "preload" : "modulepreload"; if (css) ml.as = "style";
        ml.crossOrigin = "";   // as the build's own loader asks for them: without it the browser fetches the style sheet twice
        ml.href = files[i];
        document.head.appendChild(ml);
      }
    }
  } catch (e) {}
  // The member's palette, saved as ready-made variables by the app, so the first paint is already in their colours.
  try {
    var v = pv && JSON.parse(pv);
    if (v && v.theme === t) { root.setAttribute("data-palette", v.id); for (var k in v.vars) root.style.setProperty(k, v.vars[k]); }
  } catch (e) {}
})();
