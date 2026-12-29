from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.dependencies import CurrentUser, Database
from app.api.fields import Text
from app.models import User

router = APIRouter(prefix="/api/v1/users", tags=["users"])


class ProfileChanges(BaseModel):
    # Only these fields exist for the client. Any other one, such as role, is an error (V-05).
    model_config = ConfigDict(extra="forbid")

    full_name: Text
    phone: Text


class Account(BaseModel):
    """What an admin sees of each user. The password hash is not declared, so it never leaves."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    email: str
    full_name: str
    role: str


class Profile(Account):
    phone: str


@router.get("/me", response_model=Profile)
def read_own_profile(user: CurrentUser) -> User:
    return user


@router.post("/me/profile", response_model=Profile)
def update_own_profile(changes: ProfileChanges, user: CurrentUser, db: Database) -> User:
    # Assigned one by one, so a new field in the form cannot reach the database by accident.
    user.full_name = changes.full_name
    user.phone = changes.phone
    db.commit()
    return user
