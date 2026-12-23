#!/usr/bin/env bash
# app.finlitventures.com, tested through a real Caddy (task #706, 18 Dec 2026): the real Caddyfile runs with a small stand-in for the website
# (it answers 200 to every method and path), and requests with each Host header check what the front door does:
#   - GET and HEAD of every page or site file on the app host: 301 to the same path and query on https://finlitventures.com;
#   - /api, /api/*, /mcp, /.well-known/*, /assets/*, /version.json and /sw.js on the app host, and every POST: answered by the website as before;
#   - finlitventures.com answers itself, www still goes to the bare domain.
# Only three lines of a copy of the Caddyfile differ, none of them in the site's rules: the website address (the stand-in), the admin socket (off)
# and the extra-sites import (none here).
#   Run:  bash deploy/aws/test-app-host.sh       (needs curl, python3 and Caddy 2: a `caddy` on PATH, CADDY_BIN=/path/to/caddy, or Docker's caddy:2)
#   Without Caddy and Docker it says SKIP and exits 0, unless REQUIRE_CADDY=1 (CI), where that is a failure.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; PORT="${APPHOST_PORT:-18706}"; UP="${APPHOST_UP_PORT:-18707}"
CADDY_IMAGE="${APPHOST_CADDY_IMAGE:-mirror.gcr.io/library/caddy:2}"
pids=(); cid=""
cleanup() { for p in "${pids[@]}"; do kill "$p" 2>/dev/null; done; [ -n "$cid" ] && docker rm -f "$cid" >/dev/null 2>&1; rm -rf "$T"; }
trap cleanup EXIT

CADDY="${CADDY_BIN:-$(command -v caddy || true)}"
if [ -z "$CADDY" ] && ! docker info >/dev/null 2>&1; then
  if [ "${REQUIRE_CADDY:-0}" = 1 ]; then echo "FAIL  neither Caddy nor a usable Docker is here"; exit 1; fi
  echo "SKIP  neither Caddy nor a usable Docker is here"; exit 0
fi

# --- the stand-in website: 200 for every method and path, the path in the body
cat > "$T/up.py" <<'PY'
import http.server, json, sys
class H(http.server.BaseHTTPRequestHandler):
    def _ok(self, body=True):
        b = json.dumps({"path": self.path, "method": self.command}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers()
        if body: self.wfile.write(b)
    def do_GET(self): self._ok()
    def do_POST(self): self.rfile.read(int(self.headers.get("Content-Length") or 0)); self._ok()
    def do_HEAD(self): self._ok(False)
    def log_message(self, *a): pass
http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
PY
python3 "$T/up.py" "$UP" & pids+=($!)

# --- the real Caddyfile, three lines adapted (checked: each replacement must happen exactly once)
cp "$HERE/Caddyfile" "$T/Caddyfile"
for pair in "s#^\tadmin unix//config/caddy-admin.sock\$#\tadmin off#" \
            "s#^\treverse_proxy app:8000 app-b:8000 {\$#\treverse_proxy 127.0.0.1:$UP {#" \
            "s#^import /etc/caddy/extra/\*\.caddy\$#\# (no extra sites in this test)#"; do
  before="$(md5sum < "$T/Caddyfile")"; sed -i "$pair" "$T/Caddyfile"
  [ "$before" != "$(md5sum < "$T/Caddyfile")" ] || { echo "FAIL  the Caddyfile changed shape: could not apply '$pair'"; exit 1; }
done
if [ -n "$CADDY" ]; then
  SITE_ADDRESS=":$PORT" "$CADDY" run --adapter caddyfile --config "$T/Caddyfile" > "$T/caddy.log" 2>&1 & pids+=($!)
else
  docker image inspect caddy:2 >/dev/null 2>&1 || { docker pull -q "$CADDY_IMAGE" >/dev/null && docker tag "$CADDY_IMAGE" caddy:2; } || { echo "FAIL  cannot pull Caddy"; exit 1; }
  cid="$(docker run -d --network host -e SITE_ADDRESS=":$PORT" -v "$T/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2)" || { echo "FAIL  cannot start Caddy"; exit 1; }
fi
for _ in $(seq 1 50); do curl -s -o /dev/null -m 1 -H 'Host: finlitventures.com' "http://127.0.0.1:$PORT/api/ping" && break; sleep 0.2; done

fail=0
check() {   # check NAME METHOD HOST PATH WANT_CODE WANT_LOCATION
  local got out
  if [ "$2" = HEAD ]; then out="$(curl -s -I -m 5 -H "Host: $3" -o /dev/null -w '%{http_code} %{redirect_url}' "http://127.0.0.1:$PORT$4")"
  else out="$(curl -s -m 5 -X "$2" -H "Host: $3" -o /dev/null -w '%{http_code} %{redirect_url}' "http://127.0.0.1:$PORT$4")"; fi
  got="$(printf '%s' "$out" | sed 's/ $//')"
  local want="$5${6:+ $6}"
  if [ "$got" = "$want" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$want', got '$got')"; fail=1; fi
}
APP=app.finlitventures.com; APEX=https://finlitventures.com

# pages and site files on the app host: one permanent redirect to the same path and query on the bare domain
check "app host / -> 301 to the bare domain"                        GET  $APP "/"                             301 "$APEX/"
check "app host company page -> 301, same path"                      GET  $APP "/stocks/TCS"                   301 "$APEX/stocks/TCS"
check "app host page with a query -> 301, query kept"                GET  $APP "/stocks/TCS?tab=peers&q=a%20b" 301 "$APEX/stocks/TCS?tab=peers&q=a%20b"
check "app host HEAD of a page -> 301"                               HEAD $APP "/stocks/TCS"                   301 "$APEX/stocks/TCS"
check "app host blog post (trailing slash kept) -> 301"              GET  $APP "/blog/what-is-pe-ratio/"       301 "$APEX/blog/what-is-pe-ratio/"
check "app host robots.txt -> 301"                                   GET  $APP "/robots.txt"                   301 "$APEX/robots.txt"
check "app host sitemap.xml -> 301"                                  GET  $APP "/sitemap.xml"                  301 "$APEX/sitemap.xml"
check "app host Markdown copy of a page -> 301"                      GET  $APP "/stocks/TCS.md"                301 "$APEX/stocks/TCS.md"
check "app host /apidocs (only /api and /api/* are kept) -> 301"     GET  $APP "/apidocs"                      301 "$APEX/apidocs"
check "app host /mcp-server (only /mcp and /mcp/* are kept) -> 301"  GET  $APP "/mcp-server"                   301 "$APEX/mcp-server"
check "app host name in capitals -> 301 too"                         GET  APP.FinLitVentures.com "/plans"      301 "$APEX/plans"

# kept on the app host, answered by the website exactly as before
check "app host /api/health is answered, not redirected"             GET  $APP "/api/health"                   200
check "app host HEAD /api/health is answered"                        HEAD $APP "/api/health"                   200
check "app host /api is answered"                                    GET  $APP "/api"                          200
check "app host extension card /api/ext/company/TCS is answered"     GET  $APP "/api/ext/company/TCS"          200
check "app host sign-in POST /api/auth/login is answered"            POST $APP "/api/auth/login"               200
check "app host GET /mcp is answered"                                GET  $APP "/mcp"                          200
check "app host POST /mcp is answered"                               POST $APP "/mcp"                          200
check "app host /.well-known/mcp.json is answered"                   GET  $APP "/.well-known/mcp.json"         200
check "app host /assets/ code chunk is answered"                     GET  $APP "/assets/index-abc123.js"       200
check "app host /version.json is answered"                           GET  $APP "/version.json?_=1"             200
check "app host /sw.js is answered"                                  GET  $APP "/sw.js"                        200
check "app host POST to a page path is never redirected"             POST $APP "/stocks/TCS"                   200

# the other hosts: unchanged
check "finlitventures.com page answers itself"                       GET  finlitventures.com "/stocks/TCS"     200
check "finlitventures.com /api/health answers itself"                GET  finlitventures.com "/api/health"     200
check "www page -> 301 to the bare domain (as before)"               GET  www.finlitventures.com "/stocks/TCS?x=1" 301 "$APEX/stocks/TCS?x=1"
check "www /api/health -> 301 (as before)"                           GET  www.finlitventures.com "/api/health" 301 "$APEX/api/health"

if [ "$fail" = 0 ]; then echo "All app-host checks passed."; else echo "Some app-host checks FAILED."; [ -f "$T/caddy.log" ] && tail -20 "$T/caddy.log"; fi
exit "$fail"
