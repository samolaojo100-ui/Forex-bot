"""
TrendCraft — Authentication API

Endpoints:

    POST   /api/auth/register
    POST   /api/auth/login
    GET    /api/auth/me
    PATCH  /api/auth/settings

    GET    /api/auth/telegram
    PUT    /api/auth/telegram
    DELETE /api/auth/telegram

    GET    /api/auth/watchlist
    POST   /api/auth/watchlist
    DELETE /api/auth/watchlist

    GET    /api/auth/signals
    GET    /api/auth/brokers
"""

from __future__ import annotations

import os

from datetime import (
    datetime,
    timedelta,
    timezone,
)

import jwt

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from pydantic import (
    BaseModel,
    EmailStr,
    Field,
)

from trendcraft_users import (
    UserRecord,
    add_to_user_watchlist,
    authenticate_user,
    create_user,
    get_telegram_identity,
    get_user,
    get_user_broker_connections,
    get_user_signal_history,
    get_user_watchlist,
    remove_from_user_watchlist,
    remove_telegram_identity,
    set_telegram_identity,
    update_user_settings,
)


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/auth",
    tags=["authentication"],
)


# ============================================================
# SECURITY
# ============================================================

security = HTTPBearer(
    auto_error=False
)


# ============================================================
# JWT
# ============================================================

JWT_SECRET = os.getenv(
    "TRENDCRAFT_JWT_SECRET",
    "",
).strip()

JWT_ALGORITHM = "HS256"

JWT_TTL_HOURS = int(
    os.getenv(
        "TRENDCRAFT_JWT_TTL_HOURS",
        "12",
    )
)

if not JWT_SECRET:

    raise RuntimeError(
        "TRENDCRAFT_JWT_SECRET is not configured."
    )


# ============================================================
# MODELS
# ============================================================

class RegisterRequest(BaseModel):

    email: EmailStr

    password: str = Field(
        min_length=10,
        max_length=200,
    )

    display_name: str = Field(
        min_length=1,
        max_length=80,
    )


class LoginRequest(BaseModel):

    email: EmailStr

    password: str


class SettingsRequest(BaseModel):

    trading_mode: str | None = None

    risk_percent: float | None = None

    preferred_currency: str | None = None

    telegram_enabled: bool | None = None


class TelegramConnectRequest(BaseModel):

    telegram_chat_id: int

    telegram_username: str | None = None

    telegram_display_name: str | None = None

    verified: bool = True


class WatchlistRequest(BaseModel):

    symbol: str

    timeframe: str | None = None


# ============================================================
# SERIALIZE USER
# ============================================================

def user_dict(
    user: UserRecord,
) -> dict:

    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "is_active": user.is_active,
        "trading_mode": user.trading_mode,
        "risk_percent": user.risk_percent,
        "preferred_currency": (
            user.preferred_currency
        ),
        "telegram_enabled": (
            user.telegram_enabled
        ),
    }


# ============================================================
# JWT TOKEN
# ============================================================

def create_access_token(
    user: UserRecord,
) -> str:

    now = datetime.now(
        timezone.utc
    )

    payload = {
        "sub": user.id,
        "email": user.email,
        "iat": now,
        "exp": (
            now
            + timedelta(
                hours=JWT_TTL_HOURS
            )
        ),
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM,
    )


# ============================================================
# CURRENT USER DEPENDENCY
# ============================================================

async def current_user(
    credentials:
        HTTPAuthorizationCredentials
        | None = Depends(
            security
        ),
) -> UserRecord:

    if credentials is None:

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail="Authentication required.",
        )

    if (
        credentials.scheme.lower()
        != "bearer"
    ):

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail="Bearer authentication required.",
        )

    try:

        payload = jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[
                JWT_ALGORITHM
            ],
        )

        user_id = payload.get(
            "sub"
        )

        if not user_id:

            raise ValueError(
                "JWT subject missing."
            )

    except Exception as exc:

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail="Invalid or expired token.",
        ) from exc

    user = await get_user(
        str(user_id)
    )

    if user is None:

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail="User no longer exists.",
        )

    if not user.is_active:

        raise HTTPException(
            status_code=(
                status.HTTP_403_FORBIDDEN
            ),
            detail="User account is inactive.",
        )

    return user


# ============================================================
# REGISTER
# ============================================================

@router.post(
    "/register"
)
async def register(
    request: RegisterRequest,
):

    try:

        user_id = await create_user(
            email=request.email,
            password=request.password,
            display_name=request.display_name,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    user = await get_user(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=500,
            detail="User creation failed.",
        )

    return {
        "user": user_dict(
            user
        ),
        "token": create_access_token(
            user
        ),
    }


# ============================================================
# LOGIN
# ============================================================

@router.post(
    "/login"
)
async def login(
    request: LoginRequest,
):

    user = await authenticate_user(
        email=request.email,
        password=request.password,
    )

    if user is None:

        raise HTTPException(
            status_code=(
                status.HTTP_401_UNAUTHORIZED
            ),
            detail="Invalid email or password.",
        )

    return {
        "user": user_dict(
            user
        ),
        "token": create_access_token(
            user
        ),
    }


# ============================================================
# ME
# ============================================================

@router.get(
    "/me"
)
async def me(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "user": user_dict(
            user
        )
    }


# ============================================================
# USER SETTINGS
# ============================================================

@router.patch(
    "/settings"
)
async def settings(
    request: SettingsRequest,
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        await update_user_settings(
            user_id=user.id,
            trading_mode=request.trading_mode,
            risk_percent=request.risk_percent,
            preferred_currency=(
                request.preferred_currency
            ),
            telegram_enabled=(
                request.telegram_enabled
            ),
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    updated = await get_user(
        user.id
    )

    if updated is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    return {
        "user": user_dict(
            updated
        )
    }


# ============================================================
# TELEGRAM
# ============================================================

@router.get(
    "/telegram"
)
async def telegram_identity(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "telegram": await get_telegram_identity(
            user.id
        )
    }


@router.put(
    "/telegram"
)
async def connect_telegram(
    request: TelegramConnectRequest,
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        await set_telegram_identity(
            user_id=user.id,
            telegram_chat_id=(
                request.telegram_chat_id
            ),
            telegram_username=(
                request.telegram_username
            ),
            telegram_display_name=(
                request.telegram_display_name
            ),
            verified=request.verified,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return {
        "telegram": await get_telegram_identity(
            user.id
        )
    }


@router.delete(
    "/telegram"
)
async def disconnect_telegram(
    user: UserRecord = Depends(
        current_user
    ),
):

    await remove_telegram_identity(
        user.id
    )

    return {
        "ok": True
    }


# ============================================================
# PERSONAL WATCHLIST
# ============================================================

@router.get(
    "/watchlist"
)
async def user_watchlist(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "watchlist": await get_user_watchlist(
            user.id
        )
    }


@router.post(
    "/watchlist"
)
async def add_watchlist_item(
    request: WatchlistRequest,
    user: UserRecord = Depends(
        current_user
    ),
):

    try:

        item = await add_to_user_watchlist(
            user_id=user.id,
            symbol=request.symbol,
            timeframe=request.timeframe,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    return {
        "item": item
    }


@router.delete(
    "/watchlist"
)
async def remove_watchlist_item(
    symbol: str,
    timeframe: str | None = None,
    user: UserRecord = Depends(
        current_user
    ),
):

    await remove_from_user_watchlist(
        user_id=user.id,
        symbol=symbol,
        timeframe=timeframe,
    )

    return {
        "ok": True
    }


# ============================================================
# USER SIGNAL HISTORY
# ============================================================

@router.get(
    "/signals"
)
async def user_signals(
    limit: int = 50,
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "signals": await get_user_signal_history(
            user.id,
            limit=limit,
        )
    }


# ============================================================
# USER BROKER METADATA
# ============================================================

@router.get(
    "/brokers"
)
async def user_brokers(
    user: UserRecord = Depends(
        current_user
    ),
):

    return {
        "brokers": await get_user_broker_connections(
            user.id
        )
    }