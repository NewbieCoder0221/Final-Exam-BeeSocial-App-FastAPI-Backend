import random

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..models import User
from ..schemas import SignupIn, TokenOut, UserOut
from ..security import (create_access_token, fake_verify, hash_password,
                        login_limiter, verify_password)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             summary="Create an account",
             responses={409: {"description": "Username already taken"}})
def signup(data: SignupIn, db: Session = Depends(get_db)):
    """Creates a normal (`user` role) account. The password is stored only as a bcrypt hash.
    Log in afterwards with `POST /api/auth/login`."""
    if db.scalar(select(User).where(User.username == data.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.")
    user = User(
        username=data.username,
        display_name=data.display_name,
        color=random.choice(config.AVATAR_COLORS),
        password_hash=hash_password(data.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two signups at the same moment
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "That username is already taken.")
    return user


@router.post("/login", response_model=TokenOut, summary="Log in and get a token",
             responses={401: {"description": "Wrong username or password"},
                        429: {"description": "Too many wrong tries. See the Retry-After header."}})
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Send `username` and `password` as **form data** (the OAuth2 password flow).
    The reply holds a JWT. Send it on every other request as `Authorization: Bearer <token>`.

    Five wrong tries lock that username (from that IP address) for 30 seconds.
    The error never says whether the username or the password was wrong."""
    username = form.username.strip().lower()
    key = f"{username}|{request.client.host if request.client else 'unknown'}"

    wait = login_limiter.seconds_locked(key)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Too many tries. Please wait {wait} seconds.",
                            headers={"Retry-After": str(wait)})

    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        fake_verify(form.password)
        ok = False
    else:
        ok = verify_password(form.password, user.password_hash)

    if not ok:
        left = login_limiter.record_failure(key)
        if left == 0:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                f"Too many tries. The form is locked for {config.LOCK_SECONDS} seconds.",
                                headers={"Retry-After": str(config.LOCK_SECONDS)})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED,
                            f"Wrong username or password. Tries left {left}.",
                            headers={"WWW-Authenticate": "Bearer"})

    login_limiter.reset(key)
    return TokenOut(access_token=create_access_token(user.id, user.token_version),
                    expires_in=config.ACCESS_TOKEN_MINUTES * 60)
