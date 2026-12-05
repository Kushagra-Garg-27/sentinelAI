"""
Authentication Pydantic schemas.
"""

import uuid

from pydantic import BaseModel


class LoginRequest(BaseModel):
    """Credentials for authentication."""
    email: str
    password: str


class AnalystPublic(BaseModel):
    """Public representation of an Analyst user."""
    id: uuid.UUID
    name: str
    email: str
    role: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """JWT Token response returned on successful login."""
    access_token: str
    token_type: str = "bearer"
    analyst: AnalystPublic
