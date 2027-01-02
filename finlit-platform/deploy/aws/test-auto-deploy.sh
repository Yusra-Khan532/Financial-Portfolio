#!/usr/bin/env bash
# Tests auto-deploy.sh with a fake repository and a fake deploy.sh (no docker, no network). Run:  bash deploy/aws/test-auto-deploy.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export FINLIT_HOME="$T/home"; mkdir -p "$FINLIT_HOME/src/sub/deploy/aws"
ORIGIN="$T/origin.git"; git init -q --bare "$ORIGIN"
W="$T/work"; git clone -q "$ORIGIN" "$W" 2>/dev/null; git -C "$W" checkout -q -b main
commit() { echo "$1" > "$W/f.txt"; git -C "$W" add f.txt; git -C "$W" -c user.name=t -c user.email=t@t commit -q -m "$1"; git -C "$W" push -q origin main 2>/dev/null; }
commit one
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
# a fake deploy.sh: records what it was asked, and acts as FAKE_MODE says
echo imgA > "$T/image"; : > "$T/calls"
cat > "$FINLIT_HOME/src/sub/deploy/aws/deploy.sh" <<FAKE
#!/usr/bin/env bash
[ "\$1" = backup-newest ] && { echo "\${FAKE_NEWEST:-}"; exit 0; }   # asked by the backup rule (section 15), not a step: not recorded
echo "\$1" >> "$T/calls"
case "\$1" in
  backup) exit 0 ;;
  clean) exit 0 ;;
  rollback) echo imgA > "$T/image"; exit 0 ;;
  jobs) case "\${FAKE_JOBS:-moved}" in
          pending) echo "    the jobs container moves to the new code when the running long job is done: waiting for ingest (held \$RANDOM min)"; exit 0 ;;
          *) rm -f "$FINLIT_HOME/state/jobs_pending"; echo "    the jobs container runs the new code"; exit 0 ;;
        esac ;;
  deploy) [ "\${FAKE_JOBS:-}" = pending ] && echo jobcodeX > "$FINLIT_HOME/state/jobs_pending"   # deploy.sh deploy: the jobs move had to wait
          case "\${FAKE_MODE:-ok}" in
            ok) echo imgB > "$T/image"; echo "\${DEPLOY_SHA:-head}" > "$T/deployed.sha"; exit 0 ;;
            unhealthy) echo imgC > "$T/image"; exit 1 ;;
            early) exit 1 ;;
          esac ;;
esac
FAKE
# GitHub's answer about a commit's checks (the workflow runs its push started): runs "name|status|conclusion|attempt" ... writes it; every test before
# section 9 sees all checks green, as a commit that passed CI
runs() {
  local out="" sep="" n s c a cj
  for x in "$@"; do
    IFS='|' read -r n s c a <<<"$x"; if [ -n "$c" ]; then cj="\"$c\""; else cj=null; fi
    out="$out$sep{\"name\":\"$n\",\"status\":\"$s\",\"conclusion\":$cj,\"run_attempt\":${a:-1},\"id\":1}"; sep=","
  done
  printf '{"total_count":%s,"workflow_runs":[%s]}' "$#" "$out" > "$T/ci.json"
}
runs "Platform CI|completed|success" "Security|completed|success" "codeql|completed|success" "platform-image|completed|success"
export DEPLOY_SH="$FINLIT_HOME/src/sub/deploy/aws/deploy.sh" IMAGE_ID_CMD="cat $T/image" DISK_PCT_CMD="echo 40" CI_RUNS_CMD="echo \$CI_SHA > $T/ci.sha; if [ -f $T/ci-\$CI_SHA.json ]; then cat $T/ci-\$CI_SHA.json; else cat $T/ci.json; fi"
# the host's readings for the handover gate (section 20): a calm host in every section, so each deploy goes at once
printf 'MemTotal: 2000000 kB\nMemAvailable: 900000 kB\n' > "$T/meminfo"; printf 'some avg10=0.00 avg60=0.00 avg300=0.00 total=0\nfull avg10=0.00 avg60=0.10 avg300=0.00 total=0\n' > "$T/psi"
export HANDOVER_NOW_HM=1600 HOST_SWAPIN_CMD="echo 0" HOST_MEMINFO="$T/meminfo" HOST_PSI="$T/psi" LONG_RUNNING_CMD="true" HANDOVER_RECHECK_S=0
export AUTO_DEPLOY_MIN_GAP_MIN=0                       # every section but 14 deploys back to back: the deploy slot (one deploy every N minutes) is off
A="${AUTO_DEPLOY_SH:-$HERE/auto-deploy.sh}"           # AUTO_DEPLOY_SH=<another copy> runs these tests against it (an older version, say)
mkdir -p "$FINLIT_HOME/state"; date +%s > "$FINLIT_HOME/state/last_daily_clean"   # today's daily cleaning is done, so the tests below only see what they ask for
fail=0; ok() { if [ "$2" = "$3" ]; then echo "PASS  $1"; else echo "FAIL  $1 (wanted '$2', got '$3')"; fail=1; fi; }
calls() { tr '\n' ' ' < "$T/calls" | sed 's/ $//'; }
reset() { : > "$T/calls"; }

# 1. nothing deployed yet and the checkout is not at the remote commit: the first run deploys
FAKE_MODE=ok bash "$A" >/dev/null 2>&1;            ok "first new commit is deployed (backup, then deploy)" "backup deploy" "$(calls)"
ok "the deployed commit is recorded" "$(git -C "$W" rev-parse HEAD)" "$(cat "$FINLIT_HOME/state/auto_deployed_sha")"
reset; bash "$A" >/dev/null 2>&1;                  ok "no change: nothing runs" "" "$(calls)"
# 2. a new commit that fails before replacing the build: no rollback, never retried
commit two; reset; FAKE_MODE=early bash "$A" >/dev/null 2>&1; rc=$?
ok "early failure: backup and deploy, no rollback" "backup deploy" "$(calls)"
ok "early failure exits non-zero" "1" "$rc"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;     ok "the failed commit is not tried again" "" "$(calls)"
# 3. a newer commit is tried; this one starts and is unhealthy: rolled back
commit three; reset; echo imgA > "$T/image"; FAKE_MODE=unhealthy bash "$A" >/dev/null 2>&1
ok "unhealthy new build is rolled back" "backup deploy rollback" "$(calls)"
ok "the image is the old one again" "imgA" "$(cat "$T/image")"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;     ok "a rolled-back commit is not retried" "" "$(calls)"
# 4. pause stops everything, resume continues
commit four; reset; bash "$A" pause >/dev/null 2>&1; FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "paused: nothing deployed" "" "$(calls)"
bash "$A" resume >/dev/null 2>&1; FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "resumed: the waiting commit is deployed" "backup deploy" "$(calls)"
ok "failed marker cleared after a success" "none" "$(cat "$FINLIT_HOME/state/auto_failed_sha" 2>/dev/null || echo none)"
# 5. an unreachable repository does nothing and does not fail
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$T/missing.git" > "$FINLIT_HOME/auto-deploy.conf"
commit five; reset; bash "$A" >/dev/null 2>&1; rc=$?
ok "unreachable repository: no deploy, exit 0" "0 " "$rc $(calls)"
# 6. two checks at once: the second one leaves quietly
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
exec 8>"$FINLIT_HOME/state/auto_deploy.lock"; flock -n 8; reset; bash "$A" >/dev/null 2>&1
ok "a check is already running: nothing runs" "" "$(calls)"
exec 8>&-   # release the lock the previous test held
# 7. housekeeping: a disk at 90% is cleaned (once in 30 minutes); a disk at 40% is not
reset; DISK_PCT_CMD="echo 90" bash "$A" >/dev/null 2>&1; ok "a full disk is cleaned first" "clean" "$(calls | cut -d" " -f1)"
reset; DISK_PCT_CMD="echo 90" bash "$A" >/dev/null 2>&1; ok "...but not again within 30 minutes" "" "$(calls)"
reset; rm -f "$FINLIT_HOME/state/last_clean"; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1; ok "a disk with room is left alone (already cleaned today)" "" "$(calls)"
reset; rm -f "$FINLIT_HOME/state/last_daily_clean"; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1; ok "a day without cleaning: waste is cleared even with room" "clean" "$(calls | cut -d" " -f1)"
reset; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1; ok "...and only once a day" "" "$(calls)"
# the backups off the server (backup-offsite.sh): once an hour, only once BACKUP_REMOTE is set in .env.aws, also while deploys are paused
reset; echo 'BACKUP_REMOTE=ubuntu@10.0.0.5:/srv/finlit-backups' > "$FINLIT_HOME/.env.aws"
DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;          ok "BACKUP_REMOTE set: the backups are copied off the server" "offsite" "$(calls)"
reset; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;   ok "...at most once an hour" "" "$(calls)"
reset; rm -f "$FINLIT_HOME/state/last_offsite"; bash "$A" pause >/dev/null 2>&1; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1; bash "$A" resume >/dev/null 2>&1
ok "...also while deploys are paused" "offsite" "$(calls)"
rm -f "$FINLIT_HOME/.env.aws" "$FINLIT_HOME/state/last_offsite"
reset; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;   ok "without BACKUP_REMOTE nothing is copied" "" "$(calls)"
# the copy in another region (backup-region.sh) and the monthly restore test (restore-test.sh), task #667: each off until its setting is there
reset; printf 'BACKUP_S3_BUCKET=\nRESTORE_TEST=off\n' > "$FINLIT_HOME/.env.aws"
DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;          ok "no bucket and RESTORE_TEST=off: neither runs" "" "$(calls)"
reset; echo 'BACKUP_S3_BUCKET=example-bucket' > "$FINLIT_HOME/.env.aws"
DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;          ok "a bucket is set: the backup goes to the other region" "region-copy" "$(calls)"
reset; DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;   ok "...looked at once an hour" "" "$(calls)"
reset; echo 'RESTORE_TEST=on' > "$FINLIT_HOME/.env.aws"
DISK_PCT_CMD="echo 40" bash "$A" >/dev/null 2>&1;          ok "RESTORE_TEST=on: the restore test is asked whether it is due" "restore-test" "$(calls)"
rm -f "$FINLIT_HOME/.env.aws" "$FINLIT_HOME/state/last_region_copy"
# 8. a website deploy never waits for a job (founder, 14 Nov 2026): the jobs container moves separately (deploy.sh jobs), and a move that has to wait for a
#    long job is asked again at every check, also when nothing new was committed or GitHub cannot be reached; force moves it at once
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
date +%s > "$FINLIT_HOME/state/last_daily_clean"; rm -f "$FINLIT_HOME/state/last_clean"
commit six; reset
FAKE_JOBS=pending FAKE_MODE=ok bash "$A" >/dev/null 2>&1;  ok "a long job runs: the website is deployed at once all the same" "backup deploy" "$(calls)"
ok "...and the jobs move is left waiting" "jobcodeX" "$(cat "$FINLIT_HOME/state/jobs_pending" 2>/dev/null)"
reset; FAKE_JOBS=pending bash "$A" >/dev/null 2>&1;         ok "next check, nothing new: the waiting jobs move is asked again" "jobs" "$(calls)"
n1="$(grep -c 'jobs container:' "$FINLIT_HOME/logs/auto-deploy.log")"; FAKE_JOBS=pending bash "$A" >/dev/null 2>&1; n2="$(grep -c 'jobs container:' "$FINLIT_HOME/logs/auto-deploy.log")"
ok "the same wait is logged once, not every check" "$n1" "$n2"
commit seven; reset; FAKE_JOBS=pending FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "a second commit while the jobs move waits: deployed to the website at once" "backup deploy" "$(calls)"
reset; FAKE_JOBS=moved bash "$A" >/dev/null 2>&1;           ok "the long job is done: the jobs container moves" "jobs" "$(calls)"
ok "...and nothing is waiting any more" "none" "$(cat "$FINLIT_HOME/state/jobs_pending" 2>/dev/null || echo none)"
reset; bash "$A" >/dev/null 2>&1;                           ok "nothing waiting, nothing new: nothing runs" "" "$(calls)"
ok "the newest commit is recorded" "$(git -C "$W" rev-parse HEAD)" "$(cat "$FINLIT_HOME/state/auto_deployed_sha")"
commit eight; reset; FAKE_MODE=ok bash "$A" force >/dev/null 2>&1; ok "force: deployed and the jobs container moved at once" "backup deploy jobs" "$(calls)"
reset; bash "$A" force >/dev/null 2>&1;                     ok "force with nothing new: the jobs container is moved at once" "jobs" "$(calls)"
echo jobcodeY > "$FINLIT_HOME/state/jobs_pending"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$T/missing.git" > "$FINLIT_HOME/auto-deploy.conf"
reset; FAKE_JOBS=moved bash "$A" >/dev/null 2>&1;           ok "GitHub unreachable: a waiting jobs move still goes" "jobs" "$(calls)"
# 9. the checks gate (25 Nov 2026): a commit is deployed only once the checks its push started are green
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
rm -f "$FINLIT_HOME/state/jobs_pending"; L="$FINLIT_HOME/logs/auto-deploy.log"
commit nine; reset
runs "Platform CI|in_progress||1" "Security|completed|success"
FAKE_MODE=ok bash "$A" >/dev/null 2>&1;                     ok "checks still running: not deployed" "" "$(calls)"
ok "GitHub is asked about the new commit" "$(git -C "$W" rev-parse HEAD)" "$(cat "$T/ci.sha")"
runs "Security|completed|success"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "a required check not started yet: not deployed" "" "$(calls)"
runs "Platform CI|completed|failure" "Security|completed|success"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "a check failed: not deployed" "" "$(calls)"
ok "...and the failure is named in the log" "1" "$(grep -c 'red: Platform CI failure' "$L")"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "...still red at the next check: still not deployed" "" "$(calls)"
ok "...and logged once, not every check" "1" "$(grep -c 'red: Platform CI failure' "$L")"
ok "a red commit is not marked failed (a re-run can still turn it green)" "none" "$(cat "$FINLIT_HOME/state/auto_failed_sha" 2>/dev/null || echo none)"
: > "$T/ci.json"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "GitHub cannot be asked: not deployed" "" "$(calls)"
runs "Platform CI|completed|failure|1" "Platform CI|completed|success|2" "Security|completed|success" "platform-image|completed|failure"
reset; out="$(FAKE_MODE=ok bash "$A" now 2>&1)"
ok "a re-run turned green (the image build is not part of the verdict): deployed" "backup deploy" "$(calls)"
ok "...and 'now' says why" "1" "$(printf '%s' "$out" | grep -c 'green: Platform CI, Security passed')"
commit ten; runs "Platform CI|completed|cancelled" "Security|completed|success"
reset; FAKE_MODE=ok bash "$A" skip-ci >/dev/null 2>&1;      ok "skip-ci: deployed by hand although a check is red" "backup deploy" "$(calls)"
ok "...and it is logged" "1" "$(grep -c 'skip-ci: deploying' "$L")"
commit eleven; runs "Platform CI|queued||1" "Security|completed|success"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nCI_WAIT_WARN_MIN=0\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
reset; bash "$A" >/dev/null 2>&1; bash "$A" >/dev/null 2>&1
ok "a long wait is warned about once" "1" "$(grep -c 'have not finished after 0 minutes' "$L")"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nCI_GATE=off\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "CI_GATE=off: deployed without asking" "backup deploy" "$(calls)"
ok "status shows the gate" "1" "$(bash "$A" status 2>/dev/null | grep -c '^checks gate:    off')"
# 10. the newest GREEN commit is deployed (27 Nov 2026): a commit whose checks are still running, or red, never holds back an older green one
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
runs "Platform CI|completed|success" "Security|completed|success"; cp "$T/ci.json" "$T/green.json"
runs "Platform CI|in_progress||1" "Security|completed|success"; cp "$T/ci.json" "$T/running.json"
runs "Platform CI|completed|failure" "Security|completed|success"; cp "$T/ci.json" "$T/red.json"
at() { cp "$T/$2.json" "$T/ci-$(git -C "$W" rev-parse "$1").json"; }   # at REV VERDICT: GitHub's answer for that commit
rev() { git -C "$W" rev-parse "$1"; }
cp "$T/running.json" "$T/ci.json"                                       # any commit not named below: still running
D="$FINLIT_HOME/state/auto_deployed_sha"
commit c1; commit c2; at HEAD~1 green; at HEAD running
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "the newest commit still running, an older one green: the older one is deployed" "$(rev HEAD~1)" "$(cat "$D")"
ok "...deploy.sh is told that exact commit" "$(rev HEAD~1)" "$(cat "$T/deployed.sha")"
ok "...and the log says why" "1" "$(grep -c "the newest green commit is $(rev HEAD~1)" "$L")"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "the newest is still running: nothing more runs" "" "$(calls)"
at HEAD green
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "the newest turns green: it is deployed" "$(rev HEAD)" "$(cat "$D")"
commit c3; at HEAD running
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "everything newer than the deployed commit still running: wait" "" "$(calls)"
commit c4; at HEAD red; at HEAD~1 green
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "the newest red, an older one green: the green one is deployed" "$(rev HEAD~1)" "$(cat "$D")"
commit c5; at HEAD running; at HEAD~1 red
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "never backwards: a green commit at or before the deployed one is not deployed again" "" "$(calls)"
at HEAD green
reset; FAKE_MODE=early bash "$A" >/dev/null 2>&1;           ok "a green commit whose deploy fails..." "backup deploy" "$(calls)"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1;              ok "...is never tried again, and nothing past the deployed one is taken instead" "" "$(calls)"
n="$(grep -c . "$FINLIT_HOME/state/ci_verdicts")"; reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "a green verdict is kept: it is not added again" "$n" "$(grep -c . "$FINLIT_HOME/state/ci_verdicts")"
# the repository's own address gives the GitHub name the checks are asked of
printf 'REPO_URL=https://github.com/Owner/Repo.git\n' > "$FINLIT_HOME/auto-deploy.conf"
got="$(bash "$A" status 2>/dev/null | sed -n 's/^checks gate:    on (asks \([^)]*\)).*/\1/p')"
ok "CI_REPO is read from a github.com REPO_URL" "Owner/Repo" "$got"
# 11. the order of asking (29 Nov 2026, live: the site waited about 90 minutes with 15 commits above it): the newest commit first, then the others OLDEST
#     first, keeping the newest green one, at most CI_ASK_MAX asks per check. The fake GitHub below answers only CI_ASK_MAX (12) questions per check, as
#     GitHub stops answering past its hourly limit; before the fix the 12 newest commits, all still running, took every answer and nothing was deployed.
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
cat > "$T/gh.sh" <<GH
n="\$(grep -c . "$T/ci.asks" 2>/dev/null)"; echo "\$CI_SHA" >> "$T/ci.asks"
[ "\${n:-0}" -lt "\${GH_LIMIT:-12}" ] || exit 0          # past the limit: no answer
if [ -f "$T/ci-\$CI_SHA.json" ]; then cat "$T/ci-\$CI_SHA.json"; else cat "$T/ci.json"; fi
GH
asks() { grep -c . "$T/ci.asks" 2>/dev/null || echo 0; }
check() { : > "$T/ci.asks"; reset; CI_RUNS_CMD="sh $T/gh.sh" FAKE_MODE=ok bash "$A" >/dev/null 2>&1; }
cp "$T/running.json" "$T/ci.json"; rm -f "$FINLIT_HOME/state/auto_failed_sha" "$FINLIT_HOME/state/auto_failed_list"
commit g0; at HEAD green; check; ok "(set-up) a green commit is deployed" "$(rev HEAD)" "$(cat "$D")"
commit g1; at HEAD green; P=()
for i in $(seq 1 14); do commit "p$i"; P[$i]="$(rev HEAD)"; done           # 14 commits above g1, more than CI_ASK_MAX, every one still running
check
ok "14 commits still running above an older green one: the green one is deployed" "$(rev "${P[1]}~1")" "$(cat "$D")"
ok "...GitHub is asked at most CI_ASK_MAX (12) times in one check" "yes" "$([ "$(asks)" -le 12 ] && echo yes || echo no)"
ok "...the newest commit is asked first" "${P[14]}" "$(head -n 1 "$T/ci.asks")"
ok "...then the oldest one" "$(rev "${P[1]}~1")" "$(sed -n 2p "$T/ci.asks")"
check;                                                       ok "...the next check, all still running: nothing more runs" "" "$(calls)"
ok "...and nothing older is deployed again (never backwards)" "$(rev "${P[1]}~1")" "$(cat "$D")"
# several checks with a small budget (CI_ASK_MAX=3): p1..p9 turn green; each check moves forward until the newest green one is deployed
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nCI_ASK_MAX=3\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
for i in $(seq 1 9); do cp "$T/green.json" "$T/ci-${P[$i]}.json"; done
seen=""; back=no; last=0
for k in 1 2 3 4 5 6; do
  check; d="$(cat "$D")"
  for i in $(seq 1 14); do [ "${P[$i]}" = "$d" ] && { [ "$i" -ge "$last" ] || back=yes; last=$i; seen="$seen p$i"; }; done
  [ "$(asks)" -le 3 ] || back="asked $(asks) times"
done
ok "a small budget: each check moves forward to the next green ones" " p2 p4 p6 p8 p9 p9" "$seen"
ok "...never backwards, and never more than CI_ASK_MAX asks per check" "no" "$back"
ok "...ending at the newest green commit" "${P[9]}" "$(cat "$D")"
cp "$T/green.json" "$T/ci-${P[14]}.json"; check
ok "the newest commit turns green: it is deployed, past the ones still running" "${P[14]}" "$(cat "$D")"
# 12. the branch's history copy (29 Nov 2026, live: the gate saw only the newest commit, silently): a broken copy is made again, and a history that cannot be
#     read is logged with git's reason, once, while the gate decides on the newest commit alone (never anything older, never backwards)
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
C="$FINLIT_HOME/state/git-cache"; rm -rf "$C"; mkdir -p "$C"; echo junk > "$C/HEAD"; echo junk > "$C/config"   # a copy left broken
commit h1; at HEAD green; commit h2; at HEAD running; check
ok "a broken history copy: made again, and the older green commit is deployed" "$(rev HEAD~1)" "$(cat "$D")"
ok "...and the log says so" "1" "$(grep -c 'made again from nothing, it reads now' "$L")"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nAUTO_DEPLOY_LOOKBACK=x\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"   # git refuses this depth
commit h3; at HEAD green; commit h4; at HEAD running; check; check
ok "the history cannot be read: only the newest commit is decided on (still running: nothing)" "" "$(calls)"
ok "...git's reason is logged, once over two checks" "1" "$(grep -c "the branch's history could not be read (git: .*depth" "$L")"
ok "...and the copy is not downloaded again within the hour" "yes" "$([ -d "$C" ] && echo yes || echo no)"
at HEAD green; check;                                        ok "...the newest commit turns green: it is deployed" "$(rev HEAD)" "$(cat "$D")"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
commit h5; at HEAD running; check;                           ok "the history reads again: that is logged" "1" "$(grep -c "history can be read again" "$L")"
# 13. the history copy grows by a pack at every check and git never tidies it (3.6 GB on the live server, 11 Dec 2026): over HISTORY_CACHE_MAX_MB it is
#     made again from nothing, at most once an hour, and the gate goes on working
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nHISTORY_CACHE_MAX_MB=1\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
head -c 3000000 /dev/zero > "$C/objects/pack/stale-pack-1"; rm -f "$FINLIT_HOME/state/history_sized"
commit g1; at HEAD green; commit g2; at HEAD running; check
ok "a history copy over its size limit is made again from nothing" "1" "$(grep -c 'history copy had grown to [0-9]* MB (over 1 MB): made again from nothing' "$L")"
ok "...the stale packs are gone" "no" "$([ -e "$C/objects/pack/stale-pack-1" ] && echo yes || echo no)"
ok "...and the older green commit is still deployed" "$(rev HEAD~1)" "$(cat "$D")"
head -c 3000000 /dev/zero > "$C/objects/pack/stale-pack-2"; commit g3; at HEAD running; check
ok "...its size is read at most once an hour" "yes" "$([ -e "$C/objects/pack/stale-pack-2" ] && echo yes || echo no)"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"; rm -f "$FINLIT_HOME/state/history_sized"
commit g4; at HEAD running; check
ok "...a copy under the default limit (300 MB) is left alone" "yes" "$([ -e "$C/objects/pack/stale-pack-2" ] && echo yes || echo no)"
if [ "$(id -u)" = 0 ] && id nobody >/dev/null 2>&1; then       # only root can make a copy that belongs to someone else
  chown -R nobody "$C"; commit h6; at HEAD green; commit h7; at HEAD running; check
  ok "a copy owned by another user: this user keeps its own, and the older green commit is deployed" "$(rev HEAD~1)" "$(cat "$D")"
  ok "...and the log says why" "1" "$(grep -c 'belongs to another user' "$L")"
fi
# 14. the deploy slot (11 Dec 2026): at most one website deploy every AUTO_DEPLOY_MIN_GAP_MIN minutes (default 15); what is merged meanwhile goes out together
#     at the next slot, as the newest green commit; `now` never waits; a waiting jobs move is still asked at every check
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
rm -f "$FINLIT_HOME/state/jobs_pending" "$FINLIT_HOME/state/last_deploy_at"            # no deploy yet: the first one never waits
slot() { reset; env -u AUTO_DEPLOY_MIN_GAP_MIN FAKE_MODE=ok "$@" >/dev/null 2>&1; }
commit s1; at HEAD green; slot bash "$A"
ok "(set-up) a deploy: its slot starts" "backup deploy" "$(calls)"
ok "...the time is kept" "yes" "$([ -s "$FINLIT_HOME/state/last_deploy_at" ] && echo yes || echo no)"
commit s2; at HEAD green; commit s3; at HEAD green; slot bash "$A"
ok "two green commits within 15 minutes of the last deploy: they wait" "" "$(calls)"
slot bash "$A"
ok "...still waiting at the next check" "" "$(calls)"
ok "...said once in the log, with the time of the next slot" "1" "$(grep -c "waits for the next deploy slot at [0-9][0-9]:[0-9][0-9] (at most one website deploy every 15 minutes" "$L")"
echo jobcodeZ > "$FINLIT_HOME/state/jobs_pending"; FAKE_JOBS=pending slot bash "$A"
ok "...a waiting jobs move is still asked meanwhile" "jobs" "$(calls)"; rm -f "$FINLIT_HOME/state/jobs_pending"
echo $(( $(date +%s) - 16 * 60 )) > "$FINLIT_HOME/state/last_deploy_at"; slot bash "$A"
ok "the slot is free: both go out together, as the newest" "backup deploy:$(rev HEAD)" "$(calls):$(cat "$D")"
commit s4; at HEAD green; slot bash "$A" now
ok "'now' does not wait for the slot" "backup deploy:$(rev HEAD)" "$(calls):$(cat "$D")"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nAUTO_DEPLOY_MIN_GAP_MIN=0\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
commit s5; at HEAD green; slot bash "$A"
ok "AUTO_DEPLOY_MIN_GAP_MIN=0: no slot" "backup deploy" "$(calls)"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nAUTO_DEPLOY_MIN_GAP_MIN=40\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
echo $(( $(date +%s) - 30 * 60 )) > "$FINLIT_HOME/state/last_deploy_at"; commit s6; at HEAD green; slot bash "$A"
ok "a longer slot from the configuration file is kept" "" "$(calls)"
ok "status shows the slot" "1" "$(env -u AUTO_DEPLOY_MIN_GAP_MIN bash "$A" status 2>/dev/null | grep -c '^deploy slot:    at most one website deploy every 40 minutes')"
# 15. the backup before a deploy (11 Dec 2026): a deploy that changes no stored data reuses a saved copy under BACKUP_REUSE_MIN minutes old (default 120)
#     instead of taking a new full copy; a change to a migration or a start-up data step, an unknown change, an old or unreadable copy: a new copy as before
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
L="$FINLIT_HOME/logs/auto-deploy.log"
put() { mkdir -p "$W/$(dirname "$1")"; echo "$2" > "$W/$1"; git -C "$W" add "$1"; git -C "$W" -c user.name=t -c user.email=t@t commit -q -m "$2"; git -C "$W" push -q origin main 2>/dev/null; }
copy_at() { date -u -d "@$(( $(date +%s) - $1 * 60 ))" '+finlit-%Y-%m-%d_%H%M%S.dump'; }   # copy_at N: the name of a copy saved N minutes ago
bk() { reset; : > "$L"; FAKE_MODE=ok FAKE_NEWEST="$1" bash "$A" >/dev/null 2>&1; }
commit r0; at HEAD green; bk "$(copy_at 30)"
ok "(set-up) a deploy" "$(rev HEAD)" "$(cat "$D")"
commit r1; at HEAD green; n="$(copy_at 30)"; bk "$n"
ok "no data change, a copy 30 minutes old: no new copy, deployed" "deploy:$(rev HEAD)" "$(calls):$(cat "$D")"
ok "...the log names the copy it reuses" "1" "$(grep -c "no new backup before the deploy: the newest copy, $n (30 minutes old, under BACKUP_REUSE_MIN=120)" "$L")"
commit r2; at HEAD green; n="$(copy_at 130)"; bk "$n"
ok "no data change, the copy is 130 minutes old: a new copy first" "backup deploy" "$(calls)"
ok "...and the log says why" "1" "$(grep -c "backup before the deploy (the newest copy, $n, is 130 minutes old)" "$L")"
put sub/backend/finlit/migrations/999_x.sql "a migration"; at HEAD green; bk "$(copy_at 5)"
ok "a new migration: a new copy, however recent the last one" "backup deploy" "$(calls)"
ok "...and the log says why" "1" "$(grep -c 'backup before the deploy (this deploy may change what the database holds' "$L")"
put sub/backend/finlit/store.py "migrate changed"; at HEAD green; bk "$(copy_at 5)"
ok "a change to store.py (migrate and its start-up data steps): a new copy" "backup deploy" "$(calls)"
put sub/backend/finlit/learn/loader.py "learn sync"; at HEAD green; bk "$(copy_at 5)"
ok "a change under a data folder (learn/): a new copy" "backup deploy" "$(calls)"
put sub/backend/finlit/world/entities_api.py "not a data step"; at HEAD green; bk "$(copy_at 5)"
ok "a change next to a data step but not one (world/entities_api.py): no new copy" "deploy" "$(calls)"
commit r3; at HEAD green; bk ""
ok "no saved copy can be read: a new copy" "backup deploy" "$(calls)"
commit r4; at HEAD green; bk "finlit-latest.dump"
ok "a name that is not a dated copy: a new copy" "backup deploy" "$(calls)"
commit r5; at HEAD green; bk "$(date -u -d "@$(( $(date +%s) + 3600 ))" '+finlit-%Y-%m-%d_%H%M%S.dump')"
ok "a copy dated in the future (a wrong clock): a new copy" "backup deploy" "$(calls)"
echo 0000000000000000000000000000000000000000 > "$D"; commit r6; at HEAD green; bk "$(copy_at 5)"
ok "the deployed commit is not in the history copy (the change cannot be told): a new copy" "backup deploy" "$(calls)"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nBACKUP_REUSE_MIN=0\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
commit r7; at HEAD green; bk "$(copy_at 1)"
ok "BACKUP_REUSE_MIN=0: a new copy at every deploy" "backup deploy" "$(calls)"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nBACKUP_REUSE_MIN=30\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
commit r8; at HEAD green; bk "$(copy_at 45)"
ok "a shorter BACKUP_REUSE_MIN from the configuration file is kept" "backup deploy" "$(calls)"
commit r9; at HEAD green; bk "$(copy_at 10)"
ok "...and a copy inside it is reused" "deploy" "$(calls)"
# 16. the window does not reach the deployed commit (20 Dec 2026, for #898, live: 29 commits above 7e5da3e from about 22:49 UTC, the 20 newest all still
#     running or red, the only green ones 26th and 27th from the top, outside AUTO_DEPLOY_LOOKBACK=20): the history is read further, up to
#     AUTO_DEPLOY_LOOKBACK_MAX (60), and the newest green commit is deployed, within CI_ASK_MAX asks; logged once. Before the fix nothing was deployed.
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
cp "$T/running.json" "$T/ci.json"; rm -f "$FINLIT_HOME/state/auto_failed_sha" "$FINLIT_HOME/state/auto_failed_list"
commit w0; at HEAD green; check; ok "(set-up) a green commit is deployed" "$(rev HEAD)" "$(cat "$D")"
W0="$(rev HEAD)"; Q=()
for i in $(seq 1 29); do commit "w$i"; Q[$i]="$(rev HEAD)"; done            # 29 commits above it: Q[29] is the newest, Q[3] is 27th from the top
at "${Q[3]}" green; at "${Q[4]}" green; at "${Q[29]}" running; at "${Q[25]}" red; at "${Q[20]}" red
: > "$L"; check
ok "29 commits above the deployed one, the green ones 26th and 27th from the top: the newest green one is deployed" "${Q[4]}" "$(cat "$D")"
ok "...within CI_ASK_MAX (12) asks" "yes" "$([ "$(asks)" -le 12 ] && echo yes || echo no)"
ok "...and the log says the history was read further, once" "1" "$(grep -c "more than AUTO_DEPLOY_LOOKBACK=20 commits are above the deployed one ($W0)" "$L")"
check;                                                       ok "...the next check: the rest still running, nothing more runs" "" "$(calls)"
check
ok "...the note is logged once for each deployed commit (25 still above the new one), not at every check" "2" "$(grep -c "more than AUTO_DEPLOY_LOOKBACK" "$L")"
# the cap holds: with AUTO_DEPLOY_LOOKBACK_MAX=25 the green commits (26th and 27th from the top) are out of reach, so nothing is deployed
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nAUTO_DEPLOY_LOOKBACK_MAX=25\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
commit v0; at HEAD green; check; V0="$(rev HEAD)"; ok "(set-up) deployed" "$V0" "$(cat "$D")"
for i in $(seq 1 29); do commit "v$i"; Q[$i]="$(rev HEAD)"; done
at "${Q[3]}" green; at "${Q[4]}" green; check
ok "AUTO_DEPLOY_LOOKBACK_MAX=25: green commits further back than 25 are not reached, nothing is deployed" "$V0" "$(cat "$D")"
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
check;                                                       ok "...back to the default (60): the newest green one is deployed" "${Q[4]}" "$(cat "$D")"
# a window that reaches the deployed commit is read as before (no further read, no note)
at HEAD green; check; ok "(set-up) the newest is deployed" "$(rev HEAD)" "$(cat "$D")"
: > "$L"; commit u1; at HEAD running; commit u2; at HEAD~1 green; check
ok "a short history above the deployed commit: as before, the green one is deployed, and no note" "$(rev HEAD~1):0" "$(cat "$D"):$(grep -c "more than AUTO_DEPLOY_LOOKBACK" "$L")"
# 17. kept reds (21 Dec 2026, live: main green from about 19:15 UTC, live still on 905bcbe): 49 commits above the deployed one, the 24 oldest red with every
#     run finished, the 25th green, the rest still running. Every check spent its 12 asks on the newest and the same 11 oldest reds, so the green one was
#     never asked. Now a final red is kept and costs no ask, so each check walks 11 further up: the green one is deployed by the third check
#     (1 + 11 + 11 + 2 asks), never with more than CI_ASK_MAX asks, never a red one, never backwards.
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\nAUTO_DEPLOY_LOOKBACK_MAX=60\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
cp "$T/running.json" "$T/ci.json"; rm -f "$FINLIT_HOME/state/auto_failed_sha" "$FINLIT_HOME/state/auto_failed_list" "$FINLIT_HOME/state/ci_reds"
commit k0; at HEAD green; check; K0="$(rev HEAD)"; ok "(set-up) a green commit is deployed" "$K0" "$(cat "$D")"
K=(); for i in $(seq 1 49); do commit "k$i"; K[$i]="$(rev HEAD)"; done
for i in $(seq 1 24); do at "${K[$i]}" red; done; at "${K[25]}" green
deployed_at=""; most=0; wrong=no
for n in 1 2 3; do
  check; [ "$(asks)" -le "$most" ] || most="$(asks)"
  d="$(cat "$D")"; for i in $(seq 1 24); do [ "$d" = "${K[$i]}" ] && wrong=yes; done
  [ -z "$deployed_at" ] && [ "$d" = "${K[25]}" ] && deployed_at=$n
done
ok "24 old reds with every run finished below the only green commit (25th of 49): it is deployed by the third check" "3" "${deployed_at:-never}"
ok "...never more than CI_ASK_MAX (12) asks in a check" "yes" "$([ "$most" -le 12 ] && echo yes || echo no)"
ok "...and never a red commit" "no" "$wrong"
ok "...the kept reds are the finished ones" "24" "$(grep -c "red: Platform CI failure" "$FINLIT_HOME/state/ci_reds")"
# a kept red that a re-run turns green is found with the asks left over (it is newer than the deployed one, so it is deployed). Commits still running
# are not known yet and take the budget first; here the 24 above the deployed one have all finished red, as they do once their runs end.
for i in $(seq 26 49); do at "${K[$i]}" red; done; check; check; check
ok "(set-up) the 23 finished reds below the newest are kept" "23" "$(for i in $(seq 26 48); do grep -c "^${K[$i]} " "$FINLIT_HOME/state/ci_reds"; done | paste -sd+ | bc)"
at "${K[31]}" green; check
ok "a kept red turned green by a re-run is asked again with the budget left over and deployed" "${K[31]}" "$(cat "$D")"
ok "...its kept red is gone" "0" "$(grep -c "^${K[31]} " "$FINLIT_HOME/state/ci_reds")"
# a red whose other run is still going is not final: it is never kept, so it is asked again at the next check
runs "Platform CI|completed|failure" "Security|in_progress||1"; cp "$T/ci.json" "$T/redrunning.json"; cp "$T/running.json" "$T/ci.json"
at "${K[40]}" redrunning; check
ok "a red with a run still going is not kept" "0" "$(grep -c "^${K[40]} " "$FINLIT_HOME/state/ci_reds")"

# 20. the host first (23 Dec 2026, for #899): a website deploy waits for a calm host (no active swap-in, low memory pressure, enough MemAvailable,
#     no long job running), saying why with the numbers; past HANDOVER_WAIT_MIN it is deferred, never failed, and takes no slot; force skips it.
printf 'REPO_URL=%s\nREPO_BRANCH=main\nREPO_SUBDIR=sub\n' "$ORIGIN" > "$FINLIT_HOME/auto-deploy.conf"
runs "Platform CI|completed|success" "Security|completed|success"; rm -f "$T"/ci-*.json "$FINLIT_HOME/state/ci_verdicts" "$FINLIT_HOME/state/ci_reds"
L="$FINLIT_HOME/logs/auto-deploy.log"; lines() { wc -l < "$L"; }; since() { tail -n +"$(( $1 + 1 ))" "$L"; }
commit g1; reset; n=$(lines); FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "a calm host: deployed at once" "backup deploy" "$(calls)"
ok "...saying what it read" "1" "$(since "$n" | grep -c 'the host is calm for the handover: swap-in 0/s (under 500), memory pressure full avg60 0.10% (under 3), MemAvailable 878 MB (at least 400), long jobs running: none')"
printf '900\n120\n' > "$T/sw"; SW="x=\$(head -n 1 $T/sw); if [ -n \"\$x\" ]; then echo \$x; sed -i 1d $T/sw; else echo 0; fi"
commit g2; reset; n=$(lines); HOST_SWAPIN_CMD="$SW" FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "swapping actively, then calm: it waits, then deploys" "backup deploy" "$(calls)"
ok "...and says why it waited, with the numbers" "1" "$(since "$n" | grep -c 'waiting for a calm host before deploying .*: swapping actively (swap-in 900/s (under 500)')"
commit g3; G3="$(git -C "$W" rev-parse HEAD)"; reset; n=$(lines); slot0="$(cat "$FINLIT_HOME/state/last_deploy_at")"; sleep 1
HOST_SWAPIN_CMD="echo 2154" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" >/dev/null 2>&1; rc=$?
ok "busy past the wait: deferred (no backup, no deploy), exit 0" "0 " "$rc $(calls)"
ok "...said in the log, with the reason" "1" "$(since "$n" | grep -c "deferred: $G3 is not deployed now (the host stayed busy for 0 minutes: swapping actively")"
ok "...no deploy slot taken, not counted as failed" "$slot0 0" "$(cat "$FINLIT_HOME/state/last_deploy_at") $(grep -cx "$G3" "$FINLIT_HOME/state/auto_failed_list" 2>/dev/null || echo 0)"
reset; FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "...and the next calm check deploys it" "backup deploy $G3" "$(calls) $(cat "$FINLIT_HOME/state/auto_deployed_sha")"
commit g4; reset; n=$(lines); LONG_RUNNING_CMD="echo ingest" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "a long job running: deferred, saying which" "1 " "$(since "$n" | grep -c 'a long job is running; swap-in 0/s .*long jobs running: ingest') $(calls)"
printf 'full avg10=9.00 avg60=7.10 avg300=1.00 total=9\n' > "$T/psi_busy"; reset; n=$(lines); HOST_PSI="$T/psi_busy" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "memory pressure full avg60 7.1%: deferred" "1 " "$(since "$n" | grep -c 'stayed busy for 0 minutes: memory pressure;') $(calls)"
printf 'MemAvailable: 204800 kB\n' > "$T/meminfo_low"; reset; n=$(lines); HOST_MEMINFO="$T/meminfo_low" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "200 MB available: deferred" "1 " "$(since "$n" | grep -c 'too little memory available; .*MemAvailable 200 MB') $(calls)"
echo jobcodeY > "$FINLIT_HOME/state/jobs_pending"; reset; HOST_SWAPIN_CMD="echo 2154" HANDOVER_WAIT_MIN=0 FAKE_JOBS=moved bash "$A" >/dev/null 2>&1
ok "a waiting jobs move is asked first, also when the deploy is deferred" "jobs" "$(calls)"
reset; n=$(lines); HOST_SWAPIN_CMD="echo 2154" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" force >/dev/null 2>&1
ok "force: deployed without waiting, and said so" "1 backup deploy" "$(since "$n" | grep -c 'force: deploying without waiting for a calm host') $(calls | sed 's/ jobs$//')"
commit g5; reset; LONG_RUNNING_CMD="exit 1" FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "the database cannot be asked about long jobs: decided on the host's memory alone" "backup deploy" "$(calls)"
commit g6; reset; HOST_SWAPIN_CMD="echo 2154" HANDOVER_GATE=off FAKE_MODE=ok bash "$A" >/dev/null 2>&1
ok "HANDOVER_GATE=off: no wait" "backup deploy" "$(calls)"
# 21. room for a handover without a gap (24 Dec 2026, #720): under 400 MB the deploy is put off instead of starting and restarting the website in
#     place; 250 is enough in the quiet window (21:30 to 23:00 IST) and once versions have waited 24 hours for room alone.
ram() { printf 'MemAvailable: %s kB\n' "$(( $1 * 1024 ))" > "$T/meminfo_r"; }; RS="$FINLIT_HOME/state/room_since"
gate() { HOST_MEMINFO="$T/meminfo_r" HANDOVER_WAIT_MIN=0 FAKE_MODE=ok bash "$A" "$@" >/dev/null 2>&1; }
rm -f "$RS"; commit h1; ram 397; reset; n=$(lines); gate
ok "397 MB in the afternoon: put off, nothing started" "1 " "$(since "$n" | grep -c 'deferred: .*too little memory available; .*MemAvailable 397 MB (at least 400)') $(calls)"
ok "...and the wait for room is noted" "yes" "$([ -s "$RS" ] && echo yes)"
t1=$(cat "$RS"); sleep 1; gate; ok "...once, not anew at every check" "$t1" "$(cat "$RS")"
ram 400; reset; gate; ok "400 MB: deployed" "backup deploy" "$(calls)"
ok "...and the wait is over" "no" "$([ -e "$RS" ] && echo yes || echo no)"
commit h2; ram 256; reset; HANDOVER_NOW_HM=2129 gate; ok "256 MB at 21:29 IST: put off" "" "$(calls)"
reset; HANDOVER_NOW_HM=2130 gate; ok "256 MB at 21:30 IST, the quiet window: deployed" "backup deploy" "$(calls)"
commit h3; reset; HANDOVER_NOW_HM=2300 gate; ok "256 MB at 23:00 IST: put off" "" "$(calls)"
reset; HANDOVER_NOW_HM=0830 gate; ok "...and at 08:30 IST (a leading zero is no octal number)" "" "$(calls)"
echo $(( $(date +%s) - 86000 )) > "$RS"; reset; gate; ok "after 23.9 hours of waiting: still put off" "" "$(calls)"
echo $(( $(date +%s) - 86500 )) > "$RS"; reset; gate; ok "after 24 hours of waiting: 256 MB is enough" "backup deploy" "$(calls)"
commit h4; ram 249; echo $(( $(date +%s) - 86500 )) > "$RS"; reset; HANDOVER_NOW_HM=2200 gate; ok "249 MB: put off at any time" "" "$(calls)"
rm -f "$RS"; reset; LONG_RUNNING_CMD="echo ingest" gate; ok "a long job running too: put off, but the 24 hours do not start" "no" "$([ -e "$RS" ] && echo yes || echo no)"
echo junk > "$RS"; ram 256; reset; gate; ok "an unreadable note of the wait counts as none" "" "$(calls)"
reset; HANDOVER_ROOM_MB=250 gate; ok "HANDOVER_ROOM_MB=250: the gate as before" "backup deploy" "$(calls)"
commit h5; ram 256; reset; HANDOVER_QUIET=junk HANDOVER_NOW_HM=1600 gate; ok "an unreadable quiet window reads as 2130-2300" "" "$(calls)"
reset; gate force; ok "force: deployed whatever is free" "backup deploy" "$(calls | sed 's/ jobs$//')"
exit $fail
