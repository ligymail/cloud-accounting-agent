"""租户与科目 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Account, Tenant, User
from ..schemas import AccountCreate, AccountOut, TenantCreate, TenantOut
from .deps import verify_tenant

router = APIRouter(tags=["tenants"])


@router.post("/bootstrap")
async def bootstrap(db: AsyncSession = Depends(get_db)):
    """初始化演示企业 + 标准科目 + 示例凭证，返回 token + tenant_id。"""
    from ..seed import seed_demo
    from ..security import create_token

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
