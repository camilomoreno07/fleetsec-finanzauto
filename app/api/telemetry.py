from typing import Annotated
from xml.etree.ElementTree import ParseError

from defusedxml.ElementTree import fromstring
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.api.dependencies import CurrentManager, Database
from app.models import TelemetryEvent, Vehicle
from app.security.authorization import visible_vehicles

router = APIRouter(prefix="/api/v1/telemetry", tags=["telemetry"])
MAX_BYTES = 1_000_000


class Reading(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    vehicle_id: int = Field(gt=0, le=2_147_483_647)
    recorded_at: AwareDatetime
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    speed: float = Field(ge=0)


async def read_xml(request: Request) -> bytes:
    media_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if media_type not in {"application/xml", "text/xml"}:
        raise HTTPException(415, "Expected XML")

    # Count actual bytes even when Content-Length is absent or inaccurate.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Telemetry body too large")
        body.extend(chunk)
    return bytes(body)


def parse_readings(body: bytes) -> list[Reading]:
    try:
        root = fromstring(body, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        if root.tag != "telemetry" or root.attrib or (root.text or "").strip() or len(root) == 0:
            raise ValueError
        readings = []
        for node in root:
            if (
                node.tag != "event"
                or len(node)
                or (node.text or "").strip()
                or (node.tail or "").strip()
            ):
                raise ValueError
            readings.append(Reading.model_validate(node.attrib))
        return readings
    except (ParseError, ValueError, LookupError):
        # Parser and validation errors may contain raw telemetry.
        raise HTTPException(400, "Invalid telemetry XML") from None


@router.post(
    "/import",
    status_code=201,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/xml": {
                    "schema": {"type": "string", "maxLength": MAX_BYTES},
                    "example": (
                        '<telemetry><event vehicle_id="1" recorded_at="2026-12-29T10:00:00Z" '
                        'latitude="4.6" longitude="-74.1" speed="35"/></telemetry>'
                    ),
                }
            },
        }
    },
)
def import_telemetry(
    manager: CurrentManager, db: Database, body: Annotated[bytes, Depends(read_xml)]
) -> dict[str, int]:
    """Import all readings in one transaction. Maximum XML size is 1,000,000 bytes."""
    readings = parse_readings(body)
    requested = {reading.vehicle_id for reading in readings}
    query = visible_vehicles(manager).where(Vehicle.id.in_(requested)).with_for_update(read=True)
    if {vehicle.id for vehicle in db.scalars(query)} != requested:
        raise HTTPException(404, "Vehicle not found")

    db.add_all(TelemetryEvent(**reading.model_dump()) for reading in readings)
    db.commit()
    return {"imported": len(readings)}
