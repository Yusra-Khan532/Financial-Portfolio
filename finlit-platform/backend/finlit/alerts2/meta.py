"""WhatsApp through Meta's Cloud API (WhatsApp Business Platform), for the Alerts feature: the templates, one send call, and the webhook's signature.

Keys, only on the server (docs/ALERTS-V2.md, "WhatsApp: what must be added"): META_WA_TOKEN, META_WA_PHONE_ID, META_WA_APP_SECRET, META_WA_VERIFY_TOKEN. Without
them nobody can connect a number and nothing is sent. WHATSAPP_META_FAKE=1 puts the fake sender in their place, outside production only.

Nothing here logs a number, a code or a token: a failed call gives Meta's error number only.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple

import httpx

VERSION = "v27.0"
FOOTER = "Information only. Reply STOP to end."
BUTTON = "Open in FinLit"
BODY_MAX = 1024

# the words of each template, as they are entered at Meta; finlit_code has Meta's own fixed text for codes. tests/test_alerts_v2_whatsapp_958.py checks Meta's rules
TEXT: Dict[str, str] = {
    "finlit_price_move": "Your FinLit alert: {{1}} is {{2}} {{3}} today, at {{4}}. You asked to know when it moves {{5}} or more.",
    "finlit_price_moves_many": "Your FinLit alert: {{1}} of your stocks moved {{2}} or more today. They are {{3}}. Open FinLit for the full list.",
    "finlit_ready_alert": "Your FinLit alert for {{1}}: {{2}}. The latest figure is {{3}} as of {{4}}.",
    "finlit_results_reminder": "Results reminder: {{1}} will share its {{2}} results on {{3}}. We will send you the numbers once they are out.",
    "finlit_concall_today": "Investor call today: {{1}} at {{2}}. You can join from the link in FinLit.",
    "finlit_results_out": "Results are out for {{1}}, {{2}}. Sales were {{3}}, {{4}} from last year. Profit was {{5}}, {{6}} from last year.",
    "finlit_shareholding": "Shareholding for {{1}} is in. {{2}} of your companies had a change. The main ones are {{3}}. Open FinLit for all of them.",
    "finlit_company_news": "News on {{1}}: {{2}}. It was filed with the exchange at {{3}}.",
    "finlit_corporate_action": "Date reminder for {{1}}: the ex-date for its {{2}} is {{3}}. Buyers from that day do not get it.",
    "finlit_weekly": "Your FinLit week: {{1}} big deals and {{2}} fund score changes. The main ones are {{3}}. Open FinLit for the rest.",
    "finlit_monthly": "Your FinLit digest for {{1}}: stocks {{2}}, funds {{3}}. Funds behind their category: {{4}}. Pairs of funds that overlap: {{5}}. Open FinLit for details.",
    "finlit_plan_expiring": "Your FinLit {{1}} plan ends on {{2}}. After that, alerts above the Free limit will be paused.",
    "finlit_limit": "You have used {{1}} of {{2}} WhatsApp alerts this month. When they run out, alerts stay on your FinLit dashboard until {{3}}. Nothing is lost.",
    "finlit_held": "Your FinLit alerts that waited: {{1}} in all. The main ones are {{2}}. Open FinLit for all of them.",      # not in the pack: quiet hours, a short pause
}


class Sent(NamedTuple):
    ok: bool
    id: Optional[str] = None
    error: Optional[str] = None       # "meta:131026"; "no answer" when nobody knows whether Meta took it
    unsure: bool = False


def conf() -> Dict[str, str]:
    return {"token": os.getenv("META_WA_TOKEN", "").strip(), "phone_id": os.getenv("META_WA_PHONE_ID", "").strip(), "app_secret": os.getenv("META_WA_APP_SECRET", "").strip(),
            "verify": os.getenv("META_WA_VERIFY_TOKEN", "").strip(), "version": os.getenv("META_WA_VERSION", "").strip() or VERSION}


def clean(v: Any) -> str:
    """A variable as Meta takes it: no new line, no tab, no run of spaces."""
    return " ".join(str(v).split())


def fitted(name: str, variables: Sequence[Any]) -> List[str]:
    """The variables, the longest one cut when the whole text would pass 1,024 characters."""
    out = [clean(v) or "-" for v in variables]
    over = len(body(name, out)) - BODY_MAX
    if over > 0:
        i = max(range(len(out)), key=lambda k: len(out[k]))
        out[i] = out[i][:max(1, len(out[i]) - over - 3)].rstrip(" ,") + "..."
    return out


def body(name: str, variables: Sequence[str]) -> str:
    return re.sub(r"\{\{(\d+)\}\}", lambda m: variables[int(m.group(1)) - 1], TEXT[name])


def template_json(to: str, name: str, variables: Sequence[str], button: str, mark: str) -> Dict[str, Any]:
    def words(vs: Sequence[str]) -> List[Dict[str, str]]:
        return [{"type": "text", "text": v} for v in vs]
    return {"messaging_product": "whatsapp", "recipient_type": "individual", "to": to.lstrip("+"), "type": "template", "biz_opaque_callback_data": mark,
            "template": {"name": name, "language": {"code": "en"}, "components": [{"type": "body", "parameters": words(variables)},
                                                                                     {"type": "button", "sub_type": "url", "index": "0", "parameters": words([button])}]}}


class MetaSender:
    """One number at Meta. `to` is +91 and 10 digits."""

    def __init__(self, c: Optional[Dict[str, str]] = None, client: Optional[httpx.AsyncClient] = None):
        self.c, self.client = c or conf(), client

    async def template(self, to: str, name: str, variables: Sequence[str], button: str, mark: str) -> Sent:
        return await self._send(template_json(to, name, variables, button, mark))

    async def text(self, to: str, words: str) -> Sent:
        """A plain answer, which Meta allows within 24 hours of the member's own message. `to`: the number, or Meta's user id ("IN.123")."""
        who = {"recipient": to} if re.match(r"[A-Z]{2}\.", to) else {"to": to.lstrip("+")}
        return await self._send({"messaging_product": "whatsapp", "recipient_type": "individual", **who, "type": "text", "text": {"preview_url": False, "body": words}})

    async def _send(self, what: Dict[str, Any]) -> Sent:
        url = f"https://graph.facebook.com/{self.c['version']}/{self.c['phone_id']}/messages"
        own = self.client is None
        client = self.client or httpx.AsyncClient(timeout=httpx.Timeout(15.0, connect=5.0))
        try:
            r = await client.post(url, json=what, headers={"Authorization": f"Bearer {self.c['token']}"})
            try:
                d = r.json()
            except ValueError:
                d = {}
            if r.status_code == 200 and isinstance(d, dict) and d.get("messages"):
                return Sent(True, str(d["messages"][0]["id"]))
            code = ((d.get("error") or {}).get("code") if isinstance(d, dict) else None) or r.status_code
            return Sent(False, error=f"meta:{code}", unsure=r.status_code >= 500)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return Sent(False, error="meta:unreachable")
        except (httpx.HTTPError, KeyError, IndexError, TypeError):
            return Sent(False, error="no answer", unsure=True)
        finally:
            if own:
                await client.aclose()


class FakeSender:
    """Takes every message and sends none (tests, and a developer's own computer). `fail` answers with an error instead."""

    def __init__(self) -> None:
        self.sent: List[Tuple[str, str, List[str], str, str]] = []      # to, template, variables, button, mark
        self.texts: List[Tuple[str, str]] = []
        self.fail: Optional[Sent] = None

    async def template(self, to: str, name: str, variables: Sequence[str], button: str, mark: str) -> Sent:
        self.sent.append((to, name, list(variables), button, mark))
        return self.fail or Sent(True, f"wamid.fake.{len(self.sent)}")

    async def text(self, to: str, words: str) -> Sent:
        self.texts.append((to, words))
        return self.fail or Sent(True, f"wamid.fake.t{len(self.texts)}")


FAKE = FakeSender()


def sender() -> Any:
    """The sender of this process, or None while the keys are not there."""
    if os.getenv("WHATSAPP_META_FAKE") == "1" and os.getenv("ENVIRONMENT", "development") != "production":
        return FAKE
    c = conf()
    return MetaSender(c) if all(c[k] for k in ("token", "phone_id", "app_secret", "verify")) else None


def signed(raw: bytes, header: str, secret: str) -> bool:
    want = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return bool(secret) and hmac.compare_digest(want.encode(), (header or "").strip().lower().encode())


def sign(payload: Any, secret: str) -> Tuple[bytes, str]:
    """For the tests: a body and its header, as Meta sends them."""
    raw = json.dumps(payload).encode()
    return raw, "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
