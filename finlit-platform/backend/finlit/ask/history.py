"""Task #349 PR 2: the member's FinLit AI history (ask/memory.py, table ai_question_memory).

    GET    /api/ask/history?limit=50   the member's questions, newest first: {"items": [{id, askedAt, topic, subjectKind, subjectId, intent, question}],
                                       "count", "remember", "retentionDays", "maxRows"}
    DELETE /api/ask/history            clears all of them: {"status": "cleared", "deleted"}
    DELETE /api/ask/history/{id}       deletes one: {"status": "deleted"}, 404 when it is not this member's
    GET    /api/ask/history?q=words    task #781 (D18): search over the member's past chats (question, subject, the answer's key lines)

Task #781 (D18), the facts FinLit AI keeps about the member (ask/facts.py, table ai_member_facts):
    GET    /api/ask/facts              {"facts": [{id, text, kind, label, source, createdAt, updatedAt}], "max", "remember"}
    POST   /api/ask/facts              {"text", "kind"?} -> the fact (201); 409 "full" at 30; 422 a secret
    PATCH  /api/ask/facts/{id}         {"text"?, "kind"?} -> the fact; 404 when it is not this member's
    DELETE /api/ask/facts/{id}         one; DELETE /api/ask/facts: all

Signed in only (secure_ctx: a DELETE also needs the Origin and CSRF checks of every other change). Every query is scoped to the member's user_id."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..auth.routes import fail, limit, secure_ctx
from ..auth.service import Ctx
from . import facts, memory
from . import guard

router = APIRouter(prefix="/api/ask", tags=["ask"])
NO_STORE = {"Cache-Control": "no-store"}


@router.get("/history")
async def get_history(request: Request, limit_: int = Query(50, alias="limit", ge=1, le=memory.MAX_ROWS), q: str = Query("", max_length=100),
                      ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    if q.strip():
        await limit(request, "ask:hsearch", f"u:{ctx.user_id}", 60, 60)
    body = await memory.list(pool, ctx.user_id, limit_, q)
    return JSONResponse({**body, "remember": await memory.remembers(pool, ctx.user_id), "retentionDays": memory.RETENTION_DAYS,
                         "maxRows": memory.MAX_ROWS}, headers=NO_STORE)


@router.delete("/history")
async def clear_history(request: Request, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:hist", f"u:{ctx.user_id}", 30, 60)
    n = await memory.clear(request.app.state.store.pool, ctx.user_id)
    return JSONResponse({"status": "cleared", "deleted": n}, headers=NO_STORE)


@router.delete("/history/{row_id}")
async def delete_one(request: Request, row_id: int, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:hist", f"u:{ctx.user_id}", 30, 60)
    if not 1 <= row_id < 2 ** 63 or not await memory.delete(request.app.state.store.pool, ctx.user_id, row_id):
        raise fail(404, "not_found", "That question is not in your FinLit AI history.")
    return JSONResponse({"status": "deleted"}, headers=NO_STORE)



# ------------------------------------------------------------------------------------------------ task #781 (D18): the facts
from typing import Literal, Optional  # noqa: E402

from pydantic import BaseModel, ConfigDict, Field  # noqa: E402

Kind = Literal["goal", "horizon", "risk", "interest", "avoid", "other"]


class FactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=2, max_length=facts.MAX_CHARS)
    kind: Optional[Kind] = None


class FactPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Optional[str] = Field(default=None, min_length=2, max_length=facts.MAX_CHARS)
    kind: Optional[Kind] = None


def _no_secret(text: Optional[str]) -> None:
    if text and guard.find(text):
        raise fail(422, "secret", "A password, OTP, PIN or card number is never kept. Please write the fact without it.")


@router.get("/facts")
async def get_facts(request: Request, ctx: Ctx = Depends(secure_ctx)):
    pool = request.app.state.store.pool
    return JSONResponse({"facts": await facts.list(pool, ctx.user_id), "max": facts.MAX_FACTS, "remember": await memory.remembers(pool, ctx.user_id)},
                        headers=NO_STORE)


@router.post("/facts", status_code=201)
async def add_fact(request: Request, body: FactIn, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:facts", f"u:{ctx.user_id}", 30, 60)
    _no_secret(body.text)
    try:
        f = await facts.add(request.app.state.store.pool, ctx.user_id, body.text, body.kind, "member")
    except facts.Full:
        raise fail(409, "full", f"FinLit AI keeps up to {facts.MAX_FACTS} facts. Delete one first.") from None
    return JSONResponse(f, status_code=201, headers=NO_STORE)


@router.patch("/facts/{fact_id}")
async def edit_fact(request: Request, fact_id: int, body: FactPatch, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:facts", f"u:{ctx.user_id}", 30, 60)
    _no_secret(body.text)
    f = await facts.edit(request.app.state.store.pool, ctx.user_id, fact_id, body.text, body.kind) if 1 <= fact_id < 2 ** 63 else None
    if f is None:
        raise fail(404, "not_found", "That fact is not in what FinLit AI keeps about you.")
    return JSONResponse(f, headers=NO_STORE)


@router.delete("/facts/{fact_id}")
async def delete_fact(request: Request, fact_id: int, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:facts", f"u:{ctx.user_id}", 30, 60)
    if not 1 <= fact_id < 2 ** 63 or not await facts.delete(request.app.state.store.pool, ctx.user_id, fact_id):
        raise fail(404, "not_found", "That fact is not in what FinLit AI keeps about you.")
    return JSONResponse({"status": "deleted"}, headers=NO_STORE)


@router.delete("/facts")
async def clear_facts(request: Request, ctx: Ctx = Depends(secure_ctx)):
    await limit(request, "ask:facts", f"u:{ctx.user_id}", 30, 60)
    return JSONResponse({"status": "cleared", "deleted": await facts.clear(request.app.state.store.pool, ctx.user_id)}, headers=NO_STORE)
