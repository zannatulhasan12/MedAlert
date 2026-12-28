"""Scrambling passwords and making the secret codes for logins and links."""

import hashlib
import secrets

from pwdlib import PasswordHash

passwords = PasswordHash.recommended()  # Argon2

# Checked when an email has no account, so the answer takes the same time either way.
NO_ACCOUNT_HASH = passwords.hash(secrets.token_urlsafe())


def new_token() -> tuple[str, str]:
    """Returns the secret code for the person, and the hash we save."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
