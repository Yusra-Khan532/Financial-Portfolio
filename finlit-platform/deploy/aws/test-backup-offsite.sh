#!/usr/bin/env bash
# The off-server backup copy (deploy/aws/backup-offsite.sh), checked with two local folders standing for the backups volume and the other server
# (OFFSITE_TEST=1: no docker, no ssh). Run: bash deploy/aws/test-backup-offsite.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
fail=0
ok() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$3], got [$2]"; fail=1; fi; }
here() { ls -1 "$T/local" | grep -E '^finlit-' | sort | tr '\n' ' ' | sed 's/ $//'; }
there() { ls -1 "$T/remote" 2>/dev/null | grep -E '^finlit-.*\.dump$' | sort | tr '\n' ' ' | sed 's/ $//'; }
run() { OFFSITE_TEST=1 FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" BACKUP_REMOTE="ubuntu@backup-host:$T/remote" "$@" bash "$HERE/backup-offsite.sh" copy >>"$T/log" 2>&1; }
mk() { head -c "$2" /dev/urandom > "$T/local/finlit-$1.dump"; }
mkdir -p "$T/local" "$T/home"
mk 2026-12-08_203000 3000; mk 2026-12-09_203000 3000; mk 2026-12-10_203000 3000; mk 2026-12-11_010000 3000; mk 2026-12-11_060000 3000
: > "$T/local/.tmp-2026-12-11_070000.dump"                                       # a dump still being written
s1="$(sha256sum "$T/local/finlit-2026-12-08_203000.dump" | cut -d' ' -f1)"

# 1. not set up: nothing happens
OFFSITE_TEST=1 FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" bash "$HERE/backup-offsite.sh" copy; rc=$?
ok "without BACKUP_REMOTE nothing happens" "$rc $(here | wc -w | tr -d ' ') $([ -d "$T/remote" ] && echo there || echo none)" "0 5 none"

# 2. the first copy: every dump goes there with its checksum; here keeps the newest 2; the dump being written is left alone
run
ok "every finished dump is on the other server" "$(there)" "finlit-2026-12-08_203000.dump finlit-2026-12-09_203000.dump finlit-2026-12-10_203000.dump finlit-2026-12-11_010000.dump finlit-2026-12-11_060000.dump"
ok "the copies are identical (SHA-256)" "$(sha256sum "$T/remote/finlit-2026-12-08_203000.dump" | cut -d' ' -f1)" "$s1"
ok "each copy has its checksum file" "$(cat "$T/remote/finlit-2026-12-08_203000.dump.sha256")" "$s1"
ok "this server keeps only the newest 2" "$(here)" "finlit-2026-12-11_010000.dump finlit-2026-12-11_060000.dump"
ok "a dump still being written is not copied or touched" "$([ -e "$T/local/.tmp-2026-12-11_070000.dump" ] && echo kept) $(ls -A "$T/remote" | grep -c tmp-)" "kept 0"
ok "no half-written file is left there" "$(ls -A "$T/remote" | grep -c '\.part$')" "0"

# 3. a damaged copy there: the dump here is NOT removed, and it is copied again next time
mk 2026-12-12_010000 3000; mk 2026-12-12_060000 3000
cp "$T/local/finlit-2026-12-11_010000.dump" "$T/keep"; run                       # 11 Dec 01:00 now third newest: removed here (its copy is good)
ok "a dump falls out of the newest 2: removed here once its copy is checked" "$(here)" "finlit-2026-12-12_010000.dump finlit-2026-12-12_060000.dump"
mk 2026-12-13_010000 3000
echo damaged > "$T/remote/finlit-2026-12-12_010000.dump"                         # the copy there is damaged after it was made
mk 2026-12-13_060000 3000
run                                                                              # its checksum note still says good: found by the check before removal
ok "a copy there that no longer matches is never a reason to remove the dump here" "$([ -e "$T/local/finlit-2026-12-12_010000.dump" ] && echo kept)" "kept"
ok "the other dumps outside the newest 2 are still removed" "$([ -e "$T/local/finlit-2026-12-12_060000.dump" ] && echo kept || echo gone)" "gone"
run
ok "...and at the next run the damaged copy is made again, checked, and the dump here goes" \
  "$(cmp -s "$T/remote/finlit-2026-12-12_010000.dump.sha256" <(sha256sum "$T/remote/finlit-2026-12-12_010000.dump" | cut -d' ' -f1) && echo good) $([ -e "$T/local/finlit-2026-12-12_010000.dump" ] && echo kept || echo gone)" "good gone"

# 4. the other server cannot be reached: nothing is removed here
mk 2026-12-14_010000 3000
n0="$(here | wc -w | tr -d ' ')"
OFFSITE_TEST= FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" BACKUP_REMOTE="ubuntu@no-such-host.invalid:/srv/x" BACKUP_SSH_KEY="$T/nokey" \
  PATH="$T/bin:$PATH" bash -c 'mkdir -p "$1/bin"; printf "#!/bin/sh\nexit 255\n" > "$1/bin/ssh"; chmod +x "$1/bin/ssh"; printf "#!/bin/sh\nexit 1\n" > "$1/bin/docker"; chmod +x "$1/bin/docker"; bash "$0/backup-offsite.sh" copy' "$HERE" "$T" >>"$T/log" 2>&1; rc=$?
ok "the other server unreachable: an error, nothing removed here" "$([ $rc -ne 0 ] && echo error) $(here | wc -w | tr -d ' ')" "error $n0"

# 5. a bad BACKUP_REMOTE (characters that could run a command there) is refused
OFFSITE_TEST=1 FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" BACKUP_REMOTE='h:/srv/x;rm -rf /' bash "$HERE/backup-offsite.sh" copy >>"$T/log" 2>&1; rc=$?
ok "a BACKUP_REMOTE with shell characters is refused" "$rc $(here | wc -w | tr -d ' ')" "1 $n0"

# 6. the other server keeps 30 days; its newest dump is never removed
touch -d '40 days ago' "$T/remote/finlit-2026-12-08_203000.dump"; run
ok "older than 30 days there: removed with its checksum" "$(ls "$T/remote" | grep -c 2026-12-08)" "0"
rm -f "$T/remote"/finlit-*; cp "$T/keep" "$T/remote/finlit-2026-12-11_010000.dump"; sha256sum "$T/keep" | cut -d' ' -f1 > "$T/remote/finlit-2026-12-11_010000.dump.sha256"
rm -f "$T/local"/finlit-*; touch -d '90 days ago' "$T/remote/finlit-2026-12-11_010000.dump"; run
ok "the newest dump there is never removed, however old" "$(there)" "finlit-2026-12-11_010000.dump"

# 7. fetch: a dump comes back into the backups volume, checked
OFFSITE_TEST=1 FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" BACKUP_REMOTE="ubuntu@backup-host:$T/remote" bash "$HERE/backup-offsite.sh" fetch finlit-2026-12-11_010000.dump >>"$T/log" 2>&1
ok "fetch brings a dump back, byte for byte" "$(cmp -s "$T/keep" "$T/local/finlit-2026-12-11_010000.dump" && echo same)" "same"
echo damaged > "$T/remote/finlit-2026-12-11_010000.dump"; rm -f "$T/local/finlit-2026-12-11_010000.dump"
OFFSITE_TEST=1 FINLIT_HOME="$T/home" ENV_FILE="$T/none.env" OFFSITE_LOCAL_DIR="$T/local" BACKUP_REMOTE="ubuntu@backup-host:$T/remote" bash "$HERE/backup-offsite.sh" fetch finlit-2026-12-11_010000.dump >>"$T/log" 2>&1; rc=$?
ok "fetch of a damaged copy fails and leaves nothing behind" "$rc $(ls -A "$T/local" | grep -c 2026-12-11_010000)" "1 0"
[ "$fail" = 0 ] || { echo "--- log"; cat "$T/log"; }
exit $fail
