"""Agent 对话 API。"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..schemas import AgentChatIn, AgentChatOut
from ..services.agent_service import chat

router = APIRouter(tags=["agent"])


@router.post("/agent/chat", response_model=AgentChatOut)
async def agent_chat(payload: AgentChatIn, db: AsyncSession = Depends(get_db)):
    return await chat(db, payload.tenant_id, payload.message, payload.conversation_id)
