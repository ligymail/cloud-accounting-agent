"""Agent 对话服务：多轮上下文管理 + 结构化卡片输出（LLM 可插拔）。"""
import json
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import AgentConversation, AgentMessage, TaxRisk, Voucher
from .report_service import get_dashboard

_CARD_TYPES = {"text", "kpi_card", "summary_card", "confirm_card"}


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

    # 2. 加载历史（多轮上下文）
    history = await _load_history(db, conv.id)

    # 3. 保存用户消息
    db.add(AgentMessage(conversation_id=conv.id, role="user", content=message))

    # 4. 生成回复
    replies = await _generate_reply(db, tenant_id, message, history)

    # 5. 保存回复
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
            {"role": "user", "content_type": "text", "content": message, "payload": None},
            *replies,
        ],
    }


async def _load_history(db: AsyncSession, conversation_id: str, limit: int = 12) -> list[dict]:
    stmt = (
        select(AgentMessage)
        .where(AgentMessage.conversation_id == conversation_id)
        .order_by(AgentMessage.created_at.desc())
        .limit(limit)
    )
    rows = list((await db.execute(stmt)).scalars().all())
    rows.reverse()
    return [{"role": r.role, "content": r.content or ""} for r in rows]


async def _generate_reply(
    db: AsyncSession, tenant_id: str, message: str, history: list[dict]
) -> list[dict]:
    if settings.llm_provider != "mock":
        return await _llm_reply(db, tenant_id, message, history)
    return await _mock_reply(db, tenant_id, message)


# --------------------------------------------------------------------------
# LLM 路径：真实模型 + 上下文 + 结构化 JSON 卡片
# --------------------------------------------------------------------------
async def _llm_reply(
    db: AsyncSession, tenant_id: str, message: str, history: list[dict]
) -> list[dict]:
    import httpx

    dash = await get_dashboard(db, tenant_id, _current_period())
    system = _build_system_prompt(dash)

    messages = [{"role": "system", "content": system}]
    for h in history:
        role = "assistant" if h["role"] == "agent" else "user"
        messages.append({"role": role, "content": h["content"]})
    messages.append({"role": "user", "content": message})

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.llm_base_url}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "messages": messages,
                "response_format": {"type": "json_object"},
            },
            timeout=60,
        )
        resp.raise_for_status()
        data = resp.json()
        raw = data["choices"][0]["message"]["content"]

    return _parse_output(raw)


def _build_system_prompt(dash: dict) -> str:
    return (
        "你是「云账」AI 会计助手，服务于一家小微企业。请基于以下真实账务数据回答用户问题。\n\n"
        "【最重要】反复核对数字，绝不能编造任何数据。只使用下面给出的账务数据，"
        "数据里没有的金额一律不得虚构或估算；不确定的请如实说明。\n"
        "【回答边界】不要主动报告当前财务状况，仅在用户明确询问时才作答；"
        "若用户询问的数据缺失或为空，应提示用户补充对应信息，而不是给出虚构结论。\n\n"
        f"当前账务数据（{dash['period']}）：\n"
        f"- 营业收入：¥{dash['revenue']:,.2f}\n"
        f"- 成本及费用：¥{dash['expense']:,.2f}\n"
        f"- 净利润：¥{dash['net_profit']:,.2f}\n"
        f"- 待缴税（估算）：¥{dash['tax_payable']:,.2f}\n\n"
        "输出要求：只返回一个 JSON 对象（不要多余文字），结构为：\n"
        '{"content_type": "text|kpi_card|summary_card", "content": "一句话总结", "payload": 对象或 null}\n\n'
        "content_type 取值与 payload 结构：\n"
        '1. text：普通回答，payload 必须为 null\n'
        '2. kpi_card：关键指标卡片，payload = {"title": "标题", "kpis": [{"label": "指标名", "value": "¥xx.xx"}]}\n'
        '3. summary_card：要点/清单卡片，payload = {"title": "标题", "rows": [{"label": "要点", "sub": "补充说明"}]}\n\n'
        "金额一律保留两位小数并带 ¥ 前缀；内容用中文、简洁、专业。"
    )


def _parse_output(raw: str) -> list[dict]:
    try:
        obj = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return [{"role": "agent", "content_type": "text", "content": raw, "payload": None}]

    items = obj if isinstance(obj, list) else [obj]
    result = []
    for it in items:
        if not isinstance(it, dict):
            continue
        ct = it.get("content_type", "text")
        if ct not in _CARD_TYPES:
            ct = "text"
        payload = it.get("payload") if ct != "text" else None
        result.append(
            {"role": "agent", "content_type": ct, "content": it.get("content", ""), "payload": payload}
        )
    return result or [{"role": "agent", "content_type": "text", "content": "", "payload": None}]


# --------------------------------------------------------------------------
# Mock 路径：规则引擎兜底
# --------------------------------------------------------------------------
def _text(content: str) -> dict:
    return {"role": "agent", "content_type": "text", "content": content, "payload": None}


async def _mock_reply(db: AsyncSession, tenant_id: str, message: str) -> list[dict]:
    """规则引擎兜底：按意图应答；缺失数据时提示用户补充，而非主动报告或编造。"""
    dash = await get_dashboard(db, tenant_id, _current_period())
    has_data = (dash["revenue"] or 0) > 0 or (dash["expense"] or 0) > 0

    # 税务（需先于「多少」判断，避免「要交多少税」被误判为经营查询）
    if any(k in message for k in ("税",)):
        return [await _tax_reply(db, tenant_id)]

    # 风险
    if any(k in message for k in ("风险", "预警", "异常")):
        risks = await _list_risks(db, tenant_id)
        if not risks:
            return [_text("当前暂无税务风险提示。")]
        return [{
            "role": "agent", "content_type": "summary_card", "content": "风险提示",
            "payload": {"title": "风险列表", "rows": [
                {"label": r.message, "sub": r.type} for r in risks
            ]},
        }]

    # 待办
    if any(k in message for k in ("待办", "待确认")):
        pending = await _list_pending(db, tenant_id)
        if not pending:
            return [_text("当前暂无待办事项。")]
        return [{
            "role": "agent", "content_type": "summary_card", "content": "待办事项",
            "payload": {"title": "待办", "rows": [
                {"label": v.summary or v.voucher_no, "sub": v.status} for v in pending
            ]},
        }]

    # 经营 / 利润
    if any(k in message for k in ("赚", "利润", "经营", "收入", "盈亏", "多少")):
        if not has_data:
            return [_text("当前还没有账务数据，请先在「记账 → 记一笔」录入收入与支出凭证，我就能帮你核算经营情况。")]
        return [{
            "role": "agent",
            "content_type": "kpi_card",
            "content": "本月经营情况",
            "payload": {
                "title": "经营概览",
                "kpis": [
                    {"label": "净利润", "value": f"¥{dash['net_profit']:,.2f}"},
                    {"label": "营业收入", "value": f"¥{dash['revenue']:,.2f}"},
                ],
            },
        }]

    return [_text("我是云账 AI 会计助手。可以问我：这个月赚多少 / 要交多少税 / 有什么风险 / 待办有哪些。")]


async def _tax_reply(db: AsyncSession, tenant_id: str) -> dict:
    """按当前账务计算应缴税额，返回 summary_card。"""
    from ..models import Tenant
    from . import tax_service

    dash = await get_dashboard(db, tenant_id, _current_period())
    tenant = await db.get(Tenant, tenant_id)
    tax_type = tenant.tax_type if tenant else "small"

    vat = tax_service.calc_vat(tax_type, dash["revenue"])
    surcharge = tax_service.calc_surcharge(vat, tax_type)
    cit = tax_service.calc_cit(dash["net_profit"])
    total = vat + surcharge + cit

    return {
        "role": "agent",
        "content_type": "summary_card",
        "content": "本期应缴税费",
        "payload": {
            "title": "税务概览",
            "rows": [
                {"label": "增值税", "sub": f"¥{vat:,.2f}"},
                {"label": "附加税", "sub": f"¥{surcharge:,.2f}"},
                {"label": "企业所得税", "sub": f"¥{cit:,.2f}"},
                {"label": "合计", "sub": f"¥{total:,.2f}"},
            ],
        },
    }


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
