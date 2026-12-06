"""算税引擎（规则可配置，随政策更新）。

说明：MVP 走「算税 + 生成申报表 + 用户导入」，不直连税局。
"""
from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")

# 增值税
GENERAL_VAT_RATE = Decimal("0.13")       # 一般纳税人销项税率（示例 13%）
SMALL_VAT_RATE = Decimal("0.01")         # 小规模优惠征收率
SMALL_VAT_FREE_QUOTA = Decimal("300000")  # 小规模季度 30 万免征

# 附加税
SURCHARGE_CITY = Decimal("0.07")
SURCHARGE_EDU = Decimal("0.03")
SURCHARGE_LOCAL = Decimal("0.02")

# 企业所得税
CIT_RATE = Decimal("0.25")
CIT_SMALL_RATE = Decimal("0.05")  # 小微实际税负（减按25%计入×20%税率）


def calc_vat(tax_type: str, revenue: Decimal, input_tax: Decimal = Decimal("0")) -> Decimal:
    """增值税：一般纳税人=销项-进项；小规模=收入×征收率（季度≤30万免）。"""
    revenue = revenue or Decimal("0")
    if tax_type == "general":
        output = revenue * GENERAL_VAT_RATE
        return max(output - input_tax, Decimal("0"))
    if revenue <= SMALL_VAT_FREE_QUOTA:
        return Decimal("0")
    return (revenue * SMALL_VAT_RATE).quantize(_CENT, rounding=ROUND_HALF_UP)


def calc_vat_quarter(
    tax_type: str, quarter_revenue: Decimal, input_tax: Decimal = Decimal("0")
) -> Decimal:
    """按季度累计判断起征点；收入为不含税金额。"""
    revenue = quarter_revenue or Decimal("0")
    if tax_type == "general":
        output = revenue * GENERAL_VAT_RATE
        return max(output - input_tax, Decimal("0")).quantize(_CENT, rounding=ROUND_HALF_UP)
    if revenue <= SMALL_VAT_FREE_QUOTA:
        return Decimal("0")
    return (revenue * SMALL_VAT_RATE).quantize(_CENT, rounding=ROUND_HALF_UP)


def calc_surcharge(vat_amount: Decimal, tax_type: str) -> Decimal:
    """附加税 = 增值税 × (城建+教育+地方教育)，小规模减半。"""
    rate = SURCHARGE_CITY + SURCHARGE_EDU + SURCHARGE_LOCAL
    if tax_type == "small":
        rate = rate / Decimal("2")
    return ((vat_amount or Decimal("0")) * rate).quantize(_CENT, rounding=ROUND_HALF_UP)


def calc_cit(profit: Decimal) -> Decimal:
    """企业所得税：小微 300 万以内实际 5%，否则 25%。"""
    profit = profit or Decimal("0")
    if profit <= 0:
        return Decimal("0")
    if profit <= Decimal("3000000"):
        return (profit * CIT_SMALL_RATE).quantize(_CENT, rounding=ROUND_HALF_UP)
    return (profit * CIT_RATE).quantize(_CENT, rounding=ROUND_HALF_UP)


# 个税（工资薪金）累计预扣法年度税率表；首月可用当月应纳税所得额直接套用
_IIT_BRACKETS = [
    (Decimal("36000"), Decimal("0.03"), Decimal("0")),
    (Decimal("144000"), Decimal("0.10"), Decimal("2520")),
    (Decimal("300000"), Decimal("0.20"), Decimal("16920")),
    (Decimal("420000"), Decimal("0.25"), Decimal("31920")),
    (Decimal("660000"), Decimal("0.30"), Decimal("52920")),
    (Decimal("960000"), Decimal("0.35"), Decimal("85920")),
    (None, Decimal("0.45"), Decimal("181920")),
]


def calc_iit(taxable: Decimal) -> Decimal:
    """按累计预扣法计算个税（本月为账套首月，累计应纳税所得额=当月）。"""
    taxable = taxable or Decimal("0")
    if taxable <= 0:
        return Decimal("0")
    for upper, rate, quick in _IIT_BRACKETS:
        if upper is None or taxable <= upper:
            return (taxable * rate - quick).quantize(_CENT, rounding=ROUND_HALF_UP)
    return Decimal("0")
