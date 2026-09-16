"""
Authentication API endpoints and security dependencies.

Implements POST /auth/login (architecture.md Section 8) and authentication
for the analyst role (rules.md Section 12).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sentinel.database import get_db
from sentinel.models.analyst import Analyst
from sentinel.schemas.auth import AnalystPublic, LoginRequest, TokenResponse
from sentinel.services.auth import create_access_token, decode_access_token, verify_password

router = APIRouter()
security = HTTPBearer(auto_error=False)


@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """
    Authenticate an analyst.

    Returns JWT token and user profile on success.
    """
    stmt = select(Analyst).where(Analyst.email == credentials.email)
    result = await db.execute(stmt)
    analyst = result.scalar_one_or_none()

    if not analyst or not verify_password(credentials.password, analyst.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(
        data={"sub": str(analyst.id), "email": analyst.email, "role": analyst.role}
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        analyst=AnalystPublic.model_validate(analyst),
    )


async def get_current_analyst(
    auth: Annotated[HTTPAuthorizationCredentials | None, Depends(security)],
    db: AsyncSession = Depends(get_db),
) -> Analyst:
    """
    FastAPI dependency that extracts and validates the bearer token,
    returning the authenticated Analyst model.
    """
    if not auth or not auth.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(auth.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    analyst_id_str = payload.get("sub")
    try:
        analyst_id = uuid.UUID(analyst_id_str)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )

    stmt = select(Analyst).where(Analyst.id == analyst_id)
    result = await db.execute(stmt)
    analyst = result.scalar_one_or_none()

    if not analyst:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return analyst


def require_role(*allowed_roles: str):
    """
    Dependency factory to enforce role-based access control.

    Example:
        @router.get("/admin-only", dependencies=[Depends(require_role("administrator"))])
    """
    async def role_checker(
        analyst: Analyst = Depends(get_current_analyst),
    ) -> Analyst:
        if analyst.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action requires one of the following roles: {', '.join(allowed_roles)}",
            )
        return analyst

    return role_checker


@router.get("/me", response_model=AnalystPublic)
async def get_me(
    current_analyst: Analyst = Depends(get_current_analyst),
) -> AnalystPublic:
    """Return profile of currently authenticated user."""
    return AnalystPublic.model_validate(current_analyst)
