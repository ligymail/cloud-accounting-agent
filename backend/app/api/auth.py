"""认证 API：企业注册 + 登录。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import Tenant, User
from ..schemas import AuthOut, LoginIn, RegisterIn
from ..security import create_token, hash_password, verify_password
from ..seed import seed_accounts
from .deps import get_current_tenant

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def me(tenant_id: str = Depends(get_current_tenant)):
    return {"tenant_id": tenant_id}


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_db)):
    existing = (
        await db.execute(select(User).where(User.username == payload.username))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(409, "该账号已被注册")

    tenant = Tenant(name=payload.company_name, tax_type=payload.tax_type)
    db.add(tenant)
    await db.flush()

    user = User(
        tenant_id=tenant.id,
        username=payload.username,
        password_hash=hash_password(payload.password),
        name=payload.name or payload.username,
        phone=payload.phone,
        role="owner",
    )
    db.add(user)
    await db.flush()
    await seed_accounts(db, tenant.id)
    await db.commit()

    return AuthOut(
        token=create_token(user.id, tenant.id),
        tenant_id=tenant.id,
        user_id=user.id,
        name=user.name,
    )


@router.post("/login", response_model=AuthOut)
async def login(payload: LoginIn, db: AsyncSession = Depends(get_db)):
    user = (
        await db.execute(select(User).where(User.username == payload.username))
    ).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "账号或密码错误")

    return AuthOut(
        token=create_token(user.id, user.tenant_id),
        tenant_id=user.tenant_id,
        user_id=user.id,
        name=user.name,
    )
