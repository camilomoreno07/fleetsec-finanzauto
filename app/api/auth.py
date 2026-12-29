from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import Database
from app.models import User
from app.security.passwords import UNKNOWN_USER_HASH, verify_password
from app.security.tokens import create_token

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginForm(BaseModel):
    # PostgreSQL rejects NUL characters, which would turn a bad email into a 500.
    email: str = Field(max_length=254, pattern=r"^[^\x00]+$")
    password: str = Field(max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/login")
def login(form: Annotated[LoginForm, Form()], request: Request, db: Database) -> Token:
    user = db.scalar(select(User).where(User.email == form.email))
    stored_hash = user.password_hash if user else UNKNOWN_USER_HASH
    if not verify_password(stored_hash, form.password) or user is None:
        raise HTTPException(401, "Invalid email or password")
    request.state.user_id = user.id
    return Token(access_token=create_token(user.id, request.app.state.jwt_key))
