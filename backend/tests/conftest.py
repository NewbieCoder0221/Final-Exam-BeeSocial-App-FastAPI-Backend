import os
import sys
import tempfile
from pathlib import Path

# Settings must be set BEFORE the app is imported.
_tmp = tempfile.mkdtemp()
os.environ["BEESOCIAL_DATA_DIR"] = _tmp
os.environ["BEESOCIAL_DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["BEESOCIAL_SECRET_KEY"] = "test-secret-key"
os.environ["BEESOCIAL_BCRYPT_ROUNDS"] = "4"      # fast hashing for tests only
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
from app.main import app
from app.security import login_limiter


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    login_limiter.clear()
    with TestClient(app) as c:          # starts the app: creates tables and seeds
        yield c


PASSWORD = "honey1234"


def register(client, username, display_name=None, password=PASSWORD):
    r = client.post("/api/auth/signup", json={
        "username": username, "display_name": display_name or username.title(), "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def login(client, username, password=PASSWORD):
    return client.post("/api/auth/login", data={"username": username, "password": password})


def auth(client, username, password=PASSWORD):
    """Sign up (if needed), log in, and return the Authorization header."""
    if login(client, username, password).status_code == 401:
        register(client, username, password=password)
    token = login(client, username, password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_admin(username):
    from app.database import SessionLocal
    from app.models import User
    from sqlalchemy import select
    with SessionLocal() as db:
        db.scalar(select(User).where(User.username == username)).role = "admin"
        db.commit()
