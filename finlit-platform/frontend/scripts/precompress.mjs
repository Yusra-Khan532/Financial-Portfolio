// S6 (task #666): a Brotli copy, at Brotli's strongest setting, of each build file the browser downloads as text (scripts, styles, SVG, JSON), written
// next to it as <name>.br. The website sends that copy to a browser that takes br (backend/finlit/web.py precompressed); every other browser gets the
// plain file, which Caddy compresses as before. Measured on 18 Dec 2026: the home page's first download (scripts and styles) is 369 KB this way
// against 450 KB with Caddy's gzip, about 0.4 s less on a phone line of 1.6 Mbps.
//
//   node scripts/precompress.mjs dist/assets          (the Dockerfile runs it after the build; about 30 s and under 100 MB on one core)
//
// A copy that would not be smaller than the gzip the server would send anyway is not written. Files under 1 KB are left alone.
import { brotliCompressSync, constants, gzipSync } from "node:zlib";
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const dir = process.argv[2];
if (!dir) { console.error("usage: node scripts/precompress.mjs <assets dir>"); process.exit(2); }
const TEXT = /\.(js|mjs|css|svg|json|txt|xml|html)$/;
let files = 0, plain = 0, gz = 0, br = 0;
const started = Date.now();
for (const entry of readdirSync(dir, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
  if (!entry.isFile() || !TEXT.test(entry.name)) continue;
  const path = join(dir, entry.name);
  const body = readFileSync(path);
  if (body.length < 1024) continue;
  const squeezed = brotliCompressSync(body, { params: { [constants.BROTLI_PARAM_QUALITY]: 11, [constants.BROTLI_PARAM_SIZE_HINT]: body.length } });
  const gzipped = gzipSync(body, { level: 6 }).length;
  if (squeezed.length >= gzipped) continue;
  writeFileSync(`${path}.br`, squeezed);
  files++; plain += body.length; gz += gzipped; br += squeezed.length;
}
const kb = (n) => `${Math.round(n / 1024)} KB`;
console.log(`precompress: ${files} files, ${kb(plain)} plain, ${kb(gz)} as gzip, ${kb(br)} as Brotli copies (${Math.round((Date.now() - started) / 1000)} s)`);
