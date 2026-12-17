from .conftest import auth, make_admin


def post(client, h, text="hello hive", anonymous=False):
    r = client.post("/api/posts", headers=h, json={"text": text, "anonymous": anonymous})
    assert r.status_code == 201, r.text
    return r.json()


def test_starter_content_is_seeded(client):
    h = auth(client, "viewer")
    posts = client.get("/api/posts", headers=h).json()
    assert len(posts) == 4
    assert posts[0]["created_at"].endswith("Z")


def test_create_and_read_buzz(client):
    h = auth(client, "writer")
    p = post(client, h, "  my first buzz  ")
    assert p["text"] == "my first buzz"
    assert p["author"]["username"] == "writer" and p["is_owner"] and p["can_delete"]
    assert client.get(f"/api/posts/{p['id']}", headers=h).json()["text"] == "my first buzz"


def test_buzz_validation(client):
    h = auth(client, "writer")
    for text in ["", "   ", "x" * 201]:
        assert client.post("/api/posts", headers=h, json={"text": text}).status_code == 422
    assert client.post("/api/posts", headers=h, json={"text": "x" * 200}).status_code == 201


def test_anonymous_author_is_never_sent_to_anyone(client):
    a, b = auth(client, "secret_bee"), auth(client, "nosy_bee")
    p = post(client, a, "who am i", anonymous=True)
    other_view = client.get(f"/api/posts/{p['id']}", headers=b).json()
    own_view = client.get(f"/api/posts/{p['id']}", headers=a).json()
    assert other_view["author"] is None and own_view["author"] is None
    assert own_view["is_owner"] is True and other_view["is_owner"] is False
    assert "secret_bee" not in client.get("/api/posts", headers=b).text


def test_only_owner_or_admin_can_delete_buzz(client):
    owner, other, boss = auth(client, "owner"), auth(client, "other"), auth(client, "the_boss")
    make_admin("the_boss")
    p = post(client, owner)
    assert client.delete(f"/api/posts/{p['id']}", headers=other).status_code == 403
    assert client.get(f"/api/posts/{p['id']}", headers=other).json()["can_delete"] is False
    assert client.delete(f"/api/posts/{p['id']}", headers=owner).status_code == 204
    assert client.delete(f"/api/posts/{p['id']}", headers=owner).status_code == 404

    p2 = post(client, owner, "mod me")
    assert client.delete(f"/api/posts/{p2['id']}", headers=boss).status_code == 204


def test_honey_is_idempotent_and_per_user(client):
    a, b = auth(client, "honey_a"), auth(client, "honey_b")
    p = post(client, a)
    assert client.put(f"/api/posts/{p['id']}/like", headers=a).json() == {"liked": True, "like_count": 1}
    assert client.put(f"/api/posts/{p['id']}/like", headers=a).json()["like_count"] == 1
    assert client.put(f"/api/posts/{p['id']}/like", headers=b).json()["like_count"] == 2
    seen = client.get(f"/api/posts/{p['id']}", headers=a).json()
    assert seen["liked_by_me"] is True and seen["like_count"] == 2
    assert client.delete(f"/api/posts/{p['id']}/like", headers=a).json() == {"liked": False, "like_count": 1}
    assert client.put("/api/posts/99999/like", headers=a).status_code == 404


def test_search_and_sort(client):
    h = auth(client, "searcher")
    post(client, h, "pizza night")
    post(client, h, "100% sure")
    assert [p["text"] for p in client.get("/api/posts?search=PIZZA", headers=h).json()] == ["pizza night"]
    assert len(client.get("/api/posts?search=100%25", headers=h).json()) == 1   # % is not a wildcard
    assert client.get("/api/posts?search=%25", headers=h).json()[0]["text"] == "100% sure"
    top = client.get("/api/posts?sort=honey", headers=h).json()
    assert top[0]["like_count"] == 3                         # the seeded buzz with the most honey
    assert client.get("/api/posts?sort=bogus", headers=h).status_code == 422


def test_search_cannot_be_used_for_sql_injection(client):
    h = auth(client, "hacker")
    r = client.get("/api/posts", params={"search": "' OR 1=1 --"}, headers=h)
    assert r.status_code == 200 and r.json() == []


def test_replies_and_their_permissions(client):
    owner, writer, stranger, boss = (auth(client, n) for n in ["post_owner", "reply_writer", "stranger", "mod_x"])
    make_admin("mod_x")
    p = post(client, owner)

    r = client.post(f"/api/posts/{p['id']}/replies", headers=writer, json={"text": "nice buzz"})
    assert r.status_code == 201 and r.json()["author"]["username"] == "reply_writer"
    rid = r.json()["id"]
    assert client.post(f"/api/posts/{p['id']}/replies", headers=writer, json={"text": "x" * 141}).status_code == 422
    assert client.post("/api/posts/99999/replies", headers=writer, json={"text": "hi"}).status_code == 404

    assert client.delete(f"/api/posts/{p['id']}/replies/{rid}", headers=stranger).status_code == 403
    assert client.delete(f"/api/posts/{p['id']}/replies/{rid}", headers=owner).status_code == 204   # buzz owner

    rid2 = client.post(f"/api/posts/{p['id']}/replies", headers=writer, json={"text": "again"}).json()["id"]
    assert client.delete(f"/api/posts/{p['id']}/replies/{rid2}", headers=writer).status_code == 204  # writer
    rid3 = client.post(f"/api/posts/{p['id']}/replies", headers=writer, json={"text": "third"}).json()["id"]
    assert client.delete(f"/api/posts/{p['id']}/replies/{rid3}", headers=boss).status_code == 204    # admin
    assert client.delete(f"/api/posts/{p['id']}/replies/{rid3}", headers=boss).status_code == 404


def test_reply_must_belong_to_the_buzz_in_the_url(client):
    h = auth(client, "mixer")
    p1, p2 = post(client, h, "one"), post(client, h, "two")
    rid = client.post(f"/api/posts/{p1['id']}/replies", headers=h, json={"text": "r"}).json()["id"]
    assert client.delete(f"/api/posts/{p2['id']}/replies/{rid}", headers=h).status_code == 404


def test_anonymous_reply_hides_the_writer(client):
    a, b = auth(client, "anon_writer"), auth(client, "anon_reader")
    p = post(client, b)
    client.post(f"/api/posts/{p['id']}/replies", headers=a, json={"text": "psst", "anonymous": True})
    seen = client.get(f"/api/posts/{p['id']}", headers=b).json()["replies"][0]
    assert seen["author"] is None and "anon_writer" not in str(seen)
    mine = client.get(f"/api/posts/{p['id']}", headers=a).json()["replies"][0]
    assert mine["is_owner"] is True


def test_html_is_stored_as_text_not_executed(client):
    h = auth(client, "xss_try")
    p = post(client, h, "<script>alert(1)</script>")
    assert p["text"] == "<script>alert(1)</script>"      # kept as plain text; the frontend escapes it
