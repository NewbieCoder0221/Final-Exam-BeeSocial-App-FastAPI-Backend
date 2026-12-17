from .conftest import PASSWORD, auth, login, register


def test_signup_and_login_flow(client):
    user = register(client, "bee_one", "Bee One")
    assert user["username"] == "bee_one" and user["role"] == "user"
    assert "password" not in user and "password_hash" not in user

    r = login(client, "bee_one")
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    token = r.json()["access_token"]
    me = client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["display_name"] == "Bee One"


def test_username_is_lowercased_and_unique(client):
    register(client, "Mixed_Case")
    r = client.post("/api/auth/signup", json={"username": "mixed_case", "display_name": "x", "password": PASSWORD})
    assert r.status_code == 409


def test_starter_usernames_are_taken(client):
    r = client.post("/api/auth/signup", json={"username": "mika", "display_name": "x", "password": PASSWORD})
    assert r.status_code == 409


def test_starter_accounts_cannot_log_in(client):
    assert login(client, "mika", "anything123").status_code == 401


def test_signup_validation(client):
    def post(**over):
        body = {"username": "valid_name", "display_name": "Name", "password": PASSWORD, **over}
        return client.post("/api/auth/signup", json=body)

    assert post(username="ab").status_code == 422                 # too short
    assert post(username="has space").status_code == 422
    assert post(username="a" * 16).status_code == 422
    assert post(display_name="   ").status_code == 422
    assert post(display_name="x" * 31).status_code == 422
    assert post(password="short1").status_code == 422             # < 8
    assert post(password="onlyletters").status_code == 422        # no digit
    assert post(password="12345678").status_code == 422           # no letter
    assert post().status_code == 201


def test_wrong_password_and_unknown_user_look_the_same(client):
    register(client, "real_user")
    a = login(client, "real_user", "wrongpass1")
    b = login(client, "ghost_user", "wrongpass1")
    assert a.status_code == b.status_code == 401
    assert a.json()["detail"].startswith("Wrong username or password")
    assert b.json()["detail"].startswith("Wrong username or password")


def test_rate_limit_locks_after_five_wrong_tries(client):
    register(client, "locked_one")
    for i in range(4):
        r = login(client, "locked_one", "wrongpass1")
        assert r.status_code == 401
    assert "Tries left 1" in r.json()["detail"]
    r = login(client, "locked_one", "wrongpass1")
    assert r.status_code == 429 and "Retry-After" in r.headers
    # even the right password is refused while locked
    assert login(client, "locked_one").status_code == 429


def test_successful_login_resets_the_counter(client):
    register(client, "reset_me")
    for _ in range(3):
        login(client, "reset_me", "wrongpass1")
    assert login(client, "reset_me").status_code == 200
    r = login(client, "reset_me", "wrongpass1")
    assert "Tries left 4" in r.json()["detail"]


def test_protected_routes_need_a_token(client):
    for method, url in [("get", "/api/posts"), ("post", "/api/posts"), ("get", "/api/users/me"),
                        ("delete", "/api/users/me"), ("get", "/api/admin/users")]:
        r = getattr(client, method)(url)
        assert r.status_code == 401, (method, url)
        assert r.headers["www-authenticate"] == "Bearer"


def test_garbage_and_forged_tokens_are_rejected(client):
    import jwt
    assert client.get("/api/users/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    forged = jwt.encode({"sub": "1", "tv": 0, "exp": 9999999999}, "wrong-key", algorithm="HS256")
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    # a token with alg "none" must not be accepted
    none_token = jwt.encode({"sub": "1", "tv": 0, "exp": 9999999999}, None, algorithm="none")
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {none_token}"}).status_code == 401


def test_expired_token_is_rejected(client):
    import jwt
    from app import config
    register(client, "old_timer")
    expired = jwt.encode({"sub": "5", "tv": 0, "exp": 1}, config.SECRET_KEY, algorithm="HS256")
    assert client.get("/api/users/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_password_change_revokes_old_tokens(client):
    old = auth(client, "changer")
    r = client.post("/api/users/me/password", headers=old,
                    json={"current_password": "wrongpass1", "new_password": "newhoney99"})
    assert r.status_code == 400

    r = client.post("/api/users/me/password", headers=old,
                    json={"current_password": PASSWORD, "new_password": "newhoney99"})
    assert r.status_code == 200
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}

    assert client.get("/api/users/me", headers=old).status_code == 401      # old token is dead
    assert client.get("/api/users/me", headers=fresh).status_code == 200    # new token works
    assert login(client, "changer", PASSWORD).status_code == 401
    assert login(client, "changer", "newhoney99").status_code == 200


def test_weak_new_password_is_refused(client):
    h = auth(client, "weakling")
    r = client.post("/api/users/me/password", headers=h,
                    json={"current_password": PASSWORD, "new_password": "short"})
    assert r.status_code == 422


def test_deleted_user_token_stops_working(client):
    h = auth(client, "goner")
    assert client.delete("/api/users/me", headers=h).status_code == 204
    assert client.get("/api/users/me", headers=h).status_code == 401
