"""The JSON API."""
import pytest

from app.models import CrawlJob, db
from app.routes import api
from app.services import auth_service


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def admin(client):
    """A client that is logged in as an admin."""
    auth_service.register("boss", "secret1").role = "admin"
    db.session.commit()
    client.post("/login", data={"username": "boss", "password": "secret1"})
    return client


@pytest.mark.parametrize("url", [
    "/api/search", "/api/search?q=", "/api/search?q=%20", "/api/search?q=" + "a" * 201,
    "/api/search?q=python&page=0", "/api/search?q=python&page=two",
])
def test_bad_searches_return_400_as_json(client, url):
    response = client.get(url)
    assert response.status_code == 400
    assert response.json["error"]


def test_search_returns_results(client, add_pages):
    add_pages("python code", "java code")
    answer = client.get("/api/search?q=python").json
    assert answer["total"] == 1
    assert answer["results"][0]["url"] == "http://test/1"
    assert set(answer) == {
        "results", "total", "last_page", "suggestion", "partial", "quick", "instant", "filters", "synonyms",
        "closest", "similar", "learn", "meanings", "took_ms", "state", "nearest", "snapshot", "other_name",
    }


def test_unknown_address_is_a_json_404(client):
    response = client.get("/api/nothing")
    assert response.status_code == 404
    assert response.json["error"]


def test_history_shows_only_my_searches(admin, app, add_pages):
    add_pages("python code")
    app.test_client().get("/api/search?q=secret")  # somebody who is not logged in
    admin.get("/api/search?q=python")
    admin.get("/api/search?q=python&page=2")  # page 2 is not a new search
    queries = admin.get("/api/history").json["queries"]
    assert [(row["query"], row["results_count"]) for row in queries] == [("python", 1)]


def test_admin_can_start_a_crawl_and_see_it(admin, monkeypatch):
    started = []
    monkeypatch.setattr(api, "start_in_background", lambda app, job_id: started.append(job_id))
    response = admin.post("/api/admin/crawl", json={"seed_urls": ["https://one.test/"], "max_pages": 5})
    assert response.status_code == 202
    assert started == [response.json["job_id"]]
    job = admin.get("/api/admin/jobs").json["jobs"][0]
    assert (job["status"], job["max_pages"], job["started_by"]) == ("queued", 5, "boss")


@pytest.mark.parametrize("settings", [
    [], {}, {"seed_urls": "not-a-url"}, {"seed_urls": "https://one.test/", "max_pages": 0},
    {"seed_urls": "https://one.test/", "max_depth": "deep"},
    {"seed_urls": "https://one.test/", "delay_seconds": "nan"},
])
def test_bad_crawl_settings_start_nothing(admin, settings):
    assert admin.post("/api/admin/crawl", json=settings).status_code == 400
    assert db.session.query(CrawlJob).count() == 0


def test_reindex_returns_counts(admin, add_pages):
    add_pages("python code")
    assert admin.post("/api/admin/reindex").json == {"pages": 1, "terms": 2, "postings": 2, "media": 0}


def test_api_docs_load(client):
    assert client.get("/apidocs/").status_code == 200
    assert "/api/search" in client.get("/apispec_1.json").json["paths"]
