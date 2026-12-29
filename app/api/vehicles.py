from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.api.dependencies import CurrentUser, Database
from app.api.fields import Text
from app.models import Vehicle
from app.security.authorization import visible_vehicles

router = APIRouter(prefix="/api/v1/vehicles", tags=["vehicles"])


class VehicleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    plate: str
    model: str


@router.get("", response_model=list[VehicleSummary])
def list_vehicles(user: CurrentUser, db: Database) -> list[Vehicle]:
    return list(db.scalars(visible_vehicles(user).order_by(Vehicle.id)))


@router.get("/search", response_model=list[VehicleSummary])
def search_vehicles(q: Text, user: CurrentUser, db: Database) -> list[Vehicle]:
    # Bind the search value and treat LIKE wildcards as literal plate characters.
    query = visible_vehicles(user).where(Vehicle.plate.icontains(q, autoescape=True))
    return list(db.scalars(query.order_by(Vehicle.id)))
