#!/usr/bin/env bash
# Tests deploy.sh's edge_warm (task #745: after a deploy the server asks Cloudflare once for every new build file) with a fake docker compose and a
# fake curl: no Docker, no network, a second. The functions are taken from deploy.sh as they are.
#   Run:  bash deploy/aws/test-edge-warm.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0; ok() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$2', got '$3')"; fail=1; fi; }

dcb() { case "$*" in *"ls -1 /app/web/assets"*) cat "$T/assets" ;; esac; }
# xargs runs a program, not a shell function: the fake curl is a file first on PATH (it records the address and never touches the network).
mkdir -p "$T/bin"; printf '#!/bin/sh\nfor a; do last="$a"; done\necho "$last" >> "%s/asked"\necho "200 HIT 0.1 $last"\n' "$T" > "$T/bin/curl"; chmod +x "$T/bin/curl"
PATH="$T/bin:$PATH"
envval() { sed -n "s/^$1=//p" "$T/env" 2>/dev/null | tail -n 1; }
site_url() { cat "$T/url"; }
info() { echo "info $*" >> "$T/calls"; }
STATE="$T/state"
eval "$(sed -n '/^EDGE_WARM_PARALLEL=/,/^wait_healthy()/p' "$HERE/deploy.sh" | grep -v '^wait_healthy()')"
type edge_warm >/dev/null 2>&1 || { echo "FAIL  edge_warm not found in deploy.sh"; exit 1; }
settle() { for _ in $(seq 50); do [ -s "$T/state/edge-warm.log" ] && [ "$(wc -l < "$T/state/edge-warm.log")" -ge "$1" ] && return; sleep 0.1; done; }
asked() { [ -e "$T/asked" ] && wc -l < "$T/asked" | tr -d ' ' || echo 0; }

grep -q '^  edge_warm || true$' "$HERE/deploy.sh"; ok "cmd_deploy calls edge_warm and never fails on it" 0 $?

printf '%s\n' index-AB12cd34.js Dashboard-x_y-1.css inter-latin.woff2 index-AB12cd34.js.map logo.svg '../etc/passwd' .live-build > "$T/assets"
echo https://finlitventures.com > "$T/url"; : > "$T/env"
edge_warm; settle 3
ok "asks for js, css and woff2 only (no map, svg, dot file or path)" "https://finlitventures.com/assets/Dashboard-x_y-1.css https://finlitventures.com/assets/index-AB12cd34.js https://finlitventures.com/assets/inter-latin.woff2" "$(sort "$T/asked" | tr '\n' ' ' | sed 's/ $//')"
ok "writes its log" 3 "$(wc -l < "$T/state/edge-warm.log" | tr -d ' ')"

rm -f "$T/asked"; echo EDGE_WARM=off > "$T/env"; edge_warm; sleep 0.3
ok "EDGE_WARM=off asks for nothing" 0 "$(asked)"

rm -f "$T/asked"; : > "$T/env"; echo http://54.0.0.1 > "$T/url"; edge_warm; sleep 0.3
ok "no domain (not behind Cloudflare): asks for nothing" 0 "$(asked)"

echo https://finlitventures.com > "$T/url"; : > "$T/assets"; edge_warm; r=$?
ok "no build files: returns 0" 0 "$r"

sed -n '/^edge_warm() {/,/^}/p' "$HERE/deploy.sh" | grep -q '9>&-'; ok "the background warm-up closes the deploy lock (fd 9)" 0 $?

exit $fail
