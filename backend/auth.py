"""
auth.py — Authentication & Security Utilities for BGAI
=======================================================
Provides password hashing, centralized password strength validation, JWT
creation/validation, and the FastAPI dependency for the current user.

Fail-closed policy:
- When BGAI_ENV is "production", "prod", or "staging", BGAI_SECRET_KEY MUST be
  explicitly set, non-placeholder, and at least 32 characters long.
- In local development/test without BGAI_SECRET_KEY, an ephemeral random
  per-process key is generated (never a hardcoded predictable secret).
"""

import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from . import database, models

logger = logging.getLogger("bgai.auth")

load_dotenv()

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480  # 8 hours
MIN_SECRET_KEY_LENGTH = 32
_PLACEHOLDER_PREFIXES = ("CHANGE_THIS", "your_super_secret", "replace_with")
_PRODUCTION_ENVS = {"production", "prod", "staging"}


def _is_weak_secret(value: str) -> bool:
    cleaned = value.strip()
    if len(cleaned) < MIN_SECRET_KEY_LENGTH:
        return True
    return any(cleaned.lower().startswith(p.lower()) for p in _PLACEHOLDER_PREFIXES)


def load_secret_key() -> str:
    """
    Resolve and validate BGAI_SECRET_KEY.

    Raises RuntimeError if running in production/staging without a strong key.
    In non-production environments, generates an ephemeral CSPRNG key when
    unset rather than falling back to a hardcoded literal.
    """
    env_name = os.getenv("BGAI_ENV", "development").strip().lower()
    raw_key = os.getenv("BGAI_SECRET_KEY", "").strip()

    if raw_key:
        if _is_weak_secret(raw_key):
            if env_name in _PRODUCTION_ENVS:
                raise RuntimeError(
                    "BGAI_SECRET_KEY is weak or uses a placeholder value. "
                    f"Provide a random secret of at least {MIN_SECRET_KEY_LENGTH} characters "
                    "before starting in production/staging."
                )
            logger.warning(
                "BGAI_SECRET_KEY is weak or a placeholder; generating an ephemeral "
                "random key for this non-production process."
            )
            return secrets.token_hex(32)
        return raw_key

    if env_name in _PRODUCTION_ENVS:
        raise RuntimeError(
            "BGAI_SECRET_KEY is required in production/staging environments. "
            "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
        )

    logger.warning(
        "BGAI_SECRET_KEY is not set; using an ephemeral random key for this "
        "non-production process. Tokens will be invalidated on restart."
    )
    return secrets.token_hex(32)


SECRET_KEY = load_secret_key()

pwd_context = CryptContext(schemes=["pbkdf2_sha256", "bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


# ---------------------------------------------------------------------------
# Password Utilities
# ---------------------------------------------------------------------------

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored password hash."""
    if not plain_password or not hashed_password:
        return False
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Generate a salted PBKDF2-SHA256 hash from a plain-text password."""
    return pwd_context.hash(password)


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """
    Validate password strength against centralized BGAI policy.

    Requirements:
    - Minimum 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - At least one special character
    """
    missing = []
    if not isinstance(password, str) or len(password) < 8:
        missing.append("at least 8 characters")
    if not isinstance(password, str) or not re.search(r"[A-Z]", password):
        missing.append("one uppercase letter")
    if not isinstance(password, str) or not re.search(r"[a-z]", password):
        missing.append("one lowercase letter")
    if not isinstance(password, str) or not re.search(r"\d", password):
        missing.append("one digit")
    if not isinstance(password, str) or not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-\[\]\\/+=';`~]", password):
        missing.append("one special character")

    if not missing:
        return True, "Password meets policy requirements."

    return False, f"Password must contain: {', '.join(missing)}."


# ---------------------------------------------------------------------------
# JWT Utilities
# ---------------------------------------------------------------------------

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Encode a signed HS256 JWT with issued-at and expiration claims."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta if expires_delta is not None else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode["iat"] = now
    to_encode["exp"] = expire
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    """Decode and validate a JWT access token, returning the subject email or None."""
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require_exp": True},
        )
        subject = payload.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            return None
        return subject.strip().lower()
    except JWTError:
        return None


# ---------------------------------------------------------------------------
# FastAPI Dependency — Current User
# ---------------------------------------------------------------------------

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(database.get_db),
) -> models.User:
    """Decode the Bearer token, verify it, and return the matching User ORM object."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    email = decode_access_token(token)
    if email is None:
        raise credentials_exception

    user = db.query(models.User).filter(models.User.email == email).first()
    if user is None:
        raise credentials_exception
    return user
