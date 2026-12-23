"""Settings from environment variables (see .env.example). No secrets live in code."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List


# Mutual fund houses that are not listed: not loaded, not shown, not searchable. Matched against AMFI's fund-house names after dropping
# "Mutual Fund" / "Asset Management" style words, whole name only (see finlit.mf.is_excluded_amc): "Trust" matches "Trust Mutual Fund", not "Unifi" or "Union".
# Best-known fund houses, listed first (in this order) when nobody has chosen a sort. Matched as a lower-case start of the AMFI fund house name.
MF_FEATURED_AMCS = ("sbi", "hdfc", "icici prudential", "nippon india", "kotak", "aditya birla", "axis", "uti", "mirae", "dsp", "tata", "bandhan", "franklin",
                    "ppfas", "parag parikh", "quant", "motilal", "hsbc", "canara", "invesco", "edelweiss", "sundaram", "baroda bnp", "lic")
MF_EXCLUDED_AMCS = ("ASK", "Abakkus", "ITI", "Lakshya", "NJ", "PGIM India", "Samco", "Taurus", "Trust", "Unifi", "Zerodha")


def _list(value: str) -> List[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _effort(value: str, default: str) -> str:
    v = (value or "").strip().lower()
    return v if v in ("low", "medium", "high") else default


def _ask_max_tokens(value: str) -> int:
    """ASK_MAX_TOKENS (task #349): a whole number between 2,000 and 16,000; empty or unreadable means the default, 6,000."""
    try:
        n = int((value or "").strip() or 6000)
    except ValueError:
        n = 6000
    return max(2000, min(16000, n))


def site_api_url_default(env=None) -> str:
    """SITE_API_URL, or the address of the site backend that deploy/start.sh starts inside this container: the SAME rule as its site_api_wanted(),
    so a process started by `docker compose exec` (not a child of start.sh, which only exports the variable to its own children) behaves like the scheduler's."""
    env = os.environ if env is None else env
    explicit = (env.get("SITE_API_URL") or "").rstrip("/")
    if explicit:
        return explicit
    mode = env.get("SITE_API_START", "auto")
    if mode in ("never", "off", "0"):
        return ""
    if not os.path.isdir(env.get("SITE_API_DIR") or "/app/site-api/backend"):
        return ""
    secret = env.get("CMS_JWT_SECRET", "")
    wanted = (mode in ("always", "on", "1") or bool(env.get("MONGO_URL"))
              or (bool(env.get("FINEDGE_API_KEY")) and env.get("FINEDGE_MODE", "live") != "fixtures" and len(secret) >= 32))
    return "http://127.0.0.1:8001" if wanted else ""


@dataclass(frozen=True)
class Settings:
    finedge_base_url: str = field(default_factory=lambda: os.getenv("FINEDGE_BASE_URL", "https://data.finedgeapi.com/api/v1"))
    finedge_api_key: str = field(default_factory=lambda: os.getenv("FINEDGE_API_KEY", ""), repr=False)
    # Part 13 (30 Nov 2026): the FinLit Data Platform's FinEdge-compatible API. The key goes only in the Authorization header (never a URL); it is
    # set only in the server's /opt/finlit/.env.aws. Empty = the platform is never asked (every dataset stays on FinEdge or the stored copy).
    data_platform_api_key: str = field(default_factory=lambda: os.getenv("DATA_PLATFORM_API_KEY", "").strip(), repr=False)
    data_platform_base_url: str = field(default_factory=lambda: os.getenv("DATA_PLATFORM_BASE_URL", "https://data.finlitventures.com/compat/finedge/v1").rstrip("/"))
    # "live" calls FinEdge; "fixtures" serves the recorded payloads in tests/fixtures (offline dev + CI).
    finedge_mode: str = field(default_factory=lambda: os.getenv("FINEDGE_MODE", "live"))
    finedge_concurrency: int = field(default_factory=lambda: int(os.getenv("FINEDGE_CONCURRENCY", "8")))
    # Secondary data source (Upstox). Empty = switched off entirely: no calls, nothing shown. Secret: set only in the host's dashboard.
    upstox_access_token: str = field(default_factory=lambda: os.getenv("UPSTOX_ACCESS_TOKEN", "").strip())
    upstox_base_url: str = field(default_factory=lambda: os.getenv("UPSTOX_BASE_URL", "https://api.upstox.com"))
    # Dhan market-data API (see finlit/dhan.py). Empty = switched off: no calls. Secrets: set only in the host's dashboard.
    # Best: DHAN_CLIENT_ID + DHAN_PIN + DHAN_TOTP_SECRET (the server makes its own 24-hour token every day).
    # Fallback: DHAN_CLIENT_ID + DHAN_ACCESS_TOKEN (a token from web.dhan.co, pasted again every day).
    dhan_client_id: str = field(default_factory=lambda: os.getenv("DHAN_CLIENT_ID", "").strip())
    dhan_pin: str = field(default_factory=lambda: os.getenv("DHAN_PIN", "").strip())
    dhan_totp_secret: str = field(default_factory=lambda: os.getenv("DHAN_TOTP_SECRET", "").replace(" ", "").strip())
    dhan_access_token: str = field(default_factory=lambda: os.getenv("DHAN_ACCESS_TOKEN", "").strip())
    dhan_base_url: str = field(default_factory=lambda: os.getenv("DHAN_BASE_URL", "https://api.dhan.co/v2"))
    dhan_auth_url: str = field(default_factory=lambda: os.getenv("DHAN_AUTH_URL", "https://auth.dhan.co"))
    # Commodity prices (finlit/commodities.py). DECISION PENDING (no plan chosen yet): international USD prices and USD/INR come from metals.dev
    # (metals, base metals, FX) and MetalpriceAPI (crude, natural gas; also metals and FX when metals.dev has no key). Empty = not connected:
    # the page then shows the MCX price alone and says the international price is not connected. Secrets: set only in the host's dashboard.
    metals_dev_api_key: str = field(default_factory=lambda: os.getenv("METALS_DEV_API_KEY", "").strip())
    metalprice_api_key: str = field(default_factory=lambda: os.getenv("METALPRICEAPI_KEY", "").strip())
    twelvedata_api_key: str = field(default_factory=lambda: os.getenv("TWELVEDATA_API_KEY", "").strip())       # task #294: the global markets card's Europe and Asia indices, gold and same-day moves (optional; set in .env.aws)
    eodhd_api_key: str = field(default_factory=lambda: os.getenv("EODHD_API_KEY", "").strip())             # task #298: the free EODHD plan for the Europe and Asia indices and gold (set in .env.aws)
    # Global Desk Part 25 (world/widgets.py): the TradingView partner referral id carried by the live widgets' symbol links (not a secret; optional,
    # set in .env.aws once FinLit has joined the partner programme). Empty = the widgets keep TradingView's own links.
    tradingview_referral_id: str = field(default_factory=lambda: os.getenv("TRADINGVIEW_REFERRAL_ID", "").strip())
    metals_dev_poll_seconds: int = field(default_factory=lambda: max(30, int(os.getenv("METALS_DEV_POLL_SECONDS", "60"))))        # $19.99 plan: 60 s fits 50,000 requests a month
    metalprice_poll_seconds: int = field(default_factory=lambda: max(30, int(os.getenv("METALPRICEAPI_POLL_SECONDS", "600"))))   # $12 plan: 10-minute data
    # DECISION PENDING: set to 1 only after Dhan and MCX have said in writing that prices may be shown publicly. Until then the page never says "Live".
    commodity_mcx_display_cleared: bool = field(default_factory=lambda: os.getenv("COMMODITY_MCX_DISPLAY_CLEARED", "").strip().lower() in ("1", "true", "yes"))
    # ETF candle calls a minute after a short burst (refresh-etf). Upstox allows about 2,000 calls per 30 minutes for the whole token; 50 leaves room for other jobs.
    etf_calls_per_minute: int = field(default_factory=lambda: int(os.getenv("ETF_CALLS_PER_MINUTE", "50")))
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit"))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    cors_origins: List[str] = field(default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173")))
    # How long a snapshot is served before the worker should refresh it.
    fundamentals_ttl_hours: int = field(default_factory=lambda: int(os.getenv("FUNDAMENTALS_TTL_HOURS", "24")))
    quote_ttl_seconds: int = field(default_factory=lambda: int(os.getenv("QUOTE_TTL_SECONDS", "60")))

    # ---- security
    # development | production. Production refuses to start with unsafe settings (see validate()).
    environment: str = field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))
    # Host headers the API answers to; anything else gets 400 (stops host-header attacks and stray DNS).
    allowed_hosts: List[str] = field(default_factory=lambda: _list(os.getenv("ALLOWED_HOSTS", "*")))
    # Header carrying the real client IP. Only set this when the origin accepts traffic from that proxy
    # alone (firewall the VPS to Cloudflare's IP ranges), otherwise anyone can spoof it.
    client_ip_header: str = field(default_factory=lambda: os.getenv("CLIENT_IP_HEADER", "").lower())
    rate_limit_per_minute: int = field(default_factory=lambda: int(os.getenv("RATE_LIMIT_PER_MINUTE", "300")))
    # Opening a stock that has no snapshot yet costs ~21 provider calls: capped in total by queue_max_pending (task #916, 22 Dec 2026: no per-visitor hourly limit).
    ondemand_wait_seconds: float = field(default_factory=lambda: float(os.getenv("ONDEMAND_WAIT_SECONDS", "9")))   # how long a request for an unstored company waits for its key numbers before the page polls
    queue_max_pending: int = field(default_factory=lambda: int(os.getenv("QUEUE_MAX_PENDING", "500")))

    # ---- accounts
    # Signs nothing directly; derives the key that encrypts stored authenticator secrets. Must be long and random in production.
    secret_key: str = field(default_factory=lambda: os.getenv("SECRET_KEY", "dev-only-secret-key-do-not-use-in-production"))
    # Where emailed links point (the website, not the API).
    public_site_url: str = field(default_factory=lambda: os.getenv("PUBLIC_SITE_URL", "http://localhost:5173").rstrip("/"))
    # console = write mails to the outbox table (development); resend = send through Resend.
    # Staging and test deployments that cannot send mail: new accounts are confirmed at sign-up instead of by emailed link. Never in production.
    auto_verify_email: bool = field(default_factory=lambda: os.getenv("AUTO_VERIFY_EMAIL", "").lower() in ("1", "true", "yes"))
    mail_mode: str = field(default_factory=lambda: os.getenv("MAIL_MODE", "console"))
    resend_api_key: str = field(default_factory=lambda: os.getenv("RESEND_API_KEY", ""))
    # Logo.dev's PUBLISHABLE key (pk_..., made to sit in a web page; owner's decision of 25 Nov 2026): the logo of a company whose own website gave
    # none is drawn from img.logo.dev by its NSE/BSE ticker. Empty = off (initials tiles). Set it in /opt/finlit/.env.aws, never in code.
    logo_dev_key: str = field(default_factory=lambda: os.getenv("LOGO_DEV_PUBLISHABLE_KEY", "").strip())
    mail_from: str = field(default_factory=lambda: os.getenv("MAIL_FROM", "FinLit <hello@finlitventures.com>"))
    # Where each query raised on a page is emailed (finlit/page_feedback.py): the team's mailbox, chosen by the founder. FEEDBACK_NOTIFY_EMAIL changes it; set it to "-" to switch the email off.
    # Every query and every piece of feedback is stored either way and read at /admin/feedback.
    feedback_notify_email: str = field(default_factory=lambda: (lambda v: "" if v == "-" else v)((os.getenv("FEEDBACK_NOTIFY_EMAIL") or "finlit.start@gmail.com").strip()))
    # Where the daily "errors today" mail goes (finlit/errortrack.py, job errors-mail, task #672): ERRORS_NOTIFY_EMAIL, else the same team mailbox as the
    # page queries above; "-" switches the mail off (the list stays in Console > Monitoring).
    errors_notify_email: str = field(default_factory=lambda: os.getenv("ERRORS_NOTIFY_EMAIL", "").strip())
    # Who is mailed when the server runs short of memory or disk (finlit/hostalerts.py, task #674): HOST_ALERT_EMAIL, one address or several with
    # commas; empty = one mail to the same team mailbox as the page queries above; "-" switches the mail off.
    host_alert_email: str = field(default_factory=lambda: os.getenv("HOST_ALERT_EMAIL", "").strip())
    # Earnings-call summaries (finlit/earnings, docs/EARNINGS-CALLS.md). Empty key = the nightly job reports "not configured" and the site says the summaries are not available yet.
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(default_factory=lambda: os.getenv("EARNINGS_LLM_MODEL", "").strip() or os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash")
    # Ask FinLit AI (finlit/ask, docs/ASK-AI.md): the chat that answers from FinLit's own data. Empty key = the chat says it is not switched on and the panel
    # keeps its instant listed answers. The key lives only in /opt/finlit/.env.aws. ASK_MODEL changes the model (founder's choice: Haiku, for cost).
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", "").strip())
    ask_model: str = field(default_factory=lambda: os.getenv("ASK_MODEL", "").strip() or "claude-sonnet-5-5")
    # FinLit AI on ChatGPT (ask/openai_engine.py, ask/engine.py): OpenAI's key, only in /opt/finlit/.env.aws. Empty = Claude only, whatever the
    # Console's switch says. ASK_OPENAI_MODEL is the default ChatGPT model (gpt-6-luna: the same price as Haiku); the Console can pick another.
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    ask_openai_model: str = field(default_factory=lambda: os.getenv("ASK_OPENAI_MODEL", "").strip() or "gpt-6-luna")
    # FinLit AI on Perplexity (ask/perplexity_engine.py; the owner, 7 Dec 2026): Perplexity's API key, only in /opt/finlit/.env.aws. Empty = the
    # Console offers Claude and ChatGPT only. ASK_PERPLEXITY_MODEL is the default Perplexity model (perplexity/sonar); the Console can pick another.
    perplexity_api_key: str = field(default_factory=lambda: os.getenv("PERPLEXITY_API_KEY", "").strip())
    ask_perplexity_model: str = field(default_factory=lambda: os.getenv("ASK_PERPLEXITY_MODEL", "").strip() or "perplexity/sonar")
    # Task #349: the room for one request's output (the model's thinking, its tool calls and the answer; not the answer's length, which the
    # instructions set). Optional ASK_MAX_TOKENS, kept between 2,000 and 16,000; default 6,000.
    ask_max_tokens: int = field(default_factory=lambda: _ask_max_tokens(os.getenv("ASK_MAX_TOKENS", "")))
    # How much the model thinks before it answers (low / medium / high), for today's answer style and for the answer style v2 (ask/variant.py).
    # Haiku's own default is medium; v2 uses it. ASK_EFFORT / ASK_EFFORT_V2 change them.
    ask_effort: str = field(default_factory=lambda: _effort(os.getenv("ASK_EFFORT", ""), "low"))
    ask_effort_v2: str = field(default_factory=lambda: _effort(os.getenv("ASK_EFFORT_V2", ""), "medium"))
    # Free sample reports shown in full to everyone (the home page example).
    # The separate site backend (blog/CMS, portfolio report, contact forms, chat, ticker). Empty = those /api routes answer 404.
    site_api_url: str = field(default_factory=lambda: site_api_url_default())
    # Same secret the site backend verifies CMS tokens with: signed-in administrators get a CMS session without a second password.
    cms_jwt_secret: str = field(default_factory=lambda: os.getenv("CMS_JWT_SECRET", ""))
    # Folder holding the built website (frontend/dist). Empty = API only (the website is then hosted elsewhere).
    frontend_dist: str = field(default_factory=lambda: os.getenv("FRONTEND_DIST", ""))
    # Task #682: where the website keeps its old build files for a while after a deploy (finlit/asset_archive.py). Empty = not kept (tests, the jobs).
    asset_archive_dir: str = field(default_factory=lambda: os.getenv("ASSET_ARCHIVE_DIR", ""))
    # Stress Lab: the value move (a percentage, never applied to a price). One switch removes it everywhere, API and page (docs/STRESS.md).
    stress_show_value: bool = field(default_factory=lambda: os.getenv("STRESS_SHOW_VALUE", "1").strip().lower() not in ("0", "false", "no", "off"))
    showcase_symbols: List[str] = field(default_factory=lambda: _list(os.getenv("SHOWCASE_SYMBOLS", "RELIANCE")))
    session_days: int = field(default_factory=lambda: int(os.getenv("SESSION_DAYS", "30")))
    session_idle_days: int = field(default_factory=lambda: int(os.getenv("SESSION_IDLE_DAYS", "7")))
    admin_session_hours: int = field(default_factory=lambda: int(os.getenv("ADMIN_SESSION_HOURS", "12")))
    # Task #914 (the owner, 22 Dec 2026, the testing period): an administrator stays signed in until they sign out; no idle or 12-hour limit, so the
    # authenticator is asked only at sign-in. Members keep SESSION_DAYS / SESSION_IDLE_DAYS. "0" brings back ADMIN_SESSION_HOURS and the 1-hour idle limit.
    admin_stay_signed_in: bool = field(default_factory=lambda: os.getenv("ADMIN_STAY_SIGNED_IN", "1").strip().lower() not in ("0", "false", "no", "off"))
    # "0" lets administrators in with the password alone (an account that already has an authenticator is still asked for its code). Default: required.
    admin_require_mfa: bool = field(default_factory=lambda: os.getenv("ADMIN_REQUIRE_MFA", "1").strip().lower() not in ("0", "false", "no", "off"))

    # "lax" when the site and API share a registrable domain (production). The domainless staging setup (pages.dev + sslip.io) is
    # cross-site, so it needs "none"; CSRF tokens and the Origin check still apply.
    cookie_samesite: str = field(default_factory=lambda: os.getenv("COOKIE_SAMESITE", "lax").lower())

    @property
    def cookie_secure(self) -> bool:
        # Secure cookies in production, and on any site served over https (the free Render address, staging) so a session
        # cookie is never sent over plain http. Local development over http keeps working.
        return self.is_production or self.public_site_url.startswith("https://")

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate(self) -> List[str]:
        """Problems that make a production deployment unsafe. Empty list = OK."""
        if self.environment != "development" and self.secret_key.startswith("dev-only"):
            return ["SECRET_KEY is the published development default: set a long random value"]   # staging too: it encrypts the stored authenticator secrets
        if not self.is_production:
            return []
        problems = []
        if self.finedge_mode != "live" or not (self.finedge_api_key or self.data_platform_api_key):
            problems.append("FINEDGE_MODE must be live with FINEDGE_API_KEY (or, after FinEdge, DATA_PLATFORM_API_KEY) set")
        if "finlit:finlit@" in self.database_url or "change-me" in self.database_url:
            problems.append("DATABASE_URL uses a default password")
        redis_host = self.redis_url.split("://", 1)[-1].split("/", 1)[0].rsplit("@", 1)[-1].split(":", 1)[0]
        if "@" not in self.redis_url and redis_host in ("localhost", "127.0.0.1"):
            problems.append("REDIS_URL has no password (use redis://:PASSWORD@host:6379/0)")  # a private-network host (e.g. Render's) is fine without one
        if self.auto_verify_email:
            problems.append("AUTO_VERIFY_EMAIL must be off in production (members must confirm their email)")
        if "*" in self.allowed_hosts:
            problems.append("ALLOWED_HOSTS must list the real API host names")
        if len(self.secret_key) < 32 or self.secret_key.startswith("dev-only"):
            problems.append("SECRET_KEY must be a long random value (32+ characters)")
        if self.mail_mode != "resend" or not self.resend_api_key:
            problems.append("MAIL_MODE must be resend with RESEND_API_KEY set (sign-up and reset emails)")
        if not self.public_site_url.startswith("https://"):
            problems.append("PUBLIC_SITE_URL must be https:// in production")
        if any(not o.startswith("https://") for o in self.cors_origins):
            problems.append("CORS_ORIGINS must all be https:// in production")
        return problems


def get_settings() -> Settings:
    return Settings()
