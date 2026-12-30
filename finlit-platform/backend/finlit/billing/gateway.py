"""The few Razorpay calls FinLit makes, and its two signatures. Nothing here ever sees a card number: the browser gives those to Razorpay directly.

Docs read on 31 Dec 2026: razorpay.com/docs/api/orders/create, /api/refunds/create-normal, /payments/payments/capture-settings/api, /webhooks/validate-test."""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any, Dict, Iterable, List, Optional

import httpx

from .conf import Conf

log = logging.getLogger("finlit.billing")
BASE = "https://api.razorpay.com/v1"
TIMEOUT_S = 12.0


class GatewayError(Exception):
    """`sure`: the gateway answered and said no. Not sure: no answer came, so the call may or may not have been carried out."""
    def __init__(self, why: str, sure: bool):
        super().__init__(why)
        self.why, self.sure = why, sure


def _hex(key: str, msg: bytes) -> str:
    return hmac.new(key.encode(), msg, hashlib.sha256).hexdigest()


def payment_signature_ok(c: Conf, order_id: str, payment_id: str, got: str) -> bool:
    return hmac.compare_digest(_hex(c.key_secret, f"{order_id}|{payment_id}".encode()).encode(), (got or "").encode())


def hook_signature_ok(secrets: Iterable[str], raw: bytes, got: str) -> bool:
    return bool(got) and any(hmac.compare_digest(_hex(s, raw).encode(), got.encode()) for s in secrets)


class Gateway:
    def __init__(self, c: Conf):
        self.c = c

    async def _call(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_S, auth=(self.c.key_id, self.c.key_secret)) as http:
                r = await http.request(method, BASE + path, json=body)
        except httpx.HTTPError as e:
            log.warning("gateway %s %s: %s", method, path.split("/")[1], type(e).__name__)
            raise GatewayError("The payment service did not answer.", sure=False) from None
        try:
            data = r.json()
        except ValueError:
            data = None
        if r.status_code >= 500 or not isinstance(data, dict):
            log.warning("gateway %s %s: HTTP %s", method, path.split("/")[1], r.status_code)
            raise GatewayError("The payment service had a problem.", sure=False)
        if r.status_code >= 300:
            err = data.get("error") if isinstance(data.get("error"), dict) else {}
            log.warning("gateway %s %s: HTTP %s %s", method, path.split("/")[1], r.status_code, str(err.get("code"))[:60])  # type: ignore[union-attr]
            raise GatewayError(str(err.get("description") or "The payment service refused this.")[:300], sure=True)  # type: ignore[union-attr]
        return data

    async def create_order(self, ref: str, amount_paise: int, plan: str) -> str:
        """The gateway's order for this amount; a payment on it is captured by the gateway by itself. No member detail goes in the notes."""
        d = await self._call("POST", "/orders", {
            "amount": amount_paise, "currency": "INR", "receipt": ref, "notes": {"ref": ref, "plan": plan},
            "payment": {"capture": "automatic", "capture_options": {"automatic_expiry_period": 12, "manual_expiry_period": 7200, "refund_speed": "normal"}}})
        if not str(d.get("id", "")).startswith("order_") or d.get("amount") != amount_paise:
            raise GatewayError("The payment service gave an answer FinLit cannot use.", sure=False)
        return d["id"]

    async def payment(self, payment_id: str) -> Dict[str, Any]:
        return await self._call("GET", f"/payments/{payment_id}")

    async def order_payments(self, order_id: str) -> List[Dict[str, Any]]:
        return [p for p in (await self._call("GET", f"/orders/{order_id}/payments")).get("items") or [] if isinstance(p, dict)]

    async def refund(self, payment_id: str, amount_paise: int, receipt: str) -> Dict[str, Any]:
        """`receipt` is the same on a second try, and the gateway refuses a receipt it has seen, so one refund is never made twice."""
        return await self._call("POST", f"/payments/{payment_id}/refund", {"amount": amount_paise, "speed": "normal", "receipt": receipt})

    async def refunds(self, payment_id: str) -> List[Dict[str, Any]]:
        return [r for r in (await self._call("GET", f"/payments/{payment_id}/refunds")).get("items") or [] if isinstance(r, dict)]
