from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.dependencies import CurrentUser
from app.models import User

router = APIRouter(prefix="/api/v1/users", tags=["users"])


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    email: str
    full_name: str
    phone: str
    role: str


@router.get("/me", response_model=Profile)
def read_own_profile(user: CurrentUser) -> User:
    return user
