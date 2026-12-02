"""Password hashing and password rules.

Passwords are hashed with Argon2id (argon2-cffi). Argon2id is slow and needs a
lot of memory on purpose, which makes guessing passwords from a stolen hash
very expensive. Each hash includes a random salt.

Login tokens (JWT) and role checks are added in M7.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 12

# argon2-cffi's defaults follow RFC 9106: 3 passes over 64 MiB, 4 lanes, Argon2id.
_HASHER = PasswordHasher()


class WeakPasswordError(ValueError):
    """The password does not meet the rules. The message never contains it."""


def hash_password(password: str) -> str:
    """Return an Argon2id hash of ``password`` (safe to store)."""
    return _HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Return True only if ``password`` matches ``password_hash``.

    A wrong password and a damaged hash both return False, so the caller can
    always answer with the same "invalid credentials" message.
    """
    try:
        return _HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def check_password_strength(password: str, username: str = "") -> None:
    """Raise WeakPasswordError unless the password follows every rule."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(f"password needs at least {MIN_PASSWORD_LENGTH} characters")
    if not any(c.islower() for c in password):
        raise WeakPasswordError("password needs a small letter")
    if not any(c.isupper() for c in password):
        raise WeakPasswordError("password needs a capital letter")
    if not any(c.isdigit() for c in password):
        raise WeakPasswordError("password needs a digit")
    if all(c.isalnum() for c in password):
        raise WeakPasswordError("password needs a symbol such as - or !")
    if "change_me" in password.lower():
        raise WeakPasswordError("password is still the placeholder from .env.example")
    if username and username.lower() in password.lower():
        raise WeakPasswordError("password must not contain the username")
