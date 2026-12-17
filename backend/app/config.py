"""Settings. Every value can be changed with an environment variable."""
import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
FRONTEND_DIR = BASE_DIR.parent / "beesocial"                # the static frontend
DATA_DIR = Path(os.getenv("BEESOCIAL_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = os.getenv("BEESOCIAL_DATABASE_URL", f"sqlite:///{DATA_DIR / 'beesocial.db'}")
ACCESS_TOKEN_MINUTES = int(os.getenv("BEESOCIAL_TOKEN_MINUTES", "60"))
JWT_ALGORITHM = "HS256"
BCRYPT_ROUNDS = int(os.getenv("BEESOCIAL_BCRYPT_ROUNDS", "12"))

# Login rate limit: 5 wrong tries lock that username+IP for 30 seconds.
MAX_LOGIN_ATTEMPTS = int(os.getenv("BEESOCIAL_MAX_LOGIN_ATTEMPTS", "5"))
LOCK_SECONDS = int(os.getenv("BEESOCIAL_LOCK_SECONDS", "30"))

# Extra origins allowed to call the API (only needed if the frontend is served
# from somewhere else, for example VS Code Live Server on port 5500).
CORS_ORIGINS = [o.strip() for o in os.getenv("BEESOCIAL_CORS_ORIGINS", "").split(",") if o.strip()]

# The avatar colors a user may pick (same autumn palette as the frontend).
AVATAR_COLORS = ["#a63d2f", "#c65d1e", "#9a6a12", "#6b6b1f", "#7a3b5e", "#5a3a22"]


def _load_secret_key() -> str:
    """Use BEESOCIAL_SECRET_KEY if set. Otherwise create one and keep it in
    data/secret.key so login tokens survive a server restart."""
    from_env = os.getenv("BEESOCIAL_SECRET_KEY")
    if from_env:
        return from_env
    key_file = DATA_DIR / "secret.key"
    if key_file.exists():
        return key_file.read_text().strip()
    key = secrets.token_urlsafe(48)
    key_file.write_text(key)
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    return key


SECRET_KEY = _load_secret_key()
