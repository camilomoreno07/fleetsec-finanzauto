"""Password verification with Argon2id."""

from secrets import token_urlsafe

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()

# Checked when the account does not exist, so both answers take the same time.
UNKNOWN_USER_HASH = hasher.hash(token_urlsafe(32))


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False
