"""Shared dependencies. Authentication and authorization are enforced here."""
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import decode_access_token

# tokenUrl makes the "Authorize" button in /api/docs log in through our login route.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """AUTHENTICATION: who is calling? Rejects missing, bad, expired, or revoked tokens."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Please log in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise unauthorized
    try:
        user = db.get(User, int(payload["sub"]))
    except (ValueError, TypeError):
        raise unauthorized
    # A password change bumps token_version, which revokes older tokens.
    if user is None or payload.get("tv") != user.token_version:
        raise unauthorized
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """AUTHORIZATION: only the admin role may continue."""
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admins only.")
    return user
