"""FinLit AI on Perplexity: a third engine beside Claude (ask/service.py) and ChatGPT (ask/openai_engine.py). The owner, 7 Dec 2026: "i have to also
check the perpexility in our AI so we can check if it can work more better" and "that should also work on our rules which are set over others".

Perplexity's Agent API (POST https://api.perplexity.ai/v1/agent, with /v1/responses as its OpenAI-compatible alias; its older Sonar chat API
ended on 27 Sep 2026) takes the Responses format: instructions, input, custom function tools, its own web search. So the answer is written by the
same loop as ChatGPT's (openai_engine.answer), and everything that makes a FinLit answer stays the same and is shared:
- the instructions (service.SYSTEM) and the note with the question (the team's question bank, the routing, the comparison table, the blueprints);
- FinLit's own tools, run as the member through the website's own routes (ask/tools.py), read before the web;
- the limits (rounds, deadline, the last request that writes from what was read), the no-advice check, the cut-short markers;
- after the answer, in ask/api.py: the growth and "not disclosed" checks, the link clean-up and the answer shape, as for every engine.

What is Perplexity's own (its `Flavour`):
- the address (BASE_URL) and its key, PERPLEXITY_API_KEY, only in /opt/finlit/.env.aws;
- its web search: Indian results first (user_location IN), at most 8 results a search; it costs $2.50 per 1,000 searches;
- the exact price of every request, which Perplexity reports (usage.cost.total_cost) and FinLit keeps per answer (Console > FinLit AI > Cost);
- the events are read from the raw stream (the OpenAI SDK's stream helper expects OpenAI's own events);
- settings it may refuse are dropped once and the request asked again (parallel tool calls, the web search's call cap, the prompt-cache key,
  the step limit, tool_choice); a model that takes no custom tools answers from what FinLit read before the model and the web.
The model is chosen in the Console from the list below (Perplexity also serves other companies' models through the same key); the default is
Perplexity's own Sonar. Nothing is kept at Perplexity (store=False)."""
from __future__ import annotations

from ..lazymod import lazy

from typing import Any, Dict, List, Optional, Tuple

openai = lazy("openai")   # loaded on first use, not at the website's start (finlit/lazymod.py, 18 Dec 2026)

from . import openai_engine as OE
from . import service as S

BASE_URL = "https://api.perplexity.ai/v1"
DEFAULT_MODEL = "perplexity/sonar"
# The models the Console offers through Perplexity, cheapest family first ($ per million tokens: input, cached input, output; Perplexity's Agent
# API model list, 7 Dec 2026). Used for estimates only: the cost kept per answer is the one Perplexity reports.
MODELS: Dict[str, Tuple[float, float, float]] = {
    "perplexity/sonar": (0.25, 0.0625, 2.50),
    "perplexity/glm-5.3-flash": (0.15, 0.03, 0.50),
    "openai/gpt-6-luna": (0.10, 0.01, 0.50),
    "openai/gpt-5.6-luna": (0.20, 0.02, 1.20),
    "anthropic/claude-haiku-5-5": (0.10, 0.01, 0.50),
    "google/gemini-3.8-flash": (0.75, 0.075, 3.75),
    "anthropic/claude-sonnet-5-5": (2.00, 0.10, 10.00),
    "perplexity/kimi-k3": (3.00, 0.30, 15.00),
}
WEB_SEARCH_PRICE = 2.50 / 1000           # $ per web search (Perplexity's price page, 7 Dec 2026)
WEB_RESULTS = 8
MAX_STEPS = 4                            # a request's own steps (its web searches, then the writing or the next FinLit tool call)


def definitions() -> List[Dict[str, Any]]:
    """FinLit's tools as function tools (the same names, descriptions and argument schemas as for Claude and ChatGPT), then Perplexity's web
    search, Indian results first."""
    out = [d for d in OE.definitions() if d.get("type") == "function"]
    from . import tools as T
    if T.WEB_ON:                               # WRITER PR 2: off (tools.WEB_ON)
        out.append({"type": "web_search", "user_location": {"country": "IN"}, "max_results": WEB_RESULTS})
    return out


FLAVOUR = OE.Flavour(name="perplexity", definitions=definitions, raw_stream=True, extra_body=(("max_steps", MAX_STEPS),),
                     optional=("parallel_tool_calls", "max_tool_calls", "prompt_cache_key", "max_steps", "store", "tool_choice"))

_clients: Dict[str, openai.AsyncOpenAI] = {}


def client(key: str) -> openai.AsyncOpenAI:
    c = _clients.get(key)
    if c is None:
        c = _clients[key] = openai.AsyncOpenAI(api_key=key, base_url=BASE_URL, max_retries=1, timeout=45.0)
    return c


def model_of(st, cfg: Dict[str, Any]) -> str:
    """The Console's choice from the list, else the server's ASK_PERPLEXITY_MODEL, else Sonar."""
    m = cfg.get("perplexityModel") or ""
    if m in MODELS:
        return m
    d = getattr(st, "ask_perplexity_model", "") or DEFAULT_MODEL
    return d if d in MODELS else DEFAULT_MODEL


async def answer(c: openai.AsyncOpenAI, model: str, gw, messages: List[Dict[str, Any]], emit: S.Emit, prefetched: Optional[List[Any]] = None,
                 max_tokens: int = S.MAX_TOKENS, effort: str = "low", budget: Optional[S.Budget] = None) -> Dict[str, Any]:
    """service.answer's contract, written by Perplexity under FinLit's rules (see the module's note)."""
    return await OE.answer(c, model, gw, messages, emit, prefetched, max_tokens=max_tokens, effort=effort, budget=budget, flavour=FLAVOUR)

