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
  // Task #666: the page behind the logo waits, unseen, for the style sheet (src/lib/logoFirst.ts). Said here, by a running script, and nowhere in the page
  // itself; the style sheet lifts it, and so does its failure, or 10 s without it.
  root.setAttribute("data-sheet-wait", "");
  var show = function () { root.removeAttribute("data-sheet-wait"); };
  document.addEventListener("error", function (e) { if (e.target && e.target.rel === "stylesheet") show(); }, true);
  setTimeout(show, 10000);
  // "Desktop site" chosen in the phone Menu (lib/mobileNav.ts): lay the page out 1180px wide before the first paint, so the desktop site shows
  try { if (localStorage.getItem("finlit-desktop-site") === "1") { var vp = document.querySelector('meta[name="viewport"]'); if (vp) vp.setAttribute("content", "width=1180"); } } catch (e) {}
  // Asks for script and style files as the page starts, exactly as the build's own loader asks for them (without crossOrigin the browser fetches a sheet twice).
  var ask = function (files) {
    for (var i = 0; i < files.length; i++) {
      var ml = document.createElement("link"), css = /\.css$/.test(files[i]);
      ml.rel = css ? "preload" : "modulepreload"; if (css) ml.as = "style";
      ml.crossOrigin = "";
      ml.href = files[i];
      document.head.appendChild(ml);
    }
  };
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
      ask([/*landing-files*/]);
    }
    // The same for the kinds of page people open first (src/lib/pageKinds.ts): [address, files] each, written into the page by the build. Not from the start, where they
    // slowed the main script down and the logo stayed for them: from the moment the style sheet is in, so that they follow the main script on the line; a kind
    // with large files (a third value) once every file the page itself names, its style sheet and its scripts, is in.
    var list = document.querySelector('meta[name="page-files"]'), pages = list ? JSON.parse(list.content) : [], mine = null;
    for (var k = 0; k < pages.length; k++) if (new RegExp(pages[k][0]).test(location.pathname)) mine = pages[k];
    if (mine) document.addEventListener("load", function (e) {
      if (!mine || !/^(module)?preload$/.test(e.target.rel)) return;
      e.target.setAttribute("data-in", "");
      if (mine[2] ? document.querySelector('link[rel="modulepreload"]:not([data-in]), link[as="style"]:not([data-in])') : e.target.getAttribute("as") !== "style") return;
      ask(mine[1]); mine = null;
    }, true);
  } catch (e) {}
  // The member's palette, saved as ready-made variables by the app, so the first paint is already in their colours.
  try {
    var v = pv && JSON.parse(pv);
    if (v && v.theme === t) { root.setAttribute("data-palette", v.id); for (var k in v.vars) root.style.setProperty(k, v.vars[k]); }
  } catch (e) {}
})();
