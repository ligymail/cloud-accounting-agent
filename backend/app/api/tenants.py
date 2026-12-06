"""租户与科目 API。"""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Account, AuditLog, Tenant, User, Voucher, VoucherEntry
from ..schemas import AccountCreate, AccountOut, TenantCreate, TenantOut, TenantUpdate
from ..security import hash_password
from ..services import audit_service
from .deps import require_roles, verify_tenant

router = APIRouter(tags=["tenants"])


@router.post("/bootstrap")
async def bootstrap(db: AsyncSession = Depends(get_db)):
    """初始化演示企业 + 标准科目 + 示例凭证，返回 token + tenant_id。"""
    from ..config import settings
    from ..seed import seed_demo
    from ..security import create_token

    if not settings.enable_demo_endpoint:
        raise HTTPException(404, "演示数据接口未开启")

    tenant_id = await seed_demo(db)
    user = (
        await db.execute(select(User).where(User.tenant_id == tenant_id).limit(1))
    ).scalar_one()
    return {
        "tenant_id": tenant_id,
        "token": create_token(user.id, tenant_id),
        "name": user.name,
    }


@router.post("/tenants", response_model=TenantOut, status_code=201)
async def create_tenant(payload: TenantCreate, db: AsyncSession = Depends(get_db)):
    tenant = Tenant(**payload.model_dump())
    db.add(tenant)
    await db.commit()
    await db.refresh(tenant)
    return tenant


@router.get("/tenants/{tenant_id}", response_model=TenantOut)
async def get_tenant(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "租户不存在")
    return tenant


@router.put("/tenants/{tenant_id}", response_model=TenantOut)
async def update_tenant(
    tenant_id: str,
    payload: TenantUpdate,
    _=Depends(require_roles("owner")),
    db: AsyncSession = Depends(get_db),
):
    """更新企业档案：名称、税号、行业、纳税人类型、会计准则。"""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "租户不存在")
    data = payload.model_dump(exclude_none=True)
    if data.get("unified_credit_code"):
        dup = (
            await db.execute(
                select(Tenant).where(
                    Tenant.unified_credit_code == data["unified_credit_code"],
                    Tenant.id != tenant_id,
                )
            )
        ).scalar_one_or_none()
        if dup:
            raise HTTPException(409, "该统一社会信用代码已被其他企业使用")
    for key, value in data.items():
        setattr(tenant, key, value)
    await audit_service.log(
        db, tenant_id, "update", "tenant", tenant_id, detail="更新企业档案"
    )
    await db.commit()
    await db.refresh(tenant)
    return tenant


@router.get("/tenants/{tenant_id}/accounts", response_model=list[AccountOut])
async def list_accounts(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = select(Account).where(Account.tenant_id == tenant_id).order_by(Account.code)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/tenants/{tenant_id}/accounts", response_model=AccountOut, status_code=201)
async def create_account(
    tenant_id: str,
    payload: AccountCreate,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    account = Account(tenant_id=tenant_id, **payload.model_dump())
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account


@router.get("/tenants/{tenant_id}/opening-balances")
async def get_opening_balances(
    tenant_id: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """期初余额：返回全部科目及借贷合计。"""
    stmt = select(Account).where(Account.tenant_id == tenant_id).order_by(Account.code)
    accounts = list((await db.execute(stmt)).scalars().all())
    debit = sum(float(a.opening_balance or 0) for a in accounts if (a.opening_balance or 0) > 0)
    credit = sum(-float(a.opening_balance or 0) for a in accounts if (a.opening_balance or 0) < 0)
    return {
        "accounts": [
            {
                "id": a.id,
                "code": a.code,
                "name": a.name,
                "category": a.category,
                "opening_balance": float(a.opening_balance or 0),
            }
            for a in accounts
        ],
        "total_debit": round(debit, 2),
        "total_credit": round(credit, 2),
        "balanced": abs(debit - credit) < 0.005,
    }


@router.put("/tenants/{tenant_id}/opening-balances")
async def save_opening_balances(
    tenant_id: str,
    payload: dict,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """保存期初余额：{balances:[{account_id, debit, credit}]}，借贷必须平衡。"""
    balances = payload.get("balances") or []
    stmt = select(Account).where(Account.tenant_id == tenant_id)
    accounts = {a.id: a for a in (await db.execute(stmt)).scalars().all()}
    total_debit = 0.0
    total_credit = 0.0
    parsed = []
    for item in balances:
        acc = accounts.get(item.get("account_id"))
        if not acc:
            raise HTTPException(400, "科目不存在")
        debit = round(float(item.get("debit") or 0), 2)
        credit = round(float(item.get("credit") or 0), 2)
        if debit < 0 or credit < 0:
            raise HTTPException(400, "期初金额不能为负数")
        if debit and credit:
            raise HTTPException(400, f"科目 {acc.code} 借贷方只能填写一侧")
        total_debit += debit
        total_credit += credit
        parsed.append((acc, debit - credit))
    if abs(total_debit - total_credit) >= 0.005:
        raise HTTPException(
            400,
            f"期初余额不平衡：借方 {total_debit:,.2f}，贷方 {total_credit:,.2f}",
        )
    for acc, amount in parsed:
        acc.opening_balance = Decimal(str(amount))
    await db.commit()
    return {"balanced": True, "total_debit": total_debit, "total_credit": total_credit}


@router.get("/tenants/{tenant_id}/account-balances")
async def account_balances(
    tenant_id: str,
    period: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """科目余额表：期初 + 本期发生额 + 期末（借方为正、贷方为负）。"""
    accounts = list(
        (
            await db.execute(
                select(Account).where(Account.tenant_id == tenant_id).order_by(Account.code)
            )
        ).scalars()
    )
    rows = (
        await db.execute(
            select(VoucherEntry, Account.code, Voucher.period)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(Voucher.tenant_id == tenant_id, Voucher.period <= period)
        )
    ).all()

    opening: dict[str, Decimal] = {}
    current_debit: dict[str, Decimal] = {}
    current_credit: dict[str, Decimal] = {}
    for entry, code, p in rows:
        amount = Decimal(str(entry.amount))
        if p < period:
            opening[code] = opening.get(code, Decimal("0")) + (
                amount if entry.direction == "debit" else -amount
            )
        else:
            if entry.direction == "debit":
                current_debit[code] = current_debit.get(code, Decimal("0")) + amount
            else:
                current_credit[code] = current_credit.get(code, Decimal("0")) + amount

    result = []
    for acc in accounts:
        op = Decimal(str(acc.opening_balance or 0)) + opening.get(acc.code, Decimal("0"))
        debit = current_debit.get(acc.code, Decimal("0"))
        credit = current_credit.get(acc.code, Decimal("0"))
        closing = op + debit - credit
        if op == 0 and debit == 0 and credit == 0:
            continue
        result.append(
            {
                "code": acc.code,
                "name": acc.name,
                "category": acc.category,
                "direction": acc.direction,
                "opening": float(op),
                "debit": float(debit),
                "credit": float(credit),
                "closing": float(closing),
            }
        )
    return {"period": period, "rows": result}


@router.get("/tenants/{tenant_id}/audit-logs")
async def list_audit_logs(
    tenant_id: str,
    limit: int = 100,
    action: str | None = None,
    target_type: str | None = None,
    token_tid: str = Depends(require_roles("owner")),
    db: AsyncSession = Depends(get_db),
):
    """操作日志（仅管理员可查看，支持按动作/对象筛选）。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    stmt = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if target_type:
        stmt = stmt.where(AuditLog.target_type == target_type)
    stmt = stmt.order_by(AuditLog.created_at.desc()).limit(min(limit, 300))
    rows = list((await db.execute(stmt)).scalars())
    return [
        {
            "id": r.id,
            "action": audit_service.action_label(r.action),
            "action_code": r.action,
            "target_type": audit_service.target_label(r.target_type),
            "target_type_code": r.target_type,
            "target_id": r.target_id,
            "detail": r.detail,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]


# ---------- 操作员与权限 ----------
_ROLE_LABELS = {"owner": "管理员", "accountant": "会计", "employee": "员工"}


def _user_dict(u: User) -> dict:
    return {
        "id": u.id,
        "name": u.name,
        "phone": u.phone,
        "role": u.role,
        "role_label": _ROLE_LABELS.get(u.role, u.role),
        "status": u.status,
    }


@router.get("/tenants/{tenant_id}/users")
async def list_tenant_users(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    rows = list(
        (
            await db.execute(
                select(User).where(User.tenant_id == tenant_id).order_by(User.created_at)
            )
        ).scalars()
    )
    return [_user_dict(u) for u in rows]


@router.post("/tenants/{tenant_id}/users", status_code=201)
async def create_tenant_user(
    tenant_id: str,
    payload: dict,
    _=Depends(require_roles("owner")),
    db: AsyncSession = Depends(get_db),
):
    """新增操作员（仅管理员）：姓名 + 手机号 + 初始密码 + 角色。"""
    phone = (payload.get("phone") or "").strip()
    name = (payload.get("name") or "").strip()
    password = payload.get("password") or ""
    role = payload.get("role") or "accountant"
    if not name or not phone or len(password) < 6:
        raise HTTPException(400, "请填写姓名、手机号，密码至少 6 位")
    if role not in ("accountant", "employee"):
        raise HTTPException(400, "角色只能为会计或员工")
    dup = (
        await db.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if dup:
        raise HTTPException(409, "该手机号已被使用")
    user = User(
        tenant_id=tenant_id,
        username=phone,
        password_hash=hash_password(password),
        name=name,
        phone=phone,
        role=role,
    )
    db.add(user)
    await db.flush()
    await audit_service.log(
        db, tenant_id, "create", "user", user.id, detail=f"新增操作员 {name}（{_ROLE_LABELS[role]}）"
    )
    await db.commit()
    await db.refresh(user)
    return _user_dict(user)


@router.put("/tenants/{tenant_id}/users/{user_id}")
async def update_tenant_user(
    tenant_id: str,
    user_id: str,
    payload: dict,
    _=Depends(require_roles("owner")),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user or user.tenant_id != tenant_id:
        raise HTTPException(404, "操作员不存在")
    if user.role == "owner":
        raise HTTPException(400, "不能修改管理员的角色")
    role = payload.get("role")
    if role not in ("accountant", "employee"):
        raise HTTPException(400, "角色只能为会计或员工")
    user.role = role
    await audit_service.log(
        db,
        tenant_id,
        "update",
        "user",
        user.id,
        detail=f"调整 {user.name} 角色为 {_ROLE_LABELS[role]}",
    )
    await db.commit()
    return _user_dict(user)
