(function () {
  var t = null, p = null, pv = null, d = null, root = document.documentElement;
  try { t = localStorage.getItem("finlit-theme"); p = localStorage.getItem("finlit-plan"); pv = localStorage.getItem("finlit-palette-vars"); d = localStorage.getItem("finlit-density"); } catch (e) {}
  if (t !== "dark" && t !== "light") {
    t = "light";   // a first visit opens in the light theme; the visitor's own choice is saved after that
  }
  if (["basic", "bronze", "gold"].indexOf(p) < 0) p = "gold";
  root.setAttribute("data-theme", t);
  root.setAttribute("data-plan", p);
  if (d === "compact") root.setAttribute("data-density", d);
  // The opening logo animation plays once per browser session: a visitor who has already seen it this session goes straight in.
  try { if (sessionStorage.getItem("finlit-splash") === "1") root.setAttribute("data-splash", "seen"); } catch (e) {}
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
      // On a phone the tour shows under the start buttons (golive.js place(); Data Saver keeps the "Watch FinLit" button instead): known before the
      // first paint, so the button, and its own poster picture, is never drawn first
      if (matchMedia("(max-width:760px)").matches && !(navigator.connection && navigator.connection.saveData)) root.classList.add("lp-vph");
    }
  } catch (e) {}
  // The member's palette, saved as ready-made variables by the app, so the first paint is already in their colours.
  try {
    var v = pv && JSON.parse(pv);
    if (v && v.theme === t) { root.setAttribute("data-palette", v.id); for (var k in v.vars) root.style.setProperty(k, v.vars[k]); }
  } catch (e) {}
})();
