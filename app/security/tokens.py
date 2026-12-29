"""Signed access tokens with strict claims (V-02)."""

from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
ISSUER = "fleetsec-api"
AUDIENCE = "fleetsec-clients"
LIFETIME = timedelta(minutes=30)
CLAIMS = ["sub", "iat", "exp", "iss", "aud"]


def create_token(user_id: int, key: str) -> str:
    now = datetime.now(UTC)
    # The role is left out: it is read from the database on every request.
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + LIFETIME,
        "iss": ISSUER,
        "aud": AUDIENCE,
    }
    return jwt.encode(payload, key, algorithm=ALGORITHM)


def read_token(token: str, key: str) -> int | None:
    """Return the user ID, or None if the token cannot be trusted."""
    try:
        payload = jwt.decode(
            token,
            key,
            # Fixed here: the algorithm in the token header is chosen by the sender.
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": CLAIMS},
        )
        return int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
