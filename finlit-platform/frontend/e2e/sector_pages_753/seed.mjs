// Prints the init script for compare_live.py --theme-js: the theme (THEME) and the sample member's shares in this browser's storage.
import { previewModel } from "./fixture.mjs";
const { holdings, watch } = previewModel();
const pf = JSON.stringify({ holdings }), wl = JSON.stringify({ lists: [{ id: "main", name: "My watchlist", symbols: watch }], meta: {}, seeded: true });
process.stdout.write(`try{localStorage.setItem('finlit-theme','THEME');}catch(e){}try{localStorage.setItem('finlit-portfolio-v1',${JSON.stringify(pf)});localStorage.setItem('finlit-watchlist-v1',${JSON.stringify(wl)});sessionStorage.setItem('finlit-splash','1');}catch(e){}try{document.documentElement.dataset.theme='THEME';}catch(e){}`);
