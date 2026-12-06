"""Pydantic 请求/响应模型。"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- 租户 ----------
class TenantCreate(BaseModel):
    name: str
    unified_credit_code: str | None = None
    tax_type: str = "small"  # small/general
    industry: str | None = None
    plan: str = "free"


class TenantOut(ORMModel):
    id: str
    name: str
    unified_credit_code: str | None
    tax_type: str
    industry: str | None
    accounting_standard: str = "small_business"
    plan: str
    status: str


class TenantUpdate(BaseModel):
    name: str | None = None
    unified_credit_code: str | None = None
    tax_type: str | None = None
    industry: str | None = None
    accounting_standard: str | None = None


# ---------- 科目 ----------
class AccountCreate(BaseModel):
    code: str
    name: str
    category: str
    direction: str = "debit"
    parent_id: str | None = None


class AccountOut(ORMModel):
    id: str
    code: str
    name: str
    category: str
    direction: str
    parent_id: str | None
    is_system: bool
    opening_balance: float = 0


# ---------- 凭证 ----------
class VoucherEntryIn(BaseModel):
    account_id: str
    direction: str  # debit/credit
    amount: Decimal = Field(gt=0)
    summary: str | None = None
    aux: dict[str, Any] | None = None


class VoucherEntryOut(ORMModel):
    id: str
    account_id: str
    account_name: str = ""
    account_code: str = ""
    direction: str
    amount: Decimal
    summary: str | None
    aux: dict | None
    line_no: int


class VoucherCreate(BaseModel):
    tenant_id: str
    voucher_no: str
    period: str  # YYYY-MM
    voucher_date: date
    summary: str | None = None
    source_type: str = "manual"  # auto/manual/import
    source_ref: dict | None = None
    confidence: Decimal | None = None
    entries: list[VoucherEntryIn]


class VoucherOut(ORMModel):
    id: str
    voucher_no: str
    period: str
    voucher_date: date
    summary: str | None
    source_type: str
    confidence: Decimal | None
    status: str
    entries: list[VoucherEntryOut] = []


# ---------- 银行流水 ----------
class BankTransactionIn(BaseModel):
    tenant_id: str
    bank_account_id: str | None = None
    trans_date: date
    direction: str  # income/expense
    amount: Decimal
    balance: Decimal | None = None
    counterparty: str | None = None
    summary: str | None = None


class BankTransactionOut(ORMModel):
    id: str
    trans_date: date
    direction: str
    amount: Decimal
    balance: Decimal | None
    counterparty: str | None
    summary: str | None
    status: str


# ---------- 原始凭证 ----------
class SourceDocumentIn(BaseModel):
    tenant_id: str
    type: str = "invoice"
    file_url: str | None = None
    ocr_text: str | None = None
    structured_data: dict | None = None
    invoice_no: str | None = None
    amount: Decimal | None = None
    tax_amount: Decimal | None = None
    issue_date: date | None = None
    seller: str | None = None
    buyer: str | None = None


class SourceDocumentOut(ORMModel):
    id: str
    type: str
    invoice_no: str | None
    amount: Decimal | None
    tax_amount: Decimal | None
    issue_date: date | None
    seller: str | None
    buyer: str | None
    verify_status: str


# ---------- 工资 ----------
class EmployeeIn(BaseModel):
    tenant_id: str
    name: str
    id_no: str | None = None
    position: str | None = None
    salary_base: Decimal | None = None
    social_ins_base: Decimal | None = None
    provident_base: Decimal | None = None
    special_deductions: dict | None = None
    social_personal: Decimal = Decimal("0")
    social_company: Decimal = Decimal("0")
    special_monthly: Decimal = Decimal("0")
    cume_taxable: Decimal = Decimal("0")
    cume_tax_paid: Decimal = Decimal("0")


class EmployeeOut(ORMModel):
    id: str
    name: str
    position: str | None
    salary_base: Decimal | None
    social_ins_base: Decimal | None
    provident_base: Decimal | None
    social_personal: Decimal = Decimal("0")
    social_company: Decimal = Decimal("0")
    special_monthly: Decimal = Decimal("0")
    cume_taxable: Decimal = Decimal("0")
    cume_tax_paid: Decimal = Decimal("0")
    status: str


# ---------- 固定资产 ----------
class FixedAssetIn(BaseModel):
    tenant_id: str
    name: str
    category: str = "fixed"
    original_value: Decimal
    residual_rate: Decimal = Decimal("0.05")
    useful_life_months: int
    depreciation_method: str = "straight"
    one_time_deduction: bool = False


# ---------- 往来 ----------
class CounterpartyIn(BaseModel):
    tenant_id: str
    name: str
    type: str = "customer"


class ReceivableItemIn(BaseModel):
    tenant_id: str
    counterparty_id: str
    direction: str = "receivable"
    amount: Decimal
    balance: Decimal | None = None
    due_date: date


# ---------- 税务 ----------
class TaxDeclareIn(BaseModel):
    tenant_id: str
    tax_type: str
    period: str


# ---------- Agent ----------
class AgentChatIn(BaseModel):
    tenant_id: str
    message: str
    conversation_id: str | None = None


class AgentChatOut(BaseModel):
    conversation_id: str
    messages: list[dict[str, Any]]
    created_voucher_ids: list[str] = []


class AgentConfirmIn(BaseModel):
    conversation_id: str
    message_id: str
    confirm: bool = True
    document_ids: list[str] = []
    exception_reason: str | None = None


class EvidenceExceptionIn(BaseModel):
    reason: str = Field(min_length=2, max_length=300)


# ---------- 认证 ----------
class RegisterIn(BaseModel):
    company_name: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=1, max_length=50)
    phone: str = Field(pattern=r"^1\d{10}$")
    sms_code: str = Field(min_length=4, max_length=6)
    password: str = Field(min_length=6, max_length=100)
    tax_type: str = "small"


class LoginIn(BaseModel):
    identifier: str  # 手机号（兼容历史账号）
    password: str


class SmsSendIn(BaseModel):
    phone: str = Field(pattern=r"^1\d{10}$")
    scene: str = "register"  # register/reset


class PasswordResetIn(BaseModel):
    phone: str = Field(pattern=r"^1\d{10}$")
    sms_code: str = Field(min_length=4, max_length=6)
    new_password: str = Field(min_length=6, max_length=100)


class AuthOut(BaseModel):
    token: str
    tenant_id: str
    user_id: str
    name: str
    phone: str | None = None
    role: str = "owner"


# ---------- 报表 ----------
class DashboardOut(BaseModel):
    period: str
    revenue: Decimal = Decimal("0")
    expense: Decimal = Decimal("0")
    net_profit: Decimal = Decimal("0")
    cashflow: Decimal = Decimal("0")
    tax_payable: Decimal = Decimal("0")
    pending_confirm: int = 0
    tax_risks: int = 0
