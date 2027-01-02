(function () {
  var t = null, p = null, pv = null, d = null, root = document.documentElement;
  try { t = localStorage.getItem("finlit-theme"); p = localStorage.getItem("finlit-plan"); pv = localStorage.getItem("finlit-palette-vars"); d = localStorage.getItem("finlit-density"); } catch (e) {}
  if (t !== "dark" && t !== "light") {
    // a first visit opens in the light theme, and the landing page in the dark one (task #926, lib/theme.ts defaultThemeFor); the visitor's own choice
    // is saved after that and wins everywhere. Task #660 (P1): on a phone that is itself in dark mode a first visit opens FinLit's own dark theme
    var night = false;
    try { night = window.matchMedia("(prefers-color-scheme: dark) and (max-width: 760px)").matches; } catch (e) {}
    t = location.pathname === "/" || night ? "dark" : "light";
  }
  if (["basic", "bronze", "gold"].indexOf(p) < 0) p = "gold";
  root.setAttribute("data-theme", t);
  try { var cs = document.querySelector('meta[name="color-scheme"]'); if (cs) cs.setAttribute("content", t === "dark" ? "dark" : "light only");
    // the phone's address bar takes the page's own colour (--bg of the two themes: luxe.css and site-green.css; lib/theme.ts keeps it right after that)
    var tc = document.querySelector('meta[name="theme-color"]'); if (tc) tc.setAttribute("content", t === "dark" ? "#173125" : "#F5F0E4"); } catch (e) {}
  root.setAttribute("data-plan", p);
  if (d === "compact") root.setAttribute("data-density", d);
  // Search or Menu pressed on the page's outline (index.html #ll-boot), before the app is here: remembered, and opened when it is (lib/splash.tsx).
  document.addEventListener("click", function (e) {
    var b = e.target && e.target.closest ? e.target.closest("#ll-boot [data-early]") : null;
    if (b) { root.setAttribute("data-early", b.getAttribute("data-early")); b.classList.add("on"); }
  });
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
