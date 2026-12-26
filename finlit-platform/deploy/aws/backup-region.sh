#!/usr/bin/env bash
# One database backup a day in another part of the world (launch step L1, task #667): the finished nightly dump goes to an S3 bucket in another region, or
# to another provider with an S3-compatible address. A bucket in the same AWS account goes when that account goes; another provider's does not.
#   bash deploy/aws/backup-region.sh           send the newest nightly dump that is not there yet        (deploy.sh region-copy)
#   bash deploy/aws/backup-region.sh status    what is set and what was sent
# auto-deploy.sh calls it once an hour, so each night's dump (02:00 IST) is there by about 03:30 IST.
#
# OFF until these four are in /opt/finlit/.env.aws (read, never executed); without them nothing happens:
#   BACKUP_S3_BUCKET    the bucket's name            BACKUP_S3_KEY_ID    \ a key that may only add objects to this bucket
#   BACKUP_S3_REGION    its region, e.g. ap-south-1  BACKUP_S3_SECRET    / (s3:PutObject on it, nothing else)
# For another provider also BACKUP_S3_ENDPOINT, its address (https://...), with the region it names (Cloudflare R2: auto).
# To encrypt each dump on this server before it is sent: BACKUP_S3_PUBKEY, the path of a public key file (two paths with a comma between them: either
# key opens the copies). The private halves are never on this server. Once it is set, a dump that cannot be encrypted is not sent at all.
# and, each with its default: BACKUP_S3_DISK_PCT=80 (the encrypted file needs room here for a few minutes; the disk must stay under this) BACKUP_S3_PREFIX=db  BACKUP_S3_CLASS=STANDARD_IA (another provider: its own default)  BACKUP_S3_MBPS=10  BACKUP_HOME_REGION=ap-southeast-2 (the server's own
# region: a bucket there is refused, because it would be lost with the server's region)
#
# Safety: it only reads dumps and only adds objects. Nothing is deleted or overwritten, here or there: old copies are left to the bucket's own lifecycle
# rule. S3 works out the SHA-256 of what it received and refuses a copy that differs; its figure is compared with the one of the dump here (s3_put.py).
# Only a finished dump is seen (backup.sh writes .tmp-* and renames). A failed upload is tried again an hour later.
set -Eeuo pipefail

FINLIT_HOME="${FINLIT_HOME:-/opt/finlit}"
ENV_FILE="${ENV_FILE:-$FINLIT_HOME/.env.aws}"
STATE="${STATE:-$FINLIT_HOME/state}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LDIR="${REGION_LOCAL_DIR:-/backups}"               # the backups volume, as the backup container sees it
SENT="$STATE/region-sent"                          # one line per copy there: name, bytes and SHA-256 of the dump itself, when, S3's answer
log() { printf '%s region copy: %s\n' "$(date -u '+%F %T') UTC" "$*"; }

envval() {  # a setting: the environment first (tests), else the env file (last assignment wins), surrounding quotes removed
  local v="${!1:-}"
  if [ -z "$v" ] && [ -f "$ENV_FILE" ]; then
    v="$(grep -E "^[[:space:]]*$1=" "$ENV_FILE" | tail -n 1 | sed -E "s/^[[:space:]]*$1=//; s/[[:space:]]+$//")" || true
    v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  fi
  printf '%s' "$v"
}
BUCKET="$(envval BACKUP_S3_BUCKET)"; REGION="$(envval BACKUP_S3_REGION)"; KEY_ID="$(envval BACKUP_S3_KEY_ID)"; SECRET="$(envval BACKUP_S3_SECRET)"
PREFIX="$(envval BACKUP_S3_PREFIX)"; PREFIX="${PREFIX:-db}"; CLASS="$(envval BACKUP_S3_CLASS)"
ENDPOINT="$(envval BACKUP_S3_ENDPOINT)"; ENDPOINT="${ENDPOINT%/}"; [ -n "$ENDPOINT" ] || CLASS="${CLASS:-STANDARD_IA}"
# the place as the log and the console name it: the region, or the provider's domain (never the whole address: it can hold an account's number)
PLACE="$REGION"; [ -z "$ENDPOINT" ] || PLACE="$(printf '%s' "$ENDPOINT" | sed -E 's#^https?://##; s#[:/].*$##' | grep -oE '[a-z0-9-]+\.[a-z0-9-]+$' || echo "another provider")"
MBPS="$(envval BACKUP_S3_MBPS)"; [[ "$MBPS" =~ ^[0-9]{1,3}$ ]] && [ "$MBPS" -ge 1 ] || MBPS=10
HOME_REGION="$(envval BACKUP_HOME_REGION)"; HOME_REGION="${HOME_REGION:-ap-southeast-2}"

PUBKEYS="$(envval BACKUP_S3_PUBKEY)"; DPCT="$(envval BACKUP_S3_DISK_PCT)"; [[ "$DPCT" =~ ^[0-9]{2}$ ]] || DPCT=80
ENC="$STATE/region-upload.tmp.gpg"                 # the encrypted dump while it is sent: made and removed by this script alone, under its lock
KEYS=(); [ -z "$PUBKEYS" ] || IFS=', ' read -r -a KEYS <<< "$PUBKEYS"

L() {  # a command in the backups volume (inside the backup container); REGION_TEST=1 runs it here (the tests)
  if [ -n "${REGION_TEST:-}" ]; then sh -c "$1"; return; fi
  docker compose -p finlit -f "$HERE/docker-compose.aws.yml" --env-file "$ENV_FILE" exec -T backup sh -c "$1"
}
dumps() { L "ls -1 '$LDIR'" </dev/null 2>/dev/null | grep -E '^finlit-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump$' | sort || true; }
wrong() {  # what is wrong with the settings, or nothing
  [[ "$BUCKET" =~ ^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$ ]] || { echo "BACKUP_S3_BUCKET is not a bucket name"; return; }
  if [ -n "$ENDPOINT" ]; then
    [[ "$ENDPOINT" =~ ^https://[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || [[ -n "${REGION_TEST:-}" && "$ENDPOINT" =~ ^http://127\.0\.0\.1:[0-9]+$ ]] || { echo "BACKUP_S3_ENDPOINT must look like https://s3.example.com, without the bucket"; return; }
    [[ "$REGION" =~ ^[a-z0-9-]{2,40}$ ]] || { echo "BACKUP_S3_REGION must be the region the provider names (Cloudflare R2: auto)"; return; }
  else
    [[ "$REGION" =~ ^[a-z]{2}(-[a-z]+)+-[0-9]$ ]] || { echo "BACKUP_S3_REGION must look like ap-south-1"; return; }
  fi
  [ "$REGION" != "$HOME_REGION" ] || { echo "BACKUP_S3_REGION is the server's own region ($HOME_REGION): the copy must be in another one"; return; }
  [[ "$PREFIX" =~ ^[A-Za-z0-9_-]{1,40}$ ]] || { echo "BACKUP_S3_PREFIX may hold only letters, digits, - and _"; return; }
  [ -n "$ENDPOINT" ] && [ -z "$CLASS" ] || [[ "$CLASS" =~ ^(STANDARD|STANDARD_IA|GLACIER_IR)$ ]] || { echo "BACKUP_S3_CLASS must be STANDARD, STANDARD_IA or GLACIER_IR"; return; }
}
G() {  # gpg with a home of its own: no keyring, no options file, nothing of the user's
  mkdir -p "$STATE/region-gpg"; chmod 700 "$STATE/region-gpg"
  gpg --homedir "$STATE/region-gpg" --no-options --batch --no-tty --quiet "$@"
}
bad_keys() {  # what is wrong with the public key files, or nothing. Each file: one public key that can encrypt and has not expired
  local k out
  command -v gpg >/dev/null || { echo "gpg is not installed on this server"; return; }
  [ ${#KEYS[@]} -ge 1 ] && [ ${#KEYS[@]} -le 2 ] || { echo "BACKUP_S3_PUBKEY must name one or two key files"; return; }
  for k in "${KEYS[@]}"; do
    [[ "$k" =~ ^/[A-Za-z0-9._/-]+$ ]] && [ -r "$k" ] || { echo "a key file of BACKUP_S3_PUBKEY cannot be read"; return; }
    out="$(G --show-keys --with-colons "$k" 2>/dev/null)" || { echo "a key file of BACKUP_S3_PUBKEY holds no key"; return; }
    ! grep -q '^sec' <<< "$out" || { echo "a key file of BACKUP_S3_PUBKEY holds a PRIVATE key: take it off this server and make a new pair"; return; }
    [ "$(grep -c '^pub' <<< "$out")" = 1 ] || { echo "a key file of BACKUP_S3_PUBKEY must hold exactly one public key"; return; }
    awk -F: '$1 == "pub" && $2 !~ /[eridn]/ && $12 ~ /E/ { good = 1 } END { exit !good }' <<< "$out" || { echo "a key of BACKUP_S3_PUBKEY has expired or cannot encrypt"; return; }
  done
}
encrypt() {  # encrypt NAME BYTES SHA256: the dump into $ENC, for every key. Fails unless exactly the dump's bytes went in
  local total used after r=()
  read -r total used < <(if [ -n "${REGION_DF:-}" ]; then echo "$REGION_DF"; else df -Pm "$STATE" | awk 'NR == 2 { print $2, $3 }'; fi)
  after=$(( (used + $2 / 1048576 + 500) * 100 / total ))
  [ "$after" -lt "$DPCT" ] || { echo "no room to encrypt it: the disk would reach ${after} percent, the limit is ${DPCT}"; return 1; }
  for k in "${KEYS[@]}"; do r+=(--recipient-file "$k"); done
  L "nice -n 19 cat '$LDIR/$1'" </dev/null 2>/dev/null | nice -n 19 python3 -c '
import hashlib, sys
h = hashlib.sha256()
while b := sys.stdin.buffer.read(262144):
    h.update(b); sys.stdout.buffer.write(b)
sys.stdout.buffer.flush()
sys.exit(h.hexdigest() != sys.argv[1])' "$3" 2>/dev/null | (umask 077; G --yes --trust-model always --compress-algo none --cipher-algo AES256 "${r[@]}" --output "$ENC" --encrypt) 2>/dev/null \
    || { echo "it could not be encrypted"; return 1; }
  # Whether it opens cannot be tried here: the private halves are never on this server. But it is not compressed, so it is always larger than the dump.
  [ "$(stat -c %s "$ENC" 2>/dev/null || echo 0)" -gt "$2" ] || { echo "the encrypted file is smaller than the dump"; return 1; }
}
tell_console() {  # the last state for Console > Storage (the website reads the backups volume, read-only)
  printf '%s\n' "$1" | L "cat > '$LDIR/.region-copy.tmp' && mv -f '$LDIR/.region-copy.tmp' '$LDIR/region-copy.json'" || log "the state could not be kept for the console"
}

pick() {  # the dump to send: the newest nightly one (taken from 20:30 UTC on); when the nightly is missing for 30 hours, the newest of any hour
  local all nightly newest last
  all="$(dumps)"; [ -n "$all" ] || return 0
  nightly="$(printf '%s\n' "$all" | grep -E '_203[0-9]{3}\.dump$' | tail -n 1 || true)"; newest="$(printf '%s\n' "$all" | tail -n 1)"
  last="$(date -u -d "$(printf '%s' "${nightly:-finlit-1970-01-01_000000.dump}" | sed -E 's/^finlit-(.{10})_(..)(..)(..)\.dump$/\1 \2:\3:\4/')" +%s)"
  if [ $(( $(date -u -d "${REGION_NOW:-now}" +%s) - last )) -gt 108000 ]; then echo "$newest"; else echo "$nightly"; fi
}

cmd_copy() {
  [ -n "$BUCKET" ] && [ -n "$REGION" ] && [ -n "$KEY_ID" ] && [ -n "$SECRET" ] || exit 0
  local bad f size sum md5="" said rc key bytes send why="" note=""
  bad="$(wrong)"; [ -z "$bad" ] || { log "$bad"; exit 1; }
  mkdir -p "$STATE"; touch "$SENT"; chmod 600 "$SENT"; exec 6>"$STATE/region.lock"; flock -n 6 || { log "another upload is running"; exit 0; }
  rm -f "$ENC"                                                          # left by a run that was cut off
  f="$(pick)"; [ -n "$f" ] || { log "no dump here yet"; exit 0; }
  ! grep -q "^$f " "$SENT" || exit 0                                   # this one is there
  size="$(L "stat -c %s '$LDIR/$f'" </dev/null | tr -dc '0-9')"; sum="$(L "sha256sum '$LDIR/$f'" </dev/null | cut -d' ' -f1)"
  [ -z "$ENDPOINT" ] || [ -n "$PUBKEYS" ] || md5="$(L "nice -n 19 md5sum '$LDIR/$f'" </dev/null | cut -d' ' -f1)"
  [ ${#sum} -eq 64 ] && [ -n "$size" ] || { log "$f could not be read"; exit 1; }
  key="$f"; bytes="$size"; send="$sum"
  if [ -n "$PUBKEYS" ]; then                                        # encrypted or not at all
    trap 'rm -f "$ENC"' EXIT
    why="$(bad_keys)"; [ -n "$why" ] || why="$(encrypt "$f" "$size" "$sum")" || why="${why:-it could not be encrypted}"
    if [ -n "$why" ]; then
      log "$f is NOT sent: $why; tried again in an hour"
      tell_console "{\"ok\": false, \"at\": \"$(date -u +%FT%TZ)\", \"dump\": \"$f\", \"bytes\": $size, \"region\": \"$PLACE\", \"why\": \"$(printf '%s' "$why" | tr -cd 'A-Za-z0-9 .,:()_-' | cut -c1-160)\"}"
      exit 1
    fi
    key="$f.gpg"; bytes="$(stat -c %s "$ENC")"; send="$(sha256sum "$ENC" | cut -d' ' -f1)"; md5="$(md5sum "$ENC" | cut -d' ' -f1)"
    note=" (encrypted for ${#KEYS[@]} key(s), as $key, SHA-256 $send)"
  fi
  log "sending $key ($((bytes / 1048576)) MB, at most $MBPS MB a second)"
  rc=0; said="$(if [ -n "$PUBKEYS" ]; then cat "$ENC"; else L "nice -n 19 cat '$LDIR/$f'" </dev/null 2>/dev/null; fi | BACKUP_S3_KEY_ID="$KEY_ID" BACKUP_S3_SECRET="$SECRET" BACKUP_S3_ENDPOINT="$ENDPOINT" nice -n 19 python3 "$HERE/s3_put.py" --bucket "$BUCKET" --region "$REGION" --key "$PREFIX/$key" --size "$bytes" --sha256 "$send" --class "$CLASS" --md5 "$md5" --mbps "$MBPS")" || rc=$?
  # 3: S3 holds an object of this name already. It takes one only when its own checksum equals the one sent, and a dump's name is never used twice, so
  # that is this dump, from an upload whose answer was lost.
  if [ "$rc" = 0 ] || [ "$rc" = 3 ]; then
    [ "$rc" = 0 ] || [ -z "$note" ] || note=" (as $key, encrypted by an earlier run)"        # every encryption gives other bytes: this run's checksum is not that object's
    printf '%s %s %s %s %s\n' "$f" "$size" "$sum" "$(date -u +%FT%TZ)" "$said$note" >> "$SENT"
    log "$f is in $PLACE: $said$note"
    tell_console "{\"ok\": true, \"at\": \"$(date -u +%FT%TZ)\", \"dump\": \"$f\", \"bytes\": $size, \"region\": \"$PLACE\", \"encrypted\": $([ -n "$PUBKEYS" ] && echo true || echo false), \"sent\": $(wc -l < "$SENT")}"
  else
    log "$f is NOT in $PLACE: $said; tried again in an hour"
    tell_console "{\"ok\": false, \"at\": \"$(date -u +%FT%TZ)\", \"dump\": \"$f\", \"bytes\": $size, \"region\": \"$PLACE\", \"why\": \"$(printf '%s' "$said" | tail -n 1 | tr -cd 'A-Za-z0-9 .,()-' | cut -c1-160)\"}"
    exit 1
  fi
}

cmd_status() {
  local bad; if [ -z "$BUCKET$REGION$KEY_ID$SECRET" ]; then echo "off: no BACKUP_S3_ setting in $ENV_FILE (deploy/aws/README.md, \"A backup in another region\")"; return; fi
  for n in BACKUP_S3_BUCKET BACKUP_S3_REGION BACKUP_S3_KEY_ID BACKUP_S3_SECRET; do echo "$n: $([ -n "$(envval $n)" ] && echo set || echo MISSING)"; done
  echo "place: $PLACE"; bad="$(wrong)"; [ -z "$bad" ] || echo "problem: $bad"
  if [ -z "$PUBKEYS" ]; then echo "encryption: off (BACKUP_S3_PUBKEY)"; else
    bad="$(bad_keys)"; echo "encryption: ${bad:-on, for ${#KEYS[@]} key(s)}"
    [ -n "$bad" ] || for k in "${KEYS[@]}"; do echo "  key $(G --show-keys --with-colons "$k" 2>/dev/null | awk -F: '$1 == "fpr" { print $10; exit }')"; done
  fi
  echo "next to send: $(f="$(pick)"; if [ -z "$f" ]; then echo none; elif grep -q "^$f " "$SENT" 2>/dev/null; then echo "nothing, $f is there"; else echo "$f"; fi)"
  echo "--- sent"; tail -n 10 "$SENT" 2>/dev/null | cut -d' ' -f1,2,4- || true
}

case "${1:-copy}" in
  copy)   cmd_copy ;;
  status) cmd_status ;;
  *) echo "usage: backup-region.sh [copy|status]" >&2; exit 2 ;;
esac
