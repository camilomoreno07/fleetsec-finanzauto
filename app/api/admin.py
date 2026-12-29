from fastapi import APIRouter
from sqlalchemy import select

from app.api.dependencies import CurrentAdmin, Database
from app.api.users import Account
from app.models import User

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/users", response_model=list[Account])
def list_users(admin: CurrentAdmin, db: Database) -> list[User]:
    return list(db.scalars(select(User).order_by(User.id)))
