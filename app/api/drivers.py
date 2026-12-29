import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import CurrentManager, CurrentUser, Database
from app.models import Driver, User
from app.security.authorization import assignable_accounts, visible_drivers

router = APIRouter(prefix="/api/v1/drivers", tags=["drivers"])
logger = logging.getLogger(__name__)

# PostgreSQL rejects larger integers and NUL characters, which would turn bad input into a 500.
MAX_ID = 2**31 - 1
Text = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f]+$"
    ),
]


class NewDriver(BaseModel):
    # An undeclared field, such as company_id, is an error instead of being ignored.
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(ge=1, le=MAX_ID)
    full_name: Text
    national_id: Text
    email: str = Field(max_length=254, pattern=r"^[^\s@\x00]+@[^\s@\x00]+$")
    phone: Text
    license_number: Text


class DriverSummary(BaseModel):
    """The list leaves out identity and contact data, which only the record needs."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    full_name: str


class DriverRecord(DriverSummary):
    user_id: int
    national_id: str
    email: str
    phone: str
    license_number: str


@router.get("", response_model=list[DriverSummary])
def list_drivers(manager: CurrentManager, db: Database) -> list[Driver]:
    return list(db.scalars(visible_drivers(manager).order_by(Driver.id)))


@router.post("", status_code=201, response_model=DriverRecord)
def create_driver(data: NewDriver, manager: CurrentManager, db: Database) -> Driver:
    account = db.scalar(assignable_accounts(manager).where(User.id == data.user_id))
    if account is None:
        raise HTTPException(404, "Driver account not found")
    # The company comes from the account, never from the request.
    driver = Driver(company_id=account.company_id, **data.model_dump())
    db.add(driver)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "The account already has a driver record") from None
    logger.info("driver_created", extra={"driver_id": driver.id})
    return driver


@router.get("/{driver_id}", response_model=DriverRecord)
def read_driver(
    driver_id: Annotated[int, Path(ge=1, le=MAX_ID)], user: CurrentUser, db: Database
) -> Driver:
    driver = db.scalar(visible_drivers(user).where(Driver.id == driver_id))
    if driver is None:
        raise HTTPException(404, "Driver not found")
    return driver
