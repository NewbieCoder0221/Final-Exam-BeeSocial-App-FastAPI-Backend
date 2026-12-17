"""Authentication helpers: password hashing, JWT tokens, login rate limit."""
import threading
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from . import config


# ---------- Passwords (bcrypt) ----------

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=config.BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False  # broken or unusable hash, for example the starter accounts


_dummy_hash = None


def fake_verify(password: str) -> None:
    """Spend the same time as a real check, so an unknown username
    cannot be told apart from a wrong password by timing."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("not-a-real-password")
    verify_password(password, _dummy_hash)


# ---------- JWT access tokens ----------

def create_access_token(user_id: int, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "tv": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=config.ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token, config.SECRET_KEY, algorithms=[config.JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        return None


# ---------- Login rate limit ----------

class LoginLimiter:
    """Counts wrong logins per key (username + IP). Kept in memory."""

    def __init__(self, max_attempts: int, lock_seconds: int):
        self.max_attempts = max_attempts
        self.lock_seconds = lock_seconds
        self._failures: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}
        self._mutex = threading.Lock()

    def seconds_locked(self, key: str) -> int:
        with self._mutex:
            remaining = self._locked_until.get(key, 0) - time.time()
            if remaining <= 0:
                self._locked_until.pop(key, None)
                return 0
            return int(remaining) + 1

    def record_failure(self, key: str) -> int:
        """Returns how many tries are left. 0 means the key is now locked."""
        with self._mutex:
            count = self._failures.get(key, 0) + 1
            if count >= self.max_attempts:
                self._failures.pop(key, None)
                self._locked_until[key] = time.time() + self.lock_seconds
                return 0
            self._failures[key] = count
            return self.max_attempts - count

    def reset(self, key: str) -> None:
        with self._mutex:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def clear(self) -> None:
        with self._mutex:
            self._failures.clear()
            self._locked_until.clear()


login_limiter = LoginLimiter(config.MAX_LOGIN_ATTEMPTS, config.LOCK_SECONDS)
