"""History, settings, private suggestions, shortcuts and the header."""
import pytest

from app.models import Query, SavedSite, User, db
from app.services import history_service
from app.services.suggest_service import get_suggestions


@pytest.fixture
def client(app):
    client = app.test_client()
    client.post("/register", data={"username": "sara", "password": "secret1"})
    return client


def test_searches_from_all_three_pages_are_in_the_history(client, add_pages):
    add_pages("python code")
    for address in ("/search?q=Python", "/images?q=Python", "/videos?q=Python", "/images?q=Python&page=2", "/images?q=Python&learned=1"):
        client.get(address)
    history = client.get("/api/history").json["queries"]
    assert [(item["query"], item["category"]) for item in history] == [("Python", "videos"), ("Python", "images"), ("Python", "all")]
    assert 'href="/images?q=Python"' in client.get("/history").text


def test_one_search_can_be_deleted_but_only_by_its_owner(app, client):
    client.get("/search?q=one")
    client.get("/search?q=two")
    first = db.session.query(Query).filter_by(query_text="one").one().id
    stranger = app.test_client()
    assert "/login" in stranger.post(f"/history/{first}/delete").headers["Location"]
    stranger.post("/register", data={"username": "omar", "password": "secret1"})
    assert stranger.post(f"/history/{first}/delete").status_code == 404
    assert client.post(f"/history/{first}/delete").status_code == 302
    assert [query.query_text for query in db.session.query(Query)] == ["two"]


def test_the_history_can_be_switched_off(client):
    client.post("/settings/history", data={})
    client.get("/search?q=secret")
    client.get("/images?q=secret")
    assert db.session.query(Query).count() == 0
    assert "New searches are not saved" in client.get("/history").text
    client.post("/settings/history", data={"save": "on"})
    client.get("/search?q=open")
    assert db.session.query(Query).count() == 1


def test_searches_of_others_are_only_suggested_when_several_people_made_them(app):
    people = [User(username=f"user{n}", password_hash="x") for n in range(4)]
    db.session.add_all(people)
    db.session.commit()
    for _ in range(10):
        history_service.save_search("my private illness", 3, people[0])
        history_service.save_search("my street name", 3)  # not logged in
    for person in people[:3]:
        history_service.save_search("My favourite film", 3, person)
        history_service.save_search("my nothing", 0, person)  # it found nothing, so it does not help
    assert [item["title"] for item in get_suggestions("my")] == ["my", "my favourite film"]
    own = [(item["kind"], item["title"]) for item in get_suggestions("my p", people[0])]
    assert own == [("search", "my p"), ("history", "my private illness")]


def test_the_header(app, client):
    visitor = app.test_client().get("/").text
    assert ">Sign in</a>" in visitor and ">Register</a>" in visitor and "Log out" not in visitor
    mine = client.get("/").text
    assert all(word in mine for word in ("Settings", "History", "Log out")) and ">Sign in</a>" not in mine
    for page in (visitor, mine):
        assert "sidebar" not in page and ">Home</a>" not in page


def test_the_tabs_and_the_box_are_the_same_on_every_page(app):
    client = app.test_client()
    for address in ("/", "/search?q=x", "/images?q=x", "/videos?q=x"):
        page = client.get(address).text
        area = page[page.index('class="search-area"'):page.index('id="search-list"')]
        assert area.index('class="tabs"') < area.index('class="search-box"')
        assert [name for name in ("All", "Images", "Videos") if f"{name}\n" in area] == ["All", "Images", "Videos"]


def test_settings_need_an_account(app):
    assert "/login" in app.test_client().get("/settings").headers["Location"]


def test_a_shortcut_can_get_another_address(client):
    client.post("/saved/", data={"url": "bbc.com"})
    client.post("/saved/", data={"url": "cnn.com"})
    first = db.session.query(SavedSite).filter_by(url="https://bbc.com").one()
    client.post(f"/saved/{first.id}/change", data={"url": "dawn.com", "name": "Dawn"})
    assert (first.url, first.name) == ("https://dawn.com", "Dawn")
    for wrong in ("javascript:alert(1)", "cnn.com"):
        client.post(f"/saved/{first.id}/change", data={"url": wrong, "name": "x"})
        db.session.refresh(first)
        assert first.url == "https://dawn.com"
