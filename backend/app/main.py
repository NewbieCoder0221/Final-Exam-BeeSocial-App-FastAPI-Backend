"""BEESocial API. Run from the backend folder:  uvicorn app.main:app --reload"""
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .database import Base, SessionLocal, engine
from .routers import admin, auth, posts, users
from .seed import seed_starter_content

DESCRIPTION = """
**BEESocial** is a bee themed, privacy focused social media app. Posts are called *buzzes*, likes are *honey*.

## How to try it here
1. `POST /api/auth/signup` to create an account.
2. Click the **Authorize** button (top right), type your username and password, and press *Authorize*.
3. Every locked route now works. Try `POST /api/posts`.

## Authentication
Login returns a **JWT** (valid 60 minutes). Send it as `Authorization: Bearer <token>`.
Passwords are stored as **bcrypt** hashes. Five wrong logins lock the account+IP for 30 seconds.

## Authorization
| Action | Who may do it |
|---|---|
| Read feed, post, reply, give honey | any logged in user |
| Edit profile, change password, export or delete my account | the account owner |
| Delete a buzz | buzz owner, **admin** |
| Remove a reply | reply writer, buzz owner, **admin** |
| `/api/admin/*` | **admin** only |

Anonymous buzzes and replies are sent with `author: null` to everyone, so the name never leaves the server.
"""

TAGS = [
    {"name": "Authentication", "description": "Sign up and log in."},
    {"name": "My account", "description": "The logged in user's own profile and data."},
    {"name": "Buzzes", "description": "Buzzes, honey, and replies."},
    {"name": "Admin", "description": "Moderation. Admin role required."},
    {"name": "System", "description": "Health check."},
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_starter_content(db)
    yield


app = FastAPI(
    title="BEESocial API",
    version="3.0.0",
    description=DESCRIPTION,
    openapi_tags=TAGS,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

if config.CORS_ORIGINS:
    app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS,
                       allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    # The Swagger and ReDoc pages load files from a CDN, so they get no CSP.
    if not request.url.path.startswith(("/api/docs", "/api/redoc")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "frame-ancestors 'none'"
        )
    return response


api = APIRouter(prefix="/api")
api.include_router(auth.router)
api.include_router(users.router)
api.include_router(posts.router)
api.include_router(admin.router)


@api.get("/health", tags=["System"], summary="Is the server up?")
def health():
    return {"status": "ok"}


app.include_router(api)

# The frontend is served by the same server, so the browser needs no CORS setup.
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
