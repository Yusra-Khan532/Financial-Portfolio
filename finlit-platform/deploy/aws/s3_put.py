#!/usr/bin/env python3
"""One file from standard input to an S3 bucket, checked (launch step L1, task #667; used by backup-region.sh). Standard library only: it runs on the
server itself, which has no AWS tools. It can add an object and nothing else: no list, no read, no delete, and never over an object that is there.

    ... | BACKUP_S3_KEY_ID=... BACKUP_S3_SECRET=... python3 s3_put.py --bucket B --region R --key K --size N --sha256 HEX [--class STANDARD_IA] [--mbps 10]

The SHA-256 goes along twice: signed into the request, and as x-amz-checksum-sha256, which makes S3 work the checksum out from what it received and
refuse the object when it differs. S3's own figure comes back in the answer and is compared here once more. So the key needs s3:PutObject alone.

Another provider with an S3-compatible address (BACKUP_S3_ENDPOINT, e.g. Cloudflare R2 or Backblaze B2) gets only what such services have in common, because
AWS's newer headers are refused or not documented there: the SHA-256 stays signed into the request, Content-MD5 makes the service refuse a damaged copy, and
the MD5 it gives back (its ETag) is compared here. "Only if no such object is there" is asked where it is documented (AWS, R2).
Exit 0: stored and the checksum S3 gives is ours. 3: an object of that name is there already (nothing sent over it). 1: anything else, said in one line
without the key. A single PUT carries at most 5 GB (S3's limit)."""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import http.client
import os
import re
import sys
import time
from datetime import datetime, timezone
from typing import Dict, Iterator, Optional, Tuple
from urllib.parse import quote, urlsplit

MAX_BYTES = 5 * 1024 ** 3
CHUNK = 256 * 1024


def sign(method: str, host: str, path: str, region: str, headers: Dict[str, str], payload_hash: str, key_id: str, secret: str, at: datetime) -> str:
    """The Authorization header of AWS Signature Version 4 for S3; every header given is signed."""
    day, stamp = at.strftime("%Y%m%d"), at.strftime("%Y%m%dT%H%M%SZ")
    h = {k.lower(): " ".join(str(v).split()) for k, v in {**headers, "host": host}.items()}
    names = ";".join(sorted(h))
    canonical = "\n".join([method, path, "", "".join(f"{k}:{h[k]}\n" for k in sorted(h)), names, payload_hash])
    scope = f"{day}/{region}/s3/aws4_request"
    text = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = b"AWS4" + secret.encode()
    for part in (day, region, "s3", "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return f"AWS4-HMAC-SHA256 Credential={key_id}/{scope},SignedHeaders={names},Signature={hmac.new(k, text.encode(), hashlib.sha256).hexdigest()}"


def paced(src, size: int, mbps: float) -> Iterator[bytes]:
    """The file in small pieces, no faster than `mbps` megabytes a second, so visitors keep the line."""
    sent, t0 = 0, time.monotonic()
    while sent < size:
        b = src.read(min(CHUNK, size - sent))
        if not b:
            raise OSError(f"the dump ended early: {sent} of {size} bytes")
        sent += len(b)
        yield b
        wait = sent / (mbps * 1024 * 1024) - (time.monotonic() - t0)
        if wait > 0:
            time.sleep(wait)


def put(src, bucket: str, region: str, key: str, size: int, sha_hex: str, key_id: str, secret: str, storage: str = "STANDARD_IA", mbps: float = 10.0,
        endpoint: Optional[str] = None, at: Optional[datetime] = None, md5_hex: str = "", compat: Optional[bool] = None) -> Tuple[int, str]:
    """(exit code, one line about it). `compat`: another provider than AWS, by default whenever `endpoint` is not an AWS address."""
    if size > MAX_BYTES:
        return 1, f"the dump is {size / 1024 ** 3:.1f} GB; one upload carries at most 5 GB"
    want = base64.b64encode(bytes.fromhex(sha_hex)).decode()
    url = urlsplit(endpoint or f"https://{bucket}.s3.{region}.amazonaws.com")
    compat = (endpoint is not None and not (url.hostname or "").endswith(".amazonaws.com")) if compat is None else compat
    if compat and not re.fullmatch(r"[0-9a-f]{32}", md5_hex):
        return 1, "the MD5 of the dump is missing"
    path = ("/" + bucket if endpoint else "") + "/" + quote(key, safe="/-_.~")
    at = at or datetime.now(timezone.utc)
    headers = {"x-amz-content-sha256": sha_hex, "x-amz-date": at.strftime("%Y%m%dT%H%M%SZ")}
    if compat:
        headers["content-md5"] = base64.b64encode(bytes.fromhex(md5_hex)).decode()
    else:
        headers.update({"x-amz-checksum-sha256": want, "x-amz-sdk-checksum-algorithm": "SHA256", "x-amz-server-side-encryption": "AES256"})
    if storage:
        headers["x-amz-storage-class"] = storage
    if not compat or (url.hostname or "").endswith(".r2.cloudflarestorage.com"):
        headers["if-none-match"] = "*"
    headers["Authorization"] = sign("PUT", url.netloc, path, region, headers, sha_hex, key_id, secret, at)
    conn = (http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection)(url.netloc, timeout=120)
    try:
        try:
            conn.request("PUT", path, body=paced(src, size, mbps), headers={**headers, "Content-Length": str(size)})
        except ConnectionError:   # S3 refuses (a wrong key, a wrong bucket) before the whole dump is sent and closes the line: its answer says why
            pass
        r = conn.getresponse()
        body = r.read(4000).decode("utf-8", "replace")
    except (OSError, http.client.HTTPException) as e:
        return 1, f"the upload was cut off ({type(e).__name__})"
    finally:
        conn.close()
    code = (re.search(r"<Code>([A-Za-z0-9]{1,60})</Code>", body) or [None, ""])[1]
    if r.status == 412 or code == "ObjectLockedByBucketPolicy":   # R2's lock: a kept object is not written over
        return 3, "an object of this name is there already"
    if r.status != 200:
        return 1, f"{'the provider' if compat else 'S3'} answered {r.status} {code}".strip()
    if compat:
        etag = (r.getheader("ETag") or "").strip('"').lower()
        if etag == md5_hex:
            return 0, "stored, its checksum (MD5) confirmed by the provider"
        if re.fullmatch(r"[0-9a-f]{32}", etag):
            return 1, "the provider's checksum differs"
        return 0, "stored; sent with its checksum (MD5), the provider's answer holds none to compare"
    if r.getheader("x-amz-checksum-sha256") != want:
        return 1, "S3 did not confirm the checksum"
    return 0, f"stored, SHA-256 confirmed by S3, version {r.getheader('x-amz-version-id') or 'none (versioning is off)'}"


def main() -> int:
    a = argparse.ArgumentParser()
    for n in ("bucket", "region", "key", "sha256"):
        a.add_argument("--" + n, required=True)
    a.add_argument("--size", type=int, required=True)
    a.add_argument("--class", dest="storage", default="")
    a.add_argument("--md5", default="")
    a.add_argument("--mbps", type=float, default=10.0)
    o = a.parse_args()
    key_id, secret = os.environ.get("BACKUP_S3_KEY_ID", ""), os.environ.get("BACKUP_S3_SECRET", "")
    if not key_id or not secret or not re.fullmatch(r"[0-9a-f]{64}", o.sha256):
        print("the key or the checksum is missing")
        return 1
    test_url = os.environ.get("S3_PUT_TEST_URL")      # the tests' stand-in for AWS itself
    rc, said = put(sys.stdin.buffer, o.bucket, o.region, o.key, o.size, o.sha256, key_id, secret, o.storage, max(0.1, o.mbps),
                   test_url or os.environ.get("BACKUP_S3_ENDPOINT") or None, md5_hex=o.md5, compat=False if test_url else None)
    print(said)
    return rc


if __name__ == "__main__":
    sys.exit(main())
