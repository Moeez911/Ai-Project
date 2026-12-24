"""Database models, one file per table (Member A).

Import each model here, so create_app() creates its table.
"""
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utc_now():
    """Return the time now in UTC. SQLite cannot store a time zone, so it is left off."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# These imports come after `db` because each model file imports `db` from here.
from app.models.crawl_job import CrawlJob  # noqa: E402
from app.models.link import Link  # noqa: E402
from app.models.media import Media  # noqa: E402
from app.models.media_posting import MediaPosting  # noqa: E402
from app.models.page import Page  # noqa: E402
from app.models.posting import Posting  # noqa: E402
from app.models.query import Query  # noqa: E402
from app.models.saved_site import SavedSite  # noqa: E402
from app.models.term import Term  # noqa: E402
from app.models.user import User  # noqa: E402

__all__ = [
    "db", "utc_now", "CrawlJob", "Link", "Media", "MediaPosting", "Page", "Posting", "Query", "SavedSite",
    "Term", "User",
]
