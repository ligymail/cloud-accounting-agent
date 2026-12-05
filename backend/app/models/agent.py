"""Agent 交互：对话、消息、任务。"""
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class AgentConversation(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "agent_conversations"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"))


class AgentMessage(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "agent_messages"

    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("agent_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # user/agent
    content_type: Mapped[str] = mapped_column(String(20), default="text")  # text/kpi_card/summary_card/confirm_card
    content: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict | None] = mapped_column(JSON)


class AgentTask(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "agent_tasks"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False)  # confirm_voucher/reconcile/handle_risk
    source_id: Mapped[str | None] = mapped_column(String(36))
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/done/dismissed
    result: Mapped[dict | None] = mapped_column(JSON)
