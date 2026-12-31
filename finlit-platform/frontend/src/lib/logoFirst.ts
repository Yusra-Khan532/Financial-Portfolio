// Task #666 (the owner, 27 Dec 2026: "keep logo everywhere ... but make it more fast"): the opening logo is on screen as soon as the page's own few KB are
// here. It waited for the whole site's style sheet (116 KB compressed: about 1.5 s of an empty screen on a slow phone), of which it uses a few lines.
// The build puts those lines, styles/logo-loader.css itself, into the page, and asks for the style sheet from the head as before but lets it stand below the
// logo, so it no longer holds the first paint. How the logo looks, moves and how long it plays is the same file and the same script as before.
// Used by vite.config.ts at build time only.

/** The page's background under the logo until the style sheet is in: --bg of the two themes, read where they are set, so it is never another colour. */
export function logoBackground(luxeCss: string, siteGreenCss: string): { light: string; dark: string } {
  const bg = (css: string) => { const m = /--bg: (#[0-9A-Fa-f]{6});/.exec(css); if (!m) throw new Error("the page's background is not where logoFirst looks for it"); return m[1]; };
  return { light: bg(luxeCss), dark: bg(siteGreenCss) };
}

export const squeeze = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\s+/g, " ").replace(/\s*([{};,>])\s*/g, "$1").replace(/: /g, ":").replace(/;}/g, "}").trim();

/** The page with the logo's own style inside, the style sheet asked for in the head and put to use below the page's content. */
export function logoFirst(html: string, logoCss: string, bg: { light: string; dark: string }): string {
  const sheets = html.match(/<link rel="stylesheet"[^>]*>/g) ?? [];
  if (sheets.length !== 1 || !html.includes("</head>") || html.indexOf('<div id="ll-boot">') < 0 || html.indexOf('<div id="ll-boot">') > html.indexOf('<div id="root">')) throw new Error("the page is not as logoFirst knows it");
  const [sheet] = sheets, ahead = sheet.replace('rel="stylesheet"', 'rel="preload" as="style"');
  const own = squeeze(logoCss).replace("background:var(--bg)}", `background:var(--bg,${bg.light})}html[data-theme="dark"] .ll-splash{background:var(--bg,${bg.dark})}`)
    // The page behind the logo is not laid out until the style sheet is here: a session that has seen the logo goes straight in and would see the page without
    // its style, and under the logo the text's re-arranging counted as a jump of 0.26. Only a running script asks for this (theme-init.js data-sheet-wait):
    // a reader without scripts, or without style sheets, holds a page that hides nothing. Lifted by the style sheet (finlit.css), its error, or 10 s.
    + "html[data-sheet-wait] #root{display:none}";
  // without scripts there is no logo, so the style sheet holds the first paint as always: the page's text is never seen without it
  return html.replace(sheet, `${ahead}\n<style>${own}</style>\n<noscript>${sheet}</noscript>`).replace("</body>", `${sheet}\n</body>`);
}
