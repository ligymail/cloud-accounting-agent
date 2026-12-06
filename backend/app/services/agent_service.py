"""Agent 对话服务：多轮上下文管理 + 结构化卡片输出（LLM 可插拔）。"""
import calendar
import json
import logging
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import (
    Account,
    AccountingPeriod,
    AgentConversation,
    AgentMessage,
    Payroll,
    SourceDocument,
    TaxRisk,
    Tenant,
    Voucher,
    VoucherEntry,
    VoucherEvidenceException,
)
from ..seed import STANDARD_ACCOUNTS
from .report_service import get_dashboard
from .skill_service import build_skill_context
from .tax_service import calc_cit, calc_iit, calc_surcharge, calc_vat_quarter

_CARD_TYPES = {"text", "kpi_card", "summary_card", "confirm_card"}
logger = logging.getLogger("uvicorn.error")


def _reply_visible(reply: dict) -> bool:
    """回复必须有可见文字或卡片内容，避免模型返回空白导致界面像没回复。"""
    return bool((reply.get("content") or "").strip() or reply.get("payload"))

_GLOSSARY: dict[str, dict[str, str]] = {
    "应收账款": {
        "plain": "客户已经拿了货或用了服务，但钱还没付给你。",
        "example": "给客户开了 1 万元发票、对方还没付款，这 1 万元就是应收账款。",
    },
    "应付账款": {
        "plain": "你已经收到货或服务，但钱还没付给供应商。",
        "example": "收到供应商 8000 元发票但还没付款，这 8000 元就是应付账款。",
    },
    "营业收入": {
        "plain": "你正常卖货、提供服务收到的钱。",
        "example": "本月给客户开票 5 万元，营业收入就是 5 万元（不含税部分）。",
    },
    "主营业务成本": {
        "plain": "为了做成这些生意，直接花掉的进货或生产成本。",
        "example": "卖出一批货，进货花了 2 万元，这 2 万元就是主营业务成本。",
    },
    "管理费用": {
        "plain": "房租、办公、差旅、工资等日常经营开销。",
        "example": "支付办公室房租 6000 元，记入管理费用。",
    },
    "净利润": {
        "plain": "收入扣掉成本、费用和税费后，真正赚到的钱。",
        "example": "收入 10 万、成本费用 8 万、税费 0.5 万，净利润就是 1.5 万。",
    },
    "现金流": {
        "plain": "公司账上实际收到和付出去的钱，不等于利润。",
        "example": "客户欠你 1 万但还没付，利润有了，现金流却没增加。",
    },
    "增值税": {
        "plain": "对商品或服务增值部分交的税，小规模纳税人通常按 1% 征收。",
        "example": "小规模纳税人季度收入 30 万以内，通常免征增值税。",
    },
    "企业所得税": {
        "plain": "公司赚了钱后按利润交的税，小微企业有优惠。",
        "example": "小微企业年应纳税所得额 300 万以内，实际税负通常按 5% 计算。",
    },
    "个人所得税": {
        "plain": "发给员工的工资达到起征点后，由公司代扣代缴的税。",
        "example": "员工月薪 1 万元，公司发工资时会代扣个人社保和个税。",
    },
    "社保": {
        "plain": "养老、医疗、失业、工伤、生育五项保险，公司和个人都要交。",
        "example": "发工资时扣个人部分，同时公司还要承担单位部分。",
    },
    "折旧": {
        "plain": "电脑、设备等固定资产用久了会变旧，把成本分摊到每个月。",
        "example": "电脑 6000 元用 3 年，每月折旧约 167 元。",
    },
    "摊销": {
        "plain": "房租、软件等一次性付了很久的费用，按月分摊到成本里。",
        "example": "一次付一年房租 12 万，每月摊销 1 万元。",
    },
    "预收账款": {
        "plain": "客户先把钱付给你，但货或服务还没交付。",
        "example": "客户先付 2 万元定金，货还没发，这 2 万元就是预收账款。",
    },
    "预付账款": {
        "plain": "你先付钱给供应商，但货或服务还没收到。",
        "example": "先付一年房租 12 万，按月摊销前属于预付账款。",
    },
    "计提": {
        "plain": "费用已经发生但还没付钱，先把它记进当月账里。",
        "example": "本月工资下月才发，月底先计提工资。",
    },
    "结转": {
        "plain": "月末把收入、费用汇总到利润里，算出这个月赚了多少。",
        "example": "月底把收入 10 万、费用 8 万结转到本年利润。",
    },
    "发票": {
        "plain": "税务认可的收付款凭证；开给客户叫销项，收到供应商叫进项。",
        "example": "给客户开票产生销项，收到供应商发票产生进项。",
    },
}

_GLOSSARY_RE = re.compile(r"(什么是|是什么|啥意思|什么意思|怎么理解|解释一下|解释|名词)")


def _glossary_reply(message: str) -> dict | None:
    """识别「什么是XX」类问题，用白话解释术语。"""
    if not _GLOSSARY_RE.search(message):
        return None
    for term, item in _GLOSSARY.items():
        if term in message:
            return {
                "role": "agent",
                "content_type": "summary_card",
                "content": f"{term}：{item['plain']}",
                "payload": {
                    "title": f"{term}是什么意思",
                    "rows": [
                        {"label": "一句话解释", "sub": item["plain"]},
                        {"label": "举个例子", "sub": item["example"]},
                    ],
                },
            }
    return None


def _glossary_context(message: str) -> str:
    if not _GLOSSARY_RE.search(message):
        return ""
    matched = [(term, item) for term, item in _GLOSSARY.items() if term in message][:3]
    if not matched:
        return ""
    lines = ["\n\n【老板术语库】回答术语问题时，先用一句白话解释，再给一个经营场景例子："]
    for term, item in matched:
        lines.append(f"- {term}：{item['plain']} 例：{item['example']}")
    return "\n".join(lines)

_SALARY_PAY_RE = re.compile(r"(发放?工资|支付工资|工资发放|发薪)")
_SALARY_ACCRUE_RE = re.compile(r"(计提工资|工资计提)")
_CAPITAL_RE = re.compile(r"(注册资本|注册资金|实收资本|资本金|投资款|股东出资|出资款)")
_QUESTION_RE = re.compile(r"(怎么|如何|为什么|分录|计算|多少|哪些|政策|吗|呢|\?)")
_AMOUNT_RE = re.compile(r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(万|千)?\s*(?:元|块)?")


async def chat(
    db: AsyncSession,
    tenant_id: str,
    message: str,
    conversation_id: str | None = None,
) -> dict:
    """处理一条用户消息，返回对话与最新响应。"""
    # 1. 获取或创建会话（校验会话归属，防止跨企业串用）
    conv = None
    if conversation_id:
        conv = await db.get(AgentConversation, conversation_id)
        if conv is not None and conv.tenant_id != tenant_id:
            conv = None
    if conv is None:
        conv = AgentConversation(tenant_id=tenant_id)
        db.add(conv)
        await db.flush()

    # 2. 加载历史（多轮上下文）
    history = await _load_history(db, conv.id)

    # 3. 保存用户消息
    db.add(AgentMessage(conversation_id=conv.id, role="user", content=message))

    # 4. 生成回复：明确记账指令先生成确认卡，用户确认后才落账
    replies = await _prepare_bookkeep(db, tenant_id, message)
    if replies is None:
        replies = await _generate_reply(db, tenant_id, message, history)

    # 模型偶尔会返回空白内容，此时改用规则引擎兜底，避免用户看到“没有回复”
    replies = [r for r in replies if _reply_visible(r)]
    if not replies:
        try:
            replies = await _mock_reply(db, tenant_id, message)
        except Exception:
            logger.exception("规则引擎兜底失败")
            replies = []
        replies = [r for r in replies if _reply_visible(r)]
    if not replies:
        replies = [
            {
                "role": "agent",
                "content_type": "text",
                "content": "抱歉，我这次没有生成有效回答。你可以换个说法，或问我：这个月赚多少 / 要交多少税 / 有什么风险。",
                "payload": None,
            }
        ]

    # 5. 保存回复
    saved_replies = await _save_replies(db, conv.id, replies)
    await db.commit()

    return {
        "conversation_id": conv.id,
        "messages": [
            {"role": "user", "content_type": "text", "content": message, "payload": None},
            *saved_replies,
        ],
    }


async def _save_replies(
    db: AsyncSession, conversation_id: str, replies: list[dict]
) -> list[dict]:
    rows: list[tuple[dict, AgentMessage]] = []
    for reply in replies:
        message = AgentMessage(
            conversation_id=conversation_id,
            role="agent",
            content_type=reply.get("content_type", "text"),
            content=reply.get("content"),
            payload=reply.get("payload"),
        )
        db.add(message)
        rows.append((reply, message))
    await db.flush()
    return [{**reply, "id": message.id} for reply, message in rows]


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


def _extract_amount(message: str) -> Decimal | None:
    """从消息中提取金额，支持 15000 / 1.5万 / 1万5千 / 带千分位。"""
    cleaned = re.sub(r"\d{1,2}\s*月\s*\d{1,2}\s*日", " ", message)
    combined = re.search(
        r"([0-9][0-9,]*(?:\.[0-9]+)?)\s*万\s*([0-9]+(?:\.[0-9]+)?)\s*千", cleaned
    )
    if combined:
        value = Decimal(combined.group(1).replace(",", "")) * 10000 + Decimal(
            combined.group(2)
        ) * 1000
        return value.quantize(Decimal("0.01"))

    best: Decimal | None = None
    for match in _AMOUNT_RE.finditer(cleaned):
        raw = match.group(1).replace(",", "")
        try:
            value = Decimal(raw)
        except (InvalidOperation, ValueError):
            continue
        unit = match.group(2)
        if unit == "万":
            value *= 10000
        elif unit == "千":
            value *= 1000
        if Decimal("100") <= value <= Decimal("100000000"):
            best = value if best is None else max(best, value)
    return best.quantize(Decimal("0.01")) if best is not None else None


def _next_voucher_no(existing: set[str], period: str) -> str:
    base = f"记-{period.replace('-', '')}-"
    seq = 1
    while f"{base}{seq:03d}" in existing:
        seq += 1
    return f"{base}{seq:03d}"


_PERSONAL_SOCIAL_RATE = Decimal("0.105")  # 养老8% + 医疗2% + 失业0.5%
_SOCIAL_FIXED = Decimal("3")  # 大病医疗固定 3 元
_EMPLOYER_SOCIAL_RATE = Decimal("0.267")  # 养老16% + 医疗9.8% + 失业0.5% + 工伤0.4%


def _extract_date(message: str) -> date:
    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", message)
    if match:
        try:
            return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            pass
    match = re.search(r"(\d{1,2})\s*月\s*(\d{1,2})\s*日", message)
    if match:
        try:
            return date(date.today().year, int(match.group(1)), int(match.group(2)))
        except ValueError:
            pass
    return date.today()


def _month_end(day: date) -> date:
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])


def _salary_breakdown(gross: Decimal) -> dict:
    personal = (gross * _PERSONAL_SOCIAL_RATE + _SOCIAL_FIXED).quantize(Decimal("0.01"))
    employer = (gross * _EMPLOYER_SOCIAL_RATE).quantize(Decimal("0.01"))
    taxable = (gross - Decimal("5000") - personal).quantize(Decimal("0.01"))
    iit = calc_iit(taxable)
    net = (gross - personal - iit).quantize(Decimal("0.01"))
    return {
        "personal": personal,
        "employer": employer,
        "taxable": taxable,
        "iit": iit,
        "net": net,
    }


def _extract_customer(message: str) -> str:
    match = re.search(
        r"(?:对方(?:公司)?(?:是|为)?|给|向)\s*([\u4e00-\u9fa5A-Za-z0-9]{2,20}?)(?:开|开具|开票|回款|，|,|。|\s|$)",
        message,
    )
    if match and match.group(1) not in ("我", "公司", "对方"):
        return match.group(1)
    match = re.search(
        r"(中科院|[\u4e00-\u9fa5]{2,10}(?:公司|集团|研究院|大学|医院))", message
    )
    return match.group(1) if match else "未指定客户"


def _extract_supplier(message: str) -> str:
    patterns = (
        r"收到\s*([\u4e00-\u9fa5A-Za-z0-9]{2,20}?)\s*的?\s*发票",
        r"供应商\s*([\u4e00-\u9fa5A-Za-z0-9]{2,20}?)\s*(?:的|开具|开|货款|，|,|。|\s|$)",
        r"欠\s*([\u4e00-\u9fa5A-Za-z0-9]{2,20}?)\s*货款",
    )
    for pattern in patterns:
        match = re.search(pattern, message)
        if match:
            name = match.group(1).strip()
            if name and name not in ("货款", "发票", "供应商", "我", "公司"):
                return name
    return "未指定供应商"


def _money(value: Decimal) -> str:
    return f"{value:,.2f}"


_ACCOUNT_SPECS = {code: (name, cat, direction) for code, name, cat, direction in STANDARD_ACCOUNTS}
_ACCOUNT_SPECS.update(
    {
        "1602": ("累计折旧", "asset", "credit"),
        "1702": ("累计摊销", "asset", "credit"),
        "6111": ("其他收益", "pnl", "credit"),
        "6801": ("所得税费用", "pnl", "debit"),
    }
)


def _account_code_of(token: str) -> str | None:
    raw = (token or "").strip()
    base = re.split(r"[—\-－/]", raw)[0].strip()
    for code, (name, _, _) in _ACCOUNT_SPECS.items():
        if raw == code or raw == name or base == name:
            return code
    return None


async def _resolve_account(db: AsyncSession, tenant_id: str, token: str) -> Account | None:
    code = _account_code_of(token)
    if code:
        acc = (
            await db.execute(
                select(Account).where(
                    Account.tenant_id == tenant_id, Account.code == code
                )
            )
        ).scalar_one_or_none()
        if acc:
            return acc
        name, cat, direction = _ACCOUNT_SPECS[code]
        acc = Account(
            tenant_id=tenant_id,
            code=code,
            name=name,
            category=cat,
            direction=direction,
            is_system=True,
        )
        db.add(acc)
        await db.flush()
        return acc
    base = re.split(r"[—\-－/]", (token or "").strip())[0].strip()
    if not base:
        return None
    return (
        await db.execute(
            select(Account).where(Account.tenant_id == tenant_id, Account.name == base)
        )
    ).scalar_one_or_none()


async def _parse_explicit_entries(
    db: AsyncSession, tenant_id: str, message: str
) -> list[tuple[str, str, Decimal, str]] | None:
    """解析「借 科目 金额 / 贷 科目 金额」形式的显式分录。"""
    if "借" not in message or "贷" not in message:
        return None
    matches = list(
        re.finditer(
            r"(借|贷)\s*[：:]?\s*([^\s，,；;0-9]{2,20}?)\s*[¥￥]?\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
            message,
        )
    )
    if len(matches) < 2:
        return None
    entries: list[tuple[str, str, Decimal, str]] = []
    debit = Decimal("0")
    credit = Decimal("0")
    for m in matches:
        direction = "debit" if m.group(1) == "借" else "credit"
        token = m.group(2).strip()
        try:
            value = Decimal(m.group(3).replace(",", "")).quantize(Decimal("0.01"))
        except (InvalidOperation, ValueError):
            return None
        acc = await _resolve_account(db, tenant_id, token)
        if not acc:
            return None
        entries.append((acc.code, direction, value, acc.name))
        if direction == "debit":
            debit += value
        else:
            credit += value
    if debit != credit or debit <= 0:
        return None
    return entries


def _month_count(message: str) -> int:
    compact = message.replace(" ", "")
    m = re.search(r"(\d+)\s*个月", compact)
    if m:
        return max(1, min(120, int(m.group(1))))
    if any(k in compact for k in ("一个季度", "一季度", "Q1", "Q2", "Q3", "Q4", "季度")):
        return 3
    if any(k in compact for k in ("半年", "6个月")):
        return 6
    if any(k in compact for k in ("一年", "12个月")):
        return 12
    return 1


def _labeled_amount(message: str, labels: tuple[str, ...]) -> Decimal | None:
    for label in labels:
        m = re.search(
            rf"{label}\s*[：:]?\s*[¥￥]?\s*([0-9][0-9,]*(?:\.[0-9]+)?)",
            message,
        )
        if m:
            try:
                return Decimal(m.group(1).replace(",", "")).quantize(Decimal("0.01"))
            except (InvalidOperation, ValueError):
                return None
    return None


def _voucher_detail(
    summary: str,
    when: date,
    entries: list[tuple[str, str, Decimal]],
    total: Decimal,
) -> dict:
    return {
        "summary": summary,
        "date": when.isoformat(),
        "entries": [
            {"direction": direction, "account": account, "amount": _money(value)}
            for direction, account, value in entries
        ],
        "total": _money(total),
    }


async def _account_net(db: AsyncSession, tenant_id: str, code: str) -> Decimal:
    rows = (
        await db.execute(
            select(VoucherEntry)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(Voucher.tenant_id == tenant_id, Account.code == code)
        )
    ).scalars().all()
    total = sum(
        (e.amount if e.direction == "debit" else -e.amount for e in rows),
        Decimal("0"),
    )
    return total.quantize(Decimal("0.01"))


async def _period_account_nets(
    db: AsyncSession, tenant_id: str, period: str, codes: list[str]
) -> dict[str, Decimal]:
    rows = (
        await db.execute(
            select(VoucherEntry)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Voucher.period == period,
                Account.code.in_(codes),
            )
        )
    ).scalars().all()
    result = {code: Decimal("0") for code in codes}
    for e in rows:
        result[e.account.code] = result.get(e.account.code, Decimal("0")) + (
            e.amount if e.direction == "debit" else -e.amount
        )
    return {k: v.quantize(Decimal("0.01")) for k, v in result.items()}


async def _prepare_bookkeep(
    db: AsyncSession, tenant_id: str, message: str
) -> list[dict] | None:
    """识别记账指令，返回待确认卡；用户确认后才生成凭证。"""
    amount = _extract_amount(message)
    when = _extract_date(message)

    # 显式分录：借 科目 金额 / 贷 科目 金额（可多借多贷）
    explicit = await _parse_explicit_entries(db, tenant_id, message)
    if explicit:
        summary_match = re.search(r"摘要\s*[：:]\s*([^，,。\n]+)", message)
        summary = summary_match.group(1).strip() if summary_match else "手工凭证"
        debit_total = sum(v for _, d, v, _ in explicit if d == "debit")
        credit_total = sum(v for _, d, v, _ in explicit if d == "credit")
        rows = [
            {"label": "摘要", "sub": summary},
            {"label": "借方合计", "sub": f"¥{_money(debit_total)}"},
            {"label": "贷方合计", "sub": f"¥{_money(credit_total)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        detail = [
            ("借" if d == "debit" else "贷", name, value)
            for _, d, value, name in explicit
        ]
        vouchers = [_voucher_detail(summary, when, detail, debit_total)]
        return [
            _confirm_card(
                "确认记账凭证",
                rows,
                {
                    "type": "entries",
                    "summary": summary,
                    "date": when.isoformat(),
                    "entries": [
                        {"code": code, "direction": d, "amount": str(value), "summary": name}
                        for code, d, value, name in explicit
                    ],
                },
                vouchers,
            )
        ]

    # 缴纳社保：优先按已计提的单位/个人社保余额结算
    if ("社保" in message or "五险" in message) and "工资" not in message and any(
        k in message for k in ("缴纳", "交", "扣缴", "支付")
    ):
        personal = (-await _account_net(db, tenant_id, "2241")).quantize(Decimal("0.01"))
        employer = (-await _account_net(db, tenant_id, "2211")).quantize(Decimal("0.01"))
        if personal <= 0 and employer <= 0:
            totals = await _payroll_totals(db, tenant_id, when.strftime("%Y-%m"))
            personal, employer = totals["personal"], totals["employer"]
        if personal <= 0 and employer <= 0:
            return [
                _text(
                    "没有找到已计提的社保金额，请告诉我实际缴纳总额，"
                    "例如「缴纳社保 12000 元」，或先在工资模块计提。"
                )
            ]
        total = (personal + employer).quantize(Decimal("0.01"))
        rows = [
            {"label": "单位社保", "sub": f"¥{_money(employer)}"},
            {"label": "个人社保", "sub": f"¥{_money(personal)}"},
            {"label": "合计缴纳", "sub": f"¥{_money(total)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "缴纳社保",
                when,
                [
                    ("借", "应付职工薪酬", employer),
                    ("借", "其他应付款", personal),
                    ("贷", "银行存款", total),
                ],
                total,
            )
        ]
        return [
            _confirm_card(
                "确认缴纳社保",
                rows,
                {
                    "type": "social_payment",
                    "personal": str(personal),
                    "employer": str(employer),
                    "date": when.isoformat(),
                },
                vouchers,
            )
        ]

    # 计提单位社保（不含工资发放）
    if ("社保" in message or "五险" in message) and "工资" not in message and "计提" in message:
        if amount is None:
            return [_text("请告诉我单位社保计提金额，例如「计提7月社保单位部分12000元」。")]
        rows = [
            {"label": "单位社保", "sub": f"¥{_money(amount)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "计提单位社保",
                when,
                [
                    ("借", "管理费用", amount),
                    ("贷", "应付职工薪酬", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认计提单位社保",
                rows,
                {"type": "social_accrue", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 工资计提（只生成计提凭证）
    if ("工资" in message or "薪资" in message) and "计提" in message and not any(
        k in message for k in ("发放", "发工资", "支付工资")
    ):
        if amount is None:
            return [_text("请告诉我工资金额，例如「7月20日计提7月工资60000元」。")]
        rows = [
            {"label": "应发工资", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 管理费用 / 贷 应付职工薪酬"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "计提工资",
                when,
                [
                    ("借", "管理费用", amount),
                    ("贷", "应付职工薪酬", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认工资计提",
                rows,
                {"type": "salary_accrue", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 工资发放（代扣个人社保与个税）
    if ("工资" in message or "薪资" in message or "发薪" in message) and any(
        k in message for k in ("发放", "发工资", "支付工资", "发薪")
    ):
        if amount is None:
            return [_text("请告诉我工资金额，例如「7月25日发放工资60000元」。")]
        fallback = _salary_breakdown(amount)
        personal = _labeled_amount(
            message, ("个人社保", "社保个人", "代扣社保", "代扣个人社保")
        ) or fallback["personal"]
        iit = _labeled_amount(message, ("个人所得税", "个税", "代扣个税")) or fallback["iit"]
        net = _labeled_amount(message, ("实发工资", "实发")) or (amount - personal - iit)
        net = (amount - personal - iit).quantize(Decimal("0.01"))
        rows = [
            {"label": "应发工资", "sub": f"¥{_money(amount)}"},
            {"label": "个人社保", "sub": f"¥{_money(personal)}"},
            {"label": "个人所得税", "sub": f"¥{_money(iit)}"},
            {"label": "实发工资", "sub": f"¥{_money(net)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "发放工资",
                when,
                [
                    ("借", "应付职工薪酬", amount),
                    ("贷", "银行存款", net),
                    ("贷", "其他应付款", personal),
                    ("贷", "应交税费", iit),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认工资发放",
                rows,
                {
                    "type": "salary_pay",
                    "gross": str(amount),
                    "personal": str(personal),
                    "iit": str(iit),
                    "net": str(net),
                    "date": when.isoformat(),
                },
                vouchers,
            )
        ]

    # 实收资本到账
    if _CAPITAL_RE.search(message):
        if amount is None:
            return [_text("请告诉我注册资本到账金额，例如「12月10日注册资本100000元到账」。")]
        rows = [
            {"label": "摘要", "sub": "实收资本到账"},
            {"label": "借", "sub": f"银行存款 ¥{_money(amount)}"},
            {"label": "贷", "sub": f"实收资本 ¥{_money(amount)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "实收资本到账",
                when,
                [
                    ("借", "银行存款", amount),
                    ("贷", "实收资本", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认实收资本入账",
                rows,
                {"type": "capital", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 房租摊销（只生成摊销凭证）
    if "摊销" in message and any(k in message for k in ("房租", "租金")):
        if amount is None:
            return [_text("请告诉我本月房租摊销金额，例如「7月31日摊销房租12000元」。")]
        rows = [
            {"label": "摊销金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 管理费用 / 贷 预付账款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "房租摊销",
                when,
                [
                    ("借", "管理费用", amount),
                    ("贷", "预付账款", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认房租摊销",
                rows,
                {"type": "rent_amort", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 房租：预付 + 当月摊销
    if any(k in message for k in ("房租", "租金")):
        if amount is None:
            return [_text("请告诉我房租金额与租期，例如「12月11日房租30000元，是12个月的房租」。")]
        months = _month_count(message)
        amort = (amount / Decimal(months)).quantize(Decimal("0.01"))
        rows = [
            {"label": "房租总额", "sub": f"¥{_money(amount)}"},
            {"label": "租期", "sub": f"{months} 个月"},
            {"label": "本月摊销", "sub": f"¥{_money(amort)}"},
            {"label": "付款日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "预付房租",
                when,
                [
                    ("借", "预付账款", amount),
                    ("贷", "银行存款", amount),
                ],
                amount,
            ),
            _voucher_detail(
                "房租摊销",
                _month_end(when),
                [
                    ("借", "管理费用", amort),
                    ("贷", "预付账款", amort),
                ],
                amort,
            ),
        ]
        return [
            _confirm_card(
                "确认房租入账",
                rows,
                {
                    "type": "rent",
                    "amount": str(amount),
                    "months": months,
                    "date": when.isoformat(),
                    "amort_date": _month_end(when).isoformat(),
                },
                vouchers,
            )
        ]

    # 固定资产采购
    if (
        any(k in message for k in ("电脑", "设备", "固定资产"))
        and any(k in message for k in ("购买", "采购", "买"))
        and amount is not None
    ):
        rows = [
            {"label": "资产名称", "sub": "电脑（固定资产）"},
            {"label": "金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 固定资产 / 贷 银行存款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "购买固定资产",
                when,
                [
                    ("借", "固定资产", amount),
                    ("贷", "银行存款", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认固定资产入账",
                rows,
                {"type": "equipment", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 计提折旧
    if "折旧" in message and "计提" in message and amount is not None:
        rows = [
            {"label": "折旧金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 管理费用 / 贷 累计折旧"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "计提折旧",
                when,
                [("借", "管理费用", amount), ("贷", "累计折旧", amount)],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认计提折旧",
                rows,
                {"type": "depreciation", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 提取现金备用
    if any(k in message for k in ("提现", "取现", "提取现金")) and amount is not None:
        rows = [
            {"label": "提现金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 库存现金 / 贷 银行存款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "提取现金",
                when,
                [("借", "库存现金", amount), ("贷", "银行存款", amount)],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认提取现金",
                rows,
                {"type": "withdraw", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 缴纳税费
    if (
        any(k in message for k in ("缴纳", "交"))
        and any(k in message for k in ("增值税", "附加税", "个人所得税", "个税", "所得税", "税款", "税费"))
        and amount is not None
    ):
        rows = [
            {"label": "缴税金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 应交税费 / 贷 银行存款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "缴纳税费",
                when,
                [("借", "应交税费", amount), ("贷", "银行存款", amount)],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认缴纳税费",
                rows,
                {"type": "tax_payment", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 支付供应商货款
    if (
        any(k in message for k in ("支付", "付"))
        and any(k in message for k in ("货款", "供应商"))
        and "客户" not in message
        and "回款" not in message
        and amount is not None
    ):
        rows = [
            {"label": "付款金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 应付账款 / 贷 银行存款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "支付供应商货款",
                when,
                [("借", "应付账款", amount), ("贷", "银行存款", amount)],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认支付货款",
                rows,
                {"type": "supplier_payment", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 通用费用/采购（办公用品、服务费、招待、罚款等）
    if (
        amount is not None
        and any(
            k in message
            for k in (
                "办公用品",
                "办公费",
                "服务器",
                "服务费",
                "招待",
                "罚款",
                "违约金",
                "水电",
                "物业",
                "快递",
                "广告",
            )
        )
        and any(k in message for k in ("支付", "报销", "购买", "交"))
        and "发票" not in message
    ):
        expense_name = "管理费用"
        if any(k in message for k in ("罚款", "违约金")):
            expense_name = "营业外支出"
        elif "广告" in message:
            expense_name = "销售费用"
        pay_account = "库存现金" if "现金" in message else "银行存款"
        rows = [
            {"label": "费用类型", "sub": expense_name},
            {"label": "金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": f"借 {expense_name} / 贷 {pay_account}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "费用支出",
                when,
                [("借", expense_name, amount), ("贷", pay_account, amount)],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认费用支出",
                rows,
                {
                    "type": "expense",
                    "amount": str(amount),
                    "expense_account": expense_name,
                    "pay_account": pay_account,
                    "date": when.isoformat(),
                },
                vouchers,
            )
        ]

    # 政府补助
    if any(k in message for k in ("政府补助", "财政补助", "财政拨款")) and amount is not None:
        detail = [("借", "银行存款", amount), ("贷", "营业外收入", amount)]
        entries = [
            {"code": "1002", "direction": "debit", "amount": str(amount), "summary": "政府补助"},
            {"code": "6301", "direction": "credit", "amount": str(amount), "summary": "政府补助"},
        ]
        rows = [
            {"label": "补助金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 银行存款 / 贷 营业外收入"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认政府补助入账",
                rows,
                {"type": "entries", "summary": "政府补助", "date": when.isoformat(), "entries": entries},
                [_voucher_detail("政府补助", when, detail, amount)],
            )
        ]

    # 预收账款
    if any(k in message for k in ("预收", "合同负债")) and "结转" not in message and amount is not None:
        detail = [("借", "银行存款", amount), ("贷", "预收账款", amount)]
        entries = [
            {"code": "1002", "direction": "debit", "amount": str(amount), "summary": "收到预收款"},
            {"code": "2203", "direction": "credit", "amount": str(amount), "summary": "预收账款"},
        ]
        rows = [
            {"label": "预收金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 银行存款 / 贷 预收账款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认预收款入账",
                rows,
                {"type": "entries", "summary": "收到预收款", "date": when.isoformat(), "entries": entries},
                [_voucher_detail("收到预收款", when, detail, amount)],
            )
        ]

    # 计提税金及附加 / 印花税
    if (
        any(k in message for k in ("税金及附加", "城建税", "教育费附加", "印花税"))
        and "缴纳" not in message
        and amount is not None
    ):
        detail = [("借", "税金及附加", amount), ("贷", "应交税费", amount)]
        entries = [
            {"code": "6403", "direction": "debit", "amount": str(amount), "summary": "税金及附加"},
            {"code": "2221", "direction": "credit", "amount": str(amount), "summary": "应交税费"},
        ]
        rows = [
            {"label": "计提金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 税金及附加 / 贷 应交税费"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认计提税金及附加",
                rows,
                {"type": "entries", "summary": "计提税金及附加", "date": when.isoformat(), "entries": entries},
                [_voucher_detail("计提税金及附加", when, detail, amount)],
            )
        ]

    # 结转收入
    if "结转" in message and "收入" in message:
        period = when.strftime("%Y-%m")
        nets = await _period_account_nets(
            db, tenant_id, period, ["6001", "6051", "6301", "6111"]
        )
        entries = []
        detail = []
        total = Decimal("0")
        for code, net in nets.items():
            if net < 0:
                value = (-net).quantize(Decimal("0.01"))
                entries.append(
                    {"code": code, "direction": "debit", "amount": str(value), "summary": "结转收入"}
                )
                detail.append(("借", _ACCOUNT_SPECS.get(code, (code,))[0], value))
                total += value
        if total <= 0:
            return [_text("本期没有可结转的收入。")]
        entries.append(
            {"code": "4103", "direction": "credit", "amount": str(total), "summary": "结转本年利润"}
        )
        detail.append(("贷", "本年利润", total))
        rows = [
            {"label": "结转收入", "sub": f"¥{_money(total)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认结转收入",
                rows,
                {"type": "entries", "summary": "结转收入", "date": when.isoformat(), "entries": entries},
                [_voucher_detail("结转收入", when, detail, total)],
            )
        ]

    # 结转费用
    if "结转" in message and any(k in message for k in ("费用", "成本")):
        period = when.strftime("%Y-%m")
        nets = await _period_account_nets(
            db, tenant_id, period, ["6401", "6403", "6601", "6602", "6603", "6711", "6801"]
        )
        entries = []
        detail = []
        total = Decimal("0")
        for code, net in nets.items():
            if net > 0:
                value = net.quantize(Decimal("0.01"))
                entries.append(
                    {"code": code, "direction": "credit", "amount": str(value), "summary": "结转费用"}
                )
                detail.append(("贷", _ACCOUNT_SPECS.get(code, (code,))[0], value))
                total += value
        if total <= 0:
            return [_text("本期没有可结转的费用。")]
        entries.append(
            {"code": "4103", "direction": "debit", "amount": str(total), "summary": "结转本年利润"}
        )
        detail.append(("借", "本年利润", total))
        rows = [
            {"label": "结转费用", "sub": f"¥{_money(total)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认结转费用",
                rows,
                {"type": "entries", "summary": "结转费用", "date": when.isoformat(), "entries": entries},
                [_voucher_detail("结转费用", when, detail, total)],
            )
        ]

    # 收到供应商发票 / 欠供应商货款：采购入账（可已付或未付）
    if amount is not None and (
        re.search(r"收到.{0,20}发票", message)
        or any(k in message for k in ("进项发票", "采购发票"))
        or ("供应商" in message and any(k in message for k in ("欠", "应付")))
    ):
        supplier = _extract_supplier(message)
        paid = any(
            k in message
            for k in ("已付款", "已支付", "已付", "银行支付", "现金支付", "款已付")
        )
        if "广告" in message:
            cost_code, cost_name = "6601", "销售费用"
        elif any(k in message for k in ("办公", "服务", "房租", "物业", "水电")):
            cost_code, cost_name = "6602", "管理费用"
        else:
            cost_code, cost_name = "6401", "主营业务成本"
        pay_account = "库存现金" if "现金" in message else "银行存款"
        if paid:
            detail = [("借", cost_name, amount), ("贷", pay_account, amount)]
        else:
            detail = [("借", cost_name, amount), ("贷", "应付账款", amount)]
        rows = [
            {"label": "供应商", "sub": supplier},
            {"label": "业务内容", "sub": f"采购/费用发票 · {cost_name}"},
            {"label": "价税合计", "sub": f"¥{_money(amount)}"},
            {
                "label": "付款状态",
                "sub": f"已付款 · {pay_account}" if paid else "未付款 · 记入欠供应商",
            },
            {"label": "日期", "sub": when.isoformat()},
        ]
        return [
            _confirm_card(
                "确认采购发票入账",
                rows,
                {
                    "type": "purchase_invoice",
                    "amount": str(amount),
                    "supplier": supplier,
                    "cost_code": cost_code,
                    "cost_name": cost_name,
                    "paid": paid,
                    "pay_account": pay_account,
                    "date": when.isoformat(),
                },
                [_voucher_detail(f"采购发票：{supplier}", when, detail, amount)],
            )
        ]

    # 销售开票：价税分离；已收款计银行存款，未收款计应收账款
    if (
        any(k in message for k in ("开票", "开发票", "销售", "销售收入"))
        or ("发票" in message and any(k in message for k in ("开", "给", "向")))
    ) and "回款" not in message and "收到" not in message:
        if amount is None:
            return [_text("请告诉我开票金额，例如「12月15日给中科院开产品服务费发票150000元」。")]
        tenant = await db.get(Tenant, tenant_id)
        rate = Decimal("0.13") if tenant and tenant.tax_type == "general" else Decimal("0.01")
        if "免税" in message:
            vat = Decimal("0.00")
        else:
            vat = (amount * rate / (Decimal("1") + rate)).quantize(Decimal("0.01"))
        revenue = (amount - vat).quantize(Decimal("0.01"))
        paid = any(k in message for k in ("款已收", "已收款", "收到款", "已到账", "款已到"))
        customer = _extract_customer(message)
        item_match = re.search(r"(?:开|开具)([^，,。]*?)发票", message)
        item = item_match.group(1).strip() if item_match else "产品服务费"
        debit_account = "银行存款" if paid else "应收账款"
        detail = [
            ("借", debit_account, amount),
            ("贷", "主营业务收入", revenue),
        ]
        if vat > 0:
            detail.append(("贷", "应交税费", vat))
        rows = [
            {"label": "客户", "sub": customer},
            {"label": "项目", "sub": item},
            {"label": "价税合计", "sub": f"¥{_money(amount)}"},
            {"label": "增值税", "sub": f"¥{_money(vat)}（征收率 {rate * 100:g}%）"},
            {"label": "确认收入", "sub": f"¥{_money(revenue)}"},
            {"label": "收款方式", "sub": "已收款 · 银行存款" if paid else "未收款 · 应收账款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(f"销售开票：{customer}", when, detail, amount)
        ]
        return [
            _confirm_card(
                "确认销售开票",
                rows,
                {
                    "type": "sale",
                    "gross": str(amount),
                    "revenue": str(revenue),
                    "vat": str(vat),
                    "paid": paid,
                    "customer": customer,
                    "item": item,
                    "date": when.isoformat(),
                },
                vouchers,
            )
        ]

    # 客户回款
    if (
        any(k in message for k in ("回款", "收款", "收到", "到账"))
        and any(k in message for k in ("货款", "回款", "收款", "到账", "应收", "服务费"))
        and "工资" not in message
    ):
        if amount is None:
            amount = await _account_net(db, tenant_id, "1122")
        if amount <= 0:
            return [_text("当前没有应收余额可核销，请先确认销售开票。")]
        customer = _extract_customer(message)
        rows = [
            {"label": "客户", "sub": customer},
            {"label": "回款金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 银行存款 / 贷 应收账款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                f"客户回款：{customer}",
                when,
                [
                    ("借", "银行存款", amount),
                    ("贷", "应收账款", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认客户回款",
                rows,
                {
                    "type": "receipt",
                    "amount": str(amount),
                    "customer": customer,
                    "date": when.isoformat(),
                },
                vouchers,
            )
        ]

    # 费用报销
    if any(k in message for k in ("报销", "火车票", "差旅")) and amount is not None:
        rows = [
            {"label": "费用类型", "sub": "差旅费（火车票）"},
            {"label": "报销金额", "sub": f"¥{_money(amount)}"},
            {"label": "分录", "sub": "借 管理费用 / 贷 银行存款"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "费用报销",
                when,
                [
                    ("借", "管理费用", amount),
                    ("贷", "银行存款", amount),
                ],
                amount,
            )
        ]
        return [
            _confirm_card(
                "确认费用报销",
                rows,
                {"type": "travel", "amount": str(amount), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 企业所得税
    if "企业所得税" in message:
        period = when.strftime("%Y-%m")
        dash = await get_dashboard(db, tenant_id, period)
        tax_expense = await _account_net(db, tenant_id, "6403")
        profit = (
            dash["revenue"] - (dash["expense"] - tax_expense)
        ).quantize(Decimal("0.01"))
        cit = amount if amount is not None else calc_cit(profit)
        if cit <= 0:
            return [_text("本期没有应纳税所得额，无需计提企业所得税。")]
        rows = [
            {"label": "利润总额", "sub": f"¥{_money(profit)}"},
            {"label": "适用税率", "sub": "小微企业 5%"},
            {"label": "应纳企业所得税", "sub": f"¥{_money(cit)}"},
            {"label": "日期", "sub": when.isoformat()},
        ]
        vouchers = [
            _voucher_detail(
                "计提企业所得税",
                when,
                [
                    ("借", "所得税费用", cit),
                    ("贷", "应交税费", cit),
                ],
                cit,
            )
        ]
        return [
            _confirm_card(
                "确认企业所得税计提",
                rows,
                {"type": "cit", "amount": str(cit), "date": when.isoformat()},
                vouchers,
            )
        ]

    # 税务问题不在这里用关键词判断，统一交给 LLM 识别后返回 tax_card
    return None


_IMPACT_ASSET = {
    "银行存款": "现金",
    "库存现金": "现金",
    "应收账款": "客户欠款",
    "其他应收款": "客户欠款",
    "预付账款": "预付款",
    "固定资产": "固定资产",
}
_IMPACT_LIABILITY = {
    "应付账款": "欠供应商",
    "应付职工薪酬": "应付工资社保",
    "应交税费": "应交税",
    "其他应付款": "代扣款",
    "预收账款": "预收款",
    "合同负债": "预收款",
    "短期借款": "借款",
    "长期借款": "借款",
}
_IMPACT_INCOME = ("主营业务收入", "其他业务收入", "营业外收入", "其他收益", "投资收益")
_IMPACT_EXPENSE = (
    "主营业务成本",
    "其他业务成本",
    "管理费用",
    "销售费用",
    "财务费用",
    "税金及附加",
    "所得税费用",
    "营业外支出",
)
_IMPACT_CONTRA = ("累计折旧", "累计摊销")
_IMPACT_EQUITY = {"实收资本": "老板投入", "本年利润": "利润", "利润分配": "利润"}
_IMPACT_ORDER = [
    "现金", "收入", "成本费用", "客户欠款", "欠供应商", "应付工资社保",
    "应交税", "预收款", "代扣款", "预付款", "固定资产", "折旧摊销",
    "老板投入", "借款", "利润",
]


def _match_prefix(mapping: dict[str, str], name: str) -> str | None:
    for key, label in mapping.items():
        if name.startswith(key):
            return label
    return None


def _impact_line(name: str, direction: str, value: Decimal) -> tuple[str, Decimal] | None:
    """把一条会计分录翻译成老板看得懂的业务影响（带正负金额）。"""
    if any(name.startswith(x) for x in _IMPACT_CONTRA):
        return ("折旧摊销", value if direction == "贷" else -value)
    label = _match_prefix(_IMPACT_ASSET, name)
    if label:
        return (label, value if direction == "借" else -value)
    label = _match_prefix(_IMPACT_LIABILITY, name)
    if label:
        return (label, value if direction == "贷" else -value)
    if any(name.startswith(x) for x in _IMPACT_INCOME):
        return ("收入", value if direction == "贷" else -value)
    if any(name.startswith(x) for x in _IMPACT_EXPENSE):
        return ("成本费用", value if direction == "借" else -value)
    label = _match_prefix(_IMPACT_EQUITY, name)
    if label:
        return (label, value if direction == "贷" else -value)
    return None


def _impact_tone(label: str, delta: Decimal) -> str:
    if label == "现金":
        return "good" if delta > 0 else "bad"
    if label == "收入":
        return "good" if delta > 0 else "bad"
    if label == "成本费用":
        return "bad" if delta > 0 else "good"
    if label in ("客户欠款", "欠供应商", "应付工资社保", "应交税", "预收款", "代扣款"):
        return "good" if delta < 0 else "neutral"
    if label == "老板投入":
        return "good" if delta > 0 else "neutral"
    return "neutral"


def _business_impact(vouchers: list[dict] | None) -> list[dict]:
    totals: dict[str, Decimal] = {}
    for voucher in vouchers or []:
        for entry in voucher.get("entries") or []:
            try:
                value = Decimal(str(entry.get("amount") or "0").replace(",", ""))
            except (InvalidOperation, ValueError):
                continue
            line = _impact_line(
                str(entry.get("account") or ""), str(entry.get("direction") or ""), value
            )
            if line is None:
                continue
            label, delta = line
            totals[label] = totals.get(label, Decimal("0")) + delta
    result: list[dict] = []
    for label in _IMPACT_ORDER:
        delta = totals.get(label, Decimal("0")).quantize(Decimal("0.01"))
        if delta == 0:
            continue
        result.append(
            {
                "label": label,
                "value": f"{'增加' if delta > 0 else '减少'} ¥{abs(delta):,.2f}",
                "tone": _impact_tone(label, delta),
            }
        )
    return result


def _confirm_card(
    title: str,
    rows: list[dict],
    action: dict,
    vouchers: list[dict] | None = None,
) -> dict:
    payload = {
        "title": title,
        "rows": rows,
        "reason": "确认后自动生成会计处理并计入报表",
        "status": "pending",
        "action": action,
    }
    impact = _business_impact(vouchers)
    if impact:
        payload["business_impact"] = impact
    if vouchers:
        payload["vouchers"] = vouchers
    return {
        "role": "agent",
        "content_type": "confirm_card",
        "content": f"{title}，请确认这笔业务。",
        "payload": payload,
    }


async def _create_salary_voucher(
    db: AsyncSession,
    tenant_id: str,
    amount: Decimal,
    accrue: bool,
    voucher_date: date | None = None,
) -> list[dict]:
    if accrue:
        summary = "计提工资"
        entries = [
            ("6602", "debit", amount, "计提工资"),
            ("2211", "credit", amount, "应付职工薪酬"),
        ]
        title = "已记录工资计提"
    else:
        summary = "发放工资"
        entries = [
            ("2211", "debit", amount, "发放工资"),
            ("1002", "credit", amount, "银行存款"),
        ]
        title = "已记录工资发放"
    return await _post_voucher(
        db, tenant_id, summary, entries, title, amount, voucher_date=voucher_date
    )


async def _create_capital_voucher(
    db: AsyncSession, tenant_id: str, amount: Decimal, voucher_date: date | None = None
) -> list[dict]:
    summary = "实收资本到账"
    entries = [
        ("1002", "debit", amount, "实收资本到账"),
        ("4001", "credit", amount, "实收资本"),
    ]
    return await _post_voucher(
        db,
        tenant_id,
        summary,
        entries,
        "已记录实收资本",
        amount,
        skip_if_summary=summary,
        voucher_date=voucher_date,
    )


async def _post_voucher(
    db: AsyncSession,
    tenant_id: str,
    summary: str,
    entries: list[tuple[str, str, Decimal, str]],
    title: str,
    amount: Decimal,
    skip_if_summary: str | None = None,
    voucher_date: date | None = None,
    counterparty: str | None = None,
) -> list[dict]:
    """通用自动凭证：校验科目、生成凭证号、写入分录并返回卡片。"""
    target_date = voucher_date or date.today()
    target_period = target_date.strftime("%Y-%m")
    closed = (
        await db.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period == target_period,
                AccountingPeriod.status == "closed",
            )
        )
    ).scalar_one_or_none()
    if closed:
        return [_text(f"{target_period} 已结账，不能在该期间记账。")]
    codes = sorted({code for code, _, _, _ in entries})
    accounts = {
        acc.code: acc
        for acc in (
            await db.execute(
                select(Account).where(
                    Account.tenant_id == tenant_id, Account.code.in_(codes)
                )
            )
        ).scalars()
    }
    missing = [code for code in codes if code not in accounts]
    if missing:
        return [_text("企业会计科目未初始化，无法自动记账，请先在「我的」中检查账套。")]

    period = target_date.strftime("%Y-%m")

    if skip_if_summary:
        duplicate = (
            await db.execute(
                select(Voucher).where(
                    Voucher.tenant_id == tenant_id,
                    Voucher.period == period,
                    Voucher.summary == skip_if_summary,
                )
            )
        ).scalars().first()
        if duplicate is not None:
            return [
                _text(
                    f"该笔业务本期已记录过（凭证 {duplicate.voucher_no}，摘要：{summary}），"
                    "本次未重复记账。"
                )
            ]

    existing = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == tenant_id, Voucher.period == period
                )
            )
        ).scalars()
    )
    voucher_no = _next_voucher_no(existing, period)

    voucher = Voucher(
        tenant_id=tenant_id,
        voucher_no=voucher_no,
        period=period,
        voucher_date=target_date,
        summary=summary,
        source_type="auto",
        source_ref={"source": "agent_chat", "message": summary},
        confidence=Decimal("95"),
        status="confirmed",
    )
    db.add(voucher)
    await db.flush()
    db.info.setdefault("created_voucher_ids", []).append(voucher.id)

    for line_no, item in enumerate(entries, 1):
        code, direction, value, entry_summary = item[0], item[1], item[2], item[3]
        aux = (
            {"counterparty": counterparty}
            if counterparty and code in ("1122", "1123", "2202", "2203")
            else None
        )
        db.add(
            VoucherEntry(
                voucher_id=voucher.id,
                account_id=accounts[code].id,
                direction=direction,
                amount=value,
                summary=entry_summary,
                aux=aux,
                line_no=line_no,
            )
        )

    rows = [{"label": "摘要", "sub": summary}]
    for item in entries:
        code, direction, value = item[0], item[1], item[2]
        rows.append(
            {
                "label": "借" if direction == "debit" else "贷",
                "sub": f"{accounts[code].name} {value:,.2f}",
            }
        )
    rows.append({"label": "凭证号", "sub": voucher_no})
    rows.append({"label": "状态", "sub": "已入账，可在「流水」查看"})
    return [
        {
            "role": "agent",
            "content_type": "summary_card",
            "content": f"{title}：¥{amount:,.2f}，凭证 {voucher_no} 已写入流水。",
            "payload": {"title": title, "rows": rows},
        }
    ]


async def confirm_action(
    db: AsyncSession,
    tenant_id: str,
    conversation_id: str,
    message_id: str,
    confirm: bool,
    document_ids: list[str] | None = None,
    exception_reason: str | None = None,
) -> dict:
    """确认或取消待记账操作；仅确认时才真正生成凭证。"""
    conversation = await db.get(AgentConversation, conversation_id)
    if conversation is None or conversation.tenant_id != tenant_id:
        raise ValueError("会话不存在或无权访问")

    message = await db.get(AgentMessage, message_id)
    if message is None or message.conversation_id != conversation_id:
        raise ValueError("待确认操作不存在")

    payload = dict(message.payload or {})
    action = payload.get("action") or {}
    if payload.get("status") != "pending":
        raise ValueError("该操作已处理，请勿重复确认")

    doc_ids = list(dict.fromkeys(document_ids or []))
    docs: list[SourceDocument] = []
    if confirm and doc_ids:
        docs = list(
            (
                await db.execute(
                    select(SourceDocument).where(
                        SourceDocument.tenant_id == tenant_id,
                        SourceDocument.id.in_(doc_ids),
                    )
                )
            ).scalars()
        )
        if len(docs) != len(doc_ids):
            raise ValueError("部分依据不存在或不属于当前企业")
        if any(d.voucher_id for d in docs):
            raise ValueError("部分依据已关联其他凭证，请重新选择")
    db.info["created_voucher_ids"] = []
    created_ids: list[str] = []

    if confirm:
        kind = action.get("type")
        raw_amount = action.get("amount") or action.get("gross") or action.get("revenue")
        if raw_amount is None:
            amount = Decimal("0")
        else:
            try:
                amount = Decimal(str(raw_amount)).quantize(Decimal("0.01"))
            except (InvalidOperation, ValueError):
                raise ValueError("待确认金额无效")
        try:
            voucher_date = date.fromisoformat(action.get("date") or date.today().isoformat())
        except ValueError:
            voucher_date = date.today()

        if kind == "entries":
            raw_entries = action.get("entries") or []
            entries = [
                (
                    str(item["code"]),
                    str(item["direction"]),
                    Decimal(str(item["amount"])).quantize(Decimal("0.01")),
                    item.get("summary") or action.get("summary") or "凭证分录",
                )
                for item in raw_entries
            ]
            total = sum(v for _, d, v, _ in entries if d == "debit")
            replies = await _post_voucher(
                db,
                tenant_id,
                action.get("summary") or "记账凭证",
                entries,
                "已记录凭证",
                total,
                voucher_date=voucher_date,
            )
        elif kind == "social_accrue":
            replies = await _post_voucher(
                db,
                tenant_id,
                "计提单位社保",
                [
                    ("6602", "debit", amount, "单位社保"),
                    ("2211", "credit", amount, "应付职工薪酬-社保"),
                ],
                "已计提单位社保",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "salary_accrue":
            replies = await _post_voucher(
                db,
                tenant_id,
                "计提工资",
                [
                    ("6602", "debit", amount, "计提工资"),
                    ("2211", "credit", amount, "应付职工薪酬"),
                ],
                "已计提工资",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "salary":
            gross = Decimal(str(action["gross"])).quantize(Decimal("0.01"))
            personal = Decimal(str(action["personal"])).quantize(Decimal("0.01"))
            employer = Decimal(str(action["employer"])).quantize(Decimal("0.01"))
            iit = Decimal(str(action["iit"])).quantize(Decimal("0.01"))
            net = Decimal(str(action["net"])).quantize(Decimal("0.01"))
            replies = await _post_voucher(
                db,
                tenant_id,
                "计提工资",
                [
                    ("6602", "debit", gross, "计提工资"),
                    ("2211", "credit", gross, "应付职工薪酬"),
                ],
                "已计提工资",
                gross,
                voucher_date=voucher_date,
            )
            replies += await _post_voucher(
                db,
                tenant_id,
                "计提单位社保",
                [
                    ("6602", "debit", employer, "单位社保"),
                    ("2211", "credit", employer, "应付职工薪酬-社保"),
                ],
                "已计提单位社保",
                employer,
                voucher_date=voucher_date,
            )
            replies += await _post_voucher(
                db,
                tenant_id,
                "发放工资",
                [
                    ("2211", "debit", gross, "发放工资"),
                    ("1002", "credit", net, "银行存款"),
                    ("2241", "credit", personal, "代扣个人社保"),
                    ("2221", "credit", iit, "代扣个人所得税"),
                ],
                "已发放工资",
                net,
                voucher_date=voucher_date,
            )
        elif kind == "social_payment":
            personal = Decimal(str(action["personal"])).quantize(Decimal("0.01"))
            employer = Decimal(str(action["employer"])).quantize(Decimal("0.01"))
            total = (personal + employer).quantize(Decimal("0.01"))
            replies = await _post_voucher(
                db,
                tenant_id,
                "缴纳社保",
                [
                    ("2211", "debit", employer, "缴纳单位社保"),
                    ("2241", "debit", personal, "缴纳个人社保"),
                    ("1002", "credit", total, "银行存款"),
                ],
                "已缴纳社保",
                total,
                voucher_date=voucher_date,
            )
        elif kind == "rent":
            months = int(action.get("months") or 1)
            amort = (amount / Decimal(months)).quantize(Decimal("0.01"))
            try:
                amort_date = date.fromisoformat(action["amort_date"])
            except (KeyError, ValueError):
                amort_date = _month_end(voucher_date)
            replies = await _post_voucher(
                db,
                tenant_id,
                "预付房租",
                [
                    ("1123", "debit", amount, "预付房租"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已记录房租支付",
                amount,
                voucher_date=voucher_date,
            )
            replies += await _post_voucher(
                db,
                tenant_id,
                "房租摊销",
                [
                    ("6602", "debit", amort, "房租摊销"),
                    ("1123", "credit", amort, "预付房租"),
                ],
                "已摊销本月房租",
                amort,
                voucher_date=amort_date,
            )
        elif kind == "equipment":
            replies = await _post_voucher(
                db,
                tenant_id,
                "购买固定资产",
                [
                    ("1601", "debit", amount, "购买电脑"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已记录固定资产",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "rent_amort":
            replies = await _post_voucher(
                db,
                tenant_id,
                "房租摊销",
                [
                    ("6602", "debit", amount, "房租摊销"),
                    ("1123", "credit", amount, "预付房租"),
                ],
                "已摊销房租",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "depreciation":
            replies = await _post_voucher(
                db,
                tenant_id,
                "计提折旧",
                [
                    ("6602", "debit", amount, "折旧费"),
                    ("1602", "credit", amount, "累计折旧"),
                ],
                "已计提折旧",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "withdraw":
            replies = await _post_voucher(
                db,
                tenant_id,
                "提取现金",
                [
                    ("1001", "debit", amount, "备用金"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已提取现金",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "tax_payment":
            replies = await _post_voucher(
                db,
                tenant_id,
                "缴纳税费",
                [
                    ("2221", "debit", amount, "缴纳各项税费"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已缴纳税费",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "supplier_payment":
            replies = await _post_voucher(
                db,
                tenant_id,
                "支付供应商货款",
                [
                    ("2202", "debit", amount, "支付货款"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已支付货款",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "purchase_invoice":
            supplier = action.get("supplier") or "供应商"
            cost_code = action.get("cost_code") or "6401"
            cost_name = action.get("cost_name") or "主营业务成本"
            paid = bool(action.get("paid"))
            pay_account = action.get("pay_account") or "银行存款"
            entries = [(cost_code, "debit", amount, cost_name)]
            if paid:
                pay_code = "1001" if pay_account == "库存现金" else "1002"
                entries.append((pay_code, "credit", amount, "付款"))
            else:
                entries.append(("2202", "credit", amount, f"应付 {supplier}"))
            replies = await _post_voucher(
                db,
                tenant_id,
                f"采购发票：{supplier}",
                entries,
                "已记录采购发票",
                amount,
                voucher_date=voucher_date,
                counterparty=None if paid else supplier,
            )
        elif kind == "expense":
            expense_account = action.get("expense_account") or "管理费用"
            pay_account = action.get("pay_account") or "银行存款"
            replies = await _post_voucher(
                db,
                tenant_id,
                "费用支出",
                [
                    (expense_account, "debit", amount, "费用支出"),
                    (pay_account, "credit", amount, "付款"),
                ],
                "已记录费用支出",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "sale":
            customer = action.get("customer") or "客户"
            gross = Decimal(str(action.get("gross") or amount)).quantize(Decimal("0.01"))
            revenue = Decimal(str(action.get("revenue") or gross)).quantize(Decimal("0.01"))
            vat = Decimal(str(action.get("vat") or 0)).quantize(Decimal("0.01"))
            paid = bool(action.get("paid"))
            entries = [
                (
                    "1002" if paid else "1122",
                    "debit",
                    gross,
                    "银行存款" if paid else f"应收 {customer}",
                ),
                ("6001", "credit", revenue, action.get("item") or "产品服务费"),
            ]
            if vat > 0:
                entries.append(("2221", "credit", vat, "应交增值税"))
            replies = await _post_voucher(
                db,
                tenant_id,
                f"销售开票：{customer}",
                entries,
                "已记录销售收入",
                gross,
                voucher_date=voucher_date,
                counterparty=customer,
            )
        elif kind == "receipt":
            customer = action.get("customer") or "客户"
            replies = await _post_voucher(
                db,
                tenant_id,
                f"客户回款：{customer}",
                [
                    ("1002", "debit", amount, "银行存款"),
                    ("1122", "credit", amount, f"应收 {customer}"),
                ],
                "已记录客户回款",
                amount,
                voucher_date=voucher_date,
                counterparty=customer,
            )
        elif kind == "travel":
            replies = await _post_voucher(
                db,
                tenant_id,
                "费用报销",
                [
                    ("6602", "debit", amount, "差旅费-火车票"),
                    ("1002", "credit", amount, "银行存款"),
                ],
                "已记录费用报销",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "cit":
            replies = await _post_voucher(
                db,
                tenant_id,
                "计提企业所得税",
                [
                    ("6801", "debit", amount, "企业所得税"),
                    ("2221", "credit", amount, "应交企业所得税"),
                ],
                "已计提企业所得税",
                amount,
                voucher_date=voucher_date,
            )
        elif kind == "capital":
            replies = await _create_capital_voucher(
                db, tenant_id, amount, voucher_date=voucher_date
            )
        elif kind == "invoice":
            from .invoice_service import (
                DuplicateInvoiceError,
                InvoiceParseError,
                book_prepared_invoice,
            )

            try:
                result = await book_prepared_invoice(
                    db, tenant_id, action.get("invoice") or {}
                )
            except (DuplicateInvoiceError, InvoiceParseError) as exc:
                raise ValueError(str(exc))
            replies = result["messages"]
        elif kind == "salary_pay":
            gross = Decimal(str(action.get("gross") or amount)).quantize(Decimal("0.01"))
            personal = Decimal(str(action.get("personal") or 0)).quantize(Decimal("0.01"))
            iit = Decimal(str(action.get("iit") or 0)).quantize(Decimal("0.01"))
            net = Decimal(str(action.get("net") or 0)).quantize(Decimal("0.01"))
            replies = await _post_voucher(
                db,
                tenant_id,
                "发放工资",
                [
                    ("2211", "debit", gross, "发放工资"),
                    ("1002", "credit", net, "银行存款"),
                    ("2241", "credit", personal, "代扣个人社保"),
                    ("2221", "credit", iit, "代扣个人所得税"),
                ],
                "已发放工资",
                gross,
                voucher_date=voucher_date,
            )
        else:
            raise ValueError("不支持的记账类型")

        created_ids = list(db.info.get("created_voucher_ids", []))
        if docs and created_ids:
            for doc in docs:
                doc.voucher_id = created_ids[0]
        if exception_reason:
            reason = exception_reason.strip()
            if len(reason) < 2:
                raise ValueError("暂缺依据原因至少填写 2 个字")
            if len(reason) > 300:
                raise ValueError("暂缺依据原因不能超过 300 个字")
            for voucher_id in created_ids:
                db.add(
                    VoucherEvidenceException(
                        tenant_id=tenant_id,
                        voucher_id=voucher_id,
                        reason=reason,
                    )
                )
        if created_ids and not docs and not exception_reason:
            if settings.require_evidence_on_close:
                replies.append(
                    _text(
                        "凭证已入账。请在「流水」打开凭证补传发票、回单等依据；月结前需补齐。"
                    )
                )
        payload["status"] = "confirmed"
    else:
        replies = [_text("已取消，本次未记账。")]
        payload["status"] = "cancelled"

    message.payload = payload
    message.content = f"{payload.get('title', '记账操作')}（{'已确认' if confirm else '已取消'}）"
    saved = await _save_replies(db, conversation_id, replies)
    await db.commit()

    card = {
        "id": message.id,
        "role": "agent",
        "content_type": "confirm_card",
        "content": message.content,
        "payload": payload,
    }
    return {
        "conversation_id": conversation_id,
        "messages": [card, *saved],
        "created_voucher_ids": created_ids,
    }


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
    tax_est = await _tax_estimate(db, tenant_id, _current_period())
    system = _build_system_prompt(dash, message, tax_est)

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

    return _parse_output(raw, tax_est)


def _build_system_prompt(dash: dict, message: str = "", tax_est: dict | None = None) -> str:
    prompt = (
        "你是「云账」AI 会计助手，服务于一家小微企业。请基于以下真实账务数据回答用户问题。\n\n"
        "【最重要】反复核对数字，绝不能编造任何数据。只使用下面给出的账务数据，"
        "数据里没有的金额一律不得虚构或估算；不确定的请如实说明。\n"
        "【回答边界】不要主动报告当前财务状况，仅在用户明确询问时才作答；"
        "若用户询问的数据缺失或为空，应提示用户补充对应信息，而不是给出虚构结论。\n\n"
        f"当前账务数据（{dash['period']}）：\n"
        f"- 营业收入：¥{dash['revenue']:,.2f}\n"
        f"- 成本及费用：¥{dash['expense']:,.2f}\n"
        f"- 净利润：¥{dash['net_profit']:,.2f}\n"
    )

    if tax_est:
        tax_json = json.dumps(
            {"title": f"{tax_est['period']} 税款测算", "rows": tax_est["rows"]},
            ensure_ascii=False,
        )
        prompt += (
            "\n【税务问答】\n"
            "当用户询问要缴多少税、税款、税负、增值税、所得税、印花税、个税、社保等税务问题时，"
            'content_type 必须返回 "tax_card"，content 写一句简洁总结，payload 必须为 null。\n'
            "后端会自动把下列真实税务数据填入卡片，你不得自行计算、增加或改写任何金额：\n"
            f"{tax_json}\n"
            "非税务问题不要返回 tax_card。\n"
        )

    skill_context = build_skill_context(message)
    if skill_context:
        prompt += skill_context
    prompt += _glossary_context(message)

    prompt += (
        "\n\n输出要求：只返回一个 JSON 对象（不要多余文字），结构为：\n"
        '{"content_type": "text|kpi_card|summary_card", "content": "一句话总结", "payload": 对象或 null}\n\n'
        "content_type 取值与 payload 结构：\n"
        '1. text：普通回答，payload 必须为 null\n'
        '2. kpi_card：关键指标卡片，payload = {"title": "标题", "kpis": [{"label": "指标名", "value": "¥xx.xx"}]}\n'
        '3. summary_card：要点/清单卡片，payload = {"title": "标题", "rows": [{"label": "要点", "sub": "补充说明"}]}\n\n'
        "【记账凭证格式】当用户要求编制分录或记账凭证时，必须逐行列出：\n"
        "借：科目名称  金额\n"
        "贷：科目名称  金额\n"
        "并在末尾给出「借方合计 X = 贷方合计 X，借贷平衡 ✓」，不得只给文字解释；"
        "多条分录可用换行分隔，使用 text 类型即可。\n\n"
        "金额一律保留两位小数并带 ¥ 前缀；涉及会计分录时给出借贷科目与金额，"
        "并确保借贷平衡；内容用中文、简洁、专业。"
    )
    return prompt


def _parse_output(raw: str, tax_est: dict | None = None) -> list[dict]:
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
        if ct == "tax_card":
            if tax_est:
                content = (it.get("content") or "").strip() or tax_est["content"]
                result.append(
                    {
                        "role": "agent",
                        "content_type": "summary_card",
                        "content": content,
                        "payload": {
                            "title": f"{tax_est['period']} 税款测算",
                            "rows": tax_est["rows"],
                        },
                    }
                )
            else:
                result.append(
                    _text("税务测算数据暂不可用，请稍后再试。")
                )
            continue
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
    glossary = _glossary_reply(message)
    if glossary is not None:
        return [glossary]

    dash = await get_dashboard(db, tenant_id, _current_period())
    has_data = (dash["revenue"] or 0) > 0 or (dash["expense"] or 0) > 0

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

    return [_text("我是云账 AI 会计助手。可以问我：这个月赚多少 / 要交多少税 / 有什么风险 / 什么是应收账款。")]


async def _payroll_totals(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """读取指定月份的工资表汇总，没有工资表时全部为 0。"""
    stmt = select(
        func.coalesce(func.sum(Payroll.gross_salary), 0),
        func.coalesce(
            func.sum(Payroll.social_ins_personal + Payroll.provident_personal), 0
        ),
        func.coalesce(
            func.sum(Payroll.social_ins_company + Payroll.provident_company), 0
        ),
        func.coalesce(func.sum(Payroll.tax), 0),
    ).where(Payroll.tenant_id == tenant_id, Payroll.period == period)
    gross, personal, employer, iit = (await db.execute(stmt)).one()

    def _dec(value) -> Decimal:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))

    return {
        "gross": _dec(gross),
        "personal": _dec(personal),
        "employer": _dec(employer),
        "iit": _dec(iit),
    }


async def _tax_payable_balance(db: AsyncSession, tenant_id: str) -> Decimal:
    """应交税费（2221）贷方余额，即账面已计提但尚未缴纳的税费。"""
    rows = (
        await db.execute(
            select(VoucherEntry.direction, VoucherEntry.amount)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Voucher.source_type != "closing",
                Account.code == "2221",
            )
        )
    ).all()
    balance = Decimal("0")
    for direction, amount in rows:
        value = Decimal(str(amount))
        balance += value if direction == "credit" else -value
    return balance.quantize(Decimal("0.01"))


async def _tax_estimate(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """按企业实际税种与账务数据测算税费，不使用任何固定工资或固定税额。"""
    from .statement_service import income_statement

    tenant = await db.get(Tenant, tenant_id)
    tax_type = tenant.tax_type if tenant else "small"
    dash = await get_dashboard(db, tenant_id, period)

    year, month = int(period[:4]), int(period[5:7])
    start = ((month - 1) // 3) * 3 + 1
    quarter_periods = [f"{year}-{m:02d}" for m in range(start, start + 3)]
    inc = await income_statement(db, tenant_id, quarter_periods[0], quarter_periods[-1])
    quarter_revenue = Decimal(str(inc["revenue"])).quantize(Decimal("0.01"))
    profit = Decimal(str(inc["total_profit"])).quantize(Decimal("0.01"))

    vat = calc_vat_quarter(tax_type, quarter_revenue)
    surcharge = calc_surcharge(vat, tax_type)
    cit = calc_cit(profit)
    payroll = await _payroll_totals(db, tenant_id, period)
    book_tax = await _tax_payable_balance(db, tenant_id)

    # 印花税：买卖合同万分之三，小规模减半；金额随本期收入变化
    stamp_rate = Decimal("0.00015") if tax_type == "small" else Decimal("0.0003")
    stamp = (dash["revenue"] * stamp_rate).quantize(Decimal("0.01"))

    total = (
        max(book_tax, Decimal("0"), vat) + surcharge + stamp + cit
    ).quantize(Decimal("0.01"))

    if tax_type == "general":
        vat_note = "一般纳税人，按销项估算，未抵扣进项"
    elif vat == 0:
        vat_note = "季度收入未超 30 万，估算免征"
        if book_tax > 0:
            vat_note += "；账面已计提税费见上方，若为专票需按账面缴纳"
    else:
        vat_note = "小规模 1%"

    if payroll["gross"] > 0:
        iit_note = "按本期工资表"
        social_note = "单位+个人，按本期工资表"
    else:
        iit_note = "本期未计提工资"
        social_note = "本期未计提工资"

    if profit <= 0:
        cit_note = "本期亏损，暂不预缴"
    elif profit <= Decimal("3000000"):
        cit_note = "小微优惠 5%"
    else:
        cit_note = "25%"

    rows = [
        {
            "label": "账面待缴税费",
            "sub": f"¥{_money(book_tax)}（应交税费余额，含已计提未缴）",
        },
        {
            "label": "本季度收入",
            "sub": f"¥{_money(quarter_revenue)}（增值税计税依据）",
        },
        {"label": "增值税", "sub": f"¥{_money(vat)}（{vat_note}）"},
        {
            "label": "附加税费",
            "sub": f"¥{_money(surcharge)}（{'小规模减半' if tax_type == 'small' else '增值税 × 12%'}）",
        },
        {
            "label": "印花税",
            "sub": f"¥{_money(stamp)}（按本期收入估算，买卖合同 0.03%{' 减半' if tax_type == 'small' else ''}）",
        },
        {
            "label": "个人所得税",
            "sub": f"¥{_money(payroll['iit'])}（{iit_note}；如已计提，含在账面待缴）",
        },
        {
            "label": "社保/公积金（单位+个人）",
            "sub": f"¥{_money(payroll['employer'] + payroll['personal'])}（{social_note}；如已计提，含在其他应付款）",
        },
        {"label": "企业所得税", "sub": f"¥{_money(cit)}（{cit_note}）"},
        {
            "label": "合计参考",
            "sub": f"¥{_money(total)}（账面待缴 + 本期附加/印花/所得税）",
        },
    ]
    if total <= 0:
        content = (
            "本期测算税费合计 ¥0.00：本季度暂无开票收入，账面也没有待缴税费。"
            "收款、付款、发工资和折旧本身不产生纳税义务。"
        )
    elif book_tax > 0:
        extra = max(total - book_tax, Decimal("0"))
        content = (
            f"当前账面待缴税费 ¥{_money(book_tax)}，本期另需预留 ¥{_money(extra)}，"
            f"合计参考 ¥{_money(total)}。"
        )
    else:
        content = f"本期测算税费合计 ¥{_money(total)}。"
    return {"period": period, "rows": rows, "total": total, "content": content}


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
