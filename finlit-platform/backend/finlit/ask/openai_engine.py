"""FinLit AI on ChatGPT: the same answer as ask/service.py writes with Claude, written by an OpenAI model through the Responses API.

Everything around the model stays the same and is shared: the instructions (service.SYSTEM), FinLit's tools (ask/tools.py, run as the member through
the website's own routes), the limits (service.MAX_ROUNDS rounds, service.DEADLINE and service.TOOLS_UNTIL seconds), the advice check
(service.reads_like_advice), the cut-short and stopped-early markers, and the events the panel reads ("status", "text", "replace"). `answer` takes and
returns exactly what service.answer does, so ask/api.py and ask/engine.py treat the two engines alike.

Differences from the Claude engine, each on purpose:
- OpenAI's own web search tool replaces Claude's (at most two searches an answer, Indian results first).
- Nothing is stored at OpenAI (store=False). Each round sends the conversation again; the instructions and tool list come first and never change, so
  OpenAI's automatic prompt cache reuses them (prompt_cache_key keeps every FinLit question on one cache).
- The model's reasoning items and web-search items are not sent back between rounds (they would need storing at OpenAI); its tool calls and their
  results are. The tool rounds are also written into `messages` in Claude's shape, so the question memory (ask/memory.py) reads them as before.
- A model that refuses the reasoning setting or the web search is asked again once without it (the Claude engine does the same for the web search).
Provider errors (openai.*Error) reach the caller, as anthropic.*Error do from service.answer."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import openai

from . import service as S
from . import tools as T

log = logging.getLogger("finlit.ask.openai")

CACHE_KEY = "finlit-ask"          # one prompt-cache bucket for every FinLit question (the instructions and the tools are the same for all)
WEB_SEARCHES = 2                  # as the Claude engine's web search (tools.WEB_SEARCH max_uses)
REASONING_REFUSAL = re.compile(r"reasoning|effort", re.I)
WEB_REFUSAL = re.compile(r"web[_ ]?search|max_tool_calls|user_location", re.I)


def definitions() -> List[Dict[str, Any]]:
    """FinLit's tools as OpenAI function tools (the same names, descriptions and argument schemas as for Claude; the tools check their own
    arguments, so strict mode is off), then OpenAI's web search, Indian results first."""
    out: List[Dict[str, Any]] = []
    for d in T.definitions():
        if "input_schema" in d:
            out.append({"type": "function", "name": d["name"], "description": d["description"], "parameters": d["input_schema"], "strict": False})
    out.append({"type": "web_search", "user_location": {"type": "approximate", "country": "IN", "timezone": "Asia/Kolkata"}})
    return out


def _result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text", "")) for b in content if isinstance(b, dict) and b.get("type") == "text")
    return str(content)


def to_input(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The conversation in Claude's shape (service.build_messages, service.with_prefetches: text, tool_use, tool_result) as Responses API input items.
    Claude's own web-search blocks have no OpenAI equivalent and are left out."""
    items: List[Dict[str, Any]] = []
    for m in messages:
        role, content = m.get("role"), m.get("content")
        if isinstance(content, str):
            if content.strip():
                items.append({"role": role, "content": content})
            continue
        if not isinstance(content, list):
            continue
        for b in content:
            kind = b.get("type") if isinstance(b, dict) else getattr(b, "type", None)
            get = (lambda k, b=b: b.get(k)) if isinstance(b, dict) else (lambda k, b=b: getattr(b, k, None))
            if kind == "text" and (get("text") or "").strip():
                items.append({"role": role, "content": get("text")})
            elif kind == "tool_use":
                items.append({"type": "function_call", "call_id": str(get("id")), "name": get("name"),
                              "arguments": json.dumps(get("input") or {}, ensure_ascii=False)})
            elif kind == "tool_result":
                items.append({"type": "function_call_output", "call_id": str(get("tool_use_id")), "output": _result_text(get("content"))})
    return items


def _args(raw: Optional[str]) -> Tuple[Dict[str, Any], bool]:
    try:
        v = json.loads(raw or "{}")
        return (v, True) if isinstance(v, dict) else ({}, False)
    except ValueError:
        return {}, False


async def _stream_round(client: openai.AsyncOpenAI, params: Dict[str, Any], sink: List[str], emit: S.Emit) -> Any:
    """One request, streamed: its words go to `sink` and to the member as they are written."""
    async with client.responses.stream(**params) as stream:
        async for ev in stream:
            kind = getattr(ev, "type", "")
            if kind == "response.output_text.delta" and getattr(ev, "delta", ""):
                sink.append(ev.delta)
                await emit("text", {"text": ev.delta})
            elif kind == "response.web_search_call.in_progress":
                await emit("status", {"text": "Searching the web"})
        return await stream.get_final_response()


def _refused(resp: Any) -> bool:
    for item in getattr(resp, "output", None) or []:
        if getattr(item, "type", "") == "message":
            for part in getattr(item, "content", None) or []:
                if getattr(part, "type", "") == "refusal":
                    return True
    return False


async def answer(client: openai.AsyncOpenAI, model: str, gw, messages: List[Dict[str, Any]], emit: S.Emit,
                 prefetched: Optional[List[Any]] = None, max_tokens: int = S.MAX_TOKENS, effort: str = "low", budget: Optional[S.Budget] = None) -> Dict[str, Any]:
    """Runs the conversation until the model has written its answer; the contract of service.answer (see there), with the same limits, budget
    (task #558: HEAVY for a heavy question) and markers, and the same last request that writes from what was read when the time runs out."""
    budget = budget or S.normal()
    started = time.monotonic()
    current: List[str] = []
    used_tools: List[str] = [n for n, _ in (prefetched or [])]
    calls_made: List[Any] = list(prefetched or [])
    usage = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "web_searches": 0}
    stop = "end_turn"
    marker = ""
    rounds = requests = 0
    rescue = rescued = False
    defs = definitions()
    inp = to_input(messages)
    reasoning: Optional[Dict[str, Any]] = {"effort": effort}

    async def clear_lead_in() -> None:
        if "".join(current).strip():
            await emit("replace", {"text": ""})
        current.clear()

    while True:
        elapsed = time.monotonic() - started
        left = budget.deadline - elapsed
        if left <= 2:
            stop = "deadline"
            break
        params: Dict[str, Any] = dict(model=model, instructions=S.SYSTEM, input=inp, tools=defs, max_output_tokens=max_tokens, store=False,
                                      prompt_cache_key=CACHE_KEY, parallel_tool_calls=True)
        if any(d.get("type") == "web_search" for d in defs):
            params["max_tool_calls"] = WEB_SEARCHES
        if reasoning:
            params["reasoning"] = reasoning
        if rescue or rounds >= budget.rounds or elapsed >= budget.tools_until:
            params["tool_choice"] = "none"          # out of rounds, time or room: write the answer from what has been read
        resp = None
        timed_out = False
        for attempt in range(3):
            had = len(current)
            try:
                resp = await asyncio.wait_for(_stream_round(client, params, current, emit), timeout=left)
                break
            except asyncio.TimeoutError:
                timed_out = True
                break
            except openai.BadRequestError as e:
                why = str(getattr(e, "message", e))[:300]
                if len(current) != had or attempt == 2:
                    log.warning("ask (openai): the provider refused the request: %s", why)
                    raise
                if reasoning and REASONING_REFUSAL.search(why):
                    log.warning("ask (openai): %s refused the reasoning setting (%s); asking again without it", model, why)
                    reasoning = None
                    params.pop("reasoning", None)
                    continue
                if any(d.get("type") == "web_search" for d in defs) and WEB_REFUSAL.search(why):
                    log.warning("ask (openai): the web search was refused (%s); asking again without the web", why)
                    defs = [d for d in defs if d.get("type") != "web_search"]
                    params["tools"] = defs
                    params.pop("max_tool_calls", None)
                    continue
                log.warning("ask (openai): the provider refused the request: %s", why)
                raise
        requests += 1
        if timed_out:
            stop = "deadline"
            log.info("ask (openai): request %d stopped by the %ss deadline", requests, int(budget.deadline))
            break
        assert resp is not None  # nosec B101 - set by the loop above whenever it did not time out or raise
        rescue = False
        u = getattr(resp, "usage", None)
        cached = getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0
        usage["input"] += max(0, (getattr(u, "input_tokens", 0) or 0) - cached)      # as Claude counts it: fresh input apart from cache reads
        usage["cache_read"] += cached
        usage["output"] += getattr(u, "output_tokens", 0) or 0
        output = list(getattr(resp, "output", None) or [])
        usage["web_searches"] += sum(1 for i in output if getattr(i, "type", "") == "web_search_call")
        calls = [i for i in output if getattr(i, "type", "") == "function_call"]
        incomplete = getattr(getattr(resp, "incomplete_details", None), "reason", None) if getattr(resp, "status", "") == "incomplete" else None
        log.info("ask (openai): request %d status=%s output tokens=%s tool calls=%d", requests, getattr(resp, "status", "?"),
                 getattr(u, "output_tokens", None), len(calls))
        if incomplete == "max_output_tokens":
            stop = "max_tokens"
            if calls or not "".join(current).strip():
                await clear_lead_in()
                if not rescued:
                    rescued = rescue = True
                    log.warning("ask (openai): request %d ran out of room before the answer; writing from what was read", requests)
                    continue
                break
            marker = S.CUT_SHORT
            break
        if incomplete == "content_filter" or _refused(resp):
            stop = "refusal"
            if "".join(current).strip():
                marker = S.STOPPED_EARLY
            break
        if not calls:
            stop = "end_turn"
            break
        stop = "tool_use"
        await clear_lead_in()
        parsed = [(c, *_args(getattr(c, "arguments", None))) for c in calls]
        for c, a, _ok in parsed:
            await emit("status", {"text": T.label(c.name, a)})
        ok_calls = [(c, a) for c, a, ok in parsed if ok]
        results = await asyncio.gather(*[asyncio.wait_for(T.run(gw, c.name, a), timeout=max(0.5, started + budget.tools_until - time.monotonic()))
                                         for c, a in ok_calls], return_exceptions=True)
        by_id: Dict[str, Dict[str, Any]] = {}
        late = {"text": "This was not read in time; answer from what has been read.", "error": True}
        for (c, _a), r in zip(ok_calls, results):
            by_id[c.call_id] = r if isinstance(r, dict) else late
        for c, _a, ok in parsed:
            if not ok:
                by_id[c.call_id] = {"text": "The arguments were not valid JSON; call the tool again with an object.", "error": True}
        rounds += 1
        used_tools += [c.name for c, _a, _ok in parsed]
        calls_made += [(c.name, a) for c, a, _ok in parsed]
        # The round, for OpenAI (its calls and their results) and in Claude's shape for the question memory.
        for c, a, _ok in parsed:
            inp.append({"type": "function_call", "call_id": c.call_id, "name": c.name, "arguments": getattr(c, "arguments", None) or "{}"})
        for c, _a, _ok in parsed:
            inp.append({"type": "function_call_output", "call_id": c.call_id, "output": by_id[c.call_id]["text"]})
        messages.append({"role": "assistant", "content": [{"type": "tool_use", "id": c.call_id, "name": c.name, "input": a} for c, a, _ok in parsed]})
        messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": c.call_id, "content": by_id[c.call_id]["text"],
                                                      **({"is_error": True} if by_id[c.call_id]["error"] else {})} for c, _a, _ok in parsed]})
    if stop == "deadline" and not "".join(current).strip():
        # Task #558: time ran out before any word of the answer; one more request, with no tools, writes it from what was read (service.answer).
        await clear_lead_in()
        await emit("status", {"text": "Writing the answer from what was read"})
        last = dict(model=model, instructions=S.SYSTEM, input=[*inp, {"role": "user", "content": S.WRITE_NOW}], tools=defs, max_output_tokens=max_tokens,
                    store=False, prompt_cache_key=CACHE_KEY, tool_choice="none")
        try:
            resp = await asyncio.wait_for(_stream_round(client, last, current, emit), timeout=S.WRITE_RESERVE)
            requests += 1
            usage["output"] += getattr(getattr(resp, "usage", None), "output_tokens", 0) or 0
        except asyncio.TimeoutError:
            log.warning("ask (openai): the answer from what was read did not finish in %ss either", int(S.WRITE_RESERVE))
        except openai.APIError as e:
            log.warning("ask (openai): the answer from what was read failed: %s", str(getattr(e, "message", e))[:200])
        if "".join(current).strip():
            marker = S.INCOMPLETE
        else:
            current[:] = [S.ran_out(calls_made)]
            await emit("text", {"text": current[0]})
    text = "".join(current).strip()
    if text and stop == "deadline" and not marker and not text.startswith("FinLit AI ran out of time"):
        marker = S.CUT_SHORT
    if text and S.reads_like_advice(text):
        log.warning("ask (openai): an answer was withdrawn as advice-like")
        await emit("replace", {"text": S.WITHDRAWN})
        text = S.WITHDRAWN
        stop = "withdrawn"
    elif text and marker:
        await emit("text", {"text": "\n\n" + marker})
        text = f"{text}\n\n{marker}"
    if not text:
        log.warning("ask (openai): no answer text (stop=%s, requests=%d, tool rounds=%d, output tokens=%d)", stop, requests, rounds, usage["output"])
    return {"text": text, "tools": used_tools, "calls": calls_made, "usage": usage, "stop": stop}
