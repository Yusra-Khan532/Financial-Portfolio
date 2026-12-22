// Task #753: a stand-in API for the local check: a Gold member, the preview's data as /api/sectors/pages, the sample shares. Everything else answers 404.
//   node e2e/sector_pages_753/mock_api.mjs 8790      then   RESEARCH_API=http://127.0.0.1:8790 SITE_API=http://127.0.0.1:8790 npx vite
import http from "node:http";
import { liveLikeModel, previewModel } from "./fixture.mjs";

const { model, who, quotes } = process.env.MODEL === "live" ? liveLikeModel() : previewModel();   // MODEL=live: the server's four sizes (send-back of 18 Dec)
const port = +(process.argv[2] || 8790);
const me = { user: { id: "u", email: "m@x.com", name: "M", role: "investor", plan: "platinum", verified: true, mfa: false, mfaOk: false }, plan: "platinum", csrf: "c", limits: { holdings: 500 }, showcase: [] };
http.createServer((req, res) => {
  const u = new URL(req.url, "http://x"), p = u.pathname;
  const send = (code, body) => { res.writeHead(code, { "content-type": "application/json" }); res.end(JSON.stringify(body)); };
  if (p === "/api/auth/me") return send(200, me);
  if (p === "/api/sectors/pages") return send(200, model);
  if (p === "/api/sectors/pages/holdings") { const out = Object.fromEntries((u.searchParams.get("symbols") || "").split(",").filter((s) => Object.hasOwn(who, s)).map((s) => [s, who[s]])); return send(200, { date: "2026-12-15", who: out }); }
  if (p === "/api/search/quotes") return send(200, { fields: [], rows: quotes, amcLogos: {}, level: "gold", builtAt: 0 });
  if (p === "/api/alerts") return send(200, { alerts: [], limit: 50 });
  return send(404, { detail: "not in the mock" });
}).listen(port, "127.0.0.1", () => console.log("mock api on", port));
