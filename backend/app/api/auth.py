"""认证 API：短信验证码、企业注册、手机号登录、找回密码。"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..models import SmsCode, Tenant, User
from ..schemas import AuthOut, LoginIn, PasswordResetIn, RegisterIn, SmsSendIn
from ..security import create_token, hash_password, verify_password
from ..seed import seed_accounts
from ..services.sms_service import SmsSendError, generate_code, send_sms
from .deps import get_current_tenant

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me")
async def me(tenant_id: str = Depends(get_current_tenant)):
    return {"tenant_id": tenant_id}


@router.post("/sms/send")
async def send_sms_code(payload: SmsSendIn, db: AsyncSession = Depends(get_db)):
    """发送短信验证码。scene: register（注册）/ reset（找回密码）。"""
    phone = payload.phone.strip()
    scene = payload.scene
    if scene not in ("register", "reset"):
        raise HTTPException(400, "不支持的验证码场景")

    user = (
        await db.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if scene == "register" and user:
        raise HTTPException(409, "该手机号已注册，请直接登录")
    if scene == "reset" and not user:
        raise HTTPException(404, "该手机号未注册")

    now = datetime.utcnow()
    last = (
        await db.execute(
            select(SmsCode)
            .where(SmsCode.phone == phone, SmsCode.scene == scene)
            .order_by(SmsCode.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if last and last.created_at:
        created = last.created_at.replace(tzinfo=None)
        elapsed = (now - created).total_seconds()
        if elapsed < settings.sms_resend_seconds:
            wait = int(settings.sms_resend_seconds - elapsed)
            raise HTTPException(429, f"验证码发送过于频繁，请 {wait} 秒后再试")

    code = generate_code()
    row = SmsCode(
        phone=phone,
        code=code,
        scene=scene,
        expires_at=now + timedelta(seconds=settings.sms_code_ttl),
    )
    db.add(row)
    await db.flush()
    try:
        await send_sms(phone, code)
    except SmsSendError as e:
        await db.rollback()
        raise HTTPException(502, str(e))

    await db.commit()
    result = {"sent": True, "expires_in": settings.sms_code_ttl}
    if settings.sms_provider == "mock":
        result["mock_code"] = code
    return result


async def _consume_code(db: AsyncSession, phone: str, scene: str, code: str) -> None:
    """校验并消费验证码（一次性）。"""
    now = datetime.utcnow()
    row = (
        await db.execute(
            select(SmsCode)
            .where(
                SmsCode.phone == phone,
                SmsCode.scene == scene,
                SmsCode.used.is_(False),
            )
            .order_by(SmsCode.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if not row:
        raise HTTPException(400, "请先获取短信验证码")
    expires = row.expires_at.replace(tzinfo=None) if row.expires_at else None
    if expires and expires < now:
        raise HTTPException(400, "验证码已过期，请重新获取")
    if row.code != code.strip():
        raise HTTPException(400, "验证码错误")
    row.used = True


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(payload: RegisterIn, db: AsyncSession = Depends(get_db)):
    company_name = payload.company_name.strip()
    phone = payload.phone.strip()

    existing_tenant = (
        await db.execute(
            select(Tenant).where(func.lower(Tenant.name) == company_name.lower())
        )
    ).scalars().first()
    if existing_tenant:
        raise HTTPException(409, f"{existing_tenant.name}已经注册")

    existing_phone = (
        await db.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if existing_phone:
        raise HTTPException(409, "该手机号已注册，请直接登录")

    await _consume_code(db, phone, "register", payload.sms_code)

    tenant = Tenant(name=company_name, tax_type=payload.tax_type)
    db.add(tenant)
    await db.flush()

    user = User(
        tenant_id=tenant.id,
        username=phone,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        phone=phone,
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
        phone=user.phone,
        role=user.role,
    )


@router.post("/login", response_model=AuthOut)
async def login(payload: LoginIn, db: AsyncSession = Depends(get_db)):
    identifier = payload.identifier.strip()
    user = (
        await db.execute(
            select(User).where(
                or_(User.phone == identifier, User.username == identifier)
            )
        )
    ).scalars().first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "手机号或密码错误")

    return AuthOut(
        token=create_token(user.id, user.tenant_id),
        tenant_id=user.tenant_id,
        user_id=user.id,
        name=user.name,
        phone=user.phone,
        role=user.role,
    )


@router.post("/password/reset")
async def reset_password(payload: PasswordResetIn, db: AsyncSession = Depends(get_db)):
    phone = payload.phone.strip()
    user = (
        await db.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(404, "该手机号未注册")

    await _consume_code(db, phone, "reset", payload.sms_code)
    user.password_hash = hash_password(payload.new_password)
    await db.commit()
    return {"ok": True}
