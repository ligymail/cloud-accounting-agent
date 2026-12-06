"""Agent 对话 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..schemas import AgentChatIn, AgentChatOut, AgentConfirmIn
from ..services.agent_service import chat, confirm_action
from .deps import get_current_tenant, require_roles

router = APIRouter(tags=["agent"])


@router.post("/agent/chat", response_model=AgentChatOut)
async def agent_chat(
    payload: AgentChatIn,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    return await chat(db, token_tid, payload.message, payload.conversation_id)


@router.post("/agent/confirm", response_model=AgentChatOut)
async def agent_confirm(
    payload: AgentConfirmIn,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await confirm_action(
            db,
            token_tid,
            payload.conversation_id,
            payload.message_id,
            payload.confirm,
            document_ids=payload.document_ids,
            exception_reason=payload.exception_reason,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
