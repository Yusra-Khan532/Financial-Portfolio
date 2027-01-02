"""The settings of the Alerts feature: every value the pack marks (setting) and every "open decision", with the starting value the pack gives. A row of
alert_options replaces one without new code (PUT /api/admin/alerts2/options/{name}); nothing here is a secret.
"""
from __future__ import annotations

import json
from typing import Any, Callable, Dict, Tuple

Check = Callable[[Any], bool]


def _num(lo: float, hi: float) -> Check:
    return lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi


def _plans(lo: int, hi: int) -> Check:
    from ..auth.entitlements import PLAN_KEYS
    return lambda v: isinstance(v, dict) and set(v) == set(PLAN_KEYS) and all(isinstance(x, int) and not isinstance(x, bool) and lo <= x <= hi for x in v.values())


def _dates(v: Any) -> bool:
    return isinstance(v, list) and len(v) == 4 and all(isinstance(x, str) and len(x) == 5 and x[2] == "-" and x[:2].isdigit() and x[3:].isdigit() for x in v)


_TEMPLATES = {n: n for n in (
    "finlit_code", "finlit_price_move", "finlit_price_moves_many", "finlit_ready_alert", "finlit_results_reminder", "finlit_concall_today", "finlit_results_out",
    "finlit_shareholding", "finlit_company_news", "finlit_corporate_action", "finlit_weekly", "finlit_monthly", "finlit_plan_expiring", "finlit_limit", "finlit_held")}

# name: (starting value, what it is, check)
OPTIONS: Dict[str, Tuple[Any, str, Check]] = {
    # open decisions 1 to 6 and 8 of the pack (7, the provider, is the Meta Cloud API)
    "large_order_pct": (5, "An order counts as large from this share of last year's sales, in percent", _num(0, 1000)),
    "large_deal_pct": (5, "A takeover, merger or sale counts as large from this share of the market value, in percent", _num(0, 1000)),
    "large_tax_pct": (5, "A tax demand or penalty counts as large from this share of last year's profit, in percent", _num(0, 1000)),
    # WhatsApp alerts are part of every paid plan today, so Free has none; the pack's sample figure stands for every paid plan
    "whatsapp_per_month": ({"free": 0, "mfetf": 100, "equity": 100, "combined": 100, "gold": 100, "platinum": 100}, "WhatsApp messages a month, by plan", _plans(0, 10000)),
    "fund_overlap_pct": (40, "Two funds overlap from this share by weight, in percent", _num(1, 100)),
    "community_invite": ("", "The WhatsApp Community's invite link", lambda v: isinstance(v, str) and len(v) <= 200 and (v == "" or v.startswith("https://chat.whatsapp.com/"))),
    # alert-rules.md, the values marked (setting)
    "every_time_gap_min": (30, "\"Every time\" alerts: at least this many minutes apart", _num(5, 1440)),
    "group_wait_min": (10, "The first hit waits this many minutes for others", _num(0, 60)),
    "closing_message_at": ("15:45", "The day's closing message", lambda v: isinstance(v, str) and len(v) == 5 and v[2] == ":" and v[:2].isdigit() and v[3:].isdigit() and int(v[:2]) < 24 and int(v[3:]) < 60),
    "price_max_age_min": (15, "A price older than this is skipped in market hours", _num(1, 120)),
    "shareholding_days": (["01-25", "04-25", "07-25", "10-25"], "The days the shareholding message goes out (month-day)", _dates),
    "news_day_at": ("19:00", "Company news, \"Once a day\": when the evening message goes", lambda v: isinstance(v, str) and len(v) == 5 and v[2] == ":" and v[:2].isdigit() and v[3:].isdigit() and 15 < int(v[:2]) < 24 and int(v[3:]) < 60),
    "promoter_news_pct": (1, "Promoter sale or pledge counts as news from this share of the company, in percentage points", _num(0, 100)),
    "news_review": (True, "A team member approves each news item before it is sent", lambda v: isinstance(v, bool)),
    "community_late_min": (30, "A Community post is late this many minutes after it should be ready", _num(0, 600)),
    "whatsapp_sending": (True, "WhatsApp sending: off stops every message at once", lambda v: isinstance(v, bool)),
    "whatsapp_fail_pct": (5, "The team is told when more than this share of messages fails in an hour, in percent", _num(0, 100)),
    "whatsapp_message_cost": (0, "What one message costs in rupees, for the cost shown to the team (0: not known)", _num(0, 100)),
    "templates": (_TEMPLATES, "The name of each WhatsApp template at Meta", lambda v: isinstance(v, dict) and set(v) == set(_TEMPLATES) and all(isinstance(x, str) and x.replace("_", "").isalnum() and len(x) <= 64 for x in v.values())),
}


async def read(conn: Any) -> Dict[str, Any]:
    out = {k: v[0] for k, v in OPTIONS.items()}
    for r in await conn.fetch("SELECT name, value FROM alert_options"):
        v = json.loads(r["value"]) if isinstance(r["value"], str) else r["value"]
        if r["name"] in OPTIONS and OPTIONS[r["name"]][2](v):       # a value that no longer fits is left out: the starting value stands
            out[r["name"]] = v
    return out


async def put(conn: Any, name: str, value: Any, by: str) -> None:
    if name not in OPTIONS or not OPTIONS[name][2](value):
        raise ValueError(name)
    await conn.execute("INSERT INTO alert_options (name, value, updated_by) VALUES ($1, $2::jsonb, $3) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, "
                       "updated_by = EXCLUDED.updated_by, updated_at = now()", name, json.dumps(value), by)
