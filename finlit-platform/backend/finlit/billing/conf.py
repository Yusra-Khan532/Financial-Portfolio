"""Payment settings, read from the server's environment (/opt/finlit/.env.aws) on each use. Never logged, never sent to a browser except the public key id.

    RAZORPAY_KEY_ID              rzp_test_... or rzp_live_... (public: the browser needs it)
    RAZORPAY_KEY_SECRET          secret
    RAZORPAY_WEBHOOK_SECRET      secret; RAZORPAY_WEBHOOK_SECRET_OLD: the one before it, while deliveries signed with it can still be retried
    PAYMENTS_LIVE                must say "yes" before a live key is used at all (the owner's go-ahead, apart from the switch in the Console)
    PAYMENTS_TEST_EMAILS         accounts, besides administrators, that may pay with test money

The mode follows the key: a test key is test mode, and test mode is only ever open to administrators and PAYMENTS_TEST_EMAILS, whatever the switch
says, because a test card would otherwise give anybody a paid plan for nothing.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, List

FLAG = "payments"
_flag: Dict[str, Any] = {"at": 0.0, "on": False}


@dataclass(frozen=True)
class Conf:
    key_id: str = ""
    key_secret: str = field(default="", repr=False)
    hook_secrets: tuple = field(default=(), repr=False)
    live_allowed: bool = False
    test_emails: FrozenSet[str] = frozenset()

    @property
    def mode(self) -> str:
        """"test", "live", or "" when payments cannot be taken with what is set."""
        if not self.key_secret or not self.hook_secrets:
            return ""
        if self.key_id.startswith("rzp_test_"):
            return "test"
        return "live" if self.key_id.startswith("rzp_live_") and self.live_allowed else ""

    def missing(self) -> List[str]:
        """The names (never the values) of what is still to be set, for the Console."""
        out = []
        if not self.key_id.startswith(("rzp_test_", "rzp_live_")):
            out.append("RAZORPAY_KEY_ID")
        if not self.key_secret:
            out.append("RAZORPAY_KEY_SECRET")
        if not self.hook_secrets:
            out.append("RAZORPAY_WEBHOOK_SECRET")
        if self.key_id.startswith("rzp_live_") and not self.live_allowed:
            out.append("PAYMENTS_LIVE")
        return out


def conf() -> Conf:
    env = lambda k: os.getenv(k, "").strip()  # noqa: E731
    return Conf(key_id=env("RAZORPAY_KEY_ID"), key_secret=env("RAZORPAY_KEY_SECRET"),
                hook_secrets=tuple(s for s in (env("RAZORPAY_WEBHOOK_SECRET"), env("RAZORPAY_WEBHOOK_SECRET_OLD")) if s),
                live_allowed=env("PAYMENTS_LIVE").lower() == "yes",
                test_emails=frozenset(e.strip().lower() for e in env("PAYMENTS_TEST_EMAILS").split(",") if e.strip()))


def reset() -> None:
    _flag["at"] = 0.0


async def switched_on(pool) -> bool:
    if not _flag["at"] or time.monotonic() - _flag["at"] > 20:
        async with pool.acquire() as conn:
            _flag["on"] = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FLAG))
        _flag["at"] = time.monotonic()
    return _flag["on"]


async def open_to(pool, ctx, c: Conf) -> bool:
    """May this signed-in account pay now?"""
    if not c.mode or not ctx.authed:
        return False
    if ctx.role == "admin":
        return True
    if c.mode == "test":
        return (ctx.email or "").lower() in c.test_emails
    return await switched_on(pool)
