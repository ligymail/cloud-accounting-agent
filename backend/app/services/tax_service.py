"""算税引擎（规则可配置，随政策更新）。

说明：MVP 走「算税 + 生成申报表 + 用户导入」，不直连税局。
"""
from decimal import Decimal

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
    return (revenue * SMALL_VAT_RATE).quantize(Decimal("0.01"))


def calc_surcharge(vat_amount: Decimal, tax_type: str) -> Decimal:
    """附加税 = 增值税 × (城建+教育+地方教育)，小规模减半。"""
    rate = SURCHARGE_CITY + SURCHARGE_EDU + SURCHARGE_LOCAL
    if tax_type == "small":
        rate = rate / Decimal("2")
    return ((vat_amount or Decimal("0")) * rate).quantize(Decimal("0.01"))


def calc_cit(profit: Decimal) -> Decimal:
    """企业所得税：小微 300 万以内实际 5%，否则 25%。"""
    profit = profit or Decimal("0")
    if profit <= 0:
        return Decimal("0")
    if profit <= Decimal("3000000"):
        return (profit * CIT_SMALL_RATE).quantize(Decimal("0.01"))
    return (profit * CIT_RATE).quantize(Decimal("0.01"))


# 个税（工资薪金）月度 7 级超额累进税率表
_IIT_BRACKETS = [
    (Decimal("3000"), Decimal("0.03"), Decimal("0")),
    (Decimal("12000"), Decimal("0.10"), Decimal("210")),
    (Decimal("25000"), Decimal("0.20"), Decimal("1410")),
    (Decimal("35000"), Decimal("0.25"), Decimal("2660")),
    (Decimal("55000"), Decimal("0.30"), Decimal("4410")),
    (Decimal("80000"), Decimal("0.35"), Decimal("7160")),
    (None, Decimal("0.45"), Decimal("15160")),
]


def calc_iit(taxable: Decimal) -> Decimal:
    """按月度应纳税所得额计算个税（累计预扣简化）。"""
    taxable = taxable or Decimal("0")
    if taxable <= 0:
        return Decimal("0")
    for upper, rate, quick in _IIT_BRACKETS:
        if upper is None or taxable <= upper:
            return (taxable * rate - quick).quantize(Decimal("0.01"))
    return Decimal("0")
