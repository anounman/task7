"""Authentication endpoints: login (JWT) and current-user info."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, limiter
from app.core.security import create_access_token, verify_password
from app.db.base import get_db
from app.db.repositories import AuditLogRepository, UserRepository
from app.schemas.api import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    user = UserRepository(db).get_by_email(payload.email)
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")
    token = create_access_token(subject=user.email, role=user.role)
    AuditLogRepository(db).record("login", actor=user.email, resource="auth",
                                  ip_address=request.client.host if request.client else None)
    db.commit()
    return TokenResponse(access_token=token, role=user.role)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    obj = UserRepository(db).get_by_email(user.sub)
    if not obj:
        raise HTTPException(status_code=404, detail="User not found")
    return obj
