"""Accounts, roles and the pages they protect."""
import pytest

from app.models import User, db
from app.services import auth_service


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password="secret1", **kwargs):
    return client.post("/login", data={"username": username, "password": password}, **kwargs)


def make_admin():
    auth_service.register("boss", "secret1").role = "admin"
    db.session.commit()


def test_password_is_hashed_and_wrong_password_fails(client):
    client.post("/register", data={"username": "sara", "password": "secret1"})
    user = db.session.query(User).one()
    assert "secret1" not in user.password_hash
    assert user.role == "user"

    client.post("/logout")
    assert login(client, "sara", "wrong-one").status_code == 401
    assert client.get("/history").status_code == 302  # still outside
    assert login(client, "sara").status_code == 302
    assert client.get("/history").status_code == 200


@pytest.mark.parametrize("username, password", [
    ("ab", "secret1"), ("has space", "secret1"), ("<b>bold</b>", "secret1"),
    ("a" * 31, "secret1"), ("sara", "12345"), ("", ""),
])
def test_bad_register_forms_are_refused(client, username, password):
    response = client.post("/register", data={"username": username, "password": password})
    assert response.status_code == 400
    assert db.session.query(User).count() == 0


def test_username_can_be_taken_only_once(client):
    auth_service.register("sara", "secret1")
    response = client.post("/register", data={"username": "SARA", "password": "secret1"})
    assert response.status_code == 400
    assert b"taken" in response.data


def test_logout_ends_the_session(client):
    client.post("/register", data={"username": "sara", "password": "secret1"})
    client.post("/logout")
    assert client.get("/history").status_code == 302


@pytest.mark.parametrize("method, path", [
    ("get", "/admin/"), ("post", "/admin/crawl"), ("post", "/admin/reindex"),
    ("get", "/api/admin/jobs"), ("post", "/api/admin/crawl"), ("post", "/api/admin/reindex"),
])
def test_only_admins_reach_admin_routes(client, method, path):
    visit = getattr(client, method)
    assert visit(path).status_code == (401 if path.startswith("/api") else 302)

    auth_service.register("sara", "secret1")
    login(client, "sara")
    assert visit(path).status_code == 403


def test_role_change_works_at_once(client):
    make_admin()
    login(client, "boss")
    assert client.get("/admin/").status_code == 200
    auth_service.find_user("boss").role = "user"
    db.session.commit()
    assert client.get("/admin/").status_code == 403


@pytest.mark.parametrize("wanted, goes_to", [
    ("/history", "/history"), ("https://evil.example", "/"), ("//evil.example", "/"),
    ("/\\evil.example", "/"), ("/\t/evil.example", "/"),
])
def test_login_only_sends_people_to_our_own_pages(client, wanted, goes_to):
    auth_service.register("sara", "secret1")
    response = login(client, "sara", query_string={"next": wanted})
    assert response.location == goes_to
