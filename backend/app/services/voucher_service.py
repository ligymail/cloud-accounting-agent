"""凭证业务规则：借贷平衡、科目匹配、自动生成。"""
from decimal import Decimal

from ..schemas import VoucherEntryIn


class VoucherError(Exception):
    pass


def validate_balance(entries: list[VoucherEntryIn]) -> tuple[bool, Decimal, Decimal]:
    """校验借贷平衡，返回 (是否平衡, 借方合计, 贷方合计)。"""
    debit = sum((e.amount for e in entries if e.direction == "debit"), Decimal("0"))
    credit = sum((e.amount for e in entries if e.direction == "credit"), Decimal("0"))
    return debit == credit, debit, credit


# 关键词 -> 费用科目（规则引擎兜底，替代 LLM 的科目匹配）
_EXPENSE_HINTS = {
    "工资": "6601",
    "社保": "6601",
    "公积金": "6601",
    "房租": "6602",
    "租金": "6602",
    "办公": "6602",
    "差旅": "6602",
    "交通": "6602",
    "餐饮": "6602",
    "采购": "1405",
    "设备": "1601",
    "广告": "6602",
    "水电": "6602",
    "物业": "6602",
    "咨询": "6602",
    "服务": "6602",
}


def hint_account_code(summary: str | None) -> str:
    """根据摘要关键词匹配费用科目编码，默认管理费用。"""
    if not summary:
        return "6602"
    for kw, code in _EXPENSE_HINTS.items():
        if kw in summary:
            return code
    return "6602"


def calc_depreciation(original_value: Decimal, residual_rate: Decimal, months: int) -> Decimal:
    """直线法月折旧额 = 原值*(1-残值率)/月数。"""
    if months <= 0:
        return Decimal("0")
    return (original_value * (1 - residual_rate) / months).quantize(Decimal("0.01"))
