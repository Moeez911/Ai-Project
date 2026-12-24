from app.models import Page, db, utc_now
from app.services.crawler import normalize_url
from app.services.famous_sites import add_famous_sites, read_sites
from app.services.indexer import rebuild_index
from app.services.search_service import search


def test_every_line_of_the_list_is_complete():
    sites = read_sites()
    assert all(len(site) == 3 and all(site) and site[0].startswith("https://") for site in sites)
    urls = [normalize_url(url, "") for url, _, _ in sites]
    assert None not in urls and len(set(urls)) == len(urls)


def test_famous_site_is_found_by_its_name(app):
    db.session.add(Page(url="http://test/1", title="Politician", content="youtube " * 20))
    assert add_famous_sites() == len(read_sites())
    assert add_famous_sites() == 0  # safe to run twice
    rebuild_index()
    assert search("youtube")["results"][0]["url"] == "https://www.youtube.com"


def test_a_page_the_robot_has_read_is_not_replaced(app):
    db.session.add(Page(url="https://www.python.org", title="Real title", content="Real text", crawled_at=utc_now()))
    add_famous_sites()
    assert db.session.query(Page).filter_by(url="https://www.python.org").one().title == "Real title"


def test_practice_bookshop_comes_after_real_sites(app):
    for url in ("https://books.toscrape.com/new", "https://real.test/new"):
        db.session.add(Page(url=url, title="Guide", content="new york"))
    db.session.commit()
    rebuild_index()
    assert [result["url"] for result in search("new york")["results"]][0] == "https://real.test/new"
