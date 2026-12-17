# BEESocial API Reference

Base URL: `http://127.0.0.1:8000/api`  ·  Live, testable version: `/api/docs` (Swagger) and `/api/redoc`

All bodies are JSON, except login (form data). Times are ISO 8601 in UTC, for example `2026-12-17T08:30:00Z`.

## Authentication header

After logging in, send the token on every protected request:

```
Authorization: Bearer <access_token>
```

## Status codes

| Code | Meaning |
|---|---|
| 200 / 201 / 204 | OK / created / done with no body |
| 400 | Bad request, for example wrong current password |
| 401 | Not logged in, or the token is bad, expired, or revoked |
| 403 | Logged in, but not allowed to do this |
| 404 | Does not exist |
| 409 | Username already taken |
| 422 | Input did not pass validation. `detail[0].msg` says why |
| 429 | Too many wrong logins. See the `Retry-After` header |

Errors look like `{"detail": "text"}`, or for 422 `{"detail": [{"loc": [...], "msg": "..."}]}`.

## Endpoint summary

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | public | Create an account |
| POST | `/auth/login` | public | Get a token |
| GET | `/users/me` | user | My account |
| PATCH | `/users/me` | user | Edit my profile |
| DELETE | `/users/me` | user | Delete my account |
| POST | `/users/me/password` | user | Change my password |
| GET | `/users/me/posts` | user | My buzzes |
| GET | `/users/me/stats` | user | My profile numbers |
| GET | `/users/me/export` | user | Download my data |
| GET | `/posts` | user | The feed (search, sort, paging) |
| POST | `/posts` | user | Post a buzz |
| GET | `/posts/{id}` | user | One buzz |
| DELETE | `/posts/{id}` | owner or admin | Delete a buzz |
| PUT | `/posts/{id}/like` | user | Give honey |
| DELETE | `/posts/{id}/like` | user | Take my honey back |
| POST | `/posts/{id}/replies` | user | Reply |
| DELETE | `/posts/{id}/replies/{reply_id}` | reply writer, buzz owner, or admin | Remove a reply |
| GET | `/admin/users` | admin | List all accounts |
| DELETE | `/admin/users/{id}` | admin | Delete an account |
| GET | `/health` | public | Server check |

---

## Authentication

### `POST /auth/signup`

| Field | Rule |
|---|---|
| `username` | 3 to 15 characters: `a-z`, `0-9`, `_` (made lowercase) |
| `display_name` | 1 to 30 characters |
| `password` | 8 to 64 characters, at least one letter and one number |

```bash
curl -X POST http://127.0.0.1:8000/api/auth/signup \
  -H "Content-Type: application/json" \
  -d '{"username":"juan_dev","display_name":"Juan","password":"honey1234"}'
```
```json
{ "id": 5, "username": "juan_dev", "display_name": "Juan", "bio": "", "color": "#7a3b5e",
  "role": "user", "created_at": "2026-12-17T08:30:00Z" }
```
Errors: `409` username taken · `422` invalid input.

### `POST /auth/login`

Form data (not JSON): `username`, `password`.

```bash
curl -X POST http://127.0.0.1:8000/api/auth/login -d "username=juan_dev&password=honey1234"
```
```json
{ "access_token": "eyJhbGciOi...", "token_type": "bearer", "expires_in": 3600 }
```
Errors: `401` `"Wrong username or password. Tries left 3."` · `429` locked, wait `Retry-After` seconds.

---

## My account

### `GET /users/me`
Returns the account (same shape as the signup reply).

### `PATCH /users/me`
Send only what changes. `display_name` (1 to 30), `bio` (0 to 120), `color` (one of `#a63d2f #c65d1e #9a6a12 #6b6b1f #7a3b5e #5a3a22`). Other fields, such as `role`, are ignored.

### `POST /users/me/password`
```json
{ "current_password": "honey1234", "new_password": "newhoney99" }
```
Returns a new token (like login). **All older tokens stop working.** `400` if the current password is wrong.

### `GET /users/me/posts`
My buzzes, newest first, as a list of [Buzz](#buzz-object) objects.

### `GET /users/me/stats`
```json
{ "buzzes": 2, "replies": 1, "honey_received": 3, "anonymous_buzzes": 1 }
```

### `GET /users/me/export`
Profile, buzzes, and replies of the user. The password hash is not included.

### `DELETE /users/me`
Deletes the account, its buzzes, replies, and honey. `204`.

---

## Buzzes

### Buzz object

```json
{
  "id": 12,
  "author": { "username": "mika", "display_name": "Mika", "color": "#7a3b5e" },
  "anonymous": false,
  "text": "Hello hive",
  "created_at": "2026-12-17T08:30:00Z",
  "like_count": 2,
  "liked_by_me": true,
  "reply_count": 1,
  "is_owner": false,
  "can_delete": false,
  "replies": [
    { "id": 7, "post_id": 12, "author": null, "anonymous": true, "text": "Same here",
      "created_at": "2026-12-17T09:00:00Z", "is_owner": false, "can_delete": false }
  ]
}
```
`author` is `null` for an anonymous buzz or reply, for every viewer. `is_owner` and `can_delete` are computed for the viewer making the request.

### `GET /posts`
| Query | Default | Meaning |
|---|---|---|
| `search` | none | Only buzzes that contain this text (case insensitive) |
| `sort` | `newest` | `newest` or `honey` (most honey first) |
| `limit` | 50 | 1 to 100 |
| `offset` | 0 | For paging |

```bash
curl "http://127.0.0.1:8000/api/posts?sort=honey&search=hive" -H "Authorization: Bearer $TOKEN"
```

### `POST /posts`
```json
{ "text": "Buzz buzz", "anonymous": false }
```
`text` is 1 to 200 characters. Returns `201` and the Buzz object.

### `GET /posts/{id}`
One Buzz object. `404` if it does not exist.

### `DELETE /posts/{id}`
`204`. `403` unless you are the owner or an admin. Replies and honey are deleted too.

### `PUT /posts/{id}/like` and `DELETE /posts/{id}/like`
Give honey, or take it back. Both are safe to repeat. Returns `{ "liked": true, "like_count": 3 }`.

### `POST /posts/{id}/replies`
```json
{ "text": "Nice buzz", "anonymous": false }
```
`text` is 1 to 140 characters. Returns `201` and the reply object.

### `DELETE /posts/{id}/replies/{reply_id}`
`204`. `403` unless you wrote the reply, own the buzz, or are an admin. `404` if the reply is not on that buzz.

---

## Admin

Needs the `admin` role. Everyone else gets `403`. Make an admin with `python -m app.manage promote <username>`.

### `GET /admin/users`
List of every account (no passwords).

### `DELETE /admin/users/{id}`
Deletes the account and everything it owns. `400` if you try to delete yourself here (use `DELETE /users/me`), `404` if missing.

---

## Try it in Swagger

1. Open `/api/docs`.
2. Run `POST /auth/signup`.
3. Press **Authorize** (top right), enter the username and password, and press *Authorize* (leave client_id and client_secret empty).
4. Every padlock route now works. Try `POST /posts`, then `DELETE /posts/1` on a starter buzz to see a **403**.
