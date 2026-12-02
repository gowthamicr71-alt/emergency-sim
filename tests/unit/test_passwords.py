"""Tests for password hashing and the strength check in server/auth.py."""

import pytest

from server.auth import (
    MIN_PASSWORD_LENGTH,
    WeakPasswordError,
    check_password_strength,
    hash_password,
    verify_password,
)

GOOD = "Kengeri-Dispatch-42"


def test_hash_is_argon2id_and_never_contains_the_password() -> None:
    hashed = hash_password(GOOD)
    assert hashed.startswith("$argon2id$")
    assert GOOD not in hashed


def test_same_password_gets_a_different_hash_each_time() -> None:
    """A random salt is added, so equal passwords cannot be spotted in the table."""
    assert hash_password(GOOD) != hash_password(GOOD)


def test_verify_accepts_the_right_password_only() -> None:
    hashed = hash_password(GOOD)
    assert verify_password(GOOD, hashed)
    assert not verify_password(GOOD + "x", hashed)
    assert not verify_password("", hashed)


def test_verify_rejects_a_damaged_hash_instead_of_crashing() -> None:
    assert not verify_password(GOOD, "not-a-hash")
    assert not verify_password(GOOD, "")


@pytest.mark.parametrize(
    "password",
    [
        "Short-1a",  # too short
        "alllowercase-123",  # no capital letter
        "ALLUPPERCASE-123",  # no small letter
        "No-Digits-Here-At-All",  # no digit
        "NoSymbols1234567",  # no symbol
        "CHANGE_ME-Abc-123",  # the placeholder from .env.example
        "",
    ],
)
def test_weak_password_is_rejected(password: str) -> None:
    with pytest.raises(WeakPasswordError):
        check_password_strength(password)


def test_password_containing_the_username_is_rejected() -> None:
    with pytest.raises(WeakPasswordError, match="username"):
        check_password_strength("Admin-Kengeri-42", username="admin")


def test_strong_password_is_accepted() -> None:
    assert len(GOOD) >= MIN_PASSWORD_LENGTH
    check_password_strength(GOOD, username="admin")


def test_error_message_never_repeats_the_password() -> None:
    with pytest.raises(WeakPasswordError) as caught:
        check_password_strength("secretword")
    assert "secretword" not in str(caught.value)
