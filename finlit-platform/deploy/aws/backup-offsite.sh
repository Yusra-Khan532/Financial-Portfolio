#!/usr/bin/env bash
# The database backups off the live server (the owner, 11 Dec 2026: the disk was 85% full; keep on the live server only what it needs).
#   bash deploy/aws/backup-offsite.sh           copy every dump not yet on the other server, then thin the copies kept here   (deploy.sh offsite)
#   bash deploy/aws/backup-offsite.sh status    what is set, what is here, what is there
#   bash deploy/aws/backup-offsite.sh fetch FILE   bring one dump back from the other server into the backups volume (then: deploy.sh restore FILE)
# auto-deploy.sh runs the copy once an hour (OFFSITE_EVERY_SECONDS), so each night's dump and each pre-deploy dump leaves the server within the hour.
#
# Settings in /opt/finlit/.env.aws (read, never executed). Without BACKUP_REMOTE nothing happens and nothing here changes.
#   BACKUP_REMOTE=ubuntu@10.0.0.5:/srv/finlit-backups   the other server and its folder (made once: deploy/aws/README.md, "Backups on another server")
#   BACKUP_SSH_KEY=/home/ubuntu/.ssh/finlit_backup      the key that may log in there (the default)
#   BACKUP_LOCAL_KEEP=2                                 the newest dumps that always stay here as well (the default; at least 1)
#   BACKUP_REMOTE_KEEP_DAYS=14                          the other server keeps 14 days (the default): the newest day up to 3 dumps, every earlier
#                                                       day its newest only (as backup.sh does here); its newest dump is never removed
#
# Safety: a dump is streamed to a .part file there, its SHA-256 is compared with the one here, and only then renamed and given a .sha256 file. A dump is
# removed here only when its copy there is read again and has the same SHA-256 at that moment, and never one of the newest BACKUP_LOCAL_KEEP. A dump that is
# still being written is never seen (backup.sh writes .tmp-*.dump and renames it when pg_restore has read it). Nothing on the site or in the jobs reads the
# dumps, so the site never notices. The copy runs at the lowest CPU priority.
set -Eeuo pipefail

FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
ENV_FILE="${ENV_FILE:-$FINLIT_HOME/.env.aws}"
STATE="${STATE:-$FINLIT_HOME/state}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LDIR="${OFFSITE_LOCAL_DIR:-/backups}"          # the backups volume, as the backup container sees it
log() { printf '%s offsite: %s\n' "$(date -u '+%F %T') UTC" "$*"; }
die() { log "$*" >&2; exit 1; }

envval() {  # a setting: the environment first (tests), else the env file (last assignment wins), surrounding quotes removed
  local v="${!1:-}"
  if [ -z "$v" ] && [ -f "$ENV_FILE" ]; then
    v="$(grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | sed -E "s/^[[:space:]]*$1=//; s/[[:space:]]+$//")" || true
    v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  fi
  printf '%s' "$v"
}

REMOTE="$(envval BACKUP_REMOTE)"
KEY="$(envval BACKUP_SSH_KEY)"; KEY="${KEY:-$HOME/.ssh/finlit_backup}"
KEEP="$(envval BACKUP_LOCAL_KEEP)"; KEEP="${KEEP:-2}"
RDAYS="$(envval BACKUP_REMOTE_KEEP_DAYS)"; RDAYS="${RDAYS:-14}"
[[ "$KEEP" =~ ^[0-9]+$ ]] && [ "$KEEP" -ge 1 ] || KEEP=2
[[ "$RDAYS" =~ ^[0-9]+$ ]] && [ "$RDAYS" -ge 1 ] || RDAYS=14

if [ -z "$REMOTE" ]; then
  [ "${1:-copy}" = status ] && echo "off: BACKUP_REMOTE is not set in $ENV_FILE (deploy/aws/README.md, \"Backups on another server\")"
  [ "${1:-copy}" = fetch ] && die "BACKUP_REMOTE is not set in $ENV_FILE"
  exit 0
fi
# user@host:/folder, plain characters only: the folder goes into commands run on the other server
[[ "$REMOTE" =~ ^([A-Za-z0-9._-]+@)?[A-Za-z0-9.-]+:(/[A-Za-z0-9._/-]+)$ ]] || die "BACKUP_REMOTE must look like ubuntu@10.0.0.5:/srv/finlit-backups (got something else)"
RHOST="${REMOTE%%:*}"; RDIR="${BASH_REMATCH[2]%/}"

# L CMD: a command in the backups volume (inside the backup container); R CMD: a command on the other server. OFFSITE_TEST=1 runs both here (the tests).
L() {
  if [ -n "${OFFSITE_TEST:-}" ]; then sh -c "$1"; return; fi
  docker compose -p finlit -f "$HERE/docker-compose.aws.yml" --env-file "$ENV_FILE" exec -T backup sh -c "$1"
}
R() {
  if [ -n "${OFFSITE_TEST:-}" ]; then sh -c "$1"; return; fi
  ssh -i "$KEY" -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20 -o ServerAliveInterval=30 "$RHOST" "$1"
}

dumps_here()  { L "ls -1 '$LDIR'" </dev/null 2>/dev/null | grep -E '^finlit-[0-9_-]+\.dump$' | sort -r || true; }
dumps_there() { R "ls -1 '$RDIR'" </dev/null 2>/dev/null | grep -E '^finlit-[0-9_-]+\.dump$' | sort -r || true; }
sum_here()    { L "sha256sum '$LDIR/$1'" </dev/null | cut -d' ' -f1; }
sum_there()   { R "sha256sum '$RDIR/$1'" </dev/null | cut -d' ' -f1; }
noted_there() { R "cat '$RDIR/$1.sha256' 2>/dev/null || true" </dev/null | tr -dc '0-9a-f'; }

copy_one() {  # copy_one NAME: stream, compare, rename; 0 = the copy there is complete and checked
  local f="$1" want got
  want="$(sum_here "$f")"; [ ${#want} -eq 64 ] || { log "$f: could not read its checksum here, skipped"; return 1; }
  [ "$(noted_there "$f")" = "$want" ] && return 0                     # already there from an earlier run
  log "copying $f"
  L "nice -n 19 cat '$LDIR/$f'" </dev/null | R "cat > '$RDIR/.$f.part'" || { R "rm -f '$RDIR/.$f.part'" </dev/null || true; log "$f: the copy was cut off; tried again next time"; return 1; }
  got="$(R "sha256sum '$RDIR/.$f.part'" </dev/null | cut -d' ' -f1)"
  if [ "$got" != "$want" ]; then R "rm -f '$RDIR/.$f.part'" </dev/null || true; log "$f: the copy there differs from the dump here; removed there, tried again next time"; return 1; fi
  R "mv -f '$RDIR/.$f.part' '$RDIR/$f' && printf '%s\n' '$want' > '$RDIR/$f.sha256'" </dev/null || { log "$f: could not finish the copy there; tried again next time"; return 1; }
  log "$f is on the other server (SHA-256 checked)"
}

cmd_copy() {
  mkdir -p "$STATE"; exec 7>"$STATE/offsite.lock"; flock -n 7 || { log "another copy is running"; exit 0; }
  R "mkdir -p '$RDIR'" </dev/null || die "cannot reach $RHOST (key $KEY): see deploy/aws/README.md, \"Backups on another server\""
  local here n=0 f kept=0 freed=0
  here="$(dumps_here)"; [ -n "$here" ] || log "no dumps here yet"
  # oldest first: the space the oldest copies hold here is given back first
  for f in $(printf '%s\n' "$here" | sort); do copy_one "$f" || true; done
  # thin here: keep the newest KEEP; remove an older one only when its copy there, read again now, has the same checksum
  for f in $here; do
    n=$((n + 1))
    if [ "$n" -le "$KEEP" ]; then kept=$((kept + 1)); continue; fi
    local a b; a="$(sum_here "$f")"; b="$(sum_there "$f" 2>/dev/null || true)"
    if [ ${#a} -eq 64 ] && [ "$a" = "$b" ] && [ "$(noted_there "$f")" = "$a" ]; then
      L "rm -f '$LDIR/$f'" </dev/null && freed=$((freed + 1)) && log "$f removed here (its checked copy is on the other server)"
    else
      kept=$((kept + 1)); log "$f stays here: no checked copy on the other server yet"
      # a copy there that no longer matches (damaged after it was made): forget its note, so the next run copies it again
      if [ -n "$b" ] && [ "$a" != "$b" ]; then R "rm -f '$RDIR/$f.sha256'" </dev/null || true; log "$f: the copy there no longer matches; copied again next run"; fi
    fi
  done
  # the other server, by the date in each name: the newest day keeps up to 3, every earlier day only its newest (the state at the end of that day, as
  # backup.sh does here), nothing older than RDAYS days; its newest dump is never removed. A day of deploys can make 5 dumps of about 1 GB each.
  local cutoff; cutoff="$(date -u -d "$RDAYS days ago" +%F)"
  dumps_there | awk -v cut="$cutoff" '{ d = substr($0, 8, 10); if (NR == 1) { top = d; next } if (d < cut || ++c[d] > (d == top ? 2 : 1)) print }' |
    while read -r f; do R "rm -f '$RDIR/$f' '$RDIR/$f.sha256'" </dev/null || true; done
  log "done: $kept kept here, $freed removed here, $(dumps_there | wc -l | tr -d ' ') on the other server"
}

cmd_status() {
  echo "other server: $RHOST  folder $RDIR  key $KEY"
  echo "kept here:    the newest $KEEP;  kept there: $RDAYS days"
  echo "--- here";  L "ls -lh '$LDIR'" </dev/null | grep -E 'finlit-' || echo "(none)"
  echo "--- there"; R "ls -lh '$RDIR'; df -h '$RDIR' | tail -n 1" </dev/null || echo "cannot reach $RHOST"
}

cmd_fetch() {
  local f; f="$(basename "${1:-}")"
  [[ "$f" =~ ^finlit-[0-9_-]+\.dump$ ]] || die "usage: backup-offsite.sh fetch finlit-YYYY-MM-DD_HHMMSS.dump   (names: backup-offsite.sh status)"
  local want; want="$(noted_there "$f")"; [ ${#want} -eq 64 ] || die "$f is not on the other server"
  R "cat '$RDIR/$f'" </dev/null | L "cat > '$LDIR/.tmp-fetch-$f' && [ \"\$(sha256sum '$LDIR/.tmp-fetch-$f' | cut -d' ' -f1)\" = '$want' ] && mv -f '$LDIR/.tmp-fetch-$f' '$LDIR/$f' || { rm -f '$LDIR/.tmp-fetch-$f'; exit 1; }" \
    || die "$f: the copy back failed its checksum; nothing changed"
  log "$f is back in the backups volume (SHA-256 checked); to load it: deploy.sh restore $f"
}

case "${1:-copy}" in
  copy)   cmd_copy ;;
  status) cmd_status ;;
  fetch)  shift; cmd_fetch "$@" ;;
  *) echo "usage: backup-offsite.sh [copy|status|fetch FILE]" >&2; exit 2 ;;
esac
