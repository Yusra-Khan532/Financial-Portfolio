#!/usr/bin/env bash
# The copy of a backup in another region (deploy/aws/backup-region.sh and s3_put.py), checked against a small stand-in for S3 on this machine that works
# out the checksum of what it receives, keeps versions and refuses everything but adding an object. No docker, no AWS.
# Run: bash deploy/aws/test-backup-region.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T="$(mktemp -d)"; fail=0
ok() { if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1: expected [$3], got [$2]"; fail=1; fi; }
mkdir -p "$T/local" "$T/state" "$T/bucket"
cat > "$T/s3.py" <<'PY'
import base64, hashlib, http.server, os, sys
root, mode = sys.argv[1], sys.argv[1] + "/mode"
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def say(self, code, body=b"", **h):
        self.send_response(code)
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def refuse(self):
        open(root + "/refused", "a").write(self.command + "\n"); self.say(403, b"<Error><Code>AccessDenied</Code></Error>")
    do_GET = do_HEAD = do_DELETE = do_POST = refuse
    def do_PUT(self):
        how = open(mode).read().strip() if os.path.exists(mode) else ""
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if how == "denied": return self.say(403, b"<Error><Code>AccessDenied</Code></Error>")
        if how == "cut": self.close_connection = True; return self.connection.close()
        if how.startswith("other"):      # another provider: it knows only what S3-compatible services have in common, and refuses AWS's newer headers
            extra = [h for h in self.headers if h.lower().startswith("x-amz-") and h.lower() not in ("x-amz-date", "x-amz-content-sha256")] + [h for h in self.headers if h.lower() == "if-none-match"]
            if extra: return self.say(501, b"<Error><Code>NotImplemented</Code></Error>")
            if base64.b64encode(hashlib.md5(body).digest()).decode() != self.headers["Content-MD5"]: return self.say(400, b"<Error><Code>BadDigest</Code></Error>")
            open(root + "/bucket/" + self.path.split("/", 2)[2].replace("/", "__"), "wb").write(body)
            return self.say(200, b"", ETag='"%s"' % ("0" * 32 if how == "other-differs" else hashlib.md5(body).hexdigest()))
        got = base64.b64encode(hashlib.sha256(body).digest()).decode()
        a = self.headers["Authorization"]
        if "host;if-none-match;x-amz-checksum-sha256;x-amz-content-sha256;x-amz-date" not in a or "/ap-south-1/s3/aws4_request" not in a: return self.say(403, b"<Error><Code>SignatureDoesNotMatch</Code></Error>")
        if got != self.headers["x-amz-checksum-sha256"]: return self.say(400, b"<Error><Code>BadDigest</Code></Error>")
        f = root + "/bucket/" + self.path.split("/", 2)[2].replace("/", "__")
        if self.headers["If-None-Match"] == "*" and os.path.exists(f): return self.say(412, b"<Error><Code>PreconditionFailed</Code></Error>")
        open(f, "wb").write(body); open(root + "/class", "w").write(self.headers["x-amz-storage-class"] + " " + self.headers["x-amz-server-side-encryption"])
        self.say(200, b"", x_amz_checksum_sha256="AAAA" if how == "wrong-answer" else got, x_amz_version_id="v1")
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); open(root + "/port", "w").write(str(s.server_port)); s.serve_forever()
PY
python3 "$T/s3.py" "$T" & SRV=$!; trap 'kill $SRV 2>/dev/null; rm -rf "$T"' EXIT
for _ in $(seq 50); do [ -s "$T/port" ] && break; sleep 0.1; done
run() { env REGION_TEST=1 FINLIT_HOME="$T" ENV_FILE="$T/env" REGION_LOCAL_DIR="$T/local" S3_PUT_TEST_URL="http://127.0.0.1:$(cat "$T/port")" REGION_NOW="2026-12-22 21:00:00 UTC" "$@" bash "$HERE/backup-region.sh" copy >> "$T/log" 2>&1; }
there() { ls -1 "$T/bucket" | tr '\n' ' ' | sed 's/ $//'; }
for n in 2026-12-21_203001 2026-12-22_111500 2026-12-22_203002; do head -c 700000 /dev/urandom > "$T/local/finlit-$n.dump"; done
: > "$T/local/.tmp-2026-12-22_210000.dump"                                 # a dump still being written
before="$(cd "$T/local" && sha256sum finlit-*)"

# 1. not set up, or only half: nothing happens
: > "$T/env"; run; ok "without settings nothing happens" "$? $(there)" "0 "
printf 'BACKUP_S3_BUCKET=example-bucket\nBACKUP_S3_REGION=ap-south-1\n' > "$T/env"; run; ok "without the key nothing happens" "$? $(there)" "0 "
SECRET_TEXT="example-secret-never-printed"
printf 'BACKUP_S3_KEY_ID="EXAMPLEKEYID"\nBACKUP_S3_SECRET=%s\n' "$SECRET_TEXT" >> "$T/env"
# 2. wrong settings are refused before anything is sent
run BACKUP_S3_REGION=ap-southeast-2; ok "the server's own region is refused" "$? $(there)" "1 "
run BACKUP_S3_BUCKET='x;rm -rf /'; ok "a bucket name with shell characters is refused" "$? $(there)" "1 "
# 3. S3 cannot take it: nothing is noted, so it is tried again
for how in denied cut wrong-answer; do echo $how > "$T/mode"; run; ok "S3 $how: an error, and nothing is noted as sent" "$? $(cat "$T/state/region-sent" 2>/dev/null | wc -l | tr -d ' ')" "1 0"; done
ok "the console is told that it did not arrive" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["ok"])' "$T/local/region-copy.json")" "False"
rm -f "$T/mode" "$T/bucket"/*
# 4. the nightly dump goes, once, whole
run; ok "the newest nightly dump is sent, not a deploy's and not one still being written" "$? $(there)" "0 db__finlit-2026-12-22_203002.dump"
ok "byte for byte" "$(sha256sum < "$T/bucket/db__finlit-2026-12-22_203002.dump")" "$(sha256sum < "$T/local/finlit-2026-12-22_203002.dump")"
ok "in the cheaper class, encrypted at rest" "$(cat "$T/class")" "STANDARD_IA AES256"
ok "the console is told that it arrived" "$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["ok"], d["dump"], d["region"])' "$T/local/region-copy.json")" "True finlit-2026-12-22_203002.dump ap-south-1"
n="$(grep -c sending "$T/log")"; run; ok "the next hour sends nothing again" "$? $(grep -c sending "$T/log")" "0 $n"
# 5. the answer of an upload was lost: S3 refuses a second object of that name, and it counts as there
: > "$T/state/region-sent"; run; ok "an object that is there already is never overwritten and counts as sent" "$? $(wc -l < "$T/state/region-sent" | tr -d ' ')" "0 1"
# 6. no nightly dump for 30 hours: the newest of any hour goes
rm -f "$T/local"/finlit-*_2030*; run REGION_NOW="2026-12-24 09:00:00 UTC"; ok "without a fresh nightly dump the newest one goes" "$? $(there)" "0 db__finlit-2026-12-22_111500.dump db__finlit-2026-12-22_203002.dump"
# 7. a damaged read: the checksum here and the bytes sent differ
printf 'x%.0s' $(seq 1000) > "$T/x"; BACKUP_S3_KEY_ID=k BACKUP_S3_SECRET=s S3_PUT_TEST_URL="http://127.0.0.1:$(cat "$T/port")" python3 "$HERE/s3_put.py" --bucket example-bucket --region ap-south-1 --key db/bad --size 1000 --sha256 "$(printf y | sha256sum | cut -d' ' -f1)" < "$T/x" > "$T/bad"; rc=$?
ok "bytes that differ from the checksum are refused by S3" "$rc $(cat "$T/bad") $(there | grep -c bad)" "1 S3 answered 400 BadDigest 0"
# 8. another provider (BACKUP_S3_ENDPOINT): only the headers such services share, its checksum compared, its address never whole in the log or the console
rm -f "$T/bucket"/* "$T/state/region-sent"; OTHER="BACKUP_S3_ENDPOINT=http://127.0.0.1:$(cat "$T/port")"
echo other-differs > "$T/mode"; run S3_PUT_TEST_URL= "$OTHER" BACKUP_S3_REGION=auto; ok "another provider's checksum differs: an error, not noted as sent" "$? $(wc -l < "$T/state/region-sent" | tr -d ' ') $(tail -n 1 "$T/log" | grep -c "the provider's checksum differs")" "1 0 1"
echo other > "$T/mode"; run S3_PUT_TEST_URL= "$OTHER" BACKUP_S3_REGION=auto; ok "another provider: the dump is there, byte for byte" "$? $(sha256sum < "$T/bucket/db__finlit-2026-12-22_111500.dump")" "0 $(sha256sum < "$T/local/finlit-2026-12-22_111500.dump")"
ok "...its checksum confirmed" "$(grep -c 'checksum (MD5) confirmed by the provider' "$T/state/region-sent")" "1"
run BACKUP_S3_ENDPOINT='http://s3.example.com'; ok "an address without https is refused" "$?" "1"
run BACKUP_S3_ENDPOINT='https://x.com/$(id)'; ok "an address with anything more is refused" "$?" "1"
st="$(env REGION_TEST=1 FINLIT_HOME="$T" ENV_FILE="$T/env" REGION_LOCAL_DIR="$T/local" BACKUP_S3_ENDPOINT=https://account123.storage.example.com BACKUP_S3_REGION=auto bash "$HERE/backup-region.sh" status)"
ok "the place is the provider's domain, without the account" "$(grep '^place' <<< "$st") $(grep -c account123 <<< "$st") $(grep -c problem <<< "$st")" "place: example.com 0 0"
rm -f "$T/mode"
# 9. encrypted here before it is sent (BACKUP_S3_PUBKEY), with key pairs made for this test alone
if ! command -v gpg >/dev/null; then echo "FAIL gpg is not installed here"; fail=1; else
  # Each pair lives in a home of its own, as the two key holders do, and never leaves it. The first version kept both in one home and took a private half out
  # and in again; GnuPG 2.4.8 of Ubuntu 26.04 stores an imported private key wrongly in a home with a short path ("Bad secret key"), so this went red by chance.
  k() { gpg --homedir "$T/k$1" --batch --quiet --no-tty "${@:2}" 2>>"$T/gpg.log"; }
  trap 'kill $SRV 2>/dev/null; for h in one two old none; do gpgconf --homedir "$T/k$h" --kill all 2>/dev/null; done; rm -rf "$T"' EXIT
  mkdir -m 700 "$T/kone" "$T/ktwo" "$T/kold" "$T/knone"
  for h in one two; do k $h --passphrase '' --quick-gen-key "test-$h" future-default default never; k $h --armor --export "test-$h" > "$T/$h.asc"; done
  k one --armor --passphrase '' --pinentry-mode loopback --export-secret-keys test-one > "$T/private.asc"; cat "$T/one.asc" "$T/two.asc" > "$T/both.asc"; echo nothing > "$T/none.asc"
  D=finlit-2026-12-22_111500.dump; O="$T/bucket/db__$D.gpg"
  fresh() { rm -f "$T/bucket"/*; : > "$T/state/region-sent"; }
  opens() { k "$1" -d "$O" | sha256sum | cut -d' ' -f1; }   # with the private half of this home alone
  want="$(sha256sum < "$T/local/$D" | cut -d' ' -f1)"
  fresh; run BACKUP_S3_PUBKEY="$T/one.asc,$T/two.asc"; ok "with two keys: only the encrypted file is there" "$? $(there)" "0 db__$D.gpg"
  ok "it is not the dump, and it is kept for two keys" "$(cmp -s "$O" "$T/local/$D" && echo same || echo other) $(k none --list-packets "$O" | grep -c '^:pubkey enc packet')" "other 2"
  ok "it opens again with the first private half alone, byte for byte" "$(opens one)" "$want"
  ok "...and with the second one alone" "$(opens two)" "$want"
  ok "without a private half it does not open" "$(k none -d "$O" | wc -c | tr -d ' ')" "0"
  ok "the note holds the dump's own checksum and the encrypted file's" "$(cut -d' ' -f3 "$T/state/region-sent") $(grep -c "SHA-256 $(sha256sum < "$O" | cut -d' ' -f1)" "$T/state/region-sent")" "$want 1"
  ok "the temporary file is gone" "$(ls "$T/state" | grep -c 'tmp.gpg')" "0"
  ok "the console is told that it is encrypted" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["encrypted"])' "$T/local/region-copy.json")" "True"
  : > "$T/state/region-sent"; run BACKUP_S3_PUBKEY="$T/one.asc"; ok "a lost answer: counted as there, without a checksum that is not its own" "$? $(grep -c 'encrypted by an earlier run' "$T/state/region-sent") $(grep -c 'SHA-256 [0-9a-f]' "$T/state/region-sent")" "0 1 0"
  # encrypted or not at all
  no() { fresh; run "${@:3}"; ok "not sent: $1" "$? [$(there)] $(wc -l < "$T/state/region-sent" | tr -d ' ') $(tail -n 1 "$T/log" | grep -c "NOT sent: .*$2") $(ls "$T/state" | grep -c 'tmp.gpg')" "1 [] 0 1 0"; }
  no "the key file is missing" "cannot be read" BACKUP_S3_PUBKEY="$T/gone.asc"
  no "one of two is missing" "cannot be read" BACKUP_S3_PUBKEY="$T/one.asc,$T/gone.asc"
  no "a file without a key" "holds no key" BACKUP_S3_PUBKEY="$T/none.asc"
  no "a private key was put there" "PRIVATE" BACKUP_S3_PUBKEY="$T/private.asc"
  no "two keys in one file" "exactly one" BACKUP_S3_PUBKEY="$T/both.asc"
  no "a setting that names nothing" "key file" BACKUP_S3_PUBKEY=","
  no "three keys" "one or two" BACKUP_S3_PUBKEY="$T/one.asc,$T/two.asc,$T/one.asc"
  no "no room on the disk" "the disk would reach 91 percent" BACKUP_S3_PUBKEY="$T/one.asc" REGION_DF="10000 8600"
  mkdir -p "$T/fake"; printf '#!/bin/sh\ncase "$*" in *--encrypt*) cat > /dev/null; exit 2 ;; esac\nexec %s "$@"\n' "$(command -v gpg)" > "$T/fake/gpg"; chmod +x "$T/fake/gpg"
  no "the encryption itself fails" "could not be encrypted" BACKUP_S3_PUBKEY="$T/one.asc" PATH="$T/fake:$PATH"
  mkdir -p "$T/cut"; printf '#!/bin/sh\n[ "$#" = 1 ] && case "$1" in *.dump) head -c 1000 "$1"; exit 0 ;; esac\nexec %s "$@"\n' "$(command -v cat)" > "$T/cut/cat"; chmod +x "$T/cut/cat"
  mkdir -p "$T/short"; printf '#!/bin/sh\ncase "$*" in *--encrypt*) cat > /dev/null; for a; do [ "$p" = --output ] && echo short > "$a"; p="$a"; done; exit 0 ;; esac\nexec %s "$@"\n' "$(command -v gpg)" > "$T/short/gpg"; chmod +x "$T/short/gpg"
  no "gpg says all is well but the file is too small" "smaller than the dump" BACKUP_S3_PUBKEY="$T/one.asc" PATH="$T/short:$PATH"
  no "the dump was read only in part" "could not be encrypted" BACKUP_S3_PUBKEY="$T/one.asc" PATH="$T/cut:$PATH"
  k old --passphrase '' --quick-gen-key test-old future-default default seconds=1; k old --armor --export test-old > "$T/old.asc"; sleep 2
  no "the key has expired" "expired" BACKUP_S3_PUBKEY="$T/old.asc"
  : > "$T/state/region-upload.tmp.gpg"; : > "$T/state/other.gpg"; fresh; run BACKUP_S3_PUBKEY="$T/one.asc"; ok "only its own temporary file is removed" "$? $(ls "$T/state" | grep 'gpg$' | tr '\n' ' ')" "0 other.gpg region-gpg "
  echo other > "$T/mode"; fresh; run S3_PUT_TEST_URL= "$OTHER" BACKUP_S3_REGION=auto BACKUP_S3_PUBKEY="$T/one.asc"; ok "another provider takes the encrypted file too" "$? $(there) $(opens one)" "0 db__$D.gpg $want"; rm -f "$T/mode"
fi
# 10. never
ok "it never asks S3 to list, read or delete" "$([ -e "$T/refused" ] && cat "$T/refused")" ""
ok "it never changes or removes a dump here" "$(cd "$T/local" && sha256sum finlit-2026-12-22_111500.dump)" "$(printf '%s\n' "$before" | grep 111500)"
ok "the secret is never printed or kept" "$(grep -rlF "$SECRET_TEXT" "$T/log" "$T/state" "$T/local" 2>/dev/null | wc -l | tr -d ' ')" "0"
ok "no command in either file can delete there" "$(grep -cE 'DELETE|delete-object|"POST"' "$HERE/s3_put.py" "$HERE/backup-region.sh" | cut -d: -f2 | paste -sd+ | bc)" "0"
[ "$fail" = 0 ] || { echo "--- log"; cat "$T/log"; echo "--- gpg $(gpg --version 2>/dev/null | sed -n "1s/.* //p")"; tail -n 40 "$T/gpg.log" 2>/dev/null; }
exit $fail
