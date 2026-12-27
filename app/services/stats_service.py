"""Numbers for the admin page (Member A). Everything returned can be sent as JSON."""
from app.models import CrawlJob, Link, Media, Page, Term, db


def get_stats():
    """Return pages, links, terms, images, videos, last crawl and the top 10 PageRank pages."""
    last_crawl = get_jobs(limit=1)
    top_pages = db.session.query(Page.id, Page.url, Page.title, Page.pagerank).order_by(
        Page.pagerank.desc(), Page.id
    ).limit(10)
    return {
        "pages": db.session.query(db.func.count(Page.id)).scalar(),
        "links": db.session.query(db.func.count(Link.id)).scalar(),
        "terms": db.session.query(db.func.count(Term.id)).scalar(),
        "images": db.session.query(db.func.count(Media.id)).filter_by(kind="image").scalar(),
        "videos": db.session.query(db.func.count(Media.id)).filter_by(kind="video").scalar(),
        "last_crawl": last_crawl[0] if last_crawl else None,
        "top_pages": [
            {"page_id": page_id, "url": url, "title": title or url, "pagerank": pagerank or 0.0}
            for page_id, url, title, pagerank in top_pages
        ],
    }


def get_jobs(limit=10):
    """Return the newest crawl jobs with their progress, newest first."""
    jobs = db.session.query(CrawlJob).order_by(CrawlJob.id.desc()).limit(limit)
    return [_job_to_dict(job) for job in jobs]


def _job_to_dict(job):
    return {
        "id": job.id,
        "seed_urls": job.seed_urls.split(),
        "status": job.status,
        "pages_crawled": job.pages_crawled,
        "max_pages": job.max_pages,
        "max_depth": job.max_depth,
        "delay_seconds": job.delay_seconds,
        "report": job.report,
        "error": job.error,
        "started_by": job.starter.username if job.starter else None,
        "started_at": _to_text(job.started_at),
        "finished_at": _to_text(job.finished_at),
    }


def _to_text(moment):
    """Dates cannot go into JSON, so send them as text. The Z means UTC."""
    return moment.isoformat(timespec="seconds") + "Z" if moment else None
