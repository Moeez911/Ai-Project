"""Do the full crawl again every week, so the results stay fresh (Member A).

The website must be running for this. If the computer was off on the right day,
the crawl starts soon after the website is started again.
"""
import logging
import threading
import time
from datetime import timedelta

from app.config import Config
from app.models import CrawlJob, db, utc_now
from app.services.crawl_plan import FULL_PAGES, full_crawl

logger = logging.getLogger(__name__)

WEEK = timedelta(days=7)
TRY_AGAIN = timedelta(days=1)  # after a crawl that failed or was cut off
LOOK_EVERY = 600  # seconds


def get_weekly():
    """Return {"on", "last", "next"} for the admin page. Times are UTC texts, or None."""
    last = _last_finished()
    return {
        "on": Config.WEEKLY_CRAWL,
        "last": _to_text(last),
        "next": _to_text(last + WEEK) if last and Config.WEEKLY_CRAWL else None,
    }


def is_due():
    """Return True if the last full crawl is a week old. The very first one is started by hand."""
    last = _last_finished()
    if last is None or utc_now() - last < WEEK:
        return False
    last_try = _full_crawls().order_by(CrawlJob.started_at.desc()).first()
    return utc_now() - last_try.started_at >= TRY_AGAIN


def start_weekly(app):
    """Look every 10 minutes if it is time. Called by run.py, so tests never start it."""
    if not Config.WEEKLY_CRAWL:
        return

    def work():
        while True:
            time.sleep(LOOK_EVERY)
            try:
                with app.app_context():
                    if is_due():
                        logger.info("The weekly crawl starts")
                        full_crawl()
            except Exception:  # one bad week must not stop the next one
                logger.exception("The weekly crawl failed")

    threading.Thread(target=work, daemon=True).start()


def _full_crawls():
    """A crawl of this size is a full one: crawl.py and this file make them."""
    return db.session.query(CrawlJob).filter(CrawlJob.max_pages >= FULL_PAGES, CrawlJob.started_at.isnot(None))


def _last_finished():
    job = _full_crawls().filter_by(status="done").order_by(CrawlJob.finished_at.desc()).first()
    return job.finished_at if job else None


def _to_text(moment):
    return moment.isoformat(timespec="seconds") + "Z" if moment else None
