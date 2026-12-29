from collections.abc import Iterator
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.models import User
from app.security.authorization import MANAGER_ROLES
from app.security.tokens import read_token


def get_db(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as db:
        yield db


Database = Annotated[Session, Depends(get_db)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]

IntegrationKey = Annotated[
    str | None, Depends(APIKeyHeader(name="X-Integration-Key", auto_error=False))
]


def get_current_user(request: Request, credentials: Credentials, db: Database) -> User:
    user_id = (
        read_token(credentials.credentials, request.app.state.jwt_key) if credentials else None
    )
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})
    request.state.user_id = user.id
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def get_current_manager(user: CurrentUser) -> User:
    if user.role not in MANAGER_ROLES:
        raise HTTPException(403, "Not enough permissions")
    return user


CurrentManager = Annotated[User, Depends(get_current_manager)]


def get_current_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Not enough permissions")
    return user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]


def require_integration_key(request: Request, key: IntegrationKey) -> None:
    """Let in another system, which has a key from the environment instead of a user (V-10)."""
    expected = request.app.state.export_key
    # Constant time: a plain comparison would reveal how much of the key is right.
    if key is None or not compare_digest(key.encode(), expected.encode()):
        raise HTTPException(
            401, "Invalid or missing integration key", {"WWW-Authenticate": "ApiKey"}
        )
