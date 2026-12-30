"""History, settings, earlier searches in the search box, shortcuts and the header."""
import pytest

from app.models import Query, SavedSite, User, db
from app.services import history_service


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


def test_the_search_box_only_knows_your_own_matching_searches(app, client):
    sara = db.session.query(User).filter_by(username="sara").one()
    omar = User(username="omar", password_hash="x")
    db.session.add(omar)
    db.session.commit()
    for text in ("batman film", "Batman", "robin and batman", "acrobat", "100%", "batman"):
        history_service.save_search(text, 3, sara)
    history_service.save_search("batman of omar", 3, omar)
    history_service.save_search("batman of a visitor", 3)

    def earlier(typed):
        return [item["query"] for item in client.get("/api/history", query_string={"q": typed}).json["queries"]]

    assert earlier("BAT") == ["batman", "robin and batman", "batman film"]  # newest first, each one once
    assert earlier("xyz") == earlier("") == earlier("  ") == []  # nothing typed shows nothing
    assert earlier("%") == earlier("_") == [] and earlier("100%") == ["100%"]
    client.post("/settings/history", data={})
    assert earlier("bat") == []  # the history is switched off
    assert app.test_client().get("/api/history?q=bat").status_code == 401


def test_nothing_is_recommended(app, client, add_pages):
    add_pages("virtual memory", "computer memory")
    page = client.get("/search?q=memory").text
    assert "Related" not in page and "Try one of these" not in page
    assert client.get("/api/suggest?q=mem").status_code == 404


def test_the_header(app, client):
    visitor = app.test_client().get("/").text
    assert "Sign in</span>" in visitor and "Register</span>" in visitor and "Log out" not in visitor
    mine = client.get("/").text
    assert all(word in mine for word in ("Settings", "History", "Log out")) and "Sign in</span>" not in mine
    for page in (visitor, mine):
        assert "sidebar" not in page and ">Home</a>" not in page


def test_the_home_page_is_only_the_pear_and_the_search_box(app):
    page = app.test_client().get("/").text
    main = page[page.index("<main"):page.index("</main>")]
    assert "<h1>Pear</h1>" in main and 'class="pear"' in main and 'class="search-box"' in main
    assert "<a " not in main and 'class="tabs"' not in main and "saved-box" not in main


def test_the_tabs_and_the_box_are_the_same_on_every_result_page(app):
    client = app.test_client()
    for address in ("/search?q=x", "/images?q=x", "/videos?q=x"):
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
