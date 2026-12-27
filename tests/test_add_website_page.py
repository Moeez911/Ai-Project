"""The page where people ask for a website, and what the admin sees."""
import pytest

from app.models import db
from app.services import auth_service


@pytest.fixture
def client(app):
    client = app.test_client()
    client.post("/register", data={"username": "sara", "password": "secret1"})
    return client


def test_people_must_log_in_first(app):
    visitor = app.test_client()
    page = visitor.get("/add-website").text
    assert "Log in to suggest a website. Our administrator reviews suggestions before adding them to the search index." in page
    assert 'href="/login?next=/add-website"' in page and 'href="/register"' in page
    assert 'action="/add-website"' not in page  # no form that would not work
    assert "/login" in visitor.post("/add-website", data={"url": "example.com"}).headers["Location"]


def test_the_page_opens(client):
    page = client.get("/add-website")
    assert page.status_code == 200
    assert 'action="/add-website"' in page.text
    assert "Websites you asked for" not in page.text


def test_a_wrong_address_stays_in_the_box(client):
    page = client.post("/add-website", data={"url": "http://127.0.0.1/secret"})
    assert page.status_code == 400
    assert 'role="alert"' in page.text
    assert 'value="http://127.0.0.1/secret"' in page.text


def test_a_request_is_listed_and_the_admin_can_answer(app, client, monkeypatch):
    # The test must not use the internet, so say that every address is a public one.
    monkeypatch.setattr("socket.getaddrinfo", lambda *args, **kwargs: [(2, 1, 6, "", ("93.184.215.14", 443))])
    page = client.post("/add-website", data={"url": "https://www.example.com/"}, follow_redirects=True).text
    assert "Websites you asked for" in page and "Waiting for an admin" in page

    auth_service.register("boss", "secret1").role = "admin"
    db.session.commit()
    boss = app.test_client()
    boss.post("/login", data={"username": "boss", "password": "secret1"})
    dashboard = boss.get("/admin/").text
    assert "Asked by sara" in dashboard and "Yes, add it" in dashboard
    boss.post("/admin/requests/1/reject")
    assert "Not accepted" in client.get("/add-website").text
    assert "Asked by sara" not in boss.get("/admin/").text
