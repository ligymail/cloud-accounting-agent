"""Agent 对话 API。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..schemas import AgentChatIn, AgentChatOut
from ..services.agent_service import chat
from .deps import get_current_tenant

router = APIRouter(tags=["agent"])


@router.post("/agent/chat", response_model=AgentChatOut)
async def agent_chat(
    payload: AgentChatIn,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    return await chat(db, token_tid, payload.message, payload.conversation_id)
