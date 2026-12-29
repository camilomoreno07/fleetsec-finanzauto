"""Limit of failed logins, shared by every process through PostgreSQL (V-07)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from math import ceil

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.orm import Session

from app.models import LoginFailure

ACCOUNT_WINDOW = timedelta(minutes=15)
IP_WINDOW = timedelta(minutes=5)


@dataclass(frozen=True)
class LoginLimits:
    per_account: int
    per_ip: int


def hash_account(email: str) -> str:
    # Avoids storing the email. It is a pseudonym, not anonymous data: emails can be guessed.
    return sha256(email.encode()).hexdigest()


def seconds_until_allowed(db: Session, email: str, ip: str, limits: LoginLimits) -> int:
    """Return 0 if the attempt is allowed. Holds a lock on the IP until the transaction ends."""
    # Without the lock, parallel attempts would all read the count before any failure is saved.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(ip, 0))))
    same_ip = LoginFailure.client_ip == ip
    # The account counts together with the IP, so an attacker cannot lock out a user elsewhere.
    same_account = LoginFailure.account_hash == hash_account(email)
    return max(
        _wait(db, limits.per_account, ACCOUNT_WINDOW, same_ip, same_account),
        _wait(db, limits.per_ip, IP_WINDOW, same_ip),
    )


def _wait(db: Session, limit: int, window: timedelta, *filters: ColumnElement[bool]) -> int:
    # With a limit of 5, the fifth most recent failure blocks until it leaves the window.
    blocking = db.scalar(
        select(LoginFailure.occurred_at)
        .where(*filters)
        .order_by(LoginFailure.occurred_at.desc())
        .offset(limit - 1)
        .limit(1)
    )
    if blocking is None:
        return 0
    return max(0, ceil((blocking + window - datetime.now(UTC)).total_seconds()))


def record_failure(db: Session, email: str, ip: str) -> None:
    now = datetime.now(UTC)
    # Expired rows are personal data without a purpose. Rows locked by another login are skipped.
    expired = (
        select(LoginFailure.id)
        .where(LoginFailure.occurred_at <= now - max(ACCOUNT_WINDOW, IP_WINDOW))
        .with_for_update(skip_locked=True)
    )
    db.execute(delete(LoginFailure).where(LoginFailure.id.in_(expired)))
    db.add(LoginFailure(account_hash=hash_account(email), client_ip=ip, occurred_at=now))
    db.commit()
