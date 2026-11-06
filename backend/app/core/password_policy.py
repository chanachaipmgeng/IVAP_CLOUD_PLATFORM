"""Password policy per NIST SP 800-63B: length + blocklist of known-common
passwords, no arbitrary composition rules. Applied to every path that sets a
new password (schema validators in ``user_schema``)."""

from __future__ import annotations

MIN_LENGTH = 8
MAX_LENGTH = 128

# Top known-breached/common passwords (lowercased). Small on purpose — the
# high-value blocking happens on the first few thousand; extend from the
# HIBP/SecLists top-10k if a fuller list is wanted.
COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "password",
        "password1",
        "password123",
        "passw0rd",
        "p@ssw0rd",
        "12345678",
        "123456789",
        "1234567890",
        "87654321",
        "11111111",
        "qwerty123",
        "qwertyuiop",
        "1q2w3e4r",
        "1qaz2wsx",
        "qazwsx123",
        "iloveyou",
        "sunshine",
        "princess",
        "welcome1",
        "welcome123",
        "admin123",
        "root1234",
        "letmein1",
        "changeme",
        "master123",
        "football",
        "baseball",
        "superman",
        "trustno1",
        "dragon123",
        "monkey123",
        "shadow123",
        "abc12345",
        "abcd1234",
        "a1b2c3d4",
        "password!",
        "password1!",
        "test1234",
        "temp1234",
        "user1234",
    }
)


def validate_new_password(password: str) -> str:
    """Return the password unchanged or raise ``ValueError`` (pydantic-friendly)."""
    if len(password) < MIN_LENGTH:
        raise ValueError(f"Password must be at least {MIN_LENGTH} characters")
    if len(password) > MAX_LENGTH:
        raise ValueError(f"Password must be at most {MAX_LENGTH} characters")
    lowered = password.lower()
    if lowered in COMMON_PASSWORDS:
        raise ValueError("Password is too common — choose a less guessable one")
    if len(set(password)) == 1:
        raise ValueError("Password must not be a single repeated character")
    return password
