"""Tests for "Add a website", the private network guard, the weekly crawl and the re-index."""
import socket
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import requests
from sqlalchemy import inspect, text

from app import create_app
from app.config import Config
from app.models import CrawlJob, Page, SiteRequest, Term, db, utc_now
from app.services import auth_service, crawl_plan, crawler, indexer, site_request_service, weekly
from app.services.safe_requests import check_public_address, is_public, make_session
from app.services.search_service import search


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    return auth_service.register("sara", "secret1")


@pytest.fixture(autouse=True)
def names(monkeypatch):
    """No test needs the internet: every name is a public computer, except home.test."""
    def fake(host, *args, **kwargs):
        number = {"home.test": "192.168.1.1", "both.test": "10.0.0.1"}.get(host, "93.184.215.14")
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (number, 443))]
    monkeypatch.setattr("app.services.safe_requests.socket.getaddrinfo", fake)


def log_in(client, name, role="user"):
    auth_service.register(name, "secret1").role = role
    db.session.commit()
    client.post("/login", data={"username": name, "password": "secret1"})


# ---------- Asking ----------

@pytest.mark.parametrize("typed", [
    "", "   ", "ftp://site.test/", "javascript:alert(1)", "https://user:pass@site.test/", "https://site.test:8080/",
    "https://site.test:abc/", "https://home.test/", "hello world",
])
def test_bad_addresses_are_refused(user, typed):
    with pytest.raises(ValueError):
        site_request_service.add_request(typed, user.id)
    assert db.session.query(SiteRequest).count() == 0


def test_asking_twice_or_too_often_is_refused(user):
    assert site_request_service.add_request("site.test", user.id).url == "https://site.test/"
    with pytest.raises(ValueError, match="already asked"):
        site_request_service.add_request("https://site.test/", user.id)
    for number in range(site_request_service.MAX_WAITING - 1):
        site_request_service.add_request(f"site{number}.test", user.id)
    with pytest.raises(ValueError, match="waiting"):
        site_request_service.add_request("more.test", user.id)


def test_a_page_we_have_is_refused(user):
    db.session.add(Page(url="https://site.test", title="x", content="x", crawled_at=utc_now()))
    db.session.commit()
    with pytest.raises(ValueError, match="already in the search"):
        site_request_service.add_request("https://site.test/", user.id)


# ---------- The admin's yes or no ----------

def test_yes_starts_one_crawl_and_no_starts_none(client, user, monkeypatch):
    started = []
    monkeypatch.setattr(site_request_service, "start_in_background", lambda app, job_id: started.append(job_id))
    first = site_request_service.add_request("one.test", user.id).id
    second = site_request_service.add_request("two.test", user.id).id

    log_in(client, "ali")
    assert client.post(f"/admin/requests/{first}/approve").status_code == 403
    assert not started

    log_in(client, "boss", role="admin")
    client.post(f"/admin/requests/{first}/approve")
    client.post(f"/admin/requests/{first}/approve")  # a second click
    client.post(f"/admin/requests/{second}/reject")
    assert len(started) == 1
    job = db.session.get(CrawlJob, started[0])
    assert (job.seed_urls, job.max_pages, job.max_depth) == ("https://one.test/", 50, 2)
    assert [item["status"] for item in site_request_service.get_my_requests(user.id)] == ["rejected", "approved"]
    assert site_request_service.get_waiting() == []
    assert site_request_service.get_approved_urls() == ["https://one.test/"]


def test_asking_needs_a_login(client):
    assert client.post("/add-website", data={"url": "site.test"}).status_code in (302, 401)
    assert db.session.query(SiteRequest).count() == 0


# ---------- The guard ----------

@pytest.mark.parametrize("number, public", [
    ("8.8.8.8", True), ("127.0.0.1", False), ("10.1.2.3", False), ("192.168.1.1", False), ("169.254.169.254", False),
    ("0.0.0.0", False), ("100.64.0.1", False), ("224.0.0.1", False),
    ("::1", False), ("fe80::1%eth0", False), ("::ffff:192.168.1.1", False), ("2606:4700::1111", True),
])
def test_public_and_private_numbers(number, public):
    assert is_public(number) is public


def test_a_name_that_leads_home_is_refused():
    with pytest.raises(ValueError, match="private"):
        check_public_address("https://home.test/")


def test_the_robot_hangs_up_on_a_private_computer(monkeypatch):
    monkeypatch.undo()  # this test talks to a real server on this computer
    asked = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/"
    try:
        session = make_session()
        session.trust_env = False
        with pytest.raises(requests.ConnectionError, match="private network"):
            session.get(address, timeout=5)
        assert asked == []  # not one word was said

        monkeypatch.setattr(Config, "ALLOW_LOCAL_SITES", True)
        session = make_session()
        session.trust_env = False
        assert session.get(address, timeout=5).status_code == 200
    finally:
        server.shutdown()
        server.server_close()


def test_a_huge_page_is_given_up(monkeypatch):
    monkeypatch.setattr(crawler, "MAX_PAGE_BYTES", 1000)

    class Response:
        def iter_content(self, size):
            yield from [b"x" * 600] * 5

    assert crawler.download(Response()) is False


# ---------- The weekly crawl ----------

def add_job(days_ago, status="done", pages=3500):
    then = utc_now() - timedelta(days=days_ago)
    db.session.add(CrawlJob(
        seed_urls="x", max_pages=pages, max_depth=1, delay_seconds=1, status=status, started_at=then, finished_at=then,
    ))
    db.session.commit()


def test_when_the_weekly_crawl_is_due(app):
    assert not weekly.is_due()  # nobody has done the first one yet
    add_job(20, pages=50)
    assert not weekly.is_due()  # that was a small one
    add_job(8)
    assert weekly.is_due()
    add_job(0.5, status="failed")
    assert not weekly.is_due()  # wait a day before the next try
    add_job(0)
    assert not weekly.is_due()
    assert weekly.get_weekly()["next"] > weekly.get_weekly()["last"]


# ---------- Re-index ----------

@pytest.fixture
def file_app(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/test.db"})
    with app.app_context():
        db.session.add(Page(id=1, url="http://test/1", title="Lahore", content="a city"))
        db.session.commit()
        indexer.rebuild_index()
        yield app
        db.session.remove()
        db.engine.dispose()


def test_people_can_search_and_save_while_the_index_is_built(file_app, monkeypatch):
    db.session.add(Page(id=2, url="http://test/2", title="Karachi", content="a city"))
    db.session.commit()
    totals = []
    real_fill = indexer._fill

    def fill_and_search(table, *args):
        real_fill(table, *args)

        def visitor():
            with file_app.test_client() as client:
                totals.append(client.get("/api/search?q=city").json["total"])

        thread = threading.Thread(target=visitor)
        thread.start()
        thread.join(10)

    monkeypatch.setattr(indexer, "_fill", fill_and_search)
    indexer.rebuild_index()
    assert totals == [1, 1, 1]  # the old index, but no waiting
    assert search("city")["total"] == 2


def test_indexes_and_word_numbers_survive_many_rebuilds(file_app):
    before = inspect(db.engine).get_indexes("postings")
    number = db.session.query(Term.id).filter_by(term="lahor").scalar()
    db.session.execute(text("CREATE TABLE terms_new (junk INTEGER)"))  # left by a computer that was switched off
    db.session.commit()
    indexer.rebuild_index()
    indexer.rebuild_index()
    assert db.session.query(Term.id).filter_by(term="lahor").scalar() == number
    after = inspect(db.engine).get_indexes("postings")
    assert [index["column_names"] for index in after] == [index["column_names"] for index in before]
    assert not [name for name in inspect(db.engine).get_table_names() if name.endswith("_new")]


def test_a_broken_rebuild_keeps_the_old_index(file_app, monkeypatch):
    def broken(*args):
        raise RuntimeError("no power")

    monkeypatch.setattr(indexer, "_fill", broken)
    with pytest.raises(RuntimeError):
        indexer.rebuild_index()
    assert search("lahore")["total"] == 1


def test_the_full_crawl_reads_approved_websites_again(user, monkeypatch):
    for url in ("https://shop.test/", "https://simple.wikipedia.org/wiki/Tea"):
        db.session.add(SiteRequest(url=url, user_id=user.id, status="approved"))
    db.session.commit()
    limits = {}
    monkeypatch.setattr(crawl_plan, "run_crawl", lambda job_id, site_limits: limits.update(site_limits))
    job, counts = crawl_plan.full_crawl()
    assert "https://shop.test/" in job.seed_urls.split()
    assert limits["shop.test"] == 50
    assert "simple.wikipedia.org" not in limits  # one approved page must not shrink the whole site
    assert counts["pages"] > 50  # the famous websites
