# BEESocial 2.0, a Bee Themed Private Social Media App

BEESocial is a social media app where posts are called **buzzes**, likes are **honey**, and users can buzz with their name or anonymously.

- **Midterm (version 1.0):** a static frontend (HTML, CSS, vanilla JavaScript) that saved everything in the browser.
- **Final (version 2.0):** the same frontend, now connected to a **FastAPI backend** with a database, **authentication**, **authorization**, and **API documentation**.

---

## Quick start

You need Python 3.10 or newer.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open:

| URL | What |
|---|---|
| http://127.0.0.1:8000/ | The BEESocial app (the server also serves the frontend) |
| http://127.0.0.1:8000/api/docs | Interactive API documentation (Swagger UI) |
| http://127.0.0.1:8000/api/redoc | Same documentation, ReDoc style |

The database (`backend/data/beesocial.db`) and a secret signing key (`backend/data/secret.key`) are created automatically on the first run. The first run also adds four starter accounts with a few example buzzes. Nobody can log in as the starter accounts.

> Open the app through the server (the URL above), **not** by double clicking `index.html`. Browsers block API calls from `file://` pages.

### Run the tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

37 tests cover signup rules, login, tokens, the rate limit, every permission rule, anonymity, and account deletion.

### Make an admin

```bash
cd backend
python -m app.manage list
python -m app.manage promote <username>
```

---

## What was added in the final

| Requirement | What was built | Where |
|---|---|---|
| **FastAPI** | 20 REST endpoints, validated with Pydantic, stored with SQLAlchemy (SQLite) | `backend/app/` |
| **Authentication** | Signup and login, bcrypt password hashes, signed JWT access tokens that expire, login rate limit, tokens revoked on password change | `security.py`, `deps.py`, `routers/auth.py` |
| **Authorization** | Roles (`user`, `admin`) and ownership rules checked on the server for every request | `deps.py`, `routers/posts.py`, `routers/admin.py` |
| **Documentation** | This README, [`docs/API.md`](docs/API.md), and live Swagger and ReDoc pages generated from the code | `/api/docs`, `/api/redoc` |
| **Frontend** | Every `localStorage` data call was replaced with an API call. Same pages, same look | `beesocial/src/js/` |

---

## Architecture

```
 Browser (beesocial/)                       Server (backend/app/)
 ┌──────────────────────┐   HTTPS/HTTP     ┌──────────────────────────────────────┐
 │ HTML + CSS + JS      │  JSON + Bearer   │ FastAPI                              │
 │ main.js: apiRequest()│ ───────────────► │  routers/  auth · users · posts · admin
 │ token in sessionStore│ ◄─────────────── │  deps.py   get_current_user, require_admin
 └──────────────────────┘                  │  schemas.py  validation + response shape
                                           │  serializers.py  hides anonymous authors
                                           │  models.py + database.py  SQLAlchemy
                                           └───────────────┬──────────────────────┘
                                                           ▼
                                                  SQLite  backend/data/beesocial.db
```

### Folder structure

```
.
├── README.md
├── docs/
│   └── API.md                    Endpoint reference with examples
├── backend/
│   ├── requirements.txt          Runtime packages
│   ├── requirements-dev.txt      Adds pytest and httpx
│   ├── app/
│   │   ├── main.py               App, metadata, security headers, serves the frontend
│   │   ├── config.py             Settings (environment variables)
│   │   ├── database.py           Engine and session
│   │   ├── models.py             User, Post, Reply, Like tables
│   │   ├── schemas.py            Request and response models, validation rules
│   │   ├── security.py           bcrypt, JWT, login rate limiter
│   │   ├── deps.py               get_current_user (authN) and require_admin (authZ)
│   │   ├── serializers.py        Builds responses for one viewer, hides anonymous authors
│   │   ├── seed.py               Starter content
│   │   ├── manage.py             Admin command line tool
│   │   └── routers/              auth.py · users.py · posts.py · admin.py
│   └── tests/                    37 pytest tests
└── beesocial/                    The frontend from the midterm, now API powered
    ├── index.html
    ├── pages/                    login · signup · feed · profile · settings · about · privacy
    ├── src/js/                   main.js (API helper, shared code) + one script per page
    ├── src/css/style.css
    └── assets/img/
```

---

## Authentication (who are you?)

1. **Signup**, `POST /api/auth/signup`. The server validates the input, refuses a taken username (**409**), and saves only a **bcrypt** hash of the password.
2. **Login**, `POST /api/auth/login` with form fields `username` and `password` (the standard OAuth2 password flow, so the **Authorize** button in Swagger works). The server replies with a **JWT** (`HS256`, valid 60 minutes) that holds the user id, an expiry time, and a token version.
3. **Every other request** sends `Authorization: Bearer <token>`. The `get_current_user` dependency checks the signature and expiry, loads the user from the database, and compares the token version. Anything wrong gives **401**.
4. **The browser** keeps the token in `sessionStorage`, so it disappears when the tab closes. On a 401 the frontend clears the token and goes to the login page.

Extra protections:

| Protection | How |
|---|---|
| Brute force limit | 5 wrong tries lock that username and IP for 30 seconds (**429** with `Retry-After`). The 401 message counts the tries left. |
| No username guessing | A wrong username and a wrong password give the same message. The server also spends the same time on both. |
| Token revoking | Changing the password raises `token_version`, so every older token stops working. The server returns a new token for the current session. |
| Deleted users | A token for a deleted account fails with 401. |
| Forged tokens | Tokens signed with another key, or with the `none` algorithm, are rejected (tested). |
| Password rules | At least 8 characters with letters and numbers, at most 64. Checked in the browser and again on the server. |
| Secret key | `BEESOCIAL_SECRET_KEY`, or a random key saved in `backend/data/secret.key` (never committed). |

## Authorization (what may you do?)

Authentication proves who you are. Authorization decides what you may do. The server enforces every rule below. Hiding a button in the frontend is only a convenience: calling the API directly gets the same **403**.

| Action | Endpoint | Allowed |
|---|---|---|
| Sign up, log in, health check, docs | `/api/auth/*`, `/api/health` | anyone |
| Read the feed, post, reply, give honey | `/api/posts...` | any logged in user |
| Read or edit my profile, change password, export or delete my account | `/api/users/me...` | the account owner (a user can only reach their own, there is no user id in these URLs) |
| Delete a buzz | `DELETE /api/posts/{id}` | the buzz owner or an **admin** |
| Remove a reply | `DELETE /api/posts/{id}/replies/{rid}` | the reply writer, the buzz owner, or an **admin** |
| List or delete any account | `/api/admin/*` | **admin** only |

Other rules worth knowing:

- A user cannot make themselves admin. `PATCH /users/me` ignores `role` and `username`. Admins are made only with the command line tool.
- The `can_delete` and `is_owner` flags in responses are computed by the server and only tell the frontend which buttons to draw.

### Anonymous buzzes

For an anonymous buzz or reply the server sends `author: null` to **everyone**, including its writer. The writer is told with `is_owner: true` and sees the "only you know it is yours" badge. The name never reaches another user's browser, even in the network tab.

---

## Data model

| Table | Columns |
|---|---|
| `users` | id, username (unique), display_name, bio, color, password_hash, role, token_version, created_at |
| `posts` | id, author_id, anonymous, text (1 to 200), created_at |
| `replies` | id, post_id, author_id, anonymous, text (1 to 140), created_at |
| `likes` | user_id, post_id (together the primary key, so one honey per user per buzz) |

Deleting a user deletes their buzzes, replies, and honey. Deleting a buzz deletes its replies and honey.

## Configuration

All optional. Set them as environment variables before starting the server.

| Variable | Default | Meaning |
|---|---|---|
| `BEESOCIAL_SECRET_KEY` | random, saved in `data/secret.key` | Signs the login tokens. **Set your own for any real deployment.** |
| `BEESOCIAL_DATABASE_URL` | SQLite file in `backend/data/` | Any SQLAlchemy URL |
| `BEESOCIAL_DATA_DIR` | `backend/data` | Where the database and key are kept |
| `BEESOCIAL_TOKEN_MINUTES` | `60` | Token lifetime |
| `BEESOCIAL_MAX_LOGIN_ATTEMPTS` | `5` | Wrong tries before a lock |
| `BEESOCIAL_LOCK_SECONDS` | `30` | Lock length |
| `BEESOCIAL_CORS_ORIGINS` | empty | Comma separated origins, only needed if the frontend runs on a different address |

**Serving the frontend separately** (for example VS Code Live Server on port 5500): start the API with `BEESOCIAL_CORS_ORIGINS=http://127.0.0.1:5500`, and add `<script>window.BEESOCIAL_API_BASE = "http://127.0.0.1:8000/api";</script>` before `main.js` in each page.

---

## Features (unchanged from the midterm)

Home page, signup with validation, login, feed (post, search, sort by newest or honey, honey, replies), anonymous buzzes and replies, profile with stats, settings (edit profile, change password, download my data, delete account), night mode, about page, privacy page.

## Security decisions summary

- Passwords: bcrypt with a per password salt, never stored or logged in plain text.
- Tokens: signed, short lived, revocable by password change.
- Input: validated by Pydantic on the server (length, characters, allowed colors). Search text is escaped so `%` and `_` are not wildcards, and all queries use SQLAlchemy parameters (no SQL injection).
- Output: the frontend escapes all user text before using `innerHTML` (no script injection). The server also sends `Content-Security-Policy`, `X-Frame-Options`, `X-Content-Type-Options`, and `Referrer-Policy` headers.
- Errors: the login never says which part was wrong.
- User control: download or delete all your data at any time.

## Known limits

- **Use HTTPS before real use.** Over plain HTTP a password can be seen on the network. Put the app behind a reverse proxy with TLS.
- The login lock is stored in server memory, so a restart clears it, and it does not work across several server processes.
- Tokens last 60 minutes and there is no refresh token. The user logs in again afterward.
- The feed returns at most 100 buzzes per request (`limit` and `offset` work, but the page does not have a "load more" button yet).
- SQLite is fine for a class project. For many users use PostgreSQL through `BEESOCIAL_DATABASE_URL` and add database migrations (Alembic).
- Anonymous buzzes are hidden from other users, not from whoever runs the server or the database.

## Testing checklist (manual)

1. Sign up with a short password: the form shows an error. Sign up correctly: you land on the feed.
2. Sign up with the username `mika`: "That username is already taken."
3. Post a buzz. Post an anonymous buzz: it shows as Anonymous with the badge for you.
4. Log in as a second user in a private window: the anonymous buzz shows no name, and there is no Delete button on the first user's buzzes.
5. Open `/api/docs`, press **Authorize**, and try `DELETE /api/posts/{id}` on someone else's buzz: **403**.
6. Enter a wrong password 5 times: the form locks for 30 seconds.
7. Change the password in settings: you stay logged in, and an older logged in window is sent to the login page.
8. Download your data, then delete the account: you return to the home page and cannot log in again.
9. As an admin (`python -m app.manage promote <name>`): Delete buttons show on every buzz, and `GET /api/admin/users` works. For a normal user it gives **403**.
