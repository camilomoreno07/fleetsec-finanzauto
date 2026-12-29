"""Object level authorization, the only place that decides which rows a user can reach (V-09).

Queries start already filtered, so a record out of scope looks the same as a missing one.
"""

from sqlalchemy import ColumnElement, Select, select, true
from sqlalchemy.orm import InstrumentedAttribute

from app.models import Document, Driver, User, Vehicle

MANAGER_ROLES = {"fleet_manager", "admin"}


def visible_drivers(user: User) -> Select[tuple[Driver]]:
    if user.role in MANAGER_ROLES:
        return select(Driver).where(_in_scope(user, Driver.company_id))
    # Any other role, even an unknown one, only reaches its own record.
    return select(Driver).where(Driver.user_id == user.id)


def visible_documents(user: User) -> Select[tuple[Document]]:
    drivers = visible_drivers(user).subquery()
    return (
        select(Document)
        .join(
            drivers,
            (Document.driver_id == drivers.c.id) & (Document.company_id == drivers.c.company_id),
        )
        .where(_in_scope(user, Document.company_id))
    )


def visible_vehicles(user: User) -> Select[tuple[Vehicle]]:
    return select(Vehicle).where(_in_scope(user, Vehicle.company_id))


def assignable_accounts(manager: User) -> Select[tuple[User]]:
    """Driver accounts that a manager or admin can link to a new record."""
    return select(User).where(User.role == "driver", _in_scope(manager, User.company_id))


def _in_scope(user: User, company_id: InstrumentedAttribute[int]) -> ColumnElement[bool]:
    return true() if user.role == "admin" else company_id == user.company_id
