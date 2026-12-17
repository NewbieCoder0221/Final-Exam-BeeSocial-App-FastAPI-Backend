from .conftest import auth, make_admin


def test_edit_profile(client):
    h = auth(client, "editor")
    r = client.patch("/api/users/me", headers=h, json={"display_name": " New Name ", "bio": "I like honey", "color": "#7a3b5e"})
    assert r.status_code == 200
    assert r.json()["display_name"] == "New Name" and r.json()["color"] == "#7a3b5e"
    # partial update keeps the rest
    assert client.patch("/api/users/me", headers=h, json={"bio": ""}).json()["display_name"] == "New Name"


def test_profile_validation(client):
    h = auth(client, "editor")
    assert client.patch("/api/users/me", headers=h, json={"color": "#000000"}).status_code == 422
    assert client.patch("/api/users/me", headers=h, json={"bio": "x" * 121}).status_code == 422
    assert client.patch("/api/users/me", headers=h, json={"display_name": ""}).status_code == 422


def test_cannot_escalate_role_or_change_username(client):
    h = auth(client, "sneaky")
    r = client.patch("/api/users/me", headers=h, json={"role": "admin", "username": "mika"})
    assert r.status_code == 200
    me = client.get("/api/users/me", headers=h).json()
    assert me["role"] == "user" and me["username"] == "sneaky"
    assert client.get("/api/admin/users", headers=h).status_code == 403


def test_stats(client):
    a, b = auth(client, "stat_a"), auth(client, "stat_b")
    p = client.post("/api/posts", headers=a, json={"text": "one"}).json()
    client.post("/api/posts", headers=a, json={"text": "two", "anonymous": True})
    client.put(f"/api/posts/{p['id']}/like", headers=b)
    client.post(f"/api/posts/{p['id']}/replies", headers=a, json={"text": "me too"})
    assert client.get("/api/users/me/stats", headers=a).json() == {
        "buzzes": 2, "replies": 1, "honey_received": 1, "anonymous_buzzes": 1}


def test_my_posts_lists_only_mine(client):
    a, b = auth(client, "mine_a"), auth(client, "mine_b")
    client.post("/api/posts", headers=a, json={"text": "a1"})
    client.post("/api/posts", headers=b, json={"text": "b1"})
    assert [p["text"] for p in client.get("/api/users/me/posts", headers=a).json()] == ["a1"]


def test_export_has_my_data_and_no_password(client):
    h = auth(client, "exporter")
    p = client.post("/api/posts", headers=h, json={"text": "keep me"}).json()
    client.post(f"/api/posts/{p['id']}/replies", headers=h, json={"text": "note to self"})
    r = client.get("/api/users/me/export", headers=h)
    data = r.json()
    assert data["profile"]["username"] == "exporter"
    assert data["buzzes"][0]["text"] == "keep me" and data["replies"][0]["text"] == "note to self"
    assert "hash" not in r.text and "password" not in r.text


def test_delete_account_removes_everything_it_owned(client):
    a, b = auth(client, "leaver"), auth(client, "stayer")
    mine = client.post("/api/posts", headers=a, json={"text": "bye"}).json()
    theirs = client.post("/api/posts", headers=b, json={"text": "still here"}).json()
    client.post(f"/api/posts/{mine['id']}/replies", headers=b, json={"text": "reply on leaver post"})
    client.post(f"/api/posts/{theirs['id']}/replies", headers=a, json={"text": "leaver reply"})
    client.put(f"/api/posts/{theirs['id']}/like", headers=a)

    assert client.delete("/api/users/me", headers=a).status_code == 204
    seen = client.get(f"/api/posts/{theirs['id']}", headers=b).json()
    assert seen["like_count"] == 0 and seen["reply_count"] == 0
    assert client.get(f"/api/posts/{mine['id']}", headers=b).status_code == 404


def test_admin_can_list_and_delete_users_but_not_themselves(client):
    boss, victim = auth(client, "chief"), auth(client, "victim")
    make_admin("chief")
    users = client.get("/api/admin/users", headers=boss).json()
    assert {"chief", "victim", "mika"} <= {u["username"] for u in users}
    vid = next(u["id"] for u in users if u["username"] == "victim")
    me = client.get("/api/users/me", headers=boss).json()
    assert client.delete(f"/api/admin/users/{me['id']}", headers=boss).status_code == 400
    assert client.delete(f"/api/admin/users/{vid}", headers=boss).status_code == 204
    assert client.delete(f"/api/admin/users/{vid}", headers=boss).status_code == 404
    assert client.get("/api/users/me", headers=victim).status_code == 401


def test_regular_user_cannot_use_admin_routes(client):
    h = auth(client, "plain_user")
    assert client.get("/api/admin/users", headers=h).status_code == 403
    assert client.delete("/api/admin/users/1", headers=h).status_code == 403


def test_docs_and_health_are_public(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/docs").status_code == 200
    spec = client.get("/api/openapi.json").json()
    assert "/api/auth/login" in spec["paths"] and spec["info"]["title"] == "BEESocial API"
    assert "OAuth2PasswordBearer" in spec["components"]["securitySchemes"]


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert "content-security-policy" not in client.get("/api/docs").headers
