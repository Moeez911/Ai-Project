"""One row for each web page the crawler saved."""
from app.models import db


class Page(db.Model):
    __tablename__ = "pages"

    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(2048), unique=True, index=True, nullable=False)
    title = db.Column(db.String(500))
    content = db.Column(db.Text)
    word_count = db.Column(db.Integer, default=0)
    depth = db.Column(db.Integer, default=0)
    status_code = db.Column(db.Integer)
    crawled_at = db.Column(db.DateTime)
    pagerank = db.Column(db.Float, default=0.0)
    crawl_job_id = db.Column(db.Integer, db.ForeignKey("crawl_jobs.id"))

    crawl_job = db.relationship("CrawlJob", back_populates="pages")
