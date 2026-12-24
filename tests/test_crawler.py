"""Crawler tests. A fake website in a dict stands in for the internet."""
import io
from urllib.robotparser import RobotFileParser

import pytest
import requests

from app import create_app
from app.models import CrawlJob, Link, Page, db
from app.services import crawler
from app.services.crawler import PoliteFetcher, Scope, create_job, normalize_url, run_crawl

SITE = "http://site.test"


def make_response(url, body="", status=200, content_type="text/html", location=None):
    response = requests.Response()
    response.url = url
    response.status_code = status
    response.raw = io.BytesIO(body.encode())
    response.headers["Content-Type"] = content_type
    if location:
        response.headers["Location"] = location
    return response


@pytest.fixture
def web(monkeypatch):
    """Return a dict of {url: response settings}, and record every request."""
    pages, requested = {}, []

    def fake_get(self, url, **options):
        requested.append(url)
        page = pages.get(url, {"status": 404})
        if isinstance(page, Exception):
            raise page
        return make_response(url, **page)

    monkeypatch.setattr(requests.Session, "get", fake_get)
    pages["requested"] = requested
    return pages


def links_to(*paths):
    return {"body": "<title>T</title>hello " + "".join(f'<a href="{path}">x</a>' for path in paths)}


def crawl(seed=SITE + "/", **settings):
    settings = {"max_pages": 50, "max_depth": 5, "delay_seconds": 0, **settings}
    job_id = create_job(seed, **settings)
    run_crawl(job_id)
    return db.session.get(CrawlJob, job_id)


def saved_urls():
    return {url for (url,) in db.session.query(Page.url)}


@pytest.mark.parametrize("href, expected", [
    ("../b.html#top", "http://site.test/b.html"),
    ("page/", "http://site.test/a/page"),
    ("//SITE.test/X?q=1", "http://site.test/X?q=1"),
    ("http://site.test/", "http://site.test"),
    ("mailto:me@site.test", None),
    ("javascript:void(0)", None),
    ("photo.JPG", None),
    ("http://[broken", None),
])
def test_normalize_url(href, expected):
    assert normalize_url("http://site.test/a/index.html", href) == expected


def test_robots_txt_blocks_a_url(web):
    rules = RobotFileParser()
    rules.parse(["User-agent: *", "Disallow: /private"])
    fetcher = PoliteFetcher(delay=0)
    fetcher.robots[SITE] = rules
    scope = Scope([SITE + "/"])
    web[SITE + "/open"] = web[SITE + "/private/x"] = links_to()

    assert fetcher.fetch(SITE + "/open", scope) is not None
    assert fetcher.fetch(SITE + "/private/x", scope) is None
    assert web["requested"] == [SITE + "/open"]


@pytest.mark.parametrize("robots, pages", [
    ({"status": 404}, 1),
    ({"status": 503}, 0),
    (requests.ConnectionError("down"), 0),
])
def test_missing_robots_allows_but_broken_robots_blocks(app, web, robots, pages):
    web[SITE + "/robots.txt"] = robots
    web[SITE + "/"] = links_to()
    assert crawl().pages_crawled == pages


def test_crawl_saves_pages_and_joins_links(app, web):
    web[SITE + "/"] = links_to("/a", "/b", "http://other.test/")
    web[SITE + "/a"] = links_to("/", "/b#part", "/missing")
    web[SITE + "/b"] = links_to("/a")
    job = crawl()

    assert (job.status, job.pages_crawled) == ("done", 3)
    assert saved_urls() == {SITE, SITE + "/a", SITE + "/b"}
    assert len(web["requested"]) == len(set(web["requested"])) == 5  # 4 addresses + robots.txt
    joined = {link.to_url: link.to_page_id for link in db.session.query(Link)}
    assert joined[SITE + "/b"] == db.session.query(Page.id).filter_by(url=SITE + "/b").scalar()
    assert joined["http://other.test"] is None and joined[SITE + "/missing"] is None


def test_depth_and_page_limits(app, web):
    web[SITE + "/"] = links_to("/1")
    web[SITE + "/1"] = links_to("/2")
    web[SITE + "/2"] = links_to("/3")
    web[SITE + "/3"] = links_to()
    assert crawl(max_depth=2).pages_crawled == 3
    assert crawl(max_pages=2).pages_crawled == 2


def test_one_bad_page_does_not_stop_the_crawl(app, web):
    web[SITE + "/"] = links_to("/slow", "/data", "/good")
    web[SITE + "/slow"] = requests.Timeout("too slow")
    web[SITE + "/data"] = {"body": "{}", "content_type": "application/json"}
    web[SITE + "/good"] = links_to()
    assert crawl().status == "done"
    assert saved_urls() == {SITE, SITE + "/good"}


def test_redirect_is_followed_and_its_links_are_joined(app, web):
    web[SITE + "/"] = links_to("/old", "/away")
    web[SITE + "/old"] = {"status": 302, "location": "/new/"}
    web[SITE + "/new/"] = links_to()
    web[SITE + "/away"] = {"status": 302, "location": "http://other.test/"}
    crawl()
    assert saved_urls() == {SITE, SITE + "/new"}
    assert db.session.query(Link).filter_by(to_url=SITE + "/old").one().to_page_id is not None
    assert "http://other.test/" not in web["requested"]


def test_http_copy_of_an_https_page_is_not_saved_twice(app, web):
    web["https://site.test/"] = links_to("http://site.test/a", "/a", "/b")
    web["https://site.test/a"] = links_to()
    web["https://site.test/b"] = {"status": 308, "location": "http://site.test/b/"}
    web["https://site.test/b/"] = links_to()
    crawl("https://site.test/")
    assert saved_urls() == {"https://site.test", "https://site.test/a", "https://site.test/b"}
    assert db.session.query(Link).filter(Link.to_page_id.is_(None)).count() == 0


def test_one_page_with_two_addresses_is_saved_once(app, web):
    article = {"body": "<link rel='canonical' href='/Albert_Einstein'><title>Albert Einstein</title>text"}
    web[SITE + "/"] = links_to("/Einstein", "/Albert_Einstein", "/other")
    web[SITE + "/Einstein"] = web[SITE + "/Albert_Einstein"] = article
    web[SITE + "/other"] = {"body": "<link rel='canonical' href='http://evil.test/'>text"}
    crawl()
    assert saved_urls() == {SITE, SITE + "/Albert_Einstein", SITE + "/other"}
    assert db.session.query(Link).filter(Link.to_page_id.is_(None)).count() == 0


def test_a_site_limit_leaves_room_for_other_sites(app, web):
    web[SITE + "/"] = links_to("/1", "/2", "/3")
    web["http://other.test/"] = links_to("/1", "/2")
    for path in ("/1", "/2", "/3"):
        web[SITE + path] = web["http://other.test" + path] = links_to()
    job_id = create_job(f"{SITE}/\nhttp://other.test/", max_pages=50, delay_seconds=0)
    run_crawl(job_id, {"site.test": 2})
    assert len([url for url in saved_urls() if url.startswith(SITE)]) == 2
    assert len([url for url in saved_urls() if "other" in url]) == 3


@pytest.mark.parametrize("html, saved", [
    ('<html class="x" lang="en-US">', True), ("<html>", True), ("<html lang='es'>", False), ("<html lang=fr>", False),
])
def test_only_english_pages_are_saved(app, web, html, saved):
    web[SITE + "/"] = {"body": html + "<title>T</title>text"}
    assert (crawl().pages_crawled == 1) == saved


def test_search_pages_of_other_sites_are_skipped(app, web):
    web[SITE + "/"] = links_to("/?s=moon", "/search/moon", "/list?page=2&q=moon", "/research", "/list?class=1")
    for path in ("/?s=moon", "/search/moon", "/list?page=2&q=moon", "/research", "/list?class=1"):
        web[SITE + path] = links_to()
    crawl()
    assert saved_urls() == {SITE, SITE + "/research", SITE + "/list?class=1"}


def test_every_site_gets_a_turn(app, web):
    sites = [f"http://site{number}.test" for number in range(5)]
    for site in sites:
        web[site + "/"] = links_to("/1", "/2", "/3")
        web[site + "/1"] = web[site + "/2"] = web[site + "/3"] = links_to()
    crawl("\n".join(site + "/" for site in sites), max_pages=5)
    assert saved_urls() == set(sites)


def test_crawl_stays_in_the_seed_folder(app, web):
    web[SITE + "/3/"] = links_to("a.html", "/2/old.html", "/3")
    web[SITE + "/3/a.html"] = links_to()
    crawl(SITE + "/3/")
    assert saved_urls() == {SITE + "/3", SITE + "/3/a.html"}


def test_crawling_again_updates_the_page(app, web):
    web[SITE + "/"] = {"body": "<title>Old</title><a href='/a'>x</a>"}
    crawl()
    web[SITE + "/"] = {"body": "<title>\n  New \n page</title><nav>menu</nav>text"}
    crawl()
    page = db.session.query(Page).one()
    assert (page.title, page.content) == ("New page", "text")
    assert db.session.query(Link).count() == 0


def test_waits_between_requests_to_one_site(monkeypatch, web):
    clock = {"now": 100.0}
    monkeypatch.setattr(crawler.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(crawler.time, "sleep", lambda s: clock.update(now=clock["now"] + s))
    web[SITE + "/robots.txt"] = {"body": "User-agent: *\nCrawl-delay: 3", "content_type": "text/plain"}
    web[SITE + "/a"] = links_to()
    fetcher = PoliteFetcher(delay=1)
    fetcher.fetch(SITE + "/a", Scope([SITE + "/"]))
    assert clock["now"] == 103.0  # robots.txt first, then the 3 seconds it asked for
    assert fetcher.seconds_to_wait("site.test") == 3.0
    assert fetcher.seconds_to_wait("other.test") == 0.0


def test_job_fails_with_a_reason_when_nothing_is_saved(app, web):
    job = crawl()
    assert job.status == "failed" and "No page could be saved" in job.error


@pytest.mark.parametrize("settings", [
    {"seed_urls": ""}, {"seed_urls": "not-a-url"}, {"seed_urls": SITE, "max_pages": 0},
    {"seed_urls": SITE, "max_depth": -1}, {"seed_urls": SITE, "delay_seconds": -1},
])
def test_bad_settings_are_refused(app, settings):
    with pytest.raises(ValueError):
        create_job(**settings)


def test_background_crawl_uses_its_own_thread(tmp_path, web):
    web[SITE + "/"] = links_to()
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}"})
    with app.app_context():
        job_id = create_job(SITE, delay_seconds=0)
        crawler.start_in_background(app, job_id).join(timeout=10)
        assert db.session.get(CrawlJob, job_id, populate_existing=True).status == "done"
