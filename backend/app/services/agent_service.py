"""Agent 对话服务（LLM 可插拔，默认规则引擎兜底）。"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import (
    AgentConversation,
    AgentMessage,
    AgentTask,
    TaxRisk,
    Voucher,
)
from .report_service import get_dashboard


async def chat(
    db: AsyncSession,
    tenant_id: str,
    message: str,
    conversation_id: str | None = None,
) -> dict:
    """处理一条用户消息，返回对话与最新响应。"""
    # 1. 获取或创建会话
    if conversation_id:
        conv = await db.get(AgentConversation, conversation_id)
    else:
        conv = AgentConversation(tenant_id=tenant_id)
        db.add(conv)
        await db.flush()

    # 2. 保存用户消息
    db.add(AgentMessage(conversation_id=conv.id, role="user", content=message))

    # 3. 生成 Agent 回复（LLM 或规则引擎）
    replies = await _generate_reply(db, tenant_id, message)

    # 4. 保存回复
    for r in replies:
        db.add(
            AgentMessage(
                conversation_id=conv.id,
                role="agent",
                content_type=r.get("content_type", "text"),
                content=r.get("content"),
                payload=r.get("payload"),
            )
        )
    await db.commit()

    return {
        "conversation_id": conv.id,
        "messages": [
            {
                "role": "user",
                "content_type": "text",
                "content": message,
                "payload": None,
            },
            *replies,
        ],
    }


async def _generate_reply(db: AsyncSession, tenant_id: str, message: str) -> list[dict]:
    """规则引擎兜底：关键词 -> 结构化卡片回复。"""
    if settings.llm_provider != "mock":
        return await _llm_reply(db, tenant_id, message)

    msg = message or ""
    if any(k in msg for k in ("赚", "利润", "多少", "经营")):
        dash = await get_dashboard(db, tenant_id, _current_period())
        return [
            {
                "role": "agent",
                "content_type": "kpi_card",
                "content": f"本月净利润 ¥{dash['net_profit']:,.2f}",
                "payload": {
                    "title": "本月经营",
                    "kpis": [
                        {"label": "收入", "value": f"¥{dash['revenue']:,.2f}"},
                        {"label": "支出", "value": f"¥{dash['expense']:,.2f}"},
                        {"label": "净利润", "value": f"¥{dash['net_profit']:,.2f}"},
                    ],
                },
            }
        ]
    if any(k in msg for k in ("税",)):
        dash = await get_dashboard(db, tenant_id, _current_period())
        return [
            {
                "role": "agent",
                "content_type": "text",
                "content": f"本月待缴税约 ¥{dash['tax_payable']:,.2f}（增值税+附加税+企业所得税估算），可在税务页查看明细并导出申报表。",
                "payload": None,
            }
        ]
    if any(k in msg for k in ("风险",)):
        risks = await _list_risks(db, tenant_id)
        return [
            {
                "role": "agent",
                "content_type": "summary_card",
                "content": f"当前 {len(risks)} 项风险提示",
                "payload": {
                    "title": "风险提示",
                    "rows": [
                        {"label": r.message, "sub": r.level} for r in risks
                    ] or [{"label": "暂无风险", "sub": "良好"}],
                },
            }
        ]
    if any(k in msg for k in ("待办", "确认", "待处理")):
        pendings = await _list_pending(db, tenant_id)
        return [
            {
                "role": "agent",
                "content_type": "summary_card",
                "content": f"{len(pendings)} 笔记账待确认",
                "payload": {
                    "title": "待办事项",
                    "rows": [
                        {"label": p.summary or p.voucher_no, "sub": f"¥{_voucher_amount(p):,.2f}"}
                        for p in pendings
                    ] or [{"label": "暂无待办", "sub": ""}],
                },
            }
        ]
    return [
        {
            "role": "agent",
            "content_type": "text",
            "content": "我是云账 AI 会计助手。可以问我：这个月赚多少 / 要交多少税 / 有什么风险 / 待办有哪些。",
            "payload": None,
        }
    ]


async def _llm_reply(db: AsyncSession, tenant_id: str, message: str) -> list[dict]:
    """调用通用 LLM 接口（OpenAI 兼容，注入真实账务数据）。"""
    import httpx

    dash = await get_dashboard(db, tenant_id, _current_period())
    system = (
        "你是「云账」AI 会计助手，服务于一家小微企业。请基于以下真实账务数据回答用户问题，"
        "回答用中文、简洁、专业，金额保留两位小数。\n\n"
        f"当前账务数据（{dash['period']}）：\n"
        f"- 营业收入：¥{dash['revenue']:,.2f}\n"
        f"- 成本及费用：¥{dash['expense']:,.2f}\n"
        f"- 净利润：¥{dash['net_profit']:,.2f}\n"
        f"- 待缴税（估算）：¥{dash['tax_payable']:,.2f}\n\n"
        "如果用户问题所需数据不在以上范围，如实说明并引导其查看对应页面。"
    )

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.llm_base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": message},
                ],
            },
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"]
    return [{"role": "agent", "content_type": "text", "content": content, "payload": None}]


def _current_period() -> str:
    from datetime import date

    return date.today().strftime("%Y-%m")


async def _list_risks(db: AsyncSession, tenant_id: str) -> list[TaxRisk]:
    stmt = (
        select(TaxRisk)
        .where(TaxRisk.tenant_id == tenant_id, TaxRisk.status == "open")
        .limit(5)
    )
    return list((await db.execute(stmt)).scalars().all())


async def _list_pending(db: AsyncSession, tenant_id: str) -> list[Voucher]:
    stmt = (
        select(Voucher)
        .where(Voucher.tenant_id == tenant_id, Voucher.status.in_(("draft", "pending")))
        .limit(5)
    )
    return list((await db.execute(stmt)).scalars().all())


def _voucher_amount(v: Voucher) -> Decimal:
    if not v.entries:
        return Decimal("0")
    return sum(e.amount for e in v.entries if e.direction == "debit")
