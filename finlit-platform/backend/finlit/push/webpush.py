"""Web push for the installable app (task #854, FinLit AI plan D15), on the `cryptography` library already in the image: no new dependency.

  * encrypt()   the message for one browser, RFC 8291 "Message Encryption for Web Push" with RFC 8188's aes128gcm content coding: a fresh P-256
                key and salt per message, the browser's own key (p256dh) and secret (auth); tested against the RFC's worked example (Appendix A).
  * vapid()     the server's identity, RFC 8292 (VAPID): an ES256-signed token for the push service's origin, valid for 12 hours.
  * endpoint_ok() only the browsers' push services (Google, Mozilla, Apple, Microsoft), https, default port: the server posts to the address a
                browser gives it, so no other address is ever accepted (no request to an arbitrary host).
  * send()      one message to one browser: 201 sent, 404 or 410 the browser has dropped it (the subscription is marked gone), others a failure.

The keys are the team's, in the server's /opt/finlit/.env.aws (never in the repository): VAPID_PRIVATE_KEY (the private number as 32 bytes,
base64url) and optionally VAPID_SUBJECT (a contact address for the push services; FinLit's site address when it is not set). The public key is
worked out from the private one. Without the private key web push is "not switched on yet" everywhere and nothing is sent. To make a pair:
    python -m finlit.push.webpush keys        (prints the line to add to .env.aws; run it on the server, keep the output private)
"""
from __future__ import annotations

import base64
import json
import os
import struct
import sys
import time
from typing import Any, Dict, Mapping, Optional, Tuple
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RECORD_SIZE = 4096                   # one record: every message FinLit sends is far below it
TTL_S = 12 * 3600                    # a push service keeps an undelivered message this long (a phone that is off gets it when it wakes)
TOKEN_S = 12 * 3600                  # a VAPID token's life (RFC 8292 allows up to 24 hours)
MAX_PAYLOAD = 3000                   # bytes of JSON: the push services take about 4 KB once encrypted
# The push services of the browsers that support web push. A browser's subscription address is on one of these hosts (or a subdomain).
PUSH_HOSTS = ("fcm.googleapis.com", "push.services.mozilla.com", "push.apple.com", "notify.windows.com")
DEFAULT_SUBJECT = "https://finlitventures.com"


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    t = (text or "").strip()
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def _hkdf(salt: bytes, ikm: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(ikm)


def _raw_public(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def private_from(raw: bytes) -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(raw, "big"), ec.SECP256R1())


# ------------------------------------------------------------------------------------------------ RFC 8291: the message
def encrypt(plaintext: bytes, ua_public: bytes, auth_secret: bytes, *, as_private: Optional[ec.EllipticCurvePrivateKey] = None,
            salt: Optional[bytes] = None) -> bytes:
    """The aes128gcm body for one browser. as_private and salt are fresh for every message; they are parameters only for the RFC's example."""
    if len(ua_public) != 65 or ua_public[0] != 4:
        raise ValueError("the browser's key is not an uncompressed P-256 point")
    if len(auth_secret) != 16:
        raise ValueError("the browser's auth secret is not 16 bytes")
    as_private = as_private or ec.generate_private_key(ec.SECP256R1())
    salt = salt or os.urandom(16)
    as_public = _raw_public(as_private.public_key())
    shared = as_private.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    body = AESGCM(cek).encrypt(nonce, plaintext + b"\x02", None)        # \x02: the last (and only) record, no padding
    return salt + struct.pack(">I", RECORD_SIZE) + bytes([len(as_public)]) + as_public + body


def decrypt(body: bytes, ua_private: ec.EllipticCurvePrivateKey, auth_secret: bytes) -> bytes:
    """The browser's side (tests only): the plaintext of an aes128gcm body."""
    salt, idlen = body[:16], body[20]
    as_public, ct = body[21:21 + idlen], body[21 + idlen:]
    ua_public = _raw_public(ua_private.public_key())
    shared = ua_private.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
    ikm = _hkdf(auth_secret, shared, b"WebPush: info\x00" + ua_public + as_public, 32)
    cek = _hkdf(salt, ikm, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _hkdf(salt, ikm, b"Content-Encoding: nonce\x00", 12)
    out = AESGCM(cek).decrypt(nonce, ct, None)
    return out[: out.rindex(b"\x02")]


# ------------------------------------------------------------------------------------------------ RFC 8292: the server's identity
def keys(env: Optional[Mapping[str, str]] = None) -> Optional[Tuple[ec.EllipticCurvePrivateKey, str, str]]:
    """(private key, public key as base64url, subject) from the server's env, or None when web push is not switched on (no key, or a bad one)."""
    env = os.environ if env is None else env
    raw = (env.get("VAPID_PRIVATE_KEY") or "").strip()
    if not raw:
        return None
    try:
        key = private_from(unb64u(raw))
    except Exception:
        return None
    subject = (env.get("VAPID_SUBJECT") or "").strip() or DEFAULT_SUBJECT
    return key, b64u(_raw_public(key.public_key())), subject


def vapid(endpoint: str, key: ec.EllipticCurvePrivateKey, public_b64: str, subject: str, now: Optional[float] = None) -> str:
    """The Authorization header for one push service: "vapid t=<ES256 token for its origin>, k=<our public key>"."""
    u = urlsplit(endpoint)
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64u(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int((now or time.time()) + TOKEN_S), "sub": subject},
                             separators=(",", ":")).encode())
    r, s = decode_dss_signature(key.sign(f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={head}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={public_b64}"


def endpoint_ok(endpoint: str) -> bool:
    """A browser's push address on one of the browsers' push services, https, no port, no credentials. Pure: tested."""
    try:
        u = urlsplit(endpoint or "")
    except ValueError:
        return False
    host = (u.hostname or "").lower()
    if u.scheme != "https" or u.port not in (None, 443) or u.username or u.password or not host or len(endpoint) > 1000:
        return False
    return any(host == h or host.endswith("." + h) for h in PUSH_HOSTS)


def payload(title: str, body: str, link: str, tag: str) -> bytes:
    """What the service worker shows: title, body, the page to open (this site's path only) and a tag (the same notice replaces, never doubles)."""
    path = link if isinstance(link, str) and link.startswith("/") and not link.startswith("//") else "/"
    data = {"title": title[:120], "body": body[:400], "url": path[:500], "tag": tag[:64]}
    raw = json.dumps(data, ensure_ascii=False).encode()
    while len(raw) > MAX_PAYLOAD and data["body"]:
        data["body"] = data["body"][: max(0, len(data["body"]) - 200)]
        raw = json.dumps(data, ensure_ascii=False).encode()
    return raw


async def send(http: Any, sub: Mapping[str, Any], message: bytes, vkeys: Tuple[ec.EllipticCurvePrivateKey, str, str],
               urgency: str = "normal") -> Tuple[int, str]:
    """One message to one browser: (HTTP status, short detail). 201 sent; 404 or 410 gone; 0 not sent (bad address or a network fault)."""
    endpoint = sub["endpoint"]
    if not endpoint_ok(endpoint):
        return 0, "not a browser push service"
    try:
        body = encrypt(message, unb64u(sub["p256dh"]), unb64u(sub["auth"]))
    except Exception as e:
        return 0, f"the browser's keys are not usable ({type(e).__name__})"
    key, pub, subject = vkeys
    headers = {"TTL": str(TTL_S), "Urgency": urgency, "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream",
               "Authorization": vapid(endpoint, key, pub, subject)}
    try:
        r = await http.post(endpoint, content=body, headers=headers, timeout=10.0)
    except Exception as e:
        return 0, f"network fault ({type(e).__name__})"
    return r.status_code, ("sent" if r.status_code in (200, 201, 202) else (r.text or "")[:160])


def main(argv: list) -> int:
    if argv[1:2] == ["keys"]:
        key = ec.generate_private_key(ec.SECP256R1())
        raw = key.private_numbers().private_value.to_bytes(32, "big")
        print(f"VAPID_PRIVATE_KEY={b64u(raw)}")
        print(f"# public key (worked out by the server, shown here only to check): {b64u(_raw_public(key.public_key()))}")
        return 0
    print("usage: python -m finlit.push.webpush keys")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
