"""The pages people see: search, history, admin and errors."""
import pytest

from app import create_app
from app.models import CrawlJob, db
from app.routes import admin as admin_routes
from app.routes import search as search_routes
from app.services import auth_service, history_service
from app.utils.pagination import count_pages, page_buttons


@pytest.fixture
def client(app):
    return app.test_client()


def test_results_are_marked_and_split_into_pages(client, add_pages):
    add_pages(*["python code"] * 12)
    first = client.get("/search?q=python").text
    assert "About 12 results" in first
    assert "<mark>python</mark>" in first
    assert "/search?q=python&amp;page=2" in first
    assert client.get("/search?q=python&page=2").text.count("<article") == 2
    assert "Go to page 1" in client.get("/search?q=python&page=9").text


def test_did_you_mean_is_a_link(client, add_pages):
    add_pages("python code")
    assert '<a href="/search?q=python">python</a>' in client.get("/search?q=pyhton").text


@pytest.mark.parametrize("url", ["/search", "/search?q=", "/search?q=" + "a" * 201, "/search?q=python&page=-1"])
def test_bad_searches_show_a_message(client, url):
    response = client.get(url)
    assert response.status_code == 400
    assert 'role="alert"' in response.text


def test_what_people_type_cannot_become_html(client):
    assert "<script>alert" not in client.get("/search?q=<script>alert(1)</script>").text


def test_admin_page_starts_a_crawl(client, monkeypatch):
    started = []
    monkeypatch.setattr(admin_routes, "start_in_background", lambda app, job_id: started.append(job_id))
    auth_service.register("boss", "secret1").role = "admin"
    db.session.commit()
    client.post("/login", data={"username": "boss", "password": "secret1"})

    form = {"seed_urls": "https://one.test/", "max_pages": "5", "max_depth": "1", "delay_seconds": "1"}
    assert client.post("/admin/crawl", data=form).status_code == 302
    assert started == [db.session.query(CrawlJob).one().id]

    bad = client.post("/admin/crawl", data={**form, "seed_urls": "nonsense"})
    assert bad.status_code == 400
    assert "nonsense</textarea>" in bad.text  # what they typed is still there
    assert len(started) == 1


def test_popular_searches_ignore_capital_letters(app):
    for query in ("Python", "java", "python"):
        history_service.save_search(query, 1)
    assert history_service.get_popular() == [{"query": "python", "times": 2}, {"query": "java", "times": 1}]


def test_unknown_page_is_a_friendly_404(client):
    response = client.get("/nothing-here")
    assert response.status_code == 404
    assert "Go to the search page" in response.text


def test_a_crash_shows_a_friendly_500(monkeypatch):
    def crash(*args):
        raise RuntimeError("secret details")

    app = create_app({
        "TESTING": True,
        "PROPAGATE_EXCEPTIONS": False,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
    })
    monkeypatch.setattr(search_routes, "search", crash)
    response = app.test_client().get("/search?q=python")
    assert response.status_code == 500
    assert "Something broke" in response.text
    assert "secret details" not in response.text


def test_page_buttons():
    assert count_pages(0, 10) == 0
    assert count_pages(10, 10) == 1
    assert count_pages(11, 10) == 2
    assert page_buttons(1, 3) == [1, 2, 3]
    assert page_buttons(10, 20) == [1, None, 8, 9, 10, 11, 12, None, 20]
