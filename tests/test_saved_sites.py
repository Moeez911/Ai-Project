"""Saving websites on the home page."""
import re

import pytest

from app.models import SavedSite, db
from app.utils.validators import validate_site_url


@pytest.fixture
def client(app):
    return app.test_client()


def save(client, url, name=""):
    return client.post("/saved/", data={"url": url, "name": name}, follow_redirects=True).text


def test_a_saved_website_is_a_box_with_its_icon(client):
    page = save(client, "youtube.com", "My <b>videos</b>")
    assert 'href="https://youtube.com"' in page
    assert "https://youtube.com/apple-touch-icon.png" in page
    assert "https://youtube.com/favicon.ico" in page
    assert "My &lt;b&gt;videos" in page and "<b>videos" not in page


def test_without_a_name_the_address_is_the_name(client):
    assert '<span class="saved-name" dir="auto">bbc.com</span>' in save(client, "https://www.bbc.com/news")


def test_the_same_website_is_saved_once(client):
    save(client, "bbc.com")
    assert "already saved" in save(client, "https://bbc.com")
    assert db.session.query(SavedSite).count() == 1


@pytest.mark.parametrize("url", [
    "", "hello", "javascript:alert(1)", "javascript://bbc.com/%0aalert(1)", "ftp://bbc.com",
    "https://me@bbc.com", "bbc .com", "https://", "bbc.com/" + "a" * 2048,
])
def test_wrong_addresses(client, url):
    assert "Type a website address" in save(client, url)
    assert db.session.query(SavedSite).count() == 0


def test_validate_site_url_keeps_good_addresses():
    assert validate_site_url(" bbc.com/news?a=1 ") == "https://bbc.com/news?a=1"
    assert validate_site_url("http://localhost.test:5000/") == "http://localhost.test:5000/"


def test_people_only_see_and_remove_their_own(app, client):
    save(client, "bbc.com")
    site_id = db.session.query(SavedSite).one().id
    stranger = app.test_client()
    assert "bbc.com" not in stranger.get("/").text
    stranger.post(f"/saved/{site_id}/remove")
    save(stranger, "cnn.com")
    stranger.post(f"/saved/{site_id}/remove")
    assert "bbc.com" in client.get("/").text
    client.post(f"/saved/{site_id}/remove")
    assert "bbc.com" not in client.get("/").text


def test_saved_websites_move_to_the_account_after_login(client):
    save(client, "bbc.com")
    client.post("/register", data={"username": "sara", "password": "secret1"})
    assert "bbc.com" in client.get("/").text
    client.post("/logout")
    assert "bbc.com" not in client.get("/").text
    save(client, "bbc.com")  # saved again while logged out: no doubles after the login
    client.post("/login", data={"username": "sara", "password": "secret1"})
    assert db.session.query(SavedSite).count() == 1
    assert "bbc.com" in client.get("/").text


def test_home_images_and_videos_are_side_by_side(client):
    page = client.get("/").text
    for address in ('href="/"', 'href="/?tab=images"', 'href="/?tab=videos"'):
        assert address in page
    assert 'action="/images"' in client.get("/?tab=images").text


def names(client):
    """Return the names of the boxes in the order the page shows them."""
    return re.findall(r'<li class="saved-site"[^>]*data-name="([^"]*)"', client.get("/").text)


def test_folders_and_changing_a_website(client):
    client.post("/saved/", data={"url": "bbc.com", "name": "BBC", "folder": "  World   news "})
    site = db.session.query(SavedSite).one()
    assert site.folder == "World news"
    assert 'data-folder="World news"' in client.get("/").text

    client.post(f"/saved/{site.id}/change", data={"name": "", "folder": ""})
    db.session.refresh(site)
    assert (site.name, site.folder) == ("bbc.com", None)
    too_long = client.post(f"/saved/{site.id}/change", data={"folder": "a" * 41}, follow_redirects=True)
    assert "at most 40" in too_long.text


def test_boxes_keep_the_order_people_choose(app, client):
    for name in ("one", "two", "three"):
        save(client, f"{name}.com", name)
    ids = {site.name: site.id for site in db.session.query(SavedSite)}
    order = [ids["three"], ids["one"], ids["two"]]

    app.test_client().post("/saved/order", json={"ids": order})  # a stranger changes nothing
    assert names(client) == ["one", "two", "three"]
    assert client.post("/saved/order", json={"ids": order}).status_code == 204
    assert names(client) == ["three", "one", "two"]
    save(client, "four.com", "four")
    assert names(client)[-1] == "four"
    for wrong in ({}, {"ids": "1"}, {"ids": ["1"]}, []):
        assert client.post("/saved/order", json=wrong).status_code == 400


def test_a_stranger_cannot_change_my_website(app, client):
    save(client, "bbc.com", "BBC")
    site = db.session.query(SavedSite).one()
    stranger = app.test_client()
    save(stranger, "cnn.com")
    stranger.post(f"/saved/{site.id}/change", data={"name": "hacked"})
    assert names(client) == ["BBC"]


def test_javascript_saves_without_leaving_the_page(client):
    json_please = {"Accept": "application/json"}
    answer = client.post("/saved/", data={"url": "bbc.com"}, headers=json_please)
    assert answer.json["id"] == db.session.query(SavedSite).one().id
    again = client.post("/saved/", data={"url": "bbc.com"}, headers=json_please)
    assert again.status_code == 400 and "already saved" in again.json["message"]
    client.post(f"/saved/{answer.json['id']}/remove", headers=json_please)
    assert db.session.query(SavedSite).count() == 0
