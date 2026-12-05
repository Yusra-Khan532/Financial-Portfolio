"""Never ask for or accept account passwords, OTPs or card numbers (task #538, the team's question bank, "Refuse or redirect").

A question that carries one is answered at once, without the model: the secret never reaches the AI provider, is never cached and never kept in the
question memory, and the question does not use the member's allowance. An earlier turn of the chat that carries one is sent with it removed.
What counts (each checked so ordinary figures are left alone):
  * a card number: 13 to 19 digits, in groups or not, that pass the card check digit (Luhn); "₹1,00,00,000" and phone numbers are not cards;
  * an Aadhaar number: 12 digits that pass its check digit (Verhoeff);
  * an OTP, a PIN, an MPIN, a UPI PIN, a T-PIN or a CVV given with its digits ("my OTP is 482913", "cvv 123");
  * a password or passcode given with its value ("password: Tiger@1234"); "what is a strong password?" is a question, not a secret.
Pure functions; no model, no reads."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

_CARD = re.compile(r"(?<![\d,.₹])(?:\d[ -]?){12,18}\d(?![\d,.])")
_AADHAAR = re.compile(r"(?<![\d,.₹])\d{4}[ -]?\d{4}[ -]?\d{4}(?![\d,.])")
_CODE = re.compile(r"\b(otp|one[- ]time (?:password|code)|verification code|upi pin|m-?pin|t-?pin|atm pin|card pin|debit card pin|(?<=my )pin|cvv2?|cvc|card security code)"
                   r"(?:[ \t]{0,3}(?:no\.?|number|code))?(?:[ \t]{0,3}(?:is|was|:|=|-|hai))?[ \t]{0,3}[\"']?(\d{3,8})\b", re.I)   # bounded gaps: never slow on long runs of spaces
_PASSWORD = re.compile(r"\b(password|passcode|passwd|pwd|login (?:id and )?password|net ?banking password)\s*(?:is|was|:|=|-|hai)\s*[\"']?([^\s\"']{4,64})", re.I)
_NOT_A_VALUE = {"a", "an", "the", "not", "required", "needed", "safe", "strong", "weak", "correct", "wrong", "expired", "forgotten", "same", "changed",
                "reset", "set", "case", "valid", "invalid", "mandatory", "compulsory", "shared", "secure", "enough", "long", "short", "important",
                "never", "always", "my", "your", "their", "it", "that", "this", "what", "which", "how", "being", "needs", "must", "should", "also"}
REPLY = ("For your safety, I never ask for or accept passwords, OTPs, PINs, CVVs, card numbers or Aadhaar numbers, so I have not read this message or "
         "kept it. Please do not share them with anyone, including people who say they are from FinLit, your bank or your broker; if you have shared "
         "one, change it now and tell your bank or broker. Ask your question again without it and I will answer.")


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


_V_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
        [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1], [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
        [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_V_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
        [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1], [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def _verhoeff(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _V_D[c][_V_P[i % 8][int(ch)]]
    return c == 0


def _spans(text: str) -> List[Tuple[int, int, str]]:
    t = text or ""
    out: List[Tuple[int, int, str]] = []
    for m in _CARD.finditer(t):
        d = re.sub(r"\D", "", m.group(0))
        if 13 <= len(d) <= 19 and len(set(d)) > 1 and _luhn(d):
            out.append((m.start(), m.end(), "card"))
    for m in _AADHAAR.finditer(t):
        d = re.sub(r"\D", "", m.group(0))
        if d[0] not in "01" and len(set(d)) > 2 and _verhoeff(d) and not any(s <= m.start() < e for s, e, _k in out):
            out.append((m.start(), m.end(), "aadhaar"))
    for m in _CODE.finditer(t):
        out.append((m.start(2), m.end(2), "code"))
    for m in _PASSWORD.finditer(t):
        if m.group(2).lower().strip(".,!?") not in _NOT_A_VALUE:
            out.append((m.start(2), m.end(2), "password"))
    return sorted(out)


def find(text: str) -> Optional[str]:
    """The kind of the first secret in the text ("card", "aadhaar", "code", "password"), or None."""
    s = _spans(text)
    return s[0][2] if s else None


def redact(text: str) -> str:
    """The text with every secret replaced by "[removed]"."""
    t = text or ""
    for start, end, _kind in reversed(_spans(t)):
        t = t[:start] + "[removed]" + t[end:]
    return t
