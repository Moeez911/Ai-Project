"""One row for each crawl: what was asked for, and how far it has got."""
from app.models import db


class CrawlJob(db.Model):
    __tablename__ = "crawl_jobs"

    id = db.Column(db.Integer, primary_key=True)
    seed_urls = db.Column(db.Text, nullable=False)  # one URL per line
    max_pages = db.Column(db.Integer, nullable=False)
    max_depth = db.Column(db.Integer, nullable=False)
    delay_seconds = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(10), default="queued", nullable=False)  # queued, running, done, failed
    pages_crawled = db.Column(db.Integer, default=0, nullable=False)
    report = db.Column(db.JSON)  # {"new": 12, "updated": 3, "robots": 5, ...}, see crawler.py
    error = db.Column(db.Text)
    started_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)

    starter = db.relationship("User", back_populates="crawl_jobs")
    pages = db.relationship("Page", back_populates="crawl_job")
