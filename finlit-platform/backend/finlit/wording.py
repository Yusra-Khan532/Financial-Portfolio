"""Describe, never advise: Part 0's check (docs/WORLD.md, 6 Dec 2026), now held in the Global Desk's one wording module.

Part 16 (task #645, D105) moved every list into finlit/world/wording.py, so the whole desk checks text in one place. This module keeps Part 0's
names for every caller (the AI router's validators, the world parts, tests/test_wording.py):

  * problems(text) / reads_like_advice(text): FinLit's OWN words (the advice rule of finlit.world.wording).
  * tip_reason(headline) / is_tip(headline): a THIRD-PARTY headline that is a tip or a brokerage call.

Central-bank and company language ("RBI's inflation target of 4%", "the Fed held rates", "to avoid a recession", "a global sell-off", "a share
buyback", "its best quarter since 2019") is taken out (ALLOW) before the check runs. The test corpus is tests/test_wording.py.
"""
from __future__ import annotations

from .world.wording import (ALLOW, ASK_ADVICE, BRIEF_ADVICE, EXTRA, TIP, is_tip, problems, reads_like_advice,  # noqa: F401  (Part 0's names)
                            tip_reason)

__all__ = ["ALLOW", "ASK_ADVICE", "BRIEF_ADVICE", "EXTRA", "TIP", "is_tip", "problems", "reads_like_advice", "tip_reason"]
