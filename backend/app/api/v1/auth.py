import uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth")


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    role_name = user.role.name if user.role else "Viewer"
    return TokenResponse(
        access_token=create_access_token(str(user.id), role_name, user.email),
        refresh_token=create_refresh_token(str(user.id), role_name),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    invalid_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid refresh token",
    )
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("type") != "refresh":
            raise invalid_exc
        user_id = uuid.UUID(str(decoded.get("sub")))
    except (jwt.PyJWTError, ValueError, TypeError):
        raise invalid_exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise invalid_exc

    role_name = user.role.name if user.role else "Viewer"
    return TokenResponse(
        access_token=create_access_token(str(user.id), role_name, user.email),
        refresh_token=create_refresh_token(str(user.id), role_name),
    )


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        role=current_user.role.name if current_user.role else "Viewer",
        is_active=current_user.is_active,
    )
