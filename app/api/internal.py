import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.api.dependencies import Database, require_integration_key
from app.api.drivers import DriverSummary
from app.models import Driver

router = APIRouter(
    prefix="/api/v1/internal", tags=["internal"], dependencies=[Depends(require_integration_key)]
)
logger = logging.getLogger(__name__)


@router.get("/drivers/export", response_model=list[DriverSummary])
def export_drivers(db: Database) -> list[Driver]:
    # The key belongs to a system, not to a user, so the export covers every company.
    drivers = list(db.scalars(select(Driver).order_by(Driver.id)))
    logger.info("drivers_exported", extra={"driver_count": len(drivers)})
    return drivers
