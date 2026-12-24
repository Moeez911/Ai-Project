import json

from werkzeug.security import check_password_hash

from app.models import CrawlJob, Link, Page, User, db
from app.services.indexer import rebuild_index
from app.services.search_service import search
from app.services.stats_service import get_jobs, get_stats
from scripts import seed


def test_seed_twice_adds_nothing_new(app):
    assert (seed.add_users(), seed.add_pages()) == (2, 30)
    assert (seed.add_users(), seed.add_pages()) == (0, 0)
    admin = db.session.query(User).filter_by(username="admin").one()
    assert admin.role == "admin" and check_password_hash(admin.password_hash, "admin123")
    assert db.session.query(Link).filter(Link.to_page_id.is_(None)).count() == 0


def test_seed_pages_can_be_searched_and_counted(app):
    assert get_stats()["last_crawl"] is None  # an empty database must not crash
    seed.add_pages()
    counts = rebuild_index()
    assert search('"new york"')["results"][0]["title"] == "New York"

    stats = get_stats()
    assert (stats["pages"], stats["terms"]) == (30, counts["terms"])
    assert stats["links"] == db.session.query(Link).count()
    assert len(stats["top_pages"]) == 10
    ranks = [page["pagerank"] for page in stats["top_pages"]]
    assert ranks == sorted(ranks, reverse=True) and ranks[0] > 1 / db.session.query(Page).count()


def test_jobs_are_newest_first_and_fit_in_json(app):
    for site in ("http://one.test", "http://two.test"):
        db.session.add(CrawlJob(seed_urls=site, max_pages=5, max_depth=1, delay_seconds=1))
    db.session.commit()
    jobs = get_jobs()
    assert [job["seed_urls"] for job in jobs] == [["http://two.test"], ["http://one.test"]]
    json.dumps(jobs)
